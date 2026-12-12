#!/usr/bin/env bash
# Compila los adaptadores disponibles. FFTW solo si hay cabeceras del sistema.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p build
CXX=${CXX:-g++}
FLAGS="-std=c++17 -O2 -Wall -Wextra"

if [ -f /usr/include/fftw3.h ]; then
  "$CXX" $FLAGS adapters/fftw_adapter.cpp -o build/fftw_adapter -lfftw3 -lfftw3_threads -lm
  echo "adaptador fftw: OK"
else
  echo "adaptador fftw: omitido (falta fftw3.h)"
fi

"$CXX" $FLAGS adapters/prdu_adapter.cpp -o build/prdu_adapter -ldl
echo "adaptador prdu: OK"

"$CXX" $FLAGS -I vendor/acl adapters/acl_adapter.cpp -o build/acl_adapter
echo "adaptador acl: OK"
