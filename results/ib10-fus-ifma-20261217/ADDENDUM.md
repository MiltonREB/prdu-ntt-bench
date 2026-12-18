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

## 2b. GitHub Intel Xeon 6973P-C replication (run 50196756508)

The added workflow `.github/workflows/ib10-fus16-hexl.yml` built HEXL 1.2.6 on
the runner and ran the unmodified FUS-16 comparator on **Intel Xeon 6973P-C,
GCC 11.4.0**, 4 logical CPUs, one worker, one replicate per size. Both oracle
lines are PASS; all C/F/H coefficient outputs matched inside `compare`.
Median total / kernel latency (ms, 24 measured batches per route):

| N | C total | F total | HEXL total | C vs HEXL | F vs HEXL |
|---:|---:|---:|---:|---:|---:|
| 262144 | 4.724 / 4.438 | 4.612 / 4.328 | 3.607 / 3.324 | **+30.97%** | **+27.86%** |
| 1048576 | 24.518 / 22.746 | 24.525 / 22.781 | 17.490 / 15.679 | **+40.18%** | **+40.22%** |

- **Intel replication confirms the FUS-16 direction:** PRDU C/F is slower than
  HEXL 1.2.6 at equal p50 on Xeon 6973P-C too, and the gap is larger than on
  the EPYC 9V74 campaign. It is not an AMD-only artifact.
- Scope: one Xeon 6973P-C runner, GCC 11.4, one replicate, single worker, no
  caps/RSS, non-Xeon 6975P-C/8573C. This is a replication of direction, not a
  full G4 matrix.
- Evidence: `fus16_repro/xeon6973P-C/` (csv, oracle `.err`, host/flags/compiler,
  build/cmake logs); run 50196756508. The ubuntu-24.04 leg was EPYC 7763
  without AVX512IFMA and reported `N/A_ISA`.

## 3. What remains after this addendum

- **Close the FUS-16 gap**: still P0. This addendum confirms it is real on a
  second host and larger locally; no optimization is claimed here.
- **Xeon 6975P-C / 8573C FUS-16**: still not measured; Xeon 6973P-C (run
  50196756508) already confirms the gap on Intel; need broader Intel campaign
  and caps.
- `neg_ifma04e` direct variant and `neg_ifma04` fused variant need a short
  README/protocol; `neg_ifma04d` is an intermediate scaffold.
- G2 Lean, FUS-15 4/7, FUS-14, G6/G7/R4B/NT08/G9 remain as previously listed.
