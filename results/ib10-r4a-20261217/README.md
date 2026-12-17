# R4A Unified arithmetic verification — PASS 14/14 (public audit)

**Date:** 2026-12-17
**Run:** [49972737299](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/49972737299) — `completed/success`
**Branch/commit:** `ci/r4a-lean-20261217` (`be67afe9da513770af88f600aae9240e0c9ca34e`)
**Artifact:** `unified-r4a-lean-evidence` (`17079821376`)
**Toolchain:** Lean 4.34.1, Mathlib rev `d13f23b723b8a846827a245b89c10fc7d3f11612`

## Verified result

The public run succeeded and printed:

```
PASS_R4A_LEAN_AXIOM_AUDIT: 14 targets
```

The artifact's `lean.log` contains all 14 `#print axioms` outputs; every target
depends only on `propext`, `Quot.sound` (and `Classical.choice` where used), or
on no axioms. No `sorry`, `admit`, `native_decide` or `axiom` occurs in the
checked source. `sources.sha256` records the source and audit hashes; the
workflow pins the Lean/Mathlib versions and verifies the proof candidate hash
before the axiom audit.

| Family | Targets |
|---|---:|
| 32-bit word bound | 1/1 |
| Shoup modular multiplication | 2/2 |
| Lazy reduction | 2/2 |
| Lazy butterflies | 2/2 |
| K14 constants and compact quotient reconstruction | 7/7 |
| **Total** | **14/14** |

## What changed; what did not

Compared with the private original module (`formal/unified-r4-arithmetic`
`4d47531`), the public proof adds only 10 lines and changes 1 line: explicit
`P`, `B`, `C`, `M` unfolding and a `simp only`/`unfold P; omega` step so `omega`
can close the arithmetic goals. **No theorem statement, definition, abbreviation
or hypothesis was changed**; the 14 statement lines are identical. The Lean
version is 4.34.1 as reported.

One non-blocking warning remains: `Variable name 'hw' is not explicitly
referenced` in `lazyShoup_bounds` (audit line 17). The hypothesis remains in the
statement; it is simply not needed by the proof. This is the single warning
reported in the run.

## Limits and provenance

- This verifies the **scalar arithmetic contracts** (K13b lazy Shoup/lazy
  reduction and K14 compact reconstruction). It does **not** prove SIMD lane
  permutations, C++ implementation refinement, memory/concurrency, or the
  selector; those remain R4B/NT08.
- The private R4A runs [49705974635](https://github.com/MiltonREB/https-github.com-MiltonREB-prdu-ntt-verifier/actions/runs/49705974635)
  and [49708571631](https://github.com/MiltonREB/https-github.com-MiltonREB-prdu-ntt-verifier/actions/runs/49708571631)
  failed with inaccessible logs/no artifacts; their cause remains
  indeterminate. The **public** corrected branch (`be67afe`, run 49972737299)
  is the verified evidence. The private branch is not retroactively counted as
  passing.
- G8 status: **R4A PASS**; R4B C++/ISA correspondence and NT08 clean build/replay
  remain pending. The public branch does not change `v1.1.0`.

Evidence in `evidence/` (`lean.log`, `Audit.lean`, `sources.sha256`, versions,
host/commit). Workflow: `.github/workflows/unified-r4-arithmetic.yml` on
`ci/r4a-lean-20261217`.
