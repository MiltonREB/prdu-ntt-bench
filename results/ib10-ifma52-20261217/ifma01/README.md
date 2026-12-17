# NEG-IFMA52 — IFMA-01 microbenchmark (first sprint)

**Date:** 2026-12-17
**Branch:** `experimental/neg-ifma52-20261217` (`38a034d`); base `v1.1.0` and
historical engines untouched.
**Scope:** standalone modular-multiplication microkernel; **not** a full NTT,
not G5/G6, no HEXL comparison yet.

## What was built

`ib10/ifma52/ifma01.cpp` implements:

- **IFMA52 path:** 8×64-bit lanes, `_mm512_madd52hi_epu64` / `lo_epu64`,
  52-bit Shoup reciprocal, low-52 residual and conditional subtraction.
- **Vector16 path:** 16×32-bit AVX-512 Shoup, representative of the current
  30-bit lane regime.
- **Scalar Shoup** references for p30 and p50.
- Correctness: 200,000 random pairs + fixed boundary pairs per path against an
  `__uint128_t` reference; **0 mismatches in all three paths**.
- Primes: `p30 = 998244353`; `p50 = 1125899831345153 = 2^22·268435438 + 1`,
  independently checked prime, `< 2^50`, `≡ 1 mod 2^22` (`verify_primes.py`).

No PRDU kernel, default32, vector16c or frozen engine was modified.

## Local results (valid AVX-512 IFMA host)

Host: Intel Core i3-1005G1 (Ice Lake, AVX512F/DQ/IFMA), WSL2, 2 vCPU,
g++ 15.2.0, `-O3 -march=native`; no caps; single thread; arrays fit cache
(N=1024; N=4096 sensitivity). Five runs, median `ns/element`:

| Path | p | Median ns/elem | Melem/s | Relative |
|---|---:|---:|---:|---|
| vector16 (16×32) | 30-bit | **0.2525** | 3,960 | baseline p30 |
| IFMA52 (8×52) | 30-bit | 0.5488 | 1,822 | **2.17× slower than vector16 p30** |
| IFMA52 (8×52) | 50-bit | **0.4596** | 2,176 | — |
| scalar Shoup | 30-bit | 1.3872 | 721 | — |
| scalar Shoup | 50-bit | 1.5041 | 665 | — |

- **p50: IFMA52 is 3.27× faster than scalar Shoup** (69.4% less per-element
  calculation time), far above the G1 15% threshold against the only existing
  PRDU-equivalent p50 baseline. `N=4096`: IFMA p50 0.5832 vs scalar 1.6007
  (2.74×); same direction, lower due to memory working set.
- **p30: IFMA52 is 2.17× slower than the 16×32 path** (v16 0.2525 vs IFMA
  0.5488 ns/elem). This is the expected 8×52 vs 16×32 lane trade-off; **do not
  replace vector16c/API32 for the current 30-bit modulus**.
- Local run-to-run variance: IFMA p50 0.4509–0.6681 (one outlier); scalar p50
  1.4962–1.5709; v16 p30 0.2464–0.2688. The p30-vs-IFMA gap and p50 gain are
  robust; absolute numbers are host-specific.
- `N=4096` also shows v16 p30 0.2698, IFMA p30 0.6318, IFMA p50 0.5832,
  scalar p50 1.6007 ns/elem.

## GitHub runners: Xeon 6975P-C and EPYC 9V45 (retry run 50167525270)

The first dispatch (50167363708) got two EPYC 7763 runners (no AVX512IFMA) and
correctly reported N/A_ISA. The retry (50167525270) got **Xeon 6975P-C**
(ubuntu-24.04) and **EPYC 9V45** (ubuntu-22.04), both with AVX512IFMA; archives
are in `github-xeon6975P-C/` and `github-EPYC9V45/`. Three runs per host,
median ns/element:

| Host | v16 p30 | IFMA p30 | IFMA p50 | scalar p50 | IFMA p50 / scalar p50 | IFMA p30 / v16 p30 |
|---|---:|---:|---:|---:|---:|---:|
| Xeon 6975P-C | 0.2123 | 0.2584 | **0.2581** | 1.0511 | **4.07×** | 1.22× slower |
| EPYC 9V45 | 0.1498 | 0.3193 | **0.3105** | 1.1282 | **3.63×** | 2.13× slower |
| local i3-1005G1 | 0.2525 | 0.5488 | **0.4596** | 1.5041 | **3.27×** | 2.17× slower |

- Both hosts report 0 mismatches for all paths; p50 prime checks pass.
- **p30: NO-GO reproduces on both hosts** (IFMA slower than 16×32).
- **p50: GO reproduces** (3.3–4.1× over scalar). Xeon 8573C was not assigned
  in this run; still pending for IFMA-02/G4.
- These are microkernel numbers (no memory caps, no NTT/verification, single
  thread); they are not end-to-end claims.

## G1 verdict

- **p50: GO for IFMA-02** — 3.3–4.1× vs scalar Shoup on local Ice Lake and
  Xeon/EPYC IFMA hosts, 0 mismatches, prime conditions verified.
- **p30: NO-GO for IFMA** — 1.2–2.2× slower than vector16 p30 on all tested
  hosts; keep vector16c/API32 for the current 30-bit modulus.
- **Pending for full G1/G4:** Xeon 8573C, HEXL-IFMA at the same p50 prime and
  same caps. The microkernel gate itself is cleared for p50; the next stage is
  IFMA-02 (p50 modular/butterfly primitives with bounds and tests).

## Interpretation

This is the first direct measurement supporting the hypothesis: **IFMA52 is
promising for 50-bit moduli, not for the current 30-bit p**. It also keeps the
Amdahl warning: this is a calculation microkernel (3.27× vs scalar); it is not
an end-to-end verified-throughput gain. The next stage is IFMA-02: p50 Shoup/
butterfly primitives with formal bounds and then IFMA-03 NTT/INTT/twist.

## Reproduce

```
cd ib10/ifma52
bash run_local.sh results/ib10-ifma52-20261217/ifma01
# or: g++ -O3 -march=native -std=c++17 ifma01.cpp -o ifma01 && ./ifma01 1024 50000
```
