#!/usr/bin/env bash
# K11: native and no-AVX512 controls on one CPU; no modifications to frozen code.
set -euo pipefail
cd "$(dirname "$0")/.."
w=$(realpath -m "${1:?usage: bash ib10/run_k11.sh NEW_OUTPUT_DIR}")
[[ ! -e "$w" ]] || { echo "Output must not exist: $w" >&2; exit 2; }
mkdir -p "$w/results"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 OMP_DYNAMIC=FALSE
git rev-parse HEAD > "$w/commit.txt"
lscpu > "$w/host.txt"
g++ --version > "$w/compiler.txt"
cmake --version > "$w/cmake.txt"
python -c 'import numpy; print(numpy.__version__)' > "$w/numpy.txt"
grep -m1 '^flags' /proc/cpuinfo > "$w/flags.txt"
grep -qw avx2 "$w/flags.txt" || { echo "AVX2 required" >&2; exit 2; }
bash ib10/build-rooted.sh "$w/build" 2>&1 | tee "$w/root-build.log"
bash ib03/run.sh HEXL "$w/build/HEXL" 2>&1 | tee "$w/HEXL-build.log"
deps="$w/build/F1/fwork/ME032B/deps"
python ib10/k4_patch.py ib10/rooted.cpp "$w/k4.cpp"
python ib10/k5_patch.py "$w/k4.cpp" "$w/k5.cpp"
python ib10/k11_isa_patch.py "$w/k5.cpp" "$w/k11.cpp"
mkdir -p "$w/native" "$w/no512"
for mode in auto forced; do
  force=0
  [[ $mode != forced ]] || force=1
  for schedule in original shifted; do
    k4=0
    [[ $schedule != shifted ]] || k4=2
    arm=prdu_${mode}_${schedule}
    g++ -std=c++17 -O3 -fopenmp -mavx2 -fPIC -shared -DK5_SHARED=1 -DK4_MODE="$k4" -DK11_FORCE_AVX2="$force" -DN03_FUSED=1 -DN03_VEC_SEPARATE=0 -DN10_VECTOR_IO=1 -I"$deps" -Iib03/adapters "$w/k11.cpp" -o "$w/native/libd_$arm.so"
    python ib03/qualify.py --lib "$w/native/libd_$arm.so" --name "$arm" --out "$w/$arm-results"
    ln -s "$w/native/libd_$arm.so" "$w/no512/libd_$arm.so"
  done
done
ln -s "$w/build/HEXL/adapters/libd_hexl.so" "$w/native/libd_hexl.so"
# Build a distinct HEXL copy without its AVX-512 objects or compiler-generated
# AVX-512, retaining the upstream AVX256 probe and native non-512 tuning.
cp -a "$w/build/HEXL/src" "$w/hexl_no512_src"
python ib10/k11_hexl_no512.py "$w/hexl_no512_src"
git -C "$w/hexl_no512_src" diff -- CMakeLists.txt hexl/CMakeLists.txt > "$w/hexl_no512.patch"
cmake -S "$w/hexl_no512_src" -B "$w/hexl_no512_build" -DCMAKE_BUILD_TYPE=Release -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DCMAKE_INSTALL_LIBDIR=lib -DCMAKE_POSITION_INDEPENDENT_CODE=ON -DCMAKE_INSTALL_PREFIX="$w/hexl_no512_install" -DHEXL_TESTING=OFF -DHEXL_BENCHMARK=OFF -DHEXL_DOCS=OFF -DHEXL_SHARED_LIB=ON 2>&1 | tee "$w/hexl_no512_configure.log"
cmake --build "$w/hexl_no512_build" --parallel 2 2>&1 | tee "$w/hexl_no512_build.log"
cmake --install "$w/hexl_no512_build" 2>&1 | tee "$w/hexl_no512_install.log"
python - "$w/hexl_no512_build/compile_commands.json" <<'PY'
import json,sys
v=json.load(open(sys.argv[1]))
c=[x.get('command',' '.join(x.get('arguments',[]))) for x in v if '/hexl/ntt/' in x['file']]
assert c and all('-mno-avx512f' in x for x in c),c
assert all(not any(y in x for y in ('-DHEXL_HAS_AVX512DQ','-DHEXL_HAS_AVX512IFMA','-DHEXL_HAS_AVX512VBMI2')) for x in c)
assert all('ntt-avx512.cpp' not in x for x in c)
print('PASS_HEXL_NO512_COMPILE_COMMANDS',len(c))
PY
cp "$w/hexl_no512_build/compile_commands.json" "$w/hexl_no512_compile_commands.json"
cmake -S ib03 -B "$w/hexl_no512_adapters" -DCMAKE_BUILD_TYPE=Release -DD_HEXL=ON -DCMAKE_PREFIX_PATH="$w/hexl_no512_install" 2>&1 | tee "$w/hexl_no512_adapters.log"
cmake --build "$w/hexl_no512_adapters" --parallel 2 2>&1 | tee -a "$w/hexl_no512_adapters.log"
ln -s "$w/hexl_no512_adapters/libd_hexl.so" "$w/no512/libd_hexl.so"
ldd "$w/native/libd_hexl.so" > "$w/hexl_native_linkage.txt"
ldd "$w/no512/libd_hexl.so" > "$w/hexl_no512_linkage.txt"
grep -F "$w/build/HEXL/install/" "$w/hexl_native_linkage.txt"
grep -F "$w/hexl_no512_install/" "$w/hexl_no512_linkage.txt"
! grep -q 'not found' "$w/hexl_native_linkage.txt" "$w/hexl_no512_linkage.txt"
python ib03/qualify.py --lib "$w/no512/libd_hexl.so" --name hexl_no512 --out "$w/hexl_no512-results"
sha256sum "$w/k4.cpp" "$w/k5.cpp" "$w/k11.cpp" ib10/k8_oracle.txt > "$w/sources.sha256"
sha256sum "$w/native/"*.so "$w/no512/"*.so > "$w/libraries.sha256"
g++ -std=c++17 -O2 -pthread ib10/k11_paired.cpp -ldl -o "$w/k11_paired"
cpu=$(python -c 'import os; print(min(os.sched_getaffinity(0)))')
native='prdu_auto_original:hexl,prdu_auto_shifted:hexl,prdu_auto_shifted:prdu_auto_original,prdu_forced_original:prdu_auto_original,prdu_forced_shifted:prdu_auto_shifted'
forced='prdu_forced_original:hexl,prdu_forced_shifted:hexl,prdu_forced_shifted:prdu_forced_original'
# Each environment gets a fresh process: never load both HEXL builds together.
# All repeats use the same allowed logical CPU. Alternate environment order.
for rep in 0 1 2; do
  if [[ $rep == 1 ]]; then order=(no512 native); else order=(native no512); fi
  for env in "${order[@]}"; do
    pairs="$native"
    [[ $env != no512 ]] || pairs="$forced"
    timeout 1800 "$w/k11_paired" --cpu "$cpu" --libs "$w/$env" --oracle ib10/k8_oracle.txt --reps 20 --pairs "$pairs" --out "$w/results/${env}_${rep}.json"
  done
done
python ib10/k11_summarize.py "$w"
