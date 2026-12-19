# FUS-14 affinity control — local i3 rerun (2026-12-19)

**Host:** Intel i3-1005G1, WSL2 exposing **two logical CPUs** (worker 0;
coordinator fixed=1, free=[0,1]); g++15.2; unmodified `shared.cpp`/`run.py`/
`analyze.py` from FUS-14; oracle PASS for all 32 processes (PASS lines in
`oracle.csv`). 8 blocks × 4 conditions, 32 pairs/condition, 2 warmups.

This is a **new host** for FUS-14 (original campaign: EPYC 9V74, affinity
effect indeterminate). It is a 2-CPU host, so coordinator/worker contention is
much stronger than on the EPYC; results are not a replication of the EPYC
numbers.

## Effects (from `effects.csv`)

- **Fixed vs free coordinator affinity**:
  - C: median **−10.40%** (CI −14.67 to −4.82); P95 −38.2% (CI −65.2 to +5.4).
  - F: median **−8.21%** (CI −14.61 to −3.59); P95 −36.0% (CI −64.6 to −7.8).
  - On this 2-CPU host, keeping the coordinator off the worker CPU gives a
    ~8–10% median latency reduction; P95 C interval still includes zero, F
    excludes zero.
- **C/F under fixed affinity**: median −0.003% (CI −1.12 to +1.40); P95
  +2.54% (CI −23.9 to +11.6). Under free: median +0.413% (CI −0.76 to +1.23);
  P95 −0.95% (CI −13.2 to +23.2). C/F median equivalence still holds.
- **C/C dispersion**: absolute paired-change P95 23.48% fixed / 26.47% free;
  pair IQR 9.71/8.19 pp (EPYC campaign reported ~15.4/15.6% P95 and ~9.9/9.5
  pp IQR). Higher dispersion on the 2-CPU host.
- **Conclusion:** the affinity effect is **strong on a 2-CPU host** and explains
  why fixed-coordinator controls matter; it does not resolve the EPYC
  indeterminate result. FUS-15 4/7 and a many-core FUS-14 replication still
  require ≥8 logical CPUs / a different host. No engine change.

Artifacts: `effects.csv`, `oracle.csv`, `raw.csv`, `affinity.txt`,
`local_run.log`. The original EPYC FUS-14 package remains in the supplied
zips (`FUS-14-Afinidad-Control-AA.zip`).
