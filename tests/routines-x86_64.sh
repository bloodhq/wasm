#!/usr/bin/env bash
# Assembles tests/routines-x86_64.s and prints FRAME and the places of its labels, for wasm/x86_64.blood. It needs clang.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p build
clang --target=x86_64-linux-gnu -c tests/routines-x86_64.s -o build/routines.o
python3 - build/routines.o <<'END'
import struct, sys
b = open(sys.argv[1], "rb").read()
at, = struct.unpack_from("<Q", b, 0x28)
n, names = struct.unpack_from("<HH", b, 0x3c)
sections = [struct.unpack_from("<IIQQQQIIQQ", b, at + i * 64) for i in range(n)]
def name(table, i): return b[table[4] + i:b.index(b"\0", table[4] + i)].decode()
code = b""
for s in sections:
    if name(sections[names], s[0]) == ".text": code = b[s[4]:s[4] + s[5]]
    if name(sections[names], s[0]).startswith(".rela") and s[5]: sys.exit("it has relocations")
for s in sections:
    if s[1] != 2: continue
    found = []
    for i in range(s[5] // 24):
        x = struct.unpack_from("<IBBHQQ", b, s[4] + i * 24)
        if x[0]: found.append((x[4], name(sections[s[6]], x[0])))
    for v, k in sorted(found):
        if k in ("leave_start", "leave", "deep", "copy", "fill", "entry"): print("priv const AT_%s: u64 = %d" % (k.upper(), v))
print("const FRAME: [u8; %d] = [" % len(code))
rows = [code[i:i + 20] for i in range(0, len(code), 20)]
print(",\n".join("    " + ", ".join("0x%02x" % x for x in r) for r in rows))
print("]")
END
