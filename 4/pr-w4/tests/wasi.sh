#!/usr/bin/env bash
# Runs programs compiled from C, Go and Rust with blood-wasm, and compares what they do with wasmtime. It needs zig, go,
# rustc with the target wasm32-wasip1, wat2wasm and wasmtime. Everything it makes is in build/wasi.
set -euo pipefail
cd "$(dirname "$0")/.."
blood=${BLOOD:-$HOME/.plasma/bin/plasma}; [ -x "$blood" ] || blood=$(command -v "$blood" || echo blood)
# With COMPILE=1, as machine code.
out=$PWD/build/wasi${COMPILE:+.compiled} run="$PWD/build/blood-wasm run${COMPILE:+ --compile}"
mkdir -p "$out/bin"

jobs=()
"$blood" build blood_wasm.main -o build/blood-wasm & jobs+=($!)
for p in files escape race; do
    [ "$out/bin/$p.wasm" -nt "tests/programs/$p.c" ] || { zig cc -target wasm32-wasi -O2 -s "tests/programs/$p.c" -o "$out/bin/$p.wasm" & jobs+=($!); }
done
[ "$out/bin/go.wasm" -nt tests/programs/go/main.go ] || { (cd tests/programs/go && GOOS=wasip1 GOARCH=wasm go build -o "$out/bin/go.wasm" .) & jobs+=($!); }
[ "$out/bin/rust.wasm" -nt tests/programs/rust/main.rs ] || { rustc --edition 2021 --target wasm32-wasip1 -O tests/programs/rust/main.rs -o "$out/bin/rust.wasm" & jobs+=($!); }
[ -e "$out/bin/gofmt.wasm" ] || { GOOS=wasip1 GOARCH=wasm go build -o "$out/bin/gofmt.wasm" cmd/gofmt & jobs+=($!); }
for j in "${jobs[@]}"; do wait "$j"; done

failed=0
same() { # what, expected, got
    if diff "$2" "$3" >"$out/diff"; then echo "ok: $1"; else echo "FAILED: $1"; sed 's/^/    /' "$out/diff"; failed=1; fi
}
# Folders with a secret beside them, and links to it.
box() {
    rm -rf "$out/box.$1"
    mkdir -p "$out/box.$1/"{work,ro}/sub/deep "$out/box.$1/empty"
    echo secret >"$out/box.$1/secret.txt"
    for d in work ro; do (
        cd "$out/box.$1/$d"
        echo hello >file.txt; echo in >sub/in.txt
        ln -s .. up; ln -s ../.. sub/up2; ln -s /etc abs; ln -s /etc/passwd absfile; ln -s up twice; ln -s loop loop
        ln -s ../secret.txt secretlink; ln -s ../dangling.txt dangling; ln -s file.txt inside; ln -s sub subl
        ln -s "$out/box.$1" out
    ) done
}

# $1 is the engine, the rest its options up to the program's arguments.
files() {
    box "$1"
    local dir=$out/box.$1 r
    for args in "exit 7" "crash" "all two"; do
        r=0; (cd "$dir"; "${@:2}" "$out/bin/files.wasm" $args) >"$dir/stdout" 2>"$dir/stderr" </dev/null || r=$?
        # Which error a refused path gives is each engine's choice. The texts after a crash are too.
        sed -E 's/(outside|through a link|a link itself): (Operation not permitted|Capabilities insufficient)/\1: refused/' "$dir/stdout"
        echo "status $r"; head -1 "$dir/stderr"
    done
    (cd "$dir"; printf 'abc \xc3\xa9 %.0s' {1..3000} | "${@:2}" "$out/bin/files.wasm" upper | shasum)
}
files ours $run --dir work::/work --env A=é >"$out/files.ours"
files theirs wasmtime run --dir work::/work --env A=é >"$out/files.theirs"
same "a C program with files, folders, clocks and random numbers" "$out/files.theirs" "$out/files.ours"

# $1 is the engine, $2 the program, the rest the engine and its options.
standard() {
    box "$1"
    local dir=$out/box.$1 r=0
    (cd "$dir"; printf 'b a b\nc a b\n' | "${@:3}" "$out/bin/$2.wasm" one two) 2>&1 || r=$?
    echo "status $r"
    r=0; (cd "$dir"; "${@:3}" "$out/bin/$2.wasm" panic) >"$dir/stdout" 2>"$dir/stderr" </dev/null || r=$?
    echo "status $r"; head -1 "$dir/stderr"
}
for p in go rust; do
    standard ours $p $run --dir work::/work --env A=1 >"$out/$p.ours" & jobs=($!)
    standard theirs $p wasmtime run --dir work::/work --env A=1 >"$out/$p.theirs"
    wait "${jobs[0]}"
