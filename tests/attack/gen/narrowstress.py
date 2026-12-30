"""Stress narrow-slot assumptions: i32 addresses produced by i32.wrap_i64/select/calls/reloads
across calls, loops, branches and slot reuse; used directly as memory addresses. Low 32 bits are
always a valid address in a 1-page memory, so any dirty top half causes a trap, crash or wrong read/write."""
import random, sys

class G:
    def __init__(self, seed):
        self.R=random.Random(seed)
        r=self.R
        self.D=[]
        for i in range(12):
            high=r.choice([0xdeadbeef,0xffffffff,0x00000001,0x7fff0000,0x80000000,0x12345678,0xffff0000,r.randrange(1,0xffffffff)])
            low=r.randrange(0,0x3000)
            self.D.append(((high<<32)|low) & 0xffffffffffffffff)
        # low addresses valid aligned-ish
        self.low=[r.randrange(0,0x3000) for _ in range(16)]
        self.decls=[]
        self.dn=[f'$d{i}' for i in range(12)]
        for i,n in enumerate(self.dn): self.decls.append((n,'i64'))
        self.an=[f'$a{i}' for i in range(16)]
        for i,n in enumerate(self.an): self.decls.append((n,'i32'))
        self.fn=[f'$f{i}' for i in range(4)]
        for n in self.fn: self.decls.append((n,'f64'))
        self.cn=[f'$c{i}' for i in range(4)]
        for n in self.cn: self.decls.append((n,'i32'))
        self.lbl=0
    def newl(self,p):
        self.lbl+=1; return f'${p}{self.lbl}'
    def cond(self):
        r=self.R
        return r.choice([
            f'(i32.lt_u (i32.and (local.get $p0) (i32.const 7)) (i32.const {r.randrange(1,7)}))',
            f'(i64.ne (local.get {r.choice(self.dn)}) (i64.const 0))',
            f'(f64.lt (local.get {r.choice(self.fn)}) (f64.const 0))',
            f'(i32.ne (local.get {r.choice(self.an)}) (i32.const 0))',
        ])
    def producer(self, idx, d=1):
        r=self.R
        k=r.randrange(10)
        low=self.low[idx]
        if k==0:
            return f'(i32.wrap_i64 (i64.const 0x{((r.choice([0xdeadbeef,0x1,0xffffffff,0x12345678]))<<32 | low):x}))'
        if k==1:
            return f'(i32.wrap_i64 (local.get {r.choice(self.dn)}))' if False else f'(i32.wrap_i64 (i64.const 0x{((r.randrange(1,0xffffffff))<<32 | low):x}))'
        if k==2:
            return f'(select (i32.wrap_i64 (i64.const 0x{((r.randrange(1,0xffffffff))<<32 | low):x})) (i32.const {low}) {self.cond()})'
        if k==3:
            return f'(call $ret_dirty (i64.const 0x{((r.randrange(1,0xffffffff))<<32 | low):x}))'
        if k==4:
            lb=self.newl('B')
            return f'(block {lb} (result i32) (if {self.cond()} (then (br {lb} (i32.wrap_i64 (i64.const 0x{((r.randrange(1,0xffffffff))<<32 | low):x}))))) (i32.const {low}))'
        if k==5:
            return f'(i32.add (i32.const {low}) (i32.mul (i32.wrap_i64 (i64.const 0x{((r.randrange(1,0xffffffff))<<32 | 0):x})) (i32.const 0)))'
        if k==6:
            return f'(i32.and (i32.wrap_i64 (i64.const 0x{((r.randrange(1,0xffffffff))<<32 | 0xfff):x})) (i32.const {low}))'
        if k==7:
            return f'(i32.or (i32.wrap_i64 (i64.const 0x{((r.randrange(1,0xffffffff))<<32 | low):x})) (i32.const 0))'
        if k==8:
            return f'(call $ret_arg (i32.wrap_i64 (i64.const 0x{((r.randrange(1,0xffffffff))<<32 | low):x})))'
        return f'(i32.const {low})'
    def set_locals(self):
        r=self.R; out=[]
        for i,dn in enumerate(self.dn):
            out.append(f'(local.set {dn} (i64.const 0x{self.D[i]:x}))')
        for i,an in enumerate(self.an):
            # assign i32 value that semantically is self.low[i]; using producers sometimes
            if r.random()<0.7:
                out.append(f'(local.set {an} {self.producer(i)})')
            else:
                out.append(f'(local.set {an} (i32.const {self.low[i]}))')
        for n in self.fn:
            out.append(f'(local.set {n} (f64.const 1.5))')
        for n in self.cn:
            out.append(f'(local.set {n} (i32.const 0))')
        return ' '.join(out)
    def call_clob(self):
        r=self.R
        args=' '.join(f'(local.get {r.choice(self.dn)})' for _ in range(8))
        return f'(drop (call $clob {args}))'
    def use_addrs(self, names):
        # Load/store through addresses, combine into i64 checksum local $s
        r=self.R; out=[]
        for an in names:
            i=int(an[2:])
            # read at addr; should be in bounds semantically
            out.append(f'(local.set $s (i64.add (local.get $s) (i64.extend_i32_u (i32.load (local.get {an})))))')
            # write to addr+4 (keep < 0x4000)
            if self.low[i] < 0x3ff0:
                out.append(f'(i32.store offset=4 (local.get {an}) (i32.const {r.randrange(-1000,1000)}))')
                out.append(f'(local.set $s (i64.xor (local.get $s) (i64.extend_i32_s (i32.load offset=4 (local.get {an})))))')
        return ' '.join(out)
    def func(self, idx):
        r=self.R
        # phase 1: set all locals, clobber call to spill, use all i64 dirty values (ending some lifetimes)
        p1=[]
        p1.append(self.set_locals())
        p1.append(self.call_clob())
        # use d0..d7 sum to memory early; they die if not used later
        # build sequential sum expressions individually
        es=[]
        for i in range(8):
            es.append(f'(local.set $s (i64.xor (local.get $s) (local.get {self.dn[i]})))')
        p1.extend(es)
        # branchy loop updating some i32 addresses (different producers), across call
        ln=self.newl('L'); ctr=self.cn[0]
        loop_body=[f'(local.set {ctr} (i32.add (local.get {ctr}) (i32.const 1)))']
        # recompute a few address locals inside loop
        for k in r.sample(range(16), k=r.randrange(2,7)):
            loop_body.insert(0, f'(local.set {self.an[k]} {self.producer(k)})')
        loop_body.append(self.call_clob())
        if r.random()<0.7:
            # join/branch inside loop
            b=self.newl('B')
            loop_body.insert(1, f'(block {b} {self.call_clob()} (br_if {b} {self.cond()}) (local.set {self.an[0]} {self.producer(0)}))')
        # use some addresses inside loop
        loop_body.append(self.use_addrs(r.sample(self.an, k=r.randrange(1,4))))
        loop_body.append(f'(br_if {ln} (i32.lt_u (local.get {ctr}) (i32.const {r.randrange(2,5)})))')
        p1.append(f'(local.set {ctr} (i32.const 0)) (loop {ln} {" ".join(loop_body)})')
        # phase 2: i64 locals dead now; create new i32 values (slot reuse) then call then use addresses
        p2=[]
        for k in range(16):
            p2.append(f'(local.set {self.an[k]} {self.producer(k)})')
        p2.append(self.call_clob())
        # branch join assigning addresses
        b=self.newl('B')
        p2.append(f'(block {b} {self.call_clob()} (br_if {b} {self.cond()}) {self.call_clob()})')
        p2.append(self.use_addrs(self.an))
        # phase 3: loop with br out carrying many live i32 and i64 values
        b2=self.newl('B'); ln2=self.newl('L'); ctr2=self.cn[1]
        # recompute some addresses and call inside loop; branch out conditionally
        p3=[]
        p3.append(f'(local.set {ctr2} (i32.const 0))')
        inn=[f'(local.set {ctr2} (i32.add (local.get {ctr2}) (i32.const 1)))']
        inn.append(self.call_clob())
        for k in r.sample(range(16), k=3):
            inn.append(f'(local.set {self.an[k]} {self.producer(k)})')
        inn.append(f'(if {self.cond()} (then (br {b2})))')
        inn.append(self.use_addrs(r.sample(self.an,k=2)))
        inn.append(f'(br_if {ln2} (i32.lt_u (local.get {ctr2}) (i32.const 4)))')
        p3.append(f'(block {b2} (loop {ln2} {" ".join(inn)}))')
        p3.append(self.use_addrs(self.an))
        # final checksum of all locals + store to memory; return i64
        lines=[f'(local.set $s (i64.xor (local.get $s) (i64.extend_i32_u (local.get $p0))))']
        for nm,ty in self.decls:
            if ty=='i64': v=f'(local.get {nm})'
            elif ty=='i32': v=f'(i64.extend_i32_u (local.get {nm}))'
            else: v=f'(i64.reinterpret_f64 (local.get {nm}))'
            lines.append(f'(local.set $s (i64.mul (i64.xor (local.get $s) {v}) (i64.const {r.choice([31,33,131])})))')
        final=' '.join(lines)
        body=' '.join(p1+p2+p3+[final,'(i64.store offset=64 (i32.const 0) (local.get $s))','(local.get $s)'])
        decls=' '.join(f'(local {n} {t})' for n,t in self.decls)
        return f'(func (export "f{idx}") (param $p0 i32) (result i64) (local $s i64) {decls} {body})'
    def module(self):
        r=self.R
        helpers='''
  (func $clob (param i64 i64 i64 i64 i64 i64 i64 i64) (result i64)
    (local $x i64) (local $y i64)
    (local.set $x (i64.xor (local.get 0) (i64.rotl (local.get 1) (i64.const 7))))
    (local.set $y (i64.add (i64.mul (local.get 2) (i64.const 3)) (i64.sub (local.get 3) (local.get 4))))
    (i64.add (i64.xor (local.get $x) (local.get $y)) (i64.xor (local.get 5) (i64.add (local.get 6) (local.get 7)))))
  (func $ret_dirty (param $a i64) (result i32) (i32.wrap_i64 (local.get $a)))
  (func $ret_arg (param $a i32) (result i32)
    (local $x i32) (local $y i32) (local $z i32)
    (local.set $x (i32.wrap_i64 (i64.const 0xdeadbeef00001234)))
    (local.set $y (i32.add (local.get $a) (i32.const 0)))
    (local.set $z (i32.xor (local.get $x) (local.get $y)))
    (i32.add (i32.and (local.get $z) (i32.const 0)) (local.get $a)))'''
        fns='\n  '.join(self.func(i) for i in range(r.choice([1,2,3])))
        return f'(module (memory (export "mem") 1 100) {helpers}\n  {fns}\n)\n'

if __name__=='__main__':
    sys.stdout.write(G(int(sys.argv[1]) if len(sys.argv)>1 else 0).module())
