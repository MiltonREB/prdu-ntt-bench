#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
root=$PWD; out=$(realpath -m "$1")
mkdir -p "$out/libs"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_DYNAMIC=FALSE
grep -qw avx2 /proc/cpuinfo
for engine in F1 HEXL SEAL OpenFHE IBM; do
 bash "$root/ib03/run.sh" "$engine" "$out/$engine"
done
w="$out/F1"; deps="$w/fwork/ME032B/deps"
g++ -std=c++17 -O3 -fopenmp -mavx2 -fPIC -shared -DIB_VARIANT=2 -I"$deps" "$root/ib03/adapters/f_bridge_variants.cpp" -o "$out/libs/libd_opt.so"
g++ -std=c++17 -O3 -fopenmp -mavx2 -fPIC -shared -DN03_FUSED=1 -I"$deps" -I"$root/ib03/adapters" "$root/ib08/boundary.cpp" -o "$out/libs/libd_boundary.so"
for pair in F1:prdu_f1 HEXL:hexl SEAL:seal OpenFHE:openfhe IBM:ibm_scalar; do
 engine=${pair%:*}; name=${pair#*:}; ln -s "$out/$engine/adapters/libd_$name.so" "$out/libs/libd_$name.so"
done
if [[ -f "$out/IBM/adapters/libd_ibm_ifma.so" ]]; then ln -s "$out/IBM/adapters/libd_ibm_ifma.so" "$out/libs/libd_ibm_ifma.so"; fi
(cd "$out/libs" && sha256sum *.so > "$out/libraries.sha256")
