#!/usr/bin/env python3
"""Compares blood-wasm with other engines on a few small programs: processor time, and the most memory a run took.

It needs zig and wat2wasm. An engine that isn't installed is left out; wazero is also looked for in build/. SQLITE names a folder with
sqlite3.c, without which SQLite isn't measured. Times are processor time, the least of ROUNDS runs (5), as the machine may be busy.
speed.py [part of a row's name]: only those rows. `speed.py start` measures loading alone and writes build/speed/loading.json too.
"""
import json, os, resource, shutil, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__)); top = os.path.dirname(os.path.dirname(here)); out = top + "/build/speed"
os.makedirs(out, exist_ok=True)
rounds = int(os.environ.get("ROUNDS", 5)); sqlite = os.environ.get("SQLITE")

def build(to, *how, lite=False):
    how = [*how, "-O2", "-w", here + "/speed.c", "-o", to]
    if lite: how += ["-DWITH_SQLITE", "-I" + sqlite, sqlite + "/sqlite3.c", "-DSQLITE_THREADSAFE=0", "-DSQLITE_OMIT_LOAD_EXTENSION", "-DSQLITE_OMIT_WAL"]
    if os.path.exists(to) and os.path.exists(to + ".key") and open(to + ".key").read() == " ".join(how): return
    if os.path.exists(to): os.remove(to)
    open(to + ".key", "w").write(" ".join(how))
    builds.append(subprocess.Popen(how))
builds = []
wasm, lite = out + "/speed.wasm", out + "/sqlite.wasm"
native = {wasm: out + "/speed", lite: out + "/sqlite"}
zig = ["zig", "cc", "-target", "wasm32-wasi", "-s"]
build(wasm, *zig); build(native[wasm], "clang")
if sqlite: build(lite, *zig, lite=True); build(native[lite], "clang", lite=True)
if any([b.wait() for b in builds]): sys.exit("the build failed")
empty = out + "/empty.wasm"
subprocess.run(["wat2wasm", "-", "-o", empty], input=b'(module (memory (export "memory") 1) (func (export "_start")))', check=True)
gofmt = top + "/build/wasi/bin/gofmt.wasm" # tests/wasi.sh makes it

wazero = shutil.which("wazero") or top + "/build/wazero"
engines = {
    "blood-wasm, interpreter": [top + "/build/blood-wasm", "run"],
    "blood-wasm, compiler": [top + "/build/blood-wasm", "run", "--compile"],
    "wazero, interpreter": [wazero, "run", "-interpreter"],
    "wazero, compiler": [wazero, "run"],
    "wasmtime": ["wasmtime", "run", "-C", "cache=n"],
}
engines = {k: v for k, v in engines.items() if shutil.which(v[0])}
jobs = [("calls", [wasm, "calls", "35"]), ("sieve", [wasm, "sieve", "10"]), ("matrix", [wasm, "matrix", "30"]), ("sha256", [wasm, "sha256", "40000"]), ("start: the module of the four above, 23 KB", [wasm])]
if sqlite: jobs += [("sqlite", [lite, "sqlite", "10000"]), ("start: SQLite, 1 MB", [lite])]
if os.path.exists(gofmt): jobs.append(("start: gofmt, 4.8 MB", [gofmt]))
jobs.append(("start: an empty module", [empty]))

if len(sys.argv) > 1: jobs = [j for j in jobs if sys.argv[1] in j[0]]

def once(cmd):
    """Processor time in ms, the most memory in MB, and what it printed."""
    p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    text = p.stdout.read(); p.stderr.read()
    _, status, use = os.wait4(p.pid, 0); p.returncode = status
    if status: return None
    return (use.ru_utime + use.ru_stime) * 1000, use.ru_maxrss / (1 << 20 if sys.platform == "darwin" else 1 << 10), text

print("load averages:", *("%.0f" % x for x in os.getloadavg()))
names = [*engines, "native"]
print("| Program | " + " | ".join(names) + " |\n|---|" + "---|" * len(names))
loading = []
for name, args in jobs:
    all = {n: [] for n in names}
    for _ in range(rounds):
        for n in names:
            if n == "native":
                if args[0] not in native: continue
                r = once([native[args[0]], *args[1:]])
            else: r = once([*engines[n], *args])
            if r: all[n].append(r)
    if name.startswith("start: "): loading += [dict(program=name[7:], engine=n, ms=min(r[0] for r in rs), mb=min(r[1] for r in rs)) for n, rs in all.items() if rs]
    said = {r[2] for rs in all.values() for r in rs}
    cells = [f"{min(r[0] for r in rs):.0f} ms, {min(r[1] for r in rs):.0f} MB" if rs else "" for rs in all.values()]
    print(f"| {name} | " + " | ".join(cells) + " |" + ("" if len(said) == 1 else f"  <- they differ: {said}"), flush=True)
if loading: json.dump(loading, open(out + "/loading.json", "w"), indent=1)
