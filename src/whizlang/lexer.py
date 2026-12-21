# Copyright (c) 2026 Ry
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""A first-pass lexer for WhizLang source text."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Iterator


class LexicalError(ValueError):
	"""Raised when the source contains an unterminated quoted or assembly block."""

	def __init__(self, message: str, line: int, column: int, offset: int) -> None:
		super().__init__(f"{message} at line {line}, column {column}")
		self.line = line
		self.column = column
		self.offset = offset


class TokenType(str, Enum):
	IDENTIFIER = "IDENTIFIER"
	KEYWORD = "KEYWORD"
	ASM_BLOCK = "ASM_BLOCK"
	IMPORT_PATH = "IMPORT_PATH"
	INTEGER = "INTEGER"
	FIXED_POINT = "FIXED_POINT"
	HEX_INTEGER = "HEX_INTEGER"
	BINARY_INTEGER = "BINARY_INTEGER"
	BCD_INTEGER = "BCD_INTEGER"
	GLYPH_ROW = "GLYPH_ROW"
	TILE_ROW = "TILE_ROW"
	CHARACTER = "CHARACTER"
	STRING = "STRING"
	OPERATOR = "OPERATOR"
	PUNCTUATION = "PUNCTUATION"
	NEWLINE = "NEWLINE"
	EOF = "EOF"
	INVALID = "INVALID"


@dataclass(frozen=True)
class Token:
	kind: TokenType
	text: str
	line: int
	column: int
	offset: int
	value: object | None = None

	@property
	def lexeme(self) -> str:
		return self.text

	@property
	def literal(self) -> object | None:
		return self.value


KEYWORDS = frozenset({
	"and", "not", "or",
	"asm",
	"arr",
	"array",
	"b1",
	"b8",
	"bcd24",
	"bool",
	"byte",
	"c8",
	"char",
	"const",
	"done",
	"elif",
	"else",
	"endf",
	"endfor",
	"endfunc",
	"endwhile",
	"f",
	"f8",
	"false",
	"fi",
	"endif",
	"field",
	"for",
	"func",
	"g64",
	"glyph",
	"sprite",
	"bitmap",
	"bmp",
	"if",
	"import",
	"irq",
	"nmi",
	"in",
	"local",
	"p8",
	"p16",
	"point",
	"point8",
	"return",
	"s8",
	"s16",
	"sbyte",
	"scratch",
	"str",
	"string",
	"sword",
	"t",
	"t128",
	"temp",
	"tile",
	"true",
	"u8",
	"u16",
	"void",
	"while",
	"word",
	"zeropage",
	"zp",
})

OPERATORS = frozenset({
	"+=", "-=", "*=", "/=", "%=", "++", "--", "==", "!=", "<>", "<=", ">=",
	"&&", "||", "..", "=", "@",
	"+", "-", "*", "/", "%", "<", ">",
})

PUNCTUATION = frozenset({
	"(", ")", "[", "]", ",", ":", ";",
})


