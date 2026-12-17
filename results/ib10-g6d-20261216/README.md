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

## Normalization of the aggregate numbers

The headline memory-capacity factors are real, but they mix two effects:
**aggregate throughput under a fixed cap with unequal worker counts** and
**equal-worker engine speed**. The report's 70/70 maximum-worker check, 62
HEXL-viable scenarios, 44 selector wins, 47/62 best-API32 wins and 55/70
availability-adjusted wins all reproduce from the raw records. The equal-worker
view is:

| Campaign / host | Cap MiB | Aggregate (workers) | Equal-worker PRDU vs HEXL | Engine factor |
|---|---:|---|---|---:|
| M11 EPYC 7763 (AVX2-only) | 256 | 38.22 (4) vs 11.76 (2) | best PRDU T2 19.67 vs 11.76 | **1.67×** (aggregate 3.25×) |
| M11 Xeon 6975P-C (AVX-512) | 256 | 57.95 (4) vs 23.53 (1) | best PRDU T1 23.46 vs 23.53 | **1.00×** (aggregate 2.46×) |
| M11 EPYC 7763 | 384 | 38.09 (4) vs 21.56 (4) | best PRDU T4 38.37 vs 21.56 | **1.78×** |
| M11 Xeon 6975P-C | 384 | 57.93 (4) vs 55.07 (4) | best PRDU T4 57.93 vs 55.07 | **1.05×** |
| G6d EPYC 9V45 | 256 | 76.00 (4) vs 28.49 (1) | same motor T1 29.76 vs 28.49 | **1.04×** (aggregate 2.67×) |
| G6d EPYC 9V74 | 256 | 53.10 (4) vs 24.05 (1) | same motor T1 26.28 vs 24.05 | **1.09×** (aggregate 2.21×) |
| G6d EPYC 9V45 | 384 | 77.18 (4) vs 70.12 (4) | best PRDU T4 78.95 vs 70.12 | **1.13×** |
| G6d EPYC 9V74 | 384 | 52.79 (4) vs 49.73 (4) | best PRDU T4 54.20 vs 49.73 | **1.09×** |

API32 vs API64 shows the same distinction. At 256 MiB the aggregate gain is
+91.4% (EPYC 9V45: API64 T2 39.71 → API32 T4 76.00) and +96.3% (EPYC 9V74:
27.05 → 53.10), but at equal worker count T2 the API32/API64 ratios are only
**1.044×** and **1.036×**; at 384 MiB/T4 they are **1.066×** and **1.054×**.
The large API32 gain is therefore mostly **memory-enabled concurrency**, not
per-worker arithmetic speed.

Products/s per GiB of actual peak memory (G6d, 1M) is 357 / 250 at 256 MiB
versus 123 / 104 for HEXL (2.91× / 2.41×), and 363 / 248 at 384 MiB versus
200 / 142 (1.81× / 1.75×). M11 per-GiB ratios are 4.02× / 2.69× at 256 MiB
and 2.94× / 1.72× at 384 MiB. These are useful memory-productivity metrics,
but they are still aggregate capacity metrics, not single-op latency claims.

## Distance to G5 / G6

- On EPYC 9V74, all G6d policies already meet G5; the best-API32 gap is at most
  0.07% (median 0).
- On EPYC 9V45, only three scenarios exceed 5% for `balanced_prdu32`; all are
  4,096/16,384 cases. Choosing the best PRDU API32 retrospectively reduces them
  to 4.19%, 5.48% and 1.43%; the remaining >5% is **5.48% at 4,096/512**
  (selected arm already is the best API32), i.e. only **0.48 percentage points**
  above the G5 max at that scenario. The other two are selector losses (up to
  6.17 pp at 4,096/224).
- Across the G6b full catalog the best-API32-vs-oracle gap was up to 5.02%
  (EPYC 9V45) and **7.20%** (Xeon 8573C, 4,096/160); so on another host the
  engine gap to close can be as large as ~2.2 pp.
- G6 is still open: no AVX2-only G6d leg, no SEAL/OpenFHE/IBM controls, no
  sizes beyond the five tested, no independent-host replication, and only
  1/2/4 workers (the 8–64-worker projection is withdrawn).

