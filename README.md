# wasm

A WebAssembly runtime written in Blood: a package for other Blood programs, and a command that runs `.wasm` files.

The runtime is an interpreter, with a compiler to machine code for arm64 Macs and for Linux on arm64 and x86-64 as an option. It runs WebAssembly 3.0, which has
SIMD, tail calls, exceptions, garbage-collected objects, 64-bit addresses and several memories, [custom page
sizes](https://github.com/WebAssembly/custom-page-sizes) and the atomic instructions and shared memories of
[threads](https://github.com/WebAssembly/threads). It started as a copy of `src/wasm` in the Blood port of PocketOne, branch `bloodbase`, commit
`d09aaeb4285ab82bcccdc24aaea780e81a95f140`.

The charts compare it with other engines on five small programs that are already loaded, on an Apple M1 Max on 2026-12-29. With the
compiler, blood-wasm takes 0.88 to 1.06 times as long as wasmtime. When running SQLite, blood-wasm uses 9.5 MB and wasmtime uses 4.8 MB; on
the other four programs blood-wasm uses less. With the interpreter, it takes 0.83 to 2.32 times as long as wasm3 and uses 0.07 to 0.20 times
the memory.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="tests/speed/compilers-time-dark.svg">
  <img alt="Processor time of the compilers compared with wasmtime: blood-wasm takes from 0.88 times for SHA-256 to 1.06 times for the prime sieve, and wazero from 1.16 to 2.58 times" src="tests/speed/compilers-time-light.svg">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="tests/speed/compilers-memory-dark.svg">
  <img alt="Memory of the compilers compared with wasmtime: blood-wasm uses from 0.59 times for recursive calls to 1.98 times for SQLite, and wazero from 9.43 to 12.36 times" src="tests/speed/compilers-memory-light.svg">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="tests/speed/interpreters-time-dark.svg">
  <img alt="Processor time of the interpreters compared with wasm3: blood-wasm takes from 0.83 times for recursive calls to 2.32 times for the prime sieve, wasmtime with Pulley from 1.38 to 5.41 times and wazero from 4.59 to 13.34 times" src="tests/speed/interpreters-time-light.svg">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="tests/speed/interpreters-memory-dark.svg">
  <img alt="Memory of the interpreters compared with wasm3: blood-wasm uses from 0.07 times for recursive calls to 0.20 times for SQLite, wasmtime with Pulley from 0.19 to 0.25 times and wazero from 1.97 to 5.16 times" src="tests/speed/interpreters-memory-light.svg">
</picture>

[tests/speed](tests/speed/README.md) has the measurements, the time that loading takes, and how to run them again.

## Install

There are two packages: `wasm` is the runtime, and `wasi` runs whole programs. Install the ones you use.

### Command line

```bash
blood pkg add github:bloodhq/wasm@v0.1.0 --path wasm
blood pkg add github:bloodhq/wasm@v0.1.0 --name wasi --path wasi --caps Clock,Fs,Random,Stdio --allow-ffi
```

This adds the packages to `package.blood` and records the exact commits in `package.lock`.

### By hand

Add this to `package.blood`:

```blood
deps: [
    Dep {
        name: "wasm"
        source: .Git {
            url: "https://github.com/bloodhq/wasm.git"
            tag: "v0.1.0"
            path: "wasm"
        }
    }
    Dep {
        name: "wasi"
        source: .Git {
            url: "https://github.com/bloodhq/wasm.git"
            tag: "v0.1.0"
            path: "wasi"
        }
        caps: [.Clock, .Fs, .Random, .Stdio]
        allow_ffi: true
    }
]
```

Then run `blood pkg lock`.

## Use

### The package `wasm`

It needs no capabilities: it reads no files and has no clock. The caller gives it the module's bytes and answers its events.

```blood
/// Calls the function "add" of a module.
fn add(file: [u8], a: u32, b: u32) -> Result<u32, str> fails { wasm.Bad } {
    let s = wasm.Store {}
    let m = s.add_module(wasm.compile(file, 1000)?)
    let (inst, trap) = s.instantiate(m, [])
    if trap != 0 { return .Err(wasm.trap_text(trap)) }
    let .Some(.Function(f)) = s.exported(inst, "add") else { return .Err("there is no function add") }
    let .Some(t) = s.begin(f) else { return .Err("the instance is closed") }
    t.stack[0] = a.to_u64()
    t.stack[1] = b.to_u64()
    let out: Result<u32, str> = loop {
        match s.run(mut t) {
            .Done => break .Ok(t.stack[0].to_u32())
            .Trap(why) => break .Err(wasm.trap_text(why))
            .Tick => {} // Look at the time here to stop a call that takes too long.
            .Memory(_) => break .Err("the memory is in use")
            .Thrown(_) => break .Err("an exception that nothing caught")
            .Host { .. } | .Grow { .. } | .Wait { .. } | .Notify { .. } => break .Err("it has no imports and no memory")
        }
    }
    s.finish(mut t)
    out
}
```

A module's imports are given to `instantiate`, and a call of one stops `run` with `Event.Host`: the caller does what the
function does, writes its result to the task's stack, and calls `run` again. [wasi/run.blood](wasi/run.blood) is a whole example.

`s.take_memory(d)` gives the caller a memory's bytes without copying them, for example so that a script can use them as an
`ArrayBuffer`. `s.put_memory(d, move bytes)` puts them back. Code that needs them in between stops with `Event.Memory`, and
`grow_memory` refuses. [tests/other/main.blood](tests/other/main.blood) takes them whenever the module isn't running.

The runtime has both forms of exceptions: `try_table` with `throw_ref`, and the older `try`, `catch`, `delegate` and `rethrow`.
`Event.Thrown` has the number of an exception that nothing caught. `s.exception(x)` gives its place in `s.exceptions`, with its
tag and its values, until `finish`. `s.hold(x)` keeps it longer, until `s.release(x)`. A host's function throws with
`s.throw(mut t, x)` instead of writing a result, where `x` comes from `s.new_exception(tag, values)`. That returns false if
nothing catches it. A tag for an import comes from an instance that exports it, or from `s.tag_alone(params)`.

Structures and arrays are in the store's heap, which may take `s.heap_most` bytes (1 GB). A call frees those that nothing
refers to when it needs room. While a host's function runs other calls, `s.park(mut t)` gives the store the stack of the call
that waits, and `s.unpark(mut t)` gives it back before the result is written; without that, nothing is freed until the inner
calls are done. `s.keep_object(r)` keeps an object that only the caller refers to, until `s.let_go(r)`.

The calls of a store run one at a time. For threads, begin a call for each and `run` them in turns: `Event.Tick` comes after
`s.between` branches and calls. `Event.Wait` and `Event.Notify` say when one waits for another and when one wakes others, and
[wasm/atomics_tests.blood](wasm/atomics_tests.blood) has an example with a lock.

A module may ask for more memory than there is. Look at `limits.bytes()` of the module's memories before `instantiate`.

`wasm.compile_while` takes a function as its last argument and gives up when that returns false, for example when a time limit
has passed. It is asked every few thousand instructions.

### The package `native`

The package `native` compiles a module to machine code for arm64 Macs and for Linux on arm64 and x86-64. It works on the same
stack as the interpreter, and leaves memories other than the first, atomic instructions, vectors in objects, calls to the host,
most bulk operations and every trap to it, one instruction at a time. So results, traps, stack traces and
time limits are the same.

It isn't in v0.1.0. Until there is a release with it, name a commit of `main`, for `wasm` too:

```blood
Dep {
    name: "native"
    source: .Git {
        url: "https://github.com/bloodhq/wasm.git"
        rev: "the commit"
        path: "native"
    }
    caps: []
    allow_ffi: true
}
```

```blood
let codes = native.Codes {}
if native.compile(s.module(m), { => true }) is .Some(code) { codes.set(m, move code) }
// Then, instead of s.run(mut t):
s.run_with(mut t, { k, c, st, mem, g, e, h, ids => codes.run(k, mut c, mut st, mut mem, mut g, mut e, mut h, ids) })
```

`native.compile` gives none where it can't work, and a module without machine code is interpreted. That is so on all other
systems, and on x86-64 processors without AVX2, BMI1, BMI2, LZCNT or POPCNT. `codes.drop()` gives the memory back. The caller
provides `native.Machine`. An app that is signed with the hardened runtime needs the entitlement
`com.apple.security.cs.allow-jit`. The interpreter's memory accesses are checked by Blood. In machine code the checks are part
of what is generated, so a mistake in the compiler could let a module reach the host's memory.

A compiler for another language can call a function without the store, which is what BloodJS does for calls from JavaScript.
`store.prepare(mut task, r)`, with a `Task` that `store.rest` has put aside and `codes.way(mut way, ...)` in its block, notes
in a `native.Way` where everything is. Machine code then puts the arguments at `way.slots()`, 8 bytes for each, and calls the
C function at `way.call()` with `way.data()`. It returns 0 if the function stopped before its end, and `store.resume` and
`store.run_with` go on with it. A `Way` is good until the store does anything else that grows a memory, changes a table, or
uses the task.

`native.compile_unchecked` leaves the checks out on Macs, which is faster, and the command uses it. On Linux it makes the same
code as `native.compile`, and `native.protects()` is false: a store needs no `reserve` there. On Macs the store has to be made with
`wasm.Store { reserve: true }`, so that each memory gets 8 GB of address space, of which it takes only what it uses. What
follows the memory is protected there, and a handler of SIGBUS turns an access to it into a trap. The handler is installed for
the whole process and passes on every other SIGBUS to the handler there was. In such a store only `grow_memory` may make a
memory's `data` longer, and only `take_memory` may move it out of the store. With `BLOOD_RT_SCRUB=1` such a program stops with a
SIGBUS. `wasi.Options` has `reserve` too. A module whose
memory has pages of 1 byte keeps the checks, as such a memory can end anywhere.

`wasi.run_module` takes the same function for a whole program; [cmd/main.blood](cmd/main.blood) uses it.

### The package `wasi`

`wasi` runs a whole program, as the command does:

```blood
let file = std.sys.Fs.read("hello.wasm")?
let options = wasi.Options { args: ["hello", "you"] }

match wasi.run(file, options)? {
    .Exit(status) => status.to_u8()
    .Trap { why, .. } => {
        std.sys.Stdio.eprintln(why)
        134
    }
}
```

`wasi.Options` also has the variables, the folders, and the limits for memory and time. The caller provides `std.sys.Host` and
`std.os.Libc`, and its own package needs `ffi: Ffi {}`. For a local clone with a `file://` address, set
`BLOOD_PKG_ALLOW_LOCAL=1`, as `wasi` depends on `wasm` from the same place.

### The command

```bash
blood build blood_wasm.main -o build/blood-wasm
```

```bash
build/blood-wasm run --dir ./data::/data --env LANG program.wasm -- first second
```

It runs programs compiled for WASI preview 1, such as those of `zig cc -target wasm32-wasi` and
`GOOS=wasip1 GOARCH=wasm go build`. A program gets no files, folders or environment variables unless these options name them:

| Option | |
|---|---|
| `--dir PATH[::NAME]` | a folder it may read and change; `NAME` is what the program calls it |
| `--read-dir PATH[::NAME]` | a folder it may only read |
| `--env NAME[=VALUE]` | a variable; without a value, the one of the shell |
| `--max-memory MIB` | the most memory it may have (default 4096) |
| `--timeout SECONDS` | how long it may take, with loading; a program that waits for its output to be read isn't stopped |
| `--compile` | make machine code of the program first, on arm64 Macs and on Linux on arm64 and x86-64; elsewhere it is interpreted |

It always has its arguments, standard input and output, the clocks and random numbers. The exit status is the program's own,
134 when the program is stopped by a trap or `--timeout`, 126 when the file can't be run, and 2 for a wrong command line.

A path is opened one part at a time without following links, and links are followed by the runtime, so `..`, absolute paths
and links can't leave a granted folder, even when another process swaps a folder for a link meanwhile. There are no
sockets, and `proc_raise` and `fd_fdstat_set_rights` answer "not supported".

## Tests

```bash
blood test
```

```bash
tests/spec.sh
```

```bash
tests/wasi.sh
```

`tests/spec.sh` fetches WebAssembly's own tests at fixed commits and runs them. It needs `wast2json` from wabt and `wasm-tools`.
Results on 2026-12-31:

| Tests | Files | Passed | Failed | Skipped |
|---|---|---|---|---|
| Version 3 | 260 | 64,245 | 0 | 1,290 |
| Version 2 | 148 | 52,896 | 0 | 1,110 |
| Version 1 | 73 | 18,815 | 0 | 455 |
| Tail calls | 2 | 108 | 0 | 11 |
| Extended constant expressions | 3 | 281 | 0 | 9 |
| Custom page sizes | 2 | 65 | 0 | 3 |
| Exceptions | 4 | 90 | 0 | 2 |
| Threads | 13 | 551 | 0 | 0 |

The skipped ones test the text format, which the runtime doesn't read, except for 50 that a later version of
WebAssembly changed: see `changed` in [spec/main.blood](spec/main.blood).

The older tests of exceptions are cut where `wast2json` can't read a module. Version 3 has those modules too.

`tests/wasi.sh` needs zig, Go, Rust with the target `wasm32-wasip1`, wat2wasm and wasmtime. It compares a C program, a Go program,
a Rust program and `gofmt` with what they do elsewhere, and tries 163 ways out of the granted folders.

`tests/wasi-suite.sh` fetches the [WASI test suite](https://github.com/WebAssembly/wasi-testsuite) at a fixed commit and runs its
72 programs for preview 1. All pass, as they do in wasmtime with the same script.

`tests/fuzz.sh [seed]` needs wasm-tools, node and the files that `tests/spec.sh` makes. It calls the functions of 24,000 generated
modules here and in V8 and compares the results, compiles and runs 300,000 damaged modules, and compares which of 2,000 damaged
modules are valid with `wasm-tools`.

With `COMPILE=1` before them, `tests/spec.sh`, `tests/wasi.sh`, `tests/wasi-suite.sh` and `tests/slow.sh` run everything as machine
code, with the same results. `tests/fuzz.sh` always does both.

`tests/linux.sh` builds for arm64 Linux on a Mac and runs these there as machine code, in Docker: the tests of `native`,
WebAssembly's own tests, with the results above, and generated modules, which it compares with the interpreter. It needs zig,
and what `tests/spec.sh` and `tests/fuzz.sh` need. With `ARCH=x86_64` before it, it does this for x86-64 Linux. That processor
is emulated on a Mac with an Apple processor, so its speed hasn't been measured.

`tests/other.sh` builds [a project](tests/other/main.blood) that gets `wasm` and `native` through git, as another repository does. It
shares a memory with a module and calls in both directions. It needs wat2wasm. With `tests/other.sh times` it also measures the calls.

`tests/slow.sh` runs small modules that are made to take long, and checks that a time limit of 2 seconds stops them.

## License

[MIT](LICENSE)
