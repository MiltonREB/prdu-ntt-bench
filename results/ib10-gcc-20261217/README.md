# G6f compiler study on Xeon 8573C — GCC 11/13/15, base vs tuned (audit)

**Date:** 2026-12-17
**Runs:** [50145139850](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/50145139850) (first), [50145731587](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/50145731587) (second), branch `ci/ib10-g6f-default-20261217` (`4c766e8`).
**Scope:** diagnostic only; **not G5/G6**; counted separately from the 36,708 G6f trials.

## Raw evidence and scope

Both artifacts contain `raw.jsonl` (768 rows each, 1,536 total), `tools.txt`,
`cpu.txt`, `checksums.txt`. All 1,536 rows are `PASS_EXACTNESS`; Xeon Platinum
8573C, 4 threads, 4,096 and 16,384 coefficients, 6 operand tags
(`calibration`, `fresh0..3`, `holdout`) × 8 blocks; 6 PRDU configurations
(`{11,13,15}-{base,tune}`) + 2 HEXL controls (`hexl`, `hexl_shared`).

Toolchains on Xeon 8573C: **g++ 11.5.0, 13.5.0, 15.3.0** (tools.txt; minor
versions differ from the earlier 11.4/13.3/15.2 runs). This is a matched study
with the same operands inside each comparison and alternating/balanced order,
but it uses two historical operand sets and is not a fresh-seed G5 validation.

## 4,096 loss vs best HEXL

Independent aggregation from raw: per tag, aggregate rate = total samples /
total `verified_wall_ns`; loss vs the better HEXL control at that tag; mean /
median over the six tags. Values below are **my audit**, not a copy of the
narrative table (aggregation details differ slightly; ranking is consistent).

| Config | First mean / median | Second mean / median |
|---|---:|---:|
| GCC 11 base | 4.44% / 4.03% | 4.50% / 4.46% |
| GCC 11 tune | 4.39% / 4.21% | 4.89% / 4.75% |
| GCC 13 base | 3.78% / 3.47% | 4.04% / 3.87% |
| **GCC 13 tune** | **2.24% / 2.08%** | **3.35% / 3.20%** |
| GCC 15 base | 3.41% / 3.20% | 3.41% / 3.39% |
| GCC 15 tune | 3.11% / 2.89% | **3.33% / 3.19%** |

- **First run:** GCC 13 tuned is the clear best at 4,096.
- **Second run:** GCC 13 tuned and GCC 15 tuned are a **statistical tie**
  (3.35% vs 3.33% mean; 3.20% vs 3.19% median; difference <0.02 pp), so the
  claim “GCC 13 tuned is best in both runs” is too strong; it is best in run 1
  and tied-best in run 2. Both are better than the base builds.
- This also refines the earlier compiler observation: the earlier Xeon PASS used
  g++15.2 and the FAILs g++13.3/11.4, but in this matched study the **tuning
  flags**, not just the GCC version, are associated with the gain. Host/CPU and
  codegen remain confounded and need a fresh-seed validation.

## GCC 13 tuned vs GCC 13 base

| Run | Size | Calc reduction | Products/s | Lot wins (tag medians) | Block wins |
|---|---:|---:|---:|---:|---:|
| first | 4,096 | 3.23% | +1.03% | 5/6 | 32/48 |
| first | 16,384 | 2.65% | +0.54% | 6/6 | 30/48 |
| second | 4,096 | 2.46% | +0.79% | 5/6 | 27/48 |
| second | 16,384 | 2.36% | +0.40% | 6/6 | 30/48 |

The narrative reports 3.04%/2.10% calc and 1.36%/0.40% products, with 5/6 lot
wins at both sizes and 20/24 wins; my tag-median aggregation gives 22/24
(5/6 at 4,096 and 6/6 at 16,384 in both runs). The exact counts depend on how
ties/aggregation are treated, but the direction — **tuned GCC 13 improves the
small 4,096 path consistently** — is verified. Block-level wins are only
27–32/48, so the effect is modest and noisy per block.

## Calculation vs full verified time

First run, 4,096, tag-median: GCC 13 tuned calc **59.02 µs** vs HEXL shared
49.19 µs (HEXL ≈16.7% less calc) and HEXL 48.39 µs (≈18.0% less); verified
products/s **13,508** vs HEXL shared 13,743 / HEXL 13,794 (≈1.7–2.1%). The
narrative values (59.56 vs 49.09 µs; 13,510 vs 13,793; 17.6% and 2.05%) are
consistent. Most of the remaining gap is in the calculation path, while the
verified-time gap is partly masked by verification overhead — hence the two
independent optimization fronts.

## Limits

Diagnostic only: two historical operand sets, 4,096/16,384, 4 workers, one
Xeon 8573C model, GCC minor versions 11.5/13.5/15.3, no SEAL/OpenFHE/IBM, not
fresh seeds, not G5/G6. No algorithm change was made in this round; the next
step is to validate the chosen compiler/tuning with fresh seeds and the full
matrix, then optimize the 4,096 calculation path. `main`, `v1.1.0` and the
historical engines remain untouched.
