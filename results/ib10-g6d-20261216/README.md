# IB10 G6d — blocked expanded fresh-oracle comparison (audit)

**Date:** 2026-12-16
**Run:** [49893465762](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/49893465762) — `completed/success` on both legs
**Branch/commit:** `ci/ib10-g6d-blocked-fresh` (`079a35c`), build `fbbadc3`
**Status:** `COMPLETE_G6D_BLOCKED_EXPERIMENT`. **G5 is met on `ubuntu-24.04` (EPYC 9V74) for all five policies, but not for PRDU-only policies on `ubuntu-22.04` (EPYC 9V45); G6 remains pending.** No promotion.

| Leg | Host | ISA | Trials | Calibration PASS/OOM | Holdout PASS/OOM | Decisions/policy |
|---|---|---|---:|---|---|---:|
| ubuntu-22.04 | AMD EPYC 9V45 | AVX-512 | 12,600 | 5,940 / 360 | 5,940 / 360 | 35 |
| ubuntu-24.04 | AMD EPYC 9V74 | AVX-512 | 12,600 | 5,915 / 385 | 5,915 / 385 | 35 |

Both hosts were **AVX-512**. The planned AVX2 leg (9,450 trials) did not run;
G6d therefore confirms only AVX-512 behavior. Protocol: 5 sizes
(4,096/16,384/131,072/262,144/1,048,576), 5 replicas, new operand salts,
randomized blocks, uniform ABI/arms, 5 precommitted policies, inner repetitions
60/24/9/6/3. 25,200 trials total; 350 policy decisions; all 35/35 decisions per
policy passed their replicas; OOM rows are cgroup-explained.

## Policy results (holdout regret vs all-catalog oracle)

| Policy | EPYC 9V45 median / max | EPYC 9V74 median / max | External choices | G5 |
|---|---:|---:|---:|---|
| g6b control | 2.74% / 10.11% | 0.00% / 2.21% | 0 / 0 | FAIL on 9V45 |
| PRDU Balanced | 1.55% / 10.11% | 0.35% / 2.61% | 0 / 0 | FAIL on 9V45 |
| PRDU Blocked | 2.32% / 9.54% | 0.01% / 2.21% | 0 / 0 | FAIL on 9V45 |
| Blocked hybrid | 0.45% / 5.64% | 0.01% / 2.21% | 14 / 0 | FAIL on 9V45 |
| Hybrid control | **0.00% / 4.76%** | 0.35% / 2.61% | 14 / 0 | PASS (external) |

- **EPYC 9V74:** every policy meets G5; PRDU Blocked is 0.01% median / 2.21%
  max, and G6b control is 0.00% / 2.21%. This host is clean.
- **EPYC 9V45:** the weak region is 4,096/16,384. PRDU-only policies fail the
  5% max: Blocked 9.54% (4,096/cap512), Balanced 10.11% (4,096/cap224), G6b
  control 10.11%. Blocked hybrid reaches 5.64% but uses 14 external choices and
  still misses max; only Hybrid control (14 external choices, 0.00%/4.76%)
  passes, and those external selections are **not** PRDU improvements.
- **Host1 failure is not a calibration-noise artifact alone:** calibration
  replica spread (median `(max-min)/median` per group) remained 6.88–8.03% on
  EPYC 9V45, versus 0.80–2.23% on EPYC 9V74. G6c spreads were 5.49–9.55%; G6d
  reduced dispersion strongly on 9V74 but not on 9V45.

| Size | EPYC 9V45 calibration spread | EPYC 9V74 calibration spread |
|---|---:|---:|
| 4,096 | 7.09% | 0.86% |
| 16,384 | 8.03% | 0.80% |
| 131,072 | 7.84% | 2.16% |
| 262,144 | 6.96% | 2.23% |
| 1,048,576 | 6.88% | 1.71% |

## Reading

G6d's blocked/repeated protocol works on one host but does not solve the
EPYC 9V45 4k–16k competitiveness gap. The recurring pattern is now clear:
**PRDU is competitive or winning at 131k/262k/1M; on AVX-512 at 4,096–16,384
HEXL can still beat the best PRDU API32 candidate by >5%**, independently of the
selector. Better selection cannot recover a catalog gap. G6 still needs:
- an AVX2-only full leg (absent here),
- the catalog/engine gap at 4k/16k addressed or explicitly scoped out,
- SEAL/OpenFHE/IBM controls,
- new sizes/seeds beyond the G6d salts and independent-host replication,
- G7–G9.

No stable/commercial claim; `v1.1.0` remains intact at `a9f79aa3`.

Audit JSON: `audit.json`.
