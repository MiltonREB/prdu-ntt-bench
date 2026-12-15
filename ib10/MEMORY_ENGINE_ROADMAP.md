# PRDU-NTT Adaptive Memory Engine — experimental roadmap

Baseline: K5-Shared / K5-Shared-Radix2, historical K4_MODE=0/2.
Stable release and original ABI remain untouched. Scope: exact negacyclic NTT
at q=998244353, not a general modulus implementation. Each stage is gated,
not presumed successful.

| Stage | Deliverable | Required evidence | Promotion rule |
|---|---|---|---|
| M01 | Checked uint32_t ABI beside uint64_t ABI | Native latency, RSS, verified mixed throughput, 1/4 workers, auto/forced AVX2, native HEXL controls | Zero discrepancies; no loss of input validation; replicated useful speed or memory advantage |
| M02 | Cache-local early DIT / late DIF block traversal | Paired tests, L1/L2/LLC counters when permitted, unchanged output ordering | Repeatable improvement; no unsupported counter claims |
| M03 | Packed stage-specific twiddles and Shoup precalculation | Table byte inventory, latency, cache traffic, isolated alternatives | Measured speed gain at explicitly reported memory cost |
| M04 | Memory scaling and actual budget enforcement | 1/2/4/8 workers where CPUs permit, isolated peak RSS, cgroup limits and failure handling | Exact outputs and successful completion within enforced limits; distinguish OOM from invalid result |
| M05 | Memory-speed frontier | Pareto points for latency, product throughput, RSS and throughput/MiB | Nondominated configurations replicated across Intel and AMD |
| M06 | Adaptive selector | Held-out hardware and workloads, deterministic fallback, API and lifecycle tests | Nonregression versus fixed choices; verified resource bounds |

M01 is the first experiment. Each process contains one arm; RSS includes
test vectors, plans, thread workspaces, transient oracle conversion, allocator
and runtime. Operand bytes alone are exact storage accounting, not total RSS.
Native timed region includes transforms and pointwise multiplication, excludes
copies and oracle hashing. Verified mixed throughput includes hashing and
barriers; it is not pure product throughput. The three cases are fixed,
not independent random seeds. Both PRDU ABIs share the same instantiated kernel
and preserve canonical input checks. Narrow output is widened solely for
comparison to the existing uint64_t SHA-256 oracle. On an AVX512-capable CPU,
forced PRDU AVX2 is compared to its own wide ABI; HEXL is a native control,
not a forced AVX2 comparison. Record ISA and CPU separately. No absolute
performance claims before the campaign completes. Do not publish a candidate
as production-ready without broader testing, sanitizer coverage and lifecycle
review. Formal R4/NT08 remain independent.

## Reproduction

On Ubuntu/WSL with git, C++ compiler, cmake, patch, unzip, Python and NumPy:

```bash
bash ib10/run_m01.sh "$HOME/M01_$(date -u +%Y%m%dT%H%M%SZ)"
```

Output: results/raw.jsonl, results/summary.json, source/library hashes, host
flags, qualification evidence and build logs. No existing output directory
is overwritten. The runner automatically uses 1 and min(4, allowed CPUs)
workers. Three independent processes per arm/size/thread count.
