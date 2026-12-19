# FUS-18 / FUS-19 audit — RSS admission, memory caps and compiler controls

**Date:** 2026-12-18/19
**Runs:** `50295996005` (FUS18, `ci/fus18-memory-20261218`) and
`50297686933` (FUS19, `ci/fus19-control-20261218`).
**Inputs:** artifacts `FUS18-a` (Xeon 6975P-C), `FUS18-c` (Xeon 8573C),
`FUS19-a`, `FUS19-c` (both Xeon 6975P-C); GCC 13.3, HEXL 1.2.6 restored from
the public build artifact. Key files copied here; raw artifacts were read from
the runs.

## 1. FUS18 — RSS and admission under budgets

Median resident bytes at plan/peak (KiB, from `rss.csv`, 3 replicates each):

| N | Route | Xeon 6975P-C plan / peak | Xeon 8573C plan / peak |
|---:|---|---:|---:|
| 262144 | C | 20.342 / 41.308 | 20.352 / 41.498 |
| | F | 16.254 / 41.308 | 16.256 / 41.498 |
| | H | 43.048 / 48.168 | 43.044 / 48.152 |
| 1048576 | C | 69.506 / 69.318 | 69.510 / 69.318 |
| | F | 53.112 / 52.930 | 53.110 / 52.928 |
| | H | 159.778 / 180.226 | 159.758 / 180.208 |

- At 1M, **F plan uses ~53.1 MiB vs HEXL ~159.8 MiB**; C ~69.5 MiB. HEXL's
  plan alone is above 128/160 MiB budgets before buffers/threads.
- Admission from `admission.csv` (same on both hosts, 3 reps each):

| Cap (MiB) | C workers | F workers | H workers |
|---:|---:|---:|---:|
| 128 | 2 | 3 | 0 (OUTSIDE) |
| 160 | 3 | 4 | 1 |
| 192 | 4 | 4 | 2 |
| 224 | 4 | 4 | 3 |
| 256 | 4 | 4 | 4 |

**Throughput recomputed from `raw.csv`** (median batch ns; workers / median
batch time; this is a recomputation from the supplied raw, not a new run):

| Cap | Host | Best PRDU | Best HEXL | Reading |
|---:|---|---:|---:|---|
| 128 | 6975P-C | C2 88.8 ops/s (F3 72.5) | 0 | C wins this host |
| 128 | 8573C | F3 76.6 ops/s (C2 50.9) | 0 | F wins this host |
| 160 | 6975P-C | **F4 95.9 ops/s** (C3 71.8) | H1 75.6 | **F wins** |
| 160 | 8573C | **F4 98.8 ops/s** (C3 76.6) | H1 85.8 | **F wins** |
| 192 | 6975P-C | F4 95.7 | **H2 147.4** | H wins |
| 192 | 8573C | **F4 98.8** | H2 89.7 | F wins |
| 224 | 6975P-C | F4 95.5 | **H3 116.2** | H wins |
| 224 | 8573C | F4 100.3 | **H3 133.8** | H wins |
| 256 | 6975P-C | F4 96.4 | **H4 157.6** | H wins |
| 256 | 8573C | F4 99.8 | **H4 178.8** | H wins |

- **Memory admission is a real PRDU advantage only under tight budgets:** at
  **160 MiB F wins aggregate throughput on both Xeon targets**; at 128 it is
  host-dependent; at 192–256 MiB HEXL wins on 6975P-C (and at ≥224 on 8573C).
  The raw single-worker speed gap (FUS-16: PRDU +37–66% slower) is not
  overturned; the cap changes how many workers can be admitted.
- The 3/4-worker throughput cliff on some rows is consistent with the 4-vCPU
  runner / SMT contention; one process per cell, no pinned physical-core map.
  No independent oracle in FUS18; digests are compared; rely on FUS-16 oracle.
- No multi-host replication beyond these two Xeons; no caps below 128; no
  `F4` vs `C3` at very tight caps with worker pinning map.

## 2. FUS19 — compiler flags and 160 MiB cgroup

FUS19 (Xeon 6975P-C, GCC13.3, N=1M, 4 replicates, 4 workers cap tests):

- **generic** (`-march=x86-64-v4 -mavx512ifma -mtune=generic`) vs **native**
  (`-march=native`), medians over 96 measured batches per route:

| Build | C total | F total | H total | C/H | F/H |
|---|---:|---:|---:|---:|---:|
| generic | 22.207 ms | 21.843 ms | 13.743 ms | +61.59% | +58.94% |
| native | 22.343 ms | 22.121 ms | 13.796 ms | +61.95% | +60.35% |

- Generic vs native changes <1%; **compiler flags do not close the gap**.
- Under a **160 MiB cgroup (`MemoryMax=160M`, swap=0)**: F4, F2, C3 and H1
  completed in all three waves; **H2 was OOM-killed** (exit 137, `oom_kill=1`)
  in every wave. This confirms FUS18's admission boundary independently with
  a hard cgroup: at 160 MiB, F4 is admitted and H2 is not.
- No throughput/latency inside cap is summarized here; cap results are
  admission outcomes; FUS18 raw gives the throughput table above.
- No `FUS19` README/analysis file; this audit recomputed the generic/native
  medians and cgroup outcomes from the artifacts.

## 3. What this adds to the verdict

- **Raw-kernel verdict unchanged:** PRDU C/F is slower than HEXL at equal p50
  on EPYC and all tested Intel Xeons; the gap is forward/inverse
  (`fus16_profile/PROFILE.md`), and compiler flags (GCC14, Clang18,
  generic/native) do not close it.
- **Memory-cap verdict is conditional:** at **160 MiB** PRDU F admits 4 workers
  where HEXL admits 1 (and H2 OOMs), giving F higher aggregate throughput on
  both 6975P-C and 8573C in this harness. At ≥192–224 MiB HEXL generally wins.
  The correct claim is **"PRDU has a memory-admission / tight-cap advantage
  under 160 MiB on these Xeons"**, not "PRDU is universally faster".
- Still no caps matrix across 64–512 MiB, no multi-host cap replication, no
  SEAL/OpenFHE/IBM, no G6/G5; single-process cells, SMT/4-vCPU runner.
- This is **new evidence from FUS18/19**; it does not close G2/Lean or the
  raw forward/inverse optimization.

## 4. Reproduction artifacts

Runs `50295996005` and `50297686933`; key copied files:
`FUS18-a-admission.csv`, `FUS18-a-rss.csv`, `FUS18-c-admission.csv`,
`FUS18-c-rss.csv`, `FUS19-builds.txt`, `FUS19-cap160-F4.txt`,
`FUS19-cap160-H2.txt`. Raw `raw.csv`/`generic*.csv`/`native*.csv` remain in
the run artifacts.
