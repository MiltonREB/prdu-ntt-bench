# G6f prospective validation + AVX-512 vector16 prototype (audit)

**Date:** 2026-12-17
**Runs:** [50148834159](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/50148834159) (fresh-seed default32/tuned validation), [50149351345](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/50149351345) (vector16c prototype).
**Branch:** `ci/ib10-g6f-default-20261217` (`431b525`); experimental, not merged.
**Evidence checked:** GitHub artifacts and the supplied `Evidencia_G6f_AVX512.zip`; all six ZIP hashes in `originales.sha256` match; `audit_duo.py` and `audit_vector.py` reproduce the report values.

## 1. Prospective G5 validation (5,544 trials)

Two instances: Xeon 6975P-C and Xeon 8573C; each 1,050 calibration + 672
recalibration + 1,050 evaluation = 2,772 trials; **5,544 total, all
PASS_EXACTNESS, no OOM**. G6f cumulative: 36,708 + 5,544 = **42,252 exact**
(GCC 1,536 and vector 864 remain separate).

| Host | Policy | Median | Max | G5 | Δ products/s vs Balanced |
|---|---|---:|---:|---|---:|
| Xeon 6975P-C | Balanced | 3.579% | 4.015% | FAIL | — |
| Xeon 6975P-C | default32 | 1.142% | 3.944% | PASS | +2.38% |
| Xeon 6975P-C | tuned13 | 0.446% | 1.736% | PASS | +3.13% |
| Xeon 6975P-C | tuned15 | **0.000%** | **0.939%** | PASS | +3.63% |
| Xeon 8573C | Balanced | 2.715% | 3.667% | FAIL | — |
| Xeon 8573C | default32 | 1.055% | 2.456% | PASS | +1.66% |
| Xeon 8573C | tuned13 | 1.235% | **2.241%** | PASS | +1.54% |
| Xeon 8573C | tuned15 | **1.027%** | 2.553% | PASS | +1.58% |

- **Both tuned compilers improved vs Balanced in 28/28 scenarios** (14 per
  host); no fallbacks in tuned policies. Verified from `duo.log`.
- Xeon 8573C margins: default32 0.945 pp median / 2.544 pp max; tuned13
  0.765/2.759; tuned15 **0.973**/2.447. **GCC15 tuned has the lowest median,
  GCC13 tuned the best max; default32 is between them** — the median
  differences are small (tuned15 only 0.028 pp below default32), so one instance
  does not justify choosing a single policy or claiming stability across
  instances. This PASS follows the earlier Xeon failures (2.43%/3.59% and
  2.22%) and must be reproduced on independent hosts/seeds.
- Per-size direct-route medians on 8573C: 4,096 **2.029%** (GCC13) and
  **1.797%** (GCC15); 16,384 0.343%/0.314%. G5 applies to the 14-case set
  together; at 4,096 the median is still near/above 2%.
- Evidence includes 108 references checked against 432 historical hashes; the
  two instances share operands within this series. A per-instance PASS does not
  close the general G6 matrix.

## 2. AVX-512 vector16c prototype (864 trials)

Two hosts (EPYC 9V74 and Xeon 6975P-C), two compilers (GCC13.5/15.3), two sizes
(4,096/16,384), six historical batches × six rotated orders; **864 trials, all
PASS** (432 per host); diagnostic, not new G6f trials.

| Host | Size | GCC | Calc reduction | Δ products/s | Blocks won /36 | vs best HEXL |
|---|---:|---:|---:|---:|---:|---:|
| EPYC 9V74 | 4,096 | 13 | 2.899% | +0.825% | 27 | +1.611% |
| EPYC 9V74 | 4,096 | 15 | 3.090% | +0.555% | 29 | +2.260% |
| EPYC 9V74 | 16,384 | 13 | 2.375% | +0.505% | 26 | +2.374% |
| EPYC 9V74 | 16,384 | 15 | 2.679% | +0.549% | 27 | +2.999% |
| Xeon 6975P-C | 4,096 | 13 | 3.924% | +0.912% | 33 | +0.910% |
| Xeon 6975P-C | 4,096 | 15 | 3.975% | +1.015% | 29 | +1.273% |
| Xeon 6975P-C | 16,384 | 13 | **4.833%** | +1.060% | 29 | +2.446% |
| Xeon 6975P-C | 16,384 | 15 | 4.211% | +1.063% | 29 | +3.319% |

- **8/8 combinations improve**; Intel 6975P-C reaches the 3–5% calc target
  (3.92–4.83%); EPYC 9V74 is 2.38–3.09%. Verified products/s gain ≈0.5–1.06%.
- **Not tested on Xeon 8573C**; the 8573C PASS above is the previous fused
  engine, not vector16c. The new prototype also is not the default32 route.
- Local checks: 1,048,832 lane products (`boundary.log`); 44 full products
  (four candidate runs × 11), 450,560 coefficients and 72 invalid inputs
  (`local.log`); ASan/UBSan local (`asan.log`, 210 plans/400 products/10 shared
  releases, force=0/1). **Leak detection was disabled** (`local_asan.sh` sets
  `ASAN_OPTIONS=detect_leaks=0`) and the prior G7 sanitizers cover the previous
  fused product, not vector16c. TSan/concurrency and leak-enabled validation of
  the new prototype are still required.
- Formal justification: the prototype uses 16-coefficient AVX-512 lanes and
  removes one modular reduction; R4A covers the scalar K13b/K14 contracts, not
  this new vectorized implementation. R4B/implementation correspondence is
  still needed.

## 3. What remains / next fixes

1. **Vector16c on Xeon 8573C** with fresh seeds and the memory matrix; compare
   against default32/tuned fused with equal compiler and controls. This is the
   key unmeasured combination.
2. **Stability across 8573C instances**: repeat the prospective validation on
   independent hosts/seeds; do not select tuned15 over tuned13/default32 on the
   0.028 pp median difference alone. Precommit rule/threshold.
3. **Sanitizers/leak detection/TSan for vector16c**, including concurrent
   init/destroy and shared-plan release; then integrate only after passing.
4. **Full G6:** larger sizes (1M/131k/262k), AVX2 full, 1/2/4 workers,
   SEAL/OpenFHE/IBM, independent hosts/seeds; G6g (>4 workers) remains a
   separate scalability extension.
5. R4B/NT08, G9, and the new vector path's formal correspondence; release not
   guaranteed; `v1.1.0` and historical engines untouched.
