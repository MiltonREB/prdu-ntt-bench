# Addendum — clarification of neg_ifma04d/e and local FUS-16 reproduction

**Date:** 2026-12-17
**Packages:** `neg_ifma04.zip`, `neg_ifma04d.zip`, `neg_ifma04e.zip`,
`FUS-16-Piloto-HEXL-Igual-Modulo.zip` (hashes in `zips.sha256`).
**New evidence here:** source diff, local reruns on i3-1005G1/WSL2/g++15.2
with HEXL 1.2.6 built from source, oracle PASS. Local host is shared and not a
replacement for the EPYC 9V74 campaign; it is a second-host sanity check.

## 1. neg_ifma04d/e are not contradictory: they are two stages of "Direct"

Diff of `ntt.cpp` (the three files share the same `Plan`/`vec` arithmetic):

- `neg_ifma04` = **Fused** variant: fuses twist + first DIT butterfly and reads
  bit-reversed pairs. Only **forward** is timed; roundtrip and convolution at
  N=64 are checked. Result: 1.30–1.92× faster at N=64–16k, but **0.42–0.96×**
  at 262k–1M → fusion is a large-N regression.
- `neg_ifma04d` = **Direct** variant: direct twiddle tables and vector forward,
  but **scalar inverse** (`inverse()` uses scalar `%`/mul). Forward improves at
  large N; inverse and convolution are much slower (50-bit, N=1M:
  base inverse 17.71 ms vs direct 80.51 ms; base conv 56.20 vs direct 108.25 ms).
- `neg_ifma04e` = **Direct** variant with **vectorized inverse** added. Forward
  is the same as 04d; inverse/convolution recover and become faster (50-bit,
  N=1M: base inverse 17.21 vs direct 8.74 ms; base conv 55.35 vs direct
  39.26 ms).

Therefore `04d` is an intermediate scaffold (vector forward + scalar inverse)
and `04e` is the completed direct variant; the apparent contradiction in
inverse/convolution is the scalar-vs-vector inverse difference. **Neither 04d
nor 04e has a README**, and `04d` has no `compiler.txt`/`cpu.txt`; the 51-bit
rows (q=2251799813684737) still violate `4q<2^52` and must not be used for
50-bit bounds.

**Local rerun** (i3-1005G1, g++15.2, `-O3 -mavx512f -mavx512ifma
-fno-tree-vectorize`), `local_repro/neg_ifma04d_local.csv` and
`neg_ifma04e_local.csv`:
- 50-bit, N=1M: 04d direct inverse 117.41 ms and conv 170.02 ms vs base
  38.92/122.86 ms; 04e direct inverse 26.17 ms and conv 87.47 ms vs base
  39.70/121.68 ms.
- This reproduces the direction: **vectorizing the inverse is what fixes
  `04d`'s large-N inverse/convolution regression**; `04e` is the meaningful
  direct variant. Local absolute times differ from EPYC, as expected.
- Recommendation: treat `04e` as "direct + vector inverse", not a new
  unexplained variant; ask for README/protocol (or write one) before citing at
  scale. `neg_ifma04` fused remains a large-N regression.

## 2. FUS-16 local reproduction on Ice Lake (Intel i3-1005G1, WSL2)

Built **Intel HEXL 1.2.6** from source (CMake 4.2.3 needed
`-DCMAKE_POLICY_VERSION_MINIMUM=3.5`), compiled the unmodified FUS-16
`compare.cpp` with g++15.2 `-O3 -march=native -fno-fast-math
-ffp-contract=off`, single worker, one replicate per size (24 measured batches
per route, 6 warmups). `oracle,262144,PASS` and `oracle,1048576,PASS`.
Median total / kernel latency (ms):

| N | C total | F total | HEXL total | C vs HEXL | F vs HEXL |
|---:|---:|---:|---:|---:|---:|
| 262144 | 5.956 / 5.319 | 5.601 / 4.976 | 4.240 / 3.637 | **+40.5%** | **+32.1%** |
| 1048576 | 58.872 / 56.826 | 58.173 / 55.671 | 25.059 / 22.863 | **+134.9%** | **+132.1%** |

- On this **Intel Ice Lake** host the direction is the same as the EPYC 9V74
  FUS-16 campaign: **PRDU C/F is slower than HEXL at equal p50**, and the gap
  is larger; oracle checks pass. This is one local replicate on a shared
  2-core/4-thread WSL host (not a controlled Xeon campaign), so only the
  direction is transferable; absolute percentages are not.
- Files: `local_repro/fus16_local_262k.csv`, `fus16_local_1m.csv`, `.err`
  (oracle PASS). The EPYC FUS-16 summary remains the controlled result; local
  data strengthens that the gap is not an EPYC-only artifact and adds a second
  Intel data point (not Xeon 6975P-C/8573C).

