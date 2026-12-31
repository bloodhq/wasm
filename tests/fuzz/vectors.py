# A module with vectors: every operation, shuffles of all patterns, branches, loops, calls, and few or many locals.
# vectors.py seed
import random, sys
R = random.Random(int(sys.argv[1]))
COMPARE = 'eq ne lt_s lt_u gt_s gt_u le_s le_u ge_s ge_u'.split()
TWO = [f'{t}.{o}' for t in ('i8x16', 'i16x8', 'i32x4') for o in COMPARE]
TWO += [f'i64x2.{o}' for o in 'eq ne lt_s gt_s le_s ge_s add sub mul'.split()]
TWO += [f'{t}.{o}' for t in ('i8x16', 'i16x8') for o in 'add add_sat_s add_sat_u sub sub_sat_s sub_sat_u min_s min_u max_s max_u avgr_u'.split()]
TWO += [f'i32x4.{o}' for o in 'add sub mul min_s min_u max_s max_u dot_i16x8_s'.split()]
TWO += ['i16x8.mul', 'i16x8.q15mulr_sat_s', 'i8x16.swizzle', 'i8x16.narrow_i16x8_s', 'i8x16.narrow_i16x8_u', 'i16x8.narrow_i32x4_s', 'i16x8.narrow_i32x4_u']
TWO += [f'{a}.extmul_{h}_{b}_{s}' for a, b in (('i16x8', 'i8x16'), ('i32x4', 'i16x8'), ('i64x2', 'i32x4')) for h in ('low', 'high') for s in 'su']
TWO += ['v128.' + o for o in 'and andnot or xor'.split()] * 4 + [f'{t}.{o}' for t in ('f32x4', 'f64x2') for o in 'eq ne lt gt le ge'.split()]
FTWO = [f'{t}.{o}' for t in ('f32x4', 'f64x2') for o in 'add sub mul div min max pmin pmax'.split()]
ONE = ['v128.not', 'i8x16.popcnt'] + [f'{t}.{o}' for t in ('i8x16', 'i16x8', 'i32x4', 'i64x2') for o in ('abs', 'neg')]
ONE += [f'{a}.extend_{h}_{b}_{s}' for a, b in (('i16x8', 'i8x16'), ('i32x4', 'i16x8'), ('i64x2', 'i32x4')) for h in ('low', 'high') for s in 'su']
ONE += [f'{a}.extadd_pairwise_{b}_{s}' for a, b in (('i16x8', 'i8x16'), ('i32x4', 'i16x8')) for s in 'su']
ONE += [f'{t}.{o}' for t in ('f32x4', 'f64x2') for o in ('abs', 'neg')]
ONE += [f'i32x4.trunc_sat_{o}' for o in ('f32x4_s', 'f32x4_u', 'f64x2_s_zero', 'f64x2_u_zero')]
ONE += [f'f32x4.convert_i32x4_{s}' for s in 'su'] + [f'f64x2.convert_low_i32x4_{s}' for s in 'su']
FONE = [f'{t}.{o}' for t in ('f32x4', 'f64x2') for o in 'sqrt ceil floor trunc nearest'.split()] + ['f32x4.demote_f64x2_zero', 'f64x2.promote_low_f32x4']
NUMBER = [f'{t}.{o}' for t in ('i8x16', 'i16x8', 'i32x4', 'i64x2') for o in ('all_true', 'bitmask')] + ['v128.any_true']
SHAPES = {'i8x16': ('i32', 16), 'i16x8': ('i32', 8), 'i32x4': ('i32', 4), 'i64x2': ('i64', 2), 'f32x4': ('f32', 4), 'f64x2': ('f64', 2)}
# How many locals of each type, in any order, so that vectors start at even and odd slots.
MANY = {'v': R.choice([2, 4, 9, 24]), 'i32': 3, 'i64': 2, 'f32': 2, 'f64': 2}
order = [t for t in MANY for _ in range(MANY[t])]
R.shuffle(order)
LOCALS = {t: [i for i, u in enumerate(order) if u == t] for t in MANY}
FAR = R.random() < .1

def integer(n):
    v = R.choice([R.randrange(-9, 99), R.getrandbits(n), 1 << R.randrange(n), -1])
    return v & ((1 << n) - 1)
def const():
    k = R.random()
    if k < .2: return 'i32x4 ' + ' '.join([str(R.choice([0, 0xffffffff, 1, 0x80000000, 0x7fffffff, 0x01010101, 0x80808080]))] * 4)
    if k < .5: return 'f32x4 ' + ' '.join(str(R.choice([0.0, -0.0, 1.5, -2.5, 1e10, -1e10, 3e38, 0.1, 100])) for _ in range(4))
    if k < .7: return 'f64x2 ' + ' '.join(str(R.choice([0.0, -0.0, 1.5, -2.5, 1e10, -1e300, 0.1, 4294967296.0])) for _ in range(2))
    return 'i64x2 ' + ' '.join(str(integer(64)) for _ in range(2))
