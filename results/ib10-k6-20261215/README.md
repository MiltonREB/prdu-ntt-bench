# IB10 K6 — international multi-thread comparison under an equal memory budget

**Date:** 2026-12-15
**Run:** [49542977256](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/49542977256) — `completed/success`
**Commit:** `d4537c5` (`ci/ib10-k6-international-memory`)
**Host:** AMD EPYC 9V45 96-Core Processor, 4 vCPU (GitHub-hosted runner)
**Status:** `PASS_EXACTNESS`; 46 rows; every timed product call verified against
the frozen reference oracle.
**Memory budget:** declared **512 MiB peak RSS** for every arm, measured from
the worker process. Peak RSS includes the common Python/NumPy baseline
(~205 MiB in this run); `plan_rss_delta_kib` is the incremental cost.

## Arms

- PRDU: `k5_shared` / `k5_shared_radix2` (one shared plan handle + per-thread
  workspaces), `root_io` (one full handle per worker).
- Intel HEXL: `hexl` (one NTT object per worker), `hexl_shared` (one NTT object
  shared by all workers; tested exact at T=1 and T=4 in this run).
- Microsoft SEAL, OpenFHE and IBM scalar: one object per worker; IBM scalar only
  at n ≤ 131072 (as in K1/K2).

## Results with 4 workers (calls/s, higher is better)

| n | Best within budget | PRDU `k5_shared` | HEXL per-worker | HEXL shared | SEAL | OpenFHE | IBM |
|---:|---|---:|---:|---:|---:|---:|---:|
| 4,096 | **PRDU `k5_shared`** | **21,109** | 19,565 | 19,847 | 20,614 | 15,670 | 19,943 |
| 131,072 | HEXL shared | 1,773 | 1,752 | **1,893** | 531 | 373 | 510 |
| 1,048,576 | **PRDU `k5_shared`** | **150.1** | 150.3 *(over budget)* | 146.3 | 57.1 | 37.4 | — |

At 1,048,576 with 4 workers, memory and budget:

| Arm | Peak RSS | Δ vs worker start | Within 512 MiB |
|---|---:|---:|---|
| `k5_shared` | **294,560 KiB** | 88,896 KiB | **yes** |
| `k5_shared_radix2` | 294,344 KiB | 88,680 KiB | yes |
| `hexl_shared` | 370,500 KiB | 164,836 KiB | yes |
| `root_io` | 372,072 KiB | 166,408 KiB | yes |
| `seal` | 355,648 KiB | 149,984 KiB | yes |
| `openfhe` | 299,172 KiB | 93,508 KiB | yes |
| `hexl` (per-worker) | 702,108 KiB | 496,444 KiB | **no** |

**Under the 512 MiB budget at 1M and 4 workers, PRDU `k5_shared` is the fastest
arm** (150.1 calls/s): +2.6% over shared HEXL (146.3), +30.5% over per-worker
`root_io` (115.0), and far ahead of SEAL (57.1) and OpenFHE (37.4). Per-worker
HEXL is marginally faster (150.3 calls/s) but needs 702 MiB, 1.40× the budget;
its tables are duplicated per worker.

At 131,072 and 4 workers, shared HEXL is fastest (1,892.9 calls/s vs PRDU
`k5_shared` 1,773.3, −6.3%); at 4,096 and 4 workers PRDU `k5_shared` is fastest
(21,109 vs shared HEXL 19,847, +6.4%).

## Single worker (T = 1)

| n | PRDU best | HEXL per-worker | HEXL shared | Verdict |
|---:|---:|---:|---:|---|
| 4,096 | 21,535/s | **24,690/s** | 24,521/s | HEXL +14.6% vs PRDU |
| 131,072 | 719.6/s | **806.2/s** | 803.8/s | HEXL +12.0% vs PRDU |
| 1,048,576 | **71.7/s** | 70.3/s | 71.2/s | PRDU +2.0% vs HEXL |

## Honest reading

- **K6 gives PRDU a real win under an equal memory budget** at 1M and 4 workers:
  fastest within 512 MiB, with 2.4× less RSS than per-worker HEXL and 2.2× less
  than shared HEXL at 1M. It also wins 4096/4 workers and loses 131k/4 workers
  to shared HEXL.
- The single-worker small-size gap remains (4096/131k: HEXL ~12–15% faster).
- K5's caveat is partly closed: shared HEXL is thread-safe and exact here, but
  its one-object memory (370 MiB at 1M/4 workers) still exceeds PRDU's shared
  tables + per-thread workspaces (294 MiB); per-worker HEXL is over the budget.
- Hosts vary between K5 (EPYC 9V74) and K6 (EPYC 9V45); only within-run paired
  numbers are used. The Python/NumPy baseline (~205 MiB) is common to all arms;
  memory differences below 1M are masked by that baseline.

## Budget sweep (post-hoc on the same 1M/4-worker rows)

The budget is applied by filtering each arm's measured peak RSS; no new timing
run is involved.

| Budget | Best arm within budget | PRDU `k5_shared` | `hexl_shared` | HEXL per-worker |
|---:|---|---:|---:|---:|
| 256 MiB | none (baseline alone ≈ 205 MiB; PRDU needs 294.6 MiB) | — | — | — |
| 384 MiB | **PRDU `k5_shared`** 150.1/s | 150.1/s (294.6 MiB) | 146.3/s (370.5 MiB) | over (702.1 MiB) |
| 512 MiB | **PRDU `k5_shared`** 150.1/s | 150.1/s | 146.3/s | over |
| 768 MiB | HEXL per-worker 150.3/s | 150.1/s | 146.3/s | 150.3/s (702.1 MiB) |

At 768 MiB the per-worker HEXL lead over PRDU is 0.1%, inside noise and at
2.4× PRDU's memory; from 384 to 512 MiB PRDU is the fastest arm that fits.
