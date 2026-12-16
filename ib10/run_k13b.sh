#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
w=$(realpath -m "${1:?usage: bash ib10/run_k13b.sh NEW_OUTPUT_DIR}")
[[ ! -e "$w" ]] || exit 2
mkdir -p "$w/results" "$w/libs"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_DYNAMIC=FALSE
git rev-parse HEAD > "$w/commit.txt"
lscpu > "$w/host.txt"
grep -m1 '^flags' /proc/cpuinfo > "$w/flags.txt"
g++ --version > "$w/compiler.txt"
if ! grep -qw avx512f "$w/flags.txt" || ! grep -qw avx512ifma "$w/flags.txt"; then
 echo '{"status":"N/A_ISA","reason":"native AVX512F and IFMA required for existing dispatch"}' | tee "$w/results/summary.json"
 exit 0
fi
bash ib10/build-rooted.sh "$w/build" 2>&1 | tee "$w/root-build.log"
deps="$w/build/F1/fwork/ME032B/deps"
python ib10/k4_patch.py ib10/rooted.cpp "$w/k4.cpp"
python ib10/k5_patch.py "$w/k4.cpp" "$w/k5.cpp"
python ib10/k11_isa_patch.py "$w/k5.cpp" "$w/k11.cpp"
python ib10/k13b_lazy_patch.py "$w/k11.cpp" "$w/k13.cpp"
for schedule in original shifted; do
 k4=0; [[ $schedule != shifted ]] || k4=2
 for mode in 0 1 2; do
  arm=prdu_auto_${schedule}_k13_$mode
  g++ -std=c++17 -O3 -fopenmp -mavx2 -fPIC -shared -DK5_SHARED=1 -DK4_MODE="$k4" -DK11_FORCE_AVX2=0 -DK13_MODE="$mode" -DN03_FUSED=1 -DN03_VEC_SEPARATE=0 -DN10_VECTOR_IO=1 -I"$deps" -Iib03/adapters "$w/k13.cpp" -o "$w/libs/libd_$arm.so"
  python ib03/qualify.py --lib "$w/libs/libd_$arm.so" --name "$arm" --out "$w/$arm-results"
 done
done
sha256sum "$w/"*.cpp ib10/k8_oracle.txt > "$w/sources.sha256"
sha256sum "$w/libs/"*.so > "$w/libraries.sha256"
g++ -std=c++17 -O2 -pthread ib10/k13_paired.cpp -ldl -o "$w/k13_paired"
cpu=$(python -c 'import os; print(min(os.sched_getaffinity(0)))')
for rep in 0 1 2; do
 timeout 1800 "$w/k13_paired" --cpu "$cpu" --libs "$w/libs" --oracle ib10/k8_oracle.txt --reps 20 --pairs 'prdu_auto_original_k13_1:prdu_auto_original_k13_0,prdu_auto_shifted_k13_1:prdu_auto_shifted_k13_0,prdu_auto_original_k13_2:prdu_auto_original_k13_0,prdu_auto_shifted_k13_2:prdu_auto_shifted_k13_0' --out "$w/results/native_$rep.json" | tee "$w/witness_$rep.log"
done
python ib10/k13b_summary.py "$w"
