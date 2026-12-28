"""A module with branches, joins, tables of jumps, loops and calls, from a seed: text for wasm-tools."""
import random,sys
R=random.Random(int(sys.argv[1])); T=['i32']*7+['i64']*4+['f64']*3; N=len(T)
L=lambda t:R.choice([i for i in range(N) if T[i]==t])
def e(t,d=2):
    k=R.randrange(6)
    if d==0 or k==0: return f"(local.get {L(t)})" if R.random()<.8 else f"({t}.const {R.randrange(-9,99)})"
    if t=='i32':
        if k==1: return f"(i32.wrap_i64 {e('i64',d-1)})"
        if k==2: return f"(i32.load offset={R.randrange(0,64,4)} (i32.and {e('i32',d-1)} (i32.const 1023)))"
        if k==3: return f"(i64.lt_s {e('i64',d-1)} {e('i64',d-1)})"
        return f"(i32.{R.choice(['add','sub','mul','xor','and','rotl'])} {e(t,d-1)} {e(t,d-1)})"
    if t=='i64':
        if k==1: return f"(i64.extend_i32_s {e('i32',d-1)})"
        if k==2: return f"(i64.load offset={R.randrange(0,64,8)} (i32.and {e('i32',d-1)} (i32.const 1023)))"
        if k==3: return f"(i64.reinterpret_f64 {e('f64',0)})"
        return f"(i64.{R.choice(['add','sub','mul','xor','or'])} {e(t,d-1)} {e(t,d-1)})"
    if k<3: return f"(f64.convert_i32_s {e('i32',d-1)})"
    return f"(f64.{R.choice(['add','sub','min'])} {e(t,d-1)} {e(t,d-1)})"
def s(d,labels):
    k=R.randrange(13)
    if d and k==0: return f"(if {e('i32',1)} (then {b(d-1,labels+1)}) (else {b(d-1,labels+1)}))"
    if d and k==1: return f"(block {b(d-1,labels+1)})"
    if d and k==2: return f"(block (block (block (br_table 0 1 2 1 (i32.and {e('i32',1)} (i32.const 3)))) {b(d-1,labels+2)}) {b(d-1,labels+1)})"
    if d and k==7:
        # Up to 4 turns, however it goes back to the start. Each depth has its own counter.
        c=N+d
        return f"(local.set {c} (i32.const 0)) (block (loop (local.set {c} (i32.add (local.get {c}) (i32.const 1))) (br_if 1 (i32.gt_u (local.get {c}) (i32.const 4))) {b(d-1,labels+2)} (br_if 0 {e('i32',1)})))"
    if k==3 and labels: return f"(br_if {R.randrange(labels)} {e('i32',1)})"
    if k==4: return f"(i32.store offset={R.randrange(0,64,4)} (i32.and {e('i32',1)} (i32.const 1023)) {e('i32',1)})"
    if k==5: return f"(local.set {L('i32')} (call $g {e('i32',1)} {e('i32',1)} {e('i64',1)} {e('f64',1)}))"
    if k==6: return f"(local.set {L('i64')} (i64.div_s {e('i64',1)} (i64.or {e('i64',1)} (i64.const 1))))"
    t=R.choice(['i32','i32','i64','f64']); return f"(local.set {L(t)} {e(t)})"
def b(d,l): return ' '.join(s(d,l) for _ in range(R.randrange(2,6)))
body=' '.join(s(3,0) for _ in range(9)); inner=' '.join(s(2,0) for _ in range(5))
sum_=' '.join(f"(local.set 7 (i64.add (i64.mul (local.get 7) (i64.const 31)) {'(i64.extend_i32_u (local.get %d))'%i if T[i]=='i32' else '(local.get %d)'%i if T[i]=='i64' else '(i64.reinterpret_f64 (f64.add (local.get %d) (f64.const 0.5)))'%i}))" for i in range(N))
print(f"""(module (memory 1)
 (func $g (param i32 i32 i64 f64) (result i32) (if (result i32) (i32.lt_s (local.get 0) (local.get 1)) (then (i32.add (local.get 1) (i32.wrap_i64 (local.get 2)))) (else (i32.xor (local.get 0) (f64.gt (local.get 3) (f64.const 3))))))
 (func (export "f") (param i32) (result i64) (local {' '.join(T[1:])} i32 i32 i32 i32)
  {body} (loop {inner} (local.set {N} (i32.add (local.get {N}) (i32.const 1))) (br_if 0 (i32.lt_u (local.get {N}) (i32.const 5)))) {sum_} (local.get 7)))""")
