"""A module from a seed, as text for wasm-tools, with what joins.py doesn't make: accesses with one base and many offsets in
and out of loops and near the memory's end, addresses with a dirty upper half, stack slots that change their type, loops that
only a br_table closes, memory that grows in loops, calls of all kinds there, instructions that machine code leaves to the
interpreter right before places where jumps come together, code that is never reached, and functions that need long branches.
Every function ends after a bounded number of steps, and stores its locals and the globals in the memory, which is exported."""
import random, sys
R = random.Random(int(sys.argv[1]) * 7919 + 13)
LARGE = R.random() < .12            # a function of many thousands of words
TRAPS = R.random() < .25            # accesses that may be out of bounds
TABLES = R.random() < .25           # every loop is closed by a br_table
# How many of the instructions for the interpreter there are. With too many, the compiler leaves it the whole function.
STEPS = R.choice([0, .1, .1, .3, 1])
CALLS = R.choice([.1, .4, 1])
SIMD = R.random() < .3 * STEPS
KINDS = ['i32', 'i64', 'f32', 'f64']
T = ['i32'] * R.randint(4, 9) + ['i64'] * R.randint(3, 8) + ['f32'] * R.randint(1, 4) + ['f64'] * R.randint(3, 10)
R.shuffle(T); T[0] = 'i32'
N = len(T)
ROUNDS = N                          # the locals from here on count the rounds of loops
BUDGET = N + 6
BASE = N + 7                        # an address that changes seldom
SIGS = [(['i32'], ['i32']), (['i32', 'i64', 'f64', 'i32', 'i64', 'i32'], ['i64']), (['f64', 'f32'], ['f64']), ([], []),
        (['i64', 'i64', 'i64', 'i64'], ['i64']), (['i32', 'f64'], ['i32', 'f64', 'i64'])]
def local(t): return R.choice([i for i in range(N) if T[i] == t] or [0]) if t in T else None
def get(t):
    i = local(t)
    return f'(local.get {i})' if i is not None else const(t)
def const(t):
    if t == 'i32': return f'(i32.const {R.choice([0, 1, -1, 31, 32, 255, 4095, 4096, 65535, -4096, 0x7fffffff, -0x80000000, R.randrange(-9, 99), R.getrandbits(31)])})'
    if t == 'i64': return f'(i64.const {R.choice([0, 1, -1, 63, 64, 1 << 32, (1 << 32) - 1, -(1 << 31), -(1 << 63), R.randrange(-9, 99), R.getrandbits(63)])})'
    return f'({t}.const {R.choice(["0", "-0", "1", "-1.5", "0.5", "4294967296", "-2147483649", "nan", "inf", "-inf", "1e-40", str(R.randrange(-99, 99))])})'
def number(t): return const(t).replace('nan', '3')
# ---- memory ----
LOADS = {'i32': [('i32.load', 4), ('i32.load8_u', 1), ('i32.load8_s', 1), ('i32.load16_u', 2), ('i32.load16_s', 2)],
         'i64': [('i64.load', 8), ('i64.load32_u', 4), ('i64.load32_s', 4), ('i64.load16_s', 2), ('i64.load8_u', 1)], 'f32': [('f32.load', 4)], 'f64': [('f64.load', 8)]}
STORES = {'i32': [('i32.store', 4), ('i32.store8', 1), ('i32.store16', 2)], 'i64': [('i64.store', 8), ('i64.store32', 4), ('i64.store16', 2), ('i64.store8', 1)],
          'f32': [('f32.store', 4)], 'f64': [('f64.store', 8)]}
def offset():
    if TRAPS and R.random() < .02: return R.choice([65535, 65536, 131071, 0x7fffffff, 0xfffffff8, 0xffffffff])
    return R.choice([0, 1, 4, 8, 16, 255, 256, 4095, 4096, R.randrange(0, 3000), R.randrange(0, 56000)] + [61433 - R.randrange(9), 65535 - R.randrange(9)] * TRAPS)
