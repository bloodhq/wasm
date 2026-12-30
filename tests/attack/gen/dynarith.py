import struct, sys

def data_seg(blobs):
    # blobs list of (offset, bytes)
    # merge into one data segment at 0 with zero padding
    maxend=max(o+len(b) for o,b in blobs)
    buf=bytearray(maxend)
    for o,b in blobs: buf[o:o+len(b)]=b
    esc=''.join(f'\\{c:02x}' for c in buf)
    return f'(data (i32.const 0) "{esc}")', maxend

def w_i32(v): return struct.pack('<I', v & 0xffffffff)
def w_i64(v): return struct.pack('<Q', v & 0xffffffffffffffff)
def w_f32(bits): return struct.pack('<I', bits & 0xffffffff)
def w_f64(bits): return struct.pack('<Q', bits & 0xffffffffffffffff)

I32V=[0,1,0xffffffff,2,0xfffffffe,3,7,0x7fffffff,0x80000000,0x12345678,0xdeadbeef,0x10000,0xffff,0xffffff00]
I64V=[0,1,0xffffffffffffffff,2,0xfffffffffffffffe,3,7,0x7fffffffffffffff,0x8000000000000000,0x123456789abcdef0,0x8000000800000008,0x10000]
F32V=[0x00000000,0x80000000,0x7f800000,0xff800000,0x7fc00000,0x7f800001,0xffc00000,0x7fc00001,
      0x00000001,0x007fffff,0x7f7fffff,0x00800000,0x3f000000,0xbf000000,0x3fc00000,0xbfc00000,
      0x40200000,0xc0200000,0x4b000000,0x4b800000,0x7fffffff,0xffffffff,0x3f800000,0xbf800000]
F64V=[0x0000000000000000,0x8000000000000000,0x7ff0000000000000,0xfff0000000000000,0x7ff8000000000000,0x7ff0000000000001,0xfff8000000000000,0x7ff8000000000001,
      0x0000000000000001,0x000fffffffffffff,0x7fefffffffffffff,0x0010000000000000,0x3fe0000000000000,0xbfe0000000000000,0x3ff8000000000000,0xbff8000000000000,
      0x4004000000000000,0xc004000000000000,0x4330000000000000,0x4338000000000000,0x41dfffffffc00000,0x41e0000000000000,0xc1e0000000000000,0xc1e0000000200000,
      0x43e0000000000000,0xc3e0000000000000,0x43f0000000000000,0xc3f0000000000000,0x3ff0000000000000,0xbff0000000000000]

# Addresses
I32BASE=0x0000
I64BASE=0x0100
F32BASE=0x0200
F64BASE=0x0400
# build data
blobs=[]
for i,v in enumerate(I32V): blobs.append((I32BASE+4*i,w_i32(v)))
for i,v in enumerate(I64V): blobs.append((I64BASE+8*i,w_i64(v)))
for i,v in enumerate(F32V): blobs.append((F32BASE+4*i,w_f32(v)))
for i,v in enumerate(F64V): blobs.append((F64BASE+8*i,w_f64(v)))
data_seg_str, data_len = data_seg(blobs)

def c_i32(addr): return f'(i32.load (i32.const {addr}))'
def c_i64(addr): return f'(i64.load (i32.const {addr}))'
def c_f32(addr): return f'(f32.load (i32.const {addr}))'
def c_f64(addr): return f'(f64.load (i32.const {addr}))'

def norm_f64(expr): return f'(i64.reinterpret_f64 (select (f64.reinterpret_i64 (i64.const 0x7ff8000000000000)) {expr} (f64.ne {expr} {expr})))'
def norm_f32(expr): return f'(i64.extend_i32_u (i32.reinterpret_f32 (select (f32.reinterpret_i32 (i32.const 0x7fc00000)) {expr} (f32.ne {expr} {expr}))))'

def make_module(name, funcs):
    with open(f'dyn/{name}.wat','w') as f:
        f.write('(module (memory (export "mem") 1 100)\n')
        f.write(data_seg_str+'\n')
        for fn in funcs: f.write('  '+fn+'\n')
        f.write(')\n')

import os
os.makedirs('dyn',exist_ok=True)

