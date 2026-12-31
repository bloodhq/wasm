"""atomics.py N: a module, always the same for a number, whose function uses atomic instructions on a shared memory, one that
isn't shared and one with 64-bit addresses. Now and then an address is no multiple of the size or out of bounds."""
import random, sys

r = random.Random(int(sys.argv[1]))
SIZES = [("i32", "", 4), ("i64", "", 8), ("i32", "8", 1), ("i32", "16", 2), ("i64", "8", 1), ("i64", "16", 2), ("i64", "32", 4)]
MEMORIES = [("$m0", "i32"), ("$m1", "i32"), ("$m2", "i64")]
trap = r.random() < 0.3

def number(t): return f"({t}.const {r.choice([0, 1, 2, 255, 256, 65535, -1, r.randrange(-2**31, 2**31)])})"
def place(wide, size, d):
    a = value(wide, d - 1)
    if trap and r.random() < 0.03: return a
    return f"({wide}.and {a} ({wide}.const {0xff & -size}))"
def value(t, d):
    if d <= 0: return r.choice([number(t), f"(local.get ${t}0)", f"(local.get ${t}1)"])
    k = r.randrange(8)
    if k == 0: return f"({t}.{r.choice(['add', 'mul', 'xor', 'rotl'])} {value(t, d - 1)} {value(t, d - 1)})"
    if k == 1: return "(i32.wrap_i64 " + value("i64", d - 1) + ")" if t == "i32" else "(i64.extend_i32_u " + value("i32", d - 1) + ")"
    m, wide = r.choice(MEMORIES)
    if k == 2 and t == "i32": return f"(memory.atomic.notify {m} {place(wide, 4, d)} {value('i32', d - 1)})"
    _, n, size = r.choice([s for s in SIZES if s[0] == t])
    at = f"{m} offset={size * r.randrange(4) if r.random() < 0.97 or not trap else r.randrange(9)} {place(wide, size, d)}"
    u = "_u" if n else ""
    if k < 5: return f"({t}.atomic.load{n}{u} {at})"
    if k == 5: return f"({t}.atomic.rmw{n}.cmpxchg{u} {at} {value(t, d - 1)} {value(t, d - 1)})"
    return f"({t}.atomic.rmw{n}.{r.choice(['add', 'sub', 'and', 'or', 'xor', 'xchg'])}{u} {at} {value(t, d - 1)})"
def statement(d, loops):
    k = r.randrange(8)
    if k < 2:
        t, n, size = r.choice(SIZES)
        m, wide = r.choice(MEMORIES)
        return f"({t}.atomic.store{n} {m} offset={size * r.randrange(4)} {place(wide, size, 2)} {value(t, 2)})"
    if k == 2: return "(atomic.fence)"
    if k == 3 and d > 0 and loops < 2:
        i = f"$n{loops}"
        return f"(local.set {i} (i32.const {r.randrange(2, 30)}))\n(loop $l{loops}\n{body(d - 1, loops + 1)}\n(br_if $l{loops} (local.tee {i} (i32.sub (local.get {i}) (i32.const 1)))))"
    if k == 4 and d > 0: return f"(if {value('i32', 2)} (then\n{body(d - 1, loops)}) (else\n{body(d - 1, loops)}))"
    t = r.choice(["i32", "i64"])
    return f"(local.set ${t}{r.randrange(2)} {value(t, 3)})"
def body(d, loops): return "\n".join(statement(d, loops) for _ in range(r.randrange(2, 7)))

print(f"""(module
(memory $m0 (export "m") 1 2 shared) (memory $m1 1 1) (memory $m2 i64 1 2 shared)
(func (export "f") (param $x i32) (result i32 i64 i32 i64)
(local $i320 i32) (local $i321 i32) (local $i640 i64) (local $i641 i64) (local $n0 i32) (local $n1 i32)
(local.set $i320 (local.get $x))
{body(3, 0)}
(local.get $i320) (local.get $i640) (local.get $i321) (local.get $i641)))""")