def address(d):
    """Of the lower 4 KiB, or near the end, where only small offsets fit."""
    k = R.randrange(9)
    if k < 3: return f'(local.get {BASE})', offset()
    if k == 3: return f'(i32.wrap_i64 (i64.or (i64.and {e("i64", d)} (i64.const 4095)) (i64.const {R.getrandbits(31) << 32})))', offset()
    if k == 4: return f'(i32.add (local.get {BASE}) (i32.const {R.randrange(0, 300)}))', R.randrange(0, 256)
    if k == 5: return f'(i32.add (local.get {BASE}) (i32.and {e("i32", d)} (i32.const 1023)))', R.randrange(0, 256)
    if k == 6 and TRAPS: return f'(i32.add (i32.shl (memory.size) (i32.const 16)) (i32.const {-R.randrange(1, 16)}))', R.randrange(0, 9)
    if k == 7 and TRAPS and R.random() < .1: return e('i32', d), offset()
    return f'(i32.and {e("i32", d)} (i32.const 4095))', offset()
def load(t, d):
    op, _ = R.choice(LOADS[t]); a, o = address(d)
    return f'({op} offset={o} {a})'
def store(d):
    t = R.choice(KINDS); op, _ = R.choice(STORES[t]); a, o = address(d)
    return f'({op} offset={o} {a} {number(t) if R.random() < .2 else solid(t, d)})'
# ---- expressions ----
def cond(d):
    t = R.choice(KINDS); how = ['eq', 'ne', 'lt', 'gt', 'le', 'ge']
    op = R.choice(how) if t[0] == 'f' else R.choice(how[:2] + [h + x for h in how[2:] for x in ('_s', '_u')])
    return f'({t}.{op} {e(t, d)} {const(t) if R.random() < .4 else e(t, d)})'
INTS = ['add', 'sub', 'mul', 'xor', 'and', 'or', 'rotl', 'rotr', 'shl', 'shr_s', 'shr_u']
def e(t, d=2):
    if d <= 0 or R.random() < .25: return get(t) if R.random() < .85 else const(t)
    k = R.randrange(12)
    if k == 0: return f'(select {e(t, d - 1)} {e(t, d - 1)} {cond(d - 1)})'
    if k in (1, 2): return load(t, d - 1)
    if k == 3 and t[0] == 'i': return f'({t}.{R.choice(["div_u", "rem_s", "rem_u"])} {e(t, d - 1)} ({t}.or {e(t, d - 1)} ({t}.const 1)))'
    if t == 'i32':
        if k == 4: return f'(i32.wrap_i64 {e("i64", d - 1)})'
        if k == 5: return cond(d - 1)
        if k == 6: return R.choice(['(memory.size)', '(memory.size)', f'(i32.trunc_sat_f64_{R.choice("su")} {e("f64", d - 1)})', f'(i32.{R.choice(["clz", "ctz", "popcnt", "extend8_s", "extend16_s", "eqz"])} {e(t, d - 1)})'])
        if k == 7 and SIMD: return f'(i32x4.extract_lane {R.randrange(4)} (i32x4.add (i64x2.splat {e("i64", d - 1)}) (i32x4.splat {e(t, d - 1)})))'
        return f'(i32.{R.choice(INTS)} {e(t, d - 1)} {const(t) if R.random() < .3 else e(t, d - 1)})'
    if t == 'i64':
        if k == 4: return f'(i64.extend_i32_{R.choice("su")} {e("i32", d - 1)})'
        if k == 5: return f'(i64.reinterpret_f64 (f64.abs {solid("f64", d - 1)}))'
        if k == 6 and R.random() < STEPS: return f'(i64.trunc_f64_u (f64.convert_i32_u {e("i32", d - 1)}))'          # the interpreter's
        if k == 7: return f'(i64.{R.choice(["clz", "ctz", "popcnt", "extend8_s", "extend32_s"])} {e(t, d - 1)})'
        if k == 8: return f'(i64.trunc_sat_f64_{R.choice("su")} {e("f64", d - 1)})'
        return f'(i64.{R.choice(INTS)} {e(t, d - 1)} {const(t) if R.random() < .3 else e(t, d - 1)})'
    o = 'f64' if t == 'f32' else 'f32'
    if k == 4: return convert(t, d)
    if k == 5: return f'({t}.{"demote_f64" if t == "f32" else "promote_f32"} {e(o, d - 1)})'
    if k == 6: return f'({t}.{R.choice(["floor", "ceil", "trunc", "nearest", "sqrt", "neg", "abs"])} {e(t, d - 1)})'
    if k == 7: return f'({t}.reinterpret_{"i32" if t == "f32" else "i64"} {e("i32" if t == "f32" else "i64", d - 1)})'
    return f'({t}.{R.choice(["add", "sub", "mul", "div", "min", "max", "copysign"])} {solid(t, d - 1)} {solid(t, d - 1)})' if R.random() < .5 else f'({t}.{R.choice(["add", "sub", "mul", "min", "max"])} {e(t, d - 1)} {e(t, d - 1)})'
