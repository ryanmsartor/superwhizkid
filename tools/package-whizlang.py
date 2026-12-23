#!/usr/bin/env python3
# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Create a versioned, self-contained WhizLang release archive."""

import argparse
import hashlib
import json
import re
import shutil
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def package(output, release_tag, commit, bios):
	version = (ROOT / 'version.txt').read_text(encoding='ascii').strip()
	if not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+', version):
		raise ValueError('version.txt must contain a numeric semantic version')
	if not release_tag or any(ord(char) < 32 or ord(char) == 127 for char in release_tag):
		raise ValueError('release tag must be nonempty and contain no control characters')
	if not re.fullmatch(r'[0-9a-fA-F]{40}', commit):
		raise ValueError('commit must be a full 40-character Git object ID')
	bios_data = Path(bios).read_bytes()
	if len(bios_data) != 4096:
		raise ValueError('SWK BIOS must be exactly 4096 bytes')
	bios_hash = hashlib.sha256(bios_data).hexdigest()
	output = Path(output)
	output.parent.mkdir(parents=True, exist_ok=True)
	with tempfile.TemporaryDirectory(prefix='whizlang-package-') as temporary:
		root = Path(temporary) / f'whizlang-{version}'
		(root / 'src').mkdir(parents=True)
		shutil.copytree(ROOT / 'src' / 'whizlang', root / 'src' / 'whizlang',
			ignore=shutil.ignore_patterns('__pycache__', '*.pyc', '*.bin', '*.gam', '*.zip', '*.7z'))
		shutil.copytree(ROOT / 'docs', root / 'docs')
		shutil.copytree(ROOT / 'changelog', root / 'changelog')
		(root / 'tools').mkdir()
		shutil.copytree(ROOT / 'tools' / 'vscode-whizlang', root / 'tools' / 'vscode-whizlang')
		manifest_path = root / 'tools' / 'vscode-whizlang' / 'package.json'
		manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
		manifest['version'] = version
		manifest_path.write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
		shutil.copy2(ROOT / 'tools' / 'install-whizlang-vscode.py', root / 'install-vscode.py')
		shutil.copy2(ROOT / 'tools' / 'WHIZLANG_RELEASE_README.md', root / 'README.md')
		shutil.copy2(ROOT / 'LICENSE', root / 'LICENSE')
		(root / 'version.txt').write_text(version + '\n', encoding='ascii')
		(root / 'RELEASE_INFO.txt').write_text(
			f'WhizLang and Super Whiz Kid version: {version}\nRelease tag: {release_tag}\n'
			f'Source commit: {commit.lower()}\nMatching SWK BIOS SHA-256: {bios_hash}\n', encoding='utf-8')
		with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
			for file in sorted(root.rglob('*')):
				if file.is_file(): archive.write(file, file.relative_to(root.parent))
	return version


def main():
	parser = argparse.ArgumentParser(description=__doc__)
	parser.add_argument('--output', type=Path, required=True)
	parser.add_argument('--release-tag', required=True)
	parser.add_argument('--commit', required=True)
	parser.add_argument('--bios', type=Path, required=True)
	args = parser.parse_args()
	try:
		version = package(args.output, args.release_tag, args.commit, args.bios)
	except (OSError, UnicodeError, ValueError, KeyError) as error:
		parser.exit(1, f'{parser.prog}: {error}\n')
	print(f'Packaged WhizLang {version}: {args.output}')


if __name__ == '__main__':
	main()
