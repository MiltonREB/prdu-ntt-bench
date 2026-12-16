# IB10 M10 — wide exact-cap boundary shortlist (up to four challengers)

**Date:** 2026-12-16
**Run:** [49712777232](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/49712777232) — `completed/success` on both matrix legs
**Commit:** `bf6abb8` (`ci/ib10-m10-wide-boundary`)
**Protocol:** M09 holdout with the boundary shortlist widened from at most two to at most four higher-worker challengers per cap; M08 training/selector unchanged; hard cgroup-v2 caps, swap 0, two evaluation replicas, predictions frozen before holdout.

| Matrix leg | Host (4 vCPU) | ISA | Trials | PASS/OOM | Selector |
|---|---|---|---:|---:|---|
| ubuntu-22.04 | AMD EPYC 9V74 | **AVX-512F+IFMA** (`auto_isa=512`) | 858 | 566/292 | 13/13 |
| ubuntu-24.04 | Intel Xeon 6975P-C | **AVX-512F+IFMA** (`auto_isa=512`) | 858 | 530/328 | 13/13 |

**Both M10 legs are AVX-512**, and the 22.04 host differs from M09's AVX2-only
EPYC; M10 is therefore not a direct same-host A/B against M09 and does **not**
re-test the AVX2 cap-180 case. Calibration/boundary cost: 38/8 trials on EPYC,
36/30 on Xeon; exhaustive quotient check 998,244,353 residues with 0 mismatches.
No SEAL/OpenFHE/IBM; 1M only; caps 128–384 MiB; three fixed cases; two replicas.

## Selector regret (vs best feasible arm)

| Host | M10 median / max | M08 median / max | historical median / max | best gain vs historical |
|---|---|---|---|---|
| EPYC 9V74 (AVX-512) | **0.26% / 5.98%** | 0.28% / 45.63% | 5.63% / 45.87% | +84.5% |
| Xeon 6975P-C (AVX-512) | **1.74% / 8.87%** | 3.15% / 49.24% | 3.80% / 50.75% | +99.5% |

Per-cap regret (M10 selected → oracle):

| Cap MiB | EPYC 9V74 | Xeon 6975P-C |
|---:|---|---|
| 128 | 0.00% | 3.31% |
| 144 | **5.98%** | 2.53% |
| 160 | 0.00% | **8.87%** |
| 180 | **0.00%** (M08 45.63%) | 0.78% |
| 184 | 0.26% | **8.15%** |
| 188 | 0.09% | 0.00% |
| 192 | 0.28% | 1.35% |
| 208 | 0.56% | 1.18% |
| 212 | 5.63% | **0.88%** (M08 49.24%) |
| 216 | 0.80% | 1.74% |
| 224 | 0.00% | 3.97% |
| 256 | 1.09% | 3.15% |
| 384 | 0.24% | 0.49% |

## What M10 changed

- **Old outliers fixed where the wider shortlist reached them:** EPYC cap 180
  now probes and selects the compact T4 candidate that the narrow M09 shortlist
  missed (0.00% vs M08 45.63%); Xeon cap 212 switches to T4 correctly
  (0.88% vs M08 49.24%). Boundary probes grew from 6→8 trials on EPYC and
  18→30 on Xeon.
- **But the max-regret threshold is still missed on both legs:** new maxima at
  EPYC cap 144 (5.98%, selected `forced_original_c2_k13_0` T2) and Xeon caps
  160/184 (8.87%/8.15%, selected `auto_original_c2_k13_2` T2). In those caps
  the selected arm was also what M08 chose, while the historical C0 choice was
  closer in some cases (Xeon 160: historical 1.57%; 184: 1.96%). The wide probe
  did not override these decisions; it addressed the old T4 outliers only.
- **Frontier:** EPYC winners reach up to +84.8% over baseline (cap 184); Xeon
  up to +103.0% (cap 216). HEXL is a feasible reference only at caps 256/384 on
  both hosts.

## Gate reading

- **G4: PASS for the M10 scope** (calibration/holdout separated, ISA detected,
  13/13 selected decisions pass both replicas under cap, no selected OOM,
  verified rate and latency reported separately).
- **G5: FAIL overall.** Median ≤2% is met on both hosts (0.26%, 1.74%); max
  ≤5% is met on **neither** (5.98%, 8.87%). The per-ISA AVX-512 max criterion
  fails. Do not promote.
- **G6: PENDING** (1M only, caps ≤384 MiB, two AVX-512 hosts and no AVX2 leg,
  no API64/SEAL/OpenFHE/IBM, fixed cases, two replicas).

## Next

1. Boundary/selector revision for mid-cap decisions (EPYC 144, Xeon 160/184):
   do not switch only on small calibration differences; consider keeping the
   historical C0 arm when the challenger's margin is inside noise, or add
   exact-cap probes for the incumbent too.
2. Re-run with an explicit AVX2-only leg to test the original cap-180 fix.
3. G6 full matrix; G7 sanitizers/lifecycle; G8 R4/NT08; G9 licensing/SBOM.
