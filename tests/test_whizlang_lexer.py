# Copyright (c) 2026 Ry
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""Focused tests for the first-pass WhizLang lexer."""

import sys
import unittest
from pathlib import Path


sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from whizlang.lexer import Lexer, TokenType, lex


class WhizLangLexerTests(unittest.TestCase):
	def test_keywords_aliases_and_case(self):
		tokens = lex("CONST u8 U16 func F return void ENDFUNC ENDF")
		self.assertEqual(
			[token.kind for token in tokens[:-1]],
			[TokenType.KEYWORD] * 9,
		)
		self.assertEqual(
			[token.value for token in tokens[:-1]],
			["const", "u8", "u16", "func", "f", "return", "void", "endfunc", "endf"],
		)

	def test_numeric_literals(self):
		tokens = lex("20_499 10.5 $FF0A 0x20 0Xff %10101010")
		kinds = [token.kind for token in tokens[:-1]]
		self.assertEqual(kinds, [
			TokenType.INTEGER,
			TokenType.FIXED_POINT,
			TokenType.HEX_INTEGER,
			TokenType.HEX_INTEGER,
			TokenType.HEX_INTEGER,
			TokenType.BINARY_INTEGER,
		])

	def test_bcd_suffix_literal_is_one_token(self):
		tokens = lex("1234FF 00_42ff $1234FF 0x1234FF 654321")
		self.assertEqual([token.kind for token in tokens[:-1]], [TokenType.BCD_INTEGER,
			TokenType.BCD_INTEGER, TokenType.HEX_INTEGER, TokenType.HEX_INTEGER, TokenType.INTEGER])
		self.assertEqual([token.value for token in tokens[:-1]], [0x1234ff, 0x0042ff, 0x1234ff, 0x1234ff, 654321])

	def test_character_string_and_escape_literals(self):
		tokens = lex("'A' \"Hello\\n\"")
		self.assertEqual(tokens[0].kind, TokenType.CHARACTER)
		self.assertEqual(tokens[0].value, "A")
		self.assertEqual(tokens[1].kind, TokenType.STRING)
		self.assertEqual(tokens[1].value, "Hello\n")

	def test_comments_and_newlines(self):
		tokens = lex("u8 a=1 ; line comment\n;( block comment )\na += 2")
		self.assertNotIn(
			TokenType.INVALID,
			[token.kind for token in tokens],
		)
		self.assertEqual(
			sum(token.kind is TokenType.NEWLINE for token in tokens),
			2,
		)

	def test_longest_multi_character_operators(self):
		tokens = lex("a += b && c++ != d")
		self.assertEqual(
			[token.text for token in tokens if token.kind is TokenType.OPERATOR],
			["+=" , "&&", "++", "!="],
		)

	def test_locations_are_one_based(self):
		tokens = lex("u8 a\n  b")
		b = next(token for token in tokens if token.text == "b")
		self.assertEqual((b.line, b.column, b.offset), (2, 3, 7))

	def test_crlf_is_one_newline(self):
		tokens = lex("a\r\nb")
		newline = next(token for token in tokens if token.kind is TokenType.NEWLINE)
		self.assertEqual((newline.text, newline.line, newline.column), ("\r\n", 1, 2))
		b = next(token for token in tokens if token.text == "b")
		self.assertEqual((b.line, b.column), (2, 1))

	def test_invalid_bare_hex_prefixes_are_available_as_invalid_tokens(self):
		tokens = lex("$ 0x")
		self.assertEqual(
			[token.kind for token in tokens if token.kind is not TokenType.EOF],
			[TokenType.INVALID, TokenType.INVALID],
		)

	def test_digit_in_identifier_is_invalid(self):
		tokens = lex("name1")
		self.assertEqual(tokens[0].kind, TokenType.INVALID)

	def test_plane_accessors_are_contextual(self):
		tokens = lex('p0 image[p0] image[P1]')
		self.assertEqual(tokens[0].kind, TokenType.INVALID)
		self.assertEqual([token.kind for token in tokens if token.text.lower() in ('p0', 'p1')][1:],
			[TokenType.IDENTIFIER, TokenType.IDENTIFIER])

	def test_non_ascii_text_is_invalid_without_stalling(self):
		tokens = lex("caf\u00e9")
		self.assertEqual(tokens[0].kind, TokenType.INVALID)
		self.assertEqual(tokens[-1].kind, TokenType.EOF)

	def test_reusable_lexer_is_iterable(self):
		lexer = Lexer("u8 name")
		kinds = [token.kind for token in lexer]
		self.assertEqual(kinds[-1], TokenType.EOF)


if __name__ == "__main__":
	unittest.main()
