# IB10 M09 — boundary-calibrated Unified selector holdout

**Date:** 2026-12-16
**Run:** [49708714067](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/49708714067) — `completed/success` on both matrix legs
**Commit:** `cac6a7ee00525536196d2a7213c07f967f41afc6` (`ci/ib10-m09-boundary-selector`)
**Status:** `COMPLETE_BOUNDARY_SELECTOR_HOLDOUT`; frozen SHA-256 oracle; exhaustive
quotient check `998244353` residues, 0 mismatches; `hexl_shared`/`hexl` controls.

| Matrix leg | Host (4 vCPU) | ISA | Trials | PASS / OOM | Verified product calls | Prefix hits |
|---|---|---|---:|---:|---:|---:|
| ubuntu-22.04 | AMD EPYC 9V74 | **AVX2-only** (`auto_isa=2`) | 624 | 452 / 172 | 8,460 | 0 |
| ubuntu-24.04 | Intel Xeon 6975P-C | **AVX-512F+IFMA** (`auto_isa=512`) | 858 | 530 / 328 | 8,730 | 2,898 |

Both: sizes 1,048,576; workers 1/2/4; 13 hard cgroup-v2 caps
(128/144/160/180/184/188/192/208/212/216/224/256/384 MiB), zero swap;
two independent evaluation replicas; calibration and boundary probes are
separate, bounded and reported with their own cost; predictions were frozen
before the evaluation batch. No SEAL/OpenFHE/IBM in this run.

## Selector result (holdout regret vs best feasible arm)

| Cap MiB | AVX2 selected → oracle | AVX2 regret | AVX-512 selected → oracle | AVX-512 regret |
|---:|---|---:|---|---:|
| 128 | `auto_original_c2_k13_0` T2 → same | 0.26% | `auto_original_c0_k13_2` T1 → same | 1.94% |
| 144 | `auto_original_c2_k13_0` T2 → same | 0.00% | `auto_original_c1_k13_0` T2 → same | 3.13% |
| 160 | `forced_original_c2_k13_0` T2 → same | 0.21% | `auto_original_c1_k13_0` T2 → same | 0.00% |
| 180 | `forced_original_c2_k13_0` T2 → `auto_original_c2_k13_0` T4 | **48.95%** | `auto_original_c1_k13_0` T2 → same | 3.16% |
| 184 | `forced_original_c2_k13_0` T4 → same | 0.57% | `auto_original_c1_k13_0` T2 → same | 1.46% |
| 188 | `forced_original_c1_k13_0` T4 → same | 0.34% | `auto_original_c1_k13_0` T2 → same | 2.74% |
| 192 | `forced_original_c1_k13_0` T4 → same | 0.38% | `auto_original_c1_k13_0` T2 → same | 3.06% |
| 208 | `forced_original_c1_k13_0` T4 → same | 0.00% | `auto_original_c1_k13_0` T2 → same | 1.98% |
| 212 | `forced_original_c1_k13_0` T4 → same | 0.22% | `auto_original_c2_k13_0` T4 → same | 0.57% |
| 216 | `forced_original_c1_k13_0` T4 → same | 0.01% | `auto_original_c2_k13_0` T4 → same | 1.32% |
| 224 | `forced_original_c1_k13_0` T4 → same | 0.70% | `auto_original_c2_k13_0` T4 → same | 0.16% |
| 256 | `forced_original_c1_k13_0` T4 → same | 0.26% | `auto_original_c2_k13_0` T4 → same | 0.00% |
| 384 | `forced_original_c1_k13_0` T4 → same | 0.97% | `auto_original_c2_k13_0` T4 → same | 0.98% |

| Host | M09 median / max | M08 median / max | historical-only median / max |
|---|---|---|---|
| EPYC 9V74 (AVX2-only) | **0.26% / 48.95%** | 0.26% / 48.95% | 1.17% / 49.10% |
| Xeon 6975P-C (AVX-512) | **1.46% / 3.16%** | 1.94% / 51.63% | 1.54% / 50.03% |

Selector passes 13/13 with 0 abstentions on both hosts. Gains vs historical:
up to +95.8% on AVX2 (caps 184/188) and +93.9% on AVX-512 (cap 144);
M09 vs M08 on AVX-512: +100.3% at cap 144 and +24.2% at cap 212.

## Frontier highlights

- AVX2 host: winners reach 18.9→37.1 verified products/s as caps grow; the
  best baseline (`forced/auto original C0`) is up to **96.3% slower** than the
  winner at caps 180/184; `hexl`/`hexl_shared` appear as feasible alternatives
  only from cap 192 up.
- AVX-512 host: winners reach 22.7→55.8 verified products/s; improvement vs
  baseline is up to **+100.1%** at cap 144 (T2) and **+25.4%** at cap 216 (T4);
  HEXL appears at caps 256/384.
- The oracle changes by cap and host; this is a per-cap, per-ISA policy, not a
  single fixed arm.

## The AVX2 cap-180 outlier

At cap 180 on EPYC, both T4 challengers in the separate exact-cap boundary
probe were **OOM-killed at 180 MiB** (peak exactly 180.0 MiB), so the selector
kept the T2 incumbent (18.9 calls/s); in the independent evaluation batch the
T4 winner passed at 177.8 MiB peak (37.0 calls/s), producing 48.95% regret.
This is the single max-regret outlier; probes and evaluation disagree due to
allocation/fragmentation variance at the exact cap. Caps 184/188/192 and above
switch to T4 and have ≤0.6% regret.

## Gate reading

- **G4:** calibration and holdout are separate; ISA is detected (2 vs 512);
  all 13 selected cap decisions pass both replicas under their hard cap; no selected
  decision is OOM; verified throughput and latency are reported separately.
  **Pass for the M09 scope** (1M, caps 128–384, workers 1/2/4, two replicas).
- **G5:** median ≤2% is met on both hosts (0.26% / 1.46%). Max ≤5% is met on
  AVX-512 (3.16%) but **not on AVX2-only (48.95% at cap 180)**. Per-ISA reading:
  AVX-512 passes, AVX2 fails. **Overall G5 not met; do not promote.**
- **G6:** still PENDING. M09 covers only 1M, caps up to 384 MiB, PRDU API32 +
  HEXL controls, three fixed cases, two replicas and no new operand seeds; no
  4096/131k, PRDU API64, SEAL/OpenFHE/IBM, or separate full-matrix replication.

## Next

1. Fix the AVX2 exact-cap boundary probe / cap-180 transition (more probe
   replicas, guard for OOM-at-cap, or a conservative T4 threshold); re-run M09
   holdout with the same precommitment.
2. Run G6 (tamaños 4096/131k/1M, caps 128–512, workers 1/2/4, new seeds,
   API64/HEXL/independent controls, swap-off sweep).
3. G7 sanitizers/lifecycle/ABI, G8 formal R4/NT08, G9 licensing/SBOM remain
   pending. No stable or commercial claim.
