# G6f independent-operand replication on EPYC 9V45/9V74 + G7 memory checks (audit)

**Date:** 2026-12-17
**Branch:** `ci/ib10-g6f-replica-20261217` (isolated; no merge). Fused candidate frozen
from `g6f` (`f528edd`); no engine changes in this round.
**Runs:** [50133411316](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/50133411316) (G6f replication), [50133651801](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/50133651801) (G7 memory checks), [50134611816](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/50134611816) (8573C request — skipped, no artifacts).

## 1. Replication — 9,520 trials, all PASS

Four independent legs, each with fresh calibration/fresh/holdout operands and
14 scenarios (4,096/16,384 × seven caps, 4 workers):

| Leg | Host | calibration | fresh | holdout | total |
|---|---|---:|---:|---:|---:|
| d | EPYC 9V45 | 910 | 560 | 910 | 2,380 |
| a | EPYC 9V74 (replica 3) | 910 | 560 | 910 | 2,380 |
| b | EPYC 9V74 (replica 1) | 910 | 560 | 910 | 2,380 |
| e | EPYC 9V74 (replica 2) | 910 | 560 | 910 | 2,380 |
| **Total** | | | | | **9,520** |

All 9,520 rows are `PASS_EXACTNESS`; **0 OOM, 0 discrepancies**. Combined with
the original G6f round (15,288 trials, all PASS), the two G6f stages total
**24,808 native trials**.

## 2. Fused product results

Raw `prdu_auto_fused` beats Balanced-selected in **56/56** scenarios (14×4);
`fused_only` meets G5 in **4/4** legs. Calculation time uses `product_us`,
throughput uses `verified_products_s`.

| Leg | Host | Balanced med/max | fused_only med/max | fused_guard med/max | Calc | Products/s | Peak median | G5 (fused_only) |
|---|---|---:|---:|---:|---:|---:|---:|---|
| d | EPYC 9V45 | 5.45% / 7.94% | **1.84% / 4.85%** | 1.84% / **5.14%** | **−19.15%** | **+3.05%** | +0.250 MiB | **PASS** |
| b | EPYC 9V74 | 2.14% / 9.05% | 0.00% / 0.00% | 0.00% / 1.99% | −10.76% | +2.19% | +0.227 MiB | PASS |
| e | EPYC 9V74 | 2.39% / 4.27% | 0.00% / 0.00% | 0.00% / 0.00% | −10.46% | +2.45% | +0.193 MiB | PASS |
| a | EPYC 9V74 | 4.25% / 5.32% | 0.00% / 0.00% | 0.00% / 0.00% | −19.36% | +4.44% | +0.244 MiB | PASS |

Median peak memory increase 0.193–0.250 MiB. EPYC 9V45 historical problem
scenarios now: 4,096/224 **0.99%** (was 10.11%), 4,096/512 **2.34%** (was
5.48%), 16,384/384 **1.85%** (was 5.41%), 16,384/160 **0.54%** (was 2.15%),
4,096/160 **0.35%** (was 3.98%). Direct 9V45 comparison: Balanced median 5.45% /
max 7.94% vs fused 1.84% / 4.85% — both G5 thresholds crossed, but with
**narrow margins** (0.16 pp on median, 0.15 pp on max); 3–5% margin is still
recommended before generalizing.

**Guard failure at 9V45 16,384/256:** Balanced 5.14%, fused 3.37%,
`fused_guard` 5.14% (max). The frozen 3-of-4 fresh-round guard rejected fused
because it won **2/4** fresh rounds; guard max 5.139% fails G5 by 0.139 pp.
This is a policy-design issue, not an engine regression: `fused_only` passes.
The data support using fused as the default route for the compatible sizes
(4,096/16,384) and reserving fallback for incompatibility or *demonstrated*
regressions; the 3-of-4 guard is too strict. Any such change must be
precommitted and validated on fresh seeds.

## 3. Xeon 8573C and G7

- **Xeon 8573C:** request run 50134611816 ran on non-8573C runners; all jobs
  skipped after runner identification, **0 artifacts**. The previous 8573C
  result stands: fused median 2.22% / max 4.29% — **median misses by 0.22 pp**.
- **G7 run 50133651801:** ASan+UBSan+LSan build with `detect_leaks=1`; shared
  prewarmed plans, 1/2/4 threads, both `K11_FORCE_AVX2=0` and `=1`. Log:
  `PASS shared prewarmed plans, 504 products, 504 invalid, 30 state checks`
  for each force mode → **1,008 products, 1,008 invalid inputs, 60 state
  checks** total. G7 remains partial: concurrent plan initialization/destruction
  and dedicated race detection (e.g. TSan) are not covered.

## 4. Limits

Focused 14-scenario matrix only; no 1M/131k/262k, no SEAL/OpenFHE/IBM, no full
AVX2 matrix, no independent non-EPYC host for the fused 9V45/9V74 result. G6 is
still pending; G6g (>4 workers) is a separate scalability extension; R4A is
PASS 14/14 but R4B/NT08 and the fused-route implementation correspondence are
pending; G9 pending; release not guaranteed; `v1.1.0` intact.
