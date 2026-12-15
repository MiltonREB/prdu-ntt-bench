# IB10 K10 — paired native A/B benchmark

**Date:** 2026-12-15
**Run:** [49626442795](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/49626442795) — `completed/success`
**Commit:** `1146d6f` (`ci/ib10-k10-paired`)
**Host:** AMD EPYC 7763 64-Core Processor, 4 vCPU — **no AVX-512** (flags checked)
**Status:** `PASS_EXACTNESS`; 108 rows; 7 paired repetitions per n/op/case; frozen
SHA-256 oracle verified on every call.

## Method

`k10_paired.cpp` runs candidate and baseline in the **same process**, on the
same input, back-to-back, alternating candidate-first/baseline-first. Metric:

```
saving_pct = 100 * (baseline_ns - candidate_ns) / baseline_ns
```

positive means the candidate is faster. For each n/op/case the median paired
saving and wins (candidate faster) are reported. No Python is involved.

## PRDU `k5_shared_radix2` vs Intel HEXL (candidate vs baseline)

| n | op | saving median | PRDU median | HEXL median | wins |
|---:|---|---:|---:|---:|---:|
| 4,096 | forward | **+52.9%** | 16.09 µs | 34.09 µs | 21/21 |
| 4,096 | inverse | **+61.3%** | 17.28 µs | 44.69 µs | 21/21 |
| 4,096 | product | **+55.2%** | 52.18 µs | 116.28 µs | 21/21 |
| 131,072 | forward | **+58.7%** | 636 µs | 1,538 µs | 21/21 |
| 131,072 | inverse | **+71.1%** | 635 µs | 2,192 µs | 21/21 |
| 131,072 | product | **+63.3%** | 1,984 µs | 5,386 µs | 21/21 |
| 1,048,576 | forward | **+61.0%** | 5.63 ms | 14.38 ms | 21/21 |
| 1,048,576 | inverse | **+72.5%** | 5.99 ms | 21.73 ms | 21/21 |
| 1,048,576 | product | **+65.0%** | 18.17 ms | 51.63 ms | 21/21 |

The same pattern holds against `hexl_shared` (+53% to +73%, 21/21 wins).

**Why the huge margin:** this runner is an **AVX2-only** EPYC 7763 (no AVX-512
flags). PRDU uses its AVX2 path; HEXL falls back to its non-AVX-512 path. K8 on
an AVX-512 EPYC 9V45 gave a much closer result (product +10.1% at 1M/T4, +35.1%
at 131k/T4; HEXL still faster at 4096 single-thread). Performance is strongly
ISA/host dependent; report the host flags with every number.

## K9 ablation in paired form

Candidate `k9_export1` / `k9_nocanon` vs baseline `k5_shared_radix2`:

| n | `k9_export1` product saving | `k9_nocanon` product saving |
|---:|---:|---:|
| 4,096 | +0.58% (13/21) | +0.48% (14/21) |
| 131,072 | +1.04% (15/21) | +1.93% (17/21) |
| 1,048,576 | **−2.54% (4/21)** | **−2.16% (3/21)** |

Forward/inverse differences are within ±3% with no consistent win. Paired K10
confirms the K9 conclusion: reducing export canonicalisation is **exactness-safe
but not a reliable speedup**; it is not adopted.

## Honest reading

- On an **AVX2-only** host, PRDU `k5_shared_radix2` is 53–73% faster than the
  pinned HEXL build for forward/inverse/product at 4096–1M in paired runs.
- On the AVX-512 host used by K8, the gap is much smaller and HEXL still wins
  4096 single-thread and inverse at 1M; PRDU wins product at 131k/1M and uses
  2.6–2.8× less RSS.
- Both results are real under their host conditions; the right claim is
  conditional on the target ISA. Single-host paired runs are the reliable way
  to resolve few-percent effects (K9).
