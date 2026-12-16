# Audit M06–M08 / K15–K16b — the M08 omission

**Date:** 2026-12-16
**Scope:** independent check of the reported M06, M06b, M07, M08, K15, K16,
K16b and R4A claims against public run artifacts. No campaign was re-run.

## Verdict

**No arithmetic error was found in M06, M06b, M07, K15, K16 or K16b** — their
reported totals, host losses and speedups reproduce from the fetched artifacts.

**The error is in the M08 report/state:** it described only the **first host**
and left the second host "still running", although the M08 run
[49704755329](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/49704755329)
had already completed on both hosts. The reported M08 totals (858 trials,
36/36 calibration, 8,730 verified calls, 13/13) are the EPYC 9V45 leg only.

## M08 — both hosts (from artifacts)

| Host | Trials | Calibration | Verified calls | Decisions | Median / max regret | Historical median / max |
|---|---:|---:|---:|---|---:|---:|
| AMD EPYC 9V45 | 858 | 36/36 | 8,730 | 13/13 | **1.18% / 46.53%** | 1.37% / 46.49% |
| Intel Xeon 8573C | 858 | 38/38 | 9,918 | 13/13 | **0.54% / 44.79%** | 5.26% / 44.93% |
| **Total** | **1,716** | **74/74** | **18,648** | **26/26** | — | — |

Corrections to the interim M08 report:

1. **Counts:** full M08 is 1,716 trials, 74/74 calibration, 18,648 products and
   26/26 decisions — not 858, 36/36, 8,730 and 13/13.
2. **Conservative caps:** EPYC 9V45 has large regrets at caps 144 (26.73%) and
   212 (46.53%); Xeon 8573C at caps 144 (9.40%), **180 (44.79%)** and 212
   (10.61%). The "144 and 212" list came from the first host only; cap 180 is
   the Xeon maximum.
3. **G5:** M08 does **not** meet G5 (max 46.53% / 44.79% vs ≤5%), even though
   every decision was memory-viable. Memory viability (13/13 or 26/26) and
   performance regret are different gates.
4. **216 MiB gain:** the +86.89% (43.75 → 81.764 products/s) is real for EPYC
   9V45 only. On Xeon 8573C the same 216 MiB comparison is 35.912 → 39.501
   products/s, **+9.99%**. It must not be presented as a general gain.

M08 host artifacts: `ubuntu-22.04/` (EPYC 9V45) and `ubuntu-24.04/` (Xeon
8573C). Full audit: `audit.json`.

## Claims that do reproduce

- **M06:** EPYC 9V45 + Xeon 6975P-C; 2 × 336 = 672 trials, 14/14 decisions,
  6,624 verified calls; losses 192/208 MiB = 41.82%/40.91% (EPYC) and
  160/192 MiB = 1.80%/1.19% (Xeon); 12/14 within 3%.
- **M06b:** Xeon 6975P-C + Xeon 8370C; 960 trials, 32/32 calibration, 20/20
  decisions, 8,748 calls; max loss 1.964%; at 200 MiB on Xeon 8370C, auto T2 →
  forced T4 (45.13% → 0% loss; +82.24% relative).
- **M07:** Xeon 6975P-C + EPYC 9V74; 1,188 trials, 790 PASS / 398 OOM, 13,932
  calls; 216 MiB Xeon 45.38 → 56.33/s (+24.12%); 184 MiB EPYC 25.17 → 46.30/s
  (+83.97%).
- **K15:** 564 processes, 38,070 calls, 14,491,975,680 positions; AVX2/AVX-512
  latencies and RSS match.
- **K16:** both hosts EPYC 7763 (AVX2-only): 576 processes, 38,880 calls,
  15,341,322,240 positions; best API32 31.14/30.57 ms vs HEXL shared
  103.26/97.75 ms.
- **K16b:** one AVX-512 host (EPYC 9V74) and one N/A_ISA (EPYC 7763); 396
  processes, 26,730 calls, 10,547,159,040 positions, 4,860 Lazy-prefix hits;
  one-host AVX-512 evidence only, as already stated.

## R4A — still unverified (additional stale status)

Branch `formal/unified-r4-arithmetic`; two CI runs both failed:
[49705974635](https://github.com/MiltonREB/https-github.com-MiltonREB-prdu-ntt-verifier/actions/runs/49705974635)
(`02f384f`) and
[49708571631](https://github.com/MiltonREB/https-github.com-MiltonREB-prdu-ntt-verifier/actions/runs/49708571631)
(`4d47531`, the "rerun"). GitHub's log/artifact endpoints returned 404 and no
R4A artifacts are available. Therefore the 14 targets are **not demonstrated**;
the status should be "both runs failed, cause unknown", not merely "rerun
requested".

## Assessment

This is a **reporting/aggregation error** (the M08 interim state was promoted as
if it were the complete campaign), plus a stale R4A status. It is not evidence
of fabricated numbers in M06/M06b/M07/K15/K16/K16b. The corrective actions are:
report M08 as 26/26 / 18,648 calls / 74/74 calibration with max regret
46.53%/44.79%; treat 216 MiB +86.89% as host-specific; and keep R4A uncounted
until a Lean run produces auditable output.

`v1.1.0` remains intact at `a9f79aa3`.
