# A module with constants on the right of every integer operation, choices by comparisons, and loops with calls. One in ten
# has very long functions. numbers.py seed
import random, sys
R = random.Random(int(sys.argv[1]))
OPS = "add sub mul and or xor shl shr_s shr_u rotl rotr div_s div_u rem_s rem_u".split()
COMPARE = "eq ne lt_s lt_u gt_s gt_u le_s le_u ge_s ge_u".split()
def number(t):
    n = 32 if t == 'i32' else 64
    v = R.choice([R.randrange(-9, 99), 1 << R.randrange(n), (1 << R.randrange(n)) - 1, -(1 << R.randrange(n)), R.getrandbits(n), R.getrandbits(20), -R.getrandbits(20), R.getrandbits(32), 4095, 4096, 4097, 0xffffff, 0x1000000])
    v &= (1 << n) - 1
    return v - (1 << n) if v >> (n - 1) else v
# The loops use the same few numbers often, so that registers keep some of them.
FEW = {t: [number(t) for _ in range(5)] for t in ('i32', 'i64')}
LOCALS = {'i32': [0, 1, 2], 'i64': [3, 4, 5]}
def const(t): return R.choice(FEW[t]) if R.random() < .7 else number(t)
def value(t, d):
    k = R.random()
    if d == 0 or k < .25: return f"(local.get {R.choice(LOCALS[t])})"
    if k < .3: return f"({t}.const {const(t)})"
    if k < .4 and t == 'i32':
        u = R.choice(['i32', 'i64'])
        return f"({u}.{R.choice(COMPARE)} {value(u, d - 1)} ({u}.const {const(u)}))"
    if k < .45: return f"(i32.wrap_i64 {value('i64', d - 1)})" if t == 'i32' else f"(i64.extend_i32_{R.choice('su')} {value('i32', d - 1)})"
    if k < .5: return f"({t}.load offset={R.choice([0, 8, 5000, 40000])} (i32.and {value('i32', d - 1)} (i32.const 1023)))"
    if k < .58:
        u = R.choice(['i32', 'i64'])
        test = f"({u}.{R.choice(COMPARE)} {value(u, d - 1)} {R.choice([f'({u}.const {const(u)})', value(u, 0)])})"
        # Sometimes something else needs the comparison too.
        if R.random() < .4: test = f"(local.tee {R.choice(LOCALS['i32'])} {test})"
        return f"(select {value(t, d - 1)} {value(t, d - 1)} {test})"
    op = R.choice(OPS)
    v = const(t)
    # Only the one near the end traps, in some modules.
    if op[:3] in ('div', 'rem') and v in (0, -1): v = 7
    return f"({t}.{op} {value(t, d - 1)} ({t}.const {v}))"
def step(d):
    k = R.random()
    t = R.choice(['i32', 'i64'])
    if d and k < .2: return f"(block (br_if 0 {value('i32', 2)}) {body(d - 1)} (br_if 0 {value('i32', 1)}) {body(d - 1)})"
    if d and k < .3: return f"(if {value('i32', 2)} (then {body(d - 1)}) (else {body(d - 1)}))"
    if k < .35: return f"(local.set {R.choice(LOCALS['i32'])} (call $g (local.get 0) (local.get 3)))"
    if k < .45: return f"({t}.store offset={R.choice([0, 8, 5000, 40000])} (i32.and {value('i32', 1)} (i32.const 1023)) {value(t, 1)})"
    if k < .47: return f"(i32.store8 (i32.wrap_i64 (i64.{R.choice(['or', 'xor'])} (i64.and {value('i64', 1)} (i64.const {0xffffffff000003ff - (1 << 64)})) (i64.const {R.choice([0x8000, 0xf000, 0x7000, 0xc000])}))) {value('i32', 1)})"
    if k < .5: return f"({t}.store (i32.and {value('i32', 1)} (i32.const 1023)) ({t}.const {const(t)}))"
    return f"(local.set {R.choice(LOCALS[t])} {value(t, 3)})"
LONG = int(sys.argv[1]) % 10 == 0
def body(d): return ' '.join(step(d) for _ in range(R.randrange(1, 5) * (R.choice([20, 40]) if LONG and d == 2 else 1)))
def loop(c, n, inside): return f"(local.set {c} (i32.const 0)) (loop {inside} (br_if 0 (i32.lt_u (local.tee {c} (i32.add (local.get {c}) (i32.const 1))) (i32.const {n}))))"
t = R.choice(['i32', 'i64'])
least = R.choice([f"({t}.const {-(1 << int(t[1:]) - 1)})", f"(local.get {LOCALS[t][0]})"])
trap = f"(local.set {LOCALS[t][0]} {least}) (local.set {LOCALS[t][0]} ({t}.{R.choice(['div_s', 'rem_s', 'div_u', 'rem_u'])} (local.get {LOCALS[t][0]}) ({t}.const {R.choice([0, -1])})))"
# The function called has a loop with numbers of its own, which take the same registers.
FEW, kept = {t: [number(t) for _ in range(3)] for t in FEW}, FEW
inside = f"(local.set 0 (i32.xor (i32.mul (local.get 0) (i32.const {const('i32')})) (i32.const {const('i32')}))) (local.set 1 (i64.add (local.get 1) (i64.const {const('i64')})))"
called = loop(2, 3, inside) if R.random() < .5 else inside
FEW = kept
total = ' '.join(f"(local.set 5 (i64.add (i64.mul (local.get 5) (i64.const 31)) {'(i64.extend_i32_u (local.get %d))' % i if i < 3 else '(local.get %d)' % i}))" for i in range(5))
print(f"""(module (memory (export "memory") 1)
 (func $g (param i32 i64) (result i32) (local i32) {called} (i32.xor (local.get 0) (i32.wrap_i64 (i64.shr_u (local.get 1) (i64.const 7)))))
 (func (export "f") (result i64) (local i32 i32 i32 i64 i64 i64 i32 i32)
  (local.set 0 (i32.const {number('i32')})) (local.set 1 (i32.const {number('i32')})) (local.set 3 (i64.const {number('i64')})) (local.set 4 (i64.const {number('i64')}))
  {loop(6, 4, body(2) + ' ' + loop(7, 5, body(1)))} {body(1)} {trap if R.random() < .3 else ''} {total} (local.get 5)))""")