def mask():
    k = R.random()
    size = R.choice([1, 2, 4, 8])
    n = 16 // size
    half = R.choice([0, 1])
    if k < .15: lanes = [i // 2 + half * n // 2 + i % 2 * n for i in range(n)]
    elif k < .3: lanes = [i * 2 + half for i in range(n)]
    elif k < .4: lanes = [i // 2 * 2 + half + i % 2 * n for i in range(n)]
    elif k < .5: lanes = [R.randrange(2 * n)] * n
    elif k < .6:
        at = R.randrange(32)
        return [(at + i) % 32 for i in range(16)]
    elif k < .75:
        turn = R.randrange(max(size, 2))
        return [i // size * size + (i + turn) % size for i in range(16)]
    elif k < .85:
        part = R.choice([p for p in (1, 2, 4, 8) if p <= size])
        return [i ^ (size - 1) ^ (part - 1) for i in range(16)]
    else: lanes = [R.randrange(2 * n) for _ in range(n)]
    if R.random() < .3: lanes = [l % n for l in lanes]
    return [l * size + i for l in lanes for i in range(size)]
def number_free(v, t):
    # The bits of a NaN may differ.
    return f"(call ${t} {v})"
def address(): return f"(i32.and {value('i32', 0)} (i32.const 255))"
def place(size): return f"offset={R.choice([0, 0, 16, 33, 200, 5000])} align={R.choice([1, size])}"
def vector(d):
    k = R.random()
    if d == 0 or k < .22: return f"(local.get {R.choice(LOCALS['v'])})"
    if k < .26: return f'(v128.const {const()})'
    if k < .5: return f'({R.choice(TWO)} {vector(d - 1)} {vector(d - 1)})'
    if k < .58:
        op = R.choice(FTWO)
        return number_free(f'({op} {vector(d - 1)} {vector(d - 1)})', op[:5])
    if k < .66: return f'({R.choice(ONE)} {vector(d - 1)})'
    if k < .68:
        op = R.choice(FONE)
        return number_free(f'({op} {vector(d - 1)})', op[:5])
    if k < .75:
        t = R.choice(['i8x16', 'i16x8', 'i32x4', 'i64x2'])
        n = f'(i32.const {R.randrange(80)})' if R.random() < .7 else value('i32', d - 1)
        return f"({t}.{R.choice(['shl', 'shr_s', 'shr_u'])} {vector(d - 1)} {n})"
    if k < .84:
        x = vector(d - 1)
        y = x if R.random() < .3 and x.startswith('(local.get') else vector(d - 1)
        return f"(i8x16.shuffle {' '.join(map(str, mask()))} {x} {y})"
    if k < .87: return f'(v128.bitselect {vector(d - 1)} {vector(d - 1)} {vector(d - 1)})'
    if k < .89: return f"(select (result v128) {vector(d - 1)} {vector(d - 1)} {value('i32', d - 1)})"
    if k < .92:
        s = R.choice(list(SHAPES))
        return f'({s}.splat {value(SHAPES[s][0], d - 1)})'
    if k < .94:
        s = R.choice(list(SHAPES))
        return f'({s}.replace_lane {R.randrange(SHAPES[s][1])} {vector(d - 1)} {value(SHAPES[s][0], d - 1)})'
    if k < .95: return f"(local.tee {R.choice(LOCALS['v'])} {vector(d - 1)})"
    if k < .96: return f"(global.get $v{R.randrange(2)})"
    if k < .98:
        op, size = R.choice([('load', 16)] * 5 + [(f'load{a}_{s}', 8) for a in ('8x8', '16x4', '32x2') for s in 'su'] + [(f'load{n}_splat', n // 8) for n in (8, 16, 32, 64)] + [('load32_zero', 4), ('load64_zero', 8)])
        return f'(v128.{op} {place(size)} {address()})'
    n = R.choice([8, 16, 32, 64])
    return f'(v128.load{n}_lane {place(n // 8)} {R.randrange(128 // n)} {address()} {vector(d - 1)})'
def value(t, d):
    k = R.random()
    if d == 0 or k < .3: return f'(local.get {R.choice(LOCALS[t])})'
    if t in ('f32', 'f64'):
        if k < .5: return f'({t}.const {R.choice([0.0, 1.5, -3.25, 1e9])})'
        return f"({t}x{'4' if t == 'f32' else '2'}.extract_lane {R.randrange(4 if t == 'f32' else 2)} {vector(d - 1)})"
    if k < .4: return f'({t}.const {integer(int(t[1:]))})'
    if k < .7:
        if t == 'i64': return f'(i64x2.extract_lane {R.randrange(2)} {vector(d - 1)})'
        s = R.choice(['i8x16.extract_lane_s', 'i8x16.extract_lane_u', 'i16x8.extract_lane_s', 'i16x8.extract_lane_u', 'i32x4.extract_lane'])
        return f'({s} {R.randrange(SHAPES[s[:5]][1])} {vector(d - 1)})'
    if k < .8 and t == 'i32': return f'({R.choice(NUMBER)} {vector(d - 1)})'
    return f"({t}.{R.choice(['add', 'xor', 'mul'])} {value(t, d - 1)} {value(t, d - 1)})"
def step(d):
    k = R.random()
    if d and k < .08: return f"(block (br_if 0 {value('i32', 2)}) {body(d - 1)} (br_if 0 {value('i32', 1)}) {body(d - 1)})"
    if d and k < .16: return f"(if {value('i32', 2)} (then {body(d - 1)}) (else {body(d - 1)}))"
    if d and k < .2: return f"(local.set {R.choice(LOCALS['v'])} (block (result v128) (br_if 0 {vector(2)} {value('i32', 1)}) {body(d - 1)} drop {vector(1)}))"
    if k < .24: return f"(local.set {R.choice(LOCALS['v'])} (call $g {value('i32', 1)} {vector(1)} {vector(1)}))"
    if k < .26: return f"(global.set $v{R.randrange(2)} {vector(1)})"
    if k < .32: return f'(v128.store {place(16)} {address()} {vector(1)})'
    if k < .35:
        n = R.choice([8, 16, 32, 64])
        return f'(v128.store{n}_lane {place(n // 8)} {R.randrange(128 // n)} {address()} {vector(1)})'
    if k < .5:
        t = R.choice(['i32', 'i64', 'f32', 'f64'])
        return f'(local.set {R.choice(LOCALS[t])} {value(t, 2)})'
    return f"(local.set {R.choice(LOCALS['v'])} {vector(R.choice([1, 2, 3]))})"
def body(d): return ' '.join(step(d) for _ in range(R.randrange(1, 6)))
def loop(c, n, inside): return f"(local.set {c} (i32.const 0)) (loop {inside} (br_if 0 (i32.lt_u (local.tee {c} (i32.add (local.get {c}) (i32.const 1))) (i32.const {n}))))"
N = len(order)
types = ' '.join('v128' if t == 'v' else t for t in order)
# With many locals before them the slots are too far for one instruction.
pad = 'i32 ' * 4090 if FAR else ''
if FAR:
    LOCALS = {t: [i + 4090 for i in LOCALS[t]] for t in LOCALS}
    N += 4090
total = ' '.join(f"(local.set {N} (v128.xor (i8x16.shuffle 15 0 1 2 3 4 5 6 7 8 9 10 11 12 13 14 (local.get {N}) (local.get {N})) (local.get {i})))" for i in LOCALS['v'])
start = ' '.join(f"(local.set {i} (v128.const {const()}))" for i in LOCALS['v']) + ' ' + ' '.join(f"(local.set {i} (i32.const {integer(32)}))" for i in LOCALS['i32'])
text = f"{loop(N + 1, R.choice([3, 40]), body(2) + ' ' + loop(N + 2, 4, body(1)))} {body(1)}"
saved, LOCALS = LOCALS, {'v': [1, 2, 4], 'i32': [0], 'i64': [3], 'f32': [5], 'f64': [6]}
called = f"(local.set 4 {vector(2)}) {loop(7, 3, body(0))}"
print(f"""(module (memory (export "memory") 1) (global $v0 (mut v128) (v128.const {const()})) (global $x (mut i32) (i32.const 0)) (global $v1 (mut v128) (v128.const {const()}))
 (func $f32x4 (param v128) (result v128) (v128.bitselect (local.get 0) (v128.const i32x4 0 0 0 0) (f32x4.eq (local.get 0) (local.get 0))))
 (func $f64x2 (param v128) (result v128) (v128.bitselect (local.get 0) (v128.const i32x4 0 0 0 0) (f64x2.eq (local.get 0) (local.get 0))))
 (func $g (param i32 v128 v128) (result v128) (local i64 v128 f32 f64 i32) {called.replace('(call $g ', '(call $h ')} (v128.xor (local.get 4) (local.get 1)))
 (func $h (param i32 v128 v128) (result v128) (i32x4.add (local.get 1) (i32x4.replace_lane 1 (local.get 2) (local.get 0))))
 (func (export "f") (result i64 i64) (local {pad}{types} v128 i32 i32)
  {start} {text} {total} (i64x2.extract_lane 0 (local.get {N})) (i64x2.extract_lane 1 (local.get {N}))))""")
