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

# -fopenmp es obligatorio: la biblioteca usa OpenMP y, si el proceso no
# enlaza libgomp, la primera región paralela puede fallar tras dlopen.
"$CXX" $FLAGS -fopenmp adapters/prdu_adapter.cpp -o build/prdu_adapter -ldl
echo "adaptador prdu: OK"

"$CXX" $FLAGS -I vendor/acl adapters/acl_adapter.cpp -o build/acl_adapter
if [ -n "${HEXL_DIR:-}" ] && [ -d "$HEXL_DIR" ]; then
  echo "compilando adaptador hexl con $HEXL_DIR"
  "$CXX" -std=c++17 -O2 -march=native -I"$HEXL_DIR/include" \
      adapters/hexl_adapter.cpp "$(find "$HEXL_DIR" -name 'libhexl.a' | head -1)" \
      -o build/hexl_adapter -pthread
  echo "adaptador hexl: OK"
else
  echo "adaptador hexl: omitido (define HEXL_DIR para construirlo)"
fi

echo "adaptador acl: OK"
