#!/usr/bin/env bash
# Runs WebAssembly's own tests. The first run fetches them (the commits named below) and turns them into JSON and
# .wasm files with wast2json, from the package wabt, and those of version 3 and of threads with wasm-tools. They are kept in
# $BLOOD_WASM_SPEC, or build/spec.
#
#   tests/spec.sh             the counts for each set and file with a failure or skip
#   tests/spec.sh v2 simd     only set v2's files whose names contain "simd"; every failure is printed
set -euo pipefail
cd "$(dirname "$0")/.."
blood=${BLOOD:-$HOME/.plasma/bin/plasma}; [ -x "$blood" ] || blood=$(command -v "$blood" || echo blood)
dir=${BLOOD_WASM_SPEC:-$PWD/build/spec}
mkdir -p "$dir"

# set, repository, commit, files, wast2json's options
sets="v1 spec 977f97014c962f7bd1291fcc6d28b41a924882bf * --disable-bulk-memory --disable-reference-types --disable-simd --disable-multi-value --disable-sign-extension --disable-saturating-float-to-int --no-check
v2 spec fffc6e12fa454e475455a7b58d3b5dc343980c10 *
tail-call tail-call a6003d06aefef41e20a3e36fe2e500062555c895 return_call* --enable-tail-call
extended-const extended-const 8d4f6aa2b00a8e7c0174410028625c6a176db8a1 {global,data,elem} --enable-extended-const
page-sizes custom-page-sizes 61c873a1860acad2772539164f284cc5110f1b1b custom-page-sizes/custom-page-sizes* --enable-custom-page-sizes --enable-multi-memory
exceptions custom-page-sizes 61c873a1860acad2772539164f284cc5110f1b1b exceptions/* --enable-exceptions
v3 spec 7296ef2a49f97948933a429d754ef3beb4a132ac *
threads threads cc535ada1aa21cfaa3cabf3ac73b89acef78a0a0 threads/*"

known=$(wast2json --help)
fetch() {
    set=$1 repo=$2 commit=$3 files=$4 options=$5
    echo "fetching $set: WebAssembly/$repo $commit"
    # Newer versions of wabt have no option for what they always allow.
    for o in $options; do
        case $o in --enable-*) grep -q -- "$o" <<<"$known" || options=${options/$o/} ;; esac
    done
    rm -rf "$dir/$set" "$dir/$set.src"
    git init -q "$dir/$set.src"
    git -C "$dir/$set.src" remote add origin "https://github.com/WebAssembly/$repo"
    git -C "$dir/$set.src" sparse-checkout set test/core
    timeout 300 git -C "$dir/$set.src" fetch -q --depth 1 --filter=blob:none origin "$commit"
    timeout 300 git -C "$dir/$set.src" -c advice.detachedHead=false checkout -q "$commit"
    mkdir -p "$dir/$set"
    if [ "$set" = v3 ] || [ "$set" = threads ]; then
        by_wasm_tools "$set" "$files"
        touch "$dir/$set/done"
        return
    fi
    for f in $(eval "ls -d $(printf '%q' "$dir/$set.src/test/core")/$files.wast $(printf '%q' "$dir/$set.src/test/core")/simd/$files.wast" 2>/dev/null); do
        name=$(basename "$f" .wast)
        if [ "$set" = v1 ]; then
            # Version 1 wrote these two in a way wast2json doesn't read. The type written here may be the wrong one: the
            # runner goes by the function's, and --no-check leaves it alone.
            perl -pi -e 's/^\(assert_return_(canonical|arithmetic)_nan (.*)\)\s*$/(assert_return $2 (f64.const nan:$1))\n/' "$f"
        fi
        if [ "$set" = exceptions ]; then
            # Modules with recursive types and with typed references, which wast2json doesn't read. Version 3 has them too.
            perl -0pi -e 's/;; Link-time typing.*//s; s/\(module\n  \(type \$t \(func\)\)\n  \(func \$dummy\).*?(?=;; try_table acts)//s' "$f"
        fi
        # shellcheck disable=SC2086
        if ! wast2json $options "$f" -o "$dir/$set/$name.json" >"$dir/$set/$name.log" 2>&1; then
            rm -f "$dir/$set/$name".*.wasm "$dir/$set/$name.json"
            echo "$name" >>"$dir/$set/unconverted"
        fi
    done
    touch "$dir/$set/done"
}
# Files of the same name are in different folders, so each one's name gets that of its folder.
by_wasm_tools() { # the set and its files
    local set=$1
    (cd "$dir/$set.src/test/core" && find . -path "./${2%\*}*" -name '*.wast' | sort) | while read -r f; do
        name=${f#./} name=${name%.wast} name=${name//\//_}
        if ! wasm-tools json-from-wast "$dir/$set.src/test/core/$f" -o "$dir/$set/$name.json" --wasm-dir "$dir/$set" >"$dir/$set/$name.log" 2>&1; then echo "$name" >>"$dir/$set/unconverted"; fi
    done
    # The modules that are written as text and are valid become binary ones.
    python3 - "$dir/$set" <<'END'
import glob, json, os, subprocess, sys
for f in glob.glob(sys.argv[1] + "/*.json"):
    j = json.load(open(f))
    for c in j["commands"]:
        if c["type"] == "module" and c.get("module_type") == "text":
            text = os.path.join(sys.argv[1], c["filename"])
            subprocess.run(["wasm-tools", "parse", text, "-o", text + ".wasm"], check=True)
            c["filename"] += ".wasm"
            c["module_type"] = "binary"
    json.dump(j, open(f, "w"))
END
}
jobs=()
while read -r set repo commit files options; do
    [ -e "$dir/$set/done" ] && continue
    fetch "$set" "$repo" "$commit" "$files" "$options" &
    jobs+=($!)
done <<<"$sets"
for j in ${jobs[@]+"${jobs[@]}"}; do wait "$j"; done

mkdir -p build
"$blood" build spec.main -o build/spec-runner
# With COMPILE=1, as machine code, and with UNCHECKED=1 as machine code without checks.
exec build/spec-runner ${UNCHECKED:+--unchecked} ${COMPILE:+--compile} "$dir" "$@"
