# Speed and memory

`results.csv` has the measurements of 2026-12-29 on an Apple M1 Max with macOS 27.2: processor time in `ms` and memory in `mb`. Other
programs kept the machine busy, with load averages of up to 235 on 10 cores. wasmtime is 52.0.1, wazero is 1.12.0 and wasm3 is
0.5.0. "native C" is the same C compiled by clang.

- `compilers` and `interpreters`: each engine loads the program, does the work once, and then does it again, 16 times for compilers
  and 8 times for interpreters. The time is that of the fastest repetition. The memory is what the process holds after the last one.
- `loading`: whole runs of programs that do nothing, the least of 6. The memory is the most that the process had. wasmtime and wazero
  compile the module on each run here, as their caches are off.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="loading-time-dark.svg">
  <img alt="Processor time of loading compared with wasmtime: blood-wasm takes from 0.06 times for gofmt to 0.37 times for an empty module with the compiler, and from 0.01 to 0.37 times with the interpreter" src="loading-time-light.svg">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="loading-memory-dark.svg">
  <img alt="Most memory while loading compared with wasmtime: blood-wasm uses from 0.11 times for SQLite to 0.22 times for an empty module with the compiler, and from 0.06 to 0.21 times with the interpreter" src="loading-memory-light.svg">
</picture>

To measure again and draw the charts of this page and of the [README](../../README.md), after building the command as
`build/blood-wasm`:

```bash
export SQLITE=path/to/sqlite # a folder with sqlite3.c
python3 tests/speed/warm.py compilers
python3 tests/speed/warm.py interpreters
python3 tests/speed/speed.py start
python3 tests/speed/charts.py new
```

This needs macOS, zig, wat2wasm, wasmtime, wasm3 and wazero, which can also be at `build/wazero`. gofmt is measured if
`tests/wasi.sh` has built it.