# Module int32
funcs=[]
ops_i32=['add','sub','mul','div_s','div_u','rem_s','rem_u','shl','shr_s','shr_u','rotl','rotr','and','or','xor','eq','ne','lt_s','lt_u','gt_s','gt_u','le_s','le_u','ge_s','ge_u']
for ai,a in enumerate(I32V):
    for bi,b in enumerate(I32V):
        for op in ops_i32:
            body=f'(i64.extend_i32_u (i32.{op} {c_i32(I32BASE+4*ai)} {c_i32(I32BASE+4*bi)}))'
            funcs.append(f'(func (export "i32_{op}_{ai}_{bi}") (result i64) {body})')
# unary
for ai,a in enumerate(I32V):
    for op in ['clz','ctz','popcnt','eqz','extend8_s','extend16_s']:
        if op=='eqz':
            body=f'(i64.extend_i32_u (i32.eqz {c_i32(I32BASE+4*ai)}))'
        else:
            body=f'(i64.extend_i32_u (i32.{op} {c_i32(I32BASE+4*ai)}))'
        funcs.append(f'(func (export "i32_{op}_{ai}") (result i64) {body})')
# div/rem/shift by constants with dynamic dividend
DIVS=[1,0xffffffff,2,0xfffffffe,3,0xfffffffd,4,7,8,16,31,32,0x7fffffff,0x80000000,0xffffff00,0x10000,0x12345678,-1,-7]
for ai,a in enumerate(I32V):
    for op in ['div_s','div_u','rem_s','rem_u','shl','shr_s','shr_u','rotl','rotr']:
        for dv in DIVS:
            body=f'(i64.extend_i32_u (i32.{op} {c_i32(I32BASE+4*ai)} (i32.const {dv})))'
            tag=str(dv).replace('-','n')
            funcs.append(f'(func (export "c32_{op}_{ai}_{tag}") (result i64) {body})')
# dynamic divisor pairs already included in all pairs; that includes zero and INT_MIN/-1 traps.
make_module('int32', funcs)

# Module int64
funcs=[]
ops_i64=['add','sub','mul','div_s','div_u','rem_s','rem_u','shl','shr_s','shr_u','rotl','rotr','and','or','xor','eq','ne','lt_s','lt_u','gt_s','gt_u','le_s','le_u','ge_s','ge_u']
for ai,a in enumerate(I64V):
    for bi,b in enumerate(I64V):
        for op in ops_i64:
            expr=f'(i64.{op} {c_i64(I64BASE+8*ai)} {c_i64(I64BASE+8*bi)})'
            if op in ('eq','ne','lt_s','lt_u','gt_s','gt_u','le_s','le_u','ge_s','ge_u'):
                body=f'(i64.extend_i32_u {expr})'
            else:
                body=expr
            funcs.append(f'(func (export "i64_{op}_{ai}_{bi}") (result i64) {body})')
for ai,a in enumerate(I64V):
    for op in ['clz','ctz','popcnt','extend8_s','extend16_s','extend32_s']:
        body=f'(i64.{op} {c_i64(I64BASE+8*ai)})'
        funcs.append(f'(func (export "i64_{op}_{ai}") (result i64) {body})')
for ai,a in enumerate(I64V):
    for op in ['div_s','div_u','rem_s','rem_u','shl','shr_s','shr_u','rotl','rotr']:
        for dv in DIVS:
            # i64 const accepts signed value; for -1 fine; for unsigned big use decimal/hex
            dv_lit = dv if dv < (1<<63) else dv - (1<<64)
            body=f'(i64.{op} {c_i64(I64BASE+8*ai)} (i64.const {dv_lit}))'
            tag=str(dv).replace('-','n')
            funcs.append(f'(func (export "c64_{op}_{ai}_{tag}") (result i64) {body})')
make_module('int64', funcs)

# Module float compare/round/arith with normalized NaN
funcs=[]
fops=['add','sub','mul','div','min','max']
for ai,a in enumerate(F64V):
    for bi,b in enumerate(F64V):
        for op in fops:
            expr=f'(f64.{op} {c_f64(F64BASE+8*ai)} {c_f64(F64BASE+8*bi)})'
            funcs.append(f'(func (export "f64_{op}_{ai}_{bi}") (result i64) {norm_f64(expr)})')
        for op in ['eq','ne','lt','gt','le','ge']:
            body=f'(i64.extend_i32_u (f64.{op} {c_f64(F64BASE+8*ai)} {c_f64(F64BASE+8*bi)}))'
            funcs.append(f'(func (export "f64_{op}_{ai}_{bi}") (result i64) {body})')
for ai,a in enumerate(F64V):
    for op in ['abs','neg','sqrt','ceil','floor','trunc','nearest']:
        expr=f'(f64.{op} {c_f64(F64BASE+8*ai)})'
        funcs.append(f'(func (export "f64u_{op}_{ai}") (result i64) {norm_f64(expr)})')
