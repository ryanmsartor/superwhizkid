# Copyright (c) 2026 Ry
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""Parse a WhizLang subset into a JSON-friendly AST."""

import argparse
import json
from pathlib import Path

try:
	from .lexer import Lexer, TokenType
except ImportError:
	from lexer import Lexer, TokenType


class ParseError(ValueError):
	"""A syntax error with its source location."""


TYPES = set('a arr array b1 b8 bool byte c8 char char8 d dict f8 field fixed fixed8 fp fp8 long p8 p16 point point8 s s8 s16 sbyte sint slong str string struct sword u8 u16 uint void word'.split())
MODIFIERS = {'const': 'const', 'zp': 'zeropage', 'zeropage': 'zeropage',
	'temp': 'temp', 't': 'temp', 'local': 'temp', 'scratch': 'temp'}
PRECEDENCE = {'||': 1, '&&': 2, '==': 3, '!=': 3, '<>': 3, '<': 3, '>': 3, '<=': 3, '>=': 3, '+': 4, '-': 4, '*': 5, '/': 5, '%': 5}


class Parser:
	def __init__(self, source):
		self.tokens = Lexer(source, raise_errors=True).lex()
		self.pos = 0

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
			body.append(self.statement())
		return {'kind': 'program', 'body': body}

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
		if type_name in ('arr', 'array', 'a'):
			if self.token.kind != TokenType.KEYWORD or self.token.text.lower() not in TYPES or self.token.text.lower() == 'void':
				self.error('expected array element type')
			element_type = self.token.text.lower()
			self.pos += 1
		name = self.name()
		value = self.expression() if not parameter and self.accept('=') else None
		return {'kind': 'declaration', 'name': name, 'type': type_name,
			'element_type': element_type, 'constant': 'const' in modifiers, 'modifiers': modifiers, 'value': value}

	def statement(self):
		word = self.token.text.lower()
		if word in ('f', 'func'):
			self.pos += 1
			return_type = None
			if self.token.text.lower() in TYPES:
				return_type = self.token.text.lower()
				self.pos += 1
			name = self.name()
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
			self.expect(':')
			self.line_end()
			body = self.block(('endf', 'endfunc'))
			self.pos += 1
			self.line_end()
			return {'kind': 'function', 'name': name, 'return_type': return_type, 'parameters': parameters, 'body': body}
		if word == 'if':
			branches = []
			while True:
				self.pos += 1
				condition = self.expression()
				self.expect(':')
				self.line_end()
				branches.append({'condition': condition, 'body': self.block(('elif', 'else', 'fi'))})
				if self.token.text.lower() != 'elif':
					break
			otherwise = None
			if self.accept('else'):
				self.expect(':')
				self.line_end()
				otherwise = self.block(('fi',))
			self.expect('fi')
			self.line_end()
			return {'kind': 'if', 'branches': branches, 'else': otherwise}
		if word == 'while':
			self.pos += 1
			condition = self.expression()
			self.expect(':')
			self.line_end()
			body = self.block(('done', 'endwhile'))
			self.pos += 1
			self.line_end()
			return {'kind': 'while', 'condition': condition, 'body': body}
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
			if self.token.text in ('=', '+=', '-=', '*=', '/=', '%='):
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
				self.error('expected ' + ' or '.join(endings))
			body.append(self.statement())
		return body

	def expression(self, minimum=0):
		token = self.token
		if token.text in ('-', '+', '@'):
			self.pos += 1
			left = {'kind': 'unary', 'operator': token.text, 'operand': self.expression(6)}
		elif token.kind in (TokenType.INTEGER, TokenType.HEX_INTEGER, TokenType.BINARY_INTEGER, TokenType.FIXED_POINT, TokenType.STRING, TokenType.CHARACTER) or token.text.lower() in ('true', 'false'):
			self.pos += 1
			left = {'kind': 'literal', 'type': token.kind.value.lower(), 'value': token.value}
		elif token.kind == TokenType.IDENTIFIER:
			left = {'kind': 'name', 'name': self.name()}
		elif self.accept('('):
			left = self.expression()
			self.expect(')')
		elif self.accept('['):
			items = []
			self.newlines()
			while not self.accept(']'):
				if self.token.kind == TokenType.EOF:
					self.error("expected ']'")
				items.append(self.declaration() if self.token.text.lower() in TYPES or self.token.text.lower() in MODIFIERS else self.expression())
				if not self.accept(',') and self.token.kind != TokenType.NEWLINE and self.token.text != ']':
					self.error("expected ',' or newline")
				self.newlines()
			left = {'kind': 'list', 'items': items}
		else:
			self.error('expected expression')
		while True:
			if self.accept('['):
				index = self.expression()
				self.expect(']')
				left = {'kind': 'index', 'base': left, 'index': index}
			elif self.accept('('):
				args = []
				if not self.accept(')'):
					while True:
						args.append(self.expression())
						if self.accept(')'):
							break
						self.expect(',')
				left = {'kind': 'call', 'callee': left, 'arguments': args}
			elif self.token.text in PRECEDENCE and PRECEDENCE[self.token.text] >= minimum:
				op = self.token.text
				self.pos += 1
				left = {'kind': 'binary', 'operator': op, 'left': left, 'right': self.expression(PRECEDENCE[op] + 1)}
			else:
				return left


def parse(source):
	return Parser(source).parse()


def main():
	cli = argparse.ArgumentParser(description='Parse the initial WhizLang subset and print its AST as JSON.')
	cli.add_argument('source', type=Path)
	args = cli.parse_args()
	try:
		print(json.dumps(parse(args.source.read_text(encoding='ascii')), indent=2))
	except (OSError, UnicodeError, ValueError) as error:
		cli.exit(1, f'{cli.prog}: {error}\n')


if __name__ == '__main__':
	main()
