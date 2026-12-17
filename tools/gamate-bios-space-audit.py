#!/usr/bin/env python3
# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Inventory SWK BIOS layout and possible padding; do not infer safety or reachability."""

import argparse
import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
START = 0xF000
SIZE = 0x1000


def parse_map(text):
    """Read ld65's segment table, rejecting malformed or overlapping ranges."""
    section = text.split('Segment list:', 1)[1].split('Exports list', 1)[0]
    segments = []
    for line in section.splitlines():
        match = re.fullmatch(r'\s*(\w+)\s+([0-9A-Fa-f]{6})\s+([0-9A-Fa-f]{6})\s+([0-9A-Fa-f]{6})\s+[0-9A-Fa-f]+\s*', line)
        if not match:
            continue
        name, begin, end, length = match.groups()
        begin, end, length = int(begin, 16), int(end, 16), int(length, 16)
        if begin < START or end >= START + SIZE or end - begin + 1 != length:
            raise ValueError(f'invalid segment extent: {name}')
        segments.append({'name': name, 'start': begin, 'end': end, 'size': length})
    segments.sort(key=lambda segment: segment['start'])
    if not segments or any(a['end'] >= b['start'] for a, b in zip(segments, segments[1:])):
        raise ValueError('missing or overlapping BIOS segments')
    return segments


def parse_listing(text, segments, image):
    """Locate source-confirmed .res and all-NOP .repeat blocks in a ca65 listing."""
    bases = {segment['name']: segment['start'] for segment in segments}
    sizes = {segment['name']: segment['size'] for segment in segments}
    records = []
    segment = None
    label = None
    for line in text.splitlines():
        match = re.match(r'^([0-9A-Fa-f]{6})r?\s+\d+\s', line)
        if not match:
            continue
        offset = int(match.group(1), 16)
        source = line[24:].strip().split(';', 1)[0].strip()
        # The listing prints a segment directive at the previous segment's location.
        switched = re.fullmatch(r'\.segment\s+"([^"]+)"', source, re.IGNORECASE)
        if switched:
            if segment in bases:
                records.append({'segment': segment, 'offset': offset, 'source': source, 'label': label})
            segment, label = switched.group(1), None
            continue
        if segment not in bases:
            continue
        name = re.fullmatch(r'([A-Za-z_][A-Za-z_0-9]*):', source)
        if name:
            label = name.group(1)
        records.append({'segment': segment, 'offset': offset, 'source': source, 'label': label,
                        'emits_nop': bool(re.match(r'^\s*EA(?:\s|$)', line[11:24], re.IGNORECASE))})

    found = []
    for index, record in enumerate(records):
        source = record['source']
        kind = None
        next_offset = None
        if re.match(r'^\.res\b', source, re.IGNORECASE):
            kind = 'reserved layout padding'
            for child in records[index + 1:]:
                if child['segment'] != record['segment']:
                    next_offset = sizes[record['segment']]
                    break
                # Continuation rows list the bytes in groups of four with no source text.
                if child['source']:
                    next_offset = child['offset']
                    break
        elif re.fullmatch(r'\.repeat\s+\d+', source, re.IGNORECASE):
            body = []
            for child in records[index + 1:]:
                if child['segment'] != record['segment']:
                    break
                if child['source'].lower() == '.endrepeat':
                    next_offset = child['offset']
                    break
                if child['source']:
                    body.append(child['source'].lower())
            if body == ['nop'] and next_offset is not None:
                kind = 'repeated NOPs'
        if kind is None or next_offset is None or next_offset <= record['offset']:
            continue
        begin = bases[record['segment']] + record['offset']
        length = next_offset - record['offset']
        data = image[begin - START:begin - START + length]
        if len(data) != length:
            raise ValueError('listing extends beyond BIOS image')
        if kind == 'repeated NOPs' and any(byte != 0xEA for byte in data):
            raise ValueError('repeated NOP listing disagrees with linked bytes')
        found.append({'kind': kind, 'segment': record['segment'], 'start': begin,
                      'end': begin + length - 1, 'size': length, 'near': record['label'],
                      'directive': source, 'all_ea': all(byte == 0xEA for byte in data)})
    # Include contiguous standalone NOP instructions; .repeat body lines themselves emit no bytes
    # in the listing and are already accounted for above. Do not infer control-flow reachability.
    singles = [(bases[item['segment']] + item['offset'], item) for item in records
               if item['source'].lower() == 'nop' and item.get('emits_nop')]
    singles.sort(key=lambda pair: pair[0])
    group = []
    def finish_group():
        if len(group) >= 2:
            begin, first = group[0]
            data = image[begin - START:begin - START + len(group)]
            if len(data) != len(group) or any(byte != 0xEA for byte in data):
                raise ValueError('standalone NOP listing disagrees with linked bytes')
            found.append({'kind': 'standalone NOP run', 'segment': first['segment'], 'start': begin,
                          'end': group[-1][0], 'size': len(group), 'near': first['label'],
                          'directive': 'consecutive nop instructions', 'all_ea': True})
    for address, item in singles:
        if group and (address != group[-1][0] + 1 or item['segment'] != group[-1][1]['segment']):
            finish_group()
            group = []
        group.append((address, item))
    finish_group()
    return sorted(found, key=lambda item: item['start'])


def audit(source, config):
    with tempfile.TemporaryDirectory(prefix='swk-bios-space-') as directory:
        temp = Path(directory)
        obj, listing, binary, mapfile = (temp / name for name in ('bios.o', 'bios.lst', 'bios.bin', 'bios.map'))
        subprocess.run(['ca65', str(source), '-o', str(obj), '-l', str(listing)], check=True, cwd=ROOT)
        subprocess.run(['ld65', '-C', str(config), str(obj), '-o', str(binary), '-m', str(mapfile)], check=True, cwd=ROOT)
        image = binary.read_bytes()
        if len(image) != SIZE:
            raise ValueError('expected a 4096-byte BIOS')
        segments = parse_map(mapfile.read_text())
        candidates = parse_listing(listing.read_text(), segments, image)
    gaps = []
    cursor = START
    for segment in segments:
        if cursor < segment['start']:
            gaps.append({'start': cursor, 'end': segment['start'] - 1, 'size': segment['start'] - cursor})
        cursor = segment['end'] + 1
    if cursor < START + SIZE:
        gaps.append({'start': cursor, 'end': START + SIZE - 1, 'size': START + SIZE - cursor})
    return {'sha256': hashlib.sha256(image).hexdigest(), 'size': SIZE,
            'segments': segments, 'linker_gaps': gaps, 'candidates': candidates}


def show(report):
    print('SWK BIOS SHA-256:', report['sha256'])
    print('Segments:')
    for segment in report['segments']:
        print(f"  {segment['name']:<14} ${segment['start']:04X}-${segment['end']:04X}  {segment['size']:4} bytes")
    print('Linker gaps (not established safe):')
    for gap in report['linker_gaps']:
        print(f"  ${gap['start']:04X}-${gap['end']:04X}  {gap['size']} bytes")
    print('Source-confirmed padding and NOP runs (candidates, not established safe):')
    for item in report['candidates']:
        print(f"  ${item['start']:04X}-${item['end']:04X}  {item['size']:3} bytes  "
              f"{item['segment']:<12} {item['kind']:<23} near {item['near'] or '-'}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--json', action='store_true', help='print structured JSON instead of a text report')
    args = parser.parse_args()
    report = audit(ROOT / 'src/bios/gamate_bios.s', ROOT / 'src/bios/gamate_bios.cfg')
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        show(report)


if __name__ == '__main__':
    main()
