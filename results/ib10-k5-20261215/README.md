# IB10 K5 — shared plan tables with separate per-worker workspaces

**Date:** 2026-12-15
**Run:** [49537373628](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/49537373628) — `completed/success`
**Commit:** `acedfc2` (`ci/ib10-k5-shared-workspaces`)
**Host:** AMD EPYC 9V74, 4 vCPU (GitHub-hosted runner)
**Status:** `PASS_EXACTNESS`; 30 rows; every timed product call verified against the
frozen reference oracle.

## What changed

`ib10/k5_patch.py` moves the mutable buffer out of `Bridge` into a thread-local
workspace when compiled with `-DK5_SHARED=1` (plan tables, inverse roots and
twist/untwist tables stay read-only in the handle). One plan handle can then be
shared by T worker threads, each with its own workspace.

Arms (product operations only, same operands per thread/case):

| Arm | Tables | Workspace |
|---|---|---|
| `root_io` | one full handle per worker | internal buffer per handle |
| `k4_radix2` | one full handle per worker | internal buffer per handle |
| `k5_shared` | **one shared handle** | one thread-local workspace per worker |
| `k5_shared_radix2` | **one shared handle**, K4 radix-2 DIT schedule | one thread-local workspace per worker |
| `hexl` | one Intel HEXL NTT object per worker | caller array (in-place) |

HEXL is measured with one NTT object per worker because its public API has no
table-sharing entry point; no shared-HEXL-object variant was tested.

## Results (4 workers)

Throughput is calls/second over the parallel wall; positive is PRDU faster than
HEXL. Best PRDU shared arm is shown.

| n | PRDU arm | PRDU thr | HEXL thr | vs HEXL | PRDU median | HEXL median |
|---:|---|---:|---:|---:|---:|---:|
| 4,096 | `k5_shared` | 12,631/s | 12,355/s | **+2.24%** | 197.97 µs | 205.75 µs |
| 131,072 | `k5_shared_radix2` | 1,298.8/s | 1,185.0/s | **+9.60%** | 2,022.72 µs | 2,401.02 µs |
| 1,048,576 | `k5_shared` | 112.5/s | 111.3/s | **+1.07%** | 23.54 ms | 25.14 ms |

Memory at 1,048,576 with 4 workers:

| Arm | Peak RSS | Sum of bridge/table bytes |
|---|---:|---:|
| `k5_shared` / `k5_shared_radix2` | **294,452 KiB** | **16,777,216 B** (one table set) |
| `root_io` | 372,152 KiB | 83,886,080 B (four table sets + buffers) |
| `k4_radix2` | 372,156 KiB | 83,886,080 B |
| `hexl` | 702,208 KiB | not exposed |

At 1M with 4 workers, sharing tables + separate workspaces gives PRDU:
- **+29.8% throughput** over per-worker `k4_radix2` (112.3 vs 86.5 calls/s) and
  **+25.9%** over `root_io` (112.3 vs 89.3);
- **2.39× lower peak RSS than HEXL** (294,452 vs 702,208 KiB);
- **5× fewer table bytes than per-worker PRDU** (16.8 MB vs 83.9 MB).

## Single worker (T = 1) for context

| n | PRDU shared arm | PRDU thr | HEXL thr | vs HEXL |
|---:|---|---:|---:|---:|
| 4,096 | `k5_shared` | 15,684/s | 17,101/s | −8.28% |
| 131,072 | `k5_shared` | 493.7/s | 535.9/s | −7.87% |
| 1,048,576 | `k5_shared` | 50.9/s | 47.9/s | **+6.14%** |

The small-size single-thread gap remains (K4/K2); the shared-workspace advantage
appears under concurrency and at 1M.

## Honest reading

- K5 is a **win for PRDU's shared-table + separate-workspace model** in the
  4-worker scenario: better throughput than HEXL at all measured sizes, much
  lower memory at 1M, and a large gain over per-worker PRDU plans.
- Caveats: HEXL uses one NTT object per worker (no public shared-table API);
  only product operations were measured; 4 vCPU GitHub runner; K5 does not yet
  include SEAL/OpenFHE/IBM or an explicit memory-cap sweep (that is K6).
- Single-thread small sizes are still slower than HEXL; inverse remains the
  main single-call gap from K3/K4.