def convert(t, d):
    f = R.choice(['i32', 'i64'])
    return f'({t}.convert_{f}_{R.choice("su")} {e(f, d - 1)})'
def solid(t, d):
    """A number: which NaN an operation gives isn't laid down, so none may get to its bits."""
    if t[0] == 'i': return e(t, d)
    x = local(t)
    return f'({t}.const 1.25)' if x is None else f'(select (local.get {x}) ({t}.const 1.25) ({t}.eq (local.get {x}) (local.get {x})))'
def put(t, d=2):
    x = local(t)
    if x is None: return '(nop)'
    v = e(t, d)
    # Nor may a local have one.
    if t[0] == 'f': return f'(local.set {x} {v}) (local.set {x} {solid_of(t, x)})' if R.random() < .5 else f'(local.set {x} ({t}.max ({t}.const -1e9) ({t}.min ({t}.const 1e9) {solid(t, d)})))'
    return f'(local.set {x} {v})'
def solid_of(t, x): return f'(select (local.get {x}) ({t}.const 2.5) ({t}.eq (local.get {x}) (local.get {x})))'
# ---- statements; `labels`, the innermost first: 'block', a loop's counter, or 'values' for a loop that takes some ----
def step(d):
    """An instruction that machine code leaves to the interpreter."""
    k = R.randrange(7)
    if k == 0: return f'(table.set (i32.const {R.randrange(8, 12)}) (ref.func $g{R.randrange(3)}))'
    if k == 1: return f'(global.set $n (i32.add (global.get $n) (memory.grow (i32.const {R.choice([0, 0, 1])}))))'
    if k == 2: return f'(global.set $n (i32.add (global.get $n) (table.size)))'
    if k == 3: return f'(global.set $l (i64.trunc_f64_u (f64.convert_i32_u {e("i32", d)})))'
    if k == 4: return f'(global.set $n (i32.div_s {e("i32", d)} (i32.const -3)))'
    if k == 5: return f'(memory.{R.choice(["copy", "fill"])} (i32.and {e("i32", d)} (i32.const 4095)) (i32.and {e("i32", d)} (i32.const 4095)) (i32.and {e("i32", d)} (i32.const {R.choice([15, 63, 8191])})))'
    return f'(global.set $n (ref.is_null (table.get (i32.const {R.randrange(8, 12)}))))'
def call(d):
    k = R.randrange(len(SIGS)); params, results = SIGS[k]
    args = ' '.join(solid(t, d) if t[0] == 'f' else e(t, d) for t in params)
    how = f'call $g{k}'
    if R.random() < .4:
        i = k if R.random() < .9 or not TRAPS else R.randrange(20)
        how = f'call_indirect (type $t{k})'; args += f' (i32.const {i})' if R.random() < .5 else f' (i32.sub (i32.const {i + 5}) (i32.const 5))'
    sets = ' '.join(f'(local.set {local(t)})' if local(t) is not None else '(drop)' for t in reversed(results))
    return f'({how} {args}) {sets}'
