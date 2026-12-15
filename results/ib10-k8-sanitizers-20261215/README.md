# IB10 K8 — concurrency sanitizers on the shared K5 handle

**Date:** 2026-12-15
**Run:** [49584161582](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/49584161582) — `completed/success`
**Commit:** `0223f79` (`ci/ib10-k8-sanitizers`)
**Host:** AMD EPYC 9V74 80-Core Processor, 4 vCPU
**Target:** `k5_shared` (one plan handle shared by T=4 workers, each with its own
thread-local workspace), n = 131,072, product operation, T=4.

## What ran

- `k5_shared` compiled with `-fsanitize=thread` and with
  `-fsanitize=address,undefined`.
- `k8_native` worker compiled with the matching sanitizer, loading the
  sanitized library, running **T=4 native threads** on one shared handle with
  per-thread workspaces, and verifying every timed call against the frozen
  SHA-256 oracle.
- `TSAN_OPTIONS=halt_on_error=1`, `ASAN_OPTIONS=detect_leaks=0:halt_on_error=1`,
  `UBSAN_OPTIONS=halt_on_error=1`.

## Result

| Sanitizer | Log | Worker JSON |
|---|---|---|
| ThreadSanitizer | `tsan_131k.log` — **0 bytes, no reports** | `tsan_131k.json`: `exact: true`, T=4, n=131072, within 512 MiB |
| ASan + UBSan | `asan_131k.log` — **0 bytes, no reports** | `asan_131k.json`: `exact: true`, T=4, n=131072, within 512 MiB |

Both sanitizer workers exited 0 after verifying exactness.

## Scope

- This is **implementation evidence for R2/R3**: the shared handle +
  per-thread workspace pattern has no TSAN-reported data race and no
  ASan/UBSan-reported memory/undefined-behaviour error in this run at
  131k/T=4.
- It does not cover every arm/engine, every size, or the engine cache lifecycle;
  it is not a formal refinement of the C++ (R4 remains pending). The C++
  sanitizer result complements the Lean abstract model in
  `NTTNegacyclicConcurrency.lean`.
