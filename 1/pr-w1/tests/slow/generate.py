# Writes small modules that take long to compile or to run where the work isn't in proportion to the size.
# python3 generate.py FOLDER
import os, sys

def leb(n):
    out = b""
    while True:
        n, b = n >> 7, n & 127
        if n == 0: return out + bytes([b])
        out += bytes([b | 128])
def section(i, items): body = leb(len(items)) + b"".join(items); return bytes([i]) + leb(len(body)) + body
def sized(b): return leb(len(b)) + b
def module(types, bodies, memory=False):
    m = b"\0asm\1\0\0\0" + section(1, types) + section(3, [b"\0"] * len(bodies))
    if memory: m += section(5, [b"\0\1"])
    m += section(7, [sized(b"_start") + b"\0" + leb(len(bodies) - 1)])
    return m + section(10, [sized(b) for b in bodies])

NONE = b"\x60\0\0"
KINDS = [b"\x7f", b"\x7e", b"\x7d", b"\x7c"]
def kinds(n, length): return b"".join(KINDS[n >> 2 * i & 3] for i in range(length))
# Calls function 0 a million times.
LOOP = b"\x01\x01\x7f\x03\x40\x10\0\x20\0\x41\x01\x6a\x22\0\x41\xc0\x84\x3d\x48\x0d\0\x0b\x0b"
modules = {
    # Each type has to be compared with those before it.
    "types": module([NONE] + [b"\x60" + leb(9) + kinds(i, 9) + b"\0" for i in range(200_000)], [b"\0\x0b"]),
    # Many blocks above a high stack.
    "blocks": module([NONE], [b"\0" + b"\x41\0" * 60_000 + b"\x03\x40\x0b" * 300_000 + b"\x1a" * 60_000 + b"\x0b"]),
    # Functions of nine bytes with 50,000 locals each.
    "locals": module([NONE], [b"\x01" + leb(50_000) + b"\x7f\x0b"] * 100_000),
    # A loop that calls such a function a million times.
    "frames": module([NONE], [b"\x01" + leb(50_000) + b"\x7f\x0b", LOOP]),
    # A loop that calls a long function without a branch a million times.
    "straight": module([NONE], [b"\x01\x01\x7f" + b"\x20\0\x41\x07\x6c\x21\0" * 300_000 + b"\x0b", LOOP]),
    # An endless loop around memory.grow, which the caller answers.
    "grow": module([NONE], [b"\0\x03\x40\x41\0\x40\0\x1a\x0c\0\x0b\x0b"], memory=True),
    # Branches that each have 1,000 values.
    "results": module([NONE, b"\x60\0" + leb(1000) + b"\x7f" * 1000], [b"\0" + b"\x02\x01" + b"\x41\0" * 1000 + (b"\x41\0\x0d\0") * 200_000 + b"\x0b" + b"\x1a" * 1000 + b"\x0b"]),
}
os.makedirs(sys.argv[1], exist_ok=True)
for name, m in modules.items(): open(f"{sys.argv[1]}/{name}.wasm", "wb").write(m)
