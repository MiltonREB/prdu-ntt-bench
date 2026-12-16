#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
w=$(realpath -m "${1:?usage: bash ib10/run_g6b_smoke.sh NEW_OUTPUT_DIR}")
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
# Build two benchmark-only drivers from identical frozen sources.
python - "$w" <<'PY'
from pathlib import Path
import sys,subprocess,hashlib
w=Path(sys.argv[1])
expected={'k11_paired.cpp':'c858b378cb226a14791a8b0784a41cae0dc980a8','m07_product.cpp':'909b5d757ab8e4f0b8b99848a3341d3a13332460','k8_sha256.hpp':'d8dab336a0fe7caacbb7c5b028899bece5481d31'}
files={}
for name,sha in expected.items():
 data=Path('ib10',name).read_bytes()
 assert hashlib.sha1(f'blob {len(data)}\\0'.replace('\\0',chr(0)).encode()+data).hexdigest()==sha,name
 files[name]=data
for phase,salt in [('calibration',0x160601),('holdout',0x160602)]:
 d=w/('g6b_'+phase);d.mkdir()
 s=files['k11_paired.cpp'].decode()
 start=s.index('  if (c == 0) {',s.index('static void case_operands'))
 end=s.index('\n}',start)
 s=s[:start]+f'  lcg_fill(a, mix_seed(n, c, 1) ^ {salt}ULL);\n  lcg_fill(b, mix_seed(n, c, 2) ^ {salt}ULL);'+s[end:]
 (d/'k11_paired.cpp').write_text(s)
 for name in ('m07_product.cpp','k8_sha256.hpp'):(d/name).write_bytes(files[name])
 subprocess.run(['g++','-std=c++17','-O2','-pthread',str(d/'m07_product.cpp'),'-ldl','-o',str(d/'g6_product')],check=True)
PY
sha256sum "$w"/g6b_*/* ib10/g6b_*oracle.txt ib10/g6b_smoke.py > "$w/g6b-sources.sha256"
python -m py_compile ib10/g6b_smoke.py
sudo "$(command -v python)" ib10/g6b_smoke.py "$w"
