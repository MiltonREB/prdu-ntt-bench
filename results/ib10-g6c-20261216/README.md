# IB10 G6b audit — G6c balanced/hybrid fresh-oracle comparison

**Date:** 2026-12-16
**G6b full run:** [49724669220](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/49724669220) — `completed/success`; branch `ci/ib10-g6b-native-full` (`8575241`), build `fbbadc3`.
**G6c run:** [49787850274](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/49787850274) — `completed/success`; branch `ci/ib10-g6c-balanced-fresh` (`377dc6c`), build `fbbadc3`.
**Status:** G6b audit and G6c are exploratory. **G5 is not met on fresh operands; G6 remains pending.** No promotion.
**G6d** ([49893465762](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/49893465762), branch `ci/ib10-g6d-blocked-fresh`, `079a35c`) was **in progress** when this note was written; its results are not included.

## 1. G6b full — independent audit

The two original G6b full artifacts were re-read from their JSONL records. Counts
and the loss decomposition reproduce the reported audit:

- **9,072 trials** = 2 hosts × (2,268 calibration + 2,268 holdout)
- **8,202 exactness-confirmed**, **870 OOM** with cgroup `oom_kill`/`oom_group_kill` evidence
- **42/42 viable decisions** (21 per host), all selected replicas under hard cap

| Host (ISA 512) | Selector vs best PRDU API32 | Best PRDU API32 vs full catalog | Total loss |
|---|---:|---:|---:|
| AMD EPYC 9V45 | 5.47% | 5.02% | **8.38%** |
| Intel Xeon Platinum 8573C | 4.82% | 7.20% | **10.27%** |

- The two losses are **different problems**: best-PRDU-API32 loses to the full
  catalog (including HEXL) by up to 5.02% on EPYC and 7.20% on Xeon, while the
  selector also loses up to 5.47%/4.82% against the best PRDU API32 variant.
- At **1,048,576** coefficients, PRDU was the catalog winner in **14/14**
  scenarios (7 caps × 2 hosts). The weak region is **4,096 on AVX-512**.
- Both G6b full hosts exposed AVX-512; there was no AVX2-only full leg.

Full audit JSON: `g6b_audit/audit.json`.

## 2. G6c — PRDU Balanced and Hybrid Control

Run 49787850274, full fresh-oracle matrix, 9,072 trials (same shape as G6b
full), 42/42 viable decisions, no mathematical discrepancies reported by the
run. Hosts were **AMD EPYC 9V74** (ubuntu-22.04) and **Intel Xeon 6973P-C**
(ubuntu-24.04) — different hosts from G6b full, so absolute times are not
cross-run comparable.

| Policy | Ubuntu 22.04 (EPYC 9V74) median / max | Ubuntu 24.04 (Xeon 6973P-C) median / max | G5 ≤2% / ≤5% |
|---|---|---|---|
| G6b control | 1.58% / 7.07% | 1.34% / 7.16% | FAIL |
| PRDU Balanced | 2.32% / 8.60% | 0.90% / 7.16% | FAIL |
| Hybrid Control (may select HEXL) | 1.07% / 8.60% | 1.52% / 7.16% | FAIL |

- **PRDU Balanced does not consistently improve the G6b selector**: it is worse
  on EPYC (median 2.32% vs 1.58%, max 8.60% vs 7.07%) and better on Xeon
  (median 0.90% vs 1.34%, same max 7.16%). Both still fail the max-5% threshold.
- **Hybrid Control** (external HEXL selectable; 4 choices on EPYC, 2 on Xeon)
  lowers the EPYC median to 1.07% but leaves max 8.60%, and does not help Xeon.
  Its gains are not PRDU engine improvements and are not counted as such.
- G6c therefore confirms the G6b diagnosis: changing the selector alone is not
  enough; even the best PRDU API32 candidate can trail HEXL at 4,096 on
  AVX-512.

## 3. G6d — in progress (not a result)

Branch `ci/ib10-g6d-blocked-fresh` (`079a35c`) / run 49893465762 was started at
2026-12-16 20:10 UTC and was still running at the time of this note.

Protocol (from `g6d_native.py`/`run_g6d.sh`): 5 sizes
(4,096/16,384/131,072/262,144/1,048,576), 5 replicas per phase, 5 policies,
new operand seeds, randomized blocks, inner call repetitions 60/24/9/6/3. Planned
trials: 12,600 per AVX-512 host and 9,450 per AVX2 host; 35 decisions per
policy/host. No G6d outcome is claimed until the run completes and its raw
records are audited.

## 4. Reading

- M11's G5 pass was on the **fixed M07 catalog** (1M, caps 128–384); it does not
  transfer to the fresh G6a operands across 4,096/131k/1M and caps up to 512.
- G6b audit confirms the distinct catalog-competitiveness gap at 4,096; G6c
  shows neither balanced selection nor hybrid selection closes it.
- **G6 is pending**; M11 remains the best candidate. G6d must show a
  reproducible reduction in calibration/replica dispersion and then pass G5
  with fresh oracles; G7–G9 remain pending. `v1.1.0` is untouched.

## Provenance

- G6b full: `ci/ib10-g6b-native-full` `8575241`, build `fbbadc3`; audit in this branch.
- G6c: `ci/ib10-g6c-balanced-fresh` `377dc6c`; artifacts `16996695873`
  (ubuntu-22.04) and `16996098824` (ubuntu-24.04).
- G6d: `ci/ib10-g6d-blocked-fresh` `079a35c`, run 49893465762 (in progress).
- M11: `analysis/ib10-m11-20261216` (`b2c9ccd`).
- Private `v1.1.0` tag `dd37e076` → commit `a9f79aa3`.
