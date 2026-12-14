#!/usr/bin/env bash
set -euo pipefail
root=$(cd "$(dirname "$0")" && pwd); engine=$1; work=$(realpath -m "$2"); mkdir -p "$work"; cd "$work"
lscpu > host.txt; g++ --version > compiler.txt; cmake --version > cmake.txt
read -r _ repo sha < <(awk -v k="$engine" '$1==k {print; exit}' "$root/sources.lock")
[[ "$sha" =~ ^[0-9a-f]{40}$ ]]
git init src; git -C src remote add origin "$repo"; git -C src fetch --depth 1 origin "$sha"; git -C src checkout --detach FETCH_HEAD
[[ $(git -C src rev-parse HEAD) == "$sha" ]]
git -C src submodule update --init --recursive
git -C src submodule status --recursive > submodules.txt
printf '%s %s\n' "$repo" "$sha" > source.txt
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
case "$engine" in
 F1)
  mkdir adapters
  (cd src; echo '735b19ab3cf1818f6aae4e0e6a93b5355999ef9d51bc8eec40cef747e4aaabd1  me032b/me032b.zip' | sha256sum -c -)
  unzip -q src/me032b/me032b.zip -d fwork
  (cd fwork/ME032B
   sha256sum -c SHA256SUMS > "$work/original_manifest.log"
   cp "$work/src/me032h/wide.inc" "$work/src/me032i/lanes.inc" deps/
   patch -o deps/n0921h.inc deps/n0921.inc < "$work/src/me032h/stage.patch"
   patch -o deps/n0921i.inc deps/n0921h.inc < "$work/src/me032i/lanes.patch"
   sed '1i static bool force_avx2=false;' deps/n0921i.inc | sed 's/__builtin_cpu_supports("avx512f")/(!force_avx2 \&\& __builtin_cpu_supports("avx512f"))/g' > deps/n0921e.inc
   sed -i 's/explicit Plan(size_t size,int threads)/explicit Plan(size_t size,int threads,bool inverse=false)/;s@wlen=power(G,(P-1)/n)@wlen=power(inverse?power(G,P-2):G,(P-1)/n)@' deps/n0921e.inc
   sha256sum deps/n0921e.inc deps/wide.inc deps/lanes.inc > "$work/generated_sources.sha256"
   g++ -std=c++17 -O3 -fopenmp -mavx2 -fPIC -shared -Ideps "$root/adapters/f_bridge.cpp" -o "$work/adapters/libd_prdu_f1.so"
  ) 2>&1 | tee f1-build.log
  libs=(prdu_f1);;
 IBM)
  extra=(-DD_IBM="$work/src"); libs=(ibm_scalar)
  if grep -qw avx512ifma /proc/cpuinfo && grep -qw avx512dq /proc/cpuinfo && grep -qw avx512f /proc/cpuinfo; then extra+=(-DD_IFMA=ON); libs+=(ibm_ifma); else echo 'N/A: IFMA unavailable' > ifma.txt; fi;;
 SEAL)
  opts=(-DSEAL_USE_INTEL_HEXL=OFF -DSEAL_BUILD_DEPS=OFF -DSEAL_USE_MSGSL=OFF -DSEAL_USE_ZLIB=OFF -DSEAL_USE_ZSTD=OFF -DSEAL_BUILD_TESTS=OFF -DSEAL_BUILD_EXAMPLES=OFF -DSEAL_BUILD_BENCH=OFF); extra=(-DD_SEAL=ON); libs=(seal);;
 HEXL)
  opts=(-DHEXL_TESTING=OFF -DHEXL_BENCHMARK=OFF -DHEXL_DOCS=OFF -DHEXL_SHARED_LIB=ON); extra=(-DD_HEXL=ON); libs=(hexl);;
 OpenFHE)
  opts=(-DBUILD_UNITTESTS=OFF -DBUILD_EXAMPLES=OFF -DBUILD_BENCHMARKS=OFF -DBUILD_SHARED=ON -DBUILD_STATIC=OFF -DWITH_OPENMP=OFF -DWITH_NATIVEOPT=OFF -DGIT_SUBMOD_AUTO=OFF -DNATIVE_SIZE=64); extra=(-DD_OPENFHE=ON); libs=(openfhe);;
 *) exit 2;;
esac
if [[ $engine != F1 && $engine != IBM ]]; then
 cmake -S src -B upstream -DCMAKE_BUILD_TYPE=Release -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DCMAKE_INSTALL_LIBDIR=lib -DCMAKE_POSITION_INDEPENDENT_CODE=ON -DCMAKE_INSTALL_PREFIX="$work/install" "${opts[@]}" 2>&1 | tee upstream-configure.log
 cmake --build upstream --parallel 2 2>&1 | tee upstream-build.log
 cmake --install upstream 2>&1 | tee upstream-install.log
 cp upstream/CMakeCache.txt upstream-cache.txt
 if [[ $engine == SEAL ]]; then grep -q '^SEAL_USE_INTEL_HEXL:BOOL=OFF$' upstream-cache.txt; fi
 extra+=(-DCMAKE_PREFIX_PATH="$work/install")
fi
if [[ $engine != F1 ]]; then
 cmake -S "$root" -B adapters -DCMAKE_BUILD_TYPE=Release "${extra[@]}" 2>&1 | tee adapters-configure.log
 cmake --build adapters --parallel 2 2>&1 | tee adapters-build.log
fi
failed=0
for lib in "${libs[@]}"; do
 p="$work/adapters/libd_${lib}.so"; ldd "$p" | tee "$lib-linkage.txt"; ! grep -q 'not found' "$lib-linkage.txt"
 sha256sum "$p" > "$lib.sha256"
 extra_run=(); [[ $lib == ibm_ifma ]] && extra_run+=(--forward-only) || true
 if ! python "$root/qualify.py" --lib "$p" --name "$lib" --out "$lib-results" "${extra_run[@]}" 2>&1 | tee "$lib-results.log"; then failed=1; fi
done
exit "$failed"
