#!/usr/bin/env bash
# IFMA-01 local microbenchmark. Usage: bash run_local.sh OUTDIR
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
out=${1:?usage: run_local.sh OUTDIR}
out=$(realpath -m "$out")
mkdir -p "$out"
cd "$here"
g++ --version > "$out/compiler.txt" 2>&1
lscpu > "$out/host.txt" 2>&1
grep -m1 '^flags' /proc/cpuinfo > "$out/flags.txt" 2>&1
python3 verify_primes.py | tee "$out/primes.txt"
g++ -O3 -march=native -std=c++17 ifma01.cpp -o ifma01
for i in 1 2 3 4 5; do
  ./ifma01 1024 50000
done | tee "$out/ifma01_N1024_5runs.log"
# memory-sensitive sensitivity point (still small enough to stay cache-resident)
./ifma01 4096 10000 | tee "$out/ifma01_N4096.log"
