# IB10 G6a / G6b — fresh-oracle preflight, native smoke and full exploratory matrix

**Date:** 2026-12-16
**G6a package:** `PRDU_G6a_oracle_preflight.zip` (local, SHA256SUMS verified)
**G6b smoke run:** [49713830195](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/49713830195) — `completed/success` both legs, commit `dd30cfa`
**G6b full run:** [49724669220](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/49724669220) — `completed/success` both legs, build commit `fbbadc3` (`ci/ib10-g6b-native-full`, head `8575241`)
**Status:** exploratory only. **Not G6 PASS, not G5 approval, no promotion.** G6 remains pending.

## G6a — fresh operand sets

- SHA256SUMS verified for both delivered ZIPs; G6a `generate.py` reproduced:
  **12 historical hashes PASS**, direct convolution n=16 PASS, **27 calibration +
  27 holdout** new hashes, disjoint sets.
- Oracle hashes (LF-normalised): calibration `e2221e69…f5bc7`, holdout
  `d477dbb2…7b8d6`; G6b used exactly these two inputs, calibration and holdout
  as separate phases. G6a is reference preparation only, not a native run.

## G6b smoke — 3 sizes, cap 384 MiB, 1 worker, new operands

Run 49713830195, commit `dd30cfa`; 72 trials (36 calibration + 36 holdout),
`PASS_G6B_SMOKE_ONLY`, 648 verified timed products. Arms: PRDU API32 and API64
(`prdu_auto_original_c0_k13_0`), HEXL shared and per-worker.

| Host | ISA | Size | PRDU API32 | PRDU API64 | HEXL shared | HEXL |
|---|---|---:|---:|---:|---:|---:|
| AMD EPYC 7763 | **AVX2-only** | 4,096 | 4,250.5/s | 4,304.5/s | 3,455.8/s | 3,374.8/s |
| | | 131,072 | 138.4/s | 138.2/s | 89.5/s | 89.8/s |
| | | 1,048,576 | 16.70/s | 16.59/s | 10.44/s | 10.41/s |
| AMD EPYC 9V45 | **AVX-512** | 4,096 | 9,135.5/s | 9,022.1/s | 9,380.0/s | 9,437.0/s |
| | | 131,072 | 277.2/s | 270.6/s | 273.4/s | 271.3/s |
| | | 1,048,576 | 31.73/s | 30.00/s | 29.25/s | 29.17/s |

On the AVX2-only host PRDU beats HEXL at all three sizes (+23% to +60%); on the
AVX-512 host PRDU is slightly behind at 4096 (−2.6%) and ahead at 131k (+1.4%)
and 1M (+8.5%). API32 has lower RSS at 1M (109.4 vs 145.5 MiB API64; HEXL
237.6 MiB).

## G6b full — 3 sizes, 7 caps 128–512 MiB, workers 1/2/4, 3 replicas

Run 49724669220; each phase has 2,268 trials (3 sizes × 7 caps × 3 worker
counts × 12 arms × 3 replicas); 4,536 trials per host. Both CI hosts are
**AVX-512**: EPYC 9V45 (ubuntu-22.04) and Xeon Platinum 8573C (ubuntu-24.04).
Fresh G6a operands; calibration and holdout in separate randomized phases;
hard cgroup-v2 caps, swap 0; selected arm is PRDU API32; oracle includes PRDU
API64 and HEXL.

| Host | PASS/OOM per phase | Eligible/passes | Median regret | Max regret |
|---|---|---|---|---:|---:|
| EPYC 9V45 (AVX-512) | 2,058 / 210 | 21/21 | **1.20%** | **8.38%** |
| Xeon 8573C (AVX-512) | 2,043 / 225 | 21/21 | **2.05%** | **10.27%** |

Regret by size (median / max across caps):

| Host | 4,096 | 131,072 | 1,048,576 |
|---|---|---|---|
| EPYC 9V45 | 3.96% / 8.38% | 0.80% / 2.26% | 1.11% / 5.47% |
| Xeon 8573C | **6.24% / 10.27%** | 1.31% / 4.08% | 1.28% / 2.31% |

- All 21 selected scenarios pass their replicas under cap; OOM rows are
  explained by cgroup events (no unexplained failures). Calibration/holdout
  walls: 501/505 s on EPYC, 739/731 s on Xeon.
- **4,096 on AVX-512 is the weak point** (HEXL leads; Xeon median regret
  6.24%), and 1M/cap256 on EPYC shows 5.47%. 131k is ≤4.08% on both hosts;
  1M Xeon is ≤2.31%.
- The full mode has **no AVX2-only leg** in this run (both hosts exposed
  AVX-512), and it still uses the diagnostic M09b/calibration-median selector,
  not the M11 balanced selector. It has no SEAL/OpenFHE/IBM controls, no new
  sizes beyond the three historical ones, and fresh operands only from G6a.
- A local 2-vCPU WSL full run was also executed for validation (median 3.18%,
  max 19.42%) and is consistent with the CI picture: the diagnostic selector
  does not meet G5 on fresh operands.

## Gate reading

- **G4-style evidence:** calibration and holdout are separate, ISA detected
  (512), every selected scenario passes all replicas under cap, no selected
  OOM, and verified throughput and latency are separate. This is evidence for
  the G6b exploratory run, not a final selector approval.
- **G5: NOT met.** EPYC median 1.20% is ≤2% but max 8.38% >5%; Xeon median
  2.05% >2% and max 10.27% >5%. The M11 G5 pass was on the fixed M07 catalog,
  caps 128–384, 1M only; it does **not** transfer to fresh G6a operands across
  4096/131k/1M and caps up to 512.
- **G6: PENDING.** No promotion; keep G5 unchanged.

## Provenance

- G6b smoke branch `ci/ib10-g6b-native-smoke` `dd30cfa`; full branch
  `ci/ib10-g6b-native-full` `8575241`; pinned M09b build commit `fbbadc3`.
- G6a oracles: calibration `e2221e69…f5bc7`, holdout `d477dbb2…7b8d6`.
- M11 balanced selector: `analysis/ib10-m11-20261216`, `c55fbd15`.
- Private `v1.1.0` tag `dd37e076` → `a9f79aa3` (untouched).

## Next

1. Integrate the **M11 balanced selector** with the G6a fresh operands and the
   full 3-size × 7-cap × 1/2/4-worker matrix; fix the 4096 AVX-512 selector gap.
2. Add an AVX2-only full leg, SEAL/OpenFHE/IBM controls, new sizes/seeds, and
   independent-host replication; then re-evaluate G4–G6.
3. G7 sanitizers/lifecycle/ABI, G8 formal R4/NT08, G9 licensing/SBOM.
