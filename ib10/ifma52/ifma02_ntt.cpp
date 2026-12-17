// IFMA-02/03 prototype: p50 modular primitives + batched 8-lane IFMA52
// negacyclic NTT/INTT/twist/product. No PRDU kernel is modified.
//
// Build (AVX-512F+DQ+IFMA, GCC >=11):
//   g++ -O3 -march=native -std=c++17 ifma02_ntt.cpp -o ifma02_ntt
// Run: ./ifma02_ntt
//
// p50 = 1125899831345153 = 2^23*23*5835553 + 1; g=3 primitive;
// psi (order 2N) for negacyclic N=2^k: g^((p-1)/(2N)); N <= 2^22.
// Arithmetic: Shoup with 52-bit reciprocal; 4p < 2^52; values < p or < 2p.
// NTT: DIF forward (natural -> bit-reversed), DIT inverse (bit-reversed ->
// natural), so pointwise multiplication needs no bit-reversal. Batch of 8
// independent transforms is interleaved in lanes: x[j*8 + lane].

#include <immintrin.h>
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <random>
#include <vector>

using u64 = uint64_t;
using u128 = __uint128_t;

static constexpr u64 P = 1125899831345153ULL;
static constexpr u64 G = 3ULL;
static constexpr u64 MASK52 = (1ULL << 52) - 1;

static inline u64 pow_mod(u64 a, u64 e, u64 p) {
  u64 r = 1;
  while (e) {
    if (e & 1) r = (u64)((u128)r * a % p);
    a = (u64)((u128)a * a % p);
    e >>= 1;
  }
  return r;
}
static inline u64 mul_ref(u64 a, u64 b) { return (u64)((u128)a * b % P); }
static inline u64 shoup52(u64 b) { return (u64)((((u128)b) << 52) / P); }
static inline u64 mul_scalar(u64 a, u64 b, u64 bsh) {
  u64 q = (u64)(((u128)a * bsh) >> 52);
  u64 r = (u64)((u128)a * b - (u128)q * P);
  return r >= P ? r - P : r;
}
static inline u64 add_scalar(u64 a, u64 b) {
  u64 s = a + b;
  return s >= P ? s - P : s;
}
static inline u64 sub_scalar(u64 a, u64 b) { return a >= b ? a - b : a + P - b; }

static inline __m512i add_ifma(__m512i a, __m512i b, __m512i pv) {
  __m512i s = _mm512_add_epi64(a, b);
  __mmask8 ge = _mm512_cmp_epu64_mask(s, pv, _MM_CMPINT_NLT);
  return _mm512_mask_sub_epi64(s, ge, s, pv);
}
static inline __m512i sub_ifma(__m512i a, __m512i b, __m512i pv) {
  __m512i d = _mm512_sub_epi64(_mm512_add_epi64(a, pv), b);
  __mmask8 ge = _mm512_cmp_epu64_mask(d, pv, _MM_CMPINT_NLT);
  return _mm512_mask_sub_epi64(d, ge, d, pv);
}
static inline __m512i mul_ifma(__m512i a, __m512i b, __m512i bsh, __m512i pv) {
  const __m512i zero = _mm512_setzero_si512();
  const __m512i mask = _mm512_set1_epi64((long long)MASK52);
  __m512i q = _mm512_madd52hi_epu64(zero, a, bsh);
  __m512i ab_lo = _mm512_madd52lo_epu64(zero, a, b);
  __m512i qp_lo = _mm512_madd52lo_epu64(zero, q, pv);
  __m512i r = _mm512_and_si512(_mm512_sub_epi64(ab_lo, qp_lo), mask);
  __mmask8 ge = _mm512_cmp_epu64_mask(r, pv, _MM_CMPINT_NLT);
  return _mm512_mask_sub_epi64(r, ge, r, pv);
}

