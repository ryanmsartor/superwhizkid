# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Resolve names in the WhizLang parser's syntax tree."""

import argparse
import json
from pathlib import Path

try:
	from .parser import parse, parse_file
except ImportError:
	from parser import parse, parse_file


class SemanticError(ValueError):
	"""A name-resolution error with its source location."""


ALIASES = {'byte': 'u8', 'sbyte': 's8', 'word': 'u16', 'sword': 's16',
	'char': 'c8', 'bool': 'b8', 'field': 'f8', 'point8': 'p8', 'point': 'p16',
	'array': 'arr', 'string': 'str', 'g64': 'glyph', 't128': 'tile', 'bmp': 'bitmap'}


def canonical(name):
	return ALIASES.get(name, name)


class Resolver:
	def __init__(self):
		self.globals = {}
		self.functions = {}
		self.counter = 0

	def fail(self, node, message):
		loc = node.get('location', {'line': 1, 'column': 1})
		prefix = f"{loc['source']}: " if loc.get('source') else ''
		raise SemanticError(f"{prefix}{message} at line {loc['line']}, column {loc['column']}")

	def declare(self, table, node, category):
		name = node['name'].lower()
		if name in table:
			self.fail(node, f"duplicate {category} '{node['name']}'")
		self.counter += 1
		node['symbol'] = f's{self.counter}'
		table[name] = node

	def children(self, node):
		kind = node['kind']
		if kind == 'if':
			return [b['body'] for b in node['branches']] + ([node['else']] if node['else'] is not None else [])
		if kind in ('while', 'for', 'function'):
			return [node['body']]
		return []

	def collect(self, body):
		for node in body:
			kind = node['kind']
			if kind == 'function':
				name = node['name'].lower()
				sig = tuple((canonical(p['type']), canonical(p['element_type']) if p['element_type'] else None) for p in node['parameters'])
				group = self.functions.setdefault(name, {})
				if sig in group:
					self.fail(node, f"duplicate function overload '{node['name']}'")
				self.counter += 1
				node['symbol'] = f's{self.counter}'
				group[sig] = node
			elif kind == 'declaration' and 'temp' not in node['modifiers']:
				self.declare(self.globals, node, 'variable')
			for child in self.children(node):
				self.collect(child)

	def lookup(self, name, scopes):
		key = name.lower()
		for scope in reversed(scopes):
			if key in scope:
				return scope[key]
		return self.globals.get(key)

	def expression(self, node, scopes):
		if node is None:
			return None
		kind = node['kind']
		if kind == 'name':
			decl = self.lookup(node['name'], scopes)
			if decl is None:
				self.fail(node, f"unknown name '{node['name']}'")
			node['symbol'] = decl['symbol']
			return decl
		if kind == 'conversion':
			self.expression(node['value'], scopes)
			return {'type': node['target_type'], 'element_type': node.get('target_element_type')}
		if kind == 'index':
			base = self.expression(node['base'], scopes)
			index = node['index']
			if base and canonical(base['type']) in ('s8', 's16') and index['kind'] == 'name' and index['name'].lower() == 'abs':
				node['access'] = 'abs'
				return {'type': 'u8' if canonical(base['type']) == 's8' else 'u16'}
			if base and canonical(base['type']) in ('tile', 'sprite') and index['kind'] == 'name' and index['name'].lower() in ('selector', 'sel', 'plane_zero', 'plane_one', 'p0', 'p1'):
				name = index['name'].lower()
				node['access'] = {'p0': 'plane_zero', 'p1': 'plane_one', 'sel': 'selector'}.get(name, name)
				return {'type': 'u8' if node['access'] == 'selector' else 'u16'}
			if base and canonical(base['type']) == 'tile' and index['kind'] == 'name' and index['name'].lower() in ('g0', 'g1'):
				node['access'] = index['name'].lower()
				return {'type': 'glyph'}
			if base and index['kind'] == 'name' and index['name'].lower() in ('g0', 'g1'):
				node['access'] = index['name'].lower()
				return {'type': 'glyph'}
			if base and canonical(base['type']) == 'bitmap' and index['kind'] == 'name' and index['name'].lower() in ('width', 'height'):
				node['access'] = index['name'].lower()
				return {'type': 'u8'}
			if (base is None or canonical(base['type']) in ('str', 'arr')) and index['kind'] == 'name' and index['name'].lower() == 'len':
				node['access'] = 'length'
				return {'type': 'u8'}
			if (base is None or canonical(base['type']) not in ('arr', 'str', 'f8')) and index['kind'] == 'name' and index['name'].lower() in ('lo', 'mid', 'hi'):
				node['access'] = index['name'].lower()
				return {'type': 'u8'}
			if base and canonical(base['type']) == 'f8' and index['kind'] == 'name':
				field = base.get('_fields', {}).get(index['name'].lower())
				if field is None:
					if self.lookup(index['name'], scopes) is not None:
						self.expression(index, scopes)
						return None
					self.fail(index, f"unknown field '{index['name']}' in '{base['name']}'")
				index['symbol'] = field['symbol']
				node['access'] = 'field'
				return field
			self.expression(index, scopes)
			if base and canonical(base['type']) == 'arr' and base.get('element_type'):
				return {'type': base['element_type']}
			if base and canonical(base['type']) in ('glyph', 'tile'):
				return {'type': 'u8'}
			return None
		if kind == 'call':
			callee = node['callee']
			if callee['kind'] != 'name':
				self.fail(node, 'expected function name')
			name = callee['name'].lower()
			args = node['arguments']
			if name in self.functions:
				candidates = [f for sig, f in self.functions[name].items() if len(sig) == len(args)]
				if not candidates:
					self.fail(callee, f"no overload of '{callee['name']}' takes {len(args)} arguments")
				callee['candidates'] = [f['symbol'] for f in candidates]
			else:
				self.fail(callee, f"unknown function '{callee['name']}'")
			for arg in args:
				self.expression(arg, scopes)
		elif kind == 'binary':
			self.expression(node['left'], scopes)
			self.expression(node['right'], scopes)
		elif kind == 'unary':
			self.expression(node['operand'], scopes)
		elif kind == 'list':
			for item in node['items']:
				if item['kind'] == 'named_value':
					self.expression(item['value'], scopes)
				else:
					self.expression(item, scopes)
		return None

	def fields(self, node):
		value = node['value']
		if canonical(node['type']) != 'f8' or not value or value['kind'] != 'list':
			return
		fields = {}
		for item in value['items']:
			if item['kind'] == 'named_value':
				item['type'] = 'b1'
				item.setdefault('location', node['location'])
				self.declare(fields, item, 'field')
		node['_fields'] = fields

	def resolve_block(self, body, scopes):
		local = {}
		scopes = scopes + [local]
		for node in body:
			kind = node['kind']
			if kind == 'declaration':
				if 'temp' in node['modifiers']:
					self.declare(local, node, 'temporary variable')
					self.fields(node)
				self.expression(node['value'], scopes)
			elif kind == 'function':
				params = {}
				for parameter in node['parameters']:
					self.declare(params, parameter, 'parameter')
				self.resolve_block(node['body'], scopes + [params])
			elif kind == 'asm':
				bindings = dict(self.globals)
				for scope in scopes: bindings.update(scope)
				node['bindings'] = {name: decl['symbol'] for name, decl in bindings.items()}
			elif kind in ('assignment', 'update'):
				self.expression(node['target'], scopes)
				if kind == 'assignment': self.expression(node['value'], scopes)
			elif kind == 'expression_statement': self.expression(node['expression'], scopes)
			elif kind == 'return': self.expression(node['value'], scopes)
			elif kind == 'while':
				self.expression(node['condition'], scopes)
				self.resolve_block(node['body'], scopes)
			elif kind == 'if':
				for branch in node['branches']:
					self.expression(branch['condition'], scopes)
					self.resolve_block(branch['body'], scopes)
				if node['else'] is not None: self.resolve_block(node['else'], scopes)
			elif kind == 'for':
				iteration = node['iterable']
				if iteration['kind'] == 'range':
					self.expression(iteration['start'], scopes)
					self.expression(iteration['end'], scopes)
				else: self.expression(iteration, scopes)
				iterator = {'name': node['iterator'], 'type': 'u8', 'location': node['location']}
				iteration_scope = {}
				self.declare(iteration_scope, iterator, 'iterator')
				node['iterator_symbol'] = iterator['symbol']
				self.resolve_block(node['body'], scopes + [iteration_scope])

	def resolve(self, tree):
		for node in tree['body']:
			if node['kind'] == 'import':
				self.fail(node, 'imports require file-based parsing')
		interrupts = {}
		def reject_nested(body):
			for node in body:
				for child in self.children(node):
					for nested in child:
						if nested.get('interrupt'): self.fail(nested, 'interrupt handlers must be top-level functions')
					reject_nested(child)
		reject_nested(tree['body'])
		for node in tree['body']:
			if node.get('interrupt'):
				kind = node['interrupt']
				if kind in interrupts: self.fail(node, f'duplicate {kind} handler')
				if node['parameters'] or canonical(node['return_type'] or 'void') != 'void':
					self.fail(node, f'{kind} handler must have no parameters and return void')
				interrupts[kind] = node
		self.collect(tree['body'])
		for name, node in self.globals.items():
			if name in self.functions:
				self.fail(node, f"variable '{node['name']}' conflicts with a function")
		for node in self.globals.values(): self.fields(node)
		self.resolve_block(tree['body'], [])
		def clean(value):
			if isinstance(value, dict):
				value.pop('_fields', None)
				for child in value.values(): clean(child)
			elif isinstance(value, list):
				for child in value: clean(child)
		clean(tree)
		return tree


def resolve(tree):
	return Resolver().resolve(tree)


def main():
	cli = argparse.ArgumentParser(description='Resolve WhizLang names and print the annotated syntax tree.')
	cli.add_argument('source', type=Path)
	args = cli.parse_args()
	try:
		print(json.dumps(resolve(parse_file(args.source)), indent=2))
	except (OSError, UnicodeError, ValueError) as error:
		cli.exit(1, f'{cli.prog}: {error}\n')


if __name__ == '__main__':
	main()