make_module('f64', funcs)

funcs=[]
for ai,a in enumerate(F32V):
    for bi,b in enumerate(F32V):
        for op in fops:
            expr=f'(f32.{op} {c_f32(F32BASE+4*ai)} {c_f32(F32BASE+4*bi)})'
            funcs.append(f'(func (export "f32_{op}_{ai}_{bi}") (result i64) {norm_f32(expr)})')
        for op in ['eq','ne','lt','gt','le','ge']:
            body=f'(i64.extend_i32_u (f32.{op} {c_f32(F32BASE+4*ai)} {c_f32(F32BASE+4*bi)}))'
            funcs.append(f'(func (export "f32_{op}_{ai}_{bi}") (result i64) {body})')
for ai,a in enumerate(F32V):
    for op in ['abs','neg','sqrt','ceil','floor','trunc','nearest']:
        expr=f'(f32.{op} {c_f32(F32BASE+4*ai)})'
        funcs.append(f'(func (export "f32u_{op}_{ai}") (result i64) {norm_f32(expr)})')
make_module('f32', funcs)

# conversions
funcs=[]
for ai,a in enumerate(F64V):
    for op in ['i32.trunc_f64_s','i32.trunc_f64_u','i64.trunc_f64_s','i64.trunc_f64_u',
               'i32.trunc_sat_f64_s','i32.trunc_sat_f64_u','i64.trunc_sat_f64_s','i64.trunc_sat_f64_u']:
        expr=f'({op} {c_f64(F64BASE+8*ai)})'
        if op.startswith('i32'): bod=f'(i64.extend_i32_u {expr})'
        else: bod=expr
        funcs.append(f'(func (export "conv64_{op.replace(".","_")}_{ai}") (result i64) {bod})')
    # demote and promote? f64 -> f32
    expr=f'(f32.demote_f64 {c_f64(F64BASE+8*ai)})'
    funcs.append(f'(func (export "demote_{ai}") (result i64) {norm_f32(expr)})')
for ai,a in enumerate(F32V):
    for op in ['i32.trunc_f32_s','i32.trunc_f32_u','i64.trunc_f32_s','i64.trunc_f32_u',
               'i32.trunc_sat_f32_s','i32.trunc_sat_f32_u','i64.trunc_sat_f32_s','i64.trunc_sat_f32_u']:
        expr=f'({op} {c_f32(F32BASE+4*ai)})'
        if op.startswith('i32'): bod=f'(i64.extend_i32_u {expr})'
        else: bod=expr
        funcs.append(f'(func (export "conv32_{op.replace(".","_")}_{ai}") (result i64) {bod})')
    expr=f'(f64.promote_f32 {c_f32(F32BASE+4*ai)})'
    funcs.append(f'(func (export "promote_{ai}") (result i64) {norm_f64(expr)})')
# int -> float dynamic
for ai,a in enumerate(I32V):
    for op in ['f32.convert_i32_s','f32.convert_i32_u','f64.convert_i32_s','f64.convert_i32_u']:
        expr=f'({op} {c_i32(I32BASE+4*ai)})'
        bod=norm_f32(expr) if op.startswith('f32') else norm_f64(expr)
        funcs.append(f'(func (export "i2f32_{op.replace(".","_")}_{ai}") (result i64) {bod})')
for ai,a in enumerate(I64V):
    for op in ['f32.convert_i64_s','f32.convert_i64_u','f64.convert_i64_s','f64.convert_i64_u']:
        expr=f'({op} {c_i64(I64BASE+8*ai)})'
        bod=norm_f32(expr) if op.startswith('f32') else norm_f64(expr)
        funcs.append(f'(func (export "i2f64_{op.replace(".","_")}_{ai}") (result i64) {bod})')
# reinterpret roundtrips and wrap/extend dynamic
for ai,a in enumerate(I64V):
    funcs.append(f'(func (export "wrap_{ai}") (result i64) (i64.extend_i32_u (i32.wrap_i64 {c_i64(I64BASE+8*ai)})))')
for ai,a in enumerate(I32V):
    funcs.append(f'(func (export "exts_{ai}") (result i64) (i64.extend_i32_s {c_i32(I32BASE+4*ai)}))')
    funcs.append(f'(func (export "extu_{ai}") (result i64) (i64.extend_i32_u {c_i32(I32BASE+4*ai)}))')
make_module('conv', funcs)
print('generated')
