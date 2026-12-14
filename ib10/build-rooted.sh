#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
out=$(realpath -m "$1")
bash ib09/build-ablation.sh "$out"
deps="$out/F1/fwork/ME032B/deps"
python ib10/root_patch.py "$deps/n0921e.inc"
sha256sum "$deps/n0921e.inc" "$deps/n0921root.inc" > "$out/root_sources.sha256"
for arm in root_sep root_boundary root_io; do
 f=1; v=0; io=0
 if [[ $arm == root_sep ]]; then f=0; v=1; fi
 if [[ $arm == root_io ]]; then io=1; fi
 g++ -std=c++17 -O3 -fopenmp -mavx2 -fPIC -shared -DN03_FUSED="$f" -DN03_VEC_SEPARATE="$v" -DN10_VECTOR_IO="$io" -I"$deps" -Iib03/adapters ib10/rooted.cpp -o "$out/libs/libd_$arm.so"
 python ib03/qualify.py --lib "$out/libs/libd_$arm.so" --name "$arm" --out "$out/$arm-results"
done
(cd "$out/libs" && sha256sum *.so > "$out/libraries.sha256")
