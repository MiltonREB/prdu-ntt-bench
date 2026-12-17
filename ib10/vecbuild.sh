set -euo pipefail
cd "$1"
cp "$2/ib03/adapters/common.hpp" .
echo 'fe61f5750395cad60d544a6a4709b4fb62366f8b31cb59845d46ec83788b7042  fused.cpp' | sha256sum -c -
cp "$2/ib10/vector.inc" .
echo "$V16_TAG" > tag.txt
sed '/^extern "C" int g6f_product32/i #include "vector.inc"
 /dif_rest(z,x);dif_rest(z,y);/a\  if(!force_avx2 && __builtin_cpu_supports("avx512f"))point16(x.data(),y.data(),z.n);else
' fused.cpp > candidate.cpp
echo '422bcf6caa54d3736c486b5dc882f10b0c9d702fd28a113966e3973faf6414be  candidate.cpp' | sha256sum -c -
echo '57bfd472a5753a0fdb4035ad55086366124460a772a2dcbc3c47151638fdbddf  vector.inc' | sha256sum -c -
for v in 13 15; do
  digest=923dc680fad02d5dd652b722bd0db26a616aa017d6674389bcaa6141c2e0e872
  if [[ $v == 15 ]]; then digest=153dc8ba4da632a9f113a39462b37232aeae478ec5d47e0b6d909bece4a65511; fi
  image="gcc@sha256:$digest"
  echo "$image" >> tuned.txt
  docker pull -q "$image"
  for variant in fused candidate; do
  suffix="$v"
  if [[ $variant == candidate ]]; then suffix="v$v"; fi
  file="libs/libd_prdu_auto_fused$suffix.so"
  docker run --rm --network none -v "$PWD:/w" -w /w "$image" bash -ec '
   g++ --version |head -1
   g++ -std=c++17 -O3 -fopenmp -mavx2 -fPIC -shared -DK5_SHARED=1 -DK4_MODE=0 -DK11_FORCE_AVX2=0 -DK13_MODE=0 -DK14_MODE=0 -DN03_FUSED=1 -DN03_VEC_SEPARATE=0 -DN10_VECTOR_IO=1 -Ibuild/F1/fwork/ME032B/deps -I. -mtune=native "$2" -o "$1"
  ' bash "$file" "$variant.cpp" | tee -a tuned.txt
  ldd -r "$file" >> tuned.txt
  sha256sum "$PWD/$file" >> libraries.sha256
  done
done
