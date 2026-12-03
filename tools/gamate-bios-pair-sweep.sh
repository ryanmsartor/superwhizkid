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

printf '| Cartridge | First LCD match | Next LCD diff | First VRAM match | Next VRAM diff | LCD equal (controlled) | VRAM equal (controlled) | Max pixels [frame] | Max VRAM bytes [frame] |\n'
printf '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |\n'
titles=()
audio_rows=()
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
	if (( ${#fields[@]} != 25 )); then
		echo "unexpected comparator field count for $filename" >&2
		exit 1
	fi
	for index in 0 1 2 3 4 5 10 11 12 13 14 15 16 17 18 19 20 21 22 23 24; do
		if [[ ! ${fields[index]} =~ ^[0-9]+$ ]]; then
			echo "invalid comparator value for $filename" >&2
			exit 1
		fi
	done
	for index in 0 1 2 3 19 20 21 22; do
		[[ ${fields[index]} != 0 ]] || fields[index]=—
	done
	if [[ ${fields[6]} == - && ${fields[7]} == - && ${fields[8]} == - && ${fields[9]} == - ]]; then
		max_pixels=—
		max_vram=—
	elif [[ ${fields[6]} =~ ^[0-9]+$ && ${fields[7]} =~ ^[0-9]+$ &&
			${fields[8]} =~ ^[0-9]+$ && ${fields[9]} =~ ^[0-9]+$ ]]; then
		[[ ${fields[7]} != 0 ]] && fields[7]="[${fields[7]}]" || fields[7]=—
		[[ ${fields[9]} != 0 ]] && fields[9]="[${fields[9]}]" || fields[9]=—
		max_pixels="${fields[6]}<br>${fields[7]}"
		max_vram="${fields[8]}<br>${fields[9]}"
	else
		echo "invalid comparator maximum for $filename" >&2
		exit 1
	fi
	title=${title//|/\\|}
	printf '| %s | %s<br>(%s) | %s<br>(%s) | %s<br>(%s) | %s<br>(%s) | %s<br>(%s) | %s<br>(%s) | %s | %s |\n' \
		"$title" "${fields[0]}" "${fields[19]}" "${fields[1]}" "${fields[20]}" \
		"${fields[2]}" "${fields[21]}" "${fields[3]}" "${fields[22]}" \
		"${fields[4]}" "${fields[12]}" "${fields[5]}" "${fields[13]}" "$max_pixels" "$max_vram"
	for index in 14 15; do
		[[ ${fields[index]} != 0 ]] || fields[index]=—
	done
	[[ ${fields[24]} != 0 ]] && fields[24]="[${fields[24]}]" || fields[24]=—
	printf -v row '| %s | %s | %s | %s | %s<br>%s | %s<br>%s | %s<br>%s |' \
		"$title" "${fields[14]}" "${fields[15]}" "${fields[16]}" \
		"${fields[23]}" "${fields[24]}" "${fields[17]}" "${fields[18]}" "${fields[10]}" "${fields[11]}"
	audio_rows+=("$row")
done
printf '\n| Cartridge | First audio match | Next audio diff | Audio equal | Longest audio diff [start] | Audio active UMC/SWK | Pressed reads UMC/SWK |\n'
printf '| --- | ---: | ---: | ---: | ---: | ---: | ---: |\n'
printf '%s\n' "${audio_rows[@]}"
printf 'completed %d cartridges\n' "${#cartridges[@]}" >&2
