#!/usr/bin/env bash
# Runs damaged and generated modules. It needs wasm-tools, node and the modules that tests/spec.sh makes.
# tests/fuzz.sh [seed]: another seed gives other modules. Everything it makes is in build/fuzz.d.
set -euo pipefail
cd "$(dirname "$0")/.."
blood=${BLOOD:-$HOME/.plasma/bin/plasma}; [ -x "$blood" ] || blood=$(command -v "$blood" || echo blood)
seed=${1:-0} out=build/fuzz.d spec=${BLOOD_WASM_SPEC:-build/spec} failed=0
[ -d "$spec/v2" ] || { echo "run tests/spec.sh first"; exit 2; }
rm -rf "$out"; mkdir -p "$out"/{made,bent}
"$blood" build fuzz.main ${TARGET:+--target "$TARGET"} -o build/fuzz
find "$spec"/{v2,tail-call,extended-const} -name '*.wasm' | sort >"$out/seeds"

echo "1,500 generated modules, here and in V8"
seq $((seed * 1500 + 1)) $((seed * 1500 + 1500)) | xargs -P 4 -n 50 bash tests/fuzz/generate.sh "$out/made"
find "$out/made" -name '*.wasm' | sort >"$out/made.list"
${RUN:-} build/fuzz run "$out/made.list" >"$out/made.ours" & ours=$!
${RUN:-} build/fuzz --compile run "$out/made.list" >"$out/made.compiled" & compiled=$!
node tests/fuzz/run.mjs "$out/made.list" >"$out/made.v8"
wait $ours; wait $compiled
if diff "$out/made.ours" "$out/made.compiled" >"$out/made.modes"; then echo "ok: as machine code too"; else echo "FAILED: as machine code, see $out/made.modes"; failed=1; fi
# V8 has one message for what the specification calls overflow and invalid conversion.
alike() { sed -E 's/ overflow$/ conversion/; s/start .*data segment.*/start memory/' "$1"; }
if diff <(alike "$out/made.ours") <(alike "$out/made.v8") >"$out/made.diff"; then echo "ok: $(grep -c '^  [0-9]' "$out/made.ours") calls do the same"; else echo "FAILED: see $out/made.diff"; failed=1; fi

echo "3,000 modules with many branches and loops, here and in V8"
mkdir "$out/joins"
seq $((seed * 3000 + 1)) $((seed * 3000 + 3000)) | xargs -P 4 -n 50 sh -c 'for i; do python3 tests/fuzz/joins.py "$i" | wasm-tools parse - -o "$0/$i.wasm"; done' "$out/joins"
find "$out/joins" -name '*.wasm' | sort >"$out/joins.list"
${RUN:-} build/fuzz run "$out/joins.list" >"$out/joins.ours" & ours=$!
${RUN:-} build/fuzz --compile run "$out/joins.list" >"$out/joins.compiled" & compiled=$!
${RUN:-} build/fuzz --unchecked run "$out/joins.list" >"$out/joins.unchecked" & unchecked=$!
node tests/fuzz/run.mjs "$out/joins.list" >"$out/joins.v8"
wait $ours; wait $compiled; wait $unchecked
# The memory isn't exported, so V8 doesn't show it.
if cmp "$out/joins.ours" "$out/joins.compiled" && cmp "$out/joins.ours" "$out/joins.unchecked" && diff <(grep -v '^  memory' "$out/joins.ours") "$out/joins.v8" >"$out/joins.diff"; then echo "ok: $(grep -c '^  [0-9]' "$out/joins.ours") calls do the same"; else echo "FAILED: see $out/joins.diff"; failed=1; fi

echo "3,000 modules with loads and stores near the memory's ends, here and in V8"
mkdir "$out/memory"
seq $((seed * 3000 + 1)) $((seed * 3000 + 3000)) | xargs -P 4 -n 50 sh -c 'for i; do python3 tests/fuzz/memory.py "$i" | wasm-tools parse - -o "$0/$i.wasm"; done' "$out/memory"
find "$out/memory" -name '*.wasm' | sort >"$out/memory.list"
${RUN:-} build/fuzz run "$out/memory.list" >"$out/memory.ours" & ours=$!
${RUN:-} build/fuzz --compile run "$out/memory.list" >"$out/memory.compiled" & compiled=$!
${RUN:-} build/fuzz --unchecked run "$out/memory.list" >"$out/memory.unchecked" & unchecked=$!
node tests/fuzz/run.mjs "$out/memory.list" >"$out/memory.v8"
wait $ours; wait $compiled; wait $unchecked
if cmp "$out/memory.ours" "$out/memory.compiled" && cmp "$out/memory.ours" "$out/memory.unchecked" && cmp "$out/memory.ours" "$out/memory.v8"; then echo "ok: $(grep -c '^  [0-9]' "$out/memory.ours") calls do the same"; else echo "FAILED: see $out/memory.*"; failed=1; fi

