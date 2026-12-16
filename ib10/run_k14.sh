#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
w=$(realpath -m "${1:?usage: bash ib10/run_k14.sh NEW_OUTPUT_DIR}")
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
python ib10/k14_compact_patch.py "$w/k11.cpp" "$w/k14.cpp"
python ib10/m01_api32_patch.py "$w/k14.cpp" "$w/k14_api32.cpp"
for isa in forced auto; do
 force=0; [[ $isa != forced ]] || force=1
 for mode in 0 1 2; do
  arm=prdu_${isa}_compact$mode
  g++ -std=c++17 -O3 -fopenmp -mavx2 -fPIC -shared -DK5_SHARED=1 -DK4_MODE=0 -DK11_FORCE_AVX2="$force" -DK14_MODE="$mode" -DN03_FUSED=1 -DN03_VEC_SEPARATE=0 -DN10_VECTOR_IO=1 -I"$deps" -Iib03/adapters "$w/k14_api32.cpp" -o "$w/libs/libd_$arm.so"
  python ib03/qualify.py --lib "$w/libs/libd_$arm.so" --name "$arm" --out "$w/$arm-results"
 done
done
timeout 600 python - "$w" <<'PY'
import ctypes,json,sys,time
from pathlib import Path
p=Path(sys.argv[1]);lib=ctypes.CDLL(str(p/'libs/libd_prdu_forced_compact2.so'))
f=lib.d_k14_verify_quotients;f.argtypes=[];f.restype=ctypes.c_uint64
t=time.monotonic();bad=f()
assert bad==0,f'first mismatch at residue {bad-1}'
v={'status':'PASS_EXHAUSTIVE_QUOTIENTS','modulus':998244353,'checked':998244353,'mismatches':0,'wall_s':time.monotonic()-t}
(p/'results/quotients.json').write_text(json.dumps(v,indent=2)+'\n')
print(json.dumps(v))
PY
sha256sum "$w/"*.cpp ib10/k8_oracle.txt > "$w/sources.sha256"
sha256sum "$w/libs/"*.so > "$w/libraries.sha256"
g++ -std=c++17 -O2 -pthread ib10/m01_native.cpp -ldl -o "$w/m01_native"
python ib10/k14_campaign.py "$w"
