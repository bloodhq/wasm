"""Value-carrying control-flow generator: branches out of loops/blocks carrying values,
br_table with values, multi-value blocks, many live locals across calls/backedges."""
import random, sys

class G:
    def __init__(self, seed):
        self.R = random.Random(seed)
        R = self.R
        self.decls = []
        self.pool = {'i32': [], 'i64': [], 'f32': [], 'f64': []}
        self.counters = []
        self.n = 0
        def add(t, cnt, pre):
            for _ in range(cnt):
                nm = f'${pre}{self.n}'; self.n += 1
                self.decls.append((nm, t)); self.pool[t].append(nm)
        add('i32', 12, 'i'); add('i64', 12, 'l'); add('f32', 6, 'f'); add('f64', 6, 'd')
        for _ in range(8):
            nm = f'$c{self.n}'; self.n += 1
            self.decls.append((nm, 'i32')); self.counters.append(nm)
        self.lbl = 0
    def newl(self, p):
        self.lbl += 1; return f'${p}{self.lbl}'
    def L(self, t):
        return self.R.choice(self.pool[t])
    def lit(self, t):
        R = self.R
        if t == 'i32':
            v = R.choice([0,1,2,3,7,15,31,32,33,63,64,-1,-2,0x7fffffff,-0x80000000,0x12345678,R.randrange(-1000,1000)])
            return f'(i32.const {v})'
        if t == 'i64':
            v = R.choice([0,1,2,3,7,31,63,64,-1,-2,0x7fffffffffffffff,-0x8000000000000000,0x123456789abcdef0,R.randrange(-100000,100000)])
            return f'(i64.const {v})'
        if t == 'f32':
            bits = R.choice([0x00000000,0x80000000,0x3f800000,0xbf800000,0x3f000000,0x40000000,0xc0000000,0x4b000000,0x7f7fffff,0x7f800000,0xff800000,0x7fc00000])
            return f'(f32.reinterpret_i32 (i32.const 0x{bits:08x}))'
        bits = R.choice([0,0x8000000000000000,0x3ff0000000000000,0xbff0000000000000,0x3fe0000000000000,0x4004000000000000,0xc004000000000000,0x4330000000000000,0x7fefffffffffffff,0x7ff0000000000000,0xfff0000000000000,0x7ff8000000000000])
        return f'(f64.reinterpret_i64 (i64.const 0x{bits:016x}))'
    def cond(self):
        R = self.R; t = R.choice(['i32','i64','f64'])
        a = self.e(t,0); b = self.e(t,0)
        if t == 'f64':
            op = R.choice(['eq','ne','lt','gt','le','ge'])
        else:
            op = R.choice(['eq','ne','lt_s','lt_u','gt_s','gt_u','le_s','le_u','ge_s','ge_u'])
        return f'({t}.{op} {a} {b})'
    def e(self, t, d=1):
        R = self.R
        if d <= 0 or R.random() < 0.35:
            if R.random() < 0.8: return f'(local.get {self.L(t)})'
            return self.lit(t)
        k = R.randrange(8)
        if k == 0:
            return f'(select {self.e(t,d-1)} {self.e(t,d-1)} {self.cond()})'
        if k == 1 and t in ('i32','i64'):
            # helper call returning type via reinterpret/wrap
            if t == 'i32':
                return f'(call $h32 {self.e("i32",d-1)} {self.e("i64",d-1)} {self.e("i64",d-1)} {self.e("i64",d-1)} {self.e("i64",d-1)} {self.e("i64",d-1)} {self.e("i64",d-1)} {self.e("i64",d-1)} {self.e("i64",d-1)})'
            return f'(call $h64 {self.e("i32",d-1)} {self.e("i64",d-1)} {self.e("i64",d-1)} {self.e("i64",d-1)} {self.e("i64",d-1)} {self.e("i64",d-1)} {self.e("i64",d-1)} {self.e("i64",d-1)} {self.e("i64",d-1)})'
        if k == 2 and t in ('i32','i64'):
            op = R.choice(['add','sub','mul','xor','and','or','rotl','rotr','shl','shr_u','shr_s'])
            if op in ('rotl','rotr','shl','shr_u','shr_s'):
                return f'({t}.{op} {self.e(t,d-1)} {self.lit(t)})'
            if t == 'i32' and op in ('add','sub','mul','xor','and','or'):
                pass
            return f'({t}.{op} {self.e(t,d-1)} {self.e(t,d-1)})'
        if k == 3 and t in ('i32','i64'):
            # safe memory load
            addr = f'(i32.and {self.e("i32",d-1)} (i32.const 0x3fff))'
            if t == 'i32': return f'(i32.load offset=0 {addr})'
            return f'(i64.load offset=0 {addr})'
        if k == 4 and t == 'i32':
            return f'(i32.wrap_i64 {self.e("i64",d-1)})'
        if k == 4 and t == 'i64':
            return f'(i64.extend_i32_s {self.e("i32",d-1)})'
        if k == 4 and t == 'f64':
            return f'(f64.convert_i32_s {self.e("i32",d-1)})'
        if k == 4 and t == 'f32':
            return f'(f32.convert_i32_s {self.e("i32",d-1)})'
        if k == 5 and t == 'f64':
            return f'(f64.{R.choice(["add","sub","mul","div","min","max"])} {self.e(t,d-1)} {self.e(t,d-1)})'
        if k == 5 and t == 'f32':
            return f'(f32.{R.choice(["add","sub","mul","div","min","max"])} {self.e(t,d-1)} {self.e(t,d-1)})'
        if k == 6 and t == 'i32':
            return f'(i32.reinterpret_f32 {self.e("f32",d-1)})' if False else f'(i32.add {self.e("i32",d-1)} {self.e("i32",d-1)})'
        if k == 7 and t == 'i32':
            return f'(i32.trunc_sat_f64_s {self.e("f64",d-1)})'
        if k == 7 and t == 'i64':
            return f'(i64.trunc_sat_f64_s {self.e("f64",d-1)})'
        # fallback
        if t == 'i32': return f'(i32.xor {self.e(t,d-1)} {self.e(t,d-1)})'
        if t == 'i64': return f'(i64.xor {self.e(t,d-1)} {self.e(t,d-1)})'
        if t == 'f32': return f'(f32.add {self.e(t,d-1)} {self.e(t,d-1)})'
        return f'(f64.add {self.e(t,d-1)} {self.e(t,d-1)})'
    def sets(self, k=None, d=1):
        R = self.R
        if k is None: k = R.randrange(1,4)
        out=[]
        for _ in range(k):
            t = R.choice(['i32','i32','i64','i64','f64','f32'])
            out.append(f'(local.set {self.L(t)} {self.e(t,d)})')
        return ' '.join(out)
    def stmt(self, d, depth, labels):
        """labels: list of (name, type) typed block labels viable for br with value; or loop info separate."""
        R=self.R
        k=R.randrange(14)
        if k==0:
            return self.sets(d=2)
        if k==1 and labels:
            # conditional branch out carrying a value
            name,t = R.choice(labels)
            return f'(if {self.cond()} (then (br {name} {self.e(t,2)})))'
        if k==2 and labels:
            name,t = R.choice(labels)
            return f'(br {name} {self.e(t,2)})'
        if k==3:
            # safe store
            t = R.choice(['i32','i64'])
            addr = f'(i32.and {self.e("i32",1)} (i32.const 0x3fff))'
            return f'({t}.store {addr} {self.e(t,1)})'
        if k==4:
            return f'(local.set {self.L("i64")} (call $h64 {self.e("i32",1)} {self.e("i64",1)} {self.e("i64",1)} {self.e("i64",1)} {self.e("i64",1)} {self.e("i64",1)} {self.e("i64",1)} {self.e("i64",1)} {self.e("i64",1)}))'
        if k==5:
            return f'(local.set {self.L("i32")} (call $h32 {self.e("i32",1)} {self.e("i64",1)} {self.e("i64",1)} {self.e("i64",1)} {self.e("i64",1)} {self.e("i64",1)} {self.e("i64",1)} {self.e("i64",1)} {self.e("i64",1)}))'
        if k==6:
            return f'(drop (memory.grow (i32.const 0)))'
        if k==7:
            # loop with backedge and live values; can also branch out to labels
            used={x[2] for x in labels if len(x)>2 and x[2]}
            ctr=next((c for c in self.counters if c not in used), None)
            if ctr is None: return self.sets(d=2)
            ln=self.newl('L')
            body=[]
            body.append(self.sets(1,1))
            if labels and R.random()<0.5:
                nm,t=R.choice(labels)
                body.append(f'(if {self.cond()} (then (br {nm} {self.e(t,2)})))')
            body.append(self.sets(2,1))
            body.append(f'(local.set {ctr} (i32.add (local.get {ctr}) (i32.const 1)))')
            body.append(f'(br_if {ln} (i32.lt_u (local.get {ctr}) (i32.const {R.randrange(2,7)})))')
            return f'(local.set {ctr} (i32.const 0)) (loop {ln} {" ".join(body)})'
        if k==8 and depth < 3:
            # nested if/else
            return f'(if {self.cond()} (then {self.stmt(d-1,depth+1,labels)} {self.stmt(d-1,depth+1,labels)}) (else {self.stmt(d-1,depth+1,labels)}))'
        if k==9 and depth < 3:
            # void block with branches inside
            bn = self.newl('B')
            return f'(block {bn} {self.stmt(d-1,depth+1,labels)} (br_if {bn} {self.cond()}) {self.stmt(d-1,depth+1,labels)})'
        if k==10 and labels:
            # value-carrying br_table with all targets same type
            name,t = R.choice(labels)
            count = R.randrange(2,4)
            names=[]
            inner=[]
            # create inner blocks with same result type nested; branch table targets them/default? all must produce if fallthrough
            # simple: use single typed outer block target repeatedly is allowed in br_table labels list
            targets = [name] * count
            val = self.e(t,2)
            sel = f'(i32.and {self.e("i32",1)} (i32.const {count-1}))'
            return f'(br_table {" ".join(targets)} {name} {sel} {val})' if False else self.sets(d=1)
        if k==11:
            return f'(drop {self.e(R.choice(["i32","i64","f32","f64"]),1)})'
        return self.sets(d=1)
    def body_seq(self, d, labels):
        return ' '.join(self.stmt(d,0,labels) for _ in range(self.R.randrange(3,6)))
    def typed_block(self, t, body_builder):
        bn=self.newl('B')
        body=body_builder([(bn,t)])
        # if fallthrough doesn't produce value, append default expression
        return f'(block {bn} (result {t}) {body} {self.lit(t)})'
    def func(self, idx):
        R=self.R
        # pick a result type for branch-out block
        t=R.choice(['i32','i64','f64','f32'])
        # Start with many local initializers
        init=' '.join(f'(local.set {nm} {self.lit(ty)})' for nm,ty in self.decls[:28])
        # main shape: typed block whose body has nested loops/blocks and may branch out early with a value,
        # plus long fallthrough path that sets locals and uses values.
        bn=self.newl('B')
        inner_body=[]
        # nest 2-4 loops/void blocks inside typed block; some statements branch to bn with value
        def nest(depth, labels):
            parts=[]
            if depth>0:
                ln=self.newl('L'); ctr=self.counters[depth%len(self.counters)]
                body=[]
                body.append(self.body_seq(2, labels))
                if R.random()<0.7:
                    body.append(f'(if {self.cond()} (then (br {bn} {self.e(t,2)})))')
                body.append(self.body_seq(2, labels))
                body.append(f'(local.set {ctr} (i32.add (local.get {ctr}) (i32.const 1)))')
                body.append(f'(br_if {ln} (i32.lt_u (local.get {ctr}) (i32.const {R.randrange(2,5)})))')
                parts.append(f'(local.set {ctr} (i32.const 0))')
                parts.append(f'(loop {ln} {" ".join(body)})')
                # optionally another block nested capturing result?
            else:
                parts.append(self.body_seq(2, labels))
            return ' '.join(parts)
        b = nest(R.choice([1,2,3]), [(bn,t)])
        # zero risk of infinite due to counter uniqueness? sleep: use distinct counters per depth by labels? use fixed per depth but nested loops same counter would clobber; avoid nesting same depth by generating flatten loops instead.
        # simpler: use one selected counter for all loops in this function (loops not nested with same?) We'll rebuild without nesting to be safe.
        return None
    # simpler safe generator: loops sequential, not nested sharing counters
    def make_func(self, idx):
        R=self.R
        t=R.choice(['i32','i64','f64','f32'])
        # initialize locals
        init=' '.join(f'(local.set {nm} {self.lit(ty)})' for nm,ty in self.decls[:28])
        bn=self.newl('B')
        # label list for branch out; types: only bn has result t; use void blocks labels separately
        labels=[(bn,t)]
        parts=[]
        # several independent segments, each inside block/loop structure, branches can exit whole typed block
        for seg in range(R.randrange(2,4)):
            kind=R.randrange(5)
            if kind==0:
                # nested void loops with conditional branch out carrying value
                ln1=self.newl('L'); ln2=self.newl('L'); c1=self.counters[0]; c2=self.counters[1]
                body1=[]
                body1.append(self.sets(2,2))
                if R.random()<0.7:
                    body1.append(f'(if {self.cond()} (then (br {bn} {self.e(t,2)})))')
                body1.append(self.sets(2,2))
                # inner loop
                body2=[]
                body2.append(self.sets(1,2))
                body2.append(f'(if {self.cond()} (then (br {bn} {self.e(t,2)})))')
                body2.append(self.sets(1,2))
                body2.append(f'(local.set {c2} (i32.add (local.get {c2}) (i32.const 1)))')
                body2.append(f'(br_if {ln2} (i32.lt_u (local.get {c2}) (i32.const {R.randrange(2,5)})))')
                body1.append(f'(local.set {c2} (i32.const 0)) (loop {ln2} {" ".join(body2)})')
                body1.append(self.sets(1,2))
                body1.append(f'(local.set {c1} (i32.add (local.get {c1}) (i32.const 1)))')
                body1.append(f'(br_if {ln1} (i32.lt_u (local.get {c1}) (i32.const {R.randrange(2,5)})))')
                parts.append(f'(local.set {c1} (i32.const 0)) (loop {ln1} {" ".join(body1)})')
            elif kind==1:
                # value-carrying br_table among nested typed blocks, all result type t
                b1=self.newl('B'); b2=self.newl('B')
                val=self.e(t,2); sel=f'(i32.and {self.e("i32",1)} (i32.const 3))'
                fb1=self.lit(t); fb2=self.lit(t)
                seg = (f'(block {b2} (result {t}) '
                       f'(block {b1} (result {t}) {val} {sel} br_table {b1} {b2} {bn}) '
                       f'drop {self.sets(2,2)} {fb1}) '
                       f'drop {self.sets(1,2)}')
                parts.append(seg)
            elif kind==2:
                # simple typed block with br_if inside nested blocks (void) carrying value
                b1=self.newl('B')
                body1=[self.sets(2,2), f'(br_if {b1} {self.cond()})', self.sets(1,2)]
                # br_if to b1 which has result t? can't branch conditionally to result block without value; use br to bn
                body1=[self.sets(1,2)]
                if R.random()<0.7: body1.append(f'(if {self.cond()} (then (br {bn} {self.e(t,2)})))')
                body1.append(self.sets(1,2))
                parts.append(f'(block {b1} {" ".join(body1)})')
            elif kind==3:
                # loop with br_if back and calls with many live locals, no early exit
                ln=self.newl('L'); c=self.counters[2]
                body=[self.sets(3,2), f'(local.set {self.L("i64")} (call $h64 {self.e("i32",1)} {self.e("i64",1)} {self.e("i64",1)} {self.e("i64",1)} {self.e("i64",1)} {self.e("i64",1)} {self.e("i64",1)} {self.e("i64",1)} {self.e("i64",1)}))',
                      f'(local.set {c} (i32.add (local.get {c}) (i32.const 1)))',
                      f'(br_if {ln} (i32.lt_u (local.get {c}) (i32.const {R.randrange(2,5)})))']
                parts.append(f'(local.set {c} (i32.const 0)) (loop {ln} {" ".join(body)})')
            else:
                # if/else updating many locals
                parts.append(f'(if {self.cond()} (then {self.sets(3,2)}) (else {self.sets(3,2)}))')
        val_expr=self.e(t,2)
        block=f'(block {bn} (result {t}) {" ".join(parts)} {val_expr})'
        # result checksum: combine block result into i64 local sum, plus all locals and memory store
        tmp='$tmp'
        if t == 'i32': bv='(i64.extend_i32_u (local.get $tmp))'
        elif t == 'i64': bv='(local.get $tmp)'
        elif t == 'f32': bv='(i64.extend_i32_u (i32.reinterpret_f32 (select (f32.reinterpret_i32 (i32.const 0x7fc00000)) (local.get $tmp) (f32.ne (local.get $tmp) (local.get $tmp)))))'
        else: bv='(i64.reinterpret_f64 (select (f64.reinterpret_i64 (i64.const 0x7ff8000000000000)) (local.get $tmp) (f64.ne (local.get $tmp) (local.get $tmp))))'
        # declare $sum, temp of result type, and locals
        decls=f'(local $tmp {t}) ' + ' '.join(f'(local {nm} {ty})' for nm,ty in self.decls)
        nparams=R.choice([4,8])
        if nparams==4:
            pstr='(param $p0 i32) (param $p1 i64) (param $p2 f64) (param $p3 f32)'
            puse=f'(local.set {self.L("i32")} (local.get $p0)) (local.set {self.L("i64")} (local.get $p1)) (local.set {self.L("f64")} (local.get $p2)) (local.set {self.L("f32")} (local.get $p3))'
        else:
            pstr='(param $p0 i32) (param $p1 i64) (param $p2 f64) (param $p3 f32) (param $p4 i32) (param $p5 i64) (param $p6 f32) (param $p7 f64)'
            puse=f'(local.set {self.L("i32")} (local.get $p0)) (local.set {self.L("i64")} (local.get $p1)) (local.set {self.L("f64")} (local.get $p2)) (local.set {self.L("f32")} (local.get $p3)) (local.set {self.L("i32")} (local.get $p4)) (local.set {self.L("i64")} (local.get $p5)) (local.set {self.L("f32")} (local.get $p6)) (local.set {self.L("f64")} (local.get $p7))'
        # checksum
        lines=[f'(local.set $sum (i64.extend_i32_u (local.get $p0)))']
        for nm,ty in self.decls:
            if ty=='i32': v=f'(i64.extend_i32_u (local.get {nm}))'
            elif ty=='i64': v=f'(local.get {nm})'
            elif ty=='f32': v=f'(i64.extend_i32_u (i32.reinterpret_f32 (select (f32.reinterpret_i32 (i32.const 0x7fc00000)) (local.get {nm}) (f32.ne (local.get {nm}) (local.get {nm})))))'
            else: v=f'(i64.reinterpret_f64 (select (f64.reinterpret_i64 (i64.const 0x7ff8000000000000)) (local.get {nm}) (f64.ne (local.get {nm}) (local.get {nm}))))'
            lines.append(f'(local.set $sum (i64.mul (i64.xor (local.get $sum) {v}) (i64.const {R.choice([31,33,131,65599])})))')
        sumlines=' '.join(lines)
        store=R.choice(['', '(i64.store offset=0 (i32.const 0) (local.get $sum))', '(i32.store offset=8 (i32.and (local.get $p0) (i32.const 0x3ff0)) (i32.wrap_i64 (local.get $sum)))'])
        return f'''  (func (export "f{idx}") {pstr} (result i64)
    (local $sum i64) {decls}
    {puse}
    (local.set $tmp {block})
    (local.set $sum {bv})
    {sumlines}
    {store}
    (local.get $sum))'''
    def module(self):
        helpers='''
  (func $h32 (param i32 i64 i64 i64 i64 i64 i64 i64 i64) (result i32)
    (local $a i64) (local $b i64) (local $c i64) (local $d i64)
    (local.set $a (i64.xor (i64.extend_i32_u (local.get 0)) (local.get 1)))
    (local.set $b (i64.add (local.get 2) (local.get 3)))
    (local.set $c (i64.mul (local.get 4) (local.get 5)))
    (local.set $d (i64.sub (local.get 6) (local.get 7)))
    (i32.xor (i32.add (local.get 0) (i32.wrap_i64 (i64.add (i64.add (local.get $a) (local.get $b)) (i64.add (local.get $c) (local.get $d))))) (i32.wrap_i64 (local.get 8))))
  (func $h64 (param i32 i64 i64 i64 i64 i64 i64 i64 i64) (result i64)
    (local $a i64) (local $b i64) (local $c i64) (local $d i64)
    (local.set $a (i64.xor (i64.extend_i32_s (local.get 0)) (local.get 1)))
    (local.set $b (i64.add (local.get 2) (local.get 3)))
    (local.set $c (i64.mul (local.get 4) (local.get 5)))
    (local.set $d (i64.sub (local.get 6) (local.get 7)))
    (i64.rotl (i64.add (i64.add (local.get $a) (local.get $b)) (i64.add (local.get $c) (i64.add (local.get $d) (local.get 8)))) (i64.and (local.get 1) (i64.const 63))))'''
        fns='\n'.join(self.make_func(i) for i in range(self.R.choice([2,3])))
        return f'''(module
  (memory (export "mem") 1 100)
  (table 4 funcref)
  {helpers}
  {fns}
)
'''
if __name__ == '__main__':
    seed=int(sys.argv[1]) if len(sys.argv)>1 else 0
    sys.stdout.write(G(seed).module())
