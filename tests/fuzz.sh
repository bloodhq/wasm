#!/usr/bin/env bash
# Runs damaged and generated modules. It needs wasm-tools, node and the modules that tests/spec.sh makes.
# tests/fuzz.sh [seed]: another seed gives other modules. Everything it makes is in build/fuzz.d.
set -euo pipefail
cd "$(dirname "$0")/.."
blood=${BLOOD:-$HOME/.plasma/bin/plasma}; [ -x "$blood" ] || blood=$(command -v "$blood" || echo blood)
seed=${1:-0} out=build/fuzz.d spec=${BLOOD_WASM_SPEC:-build/spec} failed=0
[ -d "$spec/v2" ] || { echo "run tests/spec.sh first"; exit 2; }
rm -rf "$out"; mkdir -p "$out"/{made,bent}
"$blood" build fuzz.main -o build/fuzz
find "$spec"/{v2,tail-call,extended-const,page-sizes,exceptions,v3} -name '*.wasm' | sort >"$out/seeds"

# macOS's seq writes 1e+06 for a million without -f.
echo "1,500 generated modules, here and in V8"
seq -f %.0f $((seed * 1500 + 1)) $((seed * 1500 + 1500)) | xargs -P 4 -n 50 bash tests/fuzz/generate.sh "$out/made"
find "$out/made" -name '*.wasm' | sort >"$out/made.list"
build/fuzz run "$out/made.list" >"$out/made.ours" & ours=$!
build/fuzz --compile run "$out/made.list" >"$out/made.compiled" & compiled=$!
node tests/fuzz/run.mjs "$out/made.list" >"$out/made.v8"
wait $ours; wait $compiled
if diff "$out/made.ours" "$out/made.compiled" >"$out/made.modes"; then echo "ok: as machine code too"; else echo "FAILED: as machine code, see $out/made.modes"; failed=1; fi
# V8 has one message for what the specification calls overflow and invalid conversion.
alike() { sed -E 's/ overflow$/ conversion/; s/start .*data segment.*/start memory/' "$1"; }
if diff <(alike "$out/made.ours") <(alike "$out/made.v8") >"$out/made.diff"; then echo "ok: $(grep -c '^  [0-9]' "$out/made.ours") calls do the same"; else echo "FAILED: see $out/made.diff"; failed=1; fi

echo "1,500 generated modules with what version 3 of WebAssembly has"
mkdir "$out/v3"
seq -f %.0f $((seed * 1500 + 1)) $((seed * 1500 + 1500)) | xargs -P 4 -n 50 bash tests/fuzz/generate.sh --v3 "$out/v3"
find "$out/v3" -name '*.wasm' | sort >"$out/v3.list"
build/fuzz run "$out/v3.list" >"$out/v3.ours" & ours=$!
build/fuzz --compile run "$out/v3.list" >"$out/v3.compiled" & compiled=$!
build/fuzz --unchecked run "$out/v3.list" >"$out/v3.unchecked" & unchecked=$!
node tests/fuzz/run.mjs "$out/v3.list" >"$out/v3.v8"
wait $ours; wait $compiled; wait $unchecked
if cmp "$out/v3.ours" "$out/v3.compiled" && cmp "$out/v3.ours" "$out/v3.unchecked" && diff <(alike "$out/v3.ours") <(alike "$out/v3.v8") >"$out/v3.diff"; then echo "ok: $(grep -c '^  [0-9]' "$out/v3.ours") calls do the same"; else echo "FAILED: see $out/v3.*"; failed=1; fi

echo "3,000 modules with objects"
mkdir "$out/objects"
seq -f %.0f $((seed * 3000 + 1)) $((seed * 3000 + 3000)) | xargs -P 4 -n 50 sh -c 'for i; do python3 tests/fuzz/objects.py "$i" | wasm-tools parse - -o "$0/$i.wasm"; done' "$out/objects"
find "$out/objects" -name '*.wasm' | sort >"$out/objects.list"
build/fuzz run "$out/objects.list" >"$out/objects.ours" & ours=$!
build/fuzz --compile run "$out/objects.list" >"$out/objects.compiled" & compiled=$!
build/fuzz --unchecked run "$out/objects.list" >"$out/objects.unchecked" & unchecked=$!
node tests/fuzz/run.mjs "$out/objects.list" >"$out/objects.v8"
wait $ours; wait $compiled; wait $unchecked
if cmp "$out/objects.ours" "$out/objects.compiled" && cmp "$out/objects.ours" "$out/objects.unchecked" && diff <(alike "$out/objects.ours") <(alike "$out/objects.v8") >"$out/objects.diff"; then echo "ok: $(grep -c '^  [0-9]' "$out/objects.ours") calls do the same"; else echo "FAILED: see $out/objects.*"; failed=1; fi

