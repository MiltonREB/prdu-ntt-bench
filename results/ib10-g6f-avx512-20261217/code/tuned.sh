set -euo pipefail
cd "$1"
cp "$2/ib03/adapters/common.hpp" .
echo 'fe61f5750395cad60d544a6a4709b4fb62366f8b31cb59845d46ec83788b7042  fused.cpp' | sha256sum -c -
for v in 13 15; do
  digest=923dc680fad02d5dd652b722bd0db26a616aa017d6674389bcaa6141c2e0e872
  if [[ $v == 15 ]]; then digest=153dc8ba4da632a9f113a39462b37232aeae478ec5d47e0b6d909bece4a65511; fi
  image="gcc@sha256:$digest"
  echo "$image" >> tuned.txt
  docker pull -q "$image"
  file="libs/libd_prdu_auto_fused$v.so"
  docker run --rm --network none -v "$PWD:/w" -w /w "$image" bash -ec '
   g++ --version |head -1
   g++ -std=c++17 -O3 -fopenmp -mavx2 -fPIC -shared -DK5_SHARED=1 -DK4_MODE=0 -DK11_FORCE_AVX2=0 -DK13_MODE=0 -DK14_MODE=0 -DN03_FUSED=1 -DN03_VEC_SEPARATE=0 -DN10_VECTOR_IO=1 -Ibuild/F1/fwork/ME032B/deps -I. -mtune=native fused.cpp -o "$1"
  ' bash "$file" | tee -a tuned.txt
  ldd -r "$file" >> tuned.txt
  sha256sum "$PWD/$file" >> libraries.sha256
done
