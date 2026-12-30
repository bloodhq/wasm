"""A module whose loads and stores are near each other and near the ends of the memory, from a seed: text for wasm-tools.
memory.py SEED pages: the memory has pages of 1 byte, and any number of them."""
import random,sys
R=random.Random(int(sys.argv[1]))
PAGES=len(sys.argv)>2
S=R.choice([R.randrange(1,20),R.randrange(1,5000),65536+R.randrange(-9,10),R.randrange(1,300000)]) if PAGES else 65536
LOADS=[('i32.load',4),('i64.load',8),('i32.load8_u',1),('i32.load8_s',1),('i32.load16_u',2),('i64.load32_s',4),('f64.load',8),('f32.load',4)]
STORES=[('i32.store',4,'i32'),('i64.store',8,'i64'),('i32.store8',1,'i32'),('i32.store16',2,'i32'),('f64.store',8,'f64')]
near=lambda: R.choice([0,0,4,8,16,24,R.randrange(64),R.randrange(1100),R.randrange(5000)])
if PAGES:
    far=near
    near=lambda: far()%(S//8+1)
def start():
    k=R.randrange(10)
    if k<4: return R.randrange(0,S if PAGES else 60000,1 if PAGES else 4)
    if k<7: return S-near()-R.randrange(12)
    if k<9: return -near()-R.randrange(3)
    return near()
def address(b):
    k=R.randrange(8); a=f"(local.get {b})"
    if k<5: return f"(i32.add {a} (i32.const {near()}))"
    if k==5: return f"(i32.add {a} (i32.const {-near()}))"
    return a
offset=lambda: '' if R.random()<.6 else f" offset={near()}"
def value(t):
    x='(local.get 4)' if t=='i64' or R.random()<.5 else f"(i64.const {R.randrange(-9,99)})"
    return x if t=='i64' else f"(i32.wrap_i64 {x})" if t=='i32' else f"(f64.reinterpret_i64 {x})"
def access(b):
    if R.random()<.35:
        op,_,t=R.choice(STORES); return f"({op}{offset()} {address(b)} {value(t)})"
    op,_=R.choice(LOADS); x=f"({op}{offset()} {address(b)})"
    x={'i32':f"(i64.extend_i32_u {x})",'f64':f"(i64.reinterpret_f64 {x})",'f32':f"(i64.extend_i32_u (i32.reinterpret_f32 {x}))"}.get(op[:3],x)
    return f"(local.set 4 (i64.add (i64.mul (local.get 4) (i64.const 31)) {x}))"
def body(d):
    out=[]
    for _ in range(R.randrange(3,9)):
        k=R.randrange(18); b=R.randrange(3)
        if d and k==0: out.append(f"(if (i32.and (i32.wrap_i64 (local.get 4)) (i32.const 1)) (then {body(d-1)}) (else {body(d-1)}))")
        elif d and k==1: out.append(f"(local.set {4+d} (i32.const 0)) (loop {body(d-1)} (local.set {b} (i32.add (local.get {b}) (i32.const {R.choice([-8,4,8,800])}))) (br_if 0 (i32.lt_u (local.tee {4+d} (i32.add (local.get {4+d}) (i32.const 1))) (i32.const {R.randrange(2,9)}))))")
        elif k==2: out.append(f"(local.set {b} (i32.add (local.get {R.randrange(3)}) (i32.const {R.choice([-16,-1,1,12,4096])})))")
        elif k==4: out.append(f"(local.set {b} (local.get {R.randrange(3)}))")
        # A call's arguments and result are where the caller had other values.
        elif k==5: out.append(f"(local.set {R.choice([b,3])} (call $h (local.get {b}) {address(R.randrange(3))} (i32.const {near()})))")
        elif d and k==6: out.append(f"(block {body(d-1)} (br_if 0 (i32.and (i32.wrap_i64 (local.get 4)) (i32.const 2))) {body(d-1)})")
        # The address is overwritten by what it loads.
        elif k==3: out.append(f"(local.set {b} (i32.load{R.choice(['8_u','16_u'])}{offset()} (local.get {b})))")
        else: out.append(access(b))
    return ' '.join(out)
n=8
fs=' '.join(f"(func $g{i} (param i32 i32 i32 i32) (result i64) (local i64 i32 i32) {body(2)} (local.get 4))" for i in range(n))
es=' '.join(f'(func (export "f{i}") (result i64) (call $g{i} {" ".join(f"(i32.const {start()})" for _ in range(3))} (i32.const 0)))' for i in range(n))
data=''.join('\\%02x'%R.randrange(256) for _ in range(256))
h='(func $h (param i32 i32 i32) (result i32) (local i32) (local.set 3 (i32.add (local.get 0) (local.get 2))) (if (result i32) (i32.and (local.get 1) (i32.const 4)) (then (local.get 3)) (else (i32.sub (local.get 0) (local.get 2)))))'
if PAGES: print(f'(module (memory (export "m") {S} (pagesize 1)) (data (i32.const 0) "{data[:3*min(S,256)]}") {h} {fs} {es})')
else: print(f'(module (memory (export "m") 1) (data (i32.const 0) "{data}") (data (i32.const 65280) "{data}") {h} {fs} {es})')
