# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class WhizLangReleaseTests(unittest.TestCase):
	def test_workflow_packages_distinct_assets(self):
		if not shutil.which('zip'):
			self.skipTest('zip is required')
		workflow = (ROOT / '.github/workflows/build-draft-release.yml').read_text(encoding='utf-8')
		step = workflow.split('      - name: Package release assets\n', 1)[1].split(
			'      - name: Create or replace draft release\n', 1)[0]
		script = '\n'.join(line[10:] for line in step.split('        run: |\n', 1)[1].splitlines())
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			for name in ('docs', 'changelog', 'src/whizlang', 'tools/vscode-whizlang',
				'assets/fonts/terminus'):
				shutil.copytree(ROOT / name, root / name, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
			for name in ('LICENSE', 'version.txt', 'tools/package-whizlang.py',
				'tools/install-whizlang-vscode.py', 'tools/WHIZLANG_RELEASE_README.md'):
				shutil.copy2(ROOT / name, root / name)
			(root / 'build-bios').mkdir()
			(root / 'build-bios/superwhizkid_libretro.info').write_text('synthetic info\n')
			for name in ('cores', 'cores64', 'bios', 'standalones'):
				(root / 'output' / name).mkdir(parents=True)
			for name in ('cores/superwhizkid_libretro.so', 'cores64/superwhizkid_libretro.so'):
				(root / 'output' / name).write_bytes(b'synthetic core')
			(root / 'output/bios/gamate_bios_swk.bin').write_bytes(bytes(4096))
			for name in ('superwhizkid.arm32', 'superwhizkid.arm64'):
				standalone = root / 'output/standalones' / name
				standalone.write_bytes(b'synthetic standalone')
				standalone.chmod(0o755)
			env = dict(os.environ, RELEASE_TAG='test-tag', GITHUB_SHA='a' * 40, GITHUB_ENV=str(root / 'workflow-env'))
			subprocess.run(['bash', '-c', script], cwd=root, env=env, check=True, capture_output=True, text=True)
			with zipfile.ZipFile(root / 'superwhizkid.zip') as archive:
				names = archive.namelist()
				for required in ('cores/superwhizkid_libretro.so', 'cores64/superwhizkid_libretro.so',
					'info/superwhizkid_libretro.info', 'LICENSE', 'OFL.TXT', 'TERMINUS-FONT-NOTICE.md'):
					self.assertIn(required, names)
				self.assertFalse(any(name.startswith(('bios/', 'standalones/')) for name in names))
			version = (root / 'version.txt').read_text(encoding='ascii').strip()
			self.assertTrue((root / f'whizlang-{version}.zip').is_file())
			self.assertIn(f'WHIZLANG_ASSET=whizlang-{version}.zip', (root / 'workflow-env').read_text())

	def test_release_bundle_builds_and_installs(self):
		with tempfile.TemporaryDirectory() as directory:
			base = Path(directory)
			bios = base / 'synthetic-bios.bin'
			bios.write_bytes(bytes(4096))
			version = (ROOT / 'version.txt').read_text(encoding='ascii').strip()
			archive = base / 'whizlang.zip'
			commit = 'a' * 40
			subprocess.run([sys.executable, str(ROOT / 'tools/package-whizlang.py'), '--output', str(archive),
				'--release-tag', 'v' + version, '--commit', commit, '--bios', str(bios)], check=True, capture_output=True)
			with zipfile.ZipFile(archive) as package:
				names = set(package.namelist())
				prefix = f'whizlang-{version}/'
				for name in ('README.md', 'LICENSE', 'RELEASE_INFO.txt', 'install-vscode.py',
					'src/whizlang/build.py', 'src/whizlang/runtime/cartridge.s',
					'src/whizlang/lib/text.wl', 'src/whizlang/examples/hello.wl',
					'docs/whizlang/WHIZLANG.md', 'docs/roms/F012_GLYPH_ROM_ANALYSIS.md',
					'changelog/WHIZLANG_0.8.3.md',
					'tools/vscode-whizlang/extension.js'):
					self.assertIn(prefix + name, names)
				self.assertFalse(any(name.endswith(('.pyc', '.bin', '.gam')) or '__pycache__/' in name for name in names))
				info = package.read(prefix + 'RELEASE_INFO.txt').decode('utf-8')
				self.assertIn('v' + version, info)
				self.assertIn(commit, info)
				self.assertIn(hashlib.sha256(bios.read_bytes()).hexdigest(), info)
				manifest = json.loads(package.read(prefix + 'tools/vscode-whizlang/package.json'))
				self.assertEqual(manifest['version'], version)
				package.extractall(base)
			bundle = base / f'whizlang-{version}'
			if shutil.which('ca65') and shutil.which('ld65'):
				output = base / 'hello.gam'
				subprocess.run([sys.executable, str(bundle / 'src/whizlang/build.py'),
					str(bundle / 'src/whizlang/examples/hello.wl'), '-o', str(output)], check=True, capture_output=True)
				self.assertEqual(output.stat().st_size, 32768)
			extensions = base / 'extensions'
			subprocess.run([sys.executable, str(bundle / 'install-vscode.py'), '--extensions-dir', str(extensions)],
				check=True, capture_output=True)
			installed = extensions / f'superwhizkid.whizlang-{version}'
			self.assertTrue((installed / 'src/whizlang/diagnostics.py').is_file())
			self.assertTrue((installed / 'src/whizlang/lib/text.wl').is_file())
			self.assertTrue((installed / 'LICENSE').is_file())
			shutil.rmtree(bundle)
			source = base / 'project' / 'main.wl'
			source.parent.mkdir()
			request = {'path': str(source), 'sources': {str(source): 'import text\ndisplay_text("Hi", 0, 0)\n'}}
			result = subprocess.run([sys.executable, str(installed / 'src/whizlang/diagnostics.py')],
				input=json.dumps(request), text=True, capture_output=True, check=True)
			self.assertEqual(json.loads(result.stdout)['diagnostics'], [])

	def test_rejects_invalid_bios_before_creating_archive(self):
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			bios = root / 'synthetic-bios.bin'
			bios.write_bytes(bytes(4095))
			output = root / 'bad.zip'
			result = subprocess.run([sys.executable, str(ROOT / 'tools/package-whizlang.py'), '--output', str(output),
				'--release-tag', 'test', '--commit', 'a' * 40, '--bios', str(bios)], capture_output=True, text=True)
			self.assertNotEqual(result.returncode, 0)
			self.assertIn('4096', result.stderr)
			self.assertFalse(output.exists())


if __name__ == '__main__':
	unittest.main()
