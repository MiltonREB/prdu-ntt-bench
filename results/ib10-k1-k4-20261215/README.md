# IB10 K1–K4 — negacyclic international benchmark results

**Date:** 2026-12-15
**Repository:** `MiltonREB/prdu-ntt-bench` (public, GitHub Actions)
**Role:** PM (research prototype) vs pinned public engines: Intel HEXL
(`75a60b8…`), Microsoft SEAL (`119dc32…`), OpenFHE (`3236208…`), IBM
optimized-NTT (`e6dbab6…`). PRDU arm: `root_io` from the rooted public bridge
(`ib10/rooted.cpp`, pinned source lock); K3/K4 add isolated experimental arms.

## Runs (all completed successfully)

| Run | Workflow | Host | Commit | Evidence |
|---|---|---|---|---|
| [49431121018](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/49431121018) | IB10-K1 shared plans | AMD EPYC 9V74, 4 vCPU | `febba2f` | K1 artifact |
| [49450218110](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/49450218110) | IB10-K2 steady arithmetic | Intel Xeon 6975P-C, 4 vCPU | `6151845` | K2 artifact |
| [49454697420](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/49454697420) | IB10-K3 inverse ablation | Intel Xeon 6975P-C, 4 vCPU | `b1265c9` | K3 artifact |
| [49456854885](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/49456854885) | IB10-K4 DIT schedule | AMD EPYC 9V74, 4 vCPU | `58ea1d8` | K4 artifact |

All four jobs are `completed/success`; K2/K3/K4 report `PASS_EXACTNESS`
with `discrepancies: 0`. `root_io` library hash `1e8b9283…` is identical in all
four manifests; HEXL/SEAL/OpenFHE hashes are per-run builds of the pinned
sources. Hosts differ between runs (GitHub-hosted runner pool), so only
within-run paired comparisons are used below.

## K1 — equal shared-plan session lifetime (PRDU wins)

`median_shared_ms` of the full session (plan create/reuse/destroy + arithmetic,
24 steps per session, paired replay; K1 also includes library init):

| Group | PRDU `root_io` | Intel HEXL | SEAL | OpenFHE | IBM scalar |
|---|---:|---:|---:|---:|---:|
| common:all (256/4096/131072) | **7.74 ms** | 27.53 ms | 24.48 ms | 45.10 ms | 23.87 ms |
| large:all (262144/1048576) | **117.63 ms** | 316.78 ms | 440.29 ms | 706.27 ms | — |

Root wins all 6/6 pairs in both cohorts. PRDU is 3.56× faster than HEXL on
`common:all` and 2.69× on `large:all`. This is a **shared-plan session**
metric, not a steady per-call metric: HEXL's plan construction is expensive
(its own shared-vs-recreate saving is 83.6%), which is exactly what this
scenario makes visible.

## K2 — steady warm-plan arithmetic (Intel HEXL wins)

`steady_ms` over the session (warm, shared plan; operations include
forward/inverse/product; 3 reps; single CPU):

| n | PRDU `root_io` | Intel HEXL | PRDU/HEXL | PRDU | SEAL | OpenFHE | IBM |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 256 | 4.680 ms | **4.421 ms** | 1.059 | 4.680 | 5.937 | 6.692 | 6.248 |
| 4,096 | 22.617 ms | **17.290 ms** | 1.308 | 22.617 | 53.081 | 70.417 | 57.423 |
| 131,072 | 81.914 ms | **69.230 ms** | 1.183 | 81.914 | 224.487 | 307.238 | 234.392 |
| 262,144 | 170.611 ms | **143.394 ms** | 1.190 | 170.611 | 472.626 | 662.447 | — |
| 1,048,576 | 311.288 ms | **279.850 ms** | 1.112 | 311.288 | 896.946 | 1172.634 | — |
| 4,194,304 | 518.865 ms | **475.378 ms** | 1.091 | 518.865 | 1542.372 | 1819.198 | — |

PRDU is 5.9–30.8% slower than HEXL in every steady size on this Intel host.

## K3 — inverse ablation (executed, no win)

`steady_saving_pct` vs HEXL (positive = PRDU faster); sizes 4096–4194304,
paired 300/90/36/18 samples per rep:

| n | `root_io` | `k3_avx512` | `k3_split` |
|---:|---:|---:|---:|
| 4,096 | −22.12% | −20.39% | −21.93% |
| 131,072 | −17.47% | −16.54% | −17.61% |
| 1,048,576 | −7.84% | −8.37% | −7.18% |
| 4,194,304 | −9.82% | −9.56% | −9.64% |

Inverse is the main gap: at 4096 PRDU inverse is 11.38 µs vs HEXL 8.40 µs
(−38.2% for `root_io`; −30.3% with the AVX-512 inverse boundary). The AVX-512
boundary helps small/medium sizes somewhat but does not close the gap at 1M
and does not produce any win. K3 result is **negative for the hypothesis**
"AVX-512 inverse boundary alone beats HEXL".

## K4 — DIT schedule ablation (mixed; PRDU wins at 1M product)

`steady_saving_pct` vs HEXL (positive = PRDU faster):

| n | `root_io` | `k4_radix2` | `k4_shifted` | product (`k4_radix2`) |
|---:|---:|---:|---:|---:|
| 4,096 | −13.81% | −14.89% | −16.93% | −13.51% |
| 131,072 | −3.06% | −2.26% | −6.96% | −3.48% |
| 1,048,576 | +4.71% | **+7.00%** | +2.90% | **+7.52%** |
| 4,194,304 | −9.86% | −8.51% | −9.92% | −8.17% |

At 1,048,576 (AMD host) `k4_radix2` beats HEXL in forward (+12.96%),
product (+7.52%, 12.62 ms vs 13.58 ms) and steady (+7.00%), while inverse
still loses (−5.10%, 3.50 ms vs 3.33 ms). At 131,072 forward wins (+2.49%),
product/inverse still lose. At 4,194,304 forward is at parity (+0.51%) and
inverse loses −22.72%, pulling product to −8.17%. `k4_radix2` is the best
PRDU arm at 131k/1M/4M; `root_io` is slightly better only at 4096.

## What this means for "better than Intel"

Current evidence supports two real wins:

1. **Shared-plan sessions (K1):** PRDU 3.56× faster than HEXL at common
   sizes and 2.69× at large sizes, on the same host.
2. **Steady 2^20 product on the AMD host (K4 `k4_radix2`):** PRDU +7.52%
   product and +7.00% steady vs HEXL, forward +12.96%.

It does **not** support an overall claim: Intel HEXL is faster in steady
arithmetic at 256–4M on the Intel host (K2), faster in inverse at all sizes
(K3/K4, −5% to −38%), and faster at 4096 and 4M product (K4). The inverse
path and small-size overhead are the two remaining gaps.

Next measurements that are still missing: **K5** (shared tables / separate
workspaces) and **K6** (multi-thread international comparison under equal
memory budget); there is no public `ci/ib10-k5-*` or `ci/ib10-k6-*` branch in
this repository at the time of this report. Those should be built before
claiming a general result.

## Reproduce

```bash
# from the corresponding branch head
bash ib10/build-rooted.sh "$RUNNER_TEMP/k1/build"
# then the campaign command from the workflow, e.g. K4:
python ib10/k4_dit_schedule.py campaign "$RUNNER_TEMP/k4/build/libs" "$RUNNER_TEMP/k4/results"
```

The four `*-summary.json`, `*-manifest.json` and `*-host.txt` files in this
directory are the exact artifact extracts used for the tables above.