// ---------------------------------------------------------------------------
// Correctness primitives (1M random + boundaries)
// ---------------------------------------------------------------------------
static size_t test_primitives() {
  std::mt19937_64 rng(0x12345678);
  const size_t n = 1000000;
  size_t bad = 0;
  for (size_t i = 0; i < n; ++i) {
    u64 a = rng() % P, b = rng() % P;
    u64 bs = shoup52(b);
    if (mul_scalar(a, b, bs) != mul_ref(a, b)) ++bad;
    if (add_scalar(a, b) != (u64)(((u128)a + b) % P)) ++bad;
    if (sub_scalar(a, b) != (u64)(((u128)a + P - b) % P)) ++bad;
  }
  u64 vals[] = {0, 1, 2, P - 1, P - 2, P / 2, P / 2 + 1, 3};
  for (int i = 0; i < 8; ++i)
    for (int j = 0; j < 8; ++j) {
      u64 a = vals[i], b = vals[j], bs = shoup52(b);
      if (mul_scalar(a, b, bs) != mul_ref(a, b)) ++bad;
      if (add_scalar(a, b) != (u64)(((u128)a + b) % P)) ++bad;
      if (sub_scalar(a, b) != (u64)(((u128)a + P - b) % P)) ++bad;
    }
  // vector IFMA primitive checks on 8 lanes
  u64 bv[8]; for (int i = 0; i < 8; ++i) bv[i] = rng() % P;
  __m512i pb = _mm512_loadu_si512((const void*)bv);
  __m512i psh = _mm512_set1_epi64((long long)shoup52(1));
  (void)psh;
  __m512i av = _mm512_set1_epi64(0);
  __m512i pv = _mm512_set1_epi64((long long)P);
  for (int lane = 0; lane < 8; ++lane) {
    av = _mm512_mask_set1_epi64(av, (__mmask8)(1u << lane), (long long)(rng() % P));
  }
  __m512i bsh = _mm512_setzero_si512();
  for (int lane = 0; lane < 8; ++lane)
    bsh = _mm512_mask_set1_epi64(bsh, (__mmask8)(1u << lane), (long long)shoup52(bv[lane]));
  // scalar shoup of lane-wise b: recompute by loading bsh values
  u64 bshv[8];
  for (int i = 0; i < 8; ++i) bshv[i] = shoup52(bv[i]);
  bsh = _mm512_loadu_si512((const void*)bshv);
  __m512i rv = mul_ifma(av, pb, bsh, pv);
  u64 avv[8], rvv[8];
  _mm512_storeu_si512((void*)avv, av);
  _mm512_storeu_si512((void*)rvv, rv);
  for (int i = 0; i < 8; ++i) {
    if (rvv[i] != mul_ref(avv[i], bv[i])) ++bad;
    u64 addv[8], subv[8];
    __m512i one = _mm512_set1_epi64((long long)bv[i]);
    _mm512_storeu_si512((void*)addv, add_ifma(av, one, pv));
    _mm512_storeu_si512((void*)subv, sub_ifma(av, one, pv));
    if (addv[i] != (u64)(((u128)avv[i] + bv[i]) % P)) ++bad;
    if (subv[i] != (u64)(((u128)avv[i] + P - bv[i]) % P)) ++bad;
  }
  return bad;
}

// ---------------------------------------------------------------------------
// NTT plan: roots/twiddles for length n (negacyclic psi order 2n)
// ---------------------------------------------------------------------------
struct Plan {
  size_t n;
  u64 psi, psi_inv;
  std::vector<u64> psi_pow, psi_inv_pow;
  // twiddles for DIF forward and DIT inverse, indexed by len (power of two)
  std::vector<std::vector<u64>> fwd_tw, inv_tw;
  u64 n_inv;
};

static Plan make_plan(size_t n) {
  Plan pl;
  pl.n = n;
  u64 root_n = pow_mod(G, (P - 1) / n, P);
  u64 root_n_inv = pow_mod(root_n, P - 2, P);
  pl.psi = pow_mod(G, (P - 1) / (2 * n), P);
  pl.psi_inv = pow_mod(pl.psi, P - 2, P);
  pl.n_inv = pow_mod(n, P - 2, P);
  pl.psi_pow.resize(n); pl.psi_inv_pow.resize(n);
  pl.psi_pow[0] = 1; pl.psi_inv_pow[0] = 1;
  for (size_t i = 1; i < n; ++i) {
    pl.psi_pow[i] = mul_ref(pl.psi_pow[i - 1], pl.psi);
    pl.psi_inv_pow[i] = mul_ref(pl.psi_inv_pow[i - 1], pl.psi_inv);
  }
  pl.fwd_tw.resize(n + 1); pl.inv_tw.resize(n + 1);
  for (size_t len = 2; len <= n; len <<= 1) {
    size_t half = len / 2;
    u64 wlen = pow_mod(root_n, n / len, P);
    u64 iwlen = pow_mod(root_n_inv, n / len, P);
    pl.fwd_tw[len].resize(half);
    pl.inv_tw[len].resize(half);
    pl.fwd_tw[len][0] = 1; pl.inv_tw[len][0] = 1;
    for (size_t j = 1; j < half; ++j) {
      pl.fwd_tw[len][j] = mul_ref(pl.fwd_tw[len][j - 1], wlen);
      pl.inv_tw[len][j] = mul_ref(pl.inv_tw[len][j - 1], iwlen);
    }
  }
  return pl;
}

