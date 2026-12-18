# FUS-16 phase profile — where the HEXL gap sits

**Date:** 2026-12-17
**Code:** `fus16_repro/profile.cpp` (same routes, inputs and verification as
FUS-16 `compare.cpp`; times forward/pointwise/inverse separately).
**Runs:** Xeon 8573C (50198855746), Xeon 6975P-C (50198847925), EPYC 9V45
(50198855746); GCC 13.3, HEXL 1.2.6 built from source, one worker, one
replicate, 24 measured batches per route. All oracle lines PASS; every route's
output matched.

Median milliseconds per phase (C = full plan, F = compact plan, H = HEXL):

| Host | N | Route | Forward | Pointwise | Inverse | Total |
|---|---:|---|---:|---:|---:|---:|
| **Xeon 8573C** | 262144 | C | 2.778 | 0.151 | 1.374 | 4.296 |
| | | F | 2.783 | 0.155 | 1.369 | 4.312 |
| | | H | 1.784 | 0.158 | 0.907 | 2.847 |
| | 1048576 | C | 16.264 | 0.668 | 8.012 | 24.938 |
| | | F | 16.157 | 0.668 | 7.737 | 24.409 |
| | | H | 10.053 | 0.663 | 4.605 | 15.331 |
| **Xeon 6975P-C** | 262144 | C | 2.408 | 0.134 | 1.195 | 3.741 |
| | | F | 2.402 | 0.134 | 1.190 | 3.724 |
| | | H | 1.574 | 0.140 | 0.790 | 2.495 |
| | 1048576 | C | 14.204 | 0.604 | 6.837 | 21.635 |
| | | F | 14.113 | 0.596 | 6.709 | 21.419 |
| | | H | 8.622 | 0.608 | 3.907 | 13.126 |
| **EPYC 9V45** | 262144 | C | 1.218 | 0.047 | 0.673 | 1.942 |
| | | F | 1.237 | 0.047 | 0.641 | 1.920 |
| | | H | 0.881 | 0.059 | 0.480 | 1.424 |
| | 1048576 | C | 5.803 | 0.294 | 2.527 | 8.644 |
| | | F | 5.842 | 0.291 | 2.431 | 8.551 |
| | | H | 5.014 | 0.238 | 1.971 | 7.214 |

## Reading

- **Pointwise is at parity** (or slightly faster in PRDU): 0.668 vs 0.663 ms
  at 1M on 8573C; 0.604 vs 0.608 on 6975P-C; 0.294 vs 0.238 on EPYC 9V45. The
  FP64 vs HEXL Float pointwise is **not** the main gap.
- **Forward and inverse dominate the gap on Intel:**
  - Xeon 8573C, 1M: forward 16.264 vs 10.053 ms (**+61.8%**); inverse 8.012 vs
    4.605 ms (**+74.0%**).
  - Xeon 6975P-C, 1M: forward 14.204 vs 8.622 ms (**+64.7%**); inverse 6.837
    vs 3.907 ms (**+75.0%**).
  - Xeon 8573C, 262k: forward +55.7%, inverse +51.5%; 6975P-C: +53.0%/+51.3%.
- On EPYC 9V45 the forward/inverse gaps are smaller (+15.7%/+28.2% at 1M), which
  explains the host-dependent headline gap.
- F's `inverse_compact` is slightly faster than C's inverse at 1M (8573C 7.737
  vs 8.012 ms; 6975P-C 6.709 vs 6.837 ms) but still far from HEXL.
- Consequence: **normalization/pointwise fusion cannot close the gap**; the
  target is the forward/inverse butterfly path (lane layout, permutations at
  small stages, carry/reduction, and Intel codegen/memory). A compiler-only or
  pointwise-only change is unlikely to close a +40–60% total gap; the forward/
  inverse loops need an Intel-specific implementation/optimization pass
  (or a different stage layout) before claiming parity.

## Limits

Single worker, one replicate, one process per host, no caps/RSS/frequency;
phase timers add small overhead (total vs kernel differ by ~0.00–0.5 ms).
Xeon 8573C/6975P-C are target hosts; results are for GCC13.3 + HEXL 1.2.6.
This is diagnostic, not a new optimization or G4 closure.
