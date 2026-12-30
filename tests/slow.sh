#!/usr/bin/env bash
# Runs small modules that are made to take long, each with a time limit of 2 seconds, and checks that they end by then.
# With COMPILE=1, as machine code.
set -euo pipefail
cd "$(dirname "$0")/.."
blood=${BLOOD:-$(command -v blood || echo "$HOME/.blood/bin/blood")}
"$blood" build blood_wasm.main ${TARGET:+--target "$TARGET"} -o build/blood-wasm
python3 tests/slow/generate.py build/slow
exec python3 - <<'P'
import glob, os, subprocess, sys, time
failed = 0
for f in sorted(glob.glob("build/slow/*.wasm")):
    start = time.monotonic()
    try: r = subprocess.run([*os.environ.get("RUN", "").split(), "build/blood-wasm", "run", *(["--compile"] if os.environ.get("COMPILE") else []), "--timeout", "2", f], capture_output=True, text=True, timeout=20)
    except subprocess.TimeoutExpired: r = None
    took = time.monotonic() - start
    # A second more, as other programs use this machine too.
    ok = r and took < 3 and (r.returncode == 0 or "the time is up" in r.stderr)
    failed += not ok
    print("ok:" if ok else "FAILED:", os.path.basename(f)[:-5], f"{took:.2f} s", r and r.stderr.split("\n")[0])
sys.exit(failed > 0)
P