// ---------------------------------------------------------------------------
// Batch of 8: natural -> DIF forward -> bit-reversed; pointwise; DIT inverse
// -> natural. Arrays are interleaved x[j*8+lane].
// ---------------------------------------------------------------------------
static inline __m512i load8(const u64* p) { return _mm512_loadu_si512((const void*)p); }
static inline void store8(u64* p, __m512i v) { _mm512_storeu_si512((void*)p, v); }

static void twist_batch(std::vector<u64>& x, const Plan& pl, bool inverse) {
  __m512i pv = _mm512_set1_epi64((long long)P);
  const auto& pw = inverse ? pl.psi_inv_pow : pl.psi_pow;
  for (size_t j = 0; j < pl.n; ++j) {
    __m512i v = load8(x.data() + j * 8);
    u64 w = pw[j];
    __m512i wv = _mm512_set1_epi64((long long)w);
    store8(x.data() + j * 8, mul_ifma(v, wv, _mm512_set1_epi64((long long)shoup52(w)), pv));
  }
}

static void ntt_batch(std::vector<u64>& x, const Plan& pl, bool inverse) {
  const size_t n = pl.n;
  __m512i pv = _mm512_set1_epi64((long long)P);
  if (!inverse) {
    for (size_t len = n; len >= 2; len >>= 1) {
      size_t half = len / 2;
      const auto& tw = pl.fwd_tw[len];
      for (size_t i = 0; i < n; i += len) {
        for (size_t j = 0; j < half; ++j) {
          u64* p0 = x.data() + (i + j) * 8;
          u64* p1 = x.data() + (i + j + half) * 8;
          __m512i u = load8(p0), v = load8(p1);
          __m512i s = add_ifma(u, v, pv);
          __m512i d = sub_ifma(u, v, pv);
          u64 w = tw[j];
          __m512i wv = _mm512_set1_epi64((long long)w);
          store8(p0, s);
          store8(p1, mul_ifma(d, wv, _mm512_set1_epi64((long long)shoup52(w)), pv));
        }
      }
    }
  } else {
    for (size_t len = 2; len <= n; len <<= 1) {
      size_t half = len / 2;
      const auto& tw = pl.inv_tw[len];
      for (size_t i = 0; i < n; i += len) {
        for (size_t j = 0; j < half; ++j) {
          u64* p0 = x.data() + (i + j) * 8;
          u64* p1 = x.data() + (i + j + half) * 8;
          __m512i u = load8(p0), v = load8(p1);
          u64 w = tw[j];
          __m512i wv = _mm512_set1_epi64((long long)w);
          __m512i vw = mul_ifma(v, wv, _mm512_set1_epi64((long long)shoup52(w)), pv);
          store8(p0, add_ifma(u, vw, pv));
          store8(p1, sub_ifma(u, vw, pv));
        }
      }
    }
    __m512i ni = _mm512_set1_epi64((long long)pl.n_inv);
    __m512i nis = _mm512_set1_epi64((long long)shoup52(pl.n_inv));
    for (size_t j = 0; j < n; ++j) store8(x.data() + j * 8, mul_ifma(load8(x.data() + j * 8), ni, nis, pv));
  }
}

