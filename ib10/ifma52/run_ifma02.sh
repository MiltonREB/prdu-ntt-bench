#!/usr/bin/env bash
# IFMA-02/03 prototype run. Usage: bash run_ifma02.sh OUTDIR
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
out=$(realpath -m "${1:?usage: run_ifma02.sh OUTDIR}")
mkdir -p "$out"
cd "$here"
g++ --version > "$out/compiler.txt" 2>&1
lscpu > "$out/host.txt" 2>&1
grep -m1 '^flags' /proc/cpuinfo > "$out/flags.txt" 2>&1
python3 verify_primes.py | tee "$out/primes.txt"
python3 verify_roots.py | tee "$out/roots.txt"
g++ -O3 -march=native -std=c++17 ifma02_ntt.cpp -o ifma02_ntt
for i in 1 2 3; do ./ifma02_ntt; done | tee "$out/ifma02_ntt_3runs.log"
