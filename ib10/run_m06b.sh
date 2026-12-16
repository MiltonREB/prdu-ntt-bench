#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
w=$(realpath -m "${1:?usage: bash ib10/run_m06b.sh NEW_OUTPUT_DIR}")
[[ ! -e "$w" ]] || exit 2
mkdir -p "$w/results" "$w/libs"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_DYNAMIC=FALSE
git rev-parse HEAD > "$w/commit.txt"
lscpu > "$w/host.txt"
grep -m1 '^flags' /proc/cpuinfo > "$w/flags.txt"
g++ --version > "$w/compiler.txt"
grep -qw avx2 "$w/flags.txt"
bash ib10/build-rooted.sh "$w/build" 2>&1 | tee "$w/root-build.log"
bash ib03/run.sh HEXL "$w/build/HEXL" 2>&1 | tee "$w/HEXL-build.log"
deps="$w/build/F1/fwork/ME032B/deps"
python ib10/k4_patch.py ib10/rooted.cpp "$w/k4.cpp"
python ib10/k5_patch.py "$w/k4.cpp" "$w/k5.cpp"
python ib10/k11_isa_patch.py "$w/k5.cpp" "$w/k11.cpp"
python ib10/m01_api32_patch.py "$w/k11.cpp" "$w/m01.cpp"
for mode in forced auto; do
 force=0; [[ $mode != forced ]] || force=1
 for schedule in original shifted; do
  k4=0; [[ $schedule != shifted ]] || k4=2
  arm=prdu_${mode}_${schedule}
  g++ -std=c++17 -O3 -fopenmp -mavx2 -fPIC -shared -DK5_SHARED=1 -DK4_MODE="$k4" -DK11_FORCE_AVX2="$force" -DN03_FUSED=1 -DN03_VEC_SEPARATE=0 -DN10_VECTOR_IO=1 -I"$deps" -Iib03/adapters "$w/m01.cpp" -o "$w/libs/libd_$arm.so"
  python ib03/qualify.py --lib "$w/libs/libd_$arm.so" --name "$arm" --out "$w/$arm-results"
 done
done
ln -s "$w/build/HEXL/adapters/libd_hexl.so" "$w/libs/libd_hexl.so"
sha256sum "$w/"*.cpp ib10/k8_oracle.txt ib10/m06_selector.py ib10/m06_training.json ib10/m06b_selector.py ib10/m06b_holdout.py > "$w/sources.sha256"
sha256sum "$w/libs/"*.so > "$w/libraries.sha256"
g++ -std=c++17 -O2 -pthread ib10/m04_product.cpp -ldl -o "$w/m06b_product"
sudo "$(command -v python)" ib10/m06b_holdout.py "$w"