Route: **G6e** small-size cost decomposition (4k/16k, both hosts, seven caps,
random blocks, independent processes, 1M control, separate preparation/copy/
compute/barrier/hash timings, medians/dispersion/CIs); **G6f** fix the selector
to choose the best PRDU API32 (removing the two selection losses) and close
the 4,096/512 engine gap (≈0.5 pp on 9V45, up to ~2.2 pp on Xeon 8573C);
**G6g** scale beyond four workers only on ≥8-core hardware with real 8/16/32/64
measurements, p95 latency and products/s/GiB; then G7–G9. Keep aggregate and
equal-worker metrics separate in every report.

## Hybrid control, sensitivity and G6e diagnostic (2026-12-17 audit)

The attached `Estado_G6_2026-12-17.md` and `Verificacion_G6.zip` were checked
against the G6d archives. Running `verificar_g6.py` on the two original ZIPs
reproduces the supplied `verificacion.csv` **byte-for-byte** (SHA-256
`3b4df217…88bd`), including the 350 full decisions and 1,750 leave-one-replica
recalculations.

- **Hybrid control** (`hybrid_control`, external candidates selectable) passes
  G5 on both hosts: EPYC 9V45 0.00% median / **4.76%** max; EPYC 9V74 0.35% /
  2.61%. The worst gap falls from 10.11% to 4.76% (52.9% relative reduction).
  It uses **HEXL in 14 of 70 scenarios** (all on 9V45), PRDU in 56. Relative to
  `balanced_prdu32`: 13 improvements, 1 regression, 56 unchanged; median gain
  over the 14 modified scenarios is **3.79%**. **This is an external-control
  result, not a PRDU-only G5 pass.**
- **Leave-one-replica sensitivity** reproduces exactly: EPYC 9V45 max becomes
  6.34% (omit 0), 3.80% (1), 7.58% (2), 4.33% (3), 6.03% (4); EPYC 9V74 stays
  ≤2.61%. All three favorable/negative flips on 9V45 are the **16,384/160**
  scenario. Subsets overlap; this is not a probability of passing.
- **4096/512 distance:** current 23,603.58 products/s, G5 requires at least
  23,724.17 (5% below the HEXL oracle 24,972.80), i.e. **+0.51%**. Margin for
  run-to-run variation is still missing.
- **G6e diagnostic (4096 with 224 MiB):** the totals in the narrative reproduce
  from G6d raw: selected 22,083.94/s → 45.28 µs/product (181.13 µs per 4),
  best API32 23,536.92/s → 42.49 µs (169.95 per 4), HEXL 24,566.84/s →
  40.70 µs (162.82 per 4). Sample-derived calculation medians are ≈32.98 /
  32.96 / 25.23 µs; the report's 33.44 / 33.46 / 25.87 µs are consistent with a
  slightly different per-sample aggregation. Thus the two PRDU variants have
  nearly identical calculation time; the selected one loses **≈2.8 µs/product
  in outside-calculation overhead** versus the best API32. HEXL's calculation
  is ≈7.5 µs faster, partly offset by PRDU's lower overhead. The 3,360-record
  G6e diagnostic file and its script were **not attached**; only the summary
  table was available, so the exact 3,360-record decomposition still needs its
  own archive if it is to be audited independently.

Verified: the project is technically viable and the memory-capacity advantage
is real; **G6 is still pending** (PRDU-only fails EPYC 9V45; no AVX2 G6d leg;
no SEAL/OpenFHE/IBM; no >4 workers). R4A is now PASS on the public branch
(run 49972737299, `be67afe`, 14/14); R4B/NT08 remain pending.

## Calibration predictivity and G6f policy implications (2026-12-17 audit)

**The two loss cases are calibration-selection errors, confirmed from raw
records** (calibration medians vs holdout medians, 4 workers, 9V45):

