# Copyright (c) 2026 Ry
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""Parse a WhizLang subset into a JSON-friendly AST."""

import argparse
import json
import re
from functools import wraps
from pathlib import Path

try:
	from .lexer import Lexer, TokenType
except ImportError:
	from lexer import Lexer, TokenType


class ParseError(ValueError):
	"""A syntax error with its source location."""


TYPES = set('arr array b1 b8 bcd24 bitmap bmp bool byte c8 char f8 field g64 glyph p8 p16 point point8 s8 s16 sbyte str string sword sprite t128 tile u8 u16 void word'.split())
MODIFIERS = {'const': 'const', 'zp': 'zeropage', 'zeropage': 'zeropage',
	'temp': 'temp', 't': 'temp', 'local': 'temp', 'scratch': 'temp'}
PRECEDENCE = {
	'||': 1, '&&': 2, '|': 3, '&': 4,
	'==': 5, '!=': 5, '<>': 5, '<': 5, '>': 5, '<=': 5, '>=': 5,
	'<<': 6, '>>': 6, '+': 7, '-': 7, '*': 8, '/': 8, '%': 8,
}


def located(method):
	@wraps(method)
	def wrapper(self, *args, **kwargs):
		token = self.token
		result = method(self, *args, **kwargs)
		result.setdefault('location', {'line': token.line, 'column': token.column})
		return result
	return wrapper


class Parser:
	def __init__(self, source):
		self.source = source
		self.tokens = Lexer(source, raise_errors=True).lex()
		self.pos = 0
		self.current_function = None

	@property
	def token(self):
		return self.tokens[self.pos]

	def error(self, message):
		token = self.token
		raise ParseError(f'{message} at line {token.line}, column {token.column} (found {token.text!r})')

	def accept(self, text):
		if self.token.text.lower() == text:
			self.pos += 1
			return True
		return False

	def expect(self, text):
		if not self.accept(text):
			self.error(f'expected {text!r}')

	def name(self):
		if self.token.kind != TokenType.IDENTIFIER:
			self.error('expected identifier')
		name = self.token.text
		self.pos += 1
		return name

	def newlines(self):
		while self.token.kind == TokenType.NEWLINE:
			self.pos += 1

	def line_end(self):
		if self.token.kind not in (TokenType.NEWLINE, TokenType.EOF):
			self.error('expected end of statement')
		self.newlines()

	def parse(self):
		self.newlines()
		body = []
		while self.token.kind != TokenType.EOF:
			if self.token.text.lower() == 'import':
				start = self.token
				self.pos += 1
				if self.token.kind not in (TokenType.STRING, TokenType.IMPORT_PATH):
					self.error('expected import path')
				path = self.token.value
				self.pos += 1
				self.line_end()
				body.append({'kind': 'import', 'path': path,
					'location': {'line': start.line, 'column': start.column}})
			else:
				body.append(self.statement())
		return {'kind': 'program', 'body': body}

	@located
	def declaration(self, parameter=False):
		modifiers = []
		while self.token.kind == TokenType.KEYWORD and self.token.text.lower() in MODIFIERS:
			modifier = MODIFIERS[self.token.text.lower()]
			if modifier in modifiers:
				self.error(f'duplicate {modifier} modifier')
			modifiers.append(modifier)
			self.pos += 1
		if self.token.kind != TokenType.KEYWORD or self.token.text.lower() not in TYPES or self.token.text.lower() == 'void':
			self.error('expected data type in declaration')
		type_name = self.token.text.lower()
		self.pos += 1
		element_type = None
		if type_name in ('arr', 'array'):
			if self.token.kind != TokenType.KEYWORD or self.token.text.lower() not in TYPES or self.token.text.lower() == 'void':
				self.error('expected array element type')
			element_type = self.token.text.lower()
			self.pos += 1
		name = self.name()
		placement = self.expression() if not parameter and self.accept('@') else None
		value = None
		if not parameter and self.accept('='):
			if type_name in ('bitmap', 'bmp') and self.token.text == '[': value = self.bitmap_literal()
			elif type_name == 'sprite' and self.token.text == '[': value = self.sprite_literal()
			elif type_name in ('tile', 't128') and self.token.text == '[': value = self.tile_literal()
			elif type_name in ('glyph', 'g64') and self.token.text == '[': value = self.glyph_literal()
			elif type_name in ('arr', 'array') and element_type in ('tile', 't128', 'glyph', 'g64', 'sprite') and self.token.text == '[': value = self.graphic_array_literal(element_type)
			else: value = self.expression()
		result = {'kind': 'declaration', 'name': name, 'type': type_name,
			'element_type': element_type, 'constant': 'const' in modifiers, 'modifiers': modifiers, 'value': value}
		if placement is not None: result['placement'] = placement
		return result

	@located
	def statement(self):
		word = self.token.text.lower()
		if word in ('f', 'func'):
			if self.current_function is not None:
				name, line = self.current_function
				self.error(f"expected endfunc for function '{name}' declared at line {line} before the next function")
			start_line = self.token.line
			self.pos += 1
			self.newlines()
			interrupt = None
			if self.token.text.lower() in ('irq', 'nmi'):
				interrupt = self.token.text.lower()
				self.pos += 1
				self.newlines()
			return_type = None
			if self.token.text.lower() in TYPES:
				return_type = self.token.text.lower()
				self.pos += 1
				self.newlines()
			name = self.name()
			self.newlines()
			self.expect('(')
			self.newlines()
			parameters = []
			if not self.accept(')'):
				while True:
					parameters.append(self.declaration(parameter=True))
					self.newlines()
					if self.accept(')'):
						break
					self.expect(',')
					self.newlines()
			self.newlines()
			self.expect(':')
			self.line_end()
			self.current_function = (name, start_line)
			try:
				body = self.block(('endf', 'endfunc'))
			finally:
				self.current_function = None
			self.pos += 1
			self.line_end()
			result = {'kind': 'function', 'name': name, 'return_type': return_type, 'parameters': parameters, 'body': body}
			if interrupt: result['interrupt'] = interrupt
			return result
		if word == 'if':
			branches = []
			while True:
				self.pos += 1
				condition = self.expression(multiline=True)
				self.expect(':')
				self.line_end()
				branches.append({'condition': condition, 'body': self.block(('elif', 'else', 'endif', 'fi'))})
				if self.token.text.lower() != 'elif':
					break
			otherwise = None
			if self.accept('else'):
				self.accept(':')
				self.line_end()
				otherwise = self.block(('endif', 'fi'))
			if not self.accept('endif'): self.expect('fi')
			self.line_end()
			return {'kind': 'if', 'branches': branches, 'else': otherwise}
		if word == 'while':
			self.pos += 1
			condition = self.expression(multiline=True)
			self.expect(':')
			self.line_end()
			body = self.block(('done', 'endwhile'))
			self.pos += 1
			self.line_end()
			return {'kind': 'while', 'condition': condition, 'body': body}
		if word == 'for':
			self.pos += 1
			self.newlines()
			iterator = self.name()
			self.newlines()
			self.expect('in')
			start = self.expression(multiline=True)
			if self.accept('..'):
				end = self.expression(multiline=True)
				iterable = {'kind': 'range', 'start': start, 'end': end}
			else:
				iterable = start
			self.expect(':')
			self.line_end()
			body = self.block(('done', 'endfor'))
			self.pos += 1
			self.line_end()
			return {'kind': 'for', 'iterator': iterator, 'iterable': iterable, 'body': body}
		if self.token.kind == TokenType.ASM_BLOCK:
			result = {'kind': 'asm', 'body': self.token.value}
			self.pos += 1
		elif word == 'return':
			self.pos += 1
			value = None if self.token.kind in (TokenType.NEWLINE, TokenType.EOF) else self.expression()
			result = {'kind': 'return', 'value': value}
		elif word in MODIFIERS or word in TYPES:
			result = self.declaration()
		else:
			target = self.expression()
			if self.token.text in ('++', '--'):
				if target['kind'] not in ('name', 'index'):
					self.error('expected increment or decrement target')
				result = {'kind': 'update', 'target': target, 'operator': self.token.text}
				self.pos += 1
			elif self.token.text in ('=', '+=', '-=', '*=', '/=', '%=', '&=', '|=', '<<=', '>>='):
				if target['kind'] not in ('name', 'index'):
					self.error('expected assignment target')
				op = self.token.text
				self.pos += 1
				result = {'kind': 'assignment', 'target': target, 'operator': op, 'value': self.expression()}
			elif target['kind'] == 'call':
				result = {'kind': 'expression_statement', 'expression': target}
			else:
				self.error('expected assignment or function call')
		self.line_end()
		return result

	def block(self, endings):
		body = []
		self.newlines()
		while self.token.text.lower() not in endings:
			if self.token.kind == TokenType.EOF:
				if self.current_function is not None and 'endfunc' in endings:
					name, line = self.current_function
					self.error(f"expected endfunc for function '{name}' declared at line {line}")
				self.error('expected ' + ' or '.join(endings))
			body.append(self.statement())
		return body

	def graphic_array_literal(self, element_type):
		token = self.token
		self.expect('[')
		items = []
		self.newlines()
		while not self.accept(']'):
			if self.token.kind == TokenType.EOF: self.error("expected ']'")
			if self.token.text == '[':
				item_token = self.token
				item = self.glyph_literal() if element_type in ('glyph', 'g64') else self.sprite_literal() if element_type == 'sprite' else self.tile_literal()
				item['location'] = {'line': item_token.line, 'column': item_token.column}
			else: item = self.expression()
			items.append(item)
			self.accept(',')
			self.newlines()
		return {'kind': 'list', 'items': items, 'location': {'line': token.line, 'column': token.column}}

	def check_visual_characters(self, width, height, glyph=False):
		"""Locate invalid pixels in recognizable, one-row-per-line visual data."""
		start = self.token.offset
		end = self.pos
		while self.tokens[end].kind != TokenType.EOF and self.tokens[end].text != ']':
			end += 1
		# A glyph can contain eight packed bytes that resemble visual rows.
		# Preserve that valid interpretation before diagnosing pixel characters.
		if glyph:
			items = [token for token in self.tokens[self.pos:end]
				if token.kind != TokenType.NEWLINE and token.text != ',']
			if len(items) == 8 and all(token.kind in (TokenType.INTEGER, TokenType.HEX_INTEGER,
				TokenType.BINARY_INTEGER, TokenType.TILE_ROW, TokenType.GLYPH_ROW) and
				(isinstance(token.value, int) and 0 <= token.value <= 255 or
				 token.text.isdigit() and int(token.text) <= 255) for token in items): return
		end = self.tokens[end].offset
		text = self.source[start:end]
		# Blank comments without shifting offsets, including multi-line comments.
		text = re.sub(r';\([\s\S]*?\)|;[^\r\n]*',
			lambda match: re.sub(r'[^\r\n]', ' ', match.group()), text)
		allowed = '01.#' if glyph else '0123.'
		candidates = []
		offset = 0
		for line in text.splitlines(keepends=True):
			stripped = line.strip()
			if len(stripped) == width + 1 and stripped.endswith(','): stripped = stripped[:-1]
			if width - 1 <= len(stripped) <= width + 1 and not any(c.isspace() for c in stripped):
				leading = len(line) - len(line.lstrip())
				candidates.append((stripped, start + offset + leading))
			offset += len(line)
		# Require a complete set of rows and strong evidence of visual pixels;
		# packed bytes can otherwise look like an invalid glyph row.
		if len(candidates) != height: return
		valid = sum(len(row) == width and all(c in allowed for c in row) for row, _ in candidates)
		if not valid and not (height == 1 and sum(c in allowed for c in candidates[0][0]) >= width - 1): return
		for row_number, (row, row_offset) in enumerate(candidates, 1):
			for column, char in enumerate(row, 1):
				if char not in allowed:
					absolute = row_offset + column - 1
					line = self.source.count('\n', 0, absolute) + 1
					source_column = absolute - self.source.rfind('\n', 0, absolute)
					raise ParseError(f'invalid graphics character {char!r} at row {row_number}, column {column} at line {line}, column {source_column}')

	def bitmap_literal(self):
		self.expect('[')
		self.newlines()
		dimensions = []
		dimension_tokens = []
		for _ in range(2):
			token = self.token
			if token.kind not in (TokenType.INTEGER, TokenType.HEX_INTEGER, TokenType.BINARY_INTEGER) or not isinstance(token.value, int):
				self.error('bitmap dimensions must be integer literals')
			dimensions.append(token.value)
			dimension_tokens.append(token)
			self.pos += 1
			self.accept(',')
			self.newlines()
		width, height = dimensions
		if width < 8 or width > 248 or width % 8 or not 1 <= height <= 255:
			token = dimension_tokens[0 if width < 8 or width > 248 or width % 8 else 1]
			raise ParseError('bitmap width must be 8–248 and a multiple of 8; height must be 1–255'
				f' at line {token.line}, column {token.column} (found {token.text!r})')
		self.check_visual_characters(width, height)
		items = []
		while not self.accept(']'):
			if self.token.kind == TokenType.EOF: self.error("expected ']'")
			items.append(self.token)
			self.pos += 1
			self.accept(',')
			self.newlines()
		if len(items) == height and all(t.kind in (TokenType.TILE_ROW, TokenType.INTEGER) and len(t.text) == width and all(c in '0123.' for c in t.text) for t in items):
			return {'kind': 'bitmap', 'width': width, 'height': height,
				'rows': [t.text.replace('.', '0') for t in items]}
		count = 2 * (width // 8) * height
		if len(items) != count: self.error(f'bitmap requires {height} visual rows or {count} packed bytes')
		packed = []
		for token in items:
			if token.kind not in (TokenType.INTEGER, TokenType.HEX_INTEGER, TokenType.BINARY_INTEGER, TokenType.TILE_ROW):
				self.error('bitmap packed data must contain byte literals')
			value = int(token.text) if token.kind == TokenType.TILE_ROW and token.text.isdigit() else token.value
			if not isinstance(value, int) or not 0 <= value <= 255: self.error('bitmap packed values must be bytes')
			packed.append(value)
		return {'kind': 'bitmap', 'width': width, 'height': height, 'packed': packed}

	def sprite_literal(self):
		self.expect('[')
		self.newlines()
		self.check_visual_characters(16, 16)
		items = []
		while not self.accept(']'):
			if self.token.kind == TokenType.EOF: self.error("expected ']'")
			items.append(self.token)
			self.pos += 1
			self.accept(',')
			self.newlines()
		if len(items) == 16 and all(t.kind in (TokenType.TILE_ROW, TokenType.INTEGER) and len(t.text) == 16 and all(c in '0123.' for c in t.text) for t in items):
			return {'kind': 'sprite', 'rows': [t.text.replace('.', '0') for t in items]}
		if len(items) != 64: self.error('sprite requires 16 visual rows or 64 packed bytes')
		packed = []
		for token in items:
			if token.kind not in (TokenType.INTEGER, TokenType.HEX_INTEGER, TokenType.BINARY_INTEGER, TokenType.TILE_ROW): self.error('sprite packed data must contain byte literals')
			value = int(token.text) if token.kind == TokenType.TILE_ROW and token.text.isdigit() else token.value
			if not isinstance(value, int) or not 0 <= value <= 255: self.error('sprite packed values must be bytes')
			packed.append({'kind': 'literal', 'type': token.kind.value.lower(), 'value': value, 'location': {'line': token.line, 'column': token.column}})
		return {'kind': 'sprite', 'packed': packed}

	def tile_literal(self):
		self.expect('[')
		self.newlines()
		self.check_visual_characters(8, 8)
		packed = self.packed_graphic('tile')
		if packed:
			values = self.graphic_bytes(16, 'tile')
			return {'kind': 'tile', 'packed': values}
		rows = []
		self.newlines()
		while not self.accept(']'):
			token = self.token
			row = token.value if token.kind == TokenType.TILE_ROW else token.text
			if token.kind not in (TokenType.TILE_ROW, TokenType.INTEGER) or len(row) != 8 or any(c not in '0123' for c in row):
				self.error('expected eight tile pixels using 0-3 or dots')
			rows.append(row)
			self.pos += 1
			self.accept(',')
			self.newlines()
		if len(rows) != 8:
			self.error('expected eight tile rows')
		return {'kind': 'tile', 'rows': rows}

	def glyph_literal(self):
		self.expect('[')
		self.newlines()
		self.check_visual_characters(8, 8, glyph=True)
		packed = self.packed_graphic('glyph')
		if packed:
			values = self.graphic_bytes(8, 'glyph')
			return {'kind': 'glyph', 'packed': values}
		rows = []
		self.newlines()
		while not self.accept(']'):
			token = self.token
			row = token.value if token.kind == TokenType.GLYPH_ROW else token.text[1:] if token.kind == TokenType.BINARY_INTEGER and token.text.startswith('%') else token.text
			if token.kind not in (TokenType.GLYPH_ROW, TokenType.INTEGER, TokenType.BINARY_INTEGER) or len(row) != 8 or any(bit not in '01' for bit in row):
				self.error('expected eight binary or dot-and-hash pixels in glyph row')
			rows.append(row)
			self.pos += 1
			self.accept(',')
			self.newlines()
		if len(rows) != 8: self.error('expected eight glyph rows')
		return {'kind': 'glyph', 'rows': rows}

	def packed_graphic(self, type_name):
		index = self.pos
		items = []
		while self.tokens[index].kind != TokenType.EOF and self.tokens[index].text != ']':
			token = self.tokens[index]
			if token.kind != TokenType.NEWLINE and token.text != ',': items.append(token)
			index += 1
		if type_name == 'tile' and len(items) != 8: return True
		return not all((token.kind in (TokenType.GLYPH_ROW, TokenType.TILE_ROW, TokenType.INTEGER)
			and len(token.text) == 8 and all(c in ('01.#' if type_name == 'glyph' else '0123.') for c in token.text))
			or (type_name == 'glyph' and token.kind == TokenType.BINARY_INTEGER and len(token.text) == 9)
			for token in items)

	def graphic_bytes(self, count, type_name):
		values = []
		while len(values) < count:
			self.newlines()
			token = self.token
			if token.kind not in (TokenType.INTEGER, TokenType.HEX_INTEGER, TokenType.BINARY_INTEGER, TokenType.TILE_ROW, TokenType.GLYPH_ROW):
				self.error(f'packed {type_name} literal requires {count} byte values')
			if token.kind == TokenType.INTEGER and len(token.text.replace('_', '')) > 3:
				self.error('packed decimal byte literals have at most three digits')
			value = int(token.text) if token.kind in (TokenType.TILE_ROW, TokenType.GLYPH_ROW) and token.text.isdigit() else token.value
			if not isinstance(value, int) or not 0 <= value <= 255:
				self.error(f'packed {type_name} values must be bytes from 0 to 255')
			values.append({'kind': 'literal', 'type': token.kind.value.lower(), 'value': value,
				'location': {'line': token.line, 'column': token.column}})
			self.pos += 1
			if len(values) < count:
				self.newlines()
				self.accept(',')
		self.newlines()
		if self.token.text != ']': self.error(f'packed {type_name} literal accepts exactly {count} bytes')
		self.expect(']')
		return values

	@located
	def expression(self, minimum=0, multiline=False):
		if multiline:
			self.newlines()
		token = self.token
		grouped = False
		if token.text.lower() in ('-', '+', '@', '!', 'not'):
			self.pos += 1
			left = {'kind': 'unary', 'operator': '!' if token.text.lower() == 'not' else token.text,
				'operand': self.expression(9, multiline)}
		elif token.kind in (TokenType.INTEGER, TokenType.HEX_INTEGER, TokenType.BINARY_INTEGER, TokenType.BCD_INTEGER, TokenType.FIXED_POINT, TokenType.STRING, TokenType.CHARACTER) or token.text.lower() in ('true', 'false'):
			self.pos += 1
			left = {'kind': 'literal', 'type': token.kind.value.lower(), 'value': token.value}
			if token.kind == TokenType.HEX_INTEGER and len(token.text.removeprefix('$').removeprefix('0x').removeprefix('0X').replace('_', '')) == 6:
				left['packed_bcd'] = True
		elif token.kind == TokenType.IDENTIFIER:
			left = {'kind': 'name', 'name': self.name()}
		elif self.accept('('):
			left = self.expression(multiline=True)
			self.expect(')')
			grouped = True
		elif self.accept('['):
			items = []
			self.newlines()
			while not self.accept(']'):
				if self.token.kind == TokenType.EOF:
					self.error("expected ']'")
				if self.token.kind == TokenType.IDENTIFIER and self.tokens[self.pos + 1].text == '=':
					name = self.name()
					self.expect('=')
					self.newlines()
					items.append({'kind': 'named_value', 'name': name, 'value': self.expression()})
				else:
					items.append(self.expression())
				self.accept(',')
				self.newlines()
			left = {'kind': 'list', 'items': items}
		else:
			self.error('expected expression')
		left.setdefault('location', {'line': token.line, 'column': token.column})
		while True:
			if multiline:
				self.newlines()
			if self.accept('['):
				self.newlines()
				if self.token.text.lower() in TYPES and (self.tokens[self.pos + 1].text == ']' or self.token.text.lower() in ('arr', 'array')):
					if grouped: self.error('conversion operand cannot be a parenthesized expression')
					target = self.token.text.lower()
					self.pos += 1
					element = None
					if target in ('arr', 'array'):
						self.newlines()
						if self.token.text.lower() not in TYPES: self.error('expected array element type')
						element = self.token.text.lower()
						self.pos += 1
					self.newlines()
					self.expect(']')
					left = {'kind': 'conversion', 'value': left, 'target_type': target, 'location': left.get('location', {'line': token.line, 'column': token.column})}
					if element is not None: left['target_element_type'] = element
				else:
					index = self.expression(multiline=True)
					self.expect(']')
					left = {'kind': 'index', 'base': left, 'index': index, 'location': left.get('location', {'line': token.line, 'column': token.column})}
				grouped = False
			elif self.accept('('):
				args = []
				self.newlines()
				if not self.accept(')'):
					while True:
						args.append(self.expression(multiline=True))
						if self.accept(')'):
							break
						self.expect(',')
						self.newlines()
				left = {'kind': 'call', 'callee': left, 'arguments': args, 'location': left.get('location', {'line': token.line, 'column': token.column})}
			elif {'and': '&&', 'or': '||'}.get(self.token.text.lower(), self.token.text) in PRECEDENCE and PRECEDENCE[{'and': '&&', 'or': '||'}.get(self.token.text.lower(), self.token.text)] >= minimum:
				op = {'and': '&&', 'or': '||'}.get(self.token.text.lower(), self.token.text)
				self.pos += 1
				left = {'kind': 'binary', 'operator': op, 'left': left, 'right': self.expression(PRECEDENCE[op] + 1, multiline)}
			else:
				return left


def parse(source):
	return Parser(source).parse()


def parse_file(path, sources=None):
	"""Load imports, optionally using in-memory source text keyed by file path."""
	main_path = Path(path).resolve()
	sources = {Path(name).resolve(): text for name, text in (sources or {}).items()}
	library = Path(__file__).resolve().parent / 'lib'
	loaded = set()
	active = []

	def load(filename):
		filename = filename.resolve()
		if filename in active:
			raise ParseError('circular import: ' + ' -> '.join(str(p) for p in active + [filename]))
		if filename in loaded:
			return []
		active.append(filename)
		try:
			try:
				text = sources[filename] if filename in sources else filename.read_text(encoding='utf-8')
				for offset, char in enumerate(text):
					if not char.isascii():
						line = text.count('\n', 0, offset) + 1
						column = offset - text.rfind('\n', 0, offset)
						raise ParseError(f'non-ASCII character at line {line}, column {column}')
				tree = parse(text)
			except (OSError, UnicodeError, ValueError) as error:
				raise ParseError(f'{filename}: {error}') from error
			def tag(value):
				if isinstance(value, dict):
					if 'location' in value:
						value['location']['source'] = str(filename)
					for child in value.values(): tag(child)
				elif isinstance(value, list):
					for child in value: tag(child)
			tag(tree)
			dependencies = []
			body = []
			for node in tree['body']:
				if node['kind'] != 'import':
					body.append(node)
					continue
				requested = node['path']
				loc = node['location']
				if not requested or Path(requested).is_absolute():
					raise ParseError(f"{filename}:{loc['line']}:{loc['column']}: import path must be relative")
				roots = [main_path.parent] if requested.startswith(('./', '../')) else [library, main_path.parent]
				names = [requested] if requested.endswith('.wl') else [requested, requested + '.wl']
				candidates = [root / name for root in roots for name in names]
				target = next((candidate for candidate in candidates if candidate.resolve() in sources or candidate.is_file()), None)
				if target is None:
					raise ParseError(f"{filename}:{loc['line']}:{loc['column']}: import not found: {requested!r}")
				dependencies.extend(load(target))
			loaded.add(filename)
			return dependencies + body
		finally:
			active.pop()

	return {'kind': 'program', 'body': load(main_path)}


def main():
	cli = argparse.ArgumentParser(description='Parse the initial WhizLang subset and print its AST as JSON.')
	cli.add_argument('source', type=Path)
	args = cli.parse_args()
	try:
		print(json.dumps(parse_file(args.source), indent=2))
	except (OSError, UnicodeError, ValueError) as error:
		cli.exit(1, f'{cli.prog}: {error}\n')


if __name__ == '__main__':
	main()
