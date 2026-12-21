# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Bitmap layout, bounds, copying, and synthetic BIOS calling convention."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from src.whizlang.codegen import CodegenError, Generator, generate
from src.whizlang.parser import ParseError, parse
from src.whizlang.semantic import SemanticError
from src.whizlang.typecheck import analyze

ROOT = Path(__file__).resolve().parents[2]
VISUAL = '[16, 3, 0123012301230123 1.......2....... 3333333300000000]'
PACKED = '[16, 3, $55 $80 $FF $55 $00 $00 $33 $00 $FF $33 $80 $00]'
DATA = [16, 3, 0x55, 0x80, 0xff, 0x55, 0, 0, 0x33, 0, 0xff, 0x33, 0x80, 0]


class BitmapTests(unittest.TestCase):
	def test_early_constant_bitmap_headers_require_a_single_safe_call(self):
		function = ('func u16 plane_size(bitmap image):\n'
			' t u16 bytes = image[width][u16] / 8\n'
			' bytes *= image[height][u16]\n return bytes\nendfunc\n')
		literal = '[16, 3, 0123012301230123 1.......2....... 3333333300000000]'
		for declaration, calls, extra, expected in (
			('const bitmap picture = ' + literal, 'u16 value = plane_size(picture)', '', 2),
			('bitmap picture = ' + literal, 'u16 value = plane_size(picture)', '', 0),
			('const bitmap picture = ' + literal, 'u16 value = plane_size(picture)\nu16 other = plane_size(picture)', '', 0),
			('const bitmap picture = ' + literal, 'u16 value = plane_size(picture)', 'func irq tick():\nendfunc\n', 0),
			('const bitmap picture = ' + literal, 'u16 value = plane_size(picture)', 'asm(\n jsr $6000\n)\n', 0)):
			with self.subTest(declaration=declaration, calls=calls, extra=extra):
				source = function + declaration + '\n' + calls + '\n' + extra + 'asm(\n lda value\n)\n'
				tree, _ = analyze(source)
				generator = Generator(tree)
				generator.generate()
				self.assertEqual(len(generator.early_bitmap_headers), expected)
				generator = Generator(tree)
				generator.generate(optimize_assembly_output=False)
				self.assertEqual(generator.early_bitmap_headers, {})
		wrapper = (function + 'func u16 forward(bitmap image):\n return plane_size(image)\nendfunc\n'
			'const bitmap picture = ' + literal + '\nu16 value = forward(picture)\nasm(\n lda value\n)\n')
		tree, _ = analyze(wrapper)
		generator = Generator(tree)
		generator.generate()
		self.assertEqual(generator.early_bitmap_headers, {})

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_early_constant_bitmap_headers_execute_equivalently(self):
		source = ('func u16 plane_size(bitmap image):\n'
			' t u16 bytes = image[width][u16] / 8\n'
			' bytes *= image[height][u16]\n return bytes\nendfunc\n'
			'const bitmap picture = [16, 3, 0123012301230123 1.......2....... 3333333300000000]\n'
			'u16 value = plane_size(picture)\n'
			'asm(\n lda value\n sta $00B\n jsr $F009\n lda value+1\n sta $00B\n jsr $F009\n)\n')
		tree, _ = analyze(source)
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/codegen_runner.c'), str(ROOT / 'src/core/gamate.c'),
				str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			(root / 'link.cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			outputs = []
			for enabled in (False, True):
				generator = Generator(tree)
				assembly = generator.generate(optimize_assembly_output=enabled)
				self.assertEqual(len(generator.early_bitmap_headers), 2 if enabled else 0)
				(root / 'program.s').write_text(assembly)
				subprocess.run(['ca65', str(root / 'program.s'), '-o', str(root / 'program.o')], check=True)
				subprocess.run(['ld65', '-C', str(root / 'link.cfg'), str(root / 'program.o'), '-o', str(root / 'program.bin')], check=True)
				result = subprocess.run([str(root / 'runner'), str(root / 'program.bin'), '0'], capture_output=True, text=True, check=True)
				outputs.append(result.stdout)
			self.assertEqual(outputs, ['wait counter=6\nwait counter=0\n'] * 2)

	def test_constant_bitmap_conversions(self):
		source = ('const bmp picture = [8 1 $55 $AA]\n'
			'const u16 width_value = picture[width][u16]\n'
			'const u16 byte_value = picture[1][u16]\n'
			'asm(\n lda width_value\n lda byte_value\n)\n')
		tree, _ = analyze(source)
		generator = Generator(tree)
		declarations = {node.get('name'): node for node in generator.tree['body']}
		for name, expected in (('width_value', 8), ('byte_value', 0xAA)):
			self.assertEqual(generator.scalar_constant(declarations[name], declarations[name]), expected)

	def test_bmp_alias(self):
		for literal in (VISUAL, PACKED):
			source = ('func u8 get_width(bmp image):\n return image[width]\nendfunc\n'
				'const bmp image = ' + literal + '\nu8 width_value = get_width(image)\n'
				'asm(\n lda width_value\n)\n')
			tree, _ = analyze(source)
			generator = Generator(tree)
			decl = next(node for node in generator.tree['body'] if node.get('name') == 'image')
			self.assertEqual(generator.graphic_bytes(decl['value'], decl, 'bitmap'), DATA)
			self.assertIn('wl_constant_', generator.generate())

	def test_visual_and_packed_layout(self):
		for literal in (VISUAL, PACKED):
			tree, _ = analyze('bitmap image = ' + literal + '\nasm(\n lda image\n)\n')
			generator = Generator(tree)
			decl = next(node for node in generator.tree['body'] if node.get('name') == 'image')
			self.assertEqual(generator.graphic_bytes(decl['value'], decl, 'bitmap'), DATA)
			self.assertEqual(generator.allocator.size(decl), len(DATA))

	def test_invalid_dimensions_and_copy(self):
		for literal in ('[0 1 0 0]', '[7 1 0 0]', '[256 1 0 0]', '[8 0]',
			'[8 256 0 0]', '[16 1 00000000]', '[8 1 256 0]', '[8 1 0]'):
			with self.subTest(literal=literal), self.assertRaises(ParseError): parse('bitmap image = ' + literal + '\n')
		for source in ('bitmap x = [8 1 01230123]\nx[width] = 8\n',
			'const bitmap x = [8 1 01230123]\nx[0] = 1\n',
			'func void modify(bitmap image):\n image[0] = 1\nendfunc\nconst bitmap x = [8 1 01230123]\nmodify(x)\n',
			'func bitmap x():\nendfunc\n'):
			with self.subTest(source=source), self.assertRaises(SemanticError): analyze(source)
		for source in ('bitmap x = [8 1 01230123]\nu8 value = x[2]\nasm(\n lda value\n)\n',
			'bitmap x = [8 1 01230123]\nbitmap y = [8 2 01230123 01230123]\nx = y\n',
			'bitmap x = [16 1 0123012301230123]\nbitmap y = [8 2 01230123 01230123]\nx = y\n'):
			with self.subTest(source=source), self.assertRaises(SemanticError):
				tree, _ = analyze(source)
				generate(tree)

	def test_invalid_dimensions_point_to_dimension_literal(self):
		for source, location in (('bitmap image = [84, 1, 0, 0]\n', 'line 1, column 17 (found \'84\')'),
			('bitmap image = [8, 0, 0, 0]\n', 'line 1, column 20 (found \'0\')')):
			with self.subTest(source=source), self.assertRaises(ParseError) as error:
				parse(source)
			self.assertIn(location, str(error.exception))

	def test_parameter_reference_and_address_of_payload(self):
		source = ('func u16 data_address(bitmap image):\n return @image[0]\nendfunc\n'
			'const bitmap image = [8 1 01230123]\nu16 address = data_address(image)\n'
			'asm(\n lda address\n)\n')
		tree, _ = analyze(source)
		self.assertIn('index_no_carry', generate(tree))
		with self.assertRaises(SemanticError):
			analyze('bitmap image = [8 1 01230123]\nu16 address = @image[width]\n')

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_drawing_and_mutable_copy_on_cpu(self):
		library = (ROOT / 'src/whizlang/lib/graphics.wl').read_text()
		source = (library + '\nfunc void transfer(bitmap destination, bitmap source):\n destination = source\nendfunc\n'
			'bitmap original = ' + VISUAL + '\nbitmap copy = original\nbitmap other = [8 1 01230123]\n'
			'bitmap other_shape = [8 6 00000000 00000000 00000000 00000000 00000000 00000000]\n'
			'copy[1] = 0\ntransfer(copy, original)\ncopy[0] = $AA\ntransfer(copy, other)\ntransfer(copy, other_shape)\ndraw_bitmap(copy, 19, 33)\n'
			'const bmp large = [16 128 ' + ' '.join('$55' for _ in range(256)) + ' ' +
			' '.join('$AA' for _ in range(256)) + ']\nu16 probe = large[300][u16]\n'
			'asm(\n lda probe\n sta $00B\n lda probe+1\n sta $00A\n)\ndraw_bitmap(large, 8, 4)\n'
			'bmp big_copy = [8 127 ' + ' '.join('0' for _ in range(254)) + ']\n'
			'const bitmap big_source = [8 127 ' + ' '.join('$12' for _ in range(127)) + ' ' +
			' '.join('$34' for _ in range(127)) + ']\ntransfer(big_copy, big_source)\ndraw_bitmap(big_copy, 0, 0)\n'
			'const sprite icon = [' + ' '.join(str(i) for i in range(64)) + ']\ndraw_sprite(icon, 24, 42)\n')
		tree, _ = analyze(source)
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			(root / 'program.s').write_text(generate(tree))
			(root / 'link.cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			subprocess.run(['ca65', str(root / 'program.s'), '-o', str(root / 'program.o')], check=True)
			subprocess.run(['ld65', '-C', str(root / 'link.cfg'), str(root / 'program.o'), '-o', str(root / 'program.bin')], check=True)
			(root / 'runner.c').write_text(r'''#include "core/gamate.h"
#include <stdio.h>
int main(int argc, char **argv) {
 unsigned char rom[0x4000], bios[GAMATE_BIOS_SIZE]={0};
 FILE *f=fopen(argv[1],"rb"); if(!f || fread(rom,1,sizeof rom,f)!=sizeof rom)return 2; fclose(f);
 bios[0x15]=0x60; struct Gamate g; gamateInit(&g);
 if(!gamateLoad(&g,rom,sizeof rom,bios,sizeof bios))return 2;
 g.protectionPassed=true; g.cpu.pc=0x6000; g.cpu.s=0xfd;
 g.ram[0x1fe]=0xfe; g.ram[0x1ff]=0x5f;
 unsigned calls=0, steps=0;
 while(g.cpu.pc!=0x5fff && steps++<100000) {
  if(g.cpu.pc==0xf015) {
   unsigned p0=g.ram[0]|g.ram[1]<<8, p1=g.ram[2]|g.ram[3]<<8;
   if(calls==0) {
    unsigned char expected[]={0xaa,0x80,0xff,0x55,0,0,0x33,0,0xff,0x33,0x80,0};
    if(g.cpu.x!=19||g.cpu.y!=33||g.ram[0x1c]!=16||g.ram[0x1d]!=3||p1-p0!=6) {
     fprintf(stderr,"bitmap arguments: x=%u y=%u width=%u height=%u plane gap=%u\n",g.cpu.x,g.cpu.y,g.ram[0x1c],g.ram[0x1d],p1-p0); return 3;
    }
    for(int i=0;i<6;i++)if(gamatePeek(&g,p0+i)!=expected[i]||gamatePeek(&g,p1+i)!=expected[i+6])return 4;
   } else if(calls==1) {
    if(g.cpu.x!=8||g.cpu.y!=4||g.ram[0x1c]!=16||g.ram[0x1d]!=128||p1-p0!=256||g.ram[0x0b]!=0xaa||g.ram[0x0a]!=0)return 5;
    for(int i=0;i<256;i++)if(gamatePeek(&g,p0+i)!=0x55||gamatePeek(&g,p1+i)!=0xaa)return 6;
   } else if(calls==2) {
    if(g.ram[0x1c]!=8||g.ram[0x1d]!=127||p1-p0!=127)return 7;
    for(int i=0;i<127;i++)if(gamatePeek(&g,p0+i)!=0x12||gamatePeek(&g,p1+i)!=0x34)return 9;
   } else if(calls==3) {
    if(g.cpu.x!=24||g.cpu.y!=42||g.ram[0x1c]!=16||g.ram[0x1d]!=16||p1-p0!=32)return 10;
    for(int i=0;i<32;i++)if(gamatePeek(&g,p0+i)!=i||gamatePeek(&g,p1+i)!=i+32)return 11;
   } else return 7;
   calls++;
  }
  gamateCpuStep(&g);
 }
 gamateFree(&g); return g.cpu.pc==0x5fff && calls==4 ? 0 : 8;
}''')
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'), str(root / 'runner.c'),
				str(ROOT / 'src/core/gamate.c'), str(ROOT / 'src/core/cpu.c'),
				str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			subprocess.run([str(root / 'runner'), str(root / 'program.bin')], check=True)
