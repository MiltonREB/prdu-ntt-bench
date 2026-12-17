# IB10 G6e — focused timing and uninstrumented control (audit)

**Date:** 2026-12-17
**Run:** [49966457150](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/49966457150) — `completed/success`
**Branch/commit:** `ci/ib10-g6e-timing-20261217` (`4988ac3`)
**Status:** `G6E_FOCUSED_ONLY` — reduced catalog, not a G6 pass.

| Leg | Host | ISA | Matrix | Reps |
|---|---|---|---|---:|
| ubuntu-22.04 | AMD EPYC 7763 | **AVX2-only** | 15 scenarios | 5 |
| ubuntu-24.04 | AMD EPYC 9V74 | **AVX-512** | 15 scenarios | 5 |

Matrix: 4,096 and 16,384 coefficients × 7 caps (128–512 MiB), plus 1,048,576/384
as control; **4 workers**; 4 arms on AVX2 and 5 on AVX-512 (PRDU API32 c0,
forced c0; AVX-512 adds auto c0 k13_2; HEXL and HEXL shared); **baseline** (uninstrumented) and
**profile** (stage timers) runs; 5 policies. **2,700 trials** (1,350 per mode),
**2,660 exact**, **40 OOM**, **300 policy decisions** (all selected replicas
passed; 15/15 per policy/host/mode). Total: 15 scenarios per host, not the full
G6d 35-scenario/five-size matrix.

## Results (regret vs best viable catalog candidate)

| Host / mode | Policies | Median range | Max range | G5 |
|---|---|---|---:|---|
| EPYC 7763 AVX2 / baseline | all 5 | 0.14–0.30% | **1.22%** | PASS |
| EPYC 7763 AVX2 / profile | all 5 | 0.00% | **2.85%** | PASS |
| EPYC 9V74 AVX-512 / baseline | all 5 | 1.31–1.82% | **4.20%** | PASS |
| EPYC 9V74 AVX-512 / profile | blocked/g6b | 0.32–0.42% | **2.30%** | PASS |
| EPYC 9V74 AVX-512 / profile | blocked_hybrid | 0.71% | 4.23% | PASS |
| EPYC 9V74 AVX-512 / profile | balanced / hybrid | 0.96 / 1.16% | **6.77%** | **FAIL** |

Findings:

- **The AVX2-only leg is clean in this reduced matrix** (EPYC 7763, 4 workers,
  4k/16k + 1M/384 control): both baseline and profile pass, maxima 1.22% and
  2.85%.
- **EPYC 9V74 is clean in baseline** (max 4.20%) as in G6d; the **profile**
  instrumentation changes the balanced and hybrid results to max 6.77%
  (blocked_hybrid 4.23%, blocked/g6b 2.30%). Baseline is the performance
  control; profile is for attribution, not for replacing G5 measurements.
- This run **does not include EPYC 9V45** (the remaining problematic host), and
  is not the full matrix. It therefore supports “AVX2 reduced matrix passes”,
  not a G6 pass.

## Stage profile

Profile rows carry `stage_ns` with `[setup, copy, wait, calc, verify]` per
worker. At 4,096/224 (median, 4 workers) verification dominates: EPYC 7763
PRDU 200.9 ms of 278.5 ms total (72.1%; calc 25.2%), HEXL shared 184.2/362.4 ms
(50.8%); EPYC 9V74 PRDU 147.4/189.7 ms (77.7%; calc 20.2%), HEXL 148.2/189.3 ms
(78.3%). At 16,384/160 the same pattern holds (73–75% verify on PRDU). This
supports separating **verification/SHA, synchronization, copies and
calculation** rather than optimizing only the transform. The 3,360-record
diagnostic archive mentioned in the narrative was not part of this run's
attachments; the run itself provides 2,700 trial records plus the stage arrays.

## Remaining G6 items

PRDU-only still fails EPYC 9V45 at 4,096/512 (5.48%; +0.51% for 5% with no
margin) and has selector losses at 4,096/224 and 16,384/384; Xeon 8573C showed
a 7.20% engine gap in G6b. G6 also still needs SEAL/OpenFHE/IBM controls,
independent hosts/seeds, and the full matrix; **>4 workers is G6g scalability,
not a G6 gate**. R4A is now PASS on the public branch: run 49972737299,
`be67afe`, 14/14; R4B/NT08 remain pending.

## G6e follow-up audit (2026-12-17): stage_ns coverage and 16,384/192

- **1,330 trials carry `stage_ns`**: the 590 PASS rows on EPYC 7763 and 740 on
  EPYC 9V74 in `profile` mode (1,330 total); baseline rows and OOM rows have no
  stage arrays. Verified directly from the raw JSONL.
- **EPYC 9V74, 16,384/192, 4 workers:** baseline PRDU C0 K13_0 3,788.90/s,
  C0 K13_2 3,789.62/s, HEXL shared 3,839.93/s; balanced_prdu32 selects K13_0
  (loss 1.329%), blocked_prdu32 selects K13_2 (loss 1.310%). In profile:
  K13_0 3,491.26/s, K13_2 3,742.44/s, HEXL shared 3,744.65/s; balanced selects
  K13_0 (loss **6.767%**), blocked selects K13_2 (loss **0.059%**). Thus the
  same near-parity PRDU variant exists (K13_2), but selection between
  `K13_0`/`K13_2` is sensitive to the measurement/instrumentation; this must
  be separated from host variability before G6f.
- **Stage shares** (sum of `stage_ns` across all PASS reps of C0 K13_0):
  EPYC 7763 4,096/224 calc 24.93% / verify 71.63%; 9V74 calc 20.01% /
  verify 77.67%; 7763 16,384/160 calc 24.63% / verify 73.05%; 9V74 calc 21.01%
  / verify 74.56%. These differ by <1 pp from the narrative table
  (25.11/72.17, 20.01/78.00, 24.67/73.39, 21.27/75.70), consistent with a
  slightly different aggregation/denominator; the conclusion is unchanged.
- **G6f priority scenarios:** 9V45 4,096/224 (selection), 9V45 4,096/512
  (engine, 3–5% margin), 9V45 16,384/384 (selection), 9V45 16,384/160
  (stability), 9V74 16,384/192 (K13_0 vs K13_2 stability); keep Xeon 8573C as
  independent control.
- **R4A** is now verified separately: run 49972737299, commit `be67afe`,
  `PASS_R4A_LEAN_AXIOM_AUDIT: 14 targets`; 14 scalar contracts, R4B/NT08
  pending. See `analysis/ib10-r4a-20261217` (`237413e`).
- **G6e calibration at 9V74 16,384/192:** baseline K13_0 cal 3,747.24 /
  K13_2 3,765.03; holdout 3,788.90 / 3,789.62. Profile K13_0 cal 3,639.56 /
  K13_2 3,697.22; holdout 3,491.26 / 3,742.44. Profile calibration spreads:
  K13_0 32.09% vs K13_2 52.34% (CV 11.21% vs 20.37%): K13_0 has lower
  dispersion yet loses the holdout, so a naive dispersion penalty would pick
  the worse arm. This reinforces using **recalibration-on-tie** with
  precommitted thresholds rather than a simple stability penalty.
