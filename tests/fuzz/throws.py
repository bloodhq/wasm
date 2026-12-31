"""A module that throws and catches, from a seed: text for wasm-tools. With "old", in the form before try_table."""
import random,sys
R=random.Random(int(sys.argv[1])); OLD='old' in sys.argv
T=['i32']*5+['i64']*3+['f64']*2; N=len(T)
TAGS={'$e0':[],'$e1':['i32'],'$e2':['i64','f64'],'$e3':['f64','i32','i64','i32'],'$e4':['i32','v128']}
F=5; count=0
def name():
    global count
    count+=1
    return f'$l{count}'
L=lambda t:R.choice([i for i in range(N) if T[i]==t])
def e(t,d=1):
    k=R.randrange(5)
    if t=='v128': return f"(i64x2.splat {e('i64',d)})"
    if d==0 or k==0: return f"(local.get {L(t)})" if R.random()<.8 else f"({t}.const {R.randrange(-9,99)})"
    if t=='i32':
        if k==1: return f"(i32.wrap_i64 {e('i64',d-1)})"
        return f"(i32.{R.choice(['add','sub','mul','xor','and','lt_s','eq'])} {e(t,d-1)} {e(t,d-1)})"
    if t=='i64':
        if k==1: return f"(i64.extend_i32_s {e('i32',d-1)})"
        return f"(i64.{R.choice(['add','sub','mul','xor','or'])} {e(t,d-1)} {e(t,d-1)})"
    if k==1: return f"(f64.convert_i32_s {e('i32',d-1)})"
    return f"(f64.{R.choice(['add','sub','min'])} {e(t,d-1)} {e(t,d-1)})"
def args(ts): return ' '.join(e(t) for t in ts)
def take(ts):
    """Takes what is on the stack into locals."""
    out=[]
    for t in reversed(ts):
        if t=='exnref': out.append(R.choice(['local.set $x','local.set $y','global.set $gx','local.set $x (table.set $tx (i32.const 1) (local.get $x))','drop']))
        elif t=='v128': out.append(f"i64x2.extract_lane 1 local.set {L('i64')}")
        else: out.append(f"local.set {L(t)}")
    return ' '.join(out)
# labels: blocks without values that a branch may go to. every: all blocks around it. caught: those after a catch.
def s(f,d,labels,every,caught):
    k=R.randrange(17)
    if k==0: return f"(if {e('i32')} (then (throw {(g:=R.choice(list(TAGS)))} {args(TAGS[g])})))"
    if k==1 and f+1<F: return f"(local.set {L('i64')} (call $f{R.randrange(f+1,F)} {e('i32')} {e('i64')}))"
    if k==2 and f+1<F: return f"(local.set {L('i64')} (call_indirect (type $ft) {e('i32')} {e('i64')} (i32.const {R.randrange(f+1,F)})))"
    if k==3 and f+1<F and R.random()<.4:
        j=R.randrange(f+1,F)
        return f"(if {e('i32')} (then (return_call $f{j} {e('i32')} {e('i64')})))" if R.random()<.5 else f"(if {e('i32')} (then (return_call_indirect (type $ft) {e('i32')} {e('i64')} (i32.const {j}))))"
    if k==4 and labels: return f"(br_if {R.choice(labels)} {e('i32')})"
    if k==5 and OLD and caught: return f"(if {e('i32')} (then (rethrow {R.choice(caught)})))"
    if k==5 and not OLD:
        x=R.choice(['(local.get $x)','(local.get $y)','(global.get $gx)','(table.get $tx (i32.const 1))'])
        return f"(if {e('i32')} (then (if (i32.eqz (ref.is_null {x})) (then (throw_ref {x})))))" if R.random()<.9 else f"(if {e('i32')} (then (throw_ref {x})))"
    if k==6 and R.random()<.5: return f"(if {e('i32')} (then (return {e('i64')})))"
    if d:
        l=name(); more=every+[l]
        if k==7: return f"block {l} {b(f,d-1,labels+[l],more,caught)} end"
        if k==8: return f"(if {l} {e('i32')} (then {b(f,d-1,labels+[l],more,caught)}) (else {b(f,d-1,labels+[l],more,caught)}))"
        if k==9:
            c=N+3+d; m=name()
            return f"(local.set {c} (i32.const 0)) block {l} loop {m} (local.set {c} (i32.add (local.get {c}) (i32.const 1))) (br_if {l} (i32.gt_u (local.get {c}) (i32.const 3))) {b(f,d-1,labels+[l,m],more+[m],caught)} (br_if {m} {e('i32')}) end end"
        if k==10:
            # A value that waits on the stack.
            t=R.choice(['i32','i64','f64']); return f"{e(t)} {b(f,d-1,labels,every,caught)} local.set {L(t)}"
        if k>10: return (old if OLD else new)(f,d,l,labels,every,caught)
    t=R.choice(['i32','i32','i64','f64']); return f"(local.set {L(t)} {e(t,2)})"