class Lexer:
	"""Scan WhizLang source into tokens."""

	def __init__(self, source: str, raise_errors: bool = False) -> None:
		self.source = source
		self.length = len(source)
		self.position = 0
		self.line = 1
		self.column = 1
		self.raise_errors = raise_errors
		self._graphic_stage = 0
		self._graphic_type = None
		self._graphic_array_type = None
		self._graphic_array_stage = 0
		self._graphic_array_depth = 0
		self._graphic_array_item = False
		self._previous_token = None

	def lex(self) -> list[Token]:
		return list(self)

	def tokenize(self) -> list[Token]:
		return self.lex()

	def tokens(self) -> list[Token]:
		return self.lex()

	def __iter__(self) -> Iterator[Token]:
		while True:
			token = self.next_token()
			yield token
			if token.kind is TokenType.EOF:
				break

	def next_token(self) -> Token:
		token = self._next_token()
		if self._graphic_array_stage == 4:
			if token.text == ']': self._graphic_array_stage = 3
		elif self._graphic_array_stage == 3:
			if token.text == '[':
				if self._graphic_array_depth == 0 and self._graphic_array_item:
					self._graphic_array_stage = 4
					self._graphic_stage = 3
					self._graphic_type = self._graphic_array_type
				else: self._graphic_array_depth += 1
				self._graphic_array_item = False
			elif token.text == ']':
				if self._graphic_array_depth: self._graphic_array_depth -= 1
				else: self._graphic_array_stage = 0
			elif self._graphic_array_depth == 0:
				self._graphic_array_item = token.text == ',' or token.kind is TokenType.NEWLINE
		elif self._graphic_array_stage == 2:
			if token.text == '[':
				self._graphic_array_stage = 3
				self._graphic_array_item = True
			else: self._graphic_array_stage = 0
		elif self._graphic_array_stage == 1:
			if token.text == '=': self._graphic_array_stage = 2
			elif token.kind is TokenType.NEWLINE or token.text in ('(', ')', ':', ','): self._graphic_array_stage = 0
		elif token.kind is TokenType.KEYWORD and token.text.lower() in ('glyph', 'g64', 'tile', 't128', 'sprite') and self._previous_token in ('arr', 'array'):
			self._graphic_array_stage = 1
			self._graphic_array_type = 'glyph' if token.text.lower() in ('glyph', 'g64') else 'sprite' if token.text.lower() == 'sprite' else 'tile'
		if self._graphic_stage == 3:
			if token.text == ']': self._graphic_stage = 0
		elif token.kind is TokenType.NEWLINE:
			self._graphic_stage = 0
		elif self._graphic_stage == 2:
			self._graphic_stage = 3 if token.text == '[' else 0
		elif self._graphic_stage == 1:
			if token.text == '=': self._graphic_stage = 2
			elif token.text in ('(', ')', ':', ','): self._graphic_stage = 0
		elif token.kind is TokenType.KEYWORD and token.text.lower() in ('glyph', 'g64', 'tile', 't128', 'bitmap', 'bmp', 'sprite') and self._previous_token not in ('arr', 'array'):
			self._graphic_stage = 1
			self._graphic_type = 'glyph' if token.text.lower() in ('glyph', 'g64') else 'bitmap' if token.text.lower() in ('bitmap', 'bmp') else 'sprite' if token.text.lower() == 'sprite' else 'tile'
		if token.kind is not TokenType.NEWLINE: self._previous_token = token.text.lower()
		else: self._previous_token = None
		return token

	def _next_token(self) -> Token:
		while self.position < self.length:
			char = self.source[self.position]
			row_chars = '01.#' if self._graphic_type == 'glyph' else '0123.'
			end = self.position
			while end < self.length and self.source[end] in row_chars: end += 1
			row = self.source[self.position:end]
			if self._graphic_stage == 3 and char in row_chars and ('.' in row or '#' in row or len(row) == 8 or self._graphic_type in ('bitmap', 'sprite') and len(row) > 8 and len(row) % 8 == 0) and (end == self.length or not self.source[end].isdigit()):
				line, column, offset = self.line, self.column, self.position
				start = self.position
				while self.position < self.length and self.source[self.position] in row_chars: self._advance()
				text = self.source[start:self.position]
				kind = TokenType.GLYPH_ROW if self._graphic_type == 'glyph' else TokenType.TILE_ROW
				return Token(kind, text, line, column, offset, text.translate(str.maketrans('.#', '01')))

			if char in " \t\f\v":
				self._advance()
				continue

			if char == "\r":
				return self._newline()

			if char == "\n":
				return self._newline()

			if char == ";":
				if self._peek(1) == "(":
					self._skip_block_comment()
					continue
				self._skip_line_comment()
				continue

			if self._previous_token == "import" and char not in "\"'":
				line, column, offset = self.line, self.column, self.position
				while self.position < self.length and self.source[self.position] not in " \t\f\v\r\n;":
					self._advance()
				text = self.source[offset:self.position]
				valid = all(c.isascii() and (c.isalnum() or c in "_./-") for c in text)
				return Token(TokenType.IMPORT_PATH if valid else TokenType.INVALID, text, line, column, offset, text)

			if char == "'":
				return self._quoted_literal(TokenType.CHARACTER)

			if char == '"':
				return self._quoted_literal(TokenType.STRING)

			if char == "$":
				return self._hex_literal()

			if char == "%" and self._peek(1) is not None and (
				self._peek(1).isdigit() or self._peek(1) == "_"
			):
				return self._binary_literal()

			if char.isascii() and char.isdigit():
				if char == "0" and self._peek(1) in ("x", "X"):
					return self._prefixed_hex_literal()
				return self._number_literal()

			if char.isascii() and (char.isalpha() or char == "_"):
				return self._identifier()

			return self._symbol()

		return Token(
			TokenType.EOF,
			"",
			self.line,
			self.column,
			self.position,
			None,
		)

	def _advance(self, count: int = 1) -> str:
		text = self.source[self.position:self.position + count]
		for char in text:
			self.position += 1
			if char == "\n":
				self.line += 1
				self.column = 1
			elif char == "\r":
				pass
			else:
				self.column += 1
		return text

	def _peek(self, distance: int = 0) -> str | None:
		position = self.position + distance
		if position >= self.length:
			return None
		return self.source[position]

	def _newline(self) -> Token:
		line = self.line
		column = self.column
		offset = self.position
		if self.source[self.position] == "\r":
			if self._peek(1) == "\n":
				text = "\r\n"
				self._advance(2)
			else:
				text = self._advance()
				self.line += 1
				self.column = 1
		else:
			text = self._advance()
		return Token(TokenType.NEWLINE, text, line, column, offset, text)

	def _identifier(self) -> Token:
		line = self.line
		column = self.column
		offset = self.position
		start = self.position

		while self.position < self.length:
			char = self.source[self.position]
			if char.isalnum() or char == "_":
				self._advance()
			else:
				break

		text = self.source[start:self.position]
		if any(not char.isascii() for char in text):
			return Token(TokenType.INVALID, text, line, column, offset, text)
		normalized = text.lower()
		if normalized == "asm":
			asm_block = self._asm_block(start, line, column, offset)
			if asm_block is not None:
				return asm_block
		if normalized in KEYWORDS:
			return Token(TokenType.KEYWORD, text, line, column, offset, normalized)
		if normalized in ('p0', 'p1') and self._previous_token == '[':
			return Token(TokenType.IDENTIFIER, text, line, column, offset, text)
		if any(char.isdigit() for char in text):
			return Token(TokenType.INVALID, text, line, column, offset, text)
		return Token(TokenType.IDENTIFIER, text, line, column, offset, text)

	def _asm_block(
		self,
		start: int,
		line: int,
		column: int,
		offset: int,
	) -> Token | None:
		"""Consume asm(...) as one opaque token, preserving its raw body."""
		opening = self.position
		while opening < self.length and self.source[opening] in " \t\f\v\r\n":
			opening += 1
		if opening >= self.length or self.source[opening] != "(":
			return None

		self._advance(opening - self.position + 1)
		body_start = self.position
		depth = 1
		quote: str | None = None
		line_comment = False

		while self.position < self.length:
			char = self.source[self.position]

			if line_comment:
				if char in "\r\n":
					line_comment = False
					continue
				self._advance()
				continue

			if quote is not None:
				if char == "\\":
					self._advance(2 if self._peek(1) is not None else 1)
				elif char == quote:
					quote = None
					self._advance()
				else:
					self._advance()
				continue

			if char == ";":
				line_comment = True
				self._advance()
			elif char in "\"'":
				quote = char
				self._advance()
			elif char == "(":
				depth += 1
				self._advance()
			elif char == ")":
				depth -= 1
				self._advance()
				if depth == 0:
					text = self.source[start:self.position]
					body = self.source[body_start:self.position - 1]
					return Token(TokenType.ASM_BLOCK, text, line, column, offset, body)
			else:
				self._advance()

		text = self.source[start:self.position]
		if self.raise_errors:
			raise LexicalError("unterminated assembly block", line, column, offset)
		return Token(
			TokenType.INVALID,
			text,
			line,
			column,
			offset,
			self.source[body_start:],
		)

	def _number_literal(self) -> Token:
		line = self.line
		column = self.column
		offset = self.position
		start = self.position

		while self.position < self.length:
			char = self.source[self.position]
			if char.isdigit() or char == "_":
				self._advance()
			else:
				break

		integer_text = self.source[start:self.position]
		decimal_digits = integer_text.replace("_", "")
		if (len(decimal_digits) == 4 and self.source[self.position:self.position + 2].lower() == "ff"
				and (self.position + 2 == self.length or not (self.source[self.position + 2].isalnum() or self.source[self.position + 2] == "_"))):
			self._advance(2)
			return Token(TokenType.BCD_INTEGER, self.source[start:self.position], line, column, offset, int(decimal_digits + "ff", 16))
		if self._peek() == "." and self._peek(1) != ".":
			self._advance()
			while self.position < self.length:
				char = self.source[self.position]
				if char.isdigit() or char == "_":
					self._advance()
				else:
					break
			text = self.source[start:self.position]
			fixed_text = text.replace("_", "")
			return Token(TokenType.FIXED_POINT, text, line, column, offset, fixed_text)

		text = integer_text
		decimal_text = text.replace("_", "")
		try:
			value: int | str = int(decimal_text, 10)
		except ValueError:
			value = decimal_text
		return Token(TokenType.INTEGER, text, line, column, offset, value)

	def _hex_literal(self) -> Token:
		line = self.line
		column = self.column
		offset = self.position
		start = self.position
		self._advance()

		while self.position < self.length:
			char = self.source[self.position]
			if char in "0123456789abcdefABCDEF_" :
				self._advance()
			else:
				break

		text = self.source[start:self.position]
		digits = text[1:].replace("_", "")
		try:
			value: int | str = int(digits, 16) if digits else text
		except ValueError:
			value = text
		return Token(
			TokenType.HEX_INTEGER if digits else TokenType.INVALID,
			text,
			line,
			column,
			offset,
			value,
		)

	def _prefixed_hex_literal(self) -> Token:
		line = self.line
		column = self.column
		offset = self.position
		start = self.position
		self._advance(2)

		while self.position < self.length:
			char = self.source[self.position]
			if char in "0123456789abcdefABCDEF_" :
				self._advance()
			else:
				break

		text = self.source[start:self.position]
		digits = text[2:].replace("_", "")
		try:
			value: int | str = int(digits, 16) if digits else text
		except ValueError:
			value = text
		return Token(
			TokenType.HEX_INTEGER if digits else TokenType.INVALID,
			text,
			line,
			column,
			offset,
			value,
		)

	def _binary_literal(self) -> Token:
		line = self.line
		column = self.column
		offset = self.position
		start = self.position
		self._advance()

		while self.position < self.length:
			char = self.source[self.position]
			if char in "01_":
				self._advance()
			else:
				break

		text = self.source[start:self.position]
		digits = text[1:].replace("_", "")
		try:
			value: int | str = int(digits, 2) if digits else text
		except ValueError:
			value = text
		return Token(
			TokenType.BINARY_INTEGER if digits else TokenType.INVALID,
			text,
			line,
			column,
			offset,
			value,
		)

	def _quoted_literal(self, kind: TokenType) -> Token:
		line = self.line
		column = self.column
		offset = self.position
		start = self.position
		quote = self._advance()
		parts: list[str] = []

		while self.position < self.length:
			char = self.source[self.position]
			if char == quote:
				self._advance()
				text = self.source[start:self.position]
				return Token(kind, text, line, column, offset, "".join(parts))

			if char == "\\":
				self._advance()
				if self.position >= self.length:
					parts.append("\\")
					break
				escaped = self._advance()
				escapes = {
					"\\": "\\",
					"'": "'",
					'"': '"',
					"n": "\n",
					"t": "\t",
				}
				if escaped in escapes:
					parts.append(escapes[escaped])
				else:
					parts.append("\\")
					parts.append(escaped)
				continue

			if ord(char) > 127:
				parts.append(char)
				self._advance()
				continue

			parts.append(char)
			self._advance()

		text = self.source[start:self.position]
		if self.raise_errors:
			raise LexicalError(
				f"unterminated {kind.value.lower()} literal",
				line,
				column,
				offset,
			)
		return Token(TokenType.INVALID, text, line, column, offset, "".join(parts))

	def _skip_line_comment(self) -> None:
		self._advance()
		while self.position < self.length:
			char = self.source[self.position]
			if char in "\r\n":
				break
			self._advance()

	def _skip_block_comment(self) -> None:
		self._advance(2)
		while self.position < self.length:
			if self.source[self.position] == ")":
				self._advance()
				break
			self._advance()

	def _symbol(self) -> Token:
		line = self.line
		column = self.column
		offset = self.position

		for length in (2, 1):
			text = self.source[self.position:self.position + length]
			if length == 2 and text in OPERATORS:
				self._advance(2)
				return Token(TokenType.OPERATOR, text, line, column, offset, text)
			if length == 1 and text in OPERATORS:
				self._advance()
				return Token(TokenType.OPERATOR, text, line, column, offset, text)

		char = self.source[self.position]
		text = char
		self._advance()
		if char in PUNCTUATION:
			return Token(TokenType.PUNCTUATION, text, line, column, offset, text)

		return Token(TokenType.INVALID, text, line, column, offset, text)


def lex(source: str) -> list[Token]:
	return Lexer(source).lex()


def tokenize(source: str) -> list[Token]:
	return lex(source)


def scan(source: str) -> list[Token]:
	return lex(source)


def main() -> int:
	parser = argparse.ArgumentParser(description="Print tokens from a WhizLang source file.")
	parser.add_argument("source", type=Path, help="WhizLang source file")
	args = parser.parse_args()

	try:
		with args.source.open(encoding="ascii", newline="") as source_file:
			source = source_file.read()
	except (OSError, UnicodeError) as error:
		parser.exit(2, f"{parser.prog}: {error}\n")

	invalid = False
	for token in Lexer(source):
		print(
			f"{token.line}:{token.column} "
			f"{token.kind.value:<12} {token.text!r} value={token.value!r}"
		)
		invalid |= token.kind is TokenType.INVALID
	return 1 if invalid else 0


if __name__ == "__main__":
	raise SystemExit(main())
