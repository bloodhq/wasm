"""A module with branches, joins, tables of jumps, loops in loops, branches out of them and calls, from a seed: text for
wasm-tools. The loops matter: machine code has values in other registers in a loop than around it."""
import random,sys
R=random.Random(int(sys.argv[1])); T=['i32']*7+['i64']*4+['f64']*5; N=len(T)
DEEPEST=4
L=lambda t:R.choice([i for i in range(N) if T[i]==t])
def e(t,d=2):
    k=R.randrange(7)
    if k==6 and d: return f"(select {e(t,d-1)} {e(t,d-1)} {c(d-1)})"
    if d==0 or k==0: return f"(local.get {L(t)})" if R.random()<.8 else f"({t}.const {R.randrange(-9,99)})"
    if t=='i32':
        if k==1: return f"(i32.wrap_i64 {e('i64',d-1)})"
        if k==2: return f"(i32.load offset={R.randrange(0,64,4)} (i32.and {e('i32',d-1)} (i32.const 1023)))"
        if k==3: return c(d-1)
        return f"(i32.{R.choice(['add','sub','mul','xor','and','rotl'])} {e(t,d-1)} {e(t,d-1)})"
    if t=='i64':
        if k==1: return f"(i64.extend_i32_s {e('i32',d-1)})"
        if k==2: return f"(i64.load offset={R.randrange(0,64,8)} (i32.and {e('i32',d-1)} (i32.const 1023)))"
        if k==3: return f"(i64.reinterpret_f64 (f64.abs {e('f64',0)}))"
        return f"(i64.{R.choice(['add','sub','mul','xor','or'])} {e(t,d-1)} {e(t,d-1)})"
    if k<3: return f"(f64.convert_i32_s {e('i32',d-1)})"
    if k==3: return f"(f64.{R.choice(['floor','trunc','neg','abs'])} {e(t,d-1)})"
    if k==4: return f"(f64.mul {e(t,d-1)} (f64.const 0.5))"
    return f"(f64.{R.choice(['add','sub','min','max'])} {e(t,d-1)} {e(t,d-1)})"
# A condition.
def c(d):
    t=R.choice(['i32','i64','f64']); how=['eq','ne','lt','gt','le','ge']
    return f"({t}.{R.choice(how) if t=='f64' else R.choice(how[:2]+[h+'_'+x for h in how[2:] for x in 'su'])} {e(t,d)} {e(t,d)})"
# `labels` has what each label is, the innermost first: 0 for a block, the local that counts the loop's rounds where it
# goes back, or less than 0 for a loop that counts them at its start.
def again(labels,i): return f"(br_if {i} (i32.lt_u (local.tee {labels[i]} (i32.add (local.get {labels[i]}) (i32.const 1))) (i32.const {R.randrange(2,6)})))"
def s(d,labels):
    k=R.randrange(17); out=[i for i,x in enumerate(labels) if x<=0]
    if d and k==0: return f"(if {R.choice([e('i32',1),c(1)])} (then {b(d-1,[0]+labels)}) (else {b(d-1,[0]+labels)}))"
    if d and k==1: return f"(block {b(d-1,[0]+labels)})"
    if d and k==2: return f"(block (block (block (br_table 0 1 2 {R.choice([1]+[i+3 for i in out])} (i32.and {e('i32',1)} (i32.const 3)))) {b(d-1,[0,0]+labels)}) {b(d-1,[0]+labels)})"
    n=N+sum(x!=0 for x in labels)
    if d and k in (9,10) and n<N+DEEPEST:
        # The end of a block is reached with many values in registers, and from a loop, which has other ones there.
        inner=[n,0]+labels; out=lambda i: f"(br_if {i} {R.choice([e('i32',1),c(1)])})"
        return f"(block {sets(4,10)} {out(0)} {sets(0,4)} (local.set {n} (i32.const 0)) (loop {sets(2,6)} {out(1)} {b(d-1,inner) if R.random()<.5 else sets(1,5)} {again(inner,0)}) {sets(0,3)})"
    if d and k==11 and n<N+DEEPEST:
        # Up to 4 turns, however it goes back to the start, which any branch may do.
        return f"(local.set {n} (i32.const 0)) (block (loop (local.set {n} (i32.add (local.get {n}) (i32.const 1))) (br_if 1 (i32.gt_u (local.get {n}) (i32.const 4))) {b(d-1,[-n,0]+labels)} (br_if 0 {e('i32',1)})))"
    if k==3 and labels:
        i=R.randrange(len(labels)); return again(labels,i) if labels[i]>0 else f"(br_if {i} {R.choice([e('i32',1),c(1)])})"
    if k==4: return f"(i32.store offset={R.randrange(0,64,4)} (i32.and {e('i32',1)} (i32.const 1023)) {e('i32',1)})"
    if k==5: return f"(local.set {L('i32')} (call $g {e('i32',1)} {e('i32',1)} {e('i64',1)} {e('f64',1)}))"
    if k==6: return f"(local.set {L('i64')} (i64.div_s {e('i64',1)} (i64.or {e('i64',1)} (i64.const 1))))"
    if d and k<9 and n<N+DEEPEST:
        inner=[n]+labels; return f"(local.set {n} (i32.const 0)) (loop {b(d-1,inner)} {again(inner,0)})"
    return sets(1,1)
def sets(least,most):
    ts=[R.choice(['i32','i32','i64','f64','f64']) for _ in range(R.randint(least,most))]
    return ' '.join(f"(local.set {L(t)} {e(t)})" for t in ts)
def b(d,l): return ' '.join(s(d,l) for _ in range(R.randrange(2,6)))
body=' '.join(s(4,[]) for _ in range(9))
sum_=' '.join(f"(local.set 7 (i64.add (i64.mul (local.get 7) (i64.const 31)) {'(i64.extend_i32_u (local.get %d))'%i if T[i]=='i32' else '(local.get %d)'%i if T[i]=='i64' else '(i64.reinterpret_f64 (select (f64.const 99) (f64.add (local.get %d) (f64.const 0.5)) (f64.ne (local.get %d) (local.get %d))))'%(i,i,i)}))" for i in range(N))
print(f"""(module (memory 1)
 (func $g (param i32 i32 i64 f64) (result i32) (if (result i32) (i32.lt_s (local.get 0) (local.get 1)) (then (i32.add (local.get 1) (i32.wrap_i64 (local.get 2)))) (else (i32.xor (local.get 0) (f64.gt (local.get 3) (f64.const 3))))))
 (func (export "f") (param i32) (result i64) (local {' '.join(T[1:]+['i32']*DEEPEST)})
  {body} {sum_} (local.get 7)))""")
