# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Interrupt declaration and synthetic cartridge callback coverage."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from src.whizlang.build import build
from src.whizlang.codegen import Generator, generate
from src.whizlang.parser import ParseError, parse
from src.whizlang.semantic import SemanticError, resolve
from src.whizlang.typecheck import analyze

ROOT = Path(__file__).resolve().parents[2]


class InterruptTests(unittest.TestCase):
	def test_handler_workspace_tracks_callees_and_unsafe_writes(self):
		generator = Generator.__new__(Generator)
		generator.lines = ['wl_fn_irq:', ' sta $00A9', ' jsr wl_fn_helper', ' rts',
			'wl_fn_helper:', ' inc $04AA', ' rts', 'wl_fn_other:', ' sta $00AB', ' rts']
		ranges = {'irq': (0, 4), 'helper': (4, 7), 'other': (7, 10)}
		workspace = {0xa9, 0xaa, 0xab}
		self.assertEqual(generator.interrupt_workspace({'symbol': 'irq'}, ranges, workspace), [0xa9, 0xaa])
		for instruction in ('sta ($04),y', 'sta $00a9,x', 'jsr $f012', '.byte $85, $ab', 'jmp unknown'):
			with self.subTest(instruction=instruction):
				generator.lines[5] = instruction
				self.assertEqual(generator.interrupt_workspace({'symbol': 'irq'}, ranges, workspace), sorted(workspace))
		generator.lines[5] = 'sta $4000,x'
		self.assertEqual(generator.interrupt_workspace({'symbol': 'irq'}, ranges, workspace), [0xa9])

	def test_large_foreground_buffer_does_not_block_small_handler(self):
		source = ('func void consume(arr u8 values):\n asm(\n lda values\n )\nendfunc\n'
			'func void process(str text):\n consume(text[arr u8])\nendfunc\n'
			'process("' + 'A' * 255 + '")\nfunc irq tick():\nendfunc\n')
		tree, _ = analyze(source)
		generator = Generator(tree)
		self.assertEqual([capacity for _, capacity in generator.collection_conversions.values()], [255])
		assembly = generator.generate(optimize_assembly_output=False)
		wrapper = assembly.split('wl_irq:\n', 1)[1].split('\nrts', 1)[0].split('.export wl_nmi', 1)[0]
		self.assertEqual(wrapper.count('\tpha'), 3)  # A, X, and Y only
		unsafe, _ = analyze(source.replace('func irq tick():\nendfunc', 'func irq tick():\n asm(\n sta ($04),y\n )\nendfunc'))
		with self.assertRaisesRegex(SemanticError, 'interrupt workspace exceeds stack capacity'):
			generate(unsafe)

	def test_validation_and_roots(self):
		for source, message in [
			('func irq alpha():\nendfunc\nfunc irq beta():\nendfunc\n', 'duplicate irq handler'),
			('func nmi u8 alpha():\n return 1\nendfunc\n', 'return void'),
			('func irq alpha(u8 x):\nendfunc\n', 'no parameters'),
			('if true:\n func irq alpha():\n endfunc\nfi\n', 'top-level'),
		]:
			with self.subTest(source=source), self.assertRaisesRegex(SemanticError, message):
				resolve(parse(source))
		tree, _ = analyze('func irq tick():\nendfunc\nfunc nmi void link():\nendfunc\n')
		asm = generate(tree)
		self.assertIn('.export wl_irq\nwl_irq:\n\tphp', asm)
		self.assertIn('.export wl_nmi\nwl_nmi:\n\tphp', asm)
		with self.assertRaises(ParseError): parse('irq func void old_order():\nendfunc\n')
		analyze('f nmi linked():\nendf\n')
		empty, _ = analyze('func irq void tick():\nendfunc\n')
		self.assertIn('.export wl_nmi\nwl_nmi:\n\trts', generate(empty))

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_callbacks_preserve_registers_and_workspace(self):
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			source, image = root / 'game.wl', root / 'game.bin'
			source.write_text('u8 counter = 0\nfunc void add(u8 amount):\n temp u8 copy = amount\n counter += copy\nendfunc\nfunc irq tick():\n add(1)\n asm(\n lda counter\n sta $00B\n )\nendfunc\nfunc nmi void link():\n add(1)\n asm(\n lda counter\n sta $00B\n )\nendfunc\n')
			build(source, image)
			runner = root / 'runner.c'
			runner.write_text(r'''#include "core/gamate.h"
#include <stdio.h>
#include <string.h>
int main(int argc,char **argv) {
 if(argc!=2)return 2; unsigned char rom[0x8000], bios[GAMATE_BIOS_SIZE]={0};
 FILE *f=fopen(argv[1],"rb"); if(!f)return 2; if(fread(rom,1,sizeof rom,f)!=sizeof rom)return 2; fclose(f);
 struct Gamate g; gamateInit(&g); if(!gamateLoad(&g,rom,sizeof rom,bios,sizeof bios))return 2;
 g.protectionPassed=true;
 for(unsigned pass=0;pass<2;pass++) {
  for(unsigned i=0;i<0x100;i++)g.ram[i]=0x5a;
  g.ram[2]=9; g.cpu.pc=pass?0x6023:0x6026; g.cpu.s=0xfd;
  g.ram[0x1fe]=0xfe; g.ram[0x1ff]=0x5f;
  g.cpu.a=0x32; g.cpu.x=0x54; g.cpu.y=0x76; g.cpu.p=0x29;
  unsigned steps=0; while(g.cpu.pc!=0x5fff && steps++<10000)gamateCpuStep(&g);
  if(g.cpu.pc!=0x5fff || g.cpu.s!=0xff || g.cpu.a!=0x32 || g.cpu.x!=0x54 || g.cpu.y!=0x76 || g.cpu.p!=0x29 || g.ram[2]!=10 || g.ram[11]!=10)return 3;
  for(unsigned i=0;i<0x100;i++) if(i!=2 && i!=11 && g.ram[i]!=0x5a)return 4;
 }
 gamateFree(&g);return 0;
}''')
			exe = root / 'runner'
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'), str(runner),
				str(ROOT / 'src/core/gamate.c'), str(ROOT / 'src/core/cpu.c'),
				str(ROOT / 'src/core/disassembler.c'), '-o', str(exe)], check=True)
			subprocess.run([str(exe), str(image)], check=True)

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_irq_and_nmi_interrupt_inflight_bcd_arithmetic(self):
		# The synthetic BIOS delivers real CPU interrupts, calls the cartridge callback,
		# and returns with RTI. No commercial firmware or cartridge data is used.
		source_text = '''bcd24 foreground = 999999
foreground += 1
foreground -= 1
asm(
 lda foreground[lo]
 sta $3F4
 lda foreground[mid]
 sta $3F5
 lda foreground[hi]
 sta $3F6
 lda #$A5
 sta $3F7
)
func irq tick():
 temp bcd24 work = 9999FF
 work += 1
 asm(
  clc
  lda #$09
  adc #$01
  sta $3F2
  inc $3F0
 )
endfunc
func nmi link():
 temp bcd24 work = 9999FF
 work += 1
 asm(
  clc
  lda #$09
  adc #$01
  sta $3F3
  inc $3F1
 )
endfunc
'''
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			source, image = root / 'game.wl', root / 'game.bin'
			source.write_text(source_text)
			runner = root / 'runner.c'
			runner.write_text(r'''/* Synthetic BIOS IRQ/NMI harness for WhizLang decimal arithmetic. */
#include "core/gamate.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
int main(int argc, char **argv) {
 if (argc != 5) return 2;
 unsigned char rom[0x8000], bios[GAMATE_BIOS_SIZE] = {0};
 FILE *file = fopen(argv[1], "rb");
 if (!file || fread(rom, 1, sizeof rom, file) != sizeof rom) return 2;
 fclose(file);
 bios[0x00c] = 0x60; /* F00C synthetic stub. */
 bios[0x100] = 0x20; bios[0x101] = 0x26; bios[0x102] = 0x60; bios[0x103] = 0x40;
 bios[0x110] = 0x20; bios[0x111] = 0x23; bios[0x112] = 0x60; bios[0x113] = 0x40;
 bios[0xffa] = 0x10; bios[0xffb] = 0xf1;
 bios[0xffe] = 0x00; bios[0xfff] = 0xf1;
 struct Gamate g;
 gamateInit(&g);
 if (!gamateLoad(&g, rom, sizeof rom, bios, sizeof bios)) return 2;
 g.protectionPassed = true;
 memset(&g.ram[0x3f0], 0, 8);
 g.cpu.pc = 0x6020; g.cpu.p = 0x20; g.cpu.s = 0xff; g.cpu.irqMask = false;
 int injected = 0, resumed = 0, hits = 0;
 struct GamateCpu saved = {0};
 unsigned char saved_ram[sizeof g.ram];
 int nmi = argv[2][0] == 'n';
 int subtract = argv[3][0] == 's';
 for (unsigned steps = 0; steps < 200000 && g.ram[0x3f7] != 0xa5; ++steps) {
  unsigned opcode = gamatePeek(&g, g.cpu.pc);
  int decimal = (g.cpu.p & 0x08) != 0;
  gamateCpuStep(&g);
  int target = subtract ? (opcode == 0xe5 || opcode == 0xe9 || opcode == 0xed) : (opcode == 0x65 || opcode == 0x69 || opcode == 0x6d);
  if (!injected && decimal && target && ++hits == atoi(argv[4])) {
   saved = g.cpu;
   memcpy(saved_ram, g.ram, sizeof saved_ram);
   if (nmi) g.nmi = true; else g.irq = true;
   gamateCpuStep(&g);
   if (g.cpu.pc != (nmi ? 0xf110 : 0xf100)) return 3;
   injected = 1;
  }
  if (injected && !resumed && g.cpu.pc == saved.pc && g.cpu.s == saved.s) {
   if (g.cpu.a != saved.a || g.cpu.x != saved.x || g.cpu.y != saved.y || g.cpu.p != saved.p || g.cpu.irqMask != saved.irqMask) return 4;
   for (unsigned i = 0; i < sizeof g.ram; ++i) {
    if ((i >= 0x100 && i < 0x200) || (i >= 0x3f0 && i <= 0x3f3)) continue;
    if (g.ram[i] != saved_ram[i]) return 5;
   }
   resumed = 1;
  }
 }
 int ok = injected && resumed && g.ram[0x3f7] == 0xa5 && g.ram[0x3f4] == 0x99 && g.ram[0x3f5] == 0x99 && g.ram[0x3f6] == 0x99 &&
  g.ram[nmi ? 0x3f1 : 0x3f0] == 1 && g.ram[nmi ? 0x3f3 : 0x3f2] == 10 &&
  (nmi ? g.diagnostics.nmisTaken == 1 : g.diagnostics.irqsTaken == 1);
 if (!ok) fprintf(stderr, "injected=%d resumed=%d pc=%04x marker=%02x result=%02x%02x%02x handlers=%u/%u binary=%u/%u irqs=%llu nmis=%llu\n", injected, resumed, g.cpu.pc, g.ram[0x3f7], g.ram[0x3f6], g.ram[0x3f5], g.ram[0x3f4], g.ram[0x3f0], g.ram[0x3f1], g.ram[0x3f2], g.ram[0x3f3], (unsigned long long)g.diagnostics.irqsTaken, (unsigned long long)g.diagnostics.nmisTaken);
 gamateFree(&g);
 return ok ? 0 : 6;
}''')
			exe = root / 'runner'
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'), str(runner),
				str(ROOT / 'src/core/gamate.c'), str(ROOT / 'src/core/cpu.c'),
				str(ROOT / 'src/core/disassembler.c'), '-o', str(exe)], check=True)
			for optimize in (True, False):
				build(source, image, optimize_assembly_output=optimize)
				for interrupt in ('irq', 'nmi'):
					for operation in ('add', 'subtract'):
						for byte in (1, 2, 3):
							with self.subTest(optimize=optimize, interrupt=interrupt, operation=operation, byte=byte):
								subprocess.run([str(exe), str(image), interrupt, operation, str(byte)], check=True)
