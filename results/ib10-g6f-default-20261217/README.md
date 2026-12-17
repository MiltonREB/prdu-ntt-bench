# G6f default32 + immutable dispatch + G7 sanitizers (audit)

**Date:** 2026-12-17
**Branch:** `ci/ib10-g6f-default-20261217` (isolated; no merge)
**Runs:** [50136557565](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/50136557565) (first performance, 4,760 trials), [50136905820](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/50136905820) (corrected dispatch, 7,140 trials), [50136700497](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/50136700497) (TSan race reproduction), [50137272571](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/50137272571) (integrated sanitizers).

## 1. Trials and policies

**11,900 new trials** (5 legs × 2,380), all `PASS_EXACTNESS`, 0 OOM, 0
discrepancies. Combined G6f total **36,708** (24,808 prior + 11,900).

| Leg | Host | default32 med/max | G5 | Balanced med/max |
|---|---|---:|---|---:|
| first-9V45 | EPYC 9V45 | 0.47% / 2.64% | PASS | 2.38% / 3.78% |
| first-8573C | Xeon 8573C | 1.17% / 3.95% | PASS | 3.57% / 7.44% |
| corrected-9V45 | EPYC 9V45 | **0.00% / 1.86%** | PASS | 1.84% / 3.48% |
| corrected-8573C-rep1 | Xeon 8573C | **2.43% / 4.07%** | **FAIL median** | 4.43% / 10.50% |
| corrected-8573C-rep2 | Xeon 8573C | **3.59% / 4.37%** | **FAIL median** | 6.25% / 6.53% |

All figures reproduce from the summaries. `default32` in the corrected legs
records **40 wins, 2 ties, 0 losses vs Balanced** across 42 scenarios
(corrected-9V45 12/2/0; each corrected 8573C 14/0/0).

## 2. default32 policy and Xeon 4096

`g6f_safe.py` prefers the fused product for compatible 4,096/16,384 four-worker
cases and falls back to Balanced only when **both** conditions hold: ≥3 of 4
independent comparisons lose **and** the median ratio ≤0.98. The logic and its
unit checks are in `code/g6f_safe.py`; the candidate is frozen before fresh
evaluation.

- **Corrected 8573C legs:** the selected own API32 arm (fused included) is the
  best own API32 in **28/28** scenarios; nevertheless HEXL is the oracle in
  **all 14 size-4,096 scenarios** (7/7 per leg). Even a retrospectively perfect
  selector over the available own API32 arms would have failed both corrected
  runs. The gap is an engine gap at 4,096, not a selection gap.
- Corrected 8573C 4,096 loss medians: **3.28%** (rep1) and **4.06%** (rep2).
  Speedups: calc **−8.49% / −13.21%**, products/s **+1.91% / +2.78%**, median
  peak memory **+0.174 / +0.252 MiB**.
- **Xeon 8573C is not stable:** first run 1.17%/3.95% PASS; the two corrected
  runs 2.43%/4.07% and 3.59%/4.37% FAIL; the pre-correction result was
  2.22%/4.29% FAIL. The runs used different compilers and instances; the
  compiler/instance/patch contribution is not isolated. Do not treat the
  first-run PASS as a stable Xeon 8573C G5 pass.
- **Compiler correlation (from artifact `compiler.txt`):** Xeon 8573C first
  PASS used Ubuntu 24.04 **g++ 15.2.0**; corrected FAILs used Ubuntu 22.04
  **g++ 11.4.0** (3.59%/4.37%) and Ubuntu 24.04 **g++ 13.3.0** (2.43%/4.07%).
  EPYC 9V45 passed with g++13.3.0 (0.47%/2.64%) and g++15.2.0 (0.00%/1.86%).
  This points to compiler/codegen sensitivity of the small Intel 4,096 path
  (consistent with the 3.28–4.06% 4,096 losses), but CPU/instance is still
  confounded. The next experiment should hold host and inputs fixed while
  comparing g++ 11/13/15.

## 3. G7 race fix — verified

Run 50136700497: TSan reproduces a data race at `fused.cpp:312` on the global
`force_avx2` written concurrently by `d_create`; log shows
`WARNING: ThreadSanitizer: data race` and `Location is global 'force_avx2'`.
`code/g7_fix_dispatch.py` replaces the mutable flag with a `static const bool`
initialized once from `K11_FORCE_AVX2`/CPU support. After the fix both force
modes pass: `PASS 210 plans 400 products 10 shared owner releases force=0/1`.

Run 50137272571 (integrated): TSan, and ASan+UBSan+LSan (`detect_leaks=1`)
both pass for `force=0` and `force=1`; same 210 plans / 400 products / 10
shared-owner releases. This covers concurrent independent plan creation/
destruction and shared-plan controlled release that the previous prewarmed-plan
checks missed. G7 remains **partial**: broader lifecycle/ABI coverage and
remaining race surfaces are not exhausted.

## 4. Limits

Focused 14-scenario matrix (4,096/16,384 × seven caps, 4 workers); no
1M/131k/262k, no SEAL/OpenFHE/IBM, no full AVX2 matrix, no independent Xeon
8573C stability (pass in one run, fail in two). G6 remains pending; G6g (>4
workers) is a separate scalability extension; R4A is PASS 14/14 but R4B/NT08
and fused-route implementation correspondence are pending; G9 pending; release
not guaranteed; `v1.1.0` intact.
