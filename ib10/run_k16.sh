#!/usr/bin/env bash
# K16: combine K14 compact boundary tables with K13b lazy inverse prefix.
set -euo pipefail
cd "$(dirname "$0")/.."
w=$(realpath -m "${1:?usage: bash ib10/run_k16.sh NEW_OUTPUT_DIR}")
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
echo "auto_isa=$auto" > "$w/isa.txt"

bash ib10/build-rooted.sh "$w/build" 2>&1 | tee "$w/root-build.log"
bash ib03/run.sh HEXL "$w/build/HEXL" 2>&1 | tee "$w/HEXL-build.log"
ln -s "$w/build/HEXL/adapters/libd_hexl.so" "$w/libs/libd_hexl.so"
ln -s "$w/build/libs/libd_root_io.so" "$w/libs/libd_root_io.so"

deps="$w/build/F1/fwork/ME032B/deps"
python ib10/k4_patch.py ib10/rooted.cpp "$w/k4.cpp"
python ib10/k5_patch.py "$w/k4.cpp" "$w/k5.cpp"
python ib10/k11_isa_patch.py "$w/k5.cpp" "$w/k11.cpp"
python ib10/k13b_lazy_patch.py "$w/k11.cpp" "$w/k13b.cpp"
python ib10/k14_compact_patch.py "$w/k13b.cpp" "$w/k16.cpp"
python ib10/m01_api32_patch.py "$w/k16.cpp" "$w/k16_api32.cpp"

build_arm(){
 local arm="$1" k4="$2" k13="$3" k14="$4"
 g++ -std=c++17 -O3 -fopenmp -mavx2 -fPIC -shared \
   -DK5_SHARED=1 -DK4_MODE="$k4" -DK11_FORCE_AVX2=0 -DK13_MODE="$k13" -DK14_MODE="$k14" \
   -DN03_FUSED=1 -DN03_VEC_SEPARATE=0 -DN10_VECTOR_IO=1 \
   -I"$deps" -Iib03/adapters "$w/k16_api32.cpp" -o "$w/libs/libd_$arm.so"
}
# original vs shifted DIT schedule (K4_MODE 0/2) x compact 0/1/2 x lazy prefix 0/2
build_arm prdu_auto_original_c0_k0       0 0 0
build_arm prdu_auto_original_c1_k0       0 0 1
build_arm prdu_auto_original_c2_k0       0 0 2
build_arm prdu_auto_original_c0_k13_2    0 2 0
build_arm prdu_auto_original_c1_k13_2    0 2 1
build_arm prdu_auto_original_c2_k13_2    0 2 2
build_arm prdu_auto_shifted_c0_k0        2 0 0
build_arm prdu_auto_shifted_c2_k0        2 0 2
build_arm prdu_auto_shifted_c0_k13_2     2 2 0
build_arm prdu_auto_shifted_c1_k13_2     2 2 1
build_arm prdu_auto_shifted_c2_k13_2     2 2 2

sha256sum "$w/"*.cpp ib10/k8_oracle.txt ib03/sources.lock > "$w/sources.sha256"
sha256sum "$w/libs/"*.so > "$w/libraries.sha256"
g++ -std=c++17 -O2 -pthread ib10/k15_native.cpp -ldl -o "$w/k15_native"
python ib10/k16_campaign.py "$w"
