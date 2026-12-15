#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
w=$(realpath -m "${1:?usage: bash ib10/run_m02.sh NEW_OUTPUT_DIR}")
[[ ! -e "$w" ]] || exit 2
mkdir -p "$w/results" "$w/libs"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_DYNAMIC=FALSE
git rev-parse HEAD > "$w/commit.txt"
lscpu > "$w/host.txt"
grep -m1 '^flags' /proc/cpuinfo > "$w/flags.txt"
g++ --version > "$w/compiler.txt"
grep -qw avx2 "$w/flags.txt"
bash ib10/build-rooted.sh "$w/build" 2>&1 | tee "$w/root-build.log"
deps="$w/build/F1/fwork/ME032B/deps"
python ib10/k4_patch.py ib10/rooted.cpp "$w/k4.cpp"
python ib10/k5_patch.py "$w/k4.cpp" "$w/k5.cpp"
python ib10/k11_isa_patch.py "$w/k5.cpp" "$w/k11.cpp"
python ib10/m02_cache_patch.py "$w/k11.cpp" "$w/m02.cpp"
for tile in 0 16 64 256 1024; do
 arm=prdu_forced_tile$tile
 g++ -std=c++17 -O3 -fopenmp -mavx2 -fPIC -shared -DK5_SHARED=1 -DK4_MODE=0 -DK11_FORCE_AVX2=1 -DM02_TILE="$tile" -DN03_FUSED=1 -DN03_VEC_SEPARATE=0 -DN10_VECTOR_IO=1 -I"$deps" -Iib03/adapters "$w/m02.cpp" -o "$w/libs/libd_$arm.so"
 python ib03/qualify.py --lib "$w/libs/libd_$arm.so" --name "$arm" --out "$w/$arm-results"
done
g++ -std=c++17 -O3 -fopenmp -mavx2 -fPIC -shared -DK5_SHARED=1 -DK4_MODE=2 -DK11_FORCE_AVX2=1 -DN03_FUSED=1 -DN03_VEC_SEPARATE=0 -DN10_VECTOR_IO=1 -I"$deps" -Iib03/adapters "$w/k11.cpp" -o "$w/libs/libd_prdu_forced_shifted.so"
python ib03/qualify.py --lib "$w/libs/libd_prdu_forced_shifted.so" --name prdu_forced_shifted --out "$w/prdu_forced_shifted-results"
sha256sum "$w/"*.cpp ib10/k8_oracle.txt > "$w/sources.sha256"
sha256sum "$w/libs/"*.so > "$w/libraries.sha256"
g++ -std=c++17 -O2 -pthread ib10/k11_paired.cpp -ldl -o "$w/m02_paired"
cpu=$(python -c 'import os; print(min(os.sched_getaffinity(0)))')
pairs='prdu_forced_tile16:prdu_forced_tile0,prdu_forced_tile64:prdu_forced_tile0,prdu_forced_tile256:prdu_forced_tile0,prdu_forced_tile1024:prdu_forced_tile0,prdu_forced_shifted:prdu_forced_tile0'
for rep in 0 1 2; do
 timeout 1800 "$w/m02_paired" --cpu "$cpu" --libs "$w/libs" --oracle ib10/k8_oracle.txt --reps 20 --pairs "$pairs" --out "$w/results/native_$rep.json"
done
# Hardware counters are a separate diagnostic, not silently assumed available.
if command -v perf >/dev/null && perf stat -e cycles,instructions,cache-references,cache-misses -- true > "$w/perf_probe.log" 2>&1; then
 for tile in 0 16 64 256 1024; do
  arm=prdu_forced_tile$tile
  # Includes benchmark harness and oracle overhead; diagnostic only.
  perf stat -x, -e cycles,instructions,cache-references,cache-misses -o "$w/perf_$tile.txt" -- "$w/m02_paired" --cpu "$cpu" --libs "$w/libs" --oracle ib10/k8_oracle.txt --reps 4 --pairs "$arm:$arm" --sizes 1048576 --ops inverse --out "$w/results/perf_$tile.json"
 done
else
 echo 'N/A: hardware counters unavailable; no cache-miss performance claim' > "$w/perf_status.txt"
fi
python ib10/m02_summarize.py "$w"
