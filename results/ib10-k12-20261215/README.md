# IB10 K12 — per-stage DIT/DIF profile (rooted K4 radix-2, native)

**Date:** 2026-12-15
**Run:** [49635107369](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/49635107369) — `completed/success`
**Commit:** `0c46326` (`ci/ib10-k12-profile`)
**Host:** AMD EPYC 9V74 80-Core Processor, 4 vCPU — **has AVX-512**
**Status:** `PASS_EXACTNESS`; 30 rows; 5 reps; frozen SHA-256 oracle verified per
run; `K4_MODE=2`, `K5_SHARED=0` (per-worker handle, radix-2 inverse).

## What is measured

`d_profile_stages` instruments each step of the rooted bridge:

- `-1` forward boundary (twist + first DIF stage), `-2` export;
- `-3` import, `-4` inverse boundary (last DIT stage + untwist);
- `-5` AVX-512 `block16` prefix (fuses h=1..8);
- `h > 0`: one stage with half-length `h` (radix-2 for inverse; radix-4 groups
  for forward where applicable).

## Stage profile (median µs per call)

### n = 4,096 (total forward 8.1 µs / inverse 8.7 µs)

| Forward | µs | Inverse | µs |
|---|---:|---|---:|
| boundary | 1.90 | import | 0.55 |
| block16 | **3.21** | block16 | **3.75** |
| stages h16/64/256 | 0.63 each | stages h16..h1024 | 0.38–0.42 each |
| export | 0.63 | inverse boundary | 1.68 |

### n = 131,072 (total forward 348.9 µs / inverse 375.2 µs)

| Forward | µs | Inverse | µs |
|---|---:|---|---:|
| boundary | 67.8 | import | 20.3 |
| block16 | **100.0** | block16 | **117.8** |
| stages h16/64/256 | 19.4–19.5 each | stages h16..h8192 | 12.1–16.2 each |
| stages h1024/4096/16384 | 33.0–34.0 each | stages h16384/32768 | 17.5 / 21.1 |
| export | 19.5 | inverse boundary | 63.9 |

### n = 1,048,576 (total forward 3,734 µs / inverse 3,790 µs)

| Forward | µs | Inverse | µs |
|---|---:|---|---:|
| boundary | 887.7 | import | 290.5 |
| block16 | **816.5** | block16 | **969.5** |
| stages h16/64/256 | 155.8–164.1 each | stages h16..h1024 | 100.1–114.6 each |
| stages h1024..65536 | 269.8–284.7 each | stages h2048..h65536 | 116.5–149.5 each |
| last stage h524288 | 198.1 | last stages h131072/262144 | 147.3 / 161.1 |
| export | 253.1 | inverse boundary | 677.5 |

## What the profile says

1. **`block16` is the single largest piece** at small sizes (40–43% at 4096,
   30–31% at 131k, 22–26% at 1M). The inverse gap vs HEXL is therefore not an
   "extra untwist pass": the inverse boundary (678 µs at 1M) is actually
   **cheaper** than the forward boundary (888 µs), and forward is faster than
   HEXL at 131k/1M. The remaining inverse cost is in the DIT stages and block16.
2. **K11's `k11_noblock16` was never tested on AVX-512** (its host was an AVX2-only
   EPYC 7763, where block16 is not used). K12 gives the motivation to test it on
   AVX-512; per-stage times show what it would have to beat (3.7 µs at 4096,
   118 µs at 131k, 969 µs at 1M).
3. At 4096, stages (2.3–3.2 µs) plus block16 (3.2–3.7 µs) plus boundaries
   (1.7–1.9 µs) account for ~90% of the call; small-size optimization must
   target block16/boundaries, not just export canonicalisation (K9) or the input
   check (K11).
4. At 1M, forward radix-4 stages cost ~270–285 µs each and the inverse radix-2
   stages ~100–161 µs each; a different schedule or block16 replacement is the
   next experiment, not removing safety checks.

## Next

- Run K11 (`k11_noblock16`) on an AVX-512 host to see if per-stage h=1..8 beats
  `block16`; if not, implement a faster fused small-stage prefix or a direct
  negacyclic inverse.
- Use this profile as the baseline for any inverse kernel change: exactness
  against the frozen oracle, paired A/B on the same host, stage-level deltas.
