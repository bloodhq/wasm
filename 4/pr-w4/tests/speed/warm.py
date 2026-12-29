#!/usr/bin/env python3
"""Compares engines on programs that are loaded and warm: the processor time of the work alone, and the memory held after it.

warm.py interpreters|compilers [part of a program's name]. It needs macOS, zig, and SQLITE set to a folder with sqlite3.c for SQLite.
Every engine loads the program and does the work once. Then the engines take turns doing it ROUNDS times (10), each in the
process that it already has, and the least processor time of a turn counts. Memory is the footprint that macOS gives for the
process after the last turn, as in Activity Monitor. wasmtime and wazero's compiler get code that was compiled before.
wasm3 can't read newer instructions, so its programs are compiled for WebAssembly 1.
It writes build/speed/warm-interpreters.json or warm-compilers.json too.
"""
import ctypes, json, os, shutil, subprocess, sys, time
here = os.path.dirname(os.path.abspath(__file__)); top = os.path.dirname(os.path.dirname(here)); out = top + "/build/speed"
os.makedirs(out, exist_ok=True)
rounds = int(os.environ.get("ROUNDS", 10)); lite = os.environ.get("SQLITE")
which = sys.argv[1] if len(sys.argv) > 1 else ""
if which not in ("interpreters", "compilers"): sys.exit(__doc__)

libc = ctypes.CDLL(None)
class Base(ctypes.Structure): _fields_ = [("numer", ctypes.c_uint32), ("denom", ctypes.c_uint32)]
base = Base(); libc.mach_timebase_info(ctypes.byref(base))
def usage(pid):
    """Processor time in ms, and the footprint in MB: fields of rusage_info_v4 in sys/resource.h."""
    b = (ctypes.c_uint64 * 64)()
    if libc.proc_pid_rusage(pid, 4, b): raise OSError("proc_pid_rusage")
    f = b[2:]
    return (f[0] + f[1]) * base.numer / base.denom / 1e6, f[7] / (1 << 20)

def build(to, *how):
    how = [*how, "-O2", "-w", here + "/speed.c", "-o", to]
    if "sqlite" in to: how += ["-DWITH_SQLITE", "-I" + lite, lite + "/sqlite3.c", "-DSQLITE_THREADSAFE=0", "-DSQLITE_OMIT_LOAD_EXTENSION", "-DSQLITE_OMIT_WAL"]
    key = " ".join(how) + str(os.path.getmtime(here + "/speed.c"))
    if os.path.exists(to) and os.path.exists(to + ".key") and open(to + ".key").read() == key: return
    subprocess.run(how, check=True); open(to + ".key", "w").write(key)
for m in ["warm", "warm-sqlite"] if lite else ["warm"]:
    build(f"{out}/{m}.wasm", "zig", "cc", "-target", "wasm32-wasi", "-s"); build(f"{out}/{m}-mvp.wasm", "zig", "cc", "-target", "wasm32-wasi", "-mcpu=mvp", "-s"); build(f"{out}/{m}", "clang")

wazero = shutil.which("wazero") or top + "/build/wazero"
ours = top + "/build/blood-wasm"
def precompiled(target):
    def command(m):
        to = f"{m}.{target or 'native'}.cwasm"
        subprocess.run(["wasmtime", "compile", *(["--target", target] if target else []), m, "-o", to], check=True)
        return ["wasmtime", "run", *(["--target", target] if target else []), "--allow-precompiled", to]
    return command
engines = {
    "interpreters": {
        "blood-wasm": lambda m: [ours, "run", m],
        "wasm3": lambda m: ["wasm3", m[:-5] + "-mvp.wasm"],
        "wasmtime, Pulley": precompiled("pulley64"),
        "wazero": lambda m: [wazero, "run", "-interpreter", m],
    },
    "compilers": {
        "blood-wasm": lambda m: [ours, "run", "--compile", m],
        "wasmtime": precompiled(""),
        "wazero": lambda m: [wazero, "run", "-cachedir", out + "/wazero-cache", m],
        "native C": lambda m: [m[:-5]],
    },
}[which]
jobs = [("calls", "32"), ("sieve", "3"), ("matrix", "10"), ("sha256", "10000")] + ([("sqlite", "5000")] if lite else [])
if len(sys.argv) > 2: jobs = [j for j in jobs if sys.argv[2] in j[0]]

results = []
print("load averages:", *("%.0f" % x for x in os.getloadavg()), flush=True)
for name, count in jobs:
    m = out + ("/warm-sqlite.wasm" if name == "sqlite" else "/warm.wasm"); running = {}
    try:
        for e, command in engines.items():
            c = command(m)
            if not shutil.which(c[0]): print(f"{e} isn't installed"); continue
            if e == "wazero" and which == "compilers": subprocess.run([*c, name, "1"], check=True, capture_output=True) # fills its cache
            running[e] = subprocess.Popen([*c, name, count, "warm"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        said = {e: p.stdout.readline() for e, p in running.items()}
        if len(set(said.values())) > 1 or b"" in said.values(): sys.exit(f"{name}: the answers differ: {said}")
        turns = {e: [] for e in running}
        for _ in range(rounds):
            for e, p in running.items():
                time.sleep(0.005); before = usage(p.pid)
                p.stdin.write(b"\n"); p.stdin.flush()
                if p.stdout.readline() != said[e]: sys.exit(f"{name}: {e} gave another answer")
                time.sleep(0.005); after = usage(p.pid)
                turns[e].append(after[0] - before[0])
        for e, p in running.items():
            ms = sorted(turns[e])
            row = dict(program=name, engine=e, ms=ms[0], median=ms[len(ms) // 2], mb=usage(p.pid)[1])
            results.append(row)
            print(f"{name:8} {e:18} {row['ms']:8.1f} ms (median {row['median']:.1f}) {row['mb']:7.1f} MB", flush=True)
    finally:
        for p in running.values(): p.kill(); p.wait()
json.dump(results, open(f"{out}/warm-{which}.json", "w"), indent=1)
