# IB10 M11 — balanced Unified selector holdout (G4/G5 pass on this scope)

**Date:** 2026-12-16
**Run:** [49715534213](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/49715534213) — `completed/success` on both matrix legs
**Commit:** `c55fbd1526e234be7e451a1ccd2dd53fbfee7a29` (`ci/ib10-m11-balanced-selector`)
**Status:** `COMPLETE_BALANCED_SELECTOR_HOLDOUT`; frozen SHA-256 oracle;
exhaustive quotient check `998244353` residues, 0 mismatches; selector 13/13,
0 abstentions; three evaluation replicas; hard cgroup-v2 caps, zero swap.

| Matrix leg | Host (4 vCPU) | ISA | Trials | PASS / OOM | Verified product calls | Prefix hits |
|---|---|---|---:|---:|---:|---:|
| ubuntu-22.04 | AMD EPYC 7763 | **AVX2-only** (`auto_isa=2`) | 936 | 678 / 258 | 12,690 | 0 |
| ubuntu-24.04 | Intel Xeon 6975P-C | **AVX-512F+IFMA** (`auto_isa=512`) | 1,287 | 795 / 492 | 13,095 | 4,347 |

M11 builds on K16 combined (`b920656`) and the M08 selector/training; adds
bounded same-worker and C0 probes, compact T4 coverage and a paired tie policy,
with three exact-cap probe replicas and a 2% tie band. Calibration, boundary and
balanced-probe costs are separate: EPYC 28/10/207 trials (35.6 s / 5.6 s /
289.1 s); Xeon 36/30/231 trials (25.1 s / 16.9 s / 160.6 s). Predictions were
frozen and hashed before holdout; 1M only; caps 128–384 MiB; workers 1/2/4.
No SEAL/OpenFHE/IBM; fixed historical M07 oracle cases; no new operand seeds;
not yet G6.

## Selector regret vs best feasible arm

| Cap MiB | EPYC 7763 (AVX2-only) | Xeon 6975P-C (AVX-512) |
|---:|---:|---:|
| 128 | 0.51% | 0.79% |
| 144 | 0.30% | 0.51% |
| 160 | 0.36% | 0.61% |
| 180 | **0.00%** | 0.74% |
| 184 | 1.07% | 0.00% |
| 188 | 0.55% | 1.14% |
| 192 | 0.26% | 0.15% |
| 208 | 0.00% | 1.24% |
| 212 | 0.08% | 1.59% |
| 216 | 1.34% | 2.11% |
| 224 | 0.56% | 0.13% |
| 256 | 0.02% | 0.00% |
| 384 | 0.72% | 0.00% |

| Host | M11 median / max | M10 predictions on same holdout | historical-only | M08 predictions | G5 (≤2% / ≤5%) |
|---|---|---|---|---|---|
| EPYC 7763 (AVX2-only) | **0.36% / 1.34%** | 0.51% / 48.71% | 0.77% / 48.83% | 0.51% / 48.71% | **PASS** |
| Xeon 6975P-C (AVX-512) | **0.61% / 2.11%** | 0.30% / 2.11% | 0.74% / 50.15% | 0.30% / 49.79% | **PASS** |

- **AVX2 cap-180 fixed:** M11 selects `auto_original_c2_k13_0` T4 at 0.00%
  regret; the same holdout scored M10 predictions at 48.71% (historical
  48.83%). The AVX2 max drops from 48.71% to **1.34%**.
- **AVX-512:** M11 max **2.11%** vs historical 50.15%; median 0.61% (slightly
  above M10's 0.30% median on the same holdout, but both well inside G5's 2%
  median and 5% max). No cap exceeds 5%.
- **Cost:** balanced probes are expensive (207/231 trials, 289 s/161 s),
  reported separately and excluded from steady-state throughput.

## Gate reading

- **G4: PASS** for the M11 scope — calibration/holdout separated; ISA detected
  (2 vs 512); all 13 selected decisions pass all replicas under their hard cap;
  no selected OOM; verified throughput and latency reported separately.
- **G5: PASS** for the M11 scope — median ≤2% and max ≤5% on both hosts
  (0.36%/1.34% and 0.61%/2.11%). The thresholds were not changed.
- **G6: PENDING** — only 1M, caps 128–384 MiB, fixed historical cases, no
  G6a fresh operands, no new sizes, no SEAL/OpenFHE/IBM, no runtime
  integration. **No promotion or stable claim.**

## Provenance

- K15 native comparison: `ci/ib10-k15-native-comparative` `e93a8b93`.
- K16 combined: `ci/ib10-k16-combined` `b9206566`.
- M09b variant selector: `ci/ib10-m09b-variant-selector` `fbbadc3d`.
- Private frozen release: `v1.1.0` annotated tag `dd37e076` → commit `a9f79aa3`
  (untouched).

## Next

1. **G6** full matrix: 4096/131k/1M, caps 128–512, workers 1/2/4, G6a fresh
   operand sets, new sizes/seeds, API64/HEXL/SEAL/OpenFHE/IBM controls, and
   selected M09b/M11 integration; keep G5 unchanged.
2. G7 sanitizers/lifecycle/ABI; G8 formal R4/NT08; G9 licensing/SBOM.
3. Re-run on independent hosts before any promotion claim.