| Scenario | Arm | Calibration | Holdout | Calibration winner | Holdout winner |
|---|---|---:|---:|---|---|
| 4,096/224 | K13_0 | 21,842.78 | 22,083.94 | K13_0 | **K13_2 (23,536.92)** |
| 4,096/224 | K13_2 | 21,707.83 | 23,536.92 | | |
| 16,384/384 | K13_0 | 5,439.67 | 5,582.41 | K13_0 | **K13_2 (5,817.27)** |
| 16,384/384 | K13_2 | 5,391.59 | 5,817.27 | | |

The selector chose correctly from calibration; the predictive gap is the
problem. **A fixed preference for K13_2 is not a fix:** at 4,096/512 K13_0
beats K13_2 on holdout (23,603.58 vs 23,514.09), and at 16,384/160 K13_0 also
wins (5,814.76 vs 5,806.26); on 9V74 4,096/224 K13_0 wins as well.

A simple top-1 calibration-vs-holdout comparison over the API32 arms at T4
(with the caveat that it is not the exact policy rule) shows the scale:

- **EPYC 9V45:** 25/33 scenarios changed winner; max gap from picking the
  calibration top-1 **6.17%**, median **1.23%**.
- **EPYC 9V74:** 16/32 changed; max **2.21%**, median **0.01%**.

**Dispersion-only penalty caution (diagnostic, not a result):** in both wrong
9V45 cases K13_0 actually had *lower* calibration dispersion than K13_2
(4,096/224 spread 5.77% vs 9.65%, CV 1.89% vs 3.45%; 16,384/384 5.50% vs
6.81%, CV 1.78% vs 2.31%). So a naive "penalize high dispersion" rule would
still pick K13_0 and would not fix them; the same pattern appears at G6e
9V74/16,384/192 profile (K13_0 cal spread 32.09% vs K13_2 52.34%, but K13_2
wins holdout). **Recalibration when candidates are within a precommitted
tie threshold is the more promising of the two**, combined with a stability
guard only if it is validated independently.

G6f should therefore evaluate four precommitted policies on fresh independent
seeds: balanced, blocked, stability-penalized, and recalibration-on-tie, while
keeping engines frozen and never using holdout results to choose the winner.
Priority scenarios: 9V45 4,096/224, 4,096/512, 16,384/384, 16,384/160,
**4,096/160 (watch)**, 9V74 16,384/192 (K13_0 vs K13_2); Xeon 8573C as
independent control.

## Retrospective G6f simulation (2026-12-17): ranking audit

The narrative's rank claims were checked directly on the G6d calibration
records (PRDU API32 arms at T4; first 3 calibration replicas vs all 5; holdout
rank):

| Scenario 9V45 | K13_2 cal3 rank | K13_2 cal5 rank | K13_2 holdout rank |
|---|---:|---:|---:|
| 4,096/224 | **4th** | **3rd** | **1st** (K13_0 is 6th) |
| 16,384/384 | **2nd** | **2nd** | **1st** (K13_0 is 6th) |

Thus “recalibrate only the top two candidates” cannot fix 4,096/224 (K13_2 is
4th with three replicas and 3rd with five, and its holdout is 1st). Repeating
the **same inputs** preserves the bias: the 2%-band recalibration reproduces
the five-replica median (0.43%) and leaves the worst case at 10.11%. That is
consistent with the reported simulation; the full 3,500-combination package
and its scripts were not attached locally and are not independently reproduced
here, so the 52/84/36/252 additional-trial counts and policy medians remain
reported results, while the rank/bias mechanics are verified.

**4,096/160 watchdog confirmed from G6d:** balanced (K13_0) 3.98%, while
blocked/g6b (c1_0) 6.72%; K13_2 is 4th in cal5 and 6th in holdout there. A
recalibration rule that selects c1_0/K13_2 can therefore lose 6.72% where
balanced gets 3.98%.

The practical consequence is that **diversity of calibration operands matters
as much as the number of repetitions**. G6f should use fresh independent
operands for every recalibration round (not extra replicas of the same input),
make the paired K13_0 vs K13_2 comparison mandatory when both are available
(alternating execution order), and precommit the band/threshold before any
holdout. The added 4,096/160 watch scenario is now in the priority list.