# For an address that is both unaligned and out of bounds V8 has one trap or the other.
echo "3,000 modules with atomic instructions"
mkdir "$out/atomics"
seq -f %.0f $((seed * 3000 + 1)) $((seed * 3000 + 3000)) | xargs -P 4 -n 50 sh -c 'for i; do python3 tests/fuzz/atomics.py "$i" | wasm-tools parse - -o "$0/$i.wasm"; done' "$out/atomics"
find "$out/atomics" -name '*.wasm' | sort >"$out/atomics.list"
build/fuzz run "$out/atomics.list" >"$out/atomics.ours" & ours=$!
build/fuzz --compile run "$out/atomics.list" >"$out/atomics.compiled" & compiled=$!
build/fuzz --unchecked run "$out/atomics.list" >"$out/atomics.unchecked" & unchecked=$!
node tests/fuzz/run.mjs "$out/atomics.list" >"$out/atomics.v8"
wait $ours; wait $compiled; wait $unchecked
if cmp "$out/atomics.ours" "$out/atomics.compiled" && cmp "$out/atomics.ours" "$out/atomics.unchecked" && diff <(sed 's/unaligned/memory/' "$out/atomics.ours") <(sed 's/unaligned/memory/' "$out/atomics.v8") >"$out/atomics.diff"; then echo "ok: $(grep -c '^  [0-9]' "$out/atomics.ours") calls do the same"; else echo "FAILED: see $out/atomics.*"; failed=1; fi

echo "3,000 modules with many branches and loops, here and in V8"
mkdir "$out/joins"
seq -f %.0f $((seed * 3000 + 1)) $((seed * 3000 + 3000)) | xargs -P 4 -n 50 sh -c 'for i; do python3 tests/fuzz/joins.py "$i" | wasm-tools parse - -o "$0/$i.wasm"; done' "$out/joins"
find "$out/joins" -name '*.wasm' | sort >"$out/joins.list"
build/fuzz run "$out/joins.list" >"$out/joins.ours" & ours=$!
build/fuzz --compile run "$out/joins.list" >"$out/joins.compiled" & compiled=$!
build/fuzz --unchecked run "$out/joins.list" >"$out/joins.unchecked" & unchecked=$!
node tests/fuzz/run.mjs "$out/joins.list" >"$out/joins.v8"
wait $ours; wait $compiled; wait $unchecked
# The memory isn't exported, so V8 doesn't show it.
if cmp "$out/joins.ours" "$out/joins.compiled" && cmp "$out/joins.ours" "$out/joins.unchecked" && diff <(grep -v '^  memory' "$out/joins.ours") "$out/joins.v8" >"$out/joins.diff"; then echo "ok: $(grep -c '^  [0-9]' "$out/joins.ours") calls do the same"; else echo "FAILED: see $out/joins.diff"; failed=1; fi

echo "3,000 modules with vectors, here and in V8"
mkdir "$out/vectors"
seq -f %.0f $((seed * 3000 + 1)) $((seed * 3000 + 3000)) | xargs -P 4 -n 50 sh -c 'for i; do python3 tests/fuzz/vectors.py "$i" | wasm-tools parse - -o "$0/$i.wasm"; done' "$out/vectors"
find "$out/vectors" -name '*.wasm' | sort >"$out/vectors.list"
build/fuzz run "$out/vectors.list" >"$out/vectors.ours" & ours=$!
build/fuzz --compile run "$out/vectors.list" >"$out/vectors.compiled" & compiled=$!
build/fuzz --unchecked run "$out/vectors.list" >"$out/vectors.unchecked" & unchecked=$!
node tests/fuzz/run.mjs "$out/vectors.list" >"$out/vectors.v8"
wait $ours; wait $compiled; wait $unchecked
if cmp "$out/vectors.ours" "$out/vectors.compiled" && cmp "$out/vectors.ours" "$out/vectors.unchecked" && cmp "$out/vectors.ours" "$out/vectors.v8"; then echo "ok: $(grep -c '^  [0-9]' "$out/vectors.ours") calls do the same"; else echo "FAILED: see $out/vectors.*"; failed=1; fi

echo "3,000 modules with loads and stores near the memory's ends, here and in V8"
mkdir "$out/memory"
seq -f %.0f $((seed * 3000 + 1)) $((seed * 3000 + 3000)) | xargs -P 4 -n 50 sh -c 'for i; do python3 tests/fuzz/memory.py "$i" | wasm-tools parse - -o "$0/$i.wasm"; done' "$out/memory"
find "$out/memory" -name '*.wasm' | sort >"$out/memory.list"
build/fuzz run "$out/memory.list" >"$out/memory.ours" & ours=$!
build/fuzz --compile run "$out/memory.list" >"$out/memory.compiled" & compiled=$!
build/fuzz --unchecked run "$out/memory.list" >"$out/memory.unchecked" & unchecked=$!
node tests/fuzz/run.mjs "$out/memory.list" >"$out/memory.v8"
wait $ours; wait $compiled; wait $unchecked
if cmp "$out/memory.ours" "$out/memory.compiled" && cmp "$out/memory.ours" "$out/memory.unchecked" && cmp "$out/memory.ours" "$out/memory.v8"; then echo "ok: $(grep -c '^  [0-9]' "$out/memory.ours") calls do the same"; else echo "FAILED: see $out/memory.*"; failed=1; fi

