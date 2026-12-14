#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
root=$PWD; out=$(realpath -m "$1")
mkdir -p "$out/libs"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_DYNAMIC=FALSE
bash ib03/run.sh F1 "$out/F1"
deps="$out/F1/fwork/ME032B/deps"
g++ -std=c++17 -O3 -fopenmp -mavx2 -fPIC -shared -DIB_VARIANT=2 -I"$deps" ib03/adapters/f_bridge_variants.cpp -o "$out/libs/libd_opt.so"
for arm in reciprocal vector_sep boundary; do
 f=0; v=0
 [[ $arm != boundary ]] || f=1
 [[ $arm != vector_sep ]] || v=1
 g++ -std=c++17 -O3 -fopenmp -mavx2 -fPIC -shared -DN03_FUSED="$f" -DN03_VEC_SEPARATE="$v" -I"$deps" -Iib03/adapters ib09/ablation.cpp -o "$out/libs/libd_$arm.so"
done
for arm in opt reciprocal vector_sep boundary; do
 python ib03/qualify.py --lib "$out/libs/libd_$arm.so" --name "$arm" --out "$out/$arm-results"
done
(cd "$out/libs" && sha256sum *.so > "$out/libraries.sha256")
