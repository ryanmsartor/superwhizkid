# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Generate an initial ca65 module from a WhizLang program."""

import argparse
import re
import sys
from pathlib import Path

try:
	from .allocator import Allocator
	from .parser import parse_file
	from .semantic import SemanticError, canonical
	from .typecheck import analyze_tree
except ImportError:
	from allocator import Allocator
	from parser import parse_file
	from semantic import SemanticError, canonical
	from typecheck import analyze_tree

CHARS = ' 0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz@?:,.!'
SELECTORS = [0x20, *range(0x30, 0x41), *range(0x21, 0x2f), *range(0x56, 0x61), *range(0x67, 0x81)]
ENCODING = dict(zip(CHARS, SELECTORS))


class CodegenError(SemanticError):
	"""A feature is not supported by the initial generator."""


class Generator:
	def __init__(self, tree):
		self.tree = tree
		allocator = Allocator()
		entries = allocator.allocate(tree)
		self.addresses = {e['symbol']: e['address'] for e in entries}
		self.symbols = {}
		self.collect(tree)
		scratch = {'name': 'compiler scratch', 'symbol': 'internal',
			'modifiers': ['zeropage'], 'location': {'line': 1, 'column': 1}}
		self.scratch = allocator.place(scratch, 2, 'internal')['address']
		self.lines = []
		self.data = []
		self.string_labels = {}
		self.serial = 0
		self.locals = {}
		self.return_label = None
		self.return_type = None

	def collect(self, value):
		if isinstance(value, dict):
			if value.get('kind') in ('declaration', 'function') and value.get('symbol'):
				self.symbols[value['symbol']] = value
			for child in value.values(): self.collect(child)
		elif isinstance(value, list):
			for child in value: self.collect(child)

	def fail(self, node, message):
		loc = node.get('location', {'line': 1, 'column': 1})
		prefix = f"{loc['source']}: " if loc.get('source') else ''
		raise CodegenError(f"{prefix}{message} at line {loc['line']}, column {loc['column']}")

	def emit(self, *lines):
		self.lines.extend(lines)

	def label(self, prefix):
		self.serial += 1
		return f'wl_{prefix}_{self.serial}'

	def address(self, node):
		symbol = node.get('symbol')
		if symbol not in self.addresses: self.fail(node, 'value has no allocated RAM address')
		return self.addresses[symbol]

	def char(self, char, node):
		if char not in ENCODING: self.fail(node, f'character {char!r} is not in the F012 encoding')
		return ENCODING[char]

	def string_label(self, node):
		value = node['value']
		label = self.label('string')
		data = [len(value)] + [self.char(c, node) for c in value]
		self.data.extend([label + ':', '\t.byte ' + ', '.join(f'${v:02X}' for v in data)])
		return label

	def literal(self, node):
		if node['type'] == 'character':
			if len(node['value']) != 1: self.fail(node, 'character literal must have one character')
			return self.char(node['value'], node)
		if node['type'] == 'keyword': return int(node['value'] == 'true')
		if isinstance(node['value'], int): return node['value']
		self.fail(node, 'unsupported literal')

	def load_address(self, node, byte):
		if node['kind'] == 'literal' and node['type'] == 'string':
			label = self.string_labels.get(id(node))
			if not label:
				label = self.string_label(node)
				self.string_labels[id(node)] = label
			self.emit(f'\tlda #<{label}' if byte == 0 else f'\tlda #>{label}')
			return
		if node['kind'] != 'name': self.fail(node, 'expected a named compound value or string literal')
		decl = self.symbols[node['symbol']]
		addr = self.address(node)
		if decl in self.parameters and canonical(decl['type']) in ('str', 'arr', 'struct'):
			self.emit(f'\tlda ${addr + byte:04X}')
		else:
			self.emit(f'\tlda #${(addr >> (8 * byte)) & 255:02X}')

	def load(self, node, byte=0):
		kind = node['kind']
		if kind == 'literal':
			if node['type'] == 'string': return self.load_address(node, byte)
			value = self.literal(node)
			self.emit(f'\tlda #${(value >> (8 * byte)) & 255:02X}')
		elif kind == 'name':
			decl = self.symbols[node['symbol']]
			if decl.get('constant'):
				if not decl['value'] or decl['value']['kind'] != 'literal': self.fail(node, 'constant must have a literal value')
				self.load(decl['value'], byte)
			else:
				self.emit(f'\tlda ${self.address(node) + byte:04X}')
		elif kind == 'unary' and node['operator'] == '@':
			self.load_address(node['operand'], byte)
		elif kind == 'call' and node['callee'].get('symbol', '').startswith('builtin:'):
			name = node['callee']['symbol'][8:]
			if name not in ('low_byte', 'high_byte') or byte: self.fail(node, 'unsupported built-in')
			argument = node['arguments'][0]
			if name == 'high_byte' and argument.get('inferred_type') in ('u8', 's8', 'p8', 'c8', 'b8', 'b1', 'f8'):
				self.emit('\tlda #$00')
			else: self.load(argument, 0 if name == 'low_byte' else 1)
		elif kind == 'index' and node.get('access') == 'length' and byte == 0:
			base = node['base']
			if base['kind'] != 'name': self.fail(node, 'length requires a named array or string')
			decl = self.symbols[base['symbol']]
			addr = self.address(base)
			if decl in self.parameters:
				self.emit(f'\tlda ${addr:04X}', f'\tsta ${self.scratch:02X}',
					f'\tlda ${addr + 1:04X}', f'\tsta ${self.scratch + 1:02X}',
					'\tldy #$00', f'\tlda (${self.scratch:02X}),y')
			else: self.emit(f'\tlda ${addr:04X}')
		elif kind == 'index' and byte == 0:
			self.emit(f'\tlda ${self.byte_target_address(node):04X}')
		elif kind == 'binary' and byte == 0:
			self.binary(node)
		elif kind == 'call' and byte == 0:
			self.call(node)
		else:
			self.fail(node, f'unsupported {kind} expression')

	def binary(self, node):
		op = node['operator']
		left, right = node['left'], node['right']
		if left.get('inferred_type') in ('u16', 's16', 'p16') or right.get('inferred_type') in ('u16', 's16', 'p16'):
			self.fail(node, '16-bit arithmetic and comparison are not supported yet')
		for operand in (left, right):
			if operand['kind'] == 'literal' and isinstance(operand['value'], int) and not 0 <= operand['value'] <= 255:
				self.fail(operand, '16-bit arithmetic and comparison are not supported yet')
		if op == '/' and right['kind'] == 'literal' and right.get('value') == 8:
			self.load(left)
			self.emit('\tlsr a', '\tlsr a', '\tlsr a')
			return
		if op not in ('+', '-', '==', '!=', '<>', '<', '>=', '>', '<='):
			self.fail(node, f'operator {op} is not supported yet')
		self.load(left)
		self.emit('\tpha')
		self.load(right)
		self.emit(f'\tsta ${self.scratch:02X}', '\tpla')
		if op in ('+', '-'):
			self.emit('\tcld', '\tclc' if op == '+' else '\tsec', f"\t{'adc' if op == '+' else 'sbc'} ${self.scratch:02X}")
			return
		if left.get('inferred_type') in ('s8', 's16') or right.get('inferred_type') in ('s8', 's16'):
			self.fail(node, 'signed comparison is not supported yet')
		self.emit(f'\tcmp ${self.scratch:02X}')
		yes, no, done = self.label('true'), self.label('false'), self.label('compare_end')
		if op == '==': self.emit(f'\tbeq {yes}')
		elif op in ('!=', '<>'): self.emit(f'\tbne {yes}')
		elif op == '<': self.emit(f'\tbcc {yes}')
		elif op == '>=': self.emit(f'\tbcs {yes}')
		elif op == '>': self.emit(f'\tbeq {no}', f'\tbcs {yes}')
		else: self.emit(f'\tbeq {yes}', f'\tbcc {yes}')
		self.emit(no + ':', '\tlda #$00', f'\tjmp {done}', yes + ':', '\tlda #$01', done + ':')

	def call(self, node):
		symbol = node['callee'].get('symbol')
		if symbol not in self.symbols: self.fail(node, 'unsupported built-in call as a statement')
		function = self.symbols[symbol]
		params = function['parameters']
		for arg, param in zip(node['arguments'], params):
			type_name = canonical(param['type'])
			size = 2 if type_name in ('u16', 's16', 'p16', 'str', 'arr', 'struct') else 1
			for byte in range(size):
				if type_name in ('str', 'arr', 'struct'): self.load_address(arg, byte)
				elif byte and arg.get('conversion', {}).get('kind') == 'zero_extend': self.emit('\tlda #$00')
				else: self.load(arg, byte)
				self.emit('\tpha')
		for param in reversed(params):
			type_name = canonical(param['type'])
			size = 2 if type_name in ('u16', 's16', 'p16', 'str', 'arr', 'struct') else 1
			for byte in reversed(range(size)):
				self.emit('\tpla', f'\tsta ${self.address(param) + byte:04X}')
		self.emit(f"\tjsr wl_fn_{function['symbol']}")

	def byte_target_address(self, target):
		if target['kind'] == 'name':
			return self.address(target)
		elif target['kind'] == 'index' and target['base']['kind'] == 'name' and target['index']['kind'] == 'literal':
			base = target['base']
			decl = self.symbols[base['symbol']]
			if canonical(decl['type']) != 'arr' or canonical(decl['element_type']) not in ('u8', 's8', 'c8', 'b8', 'p8', 'f8'):
				self.fail(target, 'only constant indexes into local byte arrays are supported')
			if decl in self.parameters: self.fail(target, 'indexed writes through array parameters are not supported yet')
			index = self.literal(target['index'])
			if index < 0 or index >= len(decl['value']['items']): self.fail(target, 'array index is out of bounds')
			return self.address(base) + 1 + index
		else: self.fail(target, 'unsupported assignment target')

	def store(self, target):
		self.emit(f'\tsta ${self.byte_target_address(target):04X}')

	def constant_number(self, decl, node, active=None):
		active = set() if active is None else active
		if decl['symbol'] in active:
			self.fail(node, f"circular constant '{decl['name']}'")
		active.add(decl['symbol'])

		def evaluate(value):
			if value is None: self.fail(node, f"constant '{decl['name']}' needs an initializer")
			kind = value['kind']
			if kind == 'literal': return self.literal(value)
			if kind == 'name':
				other = self.symbols[value['symbol']]
				if not other.get('constant'): self.fail(node, 'constant expression requires constant values')
				return self.constant_number(other, node, active)
			if kind == 'unary' and value['operator'] in ('+', '-'):
				result = evaluate(value['operand'])
				return -result if value['operator'] == '-' else result
			if kind == 'binary' and value['operator'] in ('+', '-', '*', '/', '%'):
				left, right = evaluate(value['left']), evaluate(value['right'])
				op = value['operator']
				if op == '+': return left + right
				if op == '-': return left - right
				if op == '*': return left * right
				if not right: self.fail(node, 'division by zero in constant expression')
				quotient = (abs(left) // abs(right)) * (-1 if (left < 0) != (right < 0) else 1)
				return quotient if op == '/' else left - quotient * right
			self.fail(node, f"unsupported constant expression for '{decl['name']}'")

		try:
			return evaluate(decl.get('value'))
		finally:
			active.remove(decl['symbol'])

	def assembly_constant(self, decl, node):
		number = self.constant_number(decl, node)
		type_name = canonical(decl['type'])
		if type_name in ('u8', 's8', 'p8', 'c8', 'b8', 'f8'):
			return f'${number & 0xFF:02X}'
		if type_name in ('u16', 's16', 'p16'):
			return f'${number & 0xFFFF:04X}'
		self.fail(node, f"inline assembly constant '{decl['name']}' must be numeric or character")

	def assembly(self, node):
		for line in node['body'].splitlines():
			quote = None
			escaped = False
			comment_start = len(line)
			for i, char in enumerate(line):
				if escaped:
					escaped = False
				elif quote and char == '\\':
					escaped = True
				elif quote and char == quote:
					quote = None
				elif not quote and char in ('"', "'"):
					quote = char
				elif not quote and char == ';':
					comment_start = i
					break
			code, comment = line[:comment_start], line[comment_start:]
			instruction = re.match(r'^(\s*(?:[A-Za-z_][A-Za-z_0-9]*:\s*)?\S+)(.*)$', code)
			if not instruction:
				if comment: self.emit(comment)
				continue
			operands = instruction.group(2)
			def replace(match):
				name = match.group(0)
				if name[0] in ('"', "'"):
					return name
				if name.lower() in ('x', 'y') and operands[:match.start()].rstrip().endswith(','):
					return name
				decl = self.locals.get(name.lower())
				if decl is None: return name
				if decl.get('constant'):
					return self.assembly_constant(decl, node)
				return f'${self.address(decl):04X}'
			code = instruction.group(1) + re.sub(
				r'''"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|(?<![\w$])[A-Za-z_][A-Za-z_0-9]*''',
				replace, operands)
			if code.strip() or comment:
				self.emit(code + comment)

	def statement(self, node):
		kind = node['kind']
		if kind == 'declaration':
			if node['constant'] or node['value'] is None: return
			decl_type = canonical(node['type'])
			value = node['value']
			if decl_type == 'arr' and value['kind'] == 'list' and canonical(node['element_type']) in ('u8', 's8', 'c8', 'b8', 'p8', 'f8'):
				self.emit(f'\tlda #${len(value["items"]):02X}', f'\tsta ${self.address(node):04X}')
				for i, item in enumerate(value['items']):
					self.load(item)
					self.emit(f'\tsta ${self.address(node) + i + 1:04X}')
			elif decl_type in ('u8', 's8', 'c8', 'b8', 'p8', 'f8'):
				self.load(value)
				self.emit(f'\tsta ${self.address(node):04X}')
			elif decl_type in ('u16', 's16', 'p16'):
				for byte in range(2):
					if byte and value.get('conversion', {}).get('kind') == 'zero_extend': self.emit('\tlda #$00')
					else: self.load(value, byte)
					self.emit(f'\tsta ${self.address(node) + byte:04X}')
			else: self.fail(node, f'initialization of {decl_type} is not supported yet')
		elif kind == 'assignment':
			if node['target'].get('inferred_type') in ('u16', 's16', 'p16'): self.fail(node, '16-bit assignment is not supported yet')
			if node['operator'] == '-=':
				if node['target'].get('inferred_type') == 'p8':
					self.fail(node, 'fixed-point compound assignment is not supported yet')
				self.load(node['target'])
				self.emit('\tpha')
				self.load(node['value'])
				self.emit(f'\tsta ${self.scratch:02X}', '\tpla', '\tcld', '\tsec', f'\tsbc ${self.scratch:02X}')
			elif node['operator'] == '=': self.load(node['value'])
			else: self.fail(node, f"assignment operator {node['operator']} is not supported yet")
			self.store(node['target'])
		elif kind == 'expression_statement': self.call(node['expression'])
		elif kind == 'asm': self.assembly(node)
		elif kind == 'return':
			if self.return_label is None: self.fail(node, 'return outside function')
			if self.return_type not in ('void', 'u8', 's8', 'p8', 'c8', 'b8', 'f8'):
				self.fail(node, 'only 8-bit return values are supported yet')
			if node['value'] is not None: self.load(node['value'])
			self.emit(f'\tjmp {self.return_label}')
		elif kind == 'if':
			end = self.label('if_end')
			for branch in node['branches']:
				next_label, body_label = self.label('if_next'), self.label('if_body')
				self.load(branch['condition'])
				self.emit('\tcmp #$00', f'\tbne {body_label}', f'\tjmp {next_label}', body_label + ':')
				for child in branch['body']: self.statement(child)
				self.emit(f'\tjmp {end}', next_label + ':')
			if node['else'] is not None:
				for child in node['else']: self.statement(child)
			self.emit(end + ':')
		elif kind == 'while':
			start, body, end = self.label('while_start'), self.label('while_body'), self.label('while_end')
			self.emit(start + ':')
			self.load(node['condition'])
			self.emit('\tcmp #$00', f'\tbne {body}', f'\tjmp {end}', body + ':')
			for child in node['body']: self.statement(child)
			self.emit(f'\tjmp {start}', end + ':')
		else: self.fail(node, f'{kind} statements are not supported yet')

	def generate(self):
		functions = [n for n in self.tree['body'] if n['kind'] == 'function']
		globals_by_name = {n['name'].lower(): n for n in self.tree['body'] if n['kind'] == 'declaration'}
		self.parameters = [p for f in functions for p in f['parameters']]
		self.locals = dict(globals_by_name)
		self.emit('; Generated by WhizLang; requires a ca65 CODE segment.', '.setcpu "6502"', '.segment "CODE"', '.export wl_entry', 'wl_entry:', '\tcld')
		for node in self.tree['body']:
			if node['kind'] != 'function': self.statement(node)
		self.emit('\trts')
		for function in functions:
			self.locals = dict(globals_by_name)
			for param in function['parameters']: self.locals[param['name'].lower()] = param
			def locals_in(value):
				if isinstance(value, dict):
					if value.get('kind') == 'declaration': self.locals[value['name'].lower()] = value
					for child in value.values(): locals_in(child)
				elif isinstance(value, list):
					for child in value: locals_in(child)
			locals_in(function['body'])
			self.return_label = self.label('return')
			self.return_type = canonical(function['return_type'] or 'void')
			self.emit(f"wl_fn_{function['symbol']}:")
			for node in function['body']: self.statement(node)
			self.emit(self.return_label + ':', '\trts')
		self.lines.extend(self.data)
		return '\n'.join(self.lines) + '\n'


def generate(tree):
	return Generator(tree).generate()


def main():
	cli = argparse.ArgumentParser(description='Generate a ca65 module from WhizLang source.')
	cli.add_argument('source', type=Path)
	cli.add_argument('-o', '--output', type=Path)
	args = cli.parse_args()
	try:
		tree, warnings = analyze_tree(parse_file(args.source))
		assembly = generate(tree)
		for warning in warnings: print(f'warning: {warning}', file=sys.stderr)
		if args.output: args.output.write_text(assembly, encoding='ascii')
		else: print(assembly, end='')
	except (OSError, UnicodeError, ValueError) as error:
		cli.exit(1, f'{cli.prog}: {error}\n')


if __name__ == '__main__': main()