echo "1,000 of these with pages of 1 byte, which V8 doesn't have, in all three modes"
mkdir "$out/pages"
seq -f %.0f $((seed * 1000 + 1)) $((seed * 1000 + 1000)) | xargs -P 4 -n 50 sh -c 'for i; do python3 tests/fuzz/memory.py "$i" pages | wasm-tools parse - -o "$0/$i.wasm"; done' "$out/pages"
find "$out/pages" -name '*.wasm' | sort >"$out/pages.list"
build/fuzz run "$out/pages.list" >"$out/pages.ours" & ours=$!
build/fuzz --compile run "$out/pages.list" >"$out/pages.compiled" & compiled=$!
build/fuzz --unchecked run "$out/pages.list" >"$out/pages.unchecked" & unchecked=$!
wait $ours; wait $compiled; wait $unchecked
if cmp "$out/pages.ours" "$out/pages.compiled" && cmp "$out/pages.ours" "$out/pages.unchecked"; then echo "ok: $(grep -c '^  [0-9]' "$out/pages.ours") calls do the same"; else echo "FAILED: see $out/pages.*"; failed=1; fi

echo "3,000 modules with constants in loops, here and in V8"
mkdir "$out/numbers"
seq -f %.0f $((seed * 3000 + 1)) $((seed * 3000 + 3000)) | xargs -P 4 -n 50 sh -c 'for i; do python3 tests/fuzz/numbers.py "$i" | wasm-tools parse - -o "$0/$i.wasm"; done' "$out/numbers"
find "$out/numbers" -name '*.wasm' | sort >"$out/numbers.list"
build/fuzz run "$out/numbers.list" >"$out/numbers.ours" & ours=$!
build/fuzz --compile run "$out/numbers.list" >"$out/numbers.compiled" & compiled=$!
build/fuzz --unchecked run "$out/numbers.list" >"$out/numbers.unchecked" & unchecked=$!
node tests/fuzz/run.mjs "$out/numbers.list" >"$out/numbers.v8"
wait $ours; wait $compiled; wait $unchecked
if cmp "$out/numbers.ours" "$out/numbers.compiled" && cmp "$out/numbers.ours" "$out/numbers.unchecked" && cmp "$out/numbers.ours" "$out/numbers.v8"; then echo "ok: $(grep -c '^  [0-9]' "$out/numbers.ours") calls do the same"; else echo "FAILED: see $out/numbers.*"; failed=1; fi

echo "3,000 modules that throw and catch, half of them with the older instructions, here and in V8"
mkdir -p "$out/throws"/{old,new}
seq -f %.0f $((seed * 1500 + 1)) $((seed * 1500 + 1500)) | xargs -P 4 -n 50 sh -c 'for i; do for f in old new; do python3 tests/fuzz/throws.py "$i" "$f" | wasm-tools parse - -o "$0/$f/$i.wasm"; done; done' "$out/throws"
find "$out/throws" -name '*.wasm' | sort >"$out/throws.list"
build/fuzz run "$out/throws.list" >"$out/throws.ours" & ours=$!
build/fuzz --compile run "$out/throws.list" >"$out/throws.compiled" & compiled=$!
build/fuzz --unchecked run "$out/throws.list" >"$out/throws.unchecked" & unchecked=$!
node tests/fuzz/run.mjs "$out/throws.list" >"$out/throws.v8"
wait $ours; wait $compiled; wait $unchecked
if cmp "$out/throws.ours" "$out/throws.compiled" && cmp "$out/throws.ours" "$out/throws.unchecked" && cmp "$out/throws.ours" "$out/throws.v8"; then echo "ok: $(grep -c '^  [0-9]' "$out/throws.ours") calls do the same"; else echo "FAILED: see $out/throws.*"; failed=1; fi

echo "300,000 damaged modules, in both modes"
jobs=()
for mode in "" --compile; do for k in 0 1 2; do
    from=$((seed * 300000 + k * 100000))
    build/fuzz $mode damage "$out/seeds" $from $((from + 100000)) & jobs+=($!)
done; done
for j in "${jobs[@]}"; do wait "$j" || { echo "FAILED: the runtime crashed"; failed=1; }; done

echo "2,000 damaged modules, here and in wasm-tools"
build/fuzz damage "$out/seeds" $((seed * 300000)) $((seed * 300000 + 2000)) "$out/bent" >"$out/log"
find "$out/bent" -name '*.wasm' | sort >"$out/bent.list"
build/fuzz check "$out/bent.list" | cut -d' ' -f1,2 >"$out/bent.ours"
xargs -P 4 -n 1 sh -c 'if wasm-tools validate -f wasm2,tail-call,extended-const,custom-page-sizes,exceptions,legacy-exceptions "$0" 2>/dev/null; then echo "$0 ok"; else echo "$0 bad"; fi' <"$out/bent.list" | sort >"$out/bent.tools"
if diff "$out/bent.ours" "$out/bent.tools" >"$out/bent.diff"; then echo "ok: both accept the same $(grep -c ' ok$' "$out/bent.ours")"; else echo "FAILED: see $out/bent.diff"; failed=1; fi
exit $failed
