# IB10 K16 — combined compact tables / lazy inverse prefix / DIT schedule

**Date:** 2026-12-16
**Run:** [49700125860](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/49700125860) — `completed/success` on both matrix legs
**Commit:** `b920656` (`ci/ib10-k16-combined`)
**Driver:** `ib10/k15_native.cpp` + `ib10/k16_campaign.py`; frozen SHA-256 oracle (`ib10/k8_oracle.txt`)
**Status:** `PASS_EXACTNESS` on both hosts; 252 independent processes and 17,010 calls per host; 4,860 lazy-prefix executions certified on each host.

| Matrix leg | Host (4 vCPU) | ISA used | Compiler |
|---|---|---|---|
| `ubuntu-22.04` | AMD EPYC 9V74 | AVX-512F+IFMA | g++ 11.4.0 |
| `ubuntu-24.04` | Intel Xeon 6975P-C | AVX-512F+IFMA | g++ 13.3.0 |

Both K16 hosts are **AVX-512**; they are not the same hosts as K15, so absolute
times should not be compared across K15/K16. K16 is an internal 2×2×2 PRDU
matrix: K4 DIT schedule (original / shifted), K14 compact tables (0/1/2), K13b
lazy inverse prefix (0/2), on API32. Controls are pinned HEXL (per-worker and
shared) and PRDU `root_io`; SEAL/OpenFHE/IBM are not in this run.

## Product time (µs): best PRDU arm vs HEXL shared and root_io

### AMD EPYC 9V74 (AVX-512)

| n | T | best PRDU arm | best PRDU | HEXL shared | saving vs HEXL | root_io | RSS ratio vs HEXL |
|---:|---:|---|---:|---:|---:|---:|---:|
| 4,096 | 1 | original c0 k13_2 | 30.2 | 24.3 | **−24.1%** | 27.9 | 1.01× |
| 4,096 | 4 | shifted c0 k13_2 | 54.4 | 47.6 | **−14.4%** | 53.1 | 1.00× |
| 131,072 | 1 | original c0 k13_2 | 1,182.3 | 1,312.7 | **+8.95%** | 1,249.2 | 0.53× |
| 131,072 | 4 | shifted c1 k13_2 | 2,184.3 | 2,340.3 | **+6.59%** | 2,632.8 | 0.63× |
| 1,048,576 | 1 | original c1 k13_2 | 10,904.5 | 13,375.1 | **+18.24%** | 12,040.8 | 0.45× |
| 1,048,576 | 4 | shifted c1 k13_2 | 20,919.1 | 24,815.2 | **+15.36%** | 30,563.1 | 0.60× |

### Intel Xeon 6975P-C (AVX-512)

| n | T | best PRDU arm | best PRDU | HEXL shared | saving vs HEXL | root_io | RSS ratio vs HEXL |
|---:|---:|---|---:|---:|---:|---:|---:|
| 4,096 | 1 | shifted c0 k13_2 | 29.2 | 23.8 | **−21.7%** | 32.5 | 1.00× |
| 4,096 | 4 | original c0 k13_2 | 54.8 | 45.7 | **−19.9%** | 60.0 | 1.00× |
| 131,072 | 1 | original c0 k13_2 | 1,228.8 | 1,192.2 | **−3.07%** | 1,379.6 | 0.53× |
| 131,072 | 4 | original c0 k13_2 | 2,208.1 | 2,162.7 | **−2.10%** | 2,711.4 | 0.64× |
| 1,048,576 | 1 | shifted c2 k13_2 | 14,306.6 | 14,698.0 | **+2.66%** | 16,843.3 | 0.43× |
| 1,048,576 | 4 | shifted c0 k0 | 23,330.5 | 25,759.8 | **+8.18%** | 30,590.1 | 0.61× |

## What the combinations do

- **No single combined arm dominates both hosts or all sizes.** The best arm is
  host-, size- and worker-dependent:
  - EPYC: `original c1 k13_2` at 1M/T1 and `shifted c1 k13_2` at 131k/T4 and
    1M/T4; at 4096 `original c0 k13_2`.
  - Xeon: `original c0 k13_2` at 131k and 4096/T4; `shifted c2 k13_2` at 1M/T1;
    plain `shifted c0 k0` at 1M/T4 (where compact2 and lazy both cost a little).
- **K13b lazy prefix** (`_k13_2`) is usually a small win on 131k/1M:
  e.g., Xeon 131k/T1 1,257.8 → 1,228.8 µs, 1M/T1 14,949.9 → 14,682.6 µs;
  EPYC 131k/T1 1,195.5 → 1,182.3 µs, 1M/T1 11,072.6 → 11,059.1 µs. It is not
  universally positive (Xeon 1M/T4 with `shifted c0`: 23,330.5 without lazy vs
  23,515.9 with lazy).
- **K14 compact tables** trade speed for memory. `compact2` halves bridge bytes
  (16,777,216 → 8,388,608 at 1M) and RSS drops to ~107 MiB at 1M/T1, but it is
  slower at 4096/131k and at 1M/T4 on Xeon. On Xeon 1M/T1 it is the best PRDU
  arm (14,306.6 µs); on EPYC 1M/T1 compact1 is the best (10,904.5 µs).
- **Small and mid sizes on AVX-512 still favour HEXL**: 4096 by ~20–24% and
  131k by ~2–3% on Xeon (EPYC 131k now favours PRDU in this run). Memory at
  large sizes is consistently much lower for PRDU: 0.43–0.64× HEXL shared.
- Observed RSS is not an enforced cap; three fixed operand cases; no SEAL,
  OpenFHE or IBM in this run; no general claim for other moduli.

## Next

1. Per-host policy selection: no fixed combined arm wins everywhere; a small
   host-ISA/size/worker selector is the direct consequence.
2. Attack 4096/131k on AVX-512 (K12 says `block16`/boundaries dominate small
   sizes); combine only where measured (EPYC compact1+lazy, Xeon compact2+lazy T1).
3. Enforced memory-budget runs and sanitizer/lifecycle coverage for the combined
   configuration; formal R4 and NT08 remain independent.
