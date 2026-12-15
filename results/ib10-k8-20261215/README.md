# IB10 K8 — native C++ benchmark (no Python in the timed path)

**Date:** 2026-12-15
**Run:** [49581147254](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/49581147254) — `completed/success`
**Commit:** `c19cb95` (`ci/ib10-k8-native`)
**Host:** AMD EPYC 9V45 96-Core Processor, 4 vCPU (GitHub-hosted runner)
**Status:** `PASS_EXACTNESS`; 46 rows; every timed call verified against a frozen
SHA-256 oracle for impulse (case 0), constants (case 1) and LCG pseudo-random
(case 2) inputs.

## What changed

K8 is a standalone C++ driver (`ib10/k8_native.cpp`):

- loads the pinned public adapters and PRDU `k5_shared` / `k5_shared_radix2` /
  `root_io`; HEXL per-worker and shared-object; SEAL, OpenFHE, IBM scalar;
- runs the product pointwise step **in C++** (no NumPy/Python in the timed
  region); Python only generated the offline oracle file;
- native `std::thread` workers (T = 1/4) with CPU affinity, per-thread warmup,
  a start barrier, and a separate `exec` per configuration so peak RSS is
  isolated (worker baseline is a few MiB, not the ~205 MiB Python baseline);
- per-op medians (forward / inverse / product), throughput over the post-barrier
  worker wall (warmup and plan creation excluded), plan/table bytes and RSS.

Operands/oracle are deterministic: `k8_oracle.txt` is generated offline by
`k8_make_oracle.py` from the frozen reference; the C++ side reproduces the same
LCG inputs and verifies SHA-256 on every timed call.

## Results at 1M (1,048,576) — product operation

| Arm | T=1 forward | T=1 inverse | T=1 product | T=4 forward | T=4 inverse | T=4 product | T=4 RSS |
|---|---:|---:|---:|---:|---:|---:|---:|
| `k5_shared_radix2` | **2.48 ms** | 2.56 ms | **8.23 ms** | **4.53 ms** | 4.44 ms | **14.39 ms** | **237,856 KiB** |
| `k5_shared` | 2.54 ms | 2.55 ms | 8.21 ms | 4.79 ms | 4.61 ms | 15.33 ms | 237,708 KiB |
| `root_io` | 2.58 ms | 2.61 ms | 8.43 ms | 5.02 ms | 4.93 ms | 15.91 ms | 299,240 KiB |
| `hexl` | 2.81 ms | **2.19 ms** | 8.71 ms | 5.22 ms | **4.05 ms** | 16.01 ms | 664,044 KiB |
| `hexl_shared` | 2.81 ms | 2.20 ms | 8.57 ms | 5.76 ms | 4.39 ms | 18.11 ms | 315,956 KiB |
| `seal` | 10.50 ms | 10.32 ms | 32.10 ms | 20.35 ms | 20.84 ms | 63.97 ms | 282,360 KiB |
| `openfhe` | 16.59 ms | 16.27 ms | 50.04 ms | 31.90 ms | 31.01 ms | 98.22 ms | 250,516 KiB |

At 1M/T=4: `k5_shared_radix2` throughput is 92.6 calls/s vs 91.1 for per-worker
HEXL and 88.3 for shared HEXL; product is +10.1% faster than per-worker HEXL
(14.39 vs 16.01 ms), forward +15.2%, inverse −9.5%; RSS is **2.79× lower than
per-worker HEXL** (237,856 vs 664,044 KiB) and 1.33× lower than shared HEXL.

## Results at 131,072 — product operation

| Arm | T=1 forward | T=1 inverse | T=1 product | T=4 forward | T=4 inverse | T=4 product | T=4 RSS |
|---|---:|---:|---:|---:|---:|---:|---:|
| `k5_shared_radix2` | 212.9 µs | 260.2 µs | 776.5 µs | **306.6 µs** | **317.3 µs** | **1,076 µs** | **33,512 KiB** |
| `k5_shared` | **207.7 µs** | 257.9 µs | **767.5 µs** | 312.3 µs | 349.2 µs | 1,073 µs | 33,568 KiB |
| `root_io` | 215.3 µs | 265.8 µs | 782.5 µs | 311.3 µs | 330.7 µs | 1,125 µs | 41,240 KiB |
| `hexl` | 240.1 µs | **234.5 µs** | 838.8 µs | 476.6 µs | 391.0 µs | 1,453 µs | 86,980 KiB |
| `hexl_shared` | 249.2 µs | 239.3 µs | 864.2 µs | 517.7 µs | 393.9 µs | 1,390 µs | 44,476 KiB |
| `seal` | 1,129 µs | 1,115 µs | 3,497 µs | 2,066 µs | 2,101 µs | 6,478 µs | 38,820 KiB |
| `openfhe` | 1,766 µs | 1,737 µs | 5,361 µs | 3,022 µs | 2,964 µs | 9,754 µs | 35,584 KiB |

At 131k/T=4 PRDU wins product (+35.1% over per-worker HEXL, +29.2% over shared
HEXL), forward (+55.4%) and inverse (+23.2%) with 2.60× less RSS than per-worker
HEXL. At T=1 the product is +9.3% faster than HEXL; inverse remains −9.1%.

## Results at 4,096 — product operation

| Arm | T=1 product | T=4 product | T=1 throughput | T=4 throughput |
|---|---:|---:|---:|---:|
| `hexl` | **11.78 µs** | **21.49 µs** | **9,632/s** | 28,256/s |
| `hexl_shared` | 11.81 µs | 21.19 µs | 9,615/s | 28,306/s |
| `root_io` | 17.47 µs | 23.54 µs | 9,391/s | 28,240/s |
| `k5_shared_radix2` | 17.90 µs | 23.43 µs | 9,220/s | **28,402/s** |
| `k5_shared` | 17.98 µs | 23.72 µs | 9,211/s | 28,074/s |

At 4096 HEXL still wins the single-thread product (11.78 vs 17.90 µs, PRDU
+52% slower) and T=4 is essentially tied; small-size overhead remains the gap.

## Honest reading

- **The Python harness had distorted the product comparison.** With native C++
  pointwise and no Python per-call overhead, PRDU `k5_shared_radix2` is ahead of
  Intel HEXL in product at 131k (both T) and 1M (both T), with much lower memory.
  K8 supersedes the K6/K7 Python throughput interpretation for product.
- **What remains slower:** inverse at 1M (T=1 −14.1%, T=4 −9.5%), the whole
  4096/single-thread small-size case, and single-thread 131k inverse (−9.1%).
  Forward is faster at 131k/1M; memory is 2.6–2.8× lower.
- **Cross-run note:** K6/K7 throughput numbers should not be mixed with K8; K8
  measures native calls with a start barrier and excludes warmup/plan creation
  and Python. Host is the same EPYC 9V45 family as K6/K7.
- All 46 rows passed the frozen oracle on every timed call (cases 0/1/2).
