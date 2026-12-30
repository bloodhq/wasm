"""Random valid WebAssembly module generator for differential testing of the Blood compiler.
Usage: attack.py SEED > module.wat
Shapes: many locals (spills) across nested loops/blocks with jumps out; calls with many args
and values live across them; memory loads/stores including masked/near-edge addresses;
integer/float edge ops; br_table; select/wrap; globals; optionally table.call_indirect.
All loops are bounded. Generated code produces a checksum stored to memory and returned.
"""
import random, sys

class Gen:
    def __init__(self, seed):
        self.R = random.Random(seed)
        self.seed = seed
        R = self.R
        # Locals: types and indices
        self.decls = []  # list of (name, type)
        self.bytype = {'i32': [], 'i64': [], 'f32': [], 'f64': []}
        self.n = 0
        def add(t, count, prefix):
            for _ in range(count):
                name = f'${prefix}{self.n}'
                self.decls.append((name, t))
                self.bytype[t].append(name)
                self.n += 1
        add('i32', 14, 'i')
        add('i64', 14, 'l')
        add('f32', 9, 'f')
        add('f64', 9, 'd')
        # loop counters (not in random expression pool so loops stay bounded)
        self.counters = []
        for _ in range(6):
            name = f'$c{self.n}'
            self.decls.append((name, 'i32'))
            self.counters.append(name)
            self.n += 1
        self.types = ['i32', 'i64', 'f32', 'f64']
        self.labels_counter = 0
        self.loop_counter = 0
        self.helper_names = ['$h1', '$h2', '$h3']
        self.table_names = ['$t0', '$t1', '$t2', '$t3']
        self.loop_depth = 0
        # helpers
        self.helpers = self.make_helpers()

    def L(self, t):
        return self.R.choice(self.bytype[t])

    def typ_pick(self):
        return self.R.choice(self.types)

    def c32(self):
        R = self.R
        return R.choice([0, 1, 2, 3, 7, 8, 15, 16, 31, 32, 33, 63, 64, 0x7fffffff, -1, -2, -2147483648, 0xffffffff, 0x10000, 0xffff, 0xfff0, R.randrange(-1000, 1000)])

    def c64(self):
        R = self.R
        return R.choice([0, 1, 2, 3, 7, 8, 31, 32, 63, 64, -1, -2, -9223372036854775808, 9223372036854775807, 0x123456789abcdef0, R.randrange(-100000, 100000)])

    def cond(self, d=1):
        R = self.R
        t = R.choice(['i32', 'i64', 'f64'])
        if d <= 0:
            a = f'(local.get {self.L(t)})'; b = f'(local.get {self.L(t)})'
        else:
            a = self.e(t, d - 1); b = self.e(t, d - 1)
        if t == 'f64':
            op = R.choice(['eq', 'ne', 'lt', 'gt', 'le', 'ge'])
        else:
            op = R.choice(['eq', 'ne', 'lt_s', 'lt_u', 'gt_s', 'gt_u', 'le_s', 'le_u', 'ge_s', 'ge_u'])
        return f'({t}.{op} {a} {b})'

    def addr(self, d=1, kind='safe'):
        R = self.R
        # address expressions sometimes try to smuggle a bad top half / wrap / select
        base = self.e('i32', d)
        if kind == 'safe':
            mask = R.choice([0x3fff, 0x7fff, 0x3ff, 0xf00, 0x1fff])
            off = R.choice([0, 0, 4, 8, 16, 32]) if False else 0
            return f'(i32.and {base} (i32.const {mask}))'
        if kind == 'edge':
            lo = R.choice(['0xfff0', '0xfffc', '0xfffd', '0xffff', '0xfff8', '0xff00'])
            return f'(i32.or (i32.and {base} (i32.const 0xffff)) (i32.const {lo}))'
        if kind == 'wrap':
            return f'(i32.wrap_i64 {self.e("i64", d)})'
        if kind == 'select':
            m = R.choice([0x3fff, 0xff0, 0xffff, 0xfff0])
            return f'(select (i32.and {base} (i32.const {m})) {self.e("i32", d)} (i32.and {self.e("i32", d)} (i32.const 1)))'
        if kind == 'dirty':
            high = R.choice([0xdeadbeef, 0x10000000, 0xffffffff, 0x7fff0000])
            low = R.randrange(0, 0x8000)
            v = (high << 32) | low
            return f'(i32.wrap_i64 (select (i64.const {v}) (i64.const {low}) (i32.and {base} (i32.const 1))))'
        return base

    def load(self, t, d=1, kind='safe'):
        R = self.R
        if t == 'i32':
            op = R.choice(['i32.load', 'i32.load8_u', 'i32.load8_s', 'i32.load16_u', 'i32.load16_s'])
            width = 4 if op in ('i32.load',) else (2 if '16' in op else 1)
        elif t == 'i64':
            op = R.choice(['i64.load', 'i64.load8_u', 'i64.load32_u', 'i64.load16_s'])
            width = 8 if op == 'i64.load' else (4 if '32' in op else (2 if '16' in op else 1))
        elif t == 'f32':
            op = 'f32.load'; width = 4
        else:
            op = 'f64.load'; width = 8
        off = 0
        a = self.addr(d, kind)
        return f'({op} offset={off} {a})'

    def store_stmt(self, d=1, kind='safe'):
        R = self.R
        t = R.choice(['i32', 'i32', 'i64', 'i64'])
        if t == 'i32':
            op = R.choice(['i32.store', 'i32.store8', 'i32.store16'])
        elif t == 'i64':
            op = R.choice(['i64.store', 'i64.store8', 'i64.store32'])
        elif t == 'f32':
            op = 'f32.store'
        else:
            op = 'f64.store'
        return f'({op} {self.addr(d, kind)} {self.e(t, d)})'

    def e(self, t, d=2):
        R = self.R
        k = R.randrange(12)
        if k == 0 or d <= 0:
            return f'(local.get {self.L(t)})' if R.random() < 0.75 else self.const(t)
        if k == 1 and d > 0:
            # select with same type
            return f'(select {self.e(t, d-1)} {self.e(t, d-1)} {self.cond(d-1)})'
        if k == 2 and t == 'i32':
            return R.choice([
                f'(i32.wrap_i64 {self.e("i64", d-1)})',
                self.load('i32', d-1, R.choice(['safe','safe','safe','wrap','select','dirty'])),
                f'(local.tee {self.L("i32")} (i32.add {self.e("i32", d-1)} {self.e("i32", d-1)}))',
                f'(global.get $gi32)',
            ])
        if k == 2 and t == 'i64':
            return R.choice([
                f'(i64.extend_i32_s {self.e("i32", d-1)})',
                f'(i64.extend_i32_u {self.e("i32", d-1)})',
                self.load('i64', d-1, R.choice(['safe','safe','safe','wrap','select','dirty'])),
                f'(global.get $gi64)',
            ])
        if k == 2 and t == 'f32':
            return R.choice([
                f'(f32.convert_i32_s {self.e("i32", d-1)})',
                f'(f32.demote_f64 {self.e("f64", d-1)})',
                f'(f32.reinterpret_i32 {self.e("i32", d-1)})',
                self.load('f32', d-1, R.choice(['safe','safe','wrap','select'])),
                f'(global.get $gf32)',
            ])
        if k == 2 and t == 'f64':
            return R.choice([
                f'(f64.convert_i32_s {self.e("i32", d-1)})',
                f'(f64.convert_i64_s {self.e("i64", d-1)})',
                f'(f64.promote_f32 {self.e("f32", d-1)})',
                f'(f64.reinterpret_i64 {self.e("i64", d-1)})',
                self.load('f64', d-1, R.choice(['safe','safe','wrap','select'])),
                f'(global.get $gf64)',
            ])
        if k == 3 and t == 'i32':
            # helper call result and calls with many args
            return f'(call $h1 {self.e("i32", d-1)} {self.e("i64", d-1)} {self.e("f64", d-1)} {self.e("f32", d-1)} {self.e("i32", d-1)} {self.e("i64", d-1)})'
        if k == 4 and t == 'i64':
            return f'(call $h2 {self.e("i32", d-1)} {self.e("i64", d-1)} {self.e("i32", d-1)})'
        if k == 5 and t == 'i32':
            return f'(i32.trunc_sat_f64_s {self.e("f64", d-1)})'
        if k == 5 and t == 'i64':
            return f'(i64.trunc_sat_f64_s {self.e("f64", d-1)})'
        if k == 5 and t == 'f32':
            return f'(f32.{R.choice(["abs","neg","ceil","floor","trunc","nearest","sqrt"])} {self.e("f32", d-1)})'
        if k == 5 and t == 'f64':
            return f'(f64.{R.choice(["abs","neg","ceil","floor","trunc","nearest","sqrt"])} {self.e("f64", d-1)})'
        if k == 6:
            # unary / bitwise
            if t == 'i32':
                op = R.choice(['clz', 'ctz', 'popcnt', 'eqz', 'extend8_s', 'extend16_s'])
                if op == 'eqz':
                    return f'(i32.eqz {self.e("i32", d-1)})'
                return f'(i32.{op} {self.e("i32", d-1)})'
            if t == 'i64':
                op = R.choice(['clz', 'ctz', 'popcnt', 'extend8_s', 'extend16_s', 'extend32_s'])
                return f'(i64.{op} {self.e("i64", d-1)})'
            if t == 'f32':
                return f'(f32.div {self.e("f32", d-1)} (f32.const 3.0))'
            return f'(f64.div {self.e("f64", d-1)} (f64.const 3.0))'
        if k == 7:
            # binary with careful divisor / shift masking to avoid traps
            if t == 'i32':
                op = R.choice(['add','sub','mul','and','or','xor','shl','shr_s','shr_u','rotl','rotr','div_s','div_u','rem_s','rem_u','lt_s','lt_u','gt_s','gt_u','le_s','le_u','ge_s','ge_u','eq','ne'])
                if op in ('div_s','div_u','rem_s','rem_u'):
                    b = f'(i32.or (i32.and {self.e("i32", d-1)} (i32.const 0xff)) (i32.const 1))'
                    if op in ('div_s','rem_s'):
                        # avoid INT_MIN / -1: force positive divisor 1..255
                        pass
                    return f'(i32.{op} {self.e("i32", d-1)} {b})'
                if op in ('shl','shr_s','shr_u','rotl','rotr'):
                    return f'(i32.{op} {self.e("i32", d-1)} (i32.const {R.choice([0,1,3,7,15,31,32,33,63,64,127,255,-1])}))'
                if op in ('lt_s','lt_u','gt_s','gt_u','le_s','le_u','ge_s','ge_u','eq','ne'):
                    return f'(i32.{op} {self.e("i32", d-1)} {self.e("i32", d-1)})'
                return f'(i32.{op} {self.e("i32", d-1)} {self.e("i32", d-1)})'
            if t == 'i64':
                op = R.choice(['add','sub','mul','and','or','xor','shl','shr_s','shr_u','rotl','rotr','div_s','div_u','rem_s','rem_u'])
                if op in ('div_s','div_u','rem_s','rem_u'):
                    b = f'(i64.or (i64.and {self.e("i64", d-1)} (i64.const 0xff)) (i64.const 1))'
                    return f'(i64.{op} {self.e("i64", d-1)} {b})'
                if op in ('shl','shr_s','shr_u','rotl','rotr'):
                    return f'(i64.{op} {self.e("i64", d-1)} (i64.const {R.choice([0,1,7,31,32,63,64,65,127,255,-1])}))'
                return f'(i64.{op} {self.e("i64", d-1)} {self.e("i64", d-1)})'
            if t == 'f32':
                op = R.choice(['add','sub','mul','div','min','max'])
                return f'(f32.{op} {self.e("f32", d-1)} {self.e("f32", d-1)})'
            op = R.choice(['add','sub','mul','div','min','max'])
            return f'(f64.{op} {self.e("f64", d-1)} {self.e("f64", d-1)})'
        if k == 8:
            # conversions including trapping ones only in safe spots? trunc (not sat) can trap; include occasionally
            if t == 'i32':
                return R.choice([
                    f'(i32.trunc_f64_s (f64.min (f64.max {self.e("f64", d-1)} (f64.const -1000000)) (f64.const 1000000)))',
                    f'(i32.trunc_f32_s {self.e("f32", d-1)})',
                    f'(i32.add {self.e("i32", d-1)} (i32.const {self.c32()}))',
                ])
            if t == 'i64':
                return f'(i64.add {self.e("i64", d-1)} (i64.const {self.c64()}))'
            if t == 'f32':
                return f'(f32.mul {self.e("f32", d-1)} (f32.const 0.5))'
            return f'(f64.mul {self.e("f64", d-1)} (f64.const 0.5))'
        if k == 9 and t == 'i32':
            return f'(i32.sub {self.e("i32", d-1)} (i32.const {self.c32()}))'
        if k == 10 and t == 'i32':
            return f'(local.tee {self.L("i32")} {self.e("i32", d-1)})'
        # fallback binary of same type
        if t == 'i32':
            return f'(i32.add {self.e("i32", d-1)} {self.e("i32", d-1)})'
        if t == 'i64':
            return f'(i64.xor {self.e("i64", d-1)} {self.e("i64", d-1)})'
        if t == 'f32':
            return f'(f32.add {self.e("f32", d-1)} {self.e("f32", d-1)})'
        return f'(f64.add {self.e("f64", d-1)} {self.e("f64", d-1)})'

    def const(self, t):
        R = self.R
        if t == 'i32':
            return f'(i32.const {self.c32()})'
        if t == 'i64':
            return f'(i64.const {self.c64()})'
        if t == 'f32':
            v = R.choice([0x00000000, 0x80000000, 0x7f800000, 0xff800000, 0x7fc00000, 0x3f800000, 0xbf800000, 0x3f000000, 0x00000001, 0x7f7fffff])
            return f'(f32.reinterpret_i32 (i32.const 0x{v:08x}))'
        v = R.choice([0x0000000000000000, 0x8000000000000000, 0x7ff0000000000000, 0xfff0000000000000, 0x7ff8000000000000, 0x3ff0000000000000, 0xbff0000000000000, 0x3fe0000000000000, 0x0000000000000001, 0x7fefffffffffffff])
        return f'(f64.reinterpret_i64 (i64.const 0x{v:016x}))'

    def set_stmt(self, t=None, d=2):
        R = self.R
        if t is None:
            t = R.choice(['i32','i32','i32','i64','i64','f64','f32'])
        return f'(local.set {self.L(t)} {self.e(t, d)})'

    def branch_cond(self, labels):
        R = self.R
        if R.random() < 0.5:
            return self.cond(1)
        return self.e('i32', 1)

    def again(self, i, info, bound=None):
        # info[i] = (label_name, is_loop, counter_name)
        name, is_loop, ctr = info[i]
        if not is_loop:
            return None
        b = bound or self.R.randrange(2, 6)
        return f'(br_if {name} (i32.lt_u (local.tee {ctr} (i32.add (local.get {ctr}) (i32.const 1))) (i32.const {b})))'

    def s(self, d, labels, depth=0):
        """One statement. labels is list innermost-first of (label, is_loop, counter)."""
        R = self.R
        k = R.randrange(22)
        # branch if to any label
        if k == 0 and labels:
            i = R.randrange(len(labels))
            name, is_loop, ctr = labels[i]
            if is_loop:
                return self.again(i, labels)
            return f'(br_if {name} {self.branch_cond(labels)})'
        if k == 1 and labels:
            # unconditional branch out of blocks (never to loops)
            blocks = [x for x in labels if not x[1]]
            if blocks:
                name = R.choice(blocks)[0]
                return f'(br {name})'
        if d and k == 2:
            # if/else with nested blocks
            inner = [('$B' + str(self.new_label()), False, None)] + labels
            # actually if arms are implicit blocks; branches targeting label 0 inside arm can't use named unless block. wrap with blocks
            ln = '$B' + str(self.new_label())
            then = self.b(d-1, [(ln, False, None)] + labels)
            el = self.b(d-1, [(ln, False, None)] + labels)
            return f'(if {self.branch_cond(labels)} (then (block {ln} {then})) (else (block {ln} {el})))'
        if d and k == 3:
            ln = '$B' + str(self.new_label())
            return f'(block {ln} {self.b(d-1, [(ln, False, None)] + labels)})'
        if d and k in (4, 5):
            # bounded loop; allocate a fresh counter local by picking one not used by active loops
            used = {x[2] for x in labels if x[1] and x[2]}
            ctr = next((nm for nm in self.counters if nm not in used), None)
            if ctr is None:
                return self.set_stmt(d=d)
            ln = '$L' + str(self.new_label())
            bounded = R.randrange(2, 6)
            inner = [(ln, True, ctr)] + labels
            body = self.b(d-1, inner, depth+1)
            return f'(local.set {ctr} (i32.const 0)) (loop {ln} {body} (local.set {ctr} (i32.add (local.get {ctr}) (i32.const 1))) (br_if {ln} (i32.lt_u (local.get {ctr}) (i32.const {bounded}))))'
        if d and k == 6:
            # loop with br_table among nested blocks, all void
            ln = '$L' + str(self.new_label())
            used = {x[2] for x in labels if x[1] and x[2]}
            ctr = next((nm for nm in self.counters if nm not in used), None)
            if ctr is None:
                return self.set_stmt(d=d)
            b1 = '$B' + str(self.new_label()); b2 = '$B' + str(self.new_label()); b3 = '$B' + str(self.new_label())
            # br_table targets are in scope at the br_table itself
            targets = [b1, b2, b3] + [x[0] for x in labels if not x[1]][:2]
            default = R.choice(targets)
            sel = f'(i32.and {self.e("i32", 1)} (i32.const {len(targets)-1}))'
            loop_labels = [(ln, True, ctr)] + labels
            lvl1 = [(b2, False, None), (b3, False, None)] + loop_labels
            lvl2 = [(b3, False, None)] + loop_labels
            body = f'(block {b3} (block {b2} (block {b1} (br_table {" ".join(targets)} {default} {sel})) {self.b(d-1, lvl1)}) {self.b(d-1, lvl2)})'
            return f'(local.set {ctr} (i32.const 0)) (loop {ln} {body} {self.b(d-1, loop_labels)} (local.set {ctr} (i32.add (local.get {ctr}) (i32.const 1))) (br_if {ln} (i32.lt_u (local.get {ctr}) (i32.const {R.randrange(2,5)}))))'
        if k == 7:
            return self.store_stmt(d, R.choice(['safe','safe','safe','edge']))
        if k == 8:
            # helper calls with many live arguments, store result
            return f'(local.set {self.L("i32")} (call $h1 {self.e("i32",1)} {self.e("i64",1)} {self.e("f64",1)} {self.e("f32",1)} {self.e("i32",1)} {self.e("i64",1)}))'
        if k == 9:
            return f'(local.set {self.L("i64")} (call $h2 {self.e("i32",1)} {self.e("i64",1)} {self.e("i32",1)}))'
        if k == 10:
            # memory.grow sometimes, store result
            return f'(local.set {self.L("i32")} (memory.grow (i32.const 0)))'
        if k == 11:
            # drop of an expression could trap conversion occasionally; use sat mostly
            return f'(drop {self.e(self.typ_pick(), 1)})'
        if k == 12:
            # calls in a block with values live
            return f'(local.set {self.L("i32")} (call $h3 {self.e("i32",1)} {self.e("i32",1)}))'
        if k == 13:
            # table indirect call with masked index (table size 8, matching type $ti)
            idx = f'(i32.and {self.e("i32",1)} (i32.const 3))'
            return f'(local.set {self.L("i32")} (call_indirect (type $ti) {self.e("i32",1)} {idx}))'
        if k == 14 and depth > 0:
            return self.store_stmt(d, 'edge')
        # default: set 1-4 locals of random types
        cnt = R.randrange(1, 5)
        return ' '.join(self.set_stmt(d=2) for _ in range(cnt))

    def b(self, d, labels, depth=0):
        return ' '.join(self.s(d, labels, depth) for _ in range(self.R.randrange(2, 5)))

    def new_label(self):
        self.labels_counter += 1
        return self.labels_counter

    def make_helpers(self):
        R = self.R
        out = []
        # helper 1: many params mixed, returns i32; includes memory access at masked param and branchy code
        out.append("""
  (func $h1 (param $a i32) (param $b i64) (param $c f64) (param $d f32) (param $e i32) (param $f i64) (result i32)
    (local $x i32) (local $y i64) (local $z f64)
    (local.set $x (i32.add (local.get $a) (i32.wrap_i64 (local.get $b))))
    (local.set $y (i64.xor (local.get $b) (i64.extend_i32_u (local.get $e))))
    (local.set $z (f64.add (local.get $c) (f64.promote_f32 (local.get $d))))
    (if (i32.lt_u (local.get $e) (i32.const 7))
      (then (local.set $x (i32.add (local.get $x) (i32.load offset=16 (i32.and (local.get $a) (i32.const 0x3fff))))))
      (else (local.set $x (i32.xor (local.get $x) (i32.add (local.get $e) (i32.const 3))))))
    (i32.add (i32.add (local.get $x) (i32.wrap_i64 (local.get $y))) (i32.trunc_sat_f64_s (local.get $z))))""")
        out.append("""
  (func $h2 (param $a i32) (param $b i64) (param $c i32) (result i64)
    (local $x i64) (local $y i32)
    (local.set $x (i64.mul (local.get $b) (i64.add (i64.extend_i32_s (local.get $a)) (i64.const 3))))
    (local.set $y (i32.add (local.get $a) (local.get $c)))
    (if (i32.gt_s (local.get $c) (i32.const 5))
      (then (local.set $x (i64.sub (local.get $x) (i64.extend_i32_u (local.get $y)))))
      (else (local.set $x (i64.add (local.get $x) (i64.extend_i32_u (local.get $a))))))
    (block (block (br_if 1 (i32.and (local.get $y) (i32.const 7))) (local.set $x (i64.rotl (local.get $x) (i64.const 7))) (br 1))
      (local.set $x (i64.xor (local.get $x) (i64.shr_u (local.get $x) (i64.const 3)))))
    (local.get $x))""")
        out.append("""
  (func $h3 (param $a i32) (param $b i32) (result i32)
    (local $x i32) (local $y i32) (local $z i32)
    (local.set $x (i32.sub (local.get $a) (local.get $b)))
    (local.set $y (i32.xor (i32.shl (local.get $a) (i32.const 5)) (i32.shr_u (local.get $b) (i32.const 3))))
    (local.set $z (i32.div_s (local.get $x) (i32.or (i32.and (local.get $b) (i32.const 255)) (i32.const 1))))
    (i32.rotl (i32.add (local.get $x) (local.get $z)) (i32.and (local.get $y) (i32.const 31))))""")
        # table funcs
        out.append("""
  (func $t0 (type $ti) (i32.add (local.get 0) (i32.const 1)))
  (func $t1 (type $ti) (i32.mul (local.get 0) (i32.const 3)))
  (func $t2 (type $ti) (i32.xor (local.get 0) (i32.const -5)))
  (func $t3 (type $ti) (i32.sub (i32.const 7) (local.get 0)))""")
        return out

    def func(self, idx):
        R = self.R
        # Each exported function initializes locals, runs bounded body, accumulates checksum
        # choose some seed values with edge semantics
        inits = []
        for name, t in self.decls:
            if t == 'i32':
                inits.append(f'(local.set {name} {self.const("i32")})')
            elif t == 'i64':
                inits.append(f'(local.set {name} {self.const("i64")})')
            elif t == 'f32':
                inits.append(f'(local.set {name} {self.const("f32")})')
            else:
                inits.append(f'(local.set {name} {self.const("f64")})')
        # only initialize some locals to keep code smaller? do all but could be big; shuffle and init subset
        body = self.b(4, [], 0) if False else self.b(3, [], 0)
        # checksum across locals of all types into memory and return i64
        parts = []
        for i, (name, t) in enumerate(self.decls):
            if t == 'i32':
                v = f'(i64.extend_i32_u (local.get {name}))'
            elif t == 'i64':
                v = f'(local.get {name})'
            elif t == 'f32':
                v = f'(i64.extend_i32_u (i32.reinterpret_f32 (select (f32.reinterpret_i32 (i32.const 0x7fc00000)) (local.get {name}) (f32.ne (local.get {name}) (local.get {name})))))'
            else:
                v = f'(i64.reinterpret_f64 (select (f64.reinterpret_i64 (i64.const 0x7ff8000000000000)) (local.get {name}) (f64.ne (local.get {name}) (local.get {name}))))'
            parts.append(f'(i64.mul (i64.xor (local.get $sum) {v}) (i64.const {R.choice([31, 33, 131, 65599])}))')
        # combine checksum sequentially into $sum local (declare extra i64)
        sum_lines = ' '.join(f'(local.set $sum {p})' for p in parts)
        ret = R.choice([' (i64.store offset=0 (i32.const 0) (local.get $sum)) (local.get $sum)',
                        ' (i64.store offset=8 (i32.and (local.get 0) (i32.const 0x3ff0)) (local.get $sum)) (local.get $sum)']) if R.random() < 0.7 else ' (local.get $sum)'
        params = [(f'$p{i}', t) for i, t in enumerate(['i32','i64','f64','f32'])]
        pstr = ' '.join(f'(param {n} {t})' for n, t in params)
        # use params in prologue to vary init
        puse = ' '.join(f'(local.set {self.L(t)} (local.get {n}))' for n, t in params)
        decls = ' '.join(f'(local {name} {t})' for name, t in self.decls)
        init_str = ' '.join(inits[:20])  # initialize some locals for varied state
        return f'''  (func (export "f{idx}") {pstr} (result i64)
    (local $sum i64) {decls}
    {puse}
    {init_str}
    {body}
    (local.set $sum (i64.extend_i32_u (local.get $p0)))
    {sum_lines}
    {ret})'''

    def module(self):
        # type for call_indirect
        fns = '\n'.join(self.func(i) for i in range(self.R.choice([2,3,4])))
        helpers = '\n'.join(self.helpers[0:3])
        tablefuncs = self.helpers[3]
        # Note: each generated function uses same decls and $sum local declaration
        return f'''(module
  (type $ti (func (param i32) (result i32)))
  (memory (export "mem") 1 100)
  (global $gi32 (mut i32) (i32.const 0x12345678))
  (global $gi64 (mut i64) (i64.const 0x123456789abcdef0))
  (global $gf32 (mut f32) (f32.const 1.5))
  (global $gf64 (mut f64) (f64.const -2.25))
  (table $tbl 4 funcref)
  (elem (i32.const 0) $t0 $t1 $t2 $t3)
  {helpers}
  {tablefuncs}
  {fns}
)
'''

def main():
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    g = Gen(seed)
    sys.stdout.write(g.module())

if __name__ == '__main__':
    main()