def budget(): return f'(i32.gt_s (local.tee {BUDGET} (i32.sub (local.get {BUDGET}) (i32.const 1))) (i32.const 0))'
def again(labels, i):
    c = f'(i32.lt_u (local.tee {labels[i]} (i32.add (local.get {labels[i]}) (i32.const 1))) (i32.const {R.choice([2, 3, 5, 9, 40])}))'
    return f'(i32.and {c} {budget()})'
def outs(labels): return [i for i, x in enumerate(labels) if x == 'block']
def both(d):
    """A local that is in a register of each kind on one way, and only in an integer one on the other. It has to be the same
    integer register, so the other way uses up some first."""
    x, y = local('f64'), local('i64')
    small = f'(f64.reinterpret_i64 (i64.add (local.get {y}) (i64.const {R.randrange(1, 99)})))'
    return f"""(block (local.set {x} (f64.add {solid('f64', 0)} (f64.const 1.5)))
      (local.set {y} (i64.add (i64.reinterpret_f64 (local.get {x})) (i64.const 3))) (br_if 0 {cond(0)})
      {f'(local.set {x} {small}) ' * R.randint(1, 14)}) {sets(0, 1)} (f64.store offset=58000 (local.get {BASE}) (f64.add {solid_of("f64", x)} (f64.const 0.5)))"""
def hot(d, n):
    """A loop that uses a few locals so much that they get registers of their own, with others only in registers where jumps
    come together, and maybe an instruction for the interpreter there."""
    t = R.choice(['i64', 'i64', 'i32', 'f64']); some = [local(t) for _ in range(3)]
    ops = ['add', 'sub', 'mul'] if t == 'f64' else ['add', 'sub', 'xor', 'mul', 'or']
    def busy():
        x, y, z = (R.choice(some) for _ in range(3))
        v = f'({t}.{R.choice(ops)} ({t}.{R.choice(ops)} (local.get {x}) (local.get {y})) ({t}.{R.choice(ops)} (local.get {z}) {number(t) if t != "f64" else "(f64.const 0.5)"}))'
        return f'(local.set {x} {v})' + (f' (local.set {x} {solid_of(t, x)})' if t == 'f64' else '')
    def much(least, most): return ' '.join(busy() for _ in range(R.randint(least, most)))
    last = R.choice([step(1), '(unreachable)', call(1), sets(1, 1), f'(global.set $n (i32.div_s {e("i32", 1)} (i32.const -1)))'])
    test = f'(i32.ge_u (local.get {BASE}) (i32.const 0))' if last == '(unreachable)' else cond(0)
    # A division by -1 is the interpreter's too, and it goes on to where the jump goes.
    before = f'(local.set {local("i64")} (i64.div_s (i64.and {get("i64")} (i64.const 0xffffffffffff)) (i64.const -1)))' if R.random() < .4 else ''
    end = f'(br_table 1 0 1 {again([n], 0)})' if TABLES else f'(br_if 0 {again([n], 0)})'
    return f"""(local.set {n} (i32.const 0)) (block (loop {much(2, 5)} {sets(1, 3)}
      (block {sets(1, 4)} {before} (br_if 0 {test}) {much(0, 2)} {sets(0, 2) if last != "(unreachable)" else ""} {last}) {sets(1, 3)} {much(1, 4)} {end}))"""
