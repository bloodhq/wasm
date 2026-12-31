"""objects.py N: a module, always the same for a number, whose function works with objects, references to functions, and
memories of both kinds of address. Few of its instructions trap, so that much of it runs."""
import random, sys

r = random.Random(int(sys.argv[1]))
NUMBERS = ["i32", "i64", "f64", "v128"]
FIELDS = ["i8", "i16", "i32", "i64", "f64", "v128"]
# Each structure extends the one before it or the first.
structs = [["i32", "ref"]]
parents = [None]
for _ in range(r.randrange(1, 4)):
    p = r.randrange(len(structs))
    parents.append(p)
    structs.append(structs[p] + [r.choice(FIELDS + ["ref"]) for _ in range(r.randrange(1, 5))])
arrays = r.sample(FIELDS, 3) + ["ref"]
REF = "(ref null $s0)"

def under(k, p):
    while k is not None and k != p: k = parents[k]
    return k == p
def storage(t): return REF if t == "ref" else t
def number(t):
    if t == "v128": return f"(i64x2.splat {number('i64')})"
    if t == "f64": return f"(f64.const {r.randrange(-50, 50) / 4})"
    return f"({t}.const {r.choice([0, 1, 2, 3, 7, 100, 255, 256, 65535, -1, r.randrange(-2**31, 2**31)])})"
def unpacked(t): return "i32" if t in ("i8", "i16") else t

def value(t, d):
    """An expression of a type; d is how deep it may go."""
    if d <= 0 or r.random() < 0.2:
        if t == "ref": return r.choice(["(local.get $r0)", "(local.get $r1)", "(global.get $g)"])
        return r.choice([number(t), f"(local.get ${t}0)", f"(local.get ${t}1)"])
    e = lambda x: value(x, d - 1)
    if t == "ref":
        k = r.randrange(9)
        if k < 3: return new(d - 1)
        if k == 3: return f"(table.get $t (i32.and {e('i32')} (i32.const 7)))"
        if k == 4: return f"(select (result {REF}) {e('ref')} {e('ref')} {e('i32')})"
        if k == 5: return cast(d - 1, lambda s: f"(ref.cast (ref $s{s}) (local.get $c))", "(local.get $c)")
        if k == 6: return f"(call_ref $make {e('i32')} {e('ref')} (ref.func {r.choice(['$one', '$two'])}))"
        return read("ref", d)
    k = r.randrange(6)
    if k < 3: return read(t, d)
    if t == "i32":
        return r.choice([
            lambda: f"(ref.is_null {e('ref')})", lambda: f"(ref.eq {e('ref')} {e('ref')})",
            lambda: f"(ref.test (ref {r.choice(['', 'null '])}$s{r.randrange(len(structs))}) {e('ref')})",
            lambda: f"(i32.{r.choice(['add', 'sub', 'mul', 'xor', 'lt_s', 'shr_u'])} {e('i32')} {e('i32')})",
            lambda: f"(i31.get_{r.choice('su')} (ref.i31 {e('i32')}))",
            lambda: f"(i32.load{r.choice(['', '8_s', '16_u'])} {r.choice(['$m0', '$m1'])} offset={r.randrange(9)} (i32.and {e('i32')} (i32.const 1023)))",
            lambda: f"(i32.load{r.choice(['', '8_u', '16_s'])} $m2 offset={r.randrange(9)} (i64.and {e('i64')} (i64.const 1023)))",
            lambda: f"(i32.wrap_i64 {e('i64')})",
            lambda: f"(ref.test (ref i31) (any.convert_extern (extern.convert_any {r.choice([e('ref'), '(ref.i31 ' + e('i32') + ')'])})))",
        ])()
    if t == "i64":
        return r.choice([
            lambda: f"(i64.{r.choice(['add', 'sub', 'mul', 'xor', 'rotl'])} {e('i64')} {e('i64')})",
            lambda: f"(i64.extend_i32_{r.choice('su')} {e('i32')})", lambda: f"(i64x2.extract_lane {r.randrange(2)} {e('v128')})",
            lambda: f"(i64.load $m2 (i64.and {e('i64')} (i64.const 1023)))",
        ])()
    if t == "f64": return f"(f64.{r.choice(['add', 'sub', 'min', 'max'])} {e('f64')} (f64.convert_i32_s {e('i32')}))"
    return f"(i64x2.{r.choice(['add', 'sub'])} {e('v128')} (i64x2.splat {e('i64')}))"

def new(d):
    s = r.randrange(len(structs))
    if r.random() < 0.2: return f"(struct.new_default $s{s})"
    return f"(struct.new $s{s} {' '.join(value(unpacked(f), d) for f in structs[s])})"

def cast(d, yes, no):
    """Whether the object is of a type decides."""
    s = r.randrange(len(structs))
    return f"(if (result {REF}) (ref.test (ref $s{s}) (local.tee $c {value('ref', d)})) (then {yes(s)}) (else {no}))"

def read(t, d):
    """From a structure or array, with 0 or null if there is none."""
    e = lambda x: value(x, d - 1)
    none = {"ref": "(ref.null $s0)", "v128": "(v128.const i64x2 0 0)"}.get(t, f"({t}.const 0)")
    typ = storage(t)
    if r.random() < 0.5:
        found = [(s, i) for s, fs in enumerate(structs) for i, f in enumerate(fs) if unpacked(f) == t]
        if found:
            s, i = r.choice(found)
            how = "struct.get" + (r.choice(["_s", "_u"]) if structs[s][i] in ("i8", "i16") else "")
            if r.random() < 0.5:
                return f"(if (result {typ}) (ref.test (ref $s{s}) (local.tee $c {e('ref')})) (then ({how} $s{s} {i} (ref.cast (ref $s{s}) (local.get $c)))) (else {none}))"
            return f"(block $no (result {typ}) (block $yes (result (ref $s{s})) (drop (br_on_cast $yes {REF} (ref $s{s}) {e('ref')})) (br $no {none})) ({how} $s{s} {i}))"
    found = [a for a, f in enumerate(arrays) if unpacked(f) == t]
    if not found: return none
    a = r.choice(found)
    how = "array.get" + (r.choice(["_s", "_u"]) if arrays[a] in ("i8", "i16") else "")
    return f"({how} $a{a} (local.get $a{a}) (i32.rem_u {e('i32')} (array.len (local.get $a{a}))))"

