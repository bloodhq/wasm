"""shapes.py FOLDER FROM TO: writes modules N.wat for these seeds, for what joins.py doesn't make: many live values of all
types across nested blocks, loops that go around through br_table, one address with many offsets, addresses at the memory's
end and with garbage in the upper half before a wrap, calls and memory.grow in loops, unreachable code before joins, and
instructions that machine code leaves to the interpreter. The last export gives the globals; the memory is exported too."""
import random,sys

class Module:
    def __init__(self,seed): self.R=random.Random(seed)
    def pick(self,*x): return self.R.choice(x)
    def odds(self,p): return self.R.random()<p

    # ---- expressions of type t, d deep ----
    def local(self,t):
        have=[i for i,x in enumerate(self.T) if x==t]
        return f"(local.get {self.R.choice(have)})"
    def const(self,t):
        R=self.R
        if t[0]=='i':
            bits=int(t[1:])
            v=self.pick(0,1,-1,2,7,8,31,32,63,64,255,256,65535,65536,-32768,32767,32768,(1<<bits-1)-1,-(1<<bits-1),R.randrange(-300,300),R.randrange(-(1<<bits-1),1<<bits-1))
            return f"({t}.const {v})"
        return f"({t}.const {self.pick('0','-0','1','-1.5','0.5','1e9','-3e9','4294967295','2147483648','-2147483649','1e19','-1e19','9.3e18','inf','-inf','1e-40',R.randrange(-99,99))})"
    # Bits of a float: only one NaN, as another engine may have others.
    def bits(self,t,d):
        i='i32' if t=='f32' else 'i64'; l=self.local(t)
        return f"({i}.reinterpret_{t} {self.pick(f'({t}.abs {self.e(t,d)})',f'(select ({t}.const 7) {l} ({t}.ne {l} {l}))')})"
    # An i32 to use as an address, mostly a good one.
    def address(self,d):
        k=self.R.randrange(12)
        if self.base is not None and self.odds(.55): return f"(local.get {self.base})"
        if k<8: return f"(i32.and {self.e('i32',d)} (i32.const {self.pick(255,1020,4095,65528)}))"
        if k==8: return f"(i32.wrap_i64 (i64.and {self.e('i64',d)} (i64.const {self.pick('0xfffff000000003ff','-4294967041','1023')})))"
        if k==9: return f"(i32.add (i32.and {self.e('i32',d)} (i32.const 511)) (i32.const {self.pick(0,8,100,2000)}))"
        if k==10: return f"(i32.add (i32.and {self.e('i32',d)} (i32.const 511)) (i32.and {self.e('i32',d)} (i32.const 1023)))"
        # The last bytes, which not every access may have.
        return f"(i32.sub (i32.shl (memory.size) (i32.const 16)) (i32.const {self.pick(1,2,4,7,8,8,8,16,16,16,64)}))" if self.odds(.3) else f"(i32.and {self.e('i32',d)} (i32.const 1023))"
    def offset(self):
        if self.odds(.004): return self.pick(65535,65536,0x7ffffff0,0x7ffffffe,0x80000000,0xffffffff,0xfffffff8)
        return self.pick(0,0,1,4,8,12,16,24,40,120,255,256,1000,self.R.randrange(2000))
    def load(self,t,d):
        op={'i32':['load']*4+['load8_u','load8_s','load16_u','load16_s'],'i64':['load']*4+['load8_u','load8_s','load16_u','load16_s','load32_u','load32_s'],'f32':[''],'f64':['']}[t]
        at=f"offset={self.offset()} {self.address(d)}"
        # Any bits may be loaded, so NaNs go.
        if t=='f32': return f"(f32.min (f32.const 1e30) (f32.abs (f32.reinterpret_i32 (i32.and (i32.load {at}) (i32.const -8388609)))))" if self.odds(.7) else f"(f32.convert_i32_s (i32.load {at}))"
        if t=='f64': return f"(f64.reinterpret_i64 (i64.and (i64.load {at}) (i64.const -4503599627370497)))"
        x=f"({t}.{self.R.choice(op)} {at})"
        return x
    def cond(self,d):
        t=self.pick('i32','i32','i64','f32','f64')
        if self.odds(.2): return self.e('i32',d)
        if self.odds(.15): return (lambda i:f"({i}.eqz {self.e(i,d)})")(self.pick('i32','i64'))
        if t[0]=='i': op=self.pick('eq','ne','lt_s','lt_u','gt_s','gt_u','le_s','le_u','ge_s','ge_u')
        else: op=self.pick('eq','ne','lt','gt','le','ge')
        return f"({t}.{op} {self.e(t,d)} {self.e(t,d) if self.odds(.6) else self.const(t)})"
    def e(self,t,d):
        R=self.R
        if d<=0 or self.odds(.25): return self.local(t) if self.odds(.82) else self.const(t)
        k=R.randrange(15); s=lambda u:self.e(u,d-1)
        if k==0: return f"(select {s(t)} {s(t)} {self.cond(d-1)})"
        if k==1: return self.load(t,d-1)
        if k==2: return f"(global.get ${t})"
        if k==3 and self.calls and self.odds(.4):
            f=self.R.choice(self.helpers); a=' '.join(self.e(p,min(d-1,1)) for p in f[1])
            if f[2]==[t]:
                if self.odds(.3) : return f"(call_indirect (type ${f[0]}) {a} (i32.const {f[3]}))"
                return f"(call ${f[0]} {a})"
        if k==4: return f"(if (result {t}) {self.cond(d-1)} (then {s(t)}) (else {s(t)}))"
        if k==5: return f"(block (result {t}) (br_if 0 {s(t)} {self.cond(d-1)}) (drop) {s(t)})"
        if t=='i32':
            if k==6: return f"(i32.wrap_i64 {s('i64')})"
            if k==7: return self.cond(d-1)
            if k==8: return self.bits('f32',d-1)
            if k==9: return f"(i32.{self.pick('clz','ctz','popcnt','eqz','extend8_s','extend16_s')} {s(t)})"
            if k==10:
                y=self.const(t) if self.odds(.5) else f"(i32.or {s(t)} (i32.const 1))"
                op=self.pick('div_s','div_u','rem_s','rem_u')
                return f"(i32.{op} (i32.shr_u {s(t)} (i32.const 1)) {y if '0)' != y[-2:] or y[-3:-2].isdigit() else '(i32.const 10)'})"
            if k==11: return (lambda f:f"(i32.trunc_sat_{f}_{self.pick('s','u')} {s(f)})")(self.pick('f32','f64'))
            if k==12 and self.odds(.3): return self.pick('(memory.size)','(memory.grow (i32.const 0))','(table.size $t)',f"(ref.is_null (table.get $t (i32.and {s(t)} (i32.const 7))))",f"(i32x4.extract_lane 2 (i32x4.add (i64x2.splat {s('i64')}) (i32x4.splat {s(t)})))")
            return f"(i32.{self.pick('add','add','sub','mul','xor','and','or','shl','shr_s','shr_u','rotl','rotr')} {s(t)} {s(t) if self.odds(.6) else self.const(t)})"
        if t=='i64':
            if k in(6,7): return f"(i64.extend_i32_{self.pick('u','s')} {s('i32')})"
            if k==8: return self.bits('f64',d-1)
            if k==9: return f"(i64.{self.pick('clz','ctz','popcnt','extend8_s','extend16_s','extend32_s')} {s(t)})"
            if k==10: return f"(i64.{self.pick('div_s','div_u','rem_s','rem_u')} (i64.shr_u {s(t)} (i64.const 1)) (i64.or {s(t)} (i64.const 1)))"
            if k==11: return (lambda f:f"(i64.trunc_sat_{f}_{self.pick('s','u')} {s(f)})")(self.pick('f32','f64'))
            return f"(i64.{self.pick('add','add','sub','mul','xor','and','or','shl','shr_s','shr_u','rotl','rotr')} {s(t)} {s(t) if self.odds(.6) else self.const(t)})"
        if k in(6,7): return (lambda i:f"({t}.convert_{i}_{self.pick('s','u')} {s(i)})")(self.pick('i32','i64'))
        if k==8:
            if t=='f64': return f"(f64.reinterpret_i64 (i64.and {s('i64')} (i64.const -4503599627370497)))"
            return f"(f32.reinterpret_i32 (i32.and {s('i32')} (i32.const -8388609)))"
        if k==9: return f"({t}.{self.pick('ceil','floor','trunc','nearest','sqrt','neg','abs')} {s(t)})"
        if k==10: return f"(f64.promote_f32 {s('f32')})" if t=='f64' else f"(f32.demote_f64 {s('f64')})"
        if k==11: return f"({t}.copysign {s(t)} ({t}.convert_i32_s {s('i32')}))"
        return f"({t}.{self.pick('add','sub','mul','div','min','max')} {s(t)} {s(t)})"

    # ---- statements ----
    # `labels` has, the innermost first: 0 for a block, or the local that counts a loop's rounds.
    def around(self,labels,i):
        n=labels[i]
        return f"(i32.lt_u (local.tee {n} (i32.add (local.get {n}) (i32.const 1))) (i32.const {self.R.randrange(2,6)}))"
    def set(self,t=None):
        t=t or self.pick(*self.kinds)
        have=[i for i,x in enumerate(self.T) if x==t and i!=self.base]
        if not have: return ''
        return f"(local.set {self.R.choice(have)} {self.e(t,self.R.randrange(1,4))})"
    def store(self):
        t=self.pick('i32','i32','i64','f32','f64')
        if t[0]=='f':
            l=self.local(t); v=self.pick(f"({t}.abs {self.e(t,1)})",f"(select ({t}.const 7) {l} ({t}.ne {l} {l}))"); op='store'
        else: v=self.e(t,1) if self.odds(.8) else self.const(t); op=self.pick('store','store','store8','store16',*(['store32'] if t=='i64' else []))
        return f"({t}.{op} offset={self.offset()} {self.address(1)} {v})"
    def step(self):
        k=self.R.randrange(12)
        if k<3: return f"(drop (memory.grow (i32.const {self.pick(0,0,1)})))"
        if k==3: return f"(table.set $t (i32.const {self.R.randrange(8,16)}) (table.get $t (i32.and {self.e('i32',1)} (i32.const 7))))"
        if k==4: return f"(memory.fill (i32.and {self.e('i32',1)} (i32.const 4095)) {self.e('i32',1)} (i32.and {self.e('i32',1)} (i32.const {self.pick(31,31,255,8191)})))"
        if k==5: return f"(memory.copy (i32.and {self.e('i32',1)} (i32.const 1023)) (i32.and {self.e('i32',1)} (i32.const 1023)) (i32.and {self.e('i32',1)} (i32.const {self.pick(31,31,255,8191)})))"
        if k==6: return f"(memory.init $d (i32.and {self.e('i32',1)} (i32.const 1023)) (i32.const 2) (i32.const 9))"
        if k==7: return f"(v128.store offset={self.R.randrange(99)} (i32.and {self.e('i32',1)} (i32.const 1023)) (i64x2.splat {self.e('i64',1)}))"
        if k==8: return f"(local.set {self.L('i64')} (i64x2.extract_lane 1 (i64x2.add (i64x2.splat {self.e('i64',1)}) (i64x2.splat {self.e('i64',1)}))))"
        if k==9: return "(drop (table.grow $u (ref.null func) (i32.const 1)))"
        if k==10: return f"(local.set {self.L('i32')} (memory.grow (i32.const 0)))"
        return f"(local.set {self.L('i32')} (i32.popcnt {self.e('i32',1)}))"
    def L(self,t): return self.R.choice([i for i,x in enumerate(self.T) if x==t and i!=self.base])
    def many(self):
        f=self.R.choice([h for h in self.helpers if len(h[2])>1]); a=' '.join(self.e(p,1) for p in f[1])
        return f"(call ${f[0]} {a}) "+' '.join(f"(local.set {self.L(t)})" for t in reversed(f[2]))
    def s(self,d,labels):
        R=self.R; k=R.randrange(30); depth=sum(x!=0 for x in labels); n=self.counters+depth
        if k<4 and d: return f"(if {self.cond(1)} (then {self.b(d-1,[0]+labels)}){f' (else {self.b(d-1,[0]+labels)})' if self.odds(.7) else ''})"
        if k==4 and d: return f"(block {self.b(d-1,[0]+labels)})"
        if k==5 and d:
            out=[i+3 for i,x in enumerate(labels) if x==0]
            return f"(block (block (block (br_table 0 1 2 {R.choice([0,1,2]+out)} (i32.and {self.e('i32',1)} (i32.const {self.pick(3,7,-1)})))) {self.b(d-1,[0,0]+labels)}) {self.b(d-1,[0]+labels)})"
        if k in(6,7,8,9) and d and depth<3:
            inner=[n]+labels; body=self.b(d-1,inner); start=f"(local.set {n} (i32.const 0)) "
            how=R.randrange(4)
            if how==0: return start+f"(block (loop {self.b(d-1,[n,0]+labels)} (br_table 1 0 {self.around(inner,0)})))"
            if how==1: return start+f"(block (loop {self.b(d-1,[n,0]+labels)} (br_if 1 (i32.eqz {self.around(inner,0)})) {self.b(d-1,[n,0]+labels)} (br 0)))"
            if how==2:
                # The loop gives a value, and may be left early with another.
                t=self.pick('i32','i64','f64','f32')
                return start+f"(local.set {self.L(t)} (block (result {t}) (loop (result {t}) (drop (br_if 1 {self.e(t,1)} {self.cond(1)})) {self.set()} {self.store()} {self.set()} (br_if 0 {self.around(inner,0)}) {self.e(t,1)})))"
            return start+f"(loop {body} (br_if 0 {self.around(inner,0)}))"
        if k==10 and labels:
            i=R.randrange(len(labels))
            return f"(br_if {i} {self.cond(1) if labels[i]==0 else self.around(labels,i)})"
        if k==11 and d:
            # Code that never runs before a join.
            return f"(block (br_if 0 {self.cond(1)}) {self.b(0,[0]+labels)} (br_if 0 (i32.or {self.e('i32',1)} (i32.const 1))) (unreachable))"
        if k==12 and d:
            # One path has values in registers, the other comes back from the interpreter or from a call.
            two=[' '.join(self.set() for _ in range(R.randrange(1,5))),' '.join([self.set() if self.odds(.4) else '',self.pick(self.step(),self.step(),self.many() if self.calls else self.step())])]
            R.shuffle(two); return f"(if {self.cond(1)} (then {two[0]}) (else {two[1]})) {self.set()}"
        if k in(13,14): return self.store()
        if k==15: return self.step() if self.odds(.6) else self.set()
        if k==16 and self.calls: return self.many()
        if k==17: t=self.pick('i32','i64','f32','f64'); return f"(global.set ${t} {self.e(t,1)})"
        if k==18:
            # The same address with several offsets.
            b=self.L('i32'); was=self.base; self.base=b
            x=f"(local.set {b} {self.pick(f'(i32.and {self.e(chr(105)+str(32),1)} (i32.const 1023))',f'(i32.wrap_i64 (i64.and {self.e(chr(105)+str(64),1)} (i64.const 0xffffffff000003ff)))')}) "+' '.join(self.pick(self.store,self.set,self.set)() for _ in range(R.randrange(2,6)))
            self.base=was; return x
        if k==19 and self.odds(.1): return f"(if {self.cond(1)} (then (return {self.result()})))"
        if k==20:
            # A value both as a number and as bits.
            f,i=self.pick(('f64','i64'),('f32','i32')); x,y=self.L(f),self.L(i); keep='-4503599627370497' if f=='f64' else '-8388609'
            a=f"(local.set {x} ({f}.reinterpret_{i} ({i}.and {self.e(i,1)} ({i}.const {keep}))))"; b=f"(local.set {y} ({i}.add (local.get {y}) {self.bits(f,0)}))"
            return a+' '+b if self.odds(.5) else b+' '+a
        if k==23 and d:
            f,i=self.pick(('f64','i64'),('f32','i32')); x,y=self.L(f),self.L(i); keep='-4503599627370497' if f=='f64' else '-8388609'
            two=[f"{self.set()} (local.set {x} ({f}.convert_{i}_s {self.e(i,1)})) (local.set {y} ({i}.xor (local.get {y}) ({i}.reinterpret_{f} (local.get {x}))))",f"{self.set()} (local.set {x} ({f}.reinterpret_{i} ({i}.and {self.e(i,1)} ({i}.const {keep}))))"]
            R.shuffle(two); return f"(if {self.cond(1)} (then {two[0]}) (else {two[1]})) (local.set {y} ({i}.add (local.get {y}) ({i}.reinterpret_{f} (local.get {x})))) (local.set {self.L(f)} ({f}.min (local.get {x}) {self.e(f,1)}))"
        if k in(21,22):
            t=self.pick('f32','f64'); x=self.L(t)
            return f"(local.set {x} ({t}.load offset={self.offset()} {self.address(1)})) (local.set {x} (select ({t}.const 1) (local.get {x}) ({t}.ne (local.get {x}) (local.get {x}))))"
        return self.set()
    def b(self,d,labels): return ' '.join(self.s(d,labels) for _ in range(self.R.randrange(1,5)))
    def result(self): return self.e('i64',1)
    def function(self,k):
        R=self.R; n=self.pick(1,1,2,3,5) ; self.base=None
        params=[self.pick('i32','i64','f32','f64') for _ in range(R.randrange(0,6))]
        few=[t for t in('i32','i64','f32','f64') for _ in range(2)]
        self.T=params+few+[self.pick('i32','i32','i64','f64','f64','f32') for _ in range(R.choice([0,3,8,14,24]))]
        if self.odds(.04): self.T+=['i64']*R.choice([70,1100])
        self.kinds=['i32','i32','i64','f64','f32']; self.calls=self.odds(.6); self.counters=len(self.T)
        body=' '.join(self.s(3,[]) for _ in range(R.randrange(3,8)))
        # Most of the fuel (FUEL in wasm/exec.blood) goes first, so that it ends somewhere in the function. Branches forward
        # use some only in long ones.
        if self.odds(.3):
            c=self.counters
            if self.odds(.5): body+=' '+' '.join(self.s(3,[]) for _ in range(12))
            body=f"(local.set {c} (i32.const {200000-R.randrange(1,120)})) (loop (br_if 0 (local.tee {c} (i32.sub (local.get {c}) (i32.const 1))))) "+body
        mix=' '.join(f"(local.set {self.counters+4} (i64.add (i64.mul (local.get {self.counters+4}) (i64.const 31)) {self.whole(i,t)}))" for i,t in enumerate(self.T[:60]))
        return f"(func (export \"f{k}\") (param {' '.join(params)}) (result i64) (local {' '.join(self.T[len(params):])} i32 i32 i32 i32 i64)\n  {body}\n  {mix} (local.get {self.counters+4}))"
    def whole(self,i,t):
        g=f"(local.get {i})"
        if t=='i32': return f"(i64.extend_i32_u {g})"
        if t=='i64': return g
        if t=='f32': return f"(i64.extend_i32_u (i32.reinterpret_f32 (select (f32.const 7) {g} (f32.ne {g} {g}))))"
        return f"(i64.reinterpret_f64 (select (f64.const 7) {g} (f64.ne {g} {g})))"
    def text(self):
        R=self.R; self.helpers=[]; out=[]
        shapes=[(['i32','i32','i64','f64'],['i32']),(['i64','f32','i32'],['i64']),(['f64','f64'],['f64']),(['f32','i32'],['f32']),(['i32']*6,['i32','i64','f64']),(['i64','i32','i64','i32','i64'],['f64','i32']),([],['i32'])]
        for n,(p,r) in enumerate(shapes): self.helpers.append((f"h{n}",p,r,n))
        for name,p,r,_ in self.helpers:
            self.T=p+['i32','i64','f32','f64']; self.base=None; self.calls=False; self.kinds=['i32','i64','f64','f32']; self.counters=len(self.T)
            body=' '.join(self.s(1,[0]*0) for _ in range(R.randrange(0,4))).replace('(return','(drop')
            out.append(f"(func ${name} (type ${name}) (local i32 i64 f32 f64 i32 i32 i32 i32) {body} {' '.join(self.e(t,2) for t in r)})")
        # One that calls itself.
        out.append("(func $h7 (type $h7) (if (result i32) (i32.gt_s (local.get 0) (i32.const 0)) (then (i32.add (local.get 0) (call $h7 (i32.sub (i32.and (local.get 0) (i32.const 31)) (i32.const 1)) (f64.add (local.get 1) (f64.const 1)) (local.get 0) (local.get 3) (local.get 2)))) (else (i32.xor (i32.trunc_sat_f64_s (local.get 1)) (i32.sub (local.get 3) (local.get 4))))))")
        self.helpers.append(('h7',['i32','f64','i32','i32','i32'],['i32'],7))
        types=' '.join(f"(type ${n} (func (param {' '.join(p)}) (result {' '.join(r)})))" for n,p,r,_ in self.helpers)
        out+= [self.function(k) for k in range(6)]
        glob=' '.join(f"(global ${t} (mut {t}) ({t}.const {n}))" for t,n in(('i32',5),('i64',77),('f32',2.5),('f64',-3.25)))
        last="(func (export \"globals\") (result i64) (i64.add (i64.xor (global.get $i64) (i64.extend_i32_u (global.get $i32))) (i64.add (i64.reinterpret_f64 (select (f64.const 7) (global.get $f64) (f64.ne (global.get $f64) (global.get $f64)))) (i64.extend_i32_u (i32.reinterpret_f32 (select (f32.const 7) (global.get $f32) (f32.ne (global.get $f32) (global.get $f32))))))))"
        return f"(module {types} (memory (export \"memory\") {self.pick(1,1,2)} 40) (table $t 16 funcref) (table $u 1 50 funcref) (elem (table $t) (i32.const 0) func {' '.join('$'+h[0] for h in self.helpers)}) (data $d \"some bytes to copy\") {glob}\n"+'\n'.join(out)+f"\n{last})"

if __name__=='__main__':
    folder,a,b=sys.argv[1],int(sys.argv[2]),int(sys.argv[3])
    for n in range(a,b): open(f"{folder}/{n}.wat",'w').write(Module(n).text())
