#!/usr/bin/env bash
# Runs the tests for WASI preview 1 of github.com/WebAssembly/wasi-testsuite.
# tests/wasi-suite.sh [part of a name]. RUN is another command to try, such as "wasmtime run". With COMPILE=1, as machine code.
set -euo pipefail
cd "$(dirname "$0")/.."
blood=${BLOOD:-$HOME/.plasma/bin/plasma}; [ -x "$blood" ] || blood=$(command -v "$blood" || echo blood)
commit=de056c60895ff589996da758c91200cda41feebe out=build/wasi-testsuite
if [ "$(git -C "$out" rev-parse HEAD 2>/dev/null)" != $commit ] || [ "$(git -C "$out" rev-parse --show-toplevel)" = "$PWD" ]; then
    git init -q "$out"
    git -C "$out" fetch -q --depth 1 https://github.com/WebAssembly/wasi-testsuite.git $commit
    git -C "$out" checkout -q FETCH_HEAD
fi
"$blood" build blood_wasm.main -o build/blood-wasm
exec python3 - "${1:-}" "${RUN:-build/blood-wasm run${COMPILE:+ --compile}}" <<'P'
import glob, json, os, shutil, subprocess, sys, tempfile
part, run = sys.argv[1], sys.argv[2].split()
if "/" in run[0]: run[0] = os.path.abspath(run[0])
passed = failed = 0
for f in sorted(glob.glob("build/wasi-testsuite/tests/*/testsuite/wasm32-wasip1/*.wasm")):
    name = "/".join([f.split("/")[3], os.path.basename(f)[:-5]])
    if part not in name: continue
    want = f[:-5] + ".json"
    want = json.load(open(want)) if os.path.exists(want) else {}
    with tempfile.TemporaryDirectory() as t:
        cmd = list(run)
        for k, v in want.get("env", {}).items(): cmd += ["--env", f"{k}={v}"]
        if want.get("root"):
            # A fresh copy, as a test that fails leaves files.
            shutil.copytree(os.path.join(os.path.dirname(f), want["root"]), t + "/root", symlinks=True)
            cmd += ["--dir", t + "/root::/"]
        try:
            r = subprocess.run([*cmd, os.path.abspath(f), *want.get("args", [])], capture_output=True, text=True, timeout=20, stdin=subprocess.DEVNULL)
            why = []
            if r.returncode != want.get("exit_code", 0): why.append(f"status {r.returncode}")
            if "stdout" in want and r.stdout != want["stdout"]: why.append(f"printed {r.stdout!r}")
            if why: why.append(r.stderr.strip()[:700])
        except subprocess.TimeoutExpired: why = ["it took too long"]
    if why: failed += 1; print("FAILED:", name, *why)
    else: passed += 1
print(f"{passed} passed, {failed} failed")
sys.exit(failed > 0)
P