def s(d, labels):
    k = R.randrange(34); out = outs(labels); loops = sum(x != 'block' for x in labels)
    if d and k < 2: return f'(if {cond(1)} (then {b(d - 1, ["block"] + labels)}) (else {b(d - 1, ["block"] + labels)}))'
    if d and k == 2: return f'(block {b(d - 1, ["block"] + labels)})'
    if d and k == 3:
        # The interpreter's instruction is the last on one way, or the way ends there.
        last = R.choice([step(1), step(1), '(unreachable)', call(1)]) if R.random() < STEPS * 2 else R.choice(['(unreachable)', sets(1, 1)])
        test = cond(1) if last != '(unreachable)' else f'(i32.ge_u (local.get {BASE}) (i32.const 0))'
        return f'(block {sets(2, 6)} (br_if 0 {test}) {sets(0, 3) if last != "(unreachable)" else ""} {last}) {sets(1, 2)}'
    if d and k == 4:
        return f'(block (block (block (br_table 0 1 2 {R.choice([1] + [i + 3 for i in out])} {e("i32", 1)})) {b(d - 1, ["block"] * 2 + labels)}) {b(d - 1, ["block"] + labels)})'
    if d and k in (5, 6, 7, 8, 9) and loops < 3:
        n = ROUNDS + loops; inner = [n] + labels; how = 1 if TABLES else R.randrange(4)
        start = f'{sets(0, 3)} (local.set {n} (i32.const 0)) {store(1) if R.random() < .3 else ""}'
        if how == 0: return f'{start} (loop {b(d - 1, inner)} (br_if 0 {again(inner, 0)}))'
        # Only a table goes back.
        if how == 1: return f'{start} (block (loop {b(d - 1, [n, "block"] + labels)} {call(1) if R.random() < .4 else sets(1, 3)} (br_table 1 0 1 {again(inner, 0)})))'
        # With values on the stack, whose slots had other types before.
        t, u = R.choice(KINDS), R.choice(KINDS)
        if how == 2 and local(t) is not None and local(u) is not None:
            return f'{start} (drop {e(u, 1)}) {solid(t, 1)} {e("i64", 1)} (loop (param {t} i64) (result {u}) {"(local.set %d)" % local("i64") if local("i64") is not None else "(drop)"} (local.set {local(t)}) {b(d - 1, ["values"] + labels)} {solid(t, 1)} {e("i64", 1)} (br_if 0 {again(inner, 0)}) (drop) (drop) {solid(u, 1)}) (local.set {local(u)})'
        return f'(block {sets(3, 9)} (br_if 0 {cond(1)}) {start} (loop {sets(1, 4)} {accesses(1)} (br_if 1 {cond(1)}) {b(d - 1, [n, "block"] + labels) if R.random() < .5 else sets(1, 4)} (br_if 0 {again(inner, 0)})) {sets(0, 3)}) {sets(1, 3)}'
    to = out if TABLES else [i for i, x in enumerate(labels) if x != 'values']
    if k in (10, 11, 12) and to:
        i = R.choice(to)
        return f'(br_if {i} {again(labels, i) if labels[i] != "block" else cond(1)})'
    if k > 28 and loops < 4 and 'i64' in T: return hot(1, ROUNDS + loops)
    if k in (13, 14) and R.random() < CALLS: return call(1)
    if k == 15 and R.random() < STEPS: return step(1)
    if k in (26, 27, 28) and 'f64' in T and 'i64' in T: return both(1)
    if k in (16, 17): return accesses(1)
    if k == 18: return f'(global.set {R.choice(["$n", "$m"])} {e("i32", 1)})' if R.random() < .5 else f'(local.set {local("i32")} (global.get $n))'
    if k == 19: return f'(local.set {BASE} (i32.and {e("i32", 1)} (i32.const 4095)))'
    if k == 20 and d: return f'(if {cond(1)} (then {sets(1, 2)} (br_if 0 {cond(0)}) {store(1)} {R.choice(["(return " + get("i64") + ")", ""]) if R.random() < .1 else ""}))'
    return sets(1, 2)
def accesses(d): return ' '.join(store(d) if R.random() < .5 else put_load() for _ in range(R.randint(1, 5)))
def put_load():
    t = R.choice(['i32', 'i64']); x = local(t)
    return f'(local.set {x} {load(t, 1)})' if x is not None else store(1)
def sets(least, most): return ' '.join(put(R.choice(KINDS), R.choice([1, 2, 2])) for _ in range(R.randint(least, most)))
def b(d, l): return ' '.join(s(d, l) for _ in range(R.randrange(2, 6)))
def ending():
    out = [f'(global.set $sum (i64.add (i64.mul (global.get $sum) (i64.const 31)) {bits(t, i)}))' for i, t in enumerate(T)]
    return ' '.join(out) + ' (i32.store offset=61000 (i32.const 0) (global.get $n)) (i64.store offset=61008 (i32.const 0) (global.get $l)) (i64.store offset=61016 (i32.const 0) (global.get $sum)) (i32.store offset=61024 (i32.const 0) (global.get $m))'
