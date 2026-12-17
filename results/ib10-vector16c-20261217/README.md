# Vector16c follow-up on Xeon 8573C + G7 vector sanitizers + R4A lane contract (audit)

**Date:** 2026-12-17
**Runs:** [50153122690](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/50153122690) (8573C under memory caps), [50154219478](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/50154219478) (matched GCC 13/15 vector16c), [50154198069](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/50154198069) (vector16c G7 sanitizers), [50154532779](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/50154532779) (R4A lane contract).
**Branch:** `ci/ib10-g6f-default-20261217` (`2a6d2d5`); experimental, not merged.

## 1. Vector16c on Xeon 8573C

### Memory-caps run (50153122690)

One 8573C instance; 14 scenarios; calibration 1,190 / fresh 784 / holdout 1,190
rows. Policies (median / max loss):

| Policy | Median | Max | G5 |
|---|---:|---:|---|
| Balanced | 2.820% | 5.220% | FAIL |
| default32 | 1.520% | 2.612% | PASS |
| tuned13 | 1.963% | 2.977% | PASS |
| tuned15 | 1.589% | 2.268% | PASS |
| **tunedvector13** | 1.082% | 2.191% | PASS |
| **tunedvector15** | **0.460%** | **1.319%** | PASS |

Vector16c with tuned compilers passes on this 8573C instance and improves on
the non-vector tuned routes.

### Matched compiler run (50154219478)

Three artifacts: one Xeon 6975P-C (`a`) and two Xeon 8573C instances (`e`, `f`).

| Host | Policy | Median | Max | G5 |
|---|---|---:|---:|---|
| 6975P-C | tunedv13 | 0.233% | 2.662% | PASS |
| 6975P-C | tunedv15 | **0.000%** | **0.223%** | PASS |
| 8573C (e) | tunedv13 | 1.763% | **5.574%** | FAIL max |
| 8573C (e) | tunedv15 | **1.014%** | **2.416%** | PASS |
| 8573C (f) | tunedv13 | **1.689%** | **3.262%** | PASS |
| 8573C (f) | tunedv15 | 1.376% | **5.124%** | FAIL max |

- On 6975P-C both tuned vector variants pass with large margins.
- On 8573C **no single compiler passes both instances**: e passes tunedv15 but
  not tunedv13; f passes tunedv13 but not tunedv15. `default32` (non-vector)
  fails both 8573C instances (2.901/5.132% and 2.655/3.832%). This is the
  **compiler/instance sensitivity again**; the vector16c route is not yet stable
  on 8573C, and the one-instance memory-caps PASS does not settle it.

## 2. G7 vector16c sanitizers (50154198069)

Both jobs (`a`, `b`) pass. The log shows vector.inc restored by hash and:

```
ISA 512 force=0
PASS 210 plans 400 products 180 invalid 10 shared owner releases force=0
ISA 2 force=1
PASS 210 plans 400 products 180 invalid 10 shared owner releases force=1
```

run under TSan and ASan+UBSan+LSan with `detect_leaks=1`. This closes the
leak/TSan gap for vector16c's tested lifecycle (independent plan creation/
destruction, shared-plan release, invalid inputs); G7 remains partial for
broader ABI/race coverage.

## 3. R4A lane contract (50154532779)

The public Lean artifact adds five targets to the existing 14:

- `cutWord_eq`, `reduce16_eq`, `lowSub16`, `lane16_exact`, `point16_exact`.

`lean.log` lists **19 targets**; all use only standard axioms (`propext`,
`Classical.choice`, `Quot.sound`) or none; the run is `completed/success`.
This is a scalar/lane-level contract for the 16-lane reduction/product; it is
not a proof of SIMD lane permutations, C++ refinement, concurrency, or the
selector (R4B/NT08 remain pending). The one non-blocking `hw` warning remains.
R4A's original 14 arithmetic targets remain PASS.

## 4. IFMA52 assessment (code inspection + first principles)

**Current code has no PRDU IFMA52 kernel.** `vector16c` is an AVX-512
**16×32-bit** path; API32 is the base; IFMA appears only in ISA detection and
in the external `ibm_ifma`/HEXL adapters. The negacyclic kernel is fixed to
`p = 998244353` (30-bit); roots, K13b/K14 bounds, layout and R4A/lane proofs
are built for that 30-bit/32-bit regime.

- **For 30-bit p, IFMA52 is not automatically better.** IFMA52 gives 8 lanes of
  64-bit (52-bit multiply-accumulate) versus vector16c's 16 lanes of 32-bit;
  for 30-bit operands, vector16c already has twice the lane throughput. IFMA
  can still help if it removes reductions/ports, but this must be measured
  (IFMA-01), not assumed.
- **IFMA52 fits 50-bit moduli, not the current 30-bit p.** With `4q < 2^52`,
  `q < 2^50`; supporting 48–50-bit primes requires new NTT-friendly primes,
  roots, 64-bit coefficient storage, new lazy-reduction bounds and a new formal
  contract (the current R4A/lane proofs do not cover 52-bit low/high products).
  Memory per coefficient roughly doubles versus API32, so the 54.88% K5-shared
  memory advantage and API32 concurrency cannot be assumed to carry over.
- **HEXL's 50-bit IFMA speedups (~5.3–7.2× vs native) are motivation, not a
  PRDU forecast.** They compare different moduli/implementations; our 30-bit
  API32/vector16c is not that baseline. For p=50-bit, HEXL with IFMA is the
  relevant competitor and should be benchmarked at the same prime/caps.
- **Amdahl arithmetic is right only for the chosen metric.** 65% accel fraction
  at 2.5× gives 1/(0.35+0.65/2.5)=1.64× (39% latency cut) for the calculation
  path. But G6e measured calculation at ~20–25% and verification at ~72–78% of
  the small-size full path: at 2.5× calc, end-to-end verified speedup is
  ~1.10–1.18× (9–15% latency cut); even infinite calc speedup caps at
  ~1.29–1.33× on that path. For 50-bit p the calc share may be higher; measure
  the actual stage split. Do not present 1.64× as end-to-end verified gain.
- **Priority:** run IFMA-01 microkernel on p=30-bit and p=50-bit (same host,
  compiler, frequency; compare vector16c/API32/HEXL-IFMA) before building
  IFMA-01..09. Go/no-go: meaningful calc gain at 50-bit without memory/codegen
  regressions; for 30-bit likely keep vector16c. Then support 50-bit modulus/
  roots/64-bit storage + new Lean bounds (IFMA-02/03), K5/twist (04/05),
  international comparison at equal modulus (07), selector (08), independent
  validation (09). Keep API32/vector16c as the 30-bit baseline; do not replace.
- **Immediate prerequisite:** 8573C stability of vector16c/tuned is still open
  (above); resolve that before adding another arithmetic dimension.

## 5. Limits

14 focused scenarios (4,096/16,384 × seven caps, 4 workers); no 1M/131k/262k,
no full AVX2, no SEAL/OpenFHE/IBM, vector16c only on 6975P-C/8573C/9V74
histories. G6 pending; G6g separate; R4B/NT08/G9 pending; release not
guaranteed; `v1.1.0` intact.
