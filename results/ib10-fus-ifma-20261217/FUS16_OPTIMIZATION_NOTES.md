# FUS-16 forward/inverse — local optimization probes (not target Xeon)

**Date:** 2026-12-19
**Host:** Intel i3-1005G1 (Ice Lake, AVX512IFMA), WSL2, g++15.2; shared 2-core/4-thread.
**Comparator:** unmodified FUS-16 `compare.cpp`; local HEXL 1.2.6 built from source.
**Scope:** diagnostic local probes; one replicate per point; not a substitute for
Xeon6975P-C/8573C. Only the `-funroll-loops` candidate is worth a target-host test.

## Probes

| Variant | 262k C/F total ms | 1M C/F total ms | HEXL 262k/1M | Result |
|---|---:|---:|---:|---|
| baseline (local earlier) | 5.956 / 5.601 | 58.872 / 58.173 | 4.240 / 25.059 | reference |
| disable `l==1,2,4` permute paths (generic scalar fallback) | 10.834 / 11.540 | 72.518 / 69.874 | 4.649 / 24.465 | **much worse; reject** |
| `-fno-tree-vectorize` | 8.086 / 7.875 | — | 4.148 | worse; reject |
| `-funroll-loops` | 5.495 / 5.535 | 54.382 / 54.344 | 4.087 / 22.282 | **~7–8% better locally**; does not close gap |

- The special small-stage lane-permutation paths are **net beneficial** even on
  Intel Ice Lake; replacing them with the generic scalar loop is much slower.
- `-funroll-loops` gives a modest ~0.4–0.5 ms improvement at 262k and ~4.5 ms at
  1M on this local i3 (8% and 7.6% of PRDU total), but PRDU remains far behind
  HEXL; no claim of closing the target Xeon gap. If CI billing is restored,
  test `-funroll-loops` on Xeon6975P-C/8573C; likely a small gain only.
- Combined with the target-host profile (forward/inverse dominant; pointwise
  parity), closing the gap still needs an Intel-specific forward/inverse
  implementation or stage layout, not a compiler switch.

Raw local logs: `_ib10_fus_ifma04/FUS16_flags`, `FUS16_noperm` (outside the
public tree; this note records the medians). No code was changed in engines.
