# Modules that try to get out

`tests/attack.sh [FROM] [COUNT]` runs what is here interpreted, as machine code, as machine code that checks itself, and in V8, and
compares the results and the memories. It works on x86-64, and in qemu for arm64 (see the main README).

- `cases`: written by hand. Memories that grow while values are in registers, memories of 0 pages, bulk memory at the edges, tables
  that change between calls, values with a dirty upper half as addresses and indices, many parameters and results.
- `findings`: what once did something else than V8. In the `float_local_join` ones a local lost its value where branches meet, in the
  x86-64 compiler before it was finished.
- `gen`: generators, each with a seed. `many.py` writes the modules of many seeds at once.
  - `attack.py`: loops, tables of jumps, calls and accesses near the memory's end.
  - `jval.py`: branches out of loops and blocks that carry values.
  - `mvrand.py`: blocks and functions with several parameters and results.
  - `narrowstress.py`: 32-bit addresses in registers and slots whose upper half has something else.
  - `dynarith.py`: every arithmetic instruction with every pair of edge values, from memory. It has no seed.

`findings/nan_minmax.wat` is not compared. `min` and `max` of a NaN with a payload give another NaN in the interpreter, in machine
code and in V8, which WebAssembly allows. `copysign` makes the sign visible, so a module can tell the three apart.