def bits(t, i):
    if t == 'i32': return f'(i64.extend_i32_u (local.get {i}))'
    if t == 'i64': return f'(local.get {i})'
    return f'(i64.reinterpret_f64 {solid_of(t, i)})' if t == 'f64' else f'(i64.extend_i32_u (i32.reinterpret_f32 {solid_of(t, i)}))'
def exits():
    """Many places that leave the machine code while many registers have what the frame doesn't have yet."""
    n = R.choice([600, 3000, 9000]); how = R.randrange(3); x = local('i32')
    one = {0: f'(br_if 0 (i32.gt_u (local.get {BASE}) (i32.const 4095)))', 1: f'(local.set {x} (i32.load8_u offset=%d (i32.and (local.get {x}) (i32.const 4095))))', 2: f'(i32.store8 offset=%d (local.get {BASE}) (local.get {x}))'}[how]
    return '(block ' + sets(12, 20) + ' ' + '\n'.join(one % R.randrange(56000) if '%' in one else one for _ in range(n)) + f' (local.set {x} (i32.and (local.get {x}) (i32.const 255)))' + f' (local.set {x} (i32.div_s (local.get {x}) (i32.const -1)))' * 6 + ')'
def function(name):
    body = ' '.join(s(3, []) for _ in range(5))
    if LARGE:
        parts = [body]
        while sum(map(len, parts)) < 250_000: parts.append(s(3, []))
        if R.random() < .7: parts.insert(R.randrange(len(parts)), exits())
        # Branches over all of it, and a loop around it.
        body = f'(block {sets(3, 6)} (br_if 0 {cond(1)}) (local.set {ROUNDS + 5} (i32.const 0)) (loop {" ".join(parts)} {"(br_table 1 0 1" if TABLES else "(br_if 0"} (i32.lt_u (local.tee {ROUNDS + 5} (i32.add (local.get {ROUNDS + 5}) (i32.const 1))) (i32.const 2)))))'
    kinds = ' '.join(T[1:] + ['i32'] * 8)
    return f'(func $f{name} (export "f{name}") (param i32) (result i64) (local {kinds}) (local.set {BUDGET} (i32.const {R.choice([60, 400, 3000])})) (local.set {BASE} (i32.and (local.get 0) (i32.const 4095)))\n {body}\n {ending()} (global.get $sum))'
g = ['(i32.add (i32.mul (local.get 0) (i32.const 7)) (global.get $m))',
     '(i64.add (local.get 4) (i64.xor (local.get 1) (i64.add (i64.extend_i32_s (i32.sub (local.get 0) (i32.rotl (local.get 3) (local.get 5)))) (i64.trunc_sat_f64_s (local.get 2)))))',
     '(f64.add (local.get 0) (f64.promote_f32 (local.get 1)))', '(global.set $m (i32.add (global.get $m) (i32.const 1)))',
     '(if (result i64) (i64.gt_u (local.get 0) (i64.const 1000)) (then (return_call $g4 (i64.shr_u (local.get 0) (i64.const 3)) (local.get 2) (local.get 3) (local.get 1))) (else (i64.sub (local.get 1) (local.get 3))))',
     '(i32.wrap_i64 (i64.reinterpret_f64 (local.get 1))) (f64.convert_i32_s (local.get 0)) (i64.extend_i32_u (local.get 0))']
out = ['(module (memory (export "m") 1 4) (table 12 funcref) (global $n (mut i32) (i32.const 7)) (global $m (mut i32) (i32.const 1)) (global $l (mut i64) (i64.const 9)) (global $sum (mut i64) (i64.const 0))']
for k, (p, r) in enumerate(SIGS):
    out.append(f'(type $t{k} (func (param {" ".join(p)}) (result {" ".join(r)})))')
    out.append(f'(func $g{k} (type $t{k}) {g[k]})')
out.append('(elem (i32.const 0) $g0 $g1 $g2 $g3 $g4 $g5 $g0)')
out += [function(i) for i in range(1 if LARGE else 2)]
print('\n'.join(out) + ')')