def statement(d, loops):
    e = lambda x: value(x, r.randrange(1, 4))
    a = r.randrange(len(arrays))
    n = f"(array.len (local.get $a{a}))"
    k = r.randrange(16)
    if k == 0: return f"(local.set $r{r.randrange(2)} {e('ref')})"
    if k == 1: return f"(global.set $g {e('ref')})"
    if k == 2: return f"(table.set $t (i32.and {e('i32')} (i32.const 7)) {e('ref')})"
    if k in (3, 4):
        s = r.randrange(len(structs)); i = r.randrange(len(structs[s]))
        return f"(if (ref.test (ref $s{s}) (local.tee $c {e('ref')})) (then (struct.set $s{s} {i} (ref.cast (ref $s{s}) (local.get $c)) {e(unpacked(structs[s][i]))})))"
    if k in (5, 6): return f"(array.set $a{a} (local.get $a{a}) (i32.rem_u {e('i32')} {n}) {e(unpacked(arrays[a]))})"
    if k == 7: return f"(array.fill $a{a} (local.get $a{a}) (i32.const {r.randrange(3)}) {e(unpacked(arrays[a]))} (i32.const {r.randrange(3)}))"
    if k == 8: return f"(array.copy $a{a} $a{a} (local.get $a{a}) (i32.const {r.randrange(2)}) (local.get $a{a}) (i32.const {r.randrange(2)}) (i32.const {r.randrange(4)}))"
    if k == 9:
        if r.random() < 0.3: return f"(local.set $a{a} (array.new_fixed $a{a} 5 {' '.join(e(unpacked(arrays[a])) for _ in range(5))}))"
        return f"(local.set $a{a} (array.new $a{a} {e(unpacked(arrays[a]))} (i32.const {r.randrange(5, 40)})))"
    if k == 10:
        m = r.choice(["$m0", "$m1"])
        return f"(i32.store{r.choice(['', '8', '16'])} {m} (i32.and {e('i32')} (i32.const 1023)) {e('i32')})"
    if k == 11: return f"(i64.store $m2 (i64.and {e('i64')} (i64.const 1023)) {e('i64')})"
    if k == 12 and d > 0 and loops < 2:
        i = f"$n{loops}"
        return f"(local.set {i} (i32.const {r.randrange(2, 30)}))\n(loop $l{loops}\n{body(d - 1, loops + 1)}\n(br_if $l{loops} (local.tee {i} (i32.sub (local.get {i}) (i32.const 1)))))"
    if k == 13 and d > 0: return f"(if {e('i32')} (then\n{body(d - 1, loops)}) (else\n{body(d - 1, loops)}))"
    t = r.choice(NUMBERS)
    return f"(local.set ${t}{r.randrange(2)} {e(t)})"

def body(d, loops): return "\n".join(statement(d, loops) for _ in range(r.randrange(2, 7)))

types = "\n".join(
    f"(type $s{k} (sub {'' if parents[k] is None else f'$s{parents[k]}'} (struct {' '.join(f'(field (mut {storage(f)}))' for f in fs)})))" for k, fs in enumerate(structs))
types += "\n" + "\n".join(f"(type $a{k} (array (mut {storage(f)})))" for k, f in enumerate(arrays))
first = "\n".join(f"(local.set $a{k} (array.new_default $a{k} (i32.const {r.randrange(5, 20)})))" for k in range(len(arrays)))
locals_ = " ".join(f"(local ${t}{i} {t})" for t in NUMBERS for i in range(2)) + f" (local $r0 {REF}) (local $r1 {REF}) (local $c {REF}) (local $n0 i32) (local $n1 i32) "
locals_ += " ".join(f"(local $a{k} (ref $a{k}))" for k in range(len(arrays)))
print(f"""(module
(rec
{types}
(type $make (func (param i32 {REF}) (result {REF}))))
(memory $m0 (export "m") 1 1) (memory $m1 1 1) (memory $m2 i64 1 1)
(global $g (mut {REF}) (struct.new_default $s{len(structs) - 1}))
(table $t 8 {REF})
(elem declare func $one $two)
(func $one (type $make) (struct.new $s0 (local.get 0) (local.get 1)))
(func $two (type $make) (if (result {REF}) (local.get 0) (then (local.get 1)) (else (struct.new_default $s0))))
(func (export "f") (param $x i32) (result i32 i64 f64 i64 i32)
{locals_}
{first}
(local.set $i320 (local.get $x))
{body(3, 0)}
(local.get $i320) (local.get $i640) (local.get $f640) (i64x2.extract_lane 1 (local.get $v1280)) (call $sum (local.get $r0) (i32.const 20)))
(func $sum (param $r {REF}) (param $n i32) (result i32) (local $s i32)
(block $end (loop $l
(br_if $end (i32.eqz (local.get $n)))
(local.set $n (i32.sub (local.get $n) (i32.const 1)))
(local.set $s (i32.mul (i32.const 31) (i32.add (local.get $s) (struct.get $s0 0 (br_on_null $end (local.get $r))))))
(local.set $r (struct.get $s0 1 (local.get $r)))
(br $l)))
(local.get $s)))""")
