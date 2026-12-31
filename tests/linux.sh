#!/usr/bin/env bash
# Builds for arm64 Linux on a Mac and runs the tests there, in Docker. With ARCH=x86_64 before it, it is x86-64 Linux, which
# is emulated on a Mac with an Apple processor, so those times say nothing about real ones. It needs zig, which has Linux libraries, and for
# `spec` what tests/spec.sh fetches, and for `fuzz` python3 and wasm-tools. No image is fetched: the programs are static,
# and run in an empty one that this makes. Everything else it makes is in
# build/linux.
#
#   tests/linux.sh build [name]     the programs of the other three, or of the one named
#   tests/linux.sh native           native/native_tests.blood
#   tests/linux.sh spec [set name]  WebAssembly's own tests as machine code. It fails if a module has none.
#   tests/linux.sh fuzz [n] [seed]  n modules (300) from each generator, as machine code and interpreted
#   tests/linux.sh                  all of these
set -euo pipefail
cd "$(dirname "$0")/.."
blood=${BLOOD:-$HOME/.plasma/bin/plasma}; [ -x "$blood" ] || blood=$(command -v "$blood" || echo blood)
arch=${ARCH:-arm64}
case $arch in arm64) cpu=aarch64 platform=linux/arm64 ;; x86_64) cpu=x86_64 platform=linux/amd64 ;; *) echo "ARCH is arm64 or x86_64"; exit 2 ;; esac
out=$PWD/build/linux/$arch image=blood-wasm-empty-${platform#linux/} spec=${BLOOD_WASM_SPEC:-$PWD/build/spec}
mkdir -p "$out/bin" "$out/cc"

# Blood's code for Linux is linked by the program that BLOOD_CC names. C is compiled by the Mac's clang, and zig links, which
# doesn't know some of the options.
cat >"$out/cc/$cpu-unknown-linux-gnu-clang" <<'END'
#!/usr/bin/env bash
for a; do case $a in -c|--version|-E|-S|-v|-print*|-dump*) exec /usr/bin/clang "$@" ;; esac; done
options=()
for a; do
    case $a in
        --target=*|--ld-path=*|-Wl,--push-state|-Wl,--pop-state|-Wl,--as-needed|-Wl,--no-dependent-libraries|-Wl,--icf=*|-Wl,-z,nopack*) ;;
        *) options+=("$a") ;;
    esac
