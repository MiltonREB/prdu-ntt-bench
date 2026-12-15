# IB10 K11 — fast-path ablations (input check, inverse block16 prefix)

**Date:** 2026-12-15
**Run:** [49628360695](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/49628360695) — `completed/success`
**Commit:** `70a7d41` (`ci/ib10-k11-fastpath`)
**Host:** AMD EPYC 7763 64-Core Processor, 4 vCPU — **no AVX-512**
**Status:** `PASS_EXACTNESS`; 135 rows; paired native A/B, 9 pairs per n/op/case.

## Arms

| Arm | Change |
|---|---|
| `k5_shared_radix2` | baseline (K4 radix-2 + K5 shared tables) |
| `k11_nocheck` | skip input8 bounds check (caller guarantees inputs < P) |
| `k11_noblock16` | skip AVX-512 `block16` prefix in inverse DIT, start at h=1 |
| `k11_both` | both changes |
| `hexl` / `hexl_shared` | Intel HEXL per-worker / shared |

## Result (candidate vs baseline; positive = candidate faster)

| Pair | n | forward | inverse | product |
|---|---:|---:|---:|---:|
| `k11_noblock16` | 4,096 | −0.77% | +0.94% | −0.37% |
| | 131,072 | +0.44% | +0.98% | +0.38% |
| | 1,048,576 | −0.35% | +0.29% | −0.76% |
| `k11_nocheck` | 4,096 | +0.49% | −1.14% | +0.62% |
| | 131,072 | **−23.04%** | **−11.18%** | **−20.59%** |
| | 1,048,576 | **−22.73%** | **−17.95%** | **−19.74%** |
| `k11_both` | 4,096 | +0.71% | −0.07% | +0.15% |
| | 131,072 | +2.14% | +0.84% | +1.32% |
| | 1,048,576 | −0.99% | −0.04% | −0.45% |

- `k11_noblock16` is a **no-op on this host** (AVX-512 block16 is not used when
  the CPU lacks AVX-512); differences are ±1% noise. It still needs a test on an
  AVX-512 runner.
- `k11_nocheck` **regressed badly** at 131k/1M (−20% product; 0/27 wins).
  The direct work removed is tiny relative to 1M, so the effect is likely code
  layout/alignment or measurement interaction; in any case it is not a win and
  is not adopted. Keeping the input check is the safe choice.
- `k11_both` is within noise; no gain.

## PRDU vs HEXL on this AVX2-only host (repeat of K10)

`k5_shared_radix2` vs `hexl`: product +55.6% / +65.4% / +65.4% at 4096 / 131k /
1M (27/27 wins); forward +53.3% to +63.6%, inverse +62.4% to +72.0%. This
confirms K10: on AVX2-only hosts PRDU's AVX2 path dominates the pinned HEXL
fallback. On the AVX-512 host of K8 the comparison was much closer.

## Conclusion

No fast-path winner from K11; `k11_nocheck` is rejected, `k11_noblock16` remains
untested on AVX-512, `k11_both` is noise. The next meaningful optimization
target is still the inverse kernel itself (and, on AVX-512, a dedicated stage
profile of the DIT prefix), not removing safety checks.

## Rerun confirmation

A second run of the same commit, [49630253367](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/49630253367),
also landed on an AVX2-only AMD EPYC 7763 (no AVX-512). It reproduced the
conclusion: `k11_nocheck` regressed product by −14.5% (131k) and −21.6% (1M),
0/27 wins; `k11_noblock16` remained a no-op (±1%); `k11_both` was within noise;
PRDU beat HEXL by +54.8% / +65.6% / +66.2% product at 4096/131k/1M (27/27).
The regression of the reduced-check arm is therefore reproducible on this host,
not a one-off; the AVX-512 `block16` question still needs an AVX-512 runner.

## Third run on an AVX-512 host (closes the block16 question)

Run [49635630609](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/49635630609)
landed on an **AVX-512** AMD EPYC 9V45. The `block16` prefix is now measured:

| Pair | 4,096 product | 131k product | 1M product |
|---|---:|---:|---:|
| `k11_noblock16` vs baseline | **−13.06%** | **−8.41%** | **−7.15%** |
| `k11_nocheck` vs baseline | +2.25% | −1.96% | −0.14% |
| `k11_both` vs baseline | −10.48% | −7.26% | −4.09% |

Inverse is hit much harder by removing `block16`: −39.4% / −25.5% / −20.5% at
4096 / 131k / 1M (0/27 wins). Forward is ±1–2%. So **`block16` is essential on
AVX-512**; the K12 profile shows it is the largest single component, but a
per-stage replacement (h=1..8) is far slower. The right optimization is a
faster fused small-stage prefix or a direct inverse kernel, not removing it.

On this AVX-512 host, PRDU baseline vs HEXL: 4096 product −37.7% (HEXL faster),
131k product +4.46% (forward +24.7%, inverse −6.0%), 1M product +7.61%
(forward +16.4%, inverse −4.7%). This matches K8 and contrasts with the
AVX2-only hosts (K10/K11), where PRDU wins by 55–72%.
