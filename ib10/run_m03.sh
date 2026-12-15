#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
w=$(realpath -m "${1:?usage: bash ib10/run_m03.sh NEW_OUTPUT_DIR}")
[[ ! -e "$w" ]] || exit 2
mkdir -p "$w/results" "$w/libs"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 OMP_DYNAMIC=FALSE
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
python ib10/m03_pack_patch.py "$w/k11.cpp" "$w/m03.cpp"
for mode in 0 1 2; do
 arm=prdu_forced_pack$mode
 g++ -std=c++17 -O3 -fopenmp -mavx2 -fPIC -shared -DK5_SHARED=1 -DK4_MODE=0 -DK11_FORCE_AVX2=1 -DM03_MODE="$mode" -DN03_FUSED=1 -DN03_VEC_SEPARATE=0 -DN10_VECTOR_IO=1 -I"$deps" -Iib03/adapters "$w/m03.cpp" -o "$w/libs/libd_$arm.so"
 python ib03/qualify.py --lib "$w/libs/libd_$arm.so" --name "$arm" --out "$w/$arm-results"
done
sha256sum "$w/"*.cpp ib10/k8_oracle.txt > "$w/sources.sha256"
sha256sum "$w/libs/"*.so > "$w/libraries.sha256"
g++ -std=c++17 -O2 -pthread ib10/k11_paired.cpp -ldl -o "$w/m03_paired"
g++ -std=c++17 -O2 -pthread ib10/m03_native.cpp -ldl -o "$w/m03_native"
cpu=$(python -c 'import os; print(min(os.sched_getaffinity(0)))')
for rep in 0 1 2; do
 timeout 1800 "$w/m03_paired" --cpu "$cpu" --libs "$w/libs" --oracle ib10/k8_oracle.txt --reps 20 --pairs 'prdu_forced_pack1:prdu_forced_pack0,prdu_forced_pack2:prdu_forced_pack0' --out "$w/results/paired_$rep.json"
done
python ib10/m03_campaign.py "$w"
