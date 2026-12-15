# IB10 K7 — AVX2-only and size-threshold ablation

**Date:** 2026-12-15
**Run:** [49573967675](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/49573967675) — `completed/success`
**Commit:** `d9bd0a8` (`ci/ib10-k7-avx2-threshold`)
**Host:** AMD EPYC 9V45 96-Core Processor, 4 vCPU (GitHub-hosted runner)
**Status:** `PASS_EXACTNESS`; 42 rows; every timed product call verified against
the frozen reference oracle.

## Hypothesis and arms

The rooted Plan normally selects AVX-512-IFMA interior stages when the CPU
supports them. K7 tests whether forcing AVX2 is better at small sizes:

| Arm | Behaviour |
|---|---|
| `k5_shared` / `k5_shared_radix2` | shared tables + per-thread workspaces, default AVX-512 interior |
| `k7_avx2` | `-DK7_AVX2=1`: force AVX2 interior at every n |
| `k7_threshold` | `-DK7_THRESHOLD=8192`: force AVX2 only for n < 8192 |
| `k7_threshold_radix2` | K4 radix-2 schedule + threshold 8192 |
| `hexl` / `hexl_shared` | Intel HEXL per-worker / shared object |

All shared arms use one plan handle with per-thread workspaces (K5 patch).

## Results (calls/s; median product in µs)

### 1 worker

| n | `hexl` | `k5_shared` | `k7_avx2` | `k7_threshold` |
|---:|---:|---:|---:|---:|
| 4,096 | **20,862/s** (25.2 µs) | 18,355/s (31.9 µs) | 13,528/s (51.1 µs) | 12,974/s (53.5 µs) |
| 131,072 | **652.7/s** (810 µs) | 607.1/s (945 µs) | 454.1/s (1,488 µs) | 594.2/s (966 µs) |
| 1,048,576 | 55.7/s (11.3 ms) | 57.6/s (10.5 ms) | 44.8/s (15.3 ms) | 57.3/s (10.6 ms) |

### 4 workers

| n | `k5_shared` | `k5_shared_radix2` | `k7_avx2` | `k7_threshold` | `k7_threshold_radix2` | `hexl` | `hexl_shared` |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 4,096 | 16,634 | 17,075 | 18,590 | **19,196** | 18,478 | 16,815 | 16,175 |
| 131,072 | **1,478.6** | 1,404.7 | 1,047.6 | 1,424.0 | 1,438.9 | 1,314.5 | 1,456.3 |
| 1,048,576 | 135.1 | 133.9 | 100.5 | 128.9 | 130.0 | **135.4** | 121.6 |

## Conclusion (negative / inconclusive)

- **AVX2-only is clearly a regression**: `k7_avx2` is 22–26% slower at T=1 and
  up to 30% slower at T=4; AVX-512 interior stages are essential, including at
  4096.
- **The 8192 threshold is not a reliable win**: at 4096/T=4 `k7_threshold`
  leads (19,196 vs 16,634 for `k5_shared` and 16,815 for HEXL), but at 4096/T=1
  it is 29% slower; the same contradiction appears for
  `k7_threshold_radix2`. The 131k/1M rows of the threshold arms differ from
  `k5_shared` only by run noise.
- K7 does **not** justify changing the AVX-512 selection rule. The T=4/4096
  threshold lead is recorded as an observation, not a result to promote.

## Cross-run caveat

The same host/script family gave different T=4 throughput across K6 and K7
(e.g. 1M `k5_shared`: 150.1 vs 135.1 calls/s; 131k `k5_shared`: 1,773 vs 1,479).
Small throughput differences (a few percent) are within run-to-run variability;
the **memory** separation (PRDU shared 294 MiB vs per-worker HEXL 702 MiB at
1M/4 workers) and the large K1 shared-plan advantage are the robust findings.
