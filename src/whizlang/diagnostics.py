# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Analyze editor buffers and emit source-located diagnostics as JSON."""

import json
import re
import sys
from pathlib import Path

try:
	from .parser import parse_file
	from .typecheck import analyze_tree
	from .editor_index import index
except ImportError:
	from parser import parse_file
	from typecheck import analyze_tree
	from editor_index import index


def diagnostic(message, severity, default_path):
	"""Convert existing compiler diagnostics into editor locations."""
	message = str(message)
	path = str(default_path)
	line = column = 1
	located = re.match(r'^(?:(.*?): )?(.*?) at line (\d+), column (\d+)(.*)$', message, re.S)
	import_error = re.match(r'^(.*?):(\d+):(\d+): (.*)$', message, re.S)
	if located:
		path = located.group(1) or path
		message = located.group(2) + located.group(5)
		line, column = int(located.group(3)), int(located.group(4))
	elif import_error:
		path, line, column, message = import_error.group(1), int(import_error.group(2)), int(import_error.group(3)), import_error.group(4)
	return {'path': path, 'line': line, 'column': column, 'severity': severity, 'message': message}


def check(path, sources=None):
	path = Path(path).resolve()
	try:
		_, warnings = analyze_tree(parse_file(path, sources=sources))
		return [diagnostic(warning, 'warning', path) for warning in warnings]
	except (OSError, UnicodeError, ValueError) as error:
		return [diagnostic(error, 'error', path)]


def main():
	try:
		request = json.load(sys.stdin)
		if request.get('action') == 'index':
			result = index(request['path'], request.get('sources'), request.get('offset', 0))
		else:
			result = {'diagnostics': check(request['path'], request.get('sources'))}
		json.dump(result, sys.stdout, ensure_ascii=True)
	except (OSError, UnicodeError, ValueError, KeyError, TypeError) as error:
		json.dump({'error': str(error)}, sys.stdout, ensure_ascii=True)
		return 1
	return 0


if __name__ == '__main__':
	sys.exit(main())
