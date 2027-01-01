#!/usr/bin/env python3
# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Build the Neo6502 fork in an isolated copy under the build directory."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys


def main():
	parser = argparse.ArgumentParser(description=__doc__)
	parser.add_argument('--source', type=Path, required=True)
	parser.add_argument('--workspace', type=Path, required=True)
	parser.add_argument('--make', required=True)
	parser.add_argument('--overlay', type=Path)
	args = parser.parse_args()
	source = args.source.resolve()
	workspace = args.workspace.resolve()
	if not (source / 'core/firmware/CMakeLists.txt').is_file():
		parser.error('firmware submodule is not initialized; run git submodule update --init')
	missing = [name for name in ('64tass', 'arm-none-eabi-gcc', 'arm-none-eabi-g++', 'zip')
		if not shutil.which(name)]
	python = shutil.which('python3')
	if not python:
		missing.append('python3')
	else:
		for name in ('PIL', 'git'):
			if subprocess.run([python, '-c', f'import {name}'], capture_output=True).returncode:
				missing.append('python3 module ' + name)
	if missing:
		parser.error('missing build dependencies: ' + ', '.join(missing))
	if workspace == source or source in workspace.parents or workspace in source.parents:
		parser.error('workspace and source must be separate directories')
	workspace.mkdir(parents=True, exist_ok=True)
	copy = workspace / 'source'
	if copy.exists():
		shutil.rmtree(copy)
	shutil.copytree(source, copy, ignore=shutil.ignore_patterns('.git', 'build', 'bin', '__pycache__', '*.pyc'))
	if args.overlay:
		overlay = args.overlay.resolve()
		if not overlay.is_dir():
			parser.error('firmware overlay directory does not exist')
		shutil.copytree(overlay, copy, dirs_exist_ok=True)
		overlay_cmake = copy / 'core/firmware/overlay.cmake'
		if overlay_cmake.is_file():
			with (copy / 'core/firmware/CMakeLists.txt').open('a') as cmake:
				cmake.write('\ninclude("${CMAKE_CURRENT_LIST_DIR}/overlay.cmake")\n')
	# Prevent the fork's version script from identifying the parent repository.
	environment = os.environ.copy()
	environment['GIT_CEILING_DIRECTORIES'] = str(workspace)
	try:
		# The fork's image converter targets share temporary build filenames.
		subprocess.run([args.make, '-j1', 'firmware'], cwd=copy, env=environment, check=True)
	except subprocess.CalledProcessError as error:
		return error.returncode
	for storage in ('usb', 'sd'):
		artifact = copy / 'bin' / f'firmware_{storage}.uf2'
		if not artifact.is_file():
			print(f'expected firmware artifact missing: {artifact.name}', file=sys.stderr)
			return 1
		shutil.copy2(artifact, workspace / artifact.name)
	print(f'Firmware artifacts written to {workspace}')
	return 0


if __name__ == '__main__':
	sys.exit(main())
