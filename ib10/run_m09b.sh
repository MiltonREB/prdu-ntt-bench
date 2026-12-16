#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
w=$(realpath -m "${1:?usage: bash ib10/run_m09b.sh NEW_OUTPUT_DIR}")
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
bash ib03/run.sh HEXL "$w/build/HEXL" 2>&1 | tee "$w/HEXL-build.log"
ln -s "$w/build/HEXL/adapters/libd_hexl.so" "$w/libs/libd_hexl.so"
deps="$w/build/F1/fwork/ME032B/deps"
python ib10/k4_patch.py ib10/rooted.cpp "$w/k4.cpp"
python ib10/k5_patch.py "$w/k4.cpp" "$w/k5.cpp"
python ib10/k11_isa_patch.py "$w/k5.cpp" "$w/k11.cpp"
python ib10/k14_compact_patch.py "$w/k11.cpp" "$w/k14.cpp"
python ib10/k13b_lazy_patch.py "$w/k14.cpp" "$w/k16_prefix.cpp"
python ib10/m01_api32_patch.py "$w/k16_prefix.cpp" "$w/k16.cpp"
build_arm(){
 local arm="$1" force="$2" k4="$3" mode="$4" compact="$5" src="$6"
 g++ -std=c++17 -O3 -fopenmp -mavx2 -fPIC -shared -DK5_SHARED=1 -DK4_MODE="$k4" -DK11_FORCE_AVX2="$force" -DK13_MODE="$mode" -DK14_MODE="$compact" -DN03_FUSED=1 -DN03_VEC_SEPARATE=0 -DN10_VECTOR_IO=1 -I"$deps" -Iib03/adapters "$src" -o "$w/libs/libd_$arm.so"
 python ib03/qualify.py --lib "$w/libs/libd_$arm.so" --name "$arm" --out "$w/$arm-results"
}
# Restricted, predeclared catalog: original schedule except shifted lazy control.
for isa in forced auto; do
 force=0; [[ $isa != forced ]] || force=1
 for compact in 0 1 2; do
  build_arm "prdu_${isa}_original_c${compact}_k13_0" "$force" 0 0 "$compact" "$w/k16.cpp"
 done
done
if [[ $auto == 512 ]]; then
 for compact in 0 2; do
  build_arm "prdu_auto_original_c${compact}_k13_2" 0 0 2 "$compact" "$w/k16.cpp"
 done
 build_arm prdu_auto_shifted_c2_k13_2 0 2 2 2 "$w/k16.cpp"
fi
timeout 600 python - "$w" <<'PY'
import ctypes,json,sys,time
from pathlib import Path
p=Path(sys.argv[1]);lib=ctypes.CDLL(str(p/'libs/libd_prdu_forced_original_c2_k13_0.so'))
f=lib.d_k14_verify_quotients;f.argtypes=[];f.restype=ctypes.c_uint64
t=time.monotonic();bad=f()
assert bad==0,f'first mismatch at residue {bad-1}'
v={'status':'PASS_EXHAUSTIVE_QUOTIENTS','modulus':998244353,'checked':998244353,'mismatches':0,'wall_s':time.monotonic()-t}
(p/'results/quotients.json').write_text(json.dumps(v,indent=2)+'\n')
print(json.dumps(v))
PY
sha256sum "$w/"*.cpp ib10/k8_oracle.txt ib03/sources.lock ib10/m08_training.json ib10/m08_selector.py ib10/m09b_holdout.py > "$w/sources.sha256"
sha256sum "$w/libs/"*.so > "$w/libraries.sha256"
g++ -std=c++17 -O2 -pthread ib10/m07_product.cpp -ldl -o "$w/m09b_product"
python -m py_compile ib10/m08_selector.py ib10/m09b_holdout.py
limit="${2:?usage: run_m09b.sh NEW_OUTPUT_DIR 2_or_4}"
[[ "$limit" == 2 || "$limit" == 4 ]]
cpus=$(python -c 'import os,sys; n=int(sys.argv[1]); a=sorted(os.sched_getaffinity(0)); assert len(a)>=n; print(",".join(map(str,a[:n])))' "$limit")
printf '%s\n' "$cpus" > "$w/affinity.txt"
sudo env M09B_EXPECT_WORKERS="$limit" taskset -c "$cpus" "$(command -v python)" ib10/m09b_holdout.py "$w"