done
exec zig cc -target CPU-linux-musl -static "${options[@]}"
END
sed -i '' "s/target CPU/target $cpu/" "$out/cc/$cpu-unknown-linux-gnu-clang"
chmod +x "$out/cc/$cpu-unknown-linux-gnu-clang"
make() { # directory, module, program
    echo "$(date +%T) building $3"
    (cd "$1" && BLOOD_CC="$out/cc/$cpu-unknown-linux-gnu-clang" "$blood" build "$2" --target $cpu-linux-gnu -o "$out/bin/$3") >"$out/$3.log" 2>&1 || { tail -n 30 "$out/$3.log"; exit 1; }
}
build_native() {
    # Tests run where they are built, so for these there is a program that calls each of them.
    local to=$out/native-tests n=0
    rm -rf "$to"; mkdir -p "$to/run"
    cp -R wasm native "$to/"
    rm -f "$to"/wasm/*_tests.blood "$to/native/native_tests.blood"
    awk 'BEGIN { n = 0 } /^test "/ { name = $0; sub(/^test /, "", name); sub(/ \{$/, "", name); names[n] = name; print "fn case_" n++ "() needs { Machine } fails { wasm.Bad, std.Malformed } {"; next }
        { sub(/^    provide \{ Machine \} \{/, "    if true {"); print }
        END { print "pub fn cases() -> u64 needs { Machine, std.sys.Stdio } fails { wasm.Bad, std.Malformed } {"
            for (i = 0; i < n; i++) print "    std.sys.Stdio.eprintln(" names[i] ")\n    case_" i "()?"
            print "    " n "\n}" }' native/native_tests.blood >"$to/native/cases.blood"
    cat >"$to/workspace.blood" <<'END'
Workspace {
    members: ["wasm", "native", "run"]
    toolchain: "0.0.26"
}
END
    cat >"$to/run/package.blood" <<'END'
Package {
    name: "run"
    version: "0.1.0"
    entry: "run.main"
    caps: [.Stdio]
    deps: [Dep { name: "wasm", caps: [] }, Dep { name: "native", caps: [.Stdio], allow_ffi: true }]
    ffi: Ffi {}
}
END
    cat >"$to/run/main.blood" <<'END'
namespace run.main

pub fn main() -> u8 {
    provide { std.sys.Host, native.Machine } {
        if !native.supported() || (native.compile(wasm.Module {}) { => true }) is .None {
            std.sys.Stdio.eprintln("there is no machine code for this system")
            return 1
        }
        try {
            let n = native.cases()?
            std.sys.Stdio.eprintln("ok: $n tests")
            0
        } catch {
            wasm.Bad { msg } => { std.sys.Stdio.eprintln("FAILED: $msg"); 1 }
            std.Malformed { .. } => { std.sys.Stdio.eprintln("FAILED: malformed"); 1 }
        }
    }
}
END
    sed -i '' 's/caps: \[\]$/caps: [.Stdio]/' "$to/native/package.blood"
    make "$to" run.main native-tests
}
build() { # all, or one of the three
    case ${1:-all} in native|all) build_native ;; esac
    case ${1:-all} in spec|all) make . spec.main spec-runner ;; esac
    case ${1:-all} in fuzz|all) make . fuzz.main fuzz ;; esac
}
run() { # a program and its arguments
    docker image inspect "$image" >/dev/null 2>&1 || {
        mkdir -p "$out/empty"
        tar -C "$out/empty" -cf - . | docker import --platform $platform - "$image" >/dev/null
    }
    docker run --rm --init --platform $platform --network none -v "$out:/linux:ro" -v "$spec:/spec:ro" "$image" "/linux/bin/$1" "${@:2}"
}
native() { run native-tests; }
spec() {
    [ -d "$spec/v2" ] || { echo "run tests/spec.sh first"; exit 2; }
    run spec-runner --compile /spec "$@"
}
fuzz() {
    local n=${1:-300} seed=${2:-0} failed=0 kind
    local from=$((seed * n + 1)) to=$((seed * n + n))
    local d=$out/fuzz
    rm -rf "$d"; mkdir -p "$d"/{made,v3,objects,atomics,joins,memory,numbers,vectors,old,new}
    echo "$(date +%T) writing modules $from to $to of each kind"
    seq -f %.0f $from $to | xargs -P 2 -n 50 bash tests/fuzz/generate.sh "$d/made"
    seq -f %.0f $from $to | xargs -P 2 -n 50 bash tests/fuzz/generate.sh --v3 "$d/v3"
    for kind in objects atomics joins memory numbers vectors old new; do
        case $kind in old|new) set -- throws.py $kind ;; *) set -- $kind.py "" ;; esac
        seq -f %.0f $from $to | xargs -P 2 -n 50 sh -c 'd=$0 py=$1 how=$2; shift 2; for i; do python3 "tests/fuzz/$py" "$i" $how | wasm-tools parse - -o "$d/$i.wasm"; done' "$d/$kind" "$1" "$2"
    done
    for kind in made v3 objects atomics joins memory numbers vectors old new; do
        find "$d/$kind" -name '*.wasm' | sort | sed "s|^$out|/linux|" >"$d/$kind.list"
        run fuzz run "/linux/fuzz/$kind.list" >"$d/$kind.interpreted"
        run fuzz --compile run "/linux/fuzz/$kind.list" >"$d/$kind.compiled"
        if grep -q "no machine code" "$d/$kind.compiled"; then echo "FAILED: $kind: no machine code"; failed=1
        elif cmp "$d/$kind.interpreted" "$d/$kind.compiled"; then echo "$(date +%T) ok: $kind: $(grep -c '^  [0-9]' "$d/$kind.compiled") calls do the same"
        else echo "FAILED: $kind, see $d/$kind.*"; failed=1; fi
    done
    return $failed
}
case ${1:-all} in
    build|native|spec|fuzz) "$@" ;;
    all) build; native; spec; fuzz ;;
    *) sed -n '2,12p' "$0"; exit 2 ;;
esac
