# NEG-IFMA / FUS — consolidated verdict (2026-12-19)

**Scope:** p50 = 1125899831345153, IFMA52 (8×52 lanes), no change to
`v1.1.0`, `main` or historical engines; nothing promoted to `default32`/selector.

## Verified conclusions

1. **IFMA-01:** p50 IFMA microkernel is 3.3–4.1× faster than scalar Shoup
   (Xeon6975P-C 4.07×, EPYC9V45 3.63×, i3 3.27×); p30 IFMA is 1.2–2.2× slower
   than vector16 16×32 → **GO p50, NO-GO p30**. 0 mismatches; p50 prime/roots
   verified.
2. **IFMA-02/03:** p50 primitives + batched NTT/INTT/twist/product verified
   against big-int (N=16..128) and scalar NTT (N=4096..1M), **0 mismatches**.
3. **FUS-16 raw (equal p50, same inputs, HEXL 1.2.6):** PRDU C/F is **slower
   than HEXL on every tested host**:
   - Xeon 6975P-C GCC13.3: 262k C/F +50.96/+50.54%; 1M +61.76/+60.05%.
   - Xeon 8573C GCC13.3: 262k +39.03/+37.02%; 1M +55.40/+53.32%.
   - Xeon 6973P-C GCC13.3: +65.6/+66.2% at 262k; +61.5/+60.4% at 1M.
   - EPYC 9V45 GCC11.4: +26.8/+23.8% at 262k; +17.2/+17.0% at 1M.
   - local i3 GCC15.2: +40.5/+32.1%; +134.9/+132.1%. All oracle PASS.
4. **Where the gap is:** phase profile on Xeon8573C/6975P-C: **forward and
   inverse dominate** (1M forward +61.8/+64.7%, inverse +74.0/+75.0%);
   **pointwise is at parity** (0.668 vs 0.663 ms; 0.604 vs 0.608 ms).
   Normalization/fusion/pointwise cannot close the gap. F's inverse_compact is
   slightly faster than C's inverse but still far from HEXL.
5. **Compilers do not close it:** GCC14.2 (8573C +37/+36% at262k, +53/+51% at1M;
   6975P-C worse), Clang18 (262k +31.6–43.2%, 1M +52.2–56.2%), generic vs
   native (<1% change; C/H +61.6–62.0%, F/H +58.9–60.4%).
6. **Memory/tight caps — conditional advantage:** plan RSS at1M C69.5 / F53.1
   / HEXL159.8 MiB; **at 160 MiB, F4 wins aggregate throughput on both Xeon
   targets** where HEXL admits only H1 (95.9 vs 75.6 ops/s on6975P-C; 98.8 vs
   85.8 on8573C); at 128 MiB host-dependent; at ≥192–224 MiB HEXL generally
   wins. FUS19 hard cgroup 160 MiB: F4/C3/F2/H1 pass, **H2 OOM-kill 3/3**.
   The PRDU advantage is **memory-admission/tight-cap conditional**, not
   universal.
7. **G2/Lean — partial, verified locally:** `lean/IFMA52ShoupCore.lean`
   (Lean4.34.1, no Mathlib) proves p50 52-bit Shoup bounds: table<B,
   q*p≤x*w<(q+2)p, r<2p, one-subtraction exact, r<2^51; axioms `propext`,
   `Quot.sound`; no sorry; log `lean/ifma52-core-lean.log`. **Covers integer
   Shoup only.** FUS FP64 pointwise (`FUS-PROOF-01` hand proof), R4B/ISA,
   NTT-level, K5/workspace/selector are NOT covered. Mathlib candidate
   `lean/IFMA52Shoup.lean` is unverified (public Actions billing-locked;
   local Mathlib unavailable).
8. **`neg_ifma04d/e` clarified:** 04d = vector forward + scalar inverse
   (intermediate scaffold); 04e = same forward + vectorized inverse, fixing
   large-N inverse/convolution (50-bit 1M conv 39.3 vs base55.3 ms; local
   87.5 vs121.7 ms). Not contradictory; neither has README; 51-bit rows
   violate 4q<2^52; 30-bit q≈2^30 is not p30=998244353.
9. **FUS-14 local i3 (2-CPU WSL):** fixed vs free coordinator C −10.40%, F
   −8.21% median; C/F median equivalence; C/C dispersion higher than EPYC.
   Does not resolve the EPYC indeterminate result; FUS-15 4/7 still needs ≥8
   logical CPUs.
10. **Optimization probes (local i3):** disabling `l=1,2,4` permute paths is
    much worse; `-fno-tree-vectorize` worse; `-funroll-loops` ~7–8% local only
    and does not close the gap. No engine change.

## Not closed / blockers

- **Raw forward/inverse optimization for Intel** not implemented; this is the
  primary remaining technical task. Compiler switches are insufficient.
- **G2 complete:** FUS FP64 proof or integer replacement; R4B C++/ISA;
  NTT-level; public Actions billing lock prevents CI; local Mathlib unavailable.
- **FUS-15 4/7** and full **FUS-14** multi-core replication: require ≥8
  logical CPUs/another host; unavailable on 4-vCPU runners/2-CPU local WSL.
- **G6** full matrix, **8573C stability** vector16c/tuned, **G7** broad
  lifecycle/ABI/race coverage, **R4B/NT08**, **G9** distribution remain
  pending. No stable/commercial claim; no G5/G6 promotion.

## Reproduce / artifacts

- `lean/IFMA52ShoupCore.lean` + `lean/ifma52-core-lean.log`.
- `fus16_profile/PROFILE.md` (phase data); `fus16_repro/` (Xeon runs and
  comparators); `fus16_clang/`, `fus16_gcc14/`; `fus18_19/FUS18_19_AUDIT.md`;
  `fus14_local/FUS14_LOCAL.md`; `FUS16_OPTIMIZATION_NOTES.md`;
  `FINAL_VERDICT.md`.
- Runs 50196756508, 50197844183, 50198108358, 50198142808,
  50295996005, 50297686933, 50201954819, 50202271826/50202280053.
- Port: `82d92a8`; Formal: `dd7c52b`; manifest validation PASS.
