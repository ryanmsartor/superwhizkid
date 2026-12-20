#!/usr/bin/env python3
# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Install the local WhizLang extension and its matching compiler for VS Code."""

import argparse
import json
import re
import shutil
from pathlib import Path


def main():
	parser = argparse.ArgumentParser(description=__doc__)
	parser.add_argument('--extensions-dir', type=Path, default=Path.home() / '.vscode' / 'extensions',
		help='VS Code extensions directory (default: ~/.vscode/extensions)')
	args = parser.parse_args()
	here = Path(__file__).resolve().parent
	root = here if (here / 'src' / 'whizlang').is_dir() else here.parent
	extension = root / 'tools' / 'vscode-whizlang'
	manifest = json.loads((extension / 'package.json').read_text(encoding='utf-8'))
	name = f"{manifest['publisher']}.{manifest['name']}-{manifest['version']}"
	if not re.fullmatch(r'[A-Za-z0-9._-]+', name):
		parser.error('extension manifest has an invalid name or version')
	destination = args.extensions_dir.expanduser() / name
	destination.mkdir(parents=True, exist_ok=True)
	shutil.copytree(extension, destination, dirs_exist_ok=True,
		ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
	shutil.copytree(root / 'src' / 'whizlang', destination / 'src' / 'whizlang', dirs_exist_ok=True,
		ignore=shutil.ignore_patterns('__pycache__', '*.pyc', '*.bin', '*.gam', '*.zip', '*.7z'))
	shutil.copy2(root / 'LICENSE', destination / 'LICENSE')
	print(f'Installed WhizLang extension to {destination}')
	print('Run Developer: Reload Window in VS Code.')


if __name__ == '__main__':
	main()