## 2b. GitHub Intel replications (Xeon 6973P-C, Xeon 8573C) and EPYC compiler control

The added workflow `.github/workflows/ib10-fus16-hexl.yml` built HEXL 1.2.6 on
the runner and ran the unmodified FUS-16 comparator on Intel and EPYC hosts,
4 logical CPUs, one worker, one replicate per size. Every listed run has
`oracle,262144,PASS` and `oracle,1048576,PASS`; all C/F/H coefficient outputs
matched inside `compare`. Median total latency in ms (24 measured batches per
route; gap is total latency vs that run's own HEXL):

| Host / compiler (run) | N | C total | F total | HEXL total | C vs HEXL | F vs HEXL |
|---|---:|---:|---:|---:|---:|---:|
| Xeon 6973P-C / GCC11.4 (50196756508) | 262144 | 4.724 | 4.612 | 3.607 | +30.97% | +27.86% |
| | 1048576 | 24.518 | 24.525 | 17.490 | +40.18% | +40.22% |
| **Xeon 8573C / GCC13.3 (50197844183)** | 262144 | 4.503 | 4.438 | 3.239 | **+39.03%** | **+37.02%** |
| | 1048576 | 26.273 | 25.921 | 16.907 | **+55.40%** | **+53.32%** |
| **Xeon 6975P-C / GCC13.3 (50198108358)** | 262144 | 3.913 | 3.901 | 2.592 | **+50.96%** | **+50.54%** |
| | 1048576 | 22.142 | 21.908 | 13.688 | **+61.76%** | **+60.05%** |
| Xeon 6973P-C / GCC13.3 (50198142808) | 262144 | 4.268 | 4.284 | 2.577 | +65.62% | +66.24% |
| | 1048576 | 22.165 | 22.005 | 13.722 | +61.53% | +60.36% |
| EPYC 9V45 / GCC11.4 (50198108358) | 262144 | 2.157 | 2.105 | 1.701 | +26.81% | +23.75% |
| | 1048576 | 9.382 | 9.367 | 8.003 | +17.23% | +17.04% |
| EPYC 9V74 / GCC11.4 (50197835765) | 262144 | 3.173 | 3.193 | 2.474 | +28.25% | +29.06% |
| | 1048576 | 14.019 | 14.113 | 12.478 | +12.35% | +13.10% |
| EPYC 9V74 / GCC13.3 (50197835765) | 262144 | 3.030 | 3.038 | 2.576 | +17.62% | +17.93% |
| | 1048576 | 13.992 | 13.653 | 12.375 | +13.07% | +10.33% |
| EPYC 9V74 / GCC13.3 (50196942256) | 262144 | 3.063 | 3.059 | 2.863 | +6.98% | +6.85% |
| | 1048576 | 14.438 | 14.220 | 12.998 | +11.08% | +9.40% |

- **Intel replication confirms the FUS-16 direction on all three tested Intel
  Xeons (6975P-C, 8573C, 6973P-C), and the target Xeons are worse than EPYC:**
  on Xeon 6975P-C GCC13.3 PRDU is +50.5–51.0% slower at 262k and +60.1–61.8%
  slower at 1M; on 8573C +37–39% / +53–55%; on 6973P-C +65.6–66.2% / +60.4–
  61.5%. It is not an AMD-only artifact; target Xeon 6975P-C/8573C do not
  rescue the gap.
- **Compiler/host sensitivity is large:** on EPYC 9V74 the same GCC13.3 gives
  +7.0–17.6% at 262k and +9.4–13.1% at 1M (two EPYC runs); GCC11.4 gives
  +28.3–29.1% at 262k; the original FUS-16 package (GCC14.2) gives
  +16.6–17.6% at 262k. The gap on Intel Xeon is larger than on EPYC, but the
  exact percentage is host/compiler/run dependent. One runner per cell, one
  replicate, one worker, no caps/RSS.
- Scope: Xeon 6973P-C, Xeon 8573C, Xeon 6975P-C, EPYC 9V74, EPYC 9V45; all
  target Xeons now have at least one FUS-16 run. Evidence:
  `fus16_repro/xeon6973P-C/`, `xeon6973P-C-gcc13/`, `xeon8573C-gcc13/`,
  `xeon6975P-C-gcc13/`, `EPYC9V74-gcc11/`, `EPYC9V74-gcc13/`,
  `EPYC9V45-gcc11/`; runs 50196756508, 50197844183, 50197835765, 50196942256,
  50198108358, 50198142808. The ubuntu-24.04 leg of 50196756508 was EPYC 7763
  without AVX512IFMA (`N/A_ISA`).

## 3. What remains after this addendum

### Phase profile (new, `fus16_profile/PROFILE.md`)

The phase profiler on Xeon 8573C / 6975P-C / EPYC 9V45 shows the gap is
**forward + inverse**, not pointwise:

| Host / 1M | Forward C vs H | Pointwise C vs H | Inverse C vs H |
|---|---:|---:|---:|
| Xeon 8573C | 16.264 vs 10.053 ms (+61.8%) | 0.668 vs 0.663 ms (+0.8%) | 8.012 vs 4.605 ms (+74.0%) |
| Xeon 6975P-C | 14.204 vs 8.622 ms (+64.7%) | 0.604 vs 0.608 ms (−0.7%) | 6.837 vs 3.907 ms (+75.0%) |
| EPYC 9V45 | 5.803 vs 5.014 ms (+15.7%) | 0.294 vs 0.238 ms (+23.5%) | 2.527 vs 1.971 ms (+28.2%) |

Pointwise is at parity; normalization/fusion cannot close the gap. The next
modification must target the forward/inverse butterfly path (Intel stage
layout/permutation/carry/codegen), not pointwise. `F`'s `inverse_compact` is
slightly faster than C (8573C 7.737 vs 8.012 ms at 1M) but still far from HEXL.

### Compiler sensitivity: GCC14.2 vs GCC13.3 on the target Xeons

Run 50199265461 built both HEXL and FUS-16 with GCC14.2 on the target Xeons
(one replicate, one worker, oracle PASS). Median total latency (ms):

| Host / compiler | N | C | F | HEXL | C vs HEXL | F vs HEXL |
|---|---:|---:|---:|---:|---:|---:|
| Xeon 8573C / GCC13.3 | 262144 | 4.503 | 4.438 | 3.239 | +39.0% | +37.0% |
| Xeon 8573C / GCC14.2 | 262144 | 4.441 | 4.389 | 3.237 | +37.2% | +35.6% |
| Xeon 8573C / GCC13.3 | 1048576 | 26.273 | 25.921 | 16.907 | +55.4% | +53.3% |
| Xeon 8573C / GCC14.2 | 1048576 | 26.141 | 25.807 | 17.080 | +53.0% | +51.1% |
| Xeon 6975P-C / GCC13.3 | 262144 | 3.913 | 3.901 | 2.592 | +51.0% | +50.5% |
| Xeon 6975P-C / GCC14.2 | 262144 | 4.028 | 4.047 | 2.582 | +56.0% | +56.7% |
| Xeon 6975P-C / GCC13.3 | 1048576 | 22.142 | 21.908 | 13.688 | +61.8% | +60.1% |
| Xeon 6975P-C / GCC14.2 | 1048576 | 21.707 | 21.672 | 12.696 | +71.0% | +70.7% |

**Compiler-only change is not a solution:** GCC14 helps 8573C only marginally
(~1–2 pp) and makes the 6975P-C gap worse. The remaining gap is a kernel
implementation issue (forward/inverse butterflies), not the compiler or
pointwise. Evidence: `fus16_gcc14/xeon8573C-gcc14/`, `xeon6975P-C-gcc14/`.

### Clang 18 sensitivity

Clang 18.1.3 (with HEXL built by Clang) on Xeon 6975P-C, three runs
(runs 50202271826, 50202280053; oracle PASS):

| Xeon 6975P-C / Clang18 | 262k C/F vs HEXL | 1M C/F vs HEXL |
|---|---:|---:|
| run a | 3.617/3.627 vs 2.749 ms → +31.6/+31.9% | 22.143/22.077 vs 14.379 ms → +54.0/+53.5% |
| run b | 3.949/3.947 vs 2.757 ms → +43.2/+43.2% | 22.182/21.997 vs 14.455 ms → +53.5/+52.2% |
| run c | 3.616/3.615 vs 2.650 ms → +36.5/+36.4% | 21.740/21.544 vs 13.916 ms → +56.2/+54.8% |

Clang improves the 262k gap versus GCC13 (+51% → ~+32–43%) but **does not
close it**; 1M remains +52–56%. EPYC 9V45 Clang: 262k +27.6/+21.4%, 1M
+24.8/+23.8%. Compiler choice helps modestly; forward/inverse implementation
remains the blocker. Evidence: `fus16_clang/xeon6975P-C-clang18/`,
`EPYC9V45-clang18/`.

## 3b. What remains after this addendum

- **Close the FUS-16 gap**: still P0. This addendum confirms it is real on a
  second host and larger locally; no optimization is claimed here.
- **Xeon FUS-16**: 6975P-C, 8573C and 6973P-C now measured; all show PRDU
  slower than HEXL. Still need caps, multi-replicate controlled campaign, and
  optimization/phase profiling; not just more hosts.
- `neg_ifma04e` direct variant and `neg_ifma04` fused variant need a short
  README/protocol; `neg_ifma04d` is an intermediate scaffold.
- G2 Lean, FUS-15 4/7, FUS-14, G6/G7/R4B/NT08/G9 remain as previously listed.
