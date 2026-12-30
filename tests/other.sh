#!/usr/bin/env bash
# Builds the project in tests/other in a folder of its own, where it gets the packages `wasm` and `native` through git, as
# other repositories do. It takes the last commit, not what is uncommitted. It needs wat2wasm.
# tests/other.sh [times]: also measures calls between the host and a module.
set -euo pipefail
cd "$(dirname "$0")/.."
blood=${BLOOD:-$HOME/.plasma/bin/plasma}; [ -x "$blood" ] || blood=$(command -v "$blood" || echo blood)
repo=$PWD rev=$(git rev-parse HEAD) out=$PWD/build/other
# Outside this repository, whose workspace.blood would count otherwise.
app=$(mktemp -d); trap 'rm -rf "$app"' EXIT
mkdir -p "$out"
wat2wasm tests/other/calls.wat -o "$out/calls.wasm"
cp tests/other/main.blood "$app/"
dep() { echo "Dep { name: \"$1\", source: .Git { url: \"file://$repo\", rev: \"$rev\", path: \"$1\" }, caps: []$2 }"; }
cat >"$app/package.blood" <<P
Package {
    name: "other"
    entry: "other.main"
    toolchain: "0.0.26"
    deps: [
        $(dep wasm "")
        $(dep native ", allow_ffi: true")
    ]
    caps: [.Clock, .Env, .Fs, .Stdio]
    ffi: Ffi {}
}
P
cd "$app"
export BLOOD_PKG_ALLOW_LOCAL=1
"$blood" pkg lock
"$blood" build other.main -o "$out/other"
"$out/other" "$out/calls.wasm" "$@"
