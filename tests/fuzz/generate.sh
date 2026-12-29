#!/usr/bin/env bash
# generate.sh FOLDER N...: writes the generated modules of these numbers. A number always gives the same module.
set -euo pipefail
folder=$1; shift
# Not every version of wasm-tools knows this one.
hints=$(wasm-tools smith --help | grep -q -- --branch-hinting-enabled && echo "--branch-hinting-enabled false" || true)
for n in "$@"; do
    python3 -c 'import random, sys; random.seed(int(sys.argv[1])); sys.stdout.buffer.write(random.randbytes(random.choice([300, 1000, 3000, 8000])))' "$n" |
    wasm-tools smith --ensure-termination --fuel 2000 --canonicalize-nans true --max-imports 0 --export-everything true --min-funcs 3 \
        --max-memories 1 --memory-max-size-required true --max-memory32-bytes 6553600 --max-tables 4 --max-table-elements 1000 --table-max-size-required true --max-tags 0 \
        --bulk-memory-enabled true --reference-types-enabled true --simd-enabled true --tail-call-enabled true --extended-const-enabled true \
        --multi-value-enabled true --saturating-float-to-int-enabled true --sign-extension-ops-enabled true \
        --memory64-enabled false --threads-enabled false --exceptions-enabled false --gc-enabled false --relaxed-simd-enabled false --custom-page-sizes-enabled false \
        --custom-descriptors-enabled false --compact-imports-enabled false --shared-everything-threads-enabled false --wide-arithmetic-enabled false \
        --acquire-release-atomics-enabled false --multibyte-array-access-enabled false $hints -o "$folder/$n.wasm"
done
