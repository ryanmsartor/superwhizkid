# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from src.whizlang.rom_calls import bank_call_stub, rewrite_bank_calls
from src.whizlang.codegen import Generator
from src.whizlang.parser import parse
from src.whizlang.rom_data import constant_array_owners, segment_local_data
from src.whizlang.rom_inventory import function_spans
from src.whizlang.rom_layout import BankPlan, Placement, banked_linker_assertions, banked_linker_config, plan_banked_sections
from src.whizlang.rom_sections import segment_functions
from src.whizlang.typecheck import analyze_tree

ROOT = Path(__file__).resolve().parents[2]


class RomCallsTests(unittest.TestCase):
	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_highest_banks_in_256k_and_512k_cartridges_execute(self):
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			(root / 'runner.c').write_text('''#include "core/gamate.h"
#include <stdio.h>
#include <stdlib.h>
int main(int argc, char **argv) {
 FILE *f=fopen(argv[1],"rb"); if (!f) return 2; fseek(f,0,SEEK_END); long size=ftell(f); rewind(f);
 unsigned char *rom=malloc(size), bios[GAMATE_BIOS_SIZE]={0};
 if (!rom || fread(rom,1,size,f)!=(size_t)size) return 2; fclose(f);
 struct Gamate g; gamateInit(&g); if (!gamateLoad(&g,rom,size,bios,sizeof bios)) return 3; free(rom);
 g.protectionPassed=true; g.cpu.pc=0x602a; g.cpu.s=0xfd;
 for (int i=0;i<10000 && g.cpu.pc!=0x5fff;i++) gamateCpuStep(&g);
 int ok=g.cpu.pc==0x5fff && g.ram[0x30]==0x5a && g.ram[0x31]==0x5a && g.bank==0 && g.diagnostics.bankWrites==2;
 gamateFree(&g); return ok ? 0 : 1;
}''')
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'), str(root / 'runner.c'),
				str(ROOT / 'src/core/gamate.c'), str(ROOT / 'src/core/cpu.c'),
				str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			for size, bank in ((0x40000, 15), (0x80000, 31)):
				with self.subTest(size=size):
					plan = BankPlan(size, (Placement('TARGET', bank, 0xA000, 5),))
					(root / 'config').write_text(banked_linker_config(plan))
					(root / 'checks.s').write_text(banked_linker_assertions(plan))
					(root / 'program.s').write_text('''.setcpu "6502"
.segment "HEADER"
.res $20
.segment "ENTRY"
.res 9
.segment "RUNTIME"
.byte 0
.segment "CODE"
 lda #0
 sta $40
 jsr wl_bank_call_s1
 lda $30
 sta $31
 jmp $5fff
''' + bank_call_stub('wl_fn_s1', bank, 0x40) + '''
.segment "TARGET"
wl_fn_s1:
 lda #$5a
 sta $30
 rts
''')
					for name in ('program', 'checks'):
						subprocess.run(['ca65', str(root / (name + '.s')), '-o', str(root / (name + '.o'))], check=True)
					subprocess.run(['ld65', '-C', str(root / 'config'), str(root / 'program.o'), str(root / 'checks.o'), '-o', str(root / 'cart')], check=True)
					self.assertEqual((root / 'cart').stat().st_size, size)
					subprocess.run([str(root / 'runner'), str(root / 'cart')], check=True)

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_shared_array_and_two_functions_run_in_same_bank(self):
		source = ('const arr u8 values = [7, 42]\nfunc u8 first():\n return values[0]\nendfunc\n'
			'func u8 second():\n return values[1]\nendfunc\nu8 result = first() + second()\n'
			'asm(\n lda result\n sta $00B\n)\n')
		tree, _ = analyze_tree(parse(source))
		generator = Generator(tree)
		shadow = generator.allocator.place({'name': 'bank shadow', 'symbol': 'bank_shadow', 'modifiers': [],
			'location': {'line': 1, 'column': 1}}, 1, 'internal')['address']
		functions = {'wl_fn_' + node['symbol'] for node in generator.tree['body'] if node['kind'] == 'function'}
		assembly = generator.generate(optimize_assembly_output=False)
		assembly = assembly.replace('wl_entry:\n\tcld\n', f'wl_entry:\n\tcld\n\tlda #$00\n\tsta ${shadow:04X}\n', 1)
		arrays = constant_array_owners(generator, assembly, functions)
		label, (owners, size) = next(iter(arrays.items()))
		self.assertEqual(set(owners), functions)
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			(root / 'original.s').write_text(assembly)
			subprocess.run(['ca65', '-l', str(root / 'original.lst'), str(root / 'original.s'), '-o', str(root / 'original.o')], check=True)
			spans = function_spans((root / 'original.lst').read_text())
			plan = plan_banked_sections(0, [('WL_GROUP_0', size + sum(span.size for span in spans if span.name in functions))])
			assembly = segment_functions(assembly, {name: 'WL_GROUP_0' for name in functions})
			assembly = segment_local_data(assembly, {'wl_group_0': ((label, size),)})
			assembly = rewrite_bank_calls(assembly, {name: 1 for name in functions}, shadow)
			(root / 'program.s').write_text(assembly)
			(root / 'checks.s').write_text(banked_linker_assertions(plan))
			(root / 'config').write_text(banked_linker_config(plan))
			for name, path in (('program', root / 'program.s'), ('checks', root / 'checks.s'),
					('cartridge', ROOT / 'src/whizlang/runtime/cartridge.s')):
				subprocess.run(['ca65', str(path), '-o', str(root / (name + '.o'))], check=True)
			subprocess.run(['ld65', '-C', str(root / 'config'), *(str(root / (name + '.o'))
				for name in ('program', 'checks', 'cartridge')), '-o', str(root / 'cart')], check=True)
			(root / 'runner.c').write_text('''#include "core/gamate.h"
#include <stdio.h>
int main(int argc, char **argv) {
 unsigned char rom[65536], bios[GAMATE_BIOS_SIZE]={0}; FILE *f=fopen(argv[1],"rb");
 if (!f || fread(rom,1,sizeof rom,f)!=sizeof rom) return 2; fclose(f); bios[0x0c]=0x60;
 struct Gamate g; gamateInit(&g); if (!gamateLoad(&g,rom,sizeof rom,bios,sizeof bios)) return 3;
 g.protectionPassed=true; g.cpu.pc=0x6020; g.cpu.s=0xfd; g.ram[0x0b]=0;
 for (int i=0;i<10000 && g.ram[0x0b]!=49;i++) gamateCpuStep(&g);
 int ok=g.ram[0x0b]==49 && g.bank==0; gamateFree(&g); return ok ? 0 : 1;
}''')
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'), str(root / 'runner.c'),
				str(ROOT / 'src/core/gamate.c'), str(ROOT / 'src/core/cpu.c'),
				str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			subprocess.run([str(root / 'runner'), str(root / 'cart')], check=True)

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_generated_function_runs_from_banked_cartridge(self):
		source = ('func u8 helper(u8 value):\n return value + 1\nendfunc\n'
			'u8 result = helper(4)\nasm(\n lda result\n sta $00B\n)\n')
		tree, _ = analyze_tree(parse(source))
		generator = Generator(tree)
		shadow = generator.allocator.place({'name': 'bank shadow', 'symbol': 'bank_shadow',
			'modifiers': [], 'location': {'line': 1, 'column': 1}}, 1, 'internal')['address']
		function = next('wl_fn_' + node['symbol'] for node in generator.tree['body'] if node['kind'] == 'function')
		assembly = generator.generate(optimize_assembly_output=False)
		assembly = assembly.replace('wl_entry:\n\tcld\n', f'wl_entry:\n\tcld\n\tlda #$00\n\tsta ${shadow:04X}\n', 1)
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			(root / 'original.s').write_text(assembly)
			subprocess.run(['ca65', '-l', str(root / 'original.lst'), str(root / 'original.s'), '-o', str(root / 'original.o')], check=True)
			span = next(span for span in function_spans((root / 'original.lst').read_text()) if span.name == function)
			plan = plan_banked_sections(0, [(function.upper(), span.size)])
			assembly = segment_functions(assembly, [function])
			assembly = rewrite_bank_calls(assembly, {function: plan.placements[0].bank}, shadow)
			(root / 'program.s').write_text(assembly)
			(root / 'checks.s').write_text(banked_linker_assertions(plan))
			(root / 'config').write_text(banked_linker_config(plan))
			for name, path in (('program', root / 'program.s'), ('checks', root / 'checks.s'),
					('cartridge', ROOT / 'src/whizlang/runtime/cartridge.s')):
				subprocess.run(['ca65', str(path), '-o', str(root / (name + '.o'))], check=True)
			subprocess.run(['ld65', '-C', str(root / 'config'), *(str(root / (name + '.o'))
				for name in ('program', 'checks', 'cartridge')), '-o', str(root / 'cart')], check=True)
			(root / 'runner.c').write_text('''#include "core/gamate.h"
#include <stdio.h>
int main(int argc, char **argv) {
 unsigned char rom[65536], bios[GAMATE_BIOS_SIZE] = {0};
 FILE *f=fopen(argv[1],"rb"); if (!f || fread(rom,1,sizeof rom,f)!=sizeof rom) return 2; fclose(f);
 bios[0x0c]=0x60; struct Gamate g; gamateInit(&g);
 if (!gamateLoad(&g,rom,sizeof rom,bios,sizeof bios)) return 3;
 g.protectionPassed=true; g.cpu.pc=0x6020; g.cpu.s=0xfd; g.ram[0x0b]=0;
 for (int i=0;i<10000 && g.ram[0x0b]!=5;i++) gamateCpuStep(&g);
 int ok = g.ram[0x0b]==5 && g.bank==0; gamateFree(&g); return ok ? 0 : 1;
}''')
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'), str(root / 'runner.c'),
				str(ROOT / 'src/core/gamate.c'), str(ROOT / 'src/core/cpu.c'),
				str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			subprocess.run([str(root / 'runner'), str(root / 'cart')], check=True)

	def test_shadow_rejects_stack_mirrors_and_non_ram(self):
		for address in (0x100, 0x1ff, 0x400, 0x500, 0x2000):
			with self.subTest(address=address), self.assertRaises(ValueError):
				bank_call_stub('wl_fn_s1', 1, address)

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
 lda #$40
 sta $36
 bit $36
 sed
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
 cld
 clv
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
 bios[0x100] = 0x40; bios[0xffa] = 0; bios[0xffb] = 0xf1; bios[0xffe] = 0; bios[0xfff] = 0xf1;
 int baseline_steps = 10000;
 for (int mode = -1; mode < 2; mode++) for (int point = 0; point < (mode < 0 ? 1 : baseline_steps); point++) {
 struct Gamate g; gamateInit(&g); if (!gamateLoad(&g, rom, sizeof rom, bios, sizeof bios)) return 3;
 g.protectionPassed = true; g.cpu.pc = 0x6000; g.cpu.s = 0xfd; g.cpu.p = 0x20; g.cpu.irqMask = false;
 int steps = 0;
 while (steps < 10000 && g.cpu.pc != 0x5fff) {
  if (mode >= 0 && steps == point) { if (mode == 0) g.irq = true; else g.nmi = true; }
  gamateCpuStep(&g); steps++;
 }
 if (mode < 0) baseline_steps = steps;
 int ok = g.cpu.pc == 0x5fff && g.ram[0x20] == 0x44 && g.ram[0x21] == 0x55 && g.ram[0x22] == 0x66
  && (g.ram[0x23] & 0x49) == 1 && g.ram[0x24] == 0 && g.bank == 0
  && g.ram[0x30] == 0x11 && g.ram[0x31] == 0x22 && g.ram[0x32] == 0x33
  && (g.ram[0x33] & 0x49) == 0x49 && g.ram[0x34] == 0x77 && g.ram[0x35] == 1 && g.cpu.s == 0xfd
  && (mode < 0 || (mode == 0 ? g.diagnostics.irqsTaken == 1 : g.diagnostics.nmisTaken == 1));
 gamateFree(&g); if (!ok) { fprintf(stderr, "mode=%d point=%d steps=%d\\n", mode, point, steps); return 1; }
 } return 0;
}''')
			subprocess.run(['ca65', str(root / 'test.s'), '-o', str(root / 'test.o')], check=True)
			subprocess.run(['ld65', '-C', str(root / 'test.cfg'), str(root / 'test.o'), '-o', str(root / 'test.bin')], check=True)
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'), str(root / 'runner.c'),
				str(ROOT / 'src/core/gamate.c'), str(ROOT / 'src/core/cpu.c'),
				str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			subprocess.run([str(root / 'runner'), str(root / 'test.bin')], check=True)


if __name__ == '__main__':
	unittest.main()