echo "3,000 modules with constants in loops, here and in V8"
mkdir "$out/numbers"
seq $((seed * 3000 + 1)) $((seed * 3000 + 3000)) | xargs -P 4 -n 50 sh -c 'for i; do python3 tests/fuzz/numbers.py "$i" | wasm-tools parse - -o "$0/$i.wasm"; done' "$out/numbers"
find "$out/numbers" -name '*.wasm' | sort >"$out/numbers.list"
${RUN:-} build/fuzz run "$out/numbers.list" >"$out/numbers.ours" & ours=$!
${RUN:-} build/fuzz --compile run "$out/numbers.list" >"$out/numbers.compiled" & compiled=$!
${RUN:-} build/fuzz --unchecked run "$out/numbers.list" >"$out/numbers.unchecked" & unchecked=$!
node tests/fuzz/run.mjs "$out/numbers.list" >"$out/numbers.v8"
wait $ours; wait $compiled; wait $unchecked
if cmp "$out/numbers.ours" "$out/numbers.compiled" && cmp "$out/numbers.ours" "$out/numbers.unchecked" && cmp "$out/numbers.ours" "$out/numbers.v8"; then echo "ok: $(grep -c '^  [0-9]' "$out/numbers.ours") calls do the same"; else echo "FAILED: see $out/numbers.*"; failed=1; fi

echo "1,000 modules with loops, calls, many memory accesses and steps of the interpreter, here and in V8"
mkdir "$out/shapes"
seq $((seed * 1000)) 50 $((seed * 1000 + 950)) | xargs -P 4 -I{} sh -c 'python3 tests/fuzz/shapes.py "$0" {} $(({} + 50)); i={}; while [ $i -lt $(({} + 50)) ]; do wasm-tools parse "$0/$i.wat" -o "$0/$i.wasm"; i=$((i + 1)); done' "$out/shapes"
find "$out/shapes" -name '*.wasm' | sort >"$out/shapes.list"
${RUN:-} build/fuzz run "$out/shapes.list" >"$out/shapes.ours" & ours=$!
# With the checks of `HAS_CHECKS`: for an x86-64 processor with all extensions, and for one without. A failed check stops it.
${RUN:-} build/fuzz --has 2147483679 run "$out/shapes.list" >"$out/shapes.all" & all=$!
${RUN:-} build/fuzz --has 2147483648 run "$out/shapes.list" >"$out/shapes.none" & none=$!
node tests/fuzz/run.mjs "$out/shapes.list" >"$out/shapes.v8"
wait $ours
for j in $all $none; do wait $j || { echo "FAILED: a check of the machine code, or it crashed"; failed=1; }; done
if cmp "$out/shapes.ours" "$out/shapes.all" && cmp "$out/shapes.ours" "$out/shapes.none" && diff "$out/shapes.ours" "$out/shapes.v8" >"$out/shapes.diff"; then echo "ok: $(grep -c '^  [0-9]' "$out/shapes.ours") calls do the same"; else echo "FAILED: see $out/shapes.*"; failed=1; fi

echo "300,000 damaged modules, in both modes"
jobs=()
for mode in "" --compile; do for k in 0 1 2; do
    from=$((seed * 300000 + k * 100000))
    ${RUN:-} build/fuzz $mode damage "$out/seeds" $from $((from + 100000)) & jobs+=($!)
done; done
for j in "${jobs[@]}"; do wait "$j" || { echo "FAILED: the runtime crashed"; failed=1; }; done

echo "2,000 damaged modules, here and in wasm-tools"
${RUN:-} build/fuzz damage "$out/seeds" $((seed * 300000)) $((seed * 300000 + 2000)) "$out/bent" >"$out/log"
find "$out/bent" -name '*.wasm' | sort >"$out/bent.list"
${RUN:-} build/fuzz check "$out/bent.list" | cut -d' ' -f1,2 >"$out/bent.ours"
xargs -P 4 -n 1 sh -c 'if wasm-tools validate -f wasm2,tail-call,extended-const "$0" 2>/dev/null; then echo "$0 ok"; else echo "$0 bad"; fi' <"$out/bent.list" | sort >"$out/bent.tools"
if diff "$out/bent.ours" "$out/bent.tools" >"$out/bent.diff"; then echo "ok: both accept the same $(grep -c ' ok$' "$out/bent.ours")"; else echo "FAILED: see $out/bent.diff"; failed=1; fi
exit $failed
