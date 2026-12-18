# Audit of supplied NEG-IFMA 01–04e and FUS-01..16 packages

**Date:** 2026-12-17
**Input:** 38 ZIPs in `C:\Users\milto\Downloads\discret\licitacion\`
(`neg_ifma01..04e`, `fus01..09d`, `fus_audit01..03b`, `fus_proof01..04`,
`FUS-OPT-01`, `FUS-10..16`).
**Custody:** all **278 files** referenced by the 38 `SHA256SUMS` manifests match
their recorded SHA-256; the 38 ZIP hashes are in `zips.sha256`. No package was
rejected for corruption.
**Nature of this audit:** recomputation of headline summaries and consistency
checks against the supplied raw CSVs/READMEs; not a rerun on new hosts.

## 1. NEG-IFMA 01–04e (independent EPYC 9V74 / GCC 14.2 prototypes)

These are **isolated prototypes on EPYC 9V74, GCC 14.2**, with moduli chosen per
experiment; `neg_ifma01/02` state that their moduli need not be prime. They are
not PRDU's `p=998244353` (30-bit) and have no default32/vector16, HEXL, Intel or
independent-host comparisons. They do not replace our `ifma01.cpp`/`ifma02_ntt.cpp`
results; they are parallel diagnostics.

| Package | What was timed | Headline | Main caveats |
|---|---|---|---|
| `neg_ifma01` | fixed-multiplier Shoup pilot, 30/40/48/50/51 bits | 3.81–6.38× vs scalar (e.g. 30-bit: 5.86–6.16× up to 262k, 4.36× at 1M) | arithmetic-only; no NTT/HEXL/API32; 21 trials; one host |
| `neg_ifma02` | canonical radix-2 butterfly, variable twiddles | 30-bit: 6.21/5.39/3.48/1.71× at 1k/16k/262k/1M; 50-bit: 6.21/2.92/3.10/2.37× | butterfly only; no NTT/HEXL/API32; one host |
| `neg_ifma03` | forward negacyclic NTT (twist+bit reversal included; inverse checked but not timed) | 1.12–2.06× vs scalar across 30/48/50/51 bits | no convolution benchmark; scalar Shoup with vectorization disabled; one host |
| `neg_ifma04` | fused prototype (forward/inverse/convolution) | 1.30–1.92× at N=64/1k/16k, but **0.42–0.96× at 262k/1M** (regression) | extra workspace/precompute excluded; RSS not measured; convolution checked only at N=64; one host |
| `neg_ifma04d` | direct forward + **scalar inverse** | direct forward faster at large N, but direct inverse/convolution much slower (e.g. 50-bit N=1M conv 108.2 vs 56.2 ms) | **no README**, no compiler/cpu files; intermediate scaffold; see `ADDENDUM.md` |
| `neg_ifma04e` | direct forward + **vectorized inverse** | inverse/convolution much faster (50-bit N=1M conv 39.3 vs 55.3 ms); completes 04d; forward same as 04d | **no README**; one host; see `ADDENDUM.md` (diff + local rerun) |

Audit notes:
- `neg_ifma04` confirms the **large-N regression** risk: a fused candidate that
  wins at 64–16k loses at 262k–1M. This is consistent with our IFMA-03 finding
  that the advantage shrinks under memory working-set pressure.
- `neg_ifma04`/`04d`/`04e` use different q per N (e.g. 30-bit q from
  1073741441 down to 1012924417); the **51-bit** q=2251799813684737 violates
  `4q<2^52`. The 51-bit rows must not be used as evidence for the 50-bit bound.
- `04d` and `04e` disagree in the same "direct" direction and lack READMEs;
  **do not integrate until the variant is identified and rerun.**
- The 30-bit rows use q≈2^30, not p30=998244353. They do **not** contradict our
  IFMA-01 result that IFMA52 is 1.2–2.2× slower than vector16 16×32 for PRDU's
  p30; they compare only against scalar.

## 2. FUS line (p50 = 1125899831345153, EPYC 9V74, GCC 14.2)

The FUS packages form a coherent optimization line on the **same p50 prime** as
our IFMA route. Early `fus01..09d`, `fus_proof01..04`, `fus_audit01..03b` are
prototype/proof history; `FUS-OPT-01` and `FUS-10..16` contain the main
engineering and comparison campaigns. All arithmetic checks reported by those
packages pass; `fus_proof04` is an independent scalar cyclic NTT with a
different primitive root and `uint128` remainder (16 cases); `fus_audit03b`
reports 1,020 timed rows / 960 timed coefficients groups. No Lean proof exists
for this line; `fus_proof01` is a hand proof for the FP64 pointwise quotient.

### Headline results

- **FUS-OPT-01:** incremental root construction is **1.43×–13.41×** faster than
  baseline construction (N=64→1M; e.g. 13.41× at 1M); all 16 exactness cases
  PASS. Construction only, not convolution latency.
- **FUS-11D / FUS-12A (fusion):** with GCC 14.2 O3, mode 1/2 reduce paired
  median latency **−26.1%/−25.7%** (262144/4 workers), **−31.2%/−31.7%**
  (1M/1 worker) and **−12.6%/−13.1%** (1M/7 workers). O2 changes the 7-worker
  effect to only −2.8%/−4.6%. **Inlining matters:** marking forward/inverse
  noinline cuts most effects to ~1–3%; `pointwise_boundary` retains −14 to
  −19%; `all_boundaries` only ~−1.3 to −3.6% (with inverse_boundary at 1M/7
  an exception, −14.2%). This is a real but compiler/codegen-sensitive gain,
  not an isolated algorithmic constant.
- **FUS-11 (shared plan):** shared S vs per-worker R saves up to ~28.6% RSS at
  262k/8 and ~24.8% at 1M/4; initialization is much cheaper for S
  (2.7 ms vs 21.4 ms at 262k/8), but latency is not better and at 262k/8 S is
  ~5.3% slower; memory/latency trade-off.
- **FUS-13 (compact plan C vs F):** paired latency median −1.06% to +0.47%
  (not a speed win); RSS saving 4.00–4.01 MiB at 262k and 16.00–16.01 MiB at
  1M; F is a memory candidate, C the latency control. P95 mixed (7 workers
  −9.96% with CI including zero; 8 workers +3.48%).
- **FUS-15 (equivalence control C/C):** C/F median within ±2% for 1, 2, 8
  workers; **4 and 7 are "pending"** because the CI is not strictly inside
  ±2%; all P95 contrasts include zero; C/C control shows large variability.
  No selector change.
- **FUS-14 (affinity):** effect difference +2.51 pp, CI −4.70 to +13.22;
  affinity sensitivity indeterminate; historical P95 excess not reproduced;
  C/C dispersion ~15% P95 absolute change.
- **FUS-11C (cache blocks):** both blocked variants have higher median latency
  in all six configurations; only exploratory P95 suggestions; not adopted.
- **FUS-11B (scaling):** the 4→8 throughput drop was not reproduced; at 1M
  seven workers gave the highest throughput, P95 worsened; only 3 processes,
  order varied; no mechanism established.
- **FUS-16 (HEXL 1.2.6, same p50, same root, same inputs):**

| N | PRDU C total | PRDU F total | HEXL total | C/HEXL | F/HEXL |
|---:|---:|---:|---:|---:|---:|
| 262144 | 2.987 ms | 3.057 ms | 2.610 ms | **+16.59%** | **+17.62%** |
| 1048576 | 13.945 ms | 14.214 ms | 13.018 ms | **+7.03%** | **+8.86%** |

  All coefficient comparisons and oracle checks PASS; `dispatch-verified.txt`
  shows HEXL IFMA52 forward/inverse and AVX-512 Float pointwise. **PRDU is still
  slower than HEXL at equal modulus on this host**; one EPYC 9V74, one HEXL
  version, no RSS/caps. This is the key reality check:
  fusion improved PRDU substantially but did not yet produce an architectural
  advantage over HEXL.

  **Intel replications (runs 50196756508, 50197844183, 50198108358,
  50198142808):** Xeon 6973P-C, GCC 11.4: 262k C/F 4.724/4.612 ms vs HEXL
  3.607 ms (**+30.97/+27.86%**); 1M 24.518/24.525 vs 17.490 ms
  (**+40.18/+40.22%**). **Xeon 8573C, GCC 13.3:** 262k 4.503/4.438 vs
  3.239 ms (**+39.03/+37.02%**); 1M 26.273/25.921 vs 16.907 ms
  (**+55.40/+53.32%**). **Xeon 6975P-C, GCC 13.3:** 262k 3.913/3.901 vs
  2.592 ms (**+50.96/+50.54%**); 1M 22.142/21.908 vs 13.688 ms
  (**+61.76/+60.05%**). Oracle PASS in all. Same direction, larger gap on
  Intel; target 8573C/6975P-C are worse than EPYC. One replicate/worker, no
  caps. See `ADDENDUM.md` and `fus16_repro/`.

## 3. Cross-cutting limits

- Main campaign on AMD EPYC 9V74 (GCC 14.2); FUS-16 replicated on Intel Xeon
  6973P-C (GCC 11.4/13.3), Xeon 8573C (GCC 13.3), Xeon 6975P-C (GCC 13.3),
  EPYC 9V45 and a local Ice Lake smoke run; still no caps matrix, no
  SEAL/OpenFHE/IBM, no G5/G6, no selector promotion.
- FUS pointwise uses a **binary64 rounded reciprocal**; `FUS-PROOF-01` is a hand
  proof conditional on round-to-nearest/ties-to-even and no reassociation.
  Builds use `-fno-fast-math -ffp-contract=off`; this is not yet a Lean
  contract and is a portability risk compared with integer Shoup.
- FUS-16 shows PRDU slower than HEXL; no claim of "ventaja arquitectónica" at
  same modulus is supported yet.
- `neg_ifma04d/e` lack READMEs but **do not contradict**: 04d is scalar-inverse
  scaffold, 04e is the completed vector-inverse direct variant (see
  `ADDENDUM.md` for diff and local rerun).

## 4. What this changes in our route

1. **FUS line is the strongest p50 full-product evidence**; it supersedes our
   naive batch-8 prototype for performance comparison (same p50). Our
   `ifma01/ifma02_ntt` remain relevant for pure-integer Shoup arithmetic and
   exactness, but are not the fastest implementation.
2. **FUS-16 is a stop condition for advantage claims:** before promoting,
   close the +16.6%/+7.0% gap vs HEXL at equal p50 (profile phases, try FUS
   mode 1, check caps/Intel, and compare like-for-like pointwise). The Xeon
   6973P-C, 8573C and 6975P-C replications show the gap is larger on Intel
   (+28–66%), so this is the primary blocker. **Phase profile** (`fus16_profile/
   PROFILE.md`): pointwise is at parity; forward/inverse account for the gap
   (Xeon 6975P-C 1M forward +64.7%, inverse +75.0%; 8573C +61.8%/+74.0%);
   optimize butterflies/stage layout, not pointwise or normalization. **GCC14
   sensitivity** (`fus16_gcc14/`): GCC14.2 does not close the gap (8573C +37/
   +36% at 262k remains; 6975P-C worsens to +56/+71%); compiler-only is not a
   solution. **Clang18** (`fus16_clang/`): helps 6975P-C 262k (+32–43% vs
   GCC13 +51%) but 1M remains +52–56%; still not closed.
3. **G2 formal remains open:** FUS-PROOF-01 is not Lean; the FP64 quotient path
   needs formal bounds or replacement by integer Shoup.
4. **Before adopting FUS memory plans**, resolve FUS-15 4/7-worker equivalence
   and FUS-14 affinity/C-C variability; C/F latency differences are small.
5. **neg_ifma04d/e clarified in `ADDENDUM.md`**: 04d is vector-forward/scalar-
   inverse scaffold; 04e adds vector inverse and fixes large-N inverse/
   convolution. Keep 51-bit rows outside the `4q<2^52` region. Do not use
   30-bit q≈2^30 rows to claim p30 vector16 superiority.

## 5. Evidence copied here

`key_summaries/` contains the summary/effect CSVs and oracle/dispatch evidence
used above; `zips.sha256` lists the 38 input ZIP hashes. Full packages remain
in the supplied download directory; all their internal `SHA256SUMS` passed.