// Scalar reference (same DIF/DIT, 8 independent pairs sequentially)
static void mul_batch_scalar(std::vector<u64>& x, const Plan& pl) {
  for (size_t j = 0; j < pl.n; ++j) {
    u64 w = pl.psi_pow[j];
    for (int lane = 0; lane < 8; ++lane) {
      size_t k = j * 8 + lane;
      u64 b = x[k];
      x[k] = mul_scalar(x[k], w, shoup52(w));
    }
  }
}
static void twist_batch_scalar(std::vector<u64>& x, const Plan& pl, bool inverse) {
  const auto& pw = inverse ? pl.psi_inv_pow : pl.psi_pow;
  for (size_t j = 0; j < pl.n; ++j) {
    u64 w = pw[j], ws = shoup52(w);
    for (int lane = 0; lane < 8; ++lane) {
      size_t k = j * 8 + lane;
      x[k] = mul_scalar(x[k], w, ws);
    }
  }
}
static void ntt_batch_scalar(std::vector<u64>& x, const Plan& pl, bool inverse) {
  const size_t n = pl.n;
  if (!inverse) {
    for (size_t len = n; len >= 2; len >>= 1) {
      size_t half = len / 2;
      const auto& tw = pl.fwd_tw[len];
      for (size_t i = 0; i < n; i += len)
        for (size_t j = 0; j < half; ++j) {
          u64 w = tw[j], ws = shoup52(w);
          for (int lane = 0; lane < 8; ++lane) {
            size_t k0 = (i + j) * 8 + lane, k1 = (i + j + half) * 8 + lane;
            u64 u = x[k0], v = x[k1];
            x[k0] = add_scalar(u, v);
            x[k1] = mul_scalar(sub_scalar(u, v), w, ws);
          }
        }
    }
  } else {
    for (size_t len = 2; len <= n; len <<= 1) {
      size_t half = len / 2;
      const auto& tw = pl.inv_tw[len];
      for (size_t i = 0; i < n; i += len)
        for (size_t j = 0; j < half; ++j) {
          u64 w = tw[j], ws = shoup52(w);
          for (int lane = 0; lane < 8; ++lane) {
            size_t k0 = (i + j) * 8 + lane, k1 = (i + j + half) * 8 + lane;
            u64 u = x[k0], v = x[k1];
            u64 vw = mul_scalar(v, w, ws);
            x[k0] = add_scalar(u, vw);
            x[k1] = sub_scalar(u, vw);
          }
        }
    }
    for (size_t k = 0; k < n * 8; ++k) x[k] = mul_scalar(x[k], pl.n_inv, shoup52(pl.n_inv));
  }
}

static void product_batch_ifma(std::vector<u64>& a, std::vector<u64>& b,
                               const Plan& pl) {
  twist_batch(a, pl, false);
  twist_batch(b, pl, false);
  ntt_batch(a, pl, false);
  ntt_batch(b, pl, false);
  __m512i pv = _mm512_set1_epi64((long long)P);
  for (size_t j = 0; j < pl.n; ++j) {
    size_t k = j * 8;
    // b has arbitrary residues; compute a*b with Shoup constants per lane.
    u64 bv[8], bshv[8];
    _mm512_storeu_si512((void*)bv, load8(b.data() + k));
    for (int lane = 0; lane < 8; ++lane) bshv[lane] = shoup52(bv[lane]);
    __m512i ab = mul_ifma(load8(a.data() + k), load8(b.data() + k),
                          load8(bshv), pv);
    store8(a.data() + k, ab);
  }
  ntt_batch(a, pl, true);
  twist_batch(a, pl, true);
}

static void product_batch_scalar(std::vector<u64>& a, std::vector<u64>& b,
                                 const Plan& pl) {
  twist_batch_scalar(a, pl, false);
  twist_batch_scalar(b, pl, false);
  ntt_batch_scalar(a, pl, false);
  ntt_batch_scalar(b, pl, false);
  for (size_t k = 0; k < pl.n * 8; ++k) {
    u64 bv = b[k];
    a[k] = mul_scalar(a[k], bv, shoup52(bv));
  }
  ntt_batch_scalar(a, pl, true);
  twist_batch_scalar(a, pl, true);
}

// direct negacyclic convolution reference (small n only)
static std::vector<u64> direct_negacyclic(const std::vector<u64>& a,
                                          const std::vector<u64>& b) {
  size_t n = a.size();
  std::vector<u64> r(n, 0);
  for (size_t i = 0; i < n; ++i)
    for (size_t j = 0; j < n; ++j) {
      u64 prod = mul_ref(a[i], b[j]);
      size_t k = i + j;
      if (k < n) r[k] = add_scalar(r[k], prod);
      else r[k - n] = sub_scalar(r[k - n], prod);
    }
  return r;
}

