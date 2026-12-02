#!/usr/bin/env bash
# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

set -euo pipefail

if (( $# < 2 || $# > 4 )); then
	echo "usage: $0 ROM_DIRECTORY SWK_BIOS [FRAMES=1000] [COMPARATOR=build/gamatebioscompare]" >&2
	exit 2
fi

rom_directory=$1
swk=$2
frames=${3:-1000}
comparator=${4:-build/gamatebioscompare}
umc=$rom_directory/gamate_bios_umc.bin
if [[ ! -d $rom_directory || ! -f $umc || ! -f $swk || ! -x $comparator ||
		! $frames =~ ^[0-9]+$ || $frames =~ ^0+$ ]]; then
	echo "invalid ROM directory, BIOS, frame count, or comparator" >&2
	exit 2
fi

export LC_ALL=C
shopt -s nullglob
cartridges=()
for cartridge in "$rom_directory"/*.bin; do
	[[ -f $cartridge && ! $cartridge -ef $swk ]] || continue
	case ${cartridge##*/} in
		gamate_bios_umc.bin|gamate_bios_bit.bin|gamate_bios_swk.bin) continue ;;
	esac
	cartridges+=("$cartridge")
done
if (( ${#cartridges[@]} == 0 )); then
	echo "no .bin cartridges found" >&2
	exit 2
fi

printf '| Cartridge | First LCD match | Next LCD diff | First VRAM match | Next VRAM diff | LCD equal | VRAM equal | Max pixels (frame) | Max VRAM bytes | Pressed reads UMC/SWK |\n'
printf '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |\n'
titles=()
for cartridge in "${cartridges[@]}"; do
	filename=${cartridge##*/}
	title=$(printf '%s' "$filename" | sed -E 's/ \((Bit Corp|UMC|Phinnex|World)\).*\.bin$//; s/\.bin$//')
	for previous in "${titles[@]}"; do
		if [[ $previous == "$title" ]]; then
			echo "duplicate cartridge title in table: $title" >&2
			exit 1
		fi
	done
	titles+=("$title")
	printf 'comparing %s\n' "$filename" >&2
	result=$("$comparator" --pair "$cartridge" "$umc" "$swk" "$frames")
	if [[ $result == *$'\n'* ]]; then
		echo "unexpected comparator output for $filename" >&2
		exit 1
	fi
	IFS=$'\t' read -r -a fields <<< "$result"
	if (( ${#fields[@]} != 11 )); then
		echo "unexpected comparator field count for $filename" >&2
		exit 1
	fi
	for field in "${fields[@]}"; do
		if [[ ! $field =~ ^[0-9]+$ ]]; then
			echo "invalid comparator value for $filename" >&2
			exit 1
		fi
	done
	for index in 0 1 2 3 7; do
		[[ ${fields[index]} != 0 ]] || fields[index]=—
	done
	title=${title//|/\\|}
	printf '| %s | %s | %s | %s | %s | %s | %s | %s (%s) | %s | %s/%s |\n' \
		"$title" "${fields[0]}" "${fields[1]}" "${fields[2]}" "${fields[3]}" \
		"${fields[4]}" "${fields[5]}" "${fields[6]}" "${fields[7]}" "${fields[8]}" \
		"${fields[9]}" "${fields[10]}"
done
printf 'completed %d cartridges\n' "${#cartridges[@]}" >&2
