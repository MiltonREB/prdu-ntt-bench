# IB10 K15 — pinned native international comparison (two host ISAs)

**Date:** 2026-12-16
**Run:** [49696621908](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/49696621908) — `completed/success`, both matrix legs
**Commit:** `e93a8b9` (`ci/ib10-k15-native-comparative`)
**Driver:** `ib10/k15_native.cpp` + `ib10/k15_campaign.py`; frozen SHA-256 oracle (`ib10/k8_oracle.txt`)
**Status:** `PASS_EXACTNESS` on both hosts; 264 + 300 independent processes, 17,820 + 20,250 calls, 6.77e9 + 7.73e9 positions.

| Matrix leg | Host (4 vCPU) | ISA used | Compiler | Processes |
|---|---|---|---|---:|
| `ubuntu-22.04` | AMD EPYC 9V74 | **AVX2 only** (no AVX512F/IFMA) | g++ 11.4.0 | 264 |
| `ubuntu-24.04` | Intel Xeon Platinum 8573C | **AVX-512F+IFMA** | g++ 13.3.0 | 300 |

## Method

- Sizes 4,096 / 131,072 / 1,048,576; workers 1 and 4; 3 fixed operand cases
  (boundary, max-canonical, LCG); 3 independent fresh processes per arm; 3 inner
  repetitions; 27 timed calls per position.
- Randomized arm order per (rep, n, threads); every process verifies its own
  output against the frozen oracle before any timing is used.
- External engines rebuilt from pinned `ib03/sources.lock`: Intel HEXL (per-worker
  and shared), SEAL (HEXL disabled), OpenFHE, IBM scalar (`n <= 131072`; no IBM
  IFMA inverse), plus PRDU `root_io` reference. PRDU API32 is compared with
  external API64; PRDU API64 controls are included.
- Observed process RSS is **not** an enforced cap. No combined K14+K13b arm yet.
  This is an exact negacyclic NTT experiment, not a cryptosystem benchmark.

## Product time (µs): best PRDU vs HEXL and external engines

### AVX2-only host — AMD EPYC 9V74

| n | T | best PRDU | HEXL shared | PRDU saving | root_io | SEAL | OpenFHE | IBM scalar |
|---:|---:|---|---:|---:|---:|---:|---:|---:|
| 4,096 | 1 | 61.4 (forced, API64) | 128.8 | **+52.3%** | 59.4 | 153 | 215 | 157 |
| 4,096 | 4 | 103.4 (auto, API32) | 247.1 | **+58.2%** | 99.6 | 293 | 426 | 302 |
| 131,072 | 1 | 1,909.5 (forced, API32) | 5,682.9 | **+66.4%** | 1,993 | 7,371 | 9,595 | 6,743 |
| 131,072 | 4 | 3,377.1 (auto, API32) | 10,989.2 | **+69.3%** | 4,089 | 13,381 | 18,652 | 13,140 |
| 1,048,576 | 1 | 17,201.9 (forced, API32) | 53,155.1 | **+67.6%** | 18,644 | 67,081 | 89,957 | — |
| 1,048,576 | 4 | 30,945.9 (forced, API32) | 103,005.7 | **+70.0%** | 41,207 | 125,116 | 176,662 | — |

PRDU beats HEXL, SEAL and OpenFHE at every size here (root_io is a PRDU
reference). RSS is lower at large sizes: at 1M/T1 106.7 vs 197.6 MiB
(0.54×), at 1M/T4 192.8 vs 320.4 MiB (0.60×).

### AVX-512 host — Intel Xeon Platinum 8573C

| n | T | best PRDU | HEXL shared | PRDU saving | root_io | SEAL | OpenFHE |
|---:|---:|---|---:|---:|---:|---:|---:|
| 4,096 | 1 | 32.1 (auto compact1) | 23.9 | **−34.6%** | 34 | 128 | 133 |
| 4,096 | 4 | 58.8 (auto shifted k13_2) | 44.9 | **−30.8%** | 67 | 239 | 260 |
| 131,072 | 1 | 1,265.0 (auto original k13_2) | 1,177.7 | **−7.4%** | 1,381 | 5,403 | 5,915 |
| 131,072 | 4 | 2,347.6 (auto original k13_2) | 2,137.6 | **−9.8%** | 2,856 | 10,141 | 11,920 |
| 1,048,576 | 1 | 14,423.9 (auto compact2) | 15,261.8 | **+5.5%** | 17,292 | 53,031 | 58,621 |
| 1,048,576 | 4 | 24,389.7 (auto shifted k13_2) | 26,148.5 | **+6.7%** | 33,980 | 95,789 | 114,837 |

On AVX-512, HEXL wins small sizes and 131k; PRDU wins 1M and has much lower RSS:
1M/T1 107.0 vs 246.2 MiB (0.43×), 1M/T4 225.7 vs 368.9 MiB (0.61×);
131k/T1 18.3 vs 34.7 MiB (0.53×). PRDU beats SEAL, OpenFHE and root_io at all
sizes except root_io at 4096/T1/T4 where PRDU is slightly slower.

## Arm effects observed

- **K13b lazy inverse prefix (`k13_2`, AVX-512 only):** exactness passed with
  1,620 prefix executions; it gives the best PRDU arm at 131k
  (`auto_original_k13_2` 1,265.0 / 2,347.6 µs) and at 1M/T4
  (`auto_shifted_k13_2` 24,389.7 µs). Effect is small (~0.5–1.5% vs its
  canonical baseline) and is not present on AVX2.
- **K14 compact boundary tables:** bridge bytes drop 65,536 → 49,152 → 32,768
  (4096), 2,097,152 → 1,572,864 → 1,048,576 (131k), and 16,777,216 → 12,582,912
  → 8,388,608 (1M) for modes 0/1/2. Exhaustive quotient verification checked all
  998,244,353 residues with 0 mismatches. Mode 2 is the best PRDU arm at 1M/T1
  (14,423.9 µs, RSS 107.0 MiB) but is slower at 4096 and 131k; mode 1 is a
  middle point.
- **API32 vs API64:** API32 arms carry the same exact transforms at lower
  storage/RSS; API64 controls are included and API32 is used for the compact and
  lazy arms.

## Honest reading

- The result is **host-ISA dependent**. On an AVX2-only EPYC, PRDU wins broadly
  (+52% to +70% product vs HEXL). On an AVX-512 Xeon, HEXL is faster at 4096
  (−31% to −35%) and 131k (−7% to −10%); PRDU wins at 1M (+5.5% T1, +6.7% T4)
  with 0.43–0.61× the RSS.
- K15 does **not** combine K14 compact with K13b lazy; that is the obvious next
  experiment, especially for 1M/T1 (compact2) and 1M/T4 (shifted k13_2).
- Small sizes remain HEXL-favourable on AVX-512; 131k is close but still
  HEXL-favourable. Memory is observed RSS, not an enforced budget.
- No combined claim for other moduli, cryptosystem use or general applications.

## Next

1. **K16:** combine compact2/compact1 with lazy/shifted K13b on AVX-512; check
   1M/T1 and 1M/T4, plus RSS/latency Pareto.
2. Attack 4096 and 131k on AVX-512 separately (K12 profile says `block16` and
   boundaries dominate small sizes).
3. Enforced memory-budget runs (cgroup/limit) and policy selection per host ISA.
4. Formal R4 and NT08 remain independent.