int main() {
  std::printf("ifma02_ntt p50=%llu g=3\n", (unsigned long long)P);
  size_t bad_prim = test_primitives();
  std::printf("primitives: mul/add/sub/ifma lane mismatches=%zu (1M random + boundary)\n", bad_prim);

  // small-N correctness: IFMA batch vs scalar NTT vs direct big-int
  size_t bad_small_ifma = 0, bad_small_scalar = 0;
  for (size_t n : {16u, 32u, 64u, 128u}) {
    Plan pl = make_plan(n);
    std::vector<u64> a(n * 8), b(n * 8);
    std::mt19937_64 rng(1000 + n);
    for (size_t i = 0; i < n; ++i)
      for (int lane = 0; lane < 8; ++lane) {
        a[i * 8 + lane] = rng() % P;
        b[i * 8 + lane] = rng() % P;
      }
    const std::vector<u64> a_orig = a, b_orig = b;
    std::vector<u64> a_scalar = a, b_scalar = b;
    product_batch_ifma(a, b, pl);
    product_batch_scalar(a_scalar, b_scalar, pl);
    for (int lane = 0; lane < 8; ++lane) {
      std::vector<u64> va(n), vb(n), vr(n);
      for (size_t i = 0; i < n; ++i) {
        va[i] = a_orig[i * 8 + lane]; vb[i] = b_orig[i * 8 + lane];
        vr[i] = a_scalar[i * 8 + lane];
      }
      std::vector<u64> ref = direct_negacyclic(va, vb);
      for (size_t i = 0; i < n; ++i) {
        if (a[i * 8 + lane] != ref[i]) ++bad_small_ifma;
        if (a_scalar[i * 8 + lane] != ref[i]) ++bad_small_scalar;
      }
    }
  }
  std::printf("small-N (16..128): ifma_vs_direct_mismatch=%zu scalar_vs_direct_mismatch=%zu\n",
              bad_small_ifma, bad_small_scalar);

  // larger-N correctness: IFMA vs scalar NTT, N=4096..1M
  size_t bad_large = 0;
  for (size_t n : {4096u, 16384u, 131072u, 1048576u}) {
    Plan pl = make_plan(n);
    std::vector<u64> a(n * 8), b(n * 8);
    std::mt19937_64 rng(2000 + n);
    for (auto& v : a) v = rng() % P;
    for (auto& v : b) v = rng() % P;
    std::vector<u64> a_s = a, b_s = b;
    product_batch_ifma(a, b, pl);
    product_batch_scalar(a_s, b_s, pl);
    for (size_t i = 0; i < n * 8; ++i)
      if (a[i] != a_s[i]) ++bad_large;
  }
  std::printf("large-N (4096..1048576): ifma_vs_scalar_mismatch=%zu\n", bad_large);

  // benchmarks: 8 products in one IFMA batch vs scalar batch
  for (size_t n : {4096u, 16384u, 131072u, 1048576u}) {
    Plan pl = make_plan(n);
    std::vector<u64> a0(n * 8), b0(n * 8);
    std::mt19937_64 rng(3000 + n);
    for (auto& v : a0) v = rng() % P;
    for (auto& v : b0) v = rng() % P;
    std::vector<u64> a = a0, b = b0;
    product_batch_ifma(a, b, pl); // warmup
    const int reps = (n >= 131072 ? 3 : 7);
    std::vector<double> ti, ts;
    for (int r = 0; r < reps; ++r) {
      a = a0; b = b0;
      auto t0 = std::chrono::steady_clock::now();
      product_batch_ifma(a, b, pl);
      auto t1 = std::chrono::steady_clock::now();
      ti.push_back(std::chrono::duration<double, std::micro>(t1 - t0).count() / 8.0);
      a = a0; b = b0;
      t0 = std::chrono::steady_clock::now();
      product_batch_scalar(a, b, pl);
      t1 = std::chrono::steady_clock::now();
      ts.push_back(std::chrono::duration<double, std::micro>(t1 - t0).count() / 8.0);
    }
    std::sort(ti.begin(), ti.end()); std::sort(ts.begin(), ts.end());
    double mi = ti[ti.size() / 2], ms = ts[ts.size() / 2];
    std::printf("bench N=%zu ifma_us_per_product=%.2f scalar_us_per_product=%.2f speedup=%.2fx\n",
                n, mi, ms, ms / mi);
  }
  return 0;
}