def old(f,d,l,labels,every,caught):
    ts=R.choice([[],[],['i32'],['i64','f64']]); own=[l] if not ts else []
    typ=f"(result {' '.join(ts)})" if ts else ''
    out=f"try {l} {typ} {b(f,d-1,labels+own,every+[l],caught)} {args(ts)} "
    if every and R.random()<.25: return out+f"delegate {R.choice(every)} {take(ts)}"
    for g in R.sample(list(TAGS),R.randrange(3)):
        out+=f"catch {g} "
        more=f"{b(f,d-1,labels+own,every+[l],caught+[l])} {args(ts)} "
        # Its values stay on the stack for a while, or go at once.
        out+=f"{b(f,d-1,labels+own,every+[l],caught+[l])} {take(TAGS[g])} {more}" if R.random()<.5 else f"{take(TAGS[g])} {more}"
    if R.random()<.6: out+=f"catch_all {b(f,d-1,labels+own,every+[l],caught+[l])} {args(ts)} "
    return out+f"end {take(ts)}"
def new(f,d,l,labels,every,caught):
    """Blocks around a try_table, one for each clause, and one for the end."""
    clauses=[(g,R.random()<.4,name()) for g in R.sample(list(TAGS),R.randrange(3))]
    if R.random()<.6: clauses.append(('',R.random()<.5,name()))
    ts=R.choice([[],[],['i32'],['i64','f64']])
    end=name(); out=f"block {end} "
    text=''
    for g,ref,to in clauses:
        types=TAGS.get(g,[])+(['exnref'] if ref else [])
        out+=f"block {to} (result {' '.join(types)}) " if types else f"block {to} "
        text+=f"(catch{'' if g else '_all'}{'_ref' if ref else ''} {g} {to}) "
    # Sometimes a clause goes straight to a block or loop farther out.
    if labels and R.random()<.4: text=f"(catch $e0 {R.choice(labels)}) "+text
    typ=f"(result {' '.join(ts)})" if ts else ''
    own=[l] if not ts else []
    out+=f"try_table {l} {typ} {text} {b(f,d-1,labels+own,every,caught)} {args(ts)} end {take(ts)} br {end} "
    for g,ref,to in reversed(clauses):
        types=TAGS.get(g,[])+(['exnref'] if ref else [])
        out+=f"end {b(f,d-1,labels+[end],every,caught) if R.random()<.3 else ''} {take(types)} {b(f,d-1,labels+[end],every,caught)} br {end} "
    # What follows the last br never runs.
    return out+'end'
def b(f,d,labels,every,caught): return ' '.join(s(f,d,labels,every,caught) for _ in range(R.randrange(1,5)))
# The last locals of a function are references and the counters of its loops, one for each depth.
def func(f):
    global T
    T=['i32','i64','i32','i32','i32','i64','i64','f64','f64','f64']
    x='(local $x exnref) (local $y exnref)' if not OLD else '(local i32 i32)'
    body=' '.join(s(f,3,[],[],[]) for _ in range(6))
    total=' '.join(f"(local.set 1 (i64.add (i64.mul (local.get 1) (i64.const 31)) {'(i64.extend_i32_u (local.get %d))'%i if T[i]=='i32' else '(local.get %d)'%i if T[i]=='i64' else '(i64.reinterpret_f64 (f64.add (local.get %d) (f64.const 0.5)))'%i}))" for i in range(N))
    return f"(func $f{f} (export \"f{f}\") (type $ft) (local {' '.join(T[2:])}) {x} (local i32 i32 i32 i32 i32) {body} {total} local.get 1)"
funcs='\n'.join(func(f) for f in range(F))
tags=' '.join(f"(tag {g} {'(param %s)'%' '.join(ts) if ts else ''})" for g,ts in TAGS.items())
refs='' if OLD else '(global $gx (mut exnref) (ref.null exn)) (table $tx 3 exnref)'
print(f"(module (type $ft (func (param i32 i64) (result i64))) {tags} (table $t funcref (elem {' '.join('$f%d'%i for i in range(F))})) {refs}\n{funcs})")
