#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
w=$(realpath -m "${1:?usage: bash ib10/run_k12.sh NEW_OUTPUT_DIR}")
[[ ! -e "$w" ]] || exit 2
mkdir -p "$w/results" "$w/libs"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 OMP_DYNAMIC=FALSE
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
python ib10/k12_inverse_patch.py "$w/k11.cpp" "$w/k12.cpp"
for schedule in original shifted; do
  mode=0
  [[ $schedule != shifted ]] || mode=2
  for fuse in 0 1; do
    arm=prdu_auto_${schedule}
    [[ $fuse == 0 ]] || arm=prdu_auto_fused_${schedule}
    g++ -std=c++17 -O3 -fopenmp -mavx2 -fPIC -shared -DK5_SHARED=1 -DK4_MODE="$mode" -DK11_FORCE_AVX2=0 -DK12_FUSE="$fuse" -DN03_FUSED=1 -DN03_VEC_SEPARATE=0 -DN10_VECTOR_IO=1 -I"$deps" -Iib03/adapters "$w/k12.cpp" -o "$w/libs/libd_$arm.so"
    python ib03/qualify.py --lib "$w/libs/libd_$arm.so" --name "$arm" --out "$w/$arm-results"
  done
done
ln -s "$w/build/HEXL/adapters/libd_hexl.so" "$w/libs/libd_hexl.so"
sha256sum "$w/"*.cpp ib10/k8_oracle.txt > "$w/sources.sha256"
sha256sum "$w/libs/"*.so > "$w/libraries.sha256"
g++ -std=c++17 -O2 -pthread ib10/k11_paired.cpp -ldl -o "$w/k12_paired"
cpu=$(python -c 'import os; print(min(os.sched_getaffinity(0)))')
pairs='prdu_auto_fused_original:prdu_auto_original,prdu_auto_fused_shifted:prdu_auto_shifted,prdu_auto_original:hexl,prdu_auto_shifted:hexl,prdu_auto_fused_original:hexl,prdu_auto_fused_shifted:hexl'
for rep in 0 1 2; do
 timeout 1800 "$w/k12_paired" --cpu "$cpu" --libs "$w/libs" --oracle ib10/k8_oracle.txt --reps 20 --pairs "$pairs" --out "$w/results/native_$rep.json"
done
python ib10/k12_summarize.py "$w"