done
same "a Go program with goroutines, files and JSON" "$out/go.theirs" "$out/go.ours"
same "a Rust program with files, collections and a panic" "$out/rust.theirs" "$out/rust.ours"

goroot=$(go env GOROOT)
sed 's/^\t*//' "$goroot/src/fmt/print.go" >"$out/messy.go"
gofmt "$out/messy.go" >"$out/gofmt.theirs"
$run --read-dir "$out"::/src "$out/bin/gofmt.wasm" /src/messy.go >"$out/gofmt.ours"
same "gofmt on a file of 1,200 lines" "$out/gofmt.theirs" "$out/gofmt.ours"

# Getting out.
box escape
(cd "$out/box.escape"; find . -not -path ./work/file.txt | sort; cat secret.txt ro/file.txt work/file.txt) >"$out/before"
$run --dir "$out/box.escape/work"::/work --read-dir "$out/box.escape/ro"::/ro "$out/bin/escape.wasm" >"$out/escape.txt"
(cd "$out/box.escape"; find . -not -path ./work/file.txt | sort; cat secret.txt ro/file.txt work/file.txt) >"$out/after"
if grep -E '^(GOT|BROKEN)' "$out/escape.txt"; then echo "FAILED: ways out"; failed=1; else echo "ok: $(grep -c ^refused "$out/escape.txt") ways out are refused, $(grep -c ^ok "$out/escape.txt") uses are allowed"; fi
same "nothing changed around or in the folders" "$out/before" "$out/after"

box race
mkdir "$out/box.race/outside" "$out/box.race/work/real"
echo outside >"$out/box.race/outside/x.txt"; echo inside >"$out/box.race/work/real/x.txt"
python3 - "$out/box.race/work" <<'P' &
import os, sys
os.chdir(sys.argv[1])
while not os.path.exists("stop"):
    os.symlink("../outside", "new"); os.rename("new", "d"); os.unlink("d")
    os.rename("real", "d"); os.rename("d", "real")
P
swapper=$!
r=0; $run --dir "$out/box.race/work"::/work "$out/bin/race.wasm" >"$out/race.txt" || r=$?
touch "$out/box.race/work/stop"; wait $swapper
if [ $r = 0 ] && ! grep GOT "$out/race.txt"; then echo "ok: a folder that is swapped for a link meanwhile"; else echo "FAILED: a folder that is swapped for a link meanwhile (status $r)"; failed=1; fi

# Without grants there is nothing.
SECRET=1 $run "$out/bin/go.wasm" </dev/null >"$out/nothing" 2>&1 || true
printf '[]  0\nnull\n' | same "no arguments, variables or folders without grants" - <(head -2 "$out/nothing")
r=0; $run --timeout 1 "$out/bin/gofmt.wasm" 2>"$out/late" </dev/zero >/dev/null || r=$?
if [ $r = 134 ]; then echo "ok: --timeout"; else echo "FAILED: --timeout (status $r)"; cat "$out/late"; failed=1; fi
r=0; sleep 4 | $run --timeout 1 "$out/bin/gofmt.wasm" >"$out/late" 2>&1 || r=$?
if [ $r = 134 ]; then echo "ok: --timeout while the program waits for input"; else echo "FAILED: --timeout while the program waits for input (status $r)"; failed=1; fi
wat2wasm tests/programs/poll.wat -o "$out/bin/poll.wasm"
for engine in "$run" "wasmtime run"; do
    r=0; sleep 1 | $engine "$out/bin/poll.wasm" || r=$?; echo "nothing to read: $r"
    r=0; echo hi | $engine "$out/bin/poll.wasm" || r=$?; echo "something to read: $r"
done >"$out/poll"
same "waiting for input or for a time" <(tail -2 "$out/poll") <(head -2 "$out/poll")
r=0; $run --max-memory 16 "$out/bin/gofmt.wasm" 2>"$out/large" </dev/zero >/dev/null || r=$?
if [ $r != 0 ] && [ $r != 134 ]; then echo "ok: --max-memory"; else echo "FAILED: --max-memory (status $r)"; failed=1; fi
exit $failed
