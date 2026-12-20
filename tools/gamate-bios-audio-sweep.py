#!/usr/bin/env python3
# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Compare continuous UMC/SWK audio without retaining cartridge or audio data."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys


def positive(value):
	try: result = int(value)
	except ValueError: raise argparse.ArgumentTypeError('must be a positive integer')
	if result <= 0: raise argparse.ArgumentTypeError('must be a positive integer')
	return result


def main():
	parser = argparse.ArgumentParser(description=__doc__)
	parser.add_argument('rom_directory', type=Path)
	parser.add_argument('swk_bios', type=Path)
	parser.add_argument('--comparator', type=Path, default=Path('build/gamatebioscompare'))
	parser.add_argument('--frames', type=positive, default=1000)
	parser.add_argument('--jobs', type=positive, default=1)
	parser.add_argument('--campaign', choices=('no_input', 'controller_cycle', 'both'), default='both')
	args = parser.parse_args()
	umc = args.rom_directory / 'gamate_bios_umc.bin'
	if not args.rom_directory.is_dir() or not umc.is_file() or not args.swk_bios.is_file() or not args.comparator.is_file():
		parser.error('ROM directory, UMC BIOS, SWK BIOS, and comparator must exist')
	excluded = {'gamate_bios_umc.bin', 'gamate_bios_bit.bin', 'gamate_bios_swk.bin'}
	games = sorted((p for p in args.rom_directory.glob('*.bin') if p.name.lower() not in excluded
		and p.resolve() != args.swk_bios.resolve()), key=lambda p: p.name.casefold())
	if not games: parser.error('no cartridge files found')
	campaigns = ('no_input', 'controller_cycle') if args.campaign == 'both' else (args.campaign,)
	cases = [(game, campaign) for campaign in campaigns for game in games]

	def compare(case):
		game, campaign = case
		result = subprocess.run([str(args.comparator.resolve()), '--audio-stream', str(game), str(umc),
			str(args.swk_bios), campaign, str(args.frames)], capture_output=True, text=True)
		if result.returncode:
			raise RuntimeError(f'{game.name} ({campaign}): {result.stderr.strip()}')
		fields = result.stdout.strip().split('\t')
		if len(fields) != 10 or not all(field.isdecimal() for field in fields):
			raise RuntimeError(f'{game.name} ({campaign}): invalid comparator output')
		return game.stem.replace('|', '\\|').replace('\t', ' '), campaign, [int(field) for field in fields]

	print(f'# SWK/UMC continuous stereo audio: {args.frames} frames, 48000 Hz')
	print('# First differing sample is 1-based; its frame is when the mismatch was detected.')
	print('# Pending samples are unmatched trailing samples and are excluded from compared totals.')
	print('| Cartridge | Input | Compared | Different | First sample | Detected frame | Unequal frame buffers | Nonzero UMC/SWK | Maximum channel delta | Pending UMC/SWK |')
	print('| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |')
	try:
		with ThreadPoolExecutor(max_workers=args.jobs) as pool:
			for title, campaign, fields in pool.map(compare, cases):
				compared, different, first, frame, unequal, pending_a, pending_b, active_a, active_b, maximum = fields
				print(f'| {title} | {campaign} | {compared} | {different} | {first} | {frame} | {unequal} | {active_a}/{active_b} | {maximum} | {pending_a}/{pending_b} |', flush=True)
	except (OSError, RuntimeError) as error:
		print(f'audio sweep failed: {error}', file=sys.stderr)
		return 1
	print(f'# Completed {len(games)} cartridges x {len(campaigns)} input schedules.')
	return 0


if __name__ == '__main__':
	sys.exit(main())
