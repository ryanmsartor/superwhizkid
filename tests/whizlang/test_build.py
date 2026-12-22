# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import shutil
import contextlib
import hashlib
import io
import tempfile
import subprocess
import sys
import unittest
from pathlib import Path

from src.whizlang.build import build, finalize, SIGNATURE
from src.whizlang.parser import ParseError
from src.whizlang.semantic import SemanticError

ROOT = Path(__file__).resolve().parents[2]


class CartridgeImageTests(unittest.TestCase):
	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_banked_code_can_display_proven_fixed_string(self):
		from src.whizlang.codegen import Generator
		from src.whizlang.parser import parse
		from src.whizlang.typecheck import analyze_tree
		names = ('alpha', 'bravo', 'charlie', 'delta')
		source = ('const str message = "Hi"\nconst tile image = [\n' + ' 11111111\n' * 8 + ']\n'
			'const bitmap picture = [8, 2, 11111111 00000000]\n'
			'const arr u8 stream = [0, 5, 1, $FF, $FE]\n'
			'u16 counter = 0\nfunc void copy(u8 xpos, u8 ypos, u8 width, u8 height, u16 first, u16 second):\n asm(\n'
			' ldx xpos\n ldy ypos\n lda width\n sta $01C\n lda height\n sta $01D\n'
			' lda first[lo]\n sta $000\n lda first[hi]\n sta $001\n'
			' lda second[lo]\n sta $002\n lda second[hi]\n sta $003\n jsr $F015\n )\nendfunc\n'
			'func void draw(tile graphic):\n copy(0, 0, 8, 8, @graphic, @graphic + 8)\nendfunc\n'
			'func void draw_bitmap(bitmap graphic):\n temp u16 plane_bytes = graphic[width][u16] / 8\n'
			' plane_bytes *= graphic[height][u16]\n copy(0, 0, graphic[width], graphic[height], @graphic + 2, @graphic + 2 + plane_bytes)\nendfunc\n'
			'func void draw_stream(u16 pointer):\n asm(\n lda $015\n and #%10111111\n sta $015\n'
			' lda pointer[lo]\n sta $000\n lda pointer[hi]\n sta $001\n jsr $F01B\n )\nendfunc\n'
			'func void show(u16 ptr):\n asm(\n'
			' lda ptr[lo]\n sta $000\n lda ptr[hi]\n sta $001\n ldx #0\n ldy #0\n jsr $F012\n )\nendfunc\n'
			'func void display(str text):\n u8 length = text[len]\n if length == 0:\n  return\n fi\n show(@text)\nendfunc\n')
		for name in names:
			source += f'func void {name}():\n'
			if name == 'alpha': source += ' display("Hi")\n display(message)\n draw(image)\n draw_bitmap(picture)\n draw_stream(@stream[0])\n'
			source += ' counter += 2\n' * 220 + 'endfunc\n'
		source += '\n'.join(f'{name}()\n{name}()' for name in names) + '\nasm(\n lda #$A5\n sta $3F0\n)\n'
		tree, _ = analyze_tree(parse(source))
		generator = Generator(tree)
		symbol = next(n['symbol'] for n in generator.tree['body'] if n.get('name') == 'counter')
		address = generator.addresses[symbol]
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			(root / 'program.wl').write_text(source)
			build(root / 'program.wl', root / 'program.gam', optimize_assembly_output=False)
			self.assertEqual((root / 'program.gam').stat().st_size, 0x10000)
			(root / 'runner.c').write_text('''#include "core/gamate.h"
#include <stdio.h>
int main(int argc, char **argv) {
 unsigned char rom[65536], bios[GAMATE_BIOS_SIZE]={0}; FILE *f=fopen(argv[1],"rb");
 if (!f || fread(rom,1,sizeof rom,f)!=sizeof rom) return 2; fclose(f); bios[0x0c]=0x60; bios[0x12]=0x60; bios[0x15]=0x60; bios[0x1b]=0x60;
 struct Gamate g; gamateInit(&g); if (!gamateLoad(&g,rom,sizeof rom,bios,sizeof bios)) return 3;
 g.protectionPassed=true; g.cpu.pc=0x6020; g.cpu.s=0xfd; int calls=0, copies=0, streams=0;
 for (int i=0;i<1000000;i++) {
  if (g.cpu.pc==0xf012) { unsigned ptr=g.ram[0] | (g.ram[1]<<8);
   if (!g.bank || gamatePeek(&g,ptr)!=2 || gamatePeek(&g,ptr+1)!=0x21 || gamatePeek(&g,ptr+2)!=0x69) return 4; calls++; }
  if (g.cpu.pc==0xf015) { unsigned first=g.ram[0] | (g.ram[1]<<8), second=g.ram[2] | (g.ram[3]<<8);
   unsigned height=g.ram[0x1d];
   if (!g.bank || first<0x6000 || first>=0xa000 || g.ram[0x1c]!=8 || (height!=8 && height!=2) || second!=first+height) return 5;
   for (unsigned j=0;j<height;j++) if (gamatePeek(&g,first+j)!=(height==2 && j==1 ? 0 : 0xff) || gamatePeek(&g,second+j)!=0) return 6; copies++; }
  if (g.cpu.pc==0xf01b) { unsigned ptr=g.ram[0] | (g.ram[1]<<8); unsigned char expected[]={0,5,1,0xff,0xfe};
   if (!g.bank || ptr<0x6000 || ptr+4>=0xa000) return 7;
   for (int j=0;j<5;j++) if (gamatePeek(&g,ptr+j)!=expected[j]) return 8; streams++; }
  gamateCpuStep(&g);
  if (g.ram[0x3f0]==0xa5 && g.ram[ADDRESS]==0xc0 && g.ram[ADDRESS+1]==0x0d && g.bank==0 && calls==4 && copies==4 && streams==2) { gamateFree(&g); return 0; }
 } gamateFree(&g); return 1;
}'''.replace('ADDRESS', str(address)))
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'), str(root / 'runner.c'),
				str(ROOT / 'src/core/gamate.c'), str(ROOT / 'src/core/cpu.c'),
				str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			subprocess.run([str(root / 'runner'), str(root / 'program.gam')], check=True)
	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_automatic_512k_cartridge_executes_all_functions(self):
		from src.whizlang.codegen import Generator
		from src.whizlang.parser import parse
		from src.whizlang.typecheck import analyze_tree
		names = ['worker_' + char for char in 'abcdefghijklmnopqrst']
		source = 'u16 counter=0\n'
		for name in names: source += f'func void {name}():\n' + ' counter += 2\n' * 250 + 'endfunc\n'
		source += '\n'.join(f'{name}()\n{name}()' for name in names) + '\nasm(\n lda #$A5\n sta $3F0\n)\n'
		tree, _ = analyze_tree(parse(source))
		generator = Generator(tree)
		symbol = next(n['symbol'] for n in generator.tree['body'] if n.get('name') == 'counter')
		address = generator.addresses[symbol]
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			(root / 'program.wl').write_text(source)
			build(root / 'program.wl', root / 'program.gam', optimize_assembly_output=False)
			self.assertEqual((root / 'program.gam').stat().st_size, 0x80000)
			(root / 'runner.c').write_text('''#include "core/gamate.h"
#include <stdio.h>
#include <stdlib.h>
int main(int argc, char **argv) {
 FILE *f=fopen(argv[1],"rb"); if (!f) return 2;
 unsigned char *rom=malloc(524288), bios[GAMATE_BIOS_SIZE]={0};
 if (!rom || fread(rom,1,524288,f)!=524288) return 2; fclose(f); bios[0x0c]=0x60;
 struct Gamate g; gamateInit(&g); if (!gamateLoad(&g,rom,524288,bios,sizeof bios)) return 3; free(rom);
 g.protectionPassed=true; g.cpu.pc=0x6020; g.cpu.s=0xfd;
 for (int i=0;i<2000000;i++) { gamateCpuStep(&g);
  if (g.ram[0x3f0]==0xa5 && g.ram[ADDRESS]==0x20 && g.ram[ADDRESS+1]==0x4e && g.bank==0) { gamateFree(&g); return 0; }
 } gamateFree(&g); return 1;
}'''.replace('ADDRESS', str(address)))
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'), str(root / 'runner.c'),
				str(ROOT / 'src/core/gamate.c'), str(ROOT / 'src/core/cpu.c'),
				str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			subprocess.run([str(root / 'runner'), str(root / 'program.gam')], check=True)
	def test_automatic_banking_rejects_inline_assembly(self):
		from src.whizlang.bank_build import build_banked
		from src.whizlang.parser import parse
		from src.whizlang.typecheck import analyze_tree
		tree, _ = analyze_tree(parse('asm(\n sta $C000\n)\n'))
		with tempfile.TemporaryDirectory() as directory:
			with self.assertRaisesRegex(ValueError, r'inline assembly at 1:1'):
				build_banked(tree, directory, Path(directory) / 'unused.o', True, False)

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65')), 'cc65 required')
	def test_automatic_banking_accepts_proven_compositor_inputs(self):
		rows = ' '.join(['11111111'] * 8)
		source = f'''const tile icon = [{rows}]
const u8 icon_selector = icon[sel]
const arr u8 background = [0, icon_selector, 32, $FF, $FE]
func void set_bases(u16 zero, u16 one):
 asm(
  lda zero[lo]
  sta $006
  lda zero[hi]
  sta $007
  lda one[lo]
  sta $008
  lda one[hi]
  sta $009
 )
endfunc
func void stream(u16 pointer):
 asm(
  lda pointer[lo]
  sta $000
  lda pointer[hi]
  sta $001
  jsr $F01B
 )
endfunc
func void init(u8 index, tile image):
 t u8 selector = image[sel]
 asm(
  lda index
  asl
  asl
  asl
  tax
  lda selector
  sta $0063,x
  lda #$80
  sta $0068,x
 )
endfunc
func void process():
 asm(
  jsr $F027
 )
endfunc
'''
		names = ('alpha', 'bravo', 'charlie', 'delta')
		for name in names:
			source += f'func void {name}():\n asm(\n' + '  nop\n' * 10000 + ' )\nendfunc\n'
		source += ('set_bases(icon[p0], icon[p1])\nstream(@background[0])\ninit(0, icon)\nprocess()\n'
			+ '\n'.join(f'{name}()' for name in names) + '\n')
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			(root / 'program.wl').write_text(source, encoding='ascii')
			build(root / 'program.wl', root / 'program.gam', optimize_assembly_output=False)
			self.assertEqual((root / 'program.gam').stat().st_size, 0x10000)

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65')), 'cc65 required')
	def test_expanded_paddlemate_builds_with_proven_bios_descriptors(self):
		source = (ROOT / 'src/whizlang/examples/paddlemate.wl').read_text(encoding='ascii')
		marker = '; Larnch\n\nmain()\n'
		names = [f'padding_{first}{second}' for first in 'ab' for second in 'abcdefghijklmnopqrstuvwxyz'][:41]
		padding = ''
		for name in names:
			padding += f'func void {name}():\n asm(\n' + '  nop\n' * 1000 + ' )\nendfunc\n'
		padding += '\n' + '\n'.join(f'{name}()' for name in names) + '\nmain()\n'
		self.assertIn(marker, source)
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			(root / 'paddlemate-expanded.wl').write_text(source.replace(marker, '; Larnch\n\n' + padding), encoding='ascii')
			build(root / 'paddlemate-expanded.wl', root / 'paddlemate-expanded.gam',
				optimize_assembly_output=False)
			self.assertEqual((root / 'paddlemate-expanded.gam').stat().st_size, 0x10000)

	def test_banked_inline_assembly_classifier(self):
		from src.whizlang.bank_build import _unsafe_asm
		for body in ('nop\n lda #$42\n tax\n clc', 'lda #%1010\n adc #12'):
			with self.subTest(body=body): self.assertFalse(_unsafe_asm({'kind': 'asm', 'body': body}))
		for body in ('sta $C000', 'lda value', 'lda #<label', 'tsx', 'pha', 'jsr $F012', 'jmp target'):
			with self.subTest(body=body): self.assertTrue(_unsafe_asm({'kind': 'asm', 'body': body}))
		for body in ('lda $4000', 'sta $00B', 'asl a', 'sta $4000,x', 'loop:\n dex\n bne loop', 'bne :+\n:\n nop', 'jsr $F000', 'jsr $F030', 'jsr $F033'):
			with self.subTest(body=body): self.assertFalse(_unsafe_asm({'kind': 'asm', 'body': body}, 0x40))
		for body in ('sta $C000', 'lda $6000', 'lda $A000', 'sta $0040', 'lda $0440', 'lda $0500', 'lda $9FFF,x', 'lda $FF80,x', 'lda ($20),y', 'jmp outside', 'wl_fn_s99:\n nop'):
			with self.subTest(body=body): self.assertTrue(_unsafe_asm({'kind': 'asm', 'body': body}, 0x40))
		self.assertTrue(_unsafe_asm({'kind': 'asm', 'body': 'jsr $F027'}, 0x40))
		block = {'kind': 'asm', 'body': 'jsr $F027'}
		self.assertFalse(_unsafe_asm(block, 0x40, proven_pointer_blocks=(id(block),)))
		compositor = 'lda $20\nasl\nasl\nasl\ntax\nlda $30\nsta $61,x\nsta $66,x'
		self.assertFalse(_unsafe_asm({'kind': 'asm', 'body': compositor}, 0x04))
		self.assertTrue(_unsafe_asm({'kind': 'asm', 'body': compositor}, 0x61))
		self.assertTrue(_unsafe_asm({'kind': 'asm', 'body': compositor + '\n bne :+\n :\n'}, 0x04))

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_large_program_automatically_builds_and_runs_banked(self):
		from src.whizlang.codegen import Generator
		from src.whizlang.parser import parse
		from src.whizlang.typecheck import analyze_tree
		names = ('alpha', 'bravo', 'charlie', 'delta', 'echo', 'foxtrot', 'golf', 'hotel')
		array = ', '.join(str(value) for value in range(64))
		source = f'const arr u8 bank_data = [{array}]\nconst u8 SLOT = 9\nconst u16 MARK = $3F0\nconst u8 MAGIC = $A5\nu16 counter = 0\nu8 ticks = 0\nu8 selected = 9\nfunc u8 identity(u8 value):\n return value\nendfunc\nfunc nmi on_event():\n ticks += 1\nendfunc\n'
		for name in names:
			source += f'func void {name}():\n'
			if name == 'alpha': source += ' counter += identity(bank_data[selected % 64])\n counter += bank_data[SLOT]\n'
			source += ' counter += 2\n' * 250
			if name == 'alpha': source += 'asm(\n jsr $F000\n sta $3F4\n jsr $F030\n sta $3F2\n jsr $F033\n sta $3F3\n)\n'
			source += 'endfunc\n'
		source += '\n'.join(f'{name}()\n{name}()' for name in names) + '\nasm(\n ldx #2\nloop:\n dex\n bne loop\n lda counter[lo]\n sta $3F1\n lda #MAGIC\n sta MARK\n)\n'
		tree, _ = analyze_tree(parse(source))
		generator = Generator(tree)
		symbol = next(n['symbol'] for n in generator.tree['body'] if n.get('name') == 'counter')
		address = generator.addresses[symbol]
		tick_symbol = next(n['symbol'] for n in generator.tree['body'] if n.get('name') == 'ticks')
		tick_address = generator.addresses[tick_symbol]
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			(root / 'program.wl').write_text(source)
			build(root / 'program.wl', root / 'program.gam', optimize_assembly_output=False)
			image = (root / 'program.gam').read_bytes()
			self.assertEqual(len(image), 0x20000)
			array_bytes = bytes([64] + list(range(64)))
			self.assertNotIn(array_bytes, image[:0x4000])
			self.assertIn(array_bytes, image[0x4000:])
			self.assertEqual(int.from_bytes(image[:2], 'little'), sum(image[0x1000:0x2000]) & 0xffff)
			(root / 'runner.c').write_text('''#include "core/gamate.h"
#include <stdio.h>
int main(int argc, char **argv) {
 unsigned char rom[131072], bios[GAMATE_BIOS_SIZE]={0}; FILE *f=fopen(argv[1],"rb");
 if (!f || fread(rom,1,sizeof rom,f)!=sizeof rom) return 2; fclose(f); bios[0x0c]=0x60;
 bios[0x000]=0xa9; bios[0x001]=0x2a; bios[0x002]=0x60;
 bios[0x030]=0xa9; bios[0x031]=0x3c; bios[0x032]=0x60; bios[0x033]=0xa9; bios[0x034]=0x5a; bios[0x035]=0x60;
 bios[0x110]=0x20; bios[0x111]=0x23; bios[0x112]=0x60; bios[0x113]=0x40; bios[0xffa]=0x10; bios[0xffb]=0xf1;
 struct Gamate g; gamateInit(&g); if (!gamateLoad(&g,rom,sizeof rom,bios,sizeof bios)) return 3;
 g.protectionPassed=true; g.cpu.pc=0x6020; g.cpu.s=0xfd;
 int injected=0;
 for (int i=0;i<1000000;i++) { if (!injected && g.bank != 0) { g.nmi=true; injected=1; } gamateCpuStep(&g);
  if (g.ram[ADDRESS]==0x64 && g.ram[ADDRESS+1]==0x1f && g.bank==0 && g.ram[TICKADDR]==1 && g.ram[0x3f0]==0xa5 && g.ram[0x3f1]==0x64 && g.ram[0x3f2]==0x3c && g.ram[0x3f3]==0x5a && g.ram[0x3f4]==0x2a) { gamateFree(&g); return 0; }
 } fprintf(stderr,"counter=%02x%02x tick=%u markers=%02x,%02x,%02x bank=%u pc=%04x\\n",
  g.ram[ADDRESS+1],g.ram[ADDRESS],g.ram[TICKADDR],g.ram[0x3f0],g.ram[0x3f1],g.ram[0x3f2],g.bank,g.cpu.pc);
 gamateFree(&g); return 1;
}'''.replace('ADDRESS', str(address)).replace('TICKADDR', str(tick_address)))
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'), str(root / 'runner.c'),
				str(ROOT / 'src/core/gamate.c'), str(ROOT / 'src/core/cpu.c'),
				str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			subprocess.run([str(root / 'runner'), str(root / 'program.gam')], check=True)
			build(root / 'program.wl', root / 'program.gam', optimize_assembly_output=True)
			self.assertEqual((root / 'program.gam').stat().st_size, 0x20000)
			subprocess.run([str(root / 'runner'), str(root / 'program.gam')], check=True)
			# The optimized functions here each exceed a physical bank and must
			# be split into continuations before they can be placed.
			split_source = f'const arr u8 bank_data = [{array}]\nconst u8 SLOT = 9\nconst u16 MARK = $3F0\nconst u8 MAGIC = $A5\nu16 counter = 0\nu8 ticks = 0\nu8 selected = 9\nfunc u8 identity(u8 value):\n return value\nendfunc\nfunc nmi on_event():\n ticks += 1\nendfunc\n'
			for name in names[:4]:
				split_source += f'func void {name}():\n'
				if name == 'alpha': split_source += ' counter += identity(bank_data[selected % 64])\n counter += bank_data[SLOT]\n'
				split_source += ' counter += 2\n' * 500
				if name == 'alpha': split_source += 'asm(\n jsr $F000\n sta $3F4\n jsr $F030\n sta $3F2\n jsr $F033\n sta $3F3\n)\n'
				split_source += 'endfunc\n'
			split_source += '\n'.join(f'{name}()\n{name}()' for name in names[:4])
			split_source += '\nasm(\n ldx #2\nloop:\n dex\n bne loop\n lda counter[lo]\n sta $3F1\n lda #MAGIC\n sta MARK\n)\n'
			(root / 'program.wl').write_text(split_source)
			build(root / 'program.wl', root / 'program.gam')
			self.assertEqual((root / 'program.gam').stat().st_size, 0x20000)
			subprocess.run([str(root / 'runner'), str(root / 'program.gam')], check=True)

	@unittest.skipUnless(shutil.which('ca65') and shutil.which('ld65'), 'cc65 required')
	def test_automatic_banking_uses_64k_for_medium_program(self):
		names = ('alpha', 'bravo', 'charlie', 'delta')
		source = 'u16 counter = 0\n'
		for name in names: source += f'func void {name}():\n' + ' counter += 2\n' * 220 + 'endfunc\n'
		source += '\n'.join(f'{name}()\n{name}()' for name in names) + '\n'
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			(root / 'program.wl').write_text(source)
			report = io.StringIO()
			with contextlib.redirect_stderr(report):
				build(root / 'program.wl', root / 'program.gam', optimize_assembly_output=False, report_rom_inventory=True)
			self.assertEqual((root / 'program.gam').stat().st_size, 0x10000)
			self.assertIn('pre-banking assembly; bank placements follow', report.getvalue())
			self.assertRegex(report.getvalue(), r'wl_fn_s\d+: bank \d+, \$[A-F0-9]{4}, \d+ bytes')

	@unittest.skipUnless(shutil.which('ca65') and shutil.which('ld65'), 'cc65 required')
	def test_unsupported_banked_assembly_preserves_previous_output(self):
		names = ('alpha', 'bravo', 'charlie', 'delta')
		source = 'u16 counter = 0\n'
		for name in names: source += f'func void {name}():\n' + ' counter += 2\n' * 220 + 'endfunc\n'
		source += '\n'.join(f'{name}()\n{name}()' for name in names) + '\nasm(\n lda $A000\n)\n'
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			program, output = root / 'program.wl', root / 'program.gam'
			program.write_text(source)
			output.write_bytes(b'previous build')
			with self.assertRaisesRegex(ValueError, r'inline assembly at .*:\d+:1'):
				build(program, output, optimize_assembly_output=False)
			self.assertEqual(output.read_bytes(), b'previous build')

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_automatic_banking_groups_shared_constant_array(self):
		from src.whizlang.codegen import Generator
		from src.whizlang.parser import parse
		from src.whizlang.typecheck import analyze_tree
		names = ('alpha', 'bravo', 'charlie', 'delta')
		source = ('const arr u8 table = [' + ', '.join(str(i) for i in range(255)) + ']\nu16 counter=0\n'
			'func u8 first():\n return table[7]\nendfunc\nfunc u8 second():\n return table[42]\nendfunc\n')
		for name in names: source += f'func void {name}():\n' + ' counter += 2\n' * 220 + 'endfunc\n'
		source += '\n'.join(f'{name}()\n{name}()' for name in names) + '\ncounter += first()\ncounter += second()\n' + 'counter += 2\n' * 76
		tree, _ = analyze_tree(parse(source))
		generator = Generator(tree)
		symbol = next(n['symbol'] for n in generator.tree['body'] if n.get('name') == 'counter')
		address = generator.addresses[symbol]
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			(root / 'program.wl').write_text(source)
			report = io.StringIO()
			with contextlib.redirect_stderr(report):
				build(root / 'program.wl', root / 'program.gam', optimize_assembly_output=False, report_rom_inventory=True)
			image = (root / 'program.gam').read_bytes()
			self.assertEqual(len(image), 0x10000)
			self.assertIn('wl_group_', report.getvalue())
			self.assertNotIn(bytes([255] + list(range(255))), image[:0x4000])
			self.assertIn(bytes([255] + list(range(255))), image[0x4000:])
			(root / 'runner.c').write_text('''#include "core/gamate.h"
#include <stdio.h>
int main(int argc, char **argv) {
 unsigned char rom[65536], bios[GAMATE_BIOS_SIZE]={0}; FILE *f=fopen(argv[1],"rb");
 if (!f || fread(rom,1,sizeof rom,f)!=sizeof rom) return 2; fclose(f); bios[0x0c]=0x60;
 struct Gamate g; gamateInit(&g); if (!gamateLoad(&g,rom,sizeof rom,bios,sizeof bios)) return 3;
 g.protectionPassed=true; g.cpu.pc=0x6020; g.cpu.s=0xfd;
 for (int i=0;i<1000000;i++) { gamateCpuStep(&g);
  if (g.ram[ADDRESS]==0x89 && g.ram[ADDRESS+1]==0x0e && g.bank==0) { gamateFree(&g); return 0; }
 } gamateFree(&g); return 1;
}'''.replace('ADDRESS', str(address)))
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'), str(root / 'runner.c'),
				str(ROOT / 'src/core/gamate.c'), str(ROOT / 'src/core/cpu.c'),
				str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			subprocess.run([str(root / 'runner'), str(root / 'program.gam')], check=True)

	@unittest.skipUnless(shutil.which('ca65') and shutil.which('ld65'), 'cc65 required')
	def test_automatic_banking_with_optimization_enabled(self):
		names = ('alpha', 'bravo', 'charlie', 'delta')
		source = 'u16 counter = 0\n'
		for name in names: source += f'func void {name}():\n' + ' counter += 2\n' * 300 + 'endfunc\n'
		source += '\n'.join(f'{name}()\n{name}()' for name in names) + '\n'
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			(root / 'program.wl').write_text(source)
			build(root / 'program.wl', root / 'program.gam')
			self.assertEqual((root / 'program.gam').stat().st_size, 0x10000)

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_oversized_branched_functions_execute_after_splitting(self):
		from src.whizlang.codegen import Generator
		from src.whizlang.parser import parse
		from src.whizlang.rom_inventory import function_spans
		from src.whizlang.typecheck import analyze_tree
		names = ('alpha', 'bravo', 'charlie', 'delta')
		source = 'u16 counter = 0\n'
		for name in names:
			source += f'func void {name}():\n' + ' if counter < 60000:\n  counter += 2\n fi\n' * 350 + 'endfunc\n'
		source += '\n'.join(f'{name}()\n{name}()' for name in names) + '\n'
		tree, _ = analyze_tree(parse(source))
		generator = Generator(tree)
		symbol = next(n['symbol'] for n in generator.tree['body'] if n.get('name') == 'counter')
		address = generator.addresses[symbol]
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			(root / 'original.s').write_text(generator.generate())
			subprocess.run(['ca65', '-l', str(root / 'original.lst'), str(root / 'original.s'),
				'-o', str(root / 'original.o')], check=True)
			self.assertTrue(any(span.size > 0x4000 for span in function_spans((root / 'original.lst').read_text())))
			(root / 'program.wl').write_text(source)
			build(root / 'program.wl', root / 'program.gam')
			self.assertEqual((root / 'program.gam').stat().st_size, 0x40000)
			(root / 'runner.c').write_text('''#include "core/gamate.h"
#include <stdio.h>
#include <stdlib.h>
int main(int argc, char **argv) {
 FILE *f=fopen(argv[1],"rb"); if (!f) return 2; fseek(f,0,SEEK_END); long size=ftell(f); rewind(f);
 unsigned char *rom=malloc(size), bios[GAMATE_BIOS_SIZE]={0}; if (!rom || fread(rom,1,size,f)!=(size_t)size) return 2; fclose(f);
 bios[0x0c]=0x60; struct Gamate g; gamateInit(&g); if (!gamateLoad(&g,rom,size,bios,sizeof bios)) return 3; free(rom);
 g.protectionPassed=true; g.cpu.pc=0x6020; g.cpu.s=0xfd;
 for (int i=0;i<1000000;i++) { gamateCpuStep(&g);
  if (g.ram[ADDRESS]==0xe0 && g.ram[ADDRESS+1]==0x15 && g.bank==0) { gamateFree(&g); return 0; }
 } gamateFree(&g); return 1;
}'''.replace('ADDRESS', str(address)))
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'), str(root / 'runner.c'),
				str(ROOT / 'src/core/gamate.c'), str(ROOT / 'src/core/cpu.c'),
				str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			subprocess.run([str(root / 'runner'), str(root / 'program.gam')], check=True)

	def test_checksum_and_layout_validation(self):
		image = bytearray(0x8000)
		image[2] = 1
		image[5:0x1e] = SIGNATURE
		for offset in (0x20, 0x23, 0x26): image[offset] = 0x4c
		image[0x1000:0x2000] = bytes([0xff]) * 0x1000
		result = finalize(image)
		self.assertEqual(int.from_bytes(result[:2], 'little'), 0xf000)
		self.assertEqual(image[:2], b'\0\0')
		with self.assertRaisesRegex(ValueError, 'expected'): finalize(image[:-1])
		image[5] = 0
		with self.assertRaisesRegex(ValueError, 'header'): finalize(image)

	def test_banked_image_checksum_uses_fixed_bank(self):
		for size in (0x10000, 0x20000, 0x40000, 0x80000):
			with self.subTest(size=size):
				image = bytearray(size)
				image[2] = 1
				image[5:0x1e] = SIGNATURE
				for offset in (0x20, 0x23, 0x26): image[offset] = 0x4c
				image[0x1000:0x2000] = bytes([7]) * 0x1000
				image[0x5000:0x6000] = bytes([9]) * 0x1000
				result = finalize(image)
				self.assertEqual(len(result), size)
				self.assertEqual(int.from_bytes(result[:2], 'little'), 0x7000)
				self.assertEqual(result[2:], image[2:])

	@unittest.skipUnless(shutil.which('ca65') and shutil.which('ld65'), 'cc65 required')
	def test_build_and_preserve_output_on_failure(self):
		with tempfile.TemporaryDirectory() as directory:
			output = Path(directory) / 'hello.bin'
			build(ROOT / 'src/whizlang/examples/hello.wl', output)
			image = output.read_bytes()
			self.assertEqual(len(image), 0x8000)
			self.assertEqual(image[5:0x1e], SIGNATURE)
			self.assertEqual(int.from_bytes(image[:2], 'little'), sum(image[0x1000:0x2000]) & 0xffff)
			self.assertTrue(all(image[i] == 0x4c for i in (0x20, 0x23, 0x26)))
			self.assertEqual(image[0x29:0x31], bytes(8))  # Space.
			self.assertEqual(image[0xb9:0xc1], bytes.fromhex('00 44 44 44 7c 44 44 00'))  # H.
			self.assertEqual(hashlib.sha256(image[0x29:0x251]).hexdigest(),
				'd942a047f216a6ce4df49ebdf4ca320ed1bbe9d27c0e13ef6e854341498f848e')
			bad = Path(directory) / 'bad.wl'
			bad.write_text('u8\n')
			with self.assertRaises(ParseError): build(bad, output)
			self.assertEqual(output.read_bytes(), image)

	@unittest.skipUnless(shutil.which('ca65') and shutil.which('ld65'), 'cc65 required')
	def test_rom_inventory_preserves_image(self):
		with tempfile.TemporaryDirectory() as directory:
			output = Path(directory) / 'hello.bin'
			source = ROOT / 'src/whizlang/examples/hello.wl'
			build(source, output)
			original = output.read_bytes()
			result = subprocess.run([sys.executable, str(ROOT / 'src/whizlang/build.py'), str(source),
				'-o', str(output), '--rom-inventory'], capture_output=True, text=True, check=True)
			self.assertRegex(result.stderr, r'wl_fn_s\d+: \d+ bytes \(CODE offset \$[0-9A-F]+\)')
			self.assertRegex(result.stderr, r'wl_entry ROM labels: .*wl_string_\d+')
			self.assertEqual(output.read_bytes(), original)

	@unittest.skipUnless(shutil.which('ca65') and shutil.which('ld65'), 'cc65 required')
	def test_rom_inventory_reports_interrupt_paths(self):
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			source = root / 'interrupts.wl'
			source.write_text('u8 counter = 0\nfunc void add():\n counter += 1\nendfunc\n'
				'func irq tick():\n add()\nendfunc\nfunc nmi link():\n add()\nendfunc\n')
			result = subprocess.run([sys.executable, str(ROOT / 'src/whizlang/build.py'), str(source),
				'-o', str(root / 'game.bin'), '--rom-inventory', '--no-assembly-optimization'],
				capture_output=True, text=True, check=True)
			self.assertRegex(result.stderr, r'wl_fn_s\d+: \d+ bytes \(CODE offset \$[0-9A-F]+\) \[direct IRQ, NMI path\]')

	@unittest.skipUnless(shutil.which('ca65') and shutil.which('ld65'), 'cc65 required')
	def test_custom_and_explicit_default_fonts(self):
		pattern = '[10000000 01000000 00100000 00010000 00001000 00000100 00000010 00000001]'
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			source, output = root / 'game.wl', root / 'game.bin'
			source.write_text(f"const glyph custom_a @ 'A' = {pattern}\nconst glyph custom_space @ $6029 = {pattern}\n"
				f"const glyph custom_last @ '!' = {pattern}\n"
				'u16 ptr = @custom_a\nasm(\n lda ptr\n sta $00B\n)\n')
			build(source, output)
			image = output.read_bytes()
			expected = bytes([128, 64, 32, 16, 8, 4, 2, 1])
			self.assertEqual(image[0x29:0x31], expected)
			self.assertEqual(image[0x81:0x89], expected)
			self.assertEqual(image[0x249:0x251], expected)
			self.assertEqual(image[0x31:0x81] + image[0x89:0x249], bytes(552 - 24))
			self.assertTrue(bytes.fromhex('A2 60 A9 81') in image[0x251:])
			(root / 'custom_font.wl').write_text(f"const glyph custom_a @ 'A' = {pattern}\n")
			source.write_text('import "./custom_font.wl"\n')
			build(source, output)
			self.assertEqual(output.read_bytes()[0x81:0x89], expected)
			self.assertEqual(output.read_bytes()[0x29:0x81], bytes(0x58))
			source.write_text('import "default_font.wl"\n')
			build(source, output)
			self.assertEqual(hashlib.sha256(output.read_bytes()[0x29:0x251]).hexdigest(),
				'd942a047f216a6ce4df49ebdf4ca320ed1bbe9d27c0e13ef6e854341498f848e')

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_custom_font_extent_and_full_reservation_boot(self):
		pattern = '[10000000 01000000 00100000 00010000 00001000 00000100 00000010 00000001]'
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			source = root / 'game.wl'
			source.write_text(f"const glyph custom_a @ 'A' = {pattern}\nasm(\n lda #$4D\n sta $00B\n)\n")
			runner_source = (ROOT / 'tests/whizlang/codegen_runner.c').read_text()
			runner_source = runner_source.replace('uint8_t rom[0x4000]', 'uint8_t rom[0x8000]')
			runner_source = runner_source.replace('bios[0x09] = 0x60;', 'bios[0x0C] = 0x60;\n\tbios[0x09] = 0x60;')
			runner_source = runner_source.replace('machine.cpu.pc = 0x6000;', 'machine.cpu.pc = 0x6020;')
			runner_source = runner_source.replace('machine.cpu.pc != 0x5FFF', 'machine.ram[0x0B] != 0x4D')
			runner_source = runner_source.replace('int completed = machine.cpu.pc == 0x5FFF;', 'int completed = machine.ram[0x0B] == 0x4D;')
			(root / 'runner.c').write_text(runner_source)
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'), str(root / 'runner.c'),
				str(ROOT / 'src/core/gamate.c'), str(ROOT / 'src/core/cpu.c'),
				str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			for full, entry in ((False, 0x6089), (True, 0x6251)):
				with self.subTest(full=full):
					output = root / ('full.bin' if full else 'short.bin')
					args = [sys.executable, str(ROOT / 'src/whizlang/build.py'), str(source), '-o', str(output)]
					if full: args.append('--reserve-full-font-space')
					subprocess.run(args, check=True, capture_output=True, text=True)
					image = output.read_bytes()
					self.assertEqual(int.from_bytes(image[0x21:0x23], 'little'), entry)
					self.assertEqual(image[0x81:0x89], bytes([128, 64, 32, 16, 8, 4, 2, 1]))
					self.assertEqual(image[entry - 0x6000], 0xD8)  # Runtime begins with CLD.
					self.assertEqual(int.from_bytes(image[:2], 'little'), sum(image[0x1000:0x2000]) & 0xFFFF)
					if full: self.assertEqual(image[0x89:0x251], bytes(0x1C8))
					subprocess.run([str(root / 'runner'), str(output), '0'], check=True, capture_output=True, text=True)
			source.write_text('u8 value = 1\nasm(\n lda value\n)\n')
			implicit = root / 'implicit.bin'
			build(source, implicit)
			self.assertEqual(int.from_bytes(implicit.read_bytes()[0x21:0x23], 'little'), 0x6251)

	def test_codegen_can_reserve_empty_font_range(self):
		from src.whizlang.codegen import generate
		from src.whizlang.parser import parse
		from src.whizlang.typecheck import analyze_tree
		tree, _ = analyze_tree(parse('u8 value = 1\n'))
		self.assertNotIn('.segment "FONT"', generate(tree))
		self.assertIn('.res $0228, $00', generate(tree, reserve_full_font_space=True))

	@unittest.skipUnless(shutil.which('ca65') and shutil.which('ld65'), 'cc65 required')
	def test_reject_invalid_or_duplicate_placements(self):
		pattern = '[00000000 00000000 00000000 00000000 00000000 00000000 00000000 00000000]'
		cases = (
			(f"const glyph one @ 'A' = {pattern}\nconst glyph two @ $6081 = {pattern}\n", 'duplicate glyph placement'),
			(f'const glyph one @ $602A = {pattern}\n', 'must be an F012 slot start'),
			(f'const glyph one @ $6251 = {pattern}\n', 'must be an F012 slot start'),
			(f'glyph one @ $6029 = {pattern}\n', 'requires a const glyph'),
			('const u8 one @ $6029 = 1\n', 'requires a const glyph'),
			(f'if true:\n const glyph one @ $6029 = {pattern}\nfi\n', 'must be declared at top level'),
			(f'const glyph one @ (1 + 2) = {pattern}\n', 'must be a character or address literal'),
			('const glyph one @ $6029\n', 'requires an initializer'),
		)
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			for source_text, message in cases:
				with self.subTest(source=source_text), self.assertRaisesRegex((SemanticError, ValueError), message):
					source = root / 'bad.wl'
					source.write_text(source_text)
					build(source, root / 'out.bin')


if __name__ == '__main__': unittest.main()
