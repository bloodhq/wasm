"""Random multi-value/block-param/type-join generator for differential testing.

Shapes: multi-value blocks with params/results, br_if/br_table carrying several values,
multi-value function calls, 10+ mixed parameters spilled across calls, dirty i32 from
i64.wrap used as addresses/table indices, bounded loops, safe and edge memory accesses.
"""
import random, sys


class G:
    def __init__(self, seed):
        self.R = random.Random(seed)
        self.decls = []
        self.pool = {'i32': [], 'i64': [], 'f32': [], 'f64': []}
        self.n = 0
        def add(t, cnt, pre):
            for _ in range(cnt):
                nm = f'${pre}{self.n}'
                self.n += 1
                self.decls.append((nm, t))
                self.pool[t].append(nm)
        add('i32', 10, 'i')
        add('i64', 10, 'l')
        add('f32', 5, 'f')
        add('f64', 5, 'd')
        self.counters = []
        for _ in range(6):
            nm = f'$c{self.n}'
            self.n += 1
            self.decls.append((nm, 'i32'))
            self.counters.append(nm)
        self.lbl = 0

    def newl(self, p):
        self.lbl += 1
        return f'${p}{self.lbl}'

    def L(self, t):
        return self.R.choice(self.pool[t])

    def lit(self, t):
        R = self.R
        if t == 'i32':
            v = R.choice([0, 1, 2, 3, 7, 15, 31, 64, -1, -2, 0x7fffffff, -0x80000000, 0x12345678, R.randrange(-500, 500)])
            return f'(i32.const {v})'
        if t == 'i64':
            v = R.choice([0, 1, 2, 3, 7, 31, 63, 64, -1, -2, 0x7fffffffffffffff, -0x8000000000000000,
                          0x123456789abcdef0, R.randrange(-100000, 100000)])
            return f'(i64.const {v})'
        if t == 'f32':
            bits = R.choice([0, 0x80000000, 0x3f800000, 0xbf800000, 0x3f000000, 0x40000000, 0xc0000000, 0x7f7fffff])
            return f'(f32.reinterpret_i32 (i32.const 0x{bits:08x}))'
        bits = R.choice([0, 0x8000000000000000, 0x3ff0000000000000, 0xbff0000000000000, 0x3fe0000000000000,
                         0x4004000000000000, 0xc004000000000000, 0x7fefffffffffffff])
        return f'(f64.reinterpret_i64 (i64.const 0x{bits:016x}))'

    def cond(self):
        R = self.R
        t = R.choice(['i32', 'i64', 'i32'])
        a = self.e(t, 0)
        b = self.e(t, 0)
        op = R.choice(['eq', 'ne', 'lt_u', 'gt_u', 'le_s', 'ge_s'])
        return f'({t}.{op} {a} {b})'

    def e(self, t, d=1):
        R = self.R
        if d <= 0 or R.random() < 0.4:
            return f'(local.get {self.L(t)})' if R.random() < 0.8 else self.lit(t)
        k = R.randrange(8)
        if k == 0:
            return f'(select {self.e(t, d-1)} {self.e(t, d-1)} {self.cond()})'
        if k == 1 and t in ('i32', 'i64'):
            op = R.choice(['add', 'sub', 'mul', 'xor', 'and', 'or'])
            return f'({t}.{op} {self.e(t, d-1)} {self.e(t, d-1)})'
        if k == 2 and t == 'i32':
            # runtime dirty top half with valid low address in [0,0x3fff]
            addr = f'(i32.wrap_i64 (i64.or (i64.const 0xdeadbeef00000000) (i64.and (i64.extend_i32_u {self.e("i32", d-1)}) (i64.const 0x3ffc))))'
            return f'(i32.load offset=0 {addr})'
        if k == 3 and t == 'i64':
            addr = f'(i32.and {self.e("i32", d-1)} (i32.const 0x3ffc))'
            return f'(i64.load offset=0 {addr})'
        if k == 4 and t == 'i32':
            return f'(i32.wrap_i64 {self.e("i64", d-1)})'
        if k == 4 and t == 'i64':
            return f'(i64.extend_i32_u {self.e("i32", d-1)})'
        if k == 5 and t in ('f32', 'f64'):
            return f'({t}.{R.choice(["add", "sub", "mul", "div"])} {self.e(t, d-1)} {self.e(t, d-1)})'
        if k == 6 and t in ('i32', 'i64'):
            return f'({t}.rotl {self.e(t, d-1)} {self.lit(t)})'
        if t == 'i32':
            return f'(i32.xor {self.e(t, d-1)} {self.e(t, d-1)})'
        if t == 'i64':
            return f'(i64.xor {self.e(t, d-1)} {self.e(t, d-1)})'
        return f'({t}.add {self.e(t, d-1)} {self.e(t, d-1)})'

    def clob_args(self):
        return ('(local.get $p0) (i64.const 0x123456789) (f64.const 2.5) (f32.const 3.5) '
                '(i64.const 4) (i32.const 5) (i64.const 6) (f64.const 7.5) (i64.const 8) (i32.const 9)')

    def stmt(self, labels, exclude=()):
        R = self.R
        k = R.randrange(12)
        if k == 0:
            t = R.choice(['i32', 'i32', 'i64', 'i64', 'f64', 'f32'])
            return f'(local.set {self.L(t)} {self.e(t, 2)})'
        if k == 1:
            # multi-value block with conditional branch out carrying (i32 i64)
            b = self.newl('B')
            i1, l1 = self.L('i32'), self.L('i64')
            i2, l2 = self.L('i32'), self.L('i64')
            return (f'(block {b} (result i32 i64) '
                    f'(if {self.cond()} (then (br {b} {self.e("i32", 2)} {self.e("i64", 2)}))) '
                    f'{self.e("i32", 1)} {self.e("i64", 1)}) '
                    f'local.set {l2} local.set {i2}')
        if k == 2:
            # multi-value br_table with side effects after intermediate blocks
            out, b1, b0 = self.newl('B'), self.newl('B'), self.newl('B')
            sel = f'(i32.and {self.e("i32", 1)} (i32.const 7))'
            # stack: i64 i64 selector; all targets result (i64 i64)
            return (f'(block {out} (result i64 i64) '
                    f'(block {b1} (result i64 i64) '
                    f'(block {b0} (result i64 i64) '
                    f'{self.e("i64", 1)} {self.e("i64", 1)} {sel} '
                    f'br_table {b0} {b1} {out} {b1} {b0}) '
                    f'i64.const 11 i64.add i64.const 2 i64.add br {b1}) '
                    f'i64.const 22 i64.add i64.const 3 i64.add) '
                    f'local.set {self.L("i64")} local.set {self.L("i64")}')
        if k == 3:
            # block with params and swapped multi results
            b = self.newl('B')
            t32, t64 = self.L('i32'), self.L('i64')
            return (f'{self.e("i32", 1)} {self.e("i64", 1)} '
                    f'(block {b} (param i32 i64) (result i64 i32) '
                    f'local.set {t64} local.set {t32} '
                    f'(i64.xor (local.get {t64}) (i64.const 0x5555)) '
                    f'(i32.add (local.get {t32}) (i32.const 3))) '
                    f'local.set {self.L("i32")} local.set {self.L("i64")}')
        if k == 4:
            # call pair helper and consume
            return (f'(call $pair {self.e("i32", 2)} {self.e("i64", 2)}) '
                    f'local.set {self.L("i64")} local.set {self.L("i32")}')
        if k == 5:
            # call 4-result mixed helper and consume
            args = ' '.join(self.e(t, 1) for t in ['i32', 'i64', 'f64', 'f32', 'i32', 'i64', 'f64', 'f32',
                                                   'i32', 'i64', 'f64', 'f32'])
            return (f'(call $mix4 {args}) '
                    f'local.set {self.L("f32")} local.set {self.L("f64")} '
                    f'local.set {self.L("i64")} local.set {self.L("i32")}')
        if k == 6:
            # preserve multi return values on stack across a clobber call
            return (f'(call $pair {self.e("i32", 1)} {self.e("i64", 1)}) '
                    f'(call $clob {self.clob_args()}) drop '
                    f'local.set {self.L("i64")} local.set {self.L("i32")}')
        if k == 7:
            # dirty wrapped address used directly for a load and store
            addr = f'(i32.wrap_i64 (i64.or (i64.const 0xdeadbeef00000000) (i64.and (i64.extend_i32_u {self.e("i32", 1)}) (i64.const 0x3ffc))))'
            return (f'(local.set {self.L("i32")} (i32.load {addr})) '
                    f'(i32.store offset=4 {addr} {self.e("i32", 1)})')
        if k == 8:
            # helper with 10 mixed params, live locals across it
            return f'(local.set {self.L("i64")} (call $clob {self.clob_args()}))'
        if k == 9:
            # bounded loop with live locals and a clobber call
            choices = [c for c in self.counters if c not in exclude] or self.counters
            ctr = choices[R.randrange(len(choices))]
            ln = self.newl('L')
            body = [f'(local.set {self.L("i64")} {self.e("i64", 1)})',
                    f'(local.set {self.L("i32")} {self.e("i32", 1)})',
                    f'(drop (call $clob {self.clob_args()}))',
                    f'(local.set {ctr} (i32.add (local.get {ctr}) (i32.const 1)))',
                    f'(br_if {ln} (i32.lt_u (local.get {ctr}) (i32.const {R.randrange(2, 6)})))']
            return f'(local.set {ctr} (i32.const 0)) (loop {ln} {" ".join(body)})'
        if k == 10 and labels:
            nm, t = R.choice(labels)
            vals = ' '.join(self.e(t, 2) for _ in range(2))
            return f'(if {self.cond()} (then (br {nm} {vals})))'
        return f'(local.set {self.L("i64")} {self.e("i64", 2)})'

    def func(self, idx):
        R = self.R
        # main (i64 i64) typed block that can be branched out of with two values
        bn = self.newl('B')
        # Statements carry their own value-carrying blocks/br_tables/calls.
        inner_parts = []
        outer_ctr = None
        if R.random() < 0.7:
            outer_ctr = self.counters[R.randrange(len(self.counters))]
        for _ in range(R.randrange(5, 10)):
            inner_parts.append(self.stmt([], exclude=([outer_ctr] if outer_ctr else [])))
        inner = ' '.join(inner_parts)
        # typed block with branch carrying two values and fallthrough two values
        i_dst = self.L('i32')
        i_dst2 = self.L('i64')
        default_arm = (f'(block {bn} (result i32 i64) '
                       f'(if {self.cond()} (then (br {bn} {self.e("i32", 2)} {self.e("i64", 2)}))) '
                       f'{self.e("i32", 1)} {self.e("i64", 1)}) '
                       f'local.set {i_dst2} local.set {i_dst}')
        loop = ''
        if outer_ctr:
            ctr = outer_ctr
            ln = self.newl('L')
            loop = (f'(local.set {ctr} (i32.const 0)) '
                    f'(loop {ln} {inner} '
                    f'(local.set {ctr} (i32.add (local.get {ctr}) (i32.const 1))) '
                    f'(br_if {ln} (i32.lt_u (local.get {ctr}) (i32.const {R.randrange(2, 5)}))))')
        else:
            loop = inner
        # checksum all locals
        lines = ['(local.set $sum (i64.extend_i32_u (local.get $p0)))']
        for nm, ty in self.decls:
            if ty == 'i32':
                v = f'(i64.extend_i32_u (local.get {nm}))'
            elif ty == 'i64':
                v = f'(local.get {nm})'
            elif ty == 'f32':
                v = f'(i64.extend_i32_u (i32.reinterpret_f32 (select (f32.reinterpret_i32 (i32.const 0x7fc00000)) (local.get {nm}) (f32.ne (local.get {nm}) (local.get {nm})))))'
            else:
                v = f'(i64.reinterpret_f64 (select (f64.reinterpret_i64 (i64.const 0x7ff8000000000000)) (local.get {nm}) (f64.ne (local.get {nm}) (local.get {nm}))))'
            lines.append(f'(local.set $sum (i64.mul (i64.xor (local.get $sum) {v}) (i64.const {R.choice([31, 33, 131, 65599])})))')
        decls = ' '.join(f'(local {nm} {t})' for nm, t in self.decls)
        return f'''(func (export "f{idx}") (param $p0 i32) (param $p1 i64) (param $p2 f64) (param $p3 f32) (result i64)
    (local $sum i64) {decls}
    {loop}
    {default_arm}
    {' '.join(lines)}
    (local.get $sum))'''

    def module(self):
        R = self.R
        helpers = '''
  (func $clob (param $a i32) (param $b i64) (param $c f64) (param $d f32)
              (param $e i64) (param $f i32) (param $g i64) (param $h f64)
              (param $i i64) (param $j i32) (result i64)
    (local $t i64)
    (local.set $t (i64.xor (i64.extend_i32_u (local.get $a)) (local.get $b)))
    (local.set $t (i64.add (local.get $t) (i64.add (i64.reinterpret_f64 (local.get $c)) (i64.extend_i32_u (i32.reinterpret_f32 (local.get $d))))))
    (local.set $t (i64.xor (local.get $t) (local.get $e)))
    (local.set $t (i64.add (local.get $t) (i64.extend_i32_u (local.get $f))))
    (local.set $t (i64.add (local.get $t) (local.get $g)))
    (local.set $t (i64.xor (local.get $t) (i64.reinterpret_f64 (local.get $h))))
    (local.set $t (i64.add (local.get $t) (local.get $i)))
    (i64.xor (local.get $t) (i64.extend_i32_u (local.get $j))))
  (func $pair (param $a i32) (param $b i64) (result i32 i64)
    (i32.add (local.get $a) (i32.const 3))
    (i64.xor (local.get $b) (i64.const 0x123456789abcdef0)))
  (func $mix4 (param $a i32) (param $b i64) (param $c f64) (param $d f32)
              (param $e i32) (param $f i64) (param $g f64) (param $h f32)
              (param $i i32) (param $j i64) (param $k f64) (param $l f32)
              (result i32 i64 f64 f32)
    (i32.add (local.get $a) (i32.add (local.get $e) (local.get $i)))
    (i64.xor (local.get $b) (i64.add (local.get $f) (local.get $j)))
    (f64.add (local.get $c) (local.get $g))
    (f32.add (local.get $d) (f32.add (local.get $h) (local.get $l))))'''
        fns = '\n  '.join(self.func(i) for i in range(R.choice([2, 3])))
        return f'''(module
  (memory (export "mem") 1 100)
  (table 4 funcref)
  {helpers}
  {fns}
)
'''


if __name__ == '__main__':
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    sys.stdout.write(G(seed).module())
