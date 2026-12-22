# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from src.whizlang.rom_calls import bank_call_stub, rewrite_bank_calls

ROOT = Path(__file__).resolve().parents[2]


class RomCallsTests(unittest.TestCase):
	def test_rewrite_calls_and_reject_code_addresses(self):
		assembly = '.segment "CODE"\nwl_entry:\n jsr wl_fn_s1 ; call\n rts\nwl_fn_s1:\n rts\nwl_irq:\n rts\n'
		result = rewrite_bank_calls(assembly, {'wl_fn_s1': 1}, 0x40)
		self.assertIn('jsr wl_bank_call_s1; call', result)
		self.assertIn('wl_bank_call_s1:', result)
		self.assertIn('jsr wl_fn_s1', result)
		for bad in ('lda #<wl_fn_s1', 'jmp wl_fn_s1', '.word wl_fn_s1'):
			with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, 'non-call'):
				rewrite_bank_calls(assembly.replace('jsr wl_fn_s1', bad), {'wl_fn_s1': 1}, 0x40)
		with self.assertRaisesRegex(ValueError, 'missing'):
			rewrite_bank_calls(assembly, {'wl_fn_s2': 1}, 0x40)

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_nested_calls_preserve_registers_flags_and_restore_banks(self):
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			assembly = '''.setcpu "6502"
.segment "CODE"
 lda #0
 sta $0040
 lda #$11
 ldx #$22
 ldy #$33
 sec
 jsr wl_bank_call_s1
 sta $20
 stx $21
 sty $22
 php
 pla
 sta $23
 lda $0040
 sta $24
 jmp $5fff
''' + bank_call_stub('wl_fn_s1', 1, 0x40) + bank_call_stub('wl_fn_s2', 2, 0x40) + '''
.segment "BANK1"
wl_fn_s1:
 sta $30
 stx $31
 sty $32
 php
 pla
 sta $33
 jsr wl_bank_call_s2
 sta $34
 lda $0040
 sta $35
 lda #$44
 ldx #$55
 ldy #$66
 sec
 rts
.segment "BANK2"
wl_fn_s2:
 lda #$77
 rts
'''
			(root / 'test.s').write_text(assembly)
			(root / 'test.cfg').write_text('MEMORY { F: start=$6000,size=$4000,file=%O,fill=yes; '
				'B1: start=$A000,size=$4000,file=%O,fill=yes; B2: start=$A000,size=$4000,file=%O,fill=yes; '
				'B3: start=$A000,size=$4000,file=%O,fill=yes; }\n'
				'SEGMENTS { CODE: load=F,type=ro; BANK1: load=B1,type=ro; BANK2: load=B2,type=ro; }\n')
			(root / 'runner.c').write_text('''#include "core/gamate.h"
#include <stdio.h>
int main(int argc, char **argv) {
 unsigned char rom[65536], bios[GAMATE_BIOS_SIZE] = {0};
 FILE *f = fopen(argv[1], "rb"); if (!f || fread(rom, 1, sizeof rom, f) != sizeof rom) return 2; fclose(f);
 struct Gamate g; gamateInit(&g); if (!gamateLoad(&g, rom, sizeof rom, bios, sizeof bios)) return 3;
 g.protectionPassed = true; g.cpu.pc = 0x6000; g.cpu.s = 0xfd;
 for (int i = 0; i < 10000 && g.cpu.pc != 0x5fff; i++) gamateCpuStep(&g);
 int ok = g.cpu.pc == 0x5fff && g.ram[0x20] == 0x44 && g.ram[0x21] == 0x55 && g.ram[0x22] == 0x66
  && (g.ram[0x23] & 1) && g.ram[0x24] == 0 && g.bank == 0
  && g.ram[0x30] == 0x11 && g.ram[0x31] == 0x22 && g.ram[0x32] == 0x33
  && (g.ram[0x33] & 1) && g.ram[0x34] == 0x77 && g.ram[0x35] == 1 && g.cpu.s == 0xfd;
 gamateFree(&g); return ok ? 0 : 1;
}''')
			subprocess.run(['ca65', str(root / 'test.s'), '-o', str(root / 'test.o')], check=True)
			subprocess.run(['ld65', '-C', str(root / 'test.cfg'), str(root / 'test.o'), '-o', str(root / 'test.bin')], check=True)
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'), str(root / 'runner.c'),
				str(ROOT / 'src/core/gamate.c'), str(ROOT / 'src/core/cpu.c'),
				str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			subprocess.run([str(root / 'runner'), str(root / 'test.bin')], check=True)


if __name__ == '__main__':
	unittest.main()
