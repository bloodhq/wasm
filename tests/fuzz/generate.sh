#!/usr/bin/env bash
# generate.sh [--v3] FOLDER N...: writes the generated modules of these numbers. A number always gives the same module.
# --v3: with what version 3 of WebAssembly has, but for the vector instructions that may differ.
set -euo pipefail
v3=false memories=1 tags=0
if [ "$1" = --v3 ]; then v3=true memories=3 tags=3; shift; fi
folder=$1; shift
for n in "$@"; do
    python3 -c 'import random, sys; random.seed(int(sys.argv[1])); sys.stdout.buffer.write(random.randbytes(random.choice([300, 1000, 3000, 8000])))' "$n" |
    wasm-tools smith --ensure-termination --fuel 2000 --canonicalize-nans true --max-imports 0 --export-everything true --min-funcs 3 \
        --max-memories $memories --memory-max-size-required true --max-memory32-bytes 6553600 --max-memory64-bytes 6553600 --max-tables 4 --max-table-elements 1000 --table-max-size-required true --max-tags $tags \
        --bulk-memory-enabled true --reference-types-enabled true --simd-enabled true --tail-call-enabled true --extended-const-enabled true \
        --multi-value-enabled true --saturating-float-to-int-enabled true --sign-extension-ops-enabled true \
        --memory64-enabled $v3 --threads-enabled false --exceptions-enabled $v3 --gc-enabled $v3 --relaxed-simd-enabled false --custom-page-sizes-enabled false \
        --custom-descriptors-enabled false --compact-imports-enabled false --shared-everything-threads-enabled false --wide-arithmetic-enabled false \
        --acquire-release-atomics-enabled false --multibyte-array-access-enabled false --branch-hinting-enabled false -o "$folder/$n.wasm"
done
