# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from src.whizlang.diagnostics import check

ROOT = Path(__file__).resolve().parents[2]


class DiagnosticsTests(unittest.TestCase):
	def test_unsaved_main_and_import_have_correct_locations(self):
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			main, dependency = root / 'main.wl', root / 'dependency.wl'
			main.write_text('u8 saved = 1\n', encoding='ascii')
			sources = {main: 'import ./dependency\nu8 value = imported\n',
				dependency: 'u8 imported = missing\n'}
			issues = check(main, sources)
			self.assertEqual(len(issues), 1)
			self.assertEqual((issues[0]['path'], issues[0]['line'], issues[0]['column']),
				(str(dependency), 1, 15))
			self.assertIn("unknown name 'missing'", issues[0]['message'])
			self.assertEqual(main.read_text(encoding='ascii'), 'u8 saved = 1\n')
			self.assertFalse(dependency.exists())

	def test_warnings_and_missing_import(self):
		with tempfile.TemporaryDirectory() as directory:
			main = Path(directory) / 'main.wl'
			warnings = check(main, {main: 'u8 value = 1\nu16 wide = value\n'})
			self.assertEqual((warnings[0]['severity'], warnings[0]['line']), ('warning', 2))
			self.assertIn('zero-extends', warnings[0]['message'])
			errors = check(main, {main: 'import ./missing\n'})
			self.assertEqual((errors[0]['severity'], errors[0]['line'], errors[0]['column']), ('error', 1, 1))
			self.assertIn('import not found', errors[0]['message'])

	def test_non_ascii_comment_and_parse_error_are_located(self):
		with tempfile.TemporaryDirectory() as directory:
			main = Path(directory) / 'main.wl'
			for source, line, column, message in (
				('u8 x = 1\n; \u00f7\n', 2, 3, 'non-ASCII'),
				('u8 x =\n', 1, 7, 'expected expression'),
			):
				with self.subTest(source=source):
					issue = check(main, {main: source})[0]
					self.assertEqual((issue['line'], issue['column']), (line, column))
					self.assertIn(message, issue['message'])

	def test_json_protocol_accepts_unsaved_content(self):
		with tempfile.TemporaryDirectory() as directory:
			main = str(Path(directory) / 'main.wl')
			request = {'path': main, 'sources': {main: 'u8 value = unknown\n'}}
			result = subprocess.run([sys.executable, str(ROOT / 'src/whizlang/diagnostics.py')],
				input=json.dumps(request), text=True, capture_output=True, check=True)
			issue = json.loads(result.stdout)['diagnostics'][0]
			self.assertEqual((issue['path'], issue['severity']), (main, 'error'))
			self.assertIn('unknown name', issue['message'])


if __name__ == '__main__':
	unittest.main()
