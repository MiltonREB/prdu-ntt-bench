# NEG-IFMA52 — IFMA-02/03 prototype: p50 primitives + batched IFMA52 negacyclic NTT

**Date:** 2026-12-17
**Branch:** `experimental/neg-ifma52-20261217`; no PRDU kernel/frozen engine modified.
**Status:** arithmetic/functional prototype verified; **formal G2 (Lean 50-bit
contracts) and IFMA-04..09 remain pending**.

## What was built

`ib10/ifma52/ifma02_ntt.cpp`:

- p50 primitives: IFMA52 8×52 Shoup multiply, add/sub, conditional reduction;
  scalar Shoup reference; 1,000,000 random pairs + boundary, **0 mismatches**.
- p50 NTT: DIF forward (natural → bit-reversed) and DIT inverse (bit-reversed →
  natural), so pointwise multiplication needs no bit-reversal; twist/untwist
  with `psi` of order 2N; `psi`/roots verified by `verify_roots.py`.
- **Batch of 8 independent negacyclic products** in the 8 lanes of AVX-512
  IFMA; arrays interleaved `x[j*8+lane]`; 64-bit residues (<2^50).
- Correctness:
  - N=16, 32, 64, 128: **ifma vs direct big-int = 0 mismatches; scalar vs direct
    = 0**.
  - N=4,096, 16,384, 131,072, 1,048,576: **ifma vs scalar NTT = 0 mismatches**.
- No `g6f_product32`/`default32`/K5/workspace integration; no caps; no HEXL.

## Benchmarks (local i3-1005G1, AVX512IFMA, 2 vCPU WSL, g++15.2, 1 thread)

Three runs; each value is **median per-product microseconds** for 8 products
(one IFMA batch vs 8 scalar products):

| N | IFMA µs/product | Scalar µs/product | Speedup (median) | Speedups of 3 runs |
|---:|---:|---:|---:|---|
| 4,096 | 82.26 | 303.94 | **3.69×** | 3.46, 3.69, 4.35 |
| 16,384 | 391.24 | 1,687.33 | **4.14×** | 4.76, 4.14, 3.83 |
| 131,072 | 9,532.56 | 15,576.02 | **1.63×** | 1.63, 1.08, 1.77 |
| 1,048,576 | 85,313.45 | 131,914.59 | **1.57×** | 1.57, 1.59, 1.55 |

- Full negacyclic product (twist + NTT + pointwise + INTT + untwist) is faster
  than scalar p50 at all sizes, but the advantage shrinks as memory working set
  grows: ~3.7–4.1× at 4k–16k, ~1.6× at 131k–1M. This is exactly the
  memory-bound regime the roadmap warned about.
- Local variance is significant (host shared/2 vCPU); the direction is stable,
  individual speedups vary. N=1M arrays are 8 lanes × 64-bit → ~64 MiB per
  input array; not a caps test. No frequency/p95 measurement.
- These are **product-kernel** numbers (no SHA/verification overhead, no caps);
  they are not end-to-end verified throughput or G5/G6.

## Gate state

- **IFMA-02 arithmetic/functional: PASS** on the prototype (primitives, bounds
  exercised by 1M+ random and boundary, 0 mismatches).
- **IFMA-03 prototype: PASS functionally** for N=16..1M batched negacyclic
  product vs direct/scalar reference.
- **G2 not closed yet:** the 50-bit Lean contracts (Shoup 52-bit, carry/low-high,
  `4q<2^52`, lazy reduction) are not written/audited; no Xeon/EPYC NTT run yet.
- **IFMA-04/05:** K5-shared/workspace/caps not integrated; memory cost of 64-bit
  coefficients must be measured.
- **IFMA-07 (G4):** HEXL-IFMA/SEAL/OpenFHE/IBM at equal p50 not measured.
- **IFMA-08/09/selector and independent validation:** pending.

## Reproduction

```
cd ib10/ifma52
bash run_ifma02.sh results/ib10-ifma52-20261217/ifma02_ntt
# or:
g++ -O3 -march=native -std=c++17 ifma02_ntt.cpp -o ifma02_ntt && ./ifma02_ntt
```

Host/compiler/flags, primes, roots and the three-run log are in this directory.
