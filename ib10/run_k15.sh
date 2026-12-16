#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
w=$(realpath -m "${1:?usage: bash ib10/run_k15.sh NEW_OUTPUT_DIR}")
[[ ! -e "$w" ]] || exit 2
mkdir -p "$w/results" "$w/libs"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 OMP_DYNAMIC=FALSE
git rev-parse HEAD > "$w/commit.txt"
lscpu > "$w/host.txt"
grep -m1 '^flags' /proc/cpuinfo > "$w/flags.txt"
g++ --version > "$w/compiler.txt"
grep -qw avx2 "$w/flags.txt"
auto=2
if grep -qw avx512f "$w/flags.txt" && grep -qw avx512ifma "$w/flags.txt"; then auto=512; fi
bash ib10/build-rooted.sh "$w/build" 2>&1 | tee "$w/root-build.log"
for pair in HEXL:hexl SEAL:seal OpenFHE:openfhe IBM:ibm_scalar; do
 engine=${pair%:*}; name=${pair#*:}
 bash ib03/run.sh "$engine" "$w/build/$engine" 2>&1 | tee "$w/$engine-build.log"
 ln -s "$w/build/$engine/adapters/libd_$name.so" "$w/libs/libd_$name.so"
done
ln -s "$w/build/libs/libd_root_io.so" "$w/libs/libd_root_io.so"
deps="$w/build/F1/fwork/ME032B/deps"
python ib10/k4_patch.py ib10/rooted.cpp "$w/k4.cpp"
python ib10/k5_patch.py "$w/k4.cpp" "$w/k5.cpp"
python ib10/k11_isa_patch.py "$w/k5.cpp" "$w/k11.cpp"
python ib10/k13b_lazy_patch.py "$w/k11.cpp" "$w/k13b.cpp"
python ib10/m01_api32_patch.py "$w/k13b.cpp" "$w/k13c.cpp"
python ib10/k14_compact_patch.py "$w/k11.cpp" "$w/k14.cpp"
python ib10/m01_api32_patch.py "$w/k14.cpp" "$w/k14_api32.cpp"
build_arm(){
 local arm="$1" force="$2" k4="$3" mode="$4" compact="$5" src="$6"
 g++ -std=c++17 -O3 -fopenmp -mavx2 -fPIC -shared -DK5_SHARED=1 -DK4_MODE="$k4" -DK11_FORCE_AVX2="$force" -DK13_MODE="$mode" -DK14_MODE="$compact" -DN03_FUSED=1 -DN03_VEC_SEPARATE=0 -DN10_VECTOR_IO=1 -I"$deps" -Iib03/adapters "$src" -o "$w/libs/libd_$arm.so"
 python ib03/qualify.py --lib "$w/libs/libd_$arm.so" --name "$arm" --out "$w/$arm-results"
}
build_arm prdu_forced_original 1 0 0 0 "$w/k13c.cpp"
build_arm prdu_auto_original_k13_0 0 0 0 0 "$w/k13c.cpp"
build_arm prdu_auto_shifted_k13_0 0 2 0 0 "$w/k13c.cpp"
if [[ $auto == 512 ]]; then
 build_arm prdu_auto_original_k13_2 0 0 2 0 "$w/k13c.cpp"
 build_arm prdu_auto_shifted_k13_2 0 2 2 0 "$w/k13c.cpp"
fi
for mode in 1 2; do
 build_arm "prdu_forced_compact$mode" 1 0 0 "$mode" "$w/k14_api32.cpp"
 build_arm "prdu_auto_compact$mode" 0 0 0 "$mode" "$w/k14_api32.cpp"
done
sha256sum "$w/"*.cpp ib10/k8_oracle.txt ib03/sources.lock > "$w/sources.sha256"
sha256sum "$w/libs/"*.so > "$w/libraries.sha256"
g++ -std=c++17 -O2 -pthread ib10/k15_native.cpp -ldl -o "$w/k15_native"
python ib10/k15_campaign.py "$w"
