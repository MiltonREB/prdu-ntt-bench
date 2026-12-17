# IB10 G6f — fresh-input selector trial and fused product32 (audit)

**Date:** 2026-12-17
**Branch:** `ci/ib10-g6f-paired-20261217` (`295426d`, isolated; no merge)
**Status:** focused G6f matrix; **G6 remains pending; no release.**

Runs audited:

| Run | Campaign | Artifacts / hosts |
|---|---|---|
| [49977322777](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/49977322777) | Fresh-input selectors | EPYC 9V45 (primary), EPYC 9V74 (replicate) |
| [49977464024](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/49977464024) | Targeted selector replication | Xeon 8573C, EPYC 9V45 (second instance) |
| [49978157577](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/49978157577) | Isolated fused product | EPYC 7763 (AVX2), Xeon 6975P-C (AVX-512) |
| [49978294051](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/49978294051) | Fused product replication | Xeon 8573C (AVX-512) |
| [49979839260](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/49979839260) | 9V45 availability for fused product | **skipped** after runner identification; no artifacts |

## Trial accounting (15,288 total, all PASS)

| Artifact | calibration | fresh | holdout | total |
|---|---:|---:|---:|---:|
| selector 9V45 primary | 840 | 504 | 840 | 2,184 |
| selector 9V74 replicate | 840 | 504 | 840 | 2,184 |
| selector 8573C | 840 | 504 | 840 | 2,184 |
| selector 9V45 second | 840 | 504 | 840 | 2,184 |
| fused 7763 | 700 | 392 | 700 | 1,792 |
| fused 6975P-C | 910 | 560 | 910 | 2,380 |
| fused 8573C | 910 | 560 | 910 | 2,380 |
| **Total** | | | | **15,288** |

All 15,288 rows are `PASS_EXACTNESS`; **no OOM rows, no discrepancies** in the
artifacts. Each campaign has 14 scenarios (4,096 and 16,384 × seven caps
128–512 MiB, 4 workers), 14/14 eligible decisions per policy.

## Selector policies (fresh inputs; all four policies)

Worst-case loss vs best viable catalog candidate; medians are in `summary.json`.

| Host / instance | Balanced | Blocked | Stability | Recalibration |
|---|---:|---:|---:|---:|
| 9V45 primary | 4.61% / 6.16% | 4.30% / 5.88% | 4.61% / 6.16% | 4.61% / 6.16% |
| 9V45 second | 2.33% / 4.25% | 2.30% / 5.06% | 2.61% / 5.06% | 2.38% / 5.06% |
| 9V74 | 0.04% / 0.70% | 0.00% / 0.83% | 0.04% / 0.70% | 0.04% / 0.70% |
| Xeon 8573C | 6.66% / 8.33% | 6.23% / 7.09% | 6.66% / 8.33% | 6.32% / 7.66% |

None of the four selector policies meets G5 on 9V45 or Xeon 8573C; 9V74 is clean.
Recalibration alone is not sufficient, consistent with the retrospective
simulation.

## Fused `g6f_product32` vs Balanced (frozen controls)

`fused_only` selects the fused arm for all 14 scenarios; `fused_guard` uses the
precommitted 3-of-4 fresh-batch guard and falls back to Balanced otherwise.
Raw fused arm beats the Balanced-selected arm in **42/42** scenarios (14 per
host). Calculation time uses `product_us`; verified throughput uses
`verified_products_s`; memory is the median peak increase.

| Host | Balanced med/max | fused_only med/max | fused_guard med/max | Calc time | Products/s | Peak mem median | G5 |
|---|---:|---:|---:|---:|---:|---:|---|
| EPYC 7763 AVX2 | 3.96% / 5.46% | **0.00% / 0.00%** | **0.00% / 0.00%** | **−15.79%** | **+4.12%** | +0.424 MiB | PASS |
| Xeon 6975P-C AVX-512 | 2.19% / 2.82% | **0.00% / 0.61%** | **0.00% / 2.38%** | **−8.33%** | **+2.24%** | +0.119 MiB | PASS |
| Xeon 8573C AVX-512 | 6.58% / 8.19% | **2.22% / 4.29%** | **2.22% / 4.29%** | **−14.34%** | **+5.30%** | +0.252 MiB | **FAIL median (2.22 > 2; 0.22 pp)** |

- The Xeon 8573C median improves from 6.58% to 2.22% and max from 8.19% to
  4.29%, with 14/14 scenarios improved; **max now passes, median misses by
  0.22 pp**.
- Per-scenario peak increase can reach ~0.945 MiB on EPYC 7763 (16,384/256) and
  ~0.488 MiB on 8573C; the medians are the 0.119–0.424 MiB values. All trials
  stayed within their caps; no OOM.
- `fused_guard` on 6975P-C has max 2.38% because it falls back to Balanced in
  scenarios where the fresh-batch guard is not met; `fused_only` is 0.61% and
  also passes.
- **No fused test exists on 9V45 or 9V74**; run 49979839260 identified no 9V45
  runner and skipped the campaign (no artifacts). The 9V45 repair remains
  unconfirmed.

## Other checks, limits, and reported-only items

- **Oracle/invalid-input checks** in the narrative (44/44 products, 450,560
  coefficients, 72/72 invalid inputs, dispatch, AVX2 forced) are not present in
  these public artifacts or workflows. They are reported, not independently
  reproduced here; a separate evidence archive/script is needed. Native
  exactness for all 15,288 runs and zero OOM are verified from JSONL.
- R4A remains PASS 14/14 on the public branch; R4B/NT08 and the new fused route's
  implementation correspondence remain pending. R4A covers scalar K13b/K14
  contracts only.
- Scope limits: focused 14-scenario matrix only (no 1M/131k/262k), 4 workers,
  no SEAL/OpenFHE/IBM, no full AVX2 matrix, no product test on 9V45/9V74, no
  independent host replication beyond the listed runners.
- G6 is still pending; G6g (>4 workers) remains a separate scalability
  extension; release is not guaranteed. `v1.1.0` remains intact.
