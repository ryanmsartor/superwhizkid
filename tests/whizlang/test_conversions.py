# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import subprocess, tempfile, unittest, shutil
from pathlib import Path
from src.whizlang.typecheck import analyze
from src.whizlang.semantic import SemanticError
from src.whizlang.codegen import constant_conversion, generate
root=Path(__file__).resolve().parents[2]; types=['u8','s8','p8','c8','b8','f8','u16','s16','p16'];wide={'u16','s16','p16'}

class BcdConstantConversionTests(unittest.TestCase):
	def test_to_bcd24(self):
		cases = [('u8', 255, 0x000255), ('u16', 65535, 0x065535),
			('s8', 0x80, 0x000128), ('s16', 0x8000, 0x032768),
			('p8', 0xff, 0x000015), ('p16', 0xffff, 0x000255),
			('b8', 0x80, 1), ('b1', 0, 0), ('b1', 1, 1)]
		for source, value, expected_value in cases:
			with self.subTest(source=source, value=value):
				self.assertEqual(constant_conversion(value, source, 'bcd24'), expected_value)

	def test_from_bcd24(self):
		cases = [('u8', 0x000255, 255), ('u8', 0x000256, 255),
			('s8', 0x000128, 127), ('s16', 0x032768, 32767),
			('u16', 0x065535, 65535), ('u16', 0x065536, 65535),
			('p8', 0x000015, 0xf0), ('p8', 0x000016, 0xff),
			('p16', 0x000255, 0xff00), ('p16', 0x000256, 0xffff),
			('u16', 0x1234ff, 1234), ('b8', 0x0000ff, 0),
			('b1', 0x0001ff, 1), ('bcd24', 0x1234ff, 0x1234ff)]
		for target, value, expected_value in cases:
			with self.subTest(target=target, value=value):
				self.assertEqual(constant_conversion(value, 'bcd24', target), expected_value)

	def test_rejected_and_invalid_conversions(self):
		for source, target in (('c8', 'bcd24'), ('f8', 'bcd24'), ('bcd24', 'c8'), ('bcd24', 'f8')):
			with self.subTest(source=source, target=target), self.assertRaises(ValueError):
				constant_conversion(0, source, target)
		with self.assertRaises(ValueError): constant_conversion(0x123aff, 'bcd24', 'u16')

	def test_typechecker_restricts_unimplemented_and_invalid_cases(self):
		for source in ("const c8 n = 'A'\nbcd24 result = n[bcd24]\n",
			'const bcd24 n = 5\nc8 result = n[c8]\n'):
			with self.subTest(source=source), self.assertRaises(SemanticError): analyze(source)
		_, warnings = analyze('const bcd24 n = 1234FF\nbcd24 result = n[bcd24]\n')
		self.assertTrue(any('same type' in warning for warning in warnings))

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_runtime_conversions_from_bcd_on_cpu(self):
		with tempfile.TemporaryDirectory() as directory:
			p = Path(directory)
			runner = p / 'runner'
			runner_source = p / 'runner.c'
			runner_source.write_text((root / 'tests/whizlang/codegen_runner.c').read_text().replace('steps < 10000', 'steps < 300000'))
			subprocess.run(['cc', '-std=c11', '-I', str(root / 'src'), str(runner_source), str(root / 'src/core/gamate.c'), str(root / 'src/core/cpu.c'), str(root / 'src/core/disassembler.c'), '-lm', '-o', str(runner)], check=True)
			(p / 'cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			for kind in ('u8', 's8', 'u16', 's16', 'p8', 'p16', 'b8'):
				init = 'false' if kind == 'b8' else '0.0' if kind in ('p8', 'p16') else '0'
				source = f'bcd24 inputvalue = 0\n{kind} output = {init}\n'
				values = [(0, False), (1, False), (15, False), (16, False), (127, False), (128, False), (255, False), (256, False), (32767, False), (32768, False), (65535, False), (65536, False), (999999, False), (0, True), (42, True), (9999, True)]
				expected_values = []
				for value, suffix in values:
					source += f'inputvalue = {value:04d}FF\n' if suffix else f'inputvalue = {value}\n'
					source += f'output = inputvalue[{kind}]\nasm(\n lda output\n sta $00B\n jsr $F009\n'
					if kind in wide: source += ' lda output+1\n sta $00B\n jsr $F009\n'
					source += ')\n'
					number = int(value != 0) if kind == 'b8' else min(255, value * 16) if kind == 'p8' else min(65535, value * 256) if kind == 'p16' else min(value, {'u8':255, 's8':127, 'u16':65535, 's16':32767}[kind])
					expected_values.append(number & 255)
					if kind in wide: expected_values.append(number >> 8)
				tree, _ = analyze(source)
				for optimize in (True, False):
					(p / 'program.s').write_text(generate(tree, optimize_assembly_output=optimize))
					subprocess.run(['ca65', str(p / 'program.s'), '-o', str(p / 'program.o')], check=True)
					subprocess.run(['ld65', '-C', str(p / 'cfg'), str(p / 'program.o'), '-o', str(p / 'rom')], check=True)
					result = subprocess.run([str(runner), str(p / 'rom'), '0'], capture_output=True, text=True, check=True)
					self.assertEqual([int(line.split('=')[1]) for line in result.stdout.splitlines()], expected_values, (kind, optimize))

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_runtime_conversions_to_bcd_on_cpu(self):
		def packed(number):
			return [((number // 100**i // 10) % 10 << 4) | (number // 100**i % 10) for i in range(3)]
		with tempfile.TemporaryDirectory() as directory:
			p = Path(directory)
			runner = p / 'runner'
			runner_source = p / 'runner.c'
			runner_source.write_text((root / 'tests/whizlang/codegen_runner.c').read_text().replace('steps < 10000', 'steps < 200000'))
			subprocess.run(['cc', '-std=c11', '-I', str(root / 'src'), str(runner_source), str(root / 'src/core/gamate.c'), str(root / 'src/core/cpu.c'), str(root / 'src/core/disassembler.c'), '-lm', '-o', str(runner)], check=True)
			(p / 'cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			for kind in ('u8', 's8', 'u16', 's16', 'p8', 'p16', 'b8'):
				init = 'false' if kind == 'b8' else '0.0' if kind in ('p8', 'p16') else '0'
				source = f'{kind} inputvalue = {init}\nbcd24 output = 0\n'
				values = [0, 1, 15, 127, 128, 255] if kind not in wide else [0, 1, 255, 256, 32767, 32768, 65535]
				expected_values = []
				for value in values:
					source += f'asm(\n lda #${value & 255:02X}\n sta inputvalue\n'
					if kind in wide: source += f' lda #${value >> 8:02X}\n sta inputvalue+1\n'
					source += ')\noutput = inputvalue[bcd24]\nasm(\n lda output\n sta $00B\n jsr $F009\n lda output+1\n sta $00B\n jsr $F009\n lda output+2\n sta $00B\n jsr $F009\n)\n'
					number = value
					if kind == 's8' and value >= 128: number = 256 - value
					if kind == 's16' and value >= 32768: number = 65536 - value
					if kind == 'p8': number //= 16
					if kind == 'p16': number //= 256
					if kind == 'b8': number = int(value != 0)
					expected_values += packed(number)
				tree, _ = analyze(source)
				for optimize in (True, False):
					(p / 'program.s').write_text(generate(tree, optimize_assembly_output=optimize))
					subprocess.run(['ca65', str(p / 'program.s'), '-o', str(p / 'program.o')], check=True)
					subprocess.run(['ld65', '-C', str(p / 'cfg'), str(p / 'program.o'), '-o', str(p / 'rom')], check=True)
					result = subprocess.run([str(runner), str(p / 'rom'), '0'], capture_output=True, text=True, check=True)
					self.assertEqual([int(line.split('=')[1]) for line in result.stdout.splitlines()], expected_values, (kind, optimize))

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_runtime_indexed_bit_and_same_type_bcd_conversions(self):
		source = """arr u16 numbers = [1234, 65535]
arr bcd24 scores = [0000FF, 4321FF]
u8 calls = 0
func u8 next():
 calls++
 return 1
endfunc
f8 flags = [ready=1]
bcd24 marked = 0042FF
bcd24 result = numbers[next()][bcd24]
asm(
 lda result
 sta $00B
 jsr $F009
 lda result+1
 sta $00B
 jsr $F009
 lda result+2
 sta $00B
 jsr $F009
)
result = flags[ready][bcd24]
asm(
 lda result
 sta $00B
 jsr $F009
)
result = marked[bcd24]
flags[ready] = scores[0][b1]
u8 flag_value = flags[ready][u8]
asm(
 lda flag_value
 sta $00B
 jsr $F009
)
flags[ready] = scores[1][b1]
flag_value = flags[ready][u8]
asm(
 lda flag_value
 sta $00B
 jsr $F009
)
u16 converted = scores[next()][u16]
asm(
 lda converted
 sta $00B
 jsr $F009
 lda converted+1
 sta $00B
 jsr $F009
)
asm(
 lda result
 sta $00B
 jsr $F009
 lda result+1
 sta $00B
 jsr $F009
 lda calls
 sta $00B
 jsr $F009
)
"""
		tree, warnings = analyze(source)
		self.assertTrue(any('same type' in warning for warning in warnings))
		with tempfile.TemporaryDirectory() as directory:
			p = Path(directory)
			runner = p / 'runner'
			subprocess.run(['cc', '-std=c11', '-I', str(root / 'src'), str(root / 'tests/whizlang/codegen_runner.c'), str(root / 'src/core/gamate.c'), str(root / 'src/core/cpu.c'), str(root / 'src/core/disassembler.c'), '-lm', '-o', str(runner)], check=True)
			(p / 'cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			for optimize in (True, False):
				(p / 'program.s').write_text(generate(tree, optimize_assembly_output=optimize))
				subprocess.run(['ca65', str(p / 'program.s'), '-o', str(p / 'program.o')], check=True)
				subprocess.run(['ld65', '-C', str(p / 'cfg'), str(p / 'program.o'), '-o', str(p / 'rom')], check=True)
				result = subprocess.run([str(runner), str(p / 'rom'), '0'], capture_output=True, text=True, check=True)
				self.assertEqual([int(line.split('=')[1]) for line in result.stdout.splitlines()], [0x35, 0x55, 0x06, 1, 0, 1, 0xe1, 0x10, 0xff, 0x42, 2])

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_constant_conversions_on_cpu(self):
		source = """const s16 negative = -32768
const p8 fraction = 15.9375
const bcd24 marked = 1234FF
const bcd24 marked_zero = 0000FF
const arr bcd24 bcd_values = [987654, 0042FF]
const arr u16 word_values = [1234]
const bcd24 indexed_bcd = bcd_values[1]
const bcd24 indexed_converted = word_values[0][bcd24]
const f8 flags = [ready=1]
const str text = "A"
const arr u8 chars = text[arr u8]
const arr b8 truths = text[arr b8]
const bcd24 from_flag = flags[ready][bcd24]
const bcd24 from_char = chars[0][bcd24]
const bcd24 from_truth = truths[0][bcd24]
const bcd24 same = marked[bcd24]
const u16 number = marked[u16]
const p8 limited = marked[p8]
bcd24 result = negative[bcd24]
asm(
 lda result
 sta $00B
 jsr $F009
 lda result+1
 sta $00B
 jsr $F009
 lda result+2
 sta $00B
 jsr $F009
)
result = fraction[bcd24]
asm(
 lda result
 sta $00B
 jsr $F009
)
result = indexed_bcd
asm(
 lda result
 sta $00B
 jsr $F009
 lda result+1
 sta $00B
 jsr $F009
)
result = indexed_converted
asm(
 lda result
 sta $00B
 jsr $F009
 lda result+1
 sta $00B
 jsr $F009
)
result = from_flag
asm(
 lda result
 sta $00B
 jsr $F009
)
result = from_char
asm(
 lda result
 sta $00B
 jsr $F009
)
result = from_truth
asm(
 lda result
 sta $00B
 jsr $F009
)
result = same
asm(
 lda result
 sta $00B
 jsr $F009
)
u16 outword = number
p8 outfixed = limited
b8 outbool = marked_zero[b8]
asm(
 lda outword[lo]
 sta $00B
 jsr $F009
 lda outword[hi]
 sta $00B
 jsr $F009
 lda outfixed
 sta $00B
 jsr $F009
 lda outbool
 sta $00B
 jsr $F009
)
"""
		tree, _ = analyze(source)
		with tempfile.TemporaryDirectory() as directory:
			p = Path(directory)
			runner = p / 'runner'
			subprocess.run(['cc', '-std=c11', '-I', str(root / 'src'), str(root / 'tests/whizlang/codegen_runner.c'), str(root / 'src/core/gamate.c'), str(root / 'src/core/cpu.c'), str(root / 'src/core/disassembler.c'), '-lm', '-o', str(runner)], check=True)
			(p / 'cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			for optimize in (True, False):
				(p / 'program.s').write_text(generate(tree, optimize_assembly_output=optimize))
				subprocess.run(['ca65', str(p / 'program.s'), '-o', str(p / 'program.o')], check=True)
				subprocess.run(['ld65', '-C', str(p / 'cfg'), str(p / 'program.o'), '-o', str(p / 'rom')], check=True)
				result = subprocess.run([str(runner), str(p / 'rom'), '0'], capture_output=True, text=True, check=True)
				self.assertEqual([int(line.split('=')[1]) for line in result.stdout.splitlines()], [0x68, 0x27, 0x03, 0x15, 0xff, 0x42, 0x34, 0x12, 1, 0x58, 1, 0xff, 0xd2, 0x04, 0xff, 0])

def expected(src,dst,v):
	if src=='b8':v=int(v!=0)
	if dst in ('b8','b1'):return int(v!=0)
	if src==dst:return v
	if src in ('c8','f8') or dst in ('c8','f8'):return v
	if src=='s8' and v>=128:v-=256
	if src=='s16' and v>=32768:v-=65536
	if src=='p8':v=v/16
	if src=='p16':v=v/256
	if src in ('s8','s16') and dst not in ('s8','s16'):v=abs(v)
	if dst=='s16':return max(-32768,min(32767,int(v)))&65535
	if dst=='u16':return max(0,min(65535,int(v)))
	if dst=='s8':return max(-128,min(127,int(v)))&255
	if dst=='u8':return max(0,min(255,int(v)))
	if dst=='p8':return min(255,int(v*16))
	if dst=='p16':return min(65535,int(v*256))
	raise ValueError
@unittest.skipUnless(all(shutil.which(tool) for tool in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
class ConversionExecutionTests(unittest.TestCase):
	def test_all_scalar_pairs(self):
		with tempfile.TemporaryDirectory() as d:
			p=Path(d);runner=p/'runner';subprocess.run(['cc','-std=c11','-I',str(root/'src'),str(root/'tests/whizlang/codegen_runner.c'),str(root/'src/core/gamate.c'),str(root/'src/core/cpu.c'),str(root/'src/core/disassembler.c'),'-o',str(runner)],check=True)
			(p/'cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			for source in types:
				init="[flag=0]" if source=='f8' else "'A'" if source=='c8' else 'false' if source=='b8' else '0.0' if source in ('p8','p16') else '0'
				targets=[t for t in types if not ((source in ('c8','f8') and t in wide) or (source in wide and t in ('c8','f8')))]
				tests=[]; wl=f'{source} inputvalue = {init}\n'
				for target in targets:
					output_name = 'output' + target[0] + ('sixteen' if target in wide else 'eight')
					ti="[flag=0]" if target=='f8' else "'A'" if target=='c8' else 'false' if target=='b8' else '0.0' if target in ('p8','p16') else '0'
					wl+=f'{target} {output_name} = {ti}\n'
				values=[0,1,15,16,127,128,255] if source not in wide else [0,1,255,256,32767,32768,65535]
				for value in values:
					wl+=f'asm(\n lda #${value&255:02X}\n sta inputvalue\n'
					if source in wide:wl+=f' lda #${value>>8:02X}\n sta inputvalue[hi]\n'
					wl+=')\n'
					for target in targets:
						output_name = 'output' + target[0] + ('sixteen' if target in wide else 'eight')
						wl+=f'{output_name} = inputvalue[{target}]\nasm(\n lda {output_name}\n sta $00B\n jsr $F009\n'
						e=expected(source,target,value);tests.append(e&255)
						if target in wide:wl+=f' lda {output_name}[hi]\n sta $00B\n jsr $F009\n';tests.append(e>>8)
						wl+=')\n'
				tree,w=analyze(wl);assembly=generate(tree);(p/'test.s').write_text(assembly)
				subprocess.run(['ca65',str(p/'test.s'),'-o',str(p/'test.o')],check=True,capture_output=True);subprocess.run(['ld65','-C',str(p/'cfg'),str(p/'test.o'),'-o',str(p/'rom')],check=True,capture_output=True)
				out=subprocess.run([str(runner),str(p/'rom'),'0'],capture_output=True,text=True);got=[int(l.split('=')[1]) for l in out.stdout.splitlines() if l.startswith('wait counter=')]
				self.assertEqual(out.returncode, 0, source + out.stderr)
				self.assertEqual(got, tests, source)
			# Exercise b1 as a temporary result and as a bitfield-member source.
			wl = """b8 value = false
f8 flags = [ready=0]
asm(
 lda #$02
 sta value
)
flags[ready] = value[b1]
u8 answer = flags[ready][u8]
asm(
 lda answer
 sta $00B
 jsr $F009
)
"""
			tree, _ = analyze(wl)
			(p / 'test.s').write_text(generate(tree))
			subprocess.run(['ca65', str(p / 'test.s'), '-o', str(p / 'test.o')], check=True)
			subprocess.run(['ld65', '-C', str(p / 'cfg'), str(p / 'test.o'), '-o', str(p / 'rom')], check=True)
			out = subprocess.run([str(runner), str(p / 'rom'), '0'], capture_output=True, text=True, check=True)
			self.assertEqual(out.stdout, 'wait counter=1\n')
			wl = """f8 flags = [ready=1]
p8 small = flags[ready][p8]
p16 large = flags[ready][p16]
asm(
 lda small
 sta $00B
 jsr $F009
 lda large
 sta $00B
 jsr $F009
 lda large[hi]
 sta $00B
 jsr $F009
)
"""
			tree, _ = analyze(wl)
			(p / 'test.s').write_text(generate(tree))
			subprocess.run(['ca65', str(p / 'test.s'), '-o', str(p / 'test.o')], check=True)
			subprocess.run(['ld65', '-C', str(p / 'cfg'), str(p / 'test.o'), '-o', str(p / 'rom')], check=True)
			out = subprocess.run([str(runner), str(p / 'rom'), '0'], capture_output=True, text=True, check=True)
			self.assertEqual(out.stdout, 'wait counter=16\nwait counter=0\nwait counter=1\n')


class ConversionSyntaxTests(unittest.TestCase):
	def test_operand_rules_and_rejected_pairs(self):
		from src.whizlang.parser import ParseError
		from src.whizlang.semantic import SemanticError
		valid = [
			'const u8 inputvalue = 1\nu16 outputvalue = inputvalue[word]\n',
			'arr u16 values = [42]\nu8 outputvalue = values[0][u8]\n',
			'str text = "A"\nu8 outputvalue = text[0][u8]\n',
			'f8 flags = [ready=1]\nu8 outputvalue = flags[ready][u8]\n',
			'u8 outputvalue = 1[u8]\n',
			'u16 outputvalue = 25[u16]\n',
		]
		for source in valid:
			with self.subTest(source=source): analyze(source)
		invalid = [
			"c8 value = 'A'\nu16 outputvalue = value[u16]\n",
			'u16 value = 1\nf8 outputvalue = value[f8]\n',
			'u8 value = 1\nvalue[u16] = 2\n',
			'u8 value = 1\nu8 outputvalue = (value)[u8]\n',
			'func u8 getvalue():\n return 1\nendfunc\nu16 outputvalue = getvalue()[u16]\n',
		]
		for source in invalid:
			with self.subTest(source=source), self.assertRaises((SemanticError, ParseError)): analyze(source)
		_, warnings = analyze('u8 value = 1\nu8 result = value[byte]\n')
		self.assertTrue(any('same type' in warning for warning in warnings))
		_, warnings = analyze('u16 value = 1\nu8 result = value[u8]\n')
		self.assertFalse(warnings)

	def test_constant_bitfield_and_array_elements(self):
		source = '''const f8 flags = [ready=1]
const u8 selected = flags[ready][u8]
const u8 start = 15
const p16 fixedvalue = start[p16]
arr u16 numbers = [$1234]
u8 narrow = numbers[0][u8]
str wordtext = "Hi"
u8 selector = wordtext[0][u8]
asm(
	lda narrow
	lda selector
	lda #selected
	lda #fixedvalue[hi]
)
'''
		tree, warnings = analyze(source)
		assembly = generate(tree)
		self.assertIn('lda #$01', assembly)
		self.assertIn('lda #$0F', assembly)
		self.assertFalse(warnings)
