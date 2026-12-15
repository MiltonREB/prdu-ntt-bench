# IB10 K9 — redundant export reductions (native ablation)

**Date:** 2026-12-15
**Run:** [49621487018](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/49621487018) — `completed/success`
**Commit:** `5bac435` (`ci/ib10-k9-redundant`)
**Host:** AMD EPYC 9V45 96-Core Processor, 4 vCPU
**Status:** `PASS_EXACTNESS`; 30 rows; native frozen-oracle benchmark.

## Hypothesis and arms

The rooted boundary currently canonicalises every exported spectrum word four
times: `x = canon(canon(canon(canon(x))))`. K9 tests whether fewer reductions
are safe and faster:

| Arm | Export reductions | Other code |
|---|---|---|
| `k5_shared_radix2` | 4 (`canon` ×4) | K4 radix-2 + K5 shared tables |
| `k9_export1` | 1 (`canon` ×1) | same |
| `k9_nocanon` | 0 | same |
| `hexl` / `hexl_shared` | n/a | Intel HEXL per-worker / shared |

Every timed call is checked against the same frozen SHA-256 oracle used by K8.

## Results (product median; native C++)

| n | T | baseline (4 canon) | `k9_export1` | `k9_nocanon` | HEXL |
|---:|---:|---:|---:|---:|---:|
| 4,096 | 1 | 17.33 µs | **16.77 µs (−3.2%)** | 16.98 µs (−2.0%) | 11.47 µs |
| 4,096 | 4 | 23.07 µs | **22.77 µs (−1.3%)** | 25.69 µs (+11.4%) | 20.85 µs |
| 131,072 | 1 | 631.1 µs | **617.4 µs (−2.2%)** | 643.6 µs (+2.0%) | 497.3 µs |
| 131,072 | 4 | **903.1 µs** | 1,139.7 µs (+26.2%) | 1,322.4 µs (+46.4%) | 1,155.0 µs |
| 1,048,576 | 1 | **7,214 µs** | 7,491 µs (+3.8%) | 7,527 µs (+4.3%) | 7,877 µs |
| 1,048,576 | 4 | 12,512 µs | 13,821 µs (+10.5%) | **11,896 µs (−4.9%)** | 13,397 µs |

## Conclusion (inconclusive; not adopted)

- **Exactness:** both one-canon and no-canon outputs matched the frozen oracle on
  every timed call at all sizes/cases, so the extra three `canon` calls are not
  required for correctness on these inputs. That is a useful finding for the
  word-model/optimization review.
- **Performance:** the timing signal is inconsistent (small gains at 4096/131k
  T=1, large regressions at 131k/T=4 and 1M/T=4 for the reduced arms; RSS of the
  reduced arms at 1M/T=4 was 299 MiB vs 238 MiB for the baseline, which points
  at run/allocator noise rather than a clean kernel effect). K9 does **not**
  justify changing the production export path.
- A paired, repeated A/B on one host is required before promoting any reduction;
  single-shot per-arm runs are too noisy at the few-percent level.

## Scope

- Native C++ benchmark (`k8_native --arms ...`), frozen oracle cases 0/1/2,
  CPU affinity, post-barrier timing, separate exec per configuration.
- No formal model change was made; `NTTNegacyclicMachine` still models the
  boundary operations as before.
