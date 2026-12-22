# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Build a tolerant, import-aware symbol index for incomplete editor buffers."""

from pathlib import Path

try:
	from .lexer import Lexer, TokenType, KEYWORDS
	from .parser import TYPES, MODIFIERS
except ImportError:
	from lexer import Lexer, TokenType, KEYWORDS
	from parser import TYPES, MODIFIERS


ACCESSORS = ('len', 'lo', 'mid', 'hi', 'abs', 'sel', 'selector', 'p0', 'p1',
	'plane_zero', 'plane_one', 'g0', 'g1', 'width', 'height')


def index(path, sources=None, offset=0):
	main = Path(path).resolve()
	sources = {Path(name).resolve(): text for name, text in (sources or {}).items()}
	library = Path(__file__).resolve().parent / 'lib'
	seen, functions, symbols = set(), [], []

	def scan(filename):
		filename = filename.resolve()
		if filename in seen: return
		seen.add(filename)
		try:
			text = sources[filename] if filename in sources else filename.read_text(encoding='utf-8')
		except (OSError, UnicodeError): return
		tokens = list(Lexer(text))
		scopes = [{'start': 0, 'end': len(text) + 1, 'parent': None}]
		stack = [0]
		local_symbols = []

		def push(token):
			scopes.append({'start': token.offset, 'end': len(text) + 1, 'parent': stack[-1]})
			stack.append(len(scopes) - 1)

		def pop(token):
			if len(stack) > 1: scopes[stack.pop()]['end'] = token.offset

		def add_symbol(name, kind, type_name, scope, location):
			local_symbols.append({'name': name, 'kind': kind, 'detail': type_name,
				'scope': scope, 'path': str(filename), 'line': location.line})

		def skip_newlines(position):
			while position < len(tokens) and tokens[position].kind == TokenType.NEWLINE: position += 1
			return position

		i = 0
		while i < len(tokens):
			t = tokens[i]
			word = t.text.lower()
			if word == 'import' and i + 1 < len(tokens):
				item = tokens[i + 1]
				if item.kind in (TokenType.STRING, TokenType.IMPORT_PATH):
					requested = item.value
					if requested and not Path(requested).is_absolute():
						roots = [main.parent] if requested.startswith(('./', '../')) else [library, main.parent]
						names = [requested] if requested.endswith('.wl') else [requested, requested + '.wl']
						candidates = [root / name for root in roots for name in names]
						target = next((p for p in candidates if p.resolve() in sources or p.is_file()), None)
						if target is not None: scan(target)
				i += 2
				continue
			if word in ('func', 'f'):
				j = skip_newlines(i + 1)
				if j < len(tokens) and tokens[j].text.lower() in ('irq', 'nmi'):
					j = skip_newlines(j + 1)
				if j < len(tokens) and tokens[j].text.lower() in TYPES: j = skip_newlines(j + 1)
				if j >= len(tokens) or tokens[j].kind != TokenType.IDENTIFIER:
					i += 1
					continue
				name = tokens[j].text
				name_token = tokens[j]
				j = skip_newlines(j + 1)
				if j >= len(tokens) or tokens[j].text != '(':
					i += 1
					continue
				j += 1
				params, valid = [], True
				while j < len(tokens):
					j = skip_newlines(j)
					if j >= len(tokens) or tokens[j].kind == TokenType.EOF: valid = False; break
					if tokens[j].text == ')': break
					parts = []
					while j < len(tokens) and tokens[j].text not in (',', ')') and tokens[j].kind != TokenType.EOF:
						if tokens[j].kind != TokenType.NEWLINE: parts.append(tokens[j])
						j += 1
					if len(parts) >= 2 and parts[-1].kind == TokenType.IDENTIFIER:
						params.append({'name': parts[-1].text, 'label': ' '.join(p.text for p in parts), 'token': parts[-1]})
					if j >= len(tokens) or tokens[j].kind == TokenType.EOF: valid = False; break
					if tokens[j].text == ',': j += 1
				if not valid:
					i += 1
					continue
				functions.append({'name': name, 'parameters': [p['label'] for p in params], 'path': str(filename), 'line': name_token.line})
				push(t)
				for param in params: add_symbol(param['name'], 'parameter', param['label'], stack[-1], param['token'])
				i = j + 1
				continue
			if word in ('if', 'while', 'for'):
				push(t)
				if word == 'for' and i + 1 < len(tokens) and tokens[i + 1].kind == TokenType.IDENTIFIER:
					add_symbol(tokens[i + 1].text, 'variable', 'loop iterator', stack[-1], tokens[i + 1])
			elif word in ('endif', 'fi', 'done', 'endfor', 'endwhile', 'endfunc', 'endf'):
				pop(t)
			elif word in ('else', 'elif'):
				pop(t); push(t)
			elif word in TYPES and word not in ('void', 'b1'):
				j = i + 1
				type_name = t.text
				if word in ('arr', 'array') and j < len(tokens) and tokens[j].text.lower() in TYPES:
					type_name += ' ' + tokens[j].text
					j += 1
				if j < len(tokens) and tokens[j].kind == TokenType.IDENTIFIER:
					k = i - 1
					modifiers = []
					while k >= 0 and tokens[k].text.lower() in MODIFIERS:
						modifiers.append(tokens[k].text.lower()); k -= 1
					is_temp = any(MODIFIERS[m] == 'temp' for m in modifiers)
					kind = 'constant' if 'const' in modifiers else 'variable'
					add_symbol(tokens[j].text, kind, type_name, stack[-1] if is_temp else 0, tokens[j])
			i += 1

		for item in local_symbols:
			scope = scopes[item.pop('scope')]
			if scope['parent'] is None or filename == main and scope['start'] <= offset < scope['end']:
				symbols.append(item)

	scan(main)
	return {'functions': functions, 'symbols': symbols, 'keywords': sorted(KEYWORDS - TYPES),
		'types': sorted(TYPES), 'accessors': list(ACCESSORS)}
