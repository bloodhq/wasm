"""A function with N branches while 27 registers have what the frame lacks. The code that saves them for the interpreter takes
more room than a conditional branch reaches, so the store out of bounds at the end went to anywhere: python3 far.py N"""
import sys
n=int(sys.argv[1]); fl=16; ints=10
o='(module (memory (export "m") 1) (func (export "f") (param $p i32) (result i64) (local $z i32)'+'(local i32)'*ints+'(local f64)'*fl+'(local $r i64)\n'
o+='(local.set $z (i32.eqz (memory.size)))(local.set $p (i32.or (i32.and (local.get $p) (i32.const 1)) (i32.const 65534)))\n'
for i in range(ints): o+=f'(local.set {i+2} (memory.size))'
for i in range(fl): o+=f'(local.set {i+2+ints} (f64.convert_i32_s (local.get {i%10+2})))'
o+='(block $o\n'+'(br_if $o (local.get $z))\n'*n+'(i32.store offset=70000 (local.get $p) (i32.const 1)))\n'
for i in range(ints): o+=f'(local.set $r (i64.add (local.get $r) (i64.extend_i32_u (local.get {i+2}))))'
for i in range(fl): o+=f'(local.set $r (i64.add (local.get $r) (i64.reinterpret_f64 (local.get {i+2+ints}))))'
print(o+'(local.get $r)))')
