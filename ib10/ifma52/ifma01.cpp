// IFMA-01: standalone 8x52 AVX-512 IFMA vs 16x32 AVX-512 and scalar Shoup
// modular multiplication microbenchmark. No PRDU kernel is modified.
//
// Build (WSL/Linux, GCC >= 11, AVX-512F+DQ+IFMA):
//   g++ -O3 -march=native -std=c++17 ifma01.cpp -o ifma01
// Run: ./ifma01 [N] [passes]
//
// p30 = 998244353 (PRDU negacyclic modulus, 30 bits).
// p50 = 1125899831345153 = 2^22 * 268435438 + 1 (verified 50-bit NTT prime
//       candidate; p50 < 2^50 and p50 == 1 mod 2^22).
//
// The Shoup multiplier uses a 52-bit reciprocal for both IFMA and scalar:
//   q = floor(a * floor(b*2^52/p) / 2^52)
//   r = a*b - q*p, then conditional subtract.
// For a < 2^52 and b < p < 2^50 this gives r < 2p (standard Shoup bound).
// The 16x32 path uses the 32-bit Shoup reciprocal for p30.

#include <immintrin.h>
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <random>
#include <string>
#include <vector>

using u64 = uint64_t;
using u128 = __uint128_t;

static constexpr u64 P30 = 998244353ULL;
static constexpr u64 P50 = 1125899831345153ULL; // 2^22*268435438+1
static constexpr u64 MASK52 = (1ULL << 52) - 1;

static inline u64 shoup52(u64 b, u64 p) {
  return (u64)((((u128)b) << 52) / p);
}
static inline u64 shoup32(u64 b, u64 p) {
  return (u64)((((u128)b) << 32) / p);
}
static inline u64 mul_ref(u64 a, u64 b, u64 p) {
  return (u64)(((u128)a * b) % p);
}
static inline u64 mul_shoup_scalar(u64 a, u64 b, u64 bsh, u64 p) {
  u64 q = (u64)(((u128)a * bsh) >> 52);
  u64 r = (u64)((u128)a * b - (u128)q * p);
  return r >= p ? r - p : r;
}

// ---------------------------------------------------------------------------
// IFMA52: 8 x 64-bit lanes, operands a,b < 2^52 (for p50/p30 residues), bsh<2^52
// ---------------------------------------------------------------------------
static inline __m512i mul_ifma52(__m512i a, __m512i b, __m512i bsh, __m512i p) {
  const __m512i zero = _mm512_setzero_si512();
  const __m512i mask = _mm512_set1_epi64((long long)MASK52);
  // q = high52(a * bsh); low 52 bits of the 104-bit product.
  __m512i q = _mm512_madd52hi_epu64(zero, a, bsh);
  __m512i ab_lo = _mm512_madd52lo_epu64(zero, a, b);
  __m512i qp_lo = _mm512_madd52lo_epu64(zero, q, p);
  // Since r = a*b - q*p < 2p < 2^51, its low 52 bits equal r.
  __m512i r = _mm512_and_si512(_mm512_sub_epi64(ab_lo, qp_lo), mask);
  __mmask8 ge = _mm512_cmp_epu64_mask(r, p, _MM_CMPINT_NLT);
  return _mm512_mask_sub_epi64(r, ge, r, p);
}

// ---------------------------------------------------------------------------
// 16x32 AVX-512 Shoup (the 30-bit lane regime; representative of vector16c)
// Even 32-bit lanes are at low halves of 64-bit lanes; odd lanes in high halves.
// ---------------------------------------------------------------------------
static inline __m512i mul_vec16_p30(__m512i a, __m512i b, __m512i bsh,
                                    __m512i p) {
  __m512i a_e = a;                       // low 32 of each 64-bit lane
  __m512i a_o = _mm512_srli_epi64(a, 32); // high 32 of each 64-bit lane
  __m512i b_e = b;
  __m512i b_o = _mm512_srli_epi64(b, 32);
  __m512i s_e = bsh;
  __m512i s_o = _mm512_srli_epi64(bsh, 32);
  __m512i pe = _mm512_mul_epu32(a_e, b_e);
  __m512i po = _mm512_mul_epu32(a_o, b_o);
  __m512i qe = _mm512_srli_epi64(_mm512_mul_epu32(a_e, s_e), 32);
  __m512i qo = _mm512_srli_epi64(_mm512_mul_epu32(a_o, s_o), 32);
  // p is < 2^32; _mm512_mul_epu32(q, p) gives q*p in the 64-bit lane.
  __m512i re = _mm512_sub_epi64(pe, _mm512_mul_epu32(qe, p));
  __m512i ro = _mm512_sub_epi64(po, _mm512_mul_epu32(qo, p));
  __mmask8 ge_e = _mm512_cmp_epu64_mask(re, p, _MM_CMPINT_NLT);
  __mmask8 ge_o = _mm512_cmp_epu64_mask(ro, p, _MM_CMPINT_NLT);
  re = _mm512_mask_sub_epi64(re, ge_e, re, p);
  ro = _mm512_mask_sub_epi64(ro, ge_o, ro, p);
  // 64-bit lane j: low32 = even result, high32 = odd result.
  return _mm512_or_si512(_mm512_slli_epi64(ro, 32), re);
}

// ---------------------------------------------------------------------------
// Reference/correctness tests
// ---------------------------------------------------------------------------
template <typename F>
static size_t test_random(F fn, u64 p, int bits, size_t n, unsigned seed) {
  std::mt19937_64 rng(seed);
  std::vector<u64> a(n), b(n), out(n);
  for (size_t i = 0; i < n; ++i) {
    a[i] = rng() % p;
    b[i] = rng() % p;
  }
  fn(a, b, out);
  size_t bad = 0;
  for (size_t i = 0; i < n; ++i)
    if (out[i] != mul_ref(a[i], b[i], p)) ++bad;
  return bad;
}

static size_t test_vec16_p30(size_t n) {
  extern void run_vec16_p30(const std::vector<u64>&, const std::vector<u64>&,
                            std::vector<u64>&);
  std::mt19937_64 rng(0x1234);
  std::vector<u64> a(n), b(n);
  for (size_t i = 0; i < n; ++i) {
    a[i] = rng() % P30;
    b[i] = rng() % P30;
  }
  std::vector<u64> out(n);
  run_vec16_p30(a, b, out);
  size_t bad = 0;
  for (size_t i = 0; i < n; ++i)
    if (out[i] != mul_ref(a[i], b[i], P30)) ++bad;
  return bad;
}

// ---------------------------------------------------------------------------
// Benchmarks
// ---------------------------------------------------------------------------
struct BenchResult {
  double ns_per_elem;
  double melem_s;
  u64 checksum;
};

static u64 sink = 0;

static BenchResult bench_ifma(const std::vector<u64>& a_in,
                              const std::vector<u64>& b_in,
                              const std::vector<u64>& bsh_in, u64 p,
                              size_t passes) {
  size_t n = a_in.size();
  std::vector<u64> a = a_in, out(n);
  const u64* b = b_in.data();
  const u64* bsh = bsh_in.data();
  u64* ap = a.data();
  u64* op = out.data();
  __m512i pv = _mm512_set1_epi64((long long)p);
  auto run = [&]() {
    for (size_t pass = 0; pass < passes; ++pass) {
      for (size_t i = 0; i + 8 <= n; i += 8) {
        __m512i av = _mm512_loadu_si512((const void*)(ap + i));
        __m512i bv = _mm512_loadu_si512((const void*)(b + i));
        __m512i sv = _mm512_loadu_si512((const void*)(bsh + i));
        __m512i r = mul_ifma52(av, bv, sv, pv);
        _mm512_storeu_si512((void*)(op + i), r);
      }
      std::swap(ap, op);
    }
    u64 s = 0;
    for (size_t i = 0; i < n; ++i) s += ap[i];
    sink ^= s;
  };
  run(); // warmup
  auto t0 = std::chrono::steady_clock::now();
  run();
  auto t1 = std::chrono::steady_clock::now();
  double ns = std::chrono::duration<double, std::nano>(t1 - t0).count();
  return {ns / (double)(n * passes), (double)(n * passes) / ns * 1e9, sink};
}

static BenchResult bench_vec16(const std::vector<u64>& a_in,
                               const std::vector<u64>& b_in,
                               const std::vector<u64>& bsh_in,
                               size_t passes) {
  size_t n = a_in.size();
  std::vector<uint32_t> a(n), out(n), b(n), bsh(n);
  for (size_t i = 0; i < n; ++i) {
    a[i] = (uint32_t)a_in[i];
    b[i] = (uint32_t)b_in[i];
    bsh[i] = (uint32_t)bsh_in[i];
  }
  uint32_t* ap = a.data();
  uint32_t* op = out.data();
  const uint32_t* bp = b.data();
  const uint32_t* sp = bsh.data();
  // 64-bit lanes are needed for the unsigned compare/subtract of 64-bit
  // products; _mm512_mul_epu32 still uses the low 32 bits of each lane.
  __m512i pv = _mm512_set1_epi64((long long)P30);
  auto run = [&]() {
    for (size_t pass = 0; pass < passes; ++pass) {
      for (size_t i = 0; i + 16 <= n; i += 16) {
        __m512i av = _mm512_loadu_si512((const void*)(ap + i));
        __m512i bv = _mm512_loadu_si512((const void*)(bp + i));
        __m512i sv = _mm512_loadu_si512((const void*)(sp + i));
        __m512i r = mul_vec16_p30(av, bv, sv, pv);
        _mm512_storeu_si512((void*)(op + i), r);
      }
      std::swap(ap, op);
    }
    u64 s = 0;
    for (size_t i = 0; i < n; ++i) s += ap[i];
    sink ^= s;
  };
  run();
  auto t0 = std::chrono::steady_clock::now();
  run();
  auto t1 = std::chrono::steady_clock::now();
  double ns = std::chrono::duration<double, std::nano>(t1 - t0).count();
  return {ns / (double)(n * passes), (double)(n * passes) / ns * 1e9, sink};
}

static BenchResult bench_scalar(const std::vector<u64>& a_in,
                                const std::vector<u64>& b_in,
                                const std::vector<u64>& bsh_in, u64 p,
                                size_t passes) {
  size_t n = a_in.size();
  std::vector<u64> a = a_in, out(n);
  u64* ap = a.data();
  u64* op = out.data();
  const u64* bp = b_in.data();
  const u64* sp = bsh_in.data();
  auto run = [&]() {
    for (size_t pass = 0; pass < passes; ++pass) {
      for (size_t i = 0; i < n; ++i)
        op[i] = mul_shoup_scalar(ap[i], bp[i], sp[i], p);
      std::swap(ap, op);
    }
    u64 s = 0;
    for (size_t i = 0; i < n; ++i) s += ap[i];
    sink ^= s;
  };
  run();
  auto t0 = std::chrono::steady_clock::now();
  run();
  auto t1 = std::chrono::steady_clock::now();
  double ns = std::chrono::duration<double, std::nano>(t1 - t0).count();
  return {ns / (double)(n * passes), (double)(n * passes) / ns * 1e9, sink};
}

// vector16 correctness helper used by test_vec16_p30
void run_vec16_p30(const std::vector<u64>& a, const std::vector<u64>& b,
                   std::vector<u64>& out) {
  size_t n = a.size();
  std::vector<uint32_t> aa(n), bb(n), ss(n), oo(n);
  for (size_t i = 0; i < n; ++i) {
    aa[i] = (uint32_t)a[i];
    bb[i] = (uint32_t)b[i];
    ss[i] = (uint32_t)shoup32(b[i], P30);
  }
  __m512i pv = _mm512_set1_epi64((long long)P30);
  for (size_t i = 0; i + 16 <= n; i += 16) {
    __m512i av = _mm512_loadu_si512((const void*)(aa.data() + i));
    __m512i bv = _mm512_loadu_si512((const void*)(bb.data() + i));
    __m512i sv = _mm512_loadu_si512((const void*)(ss.data() + i));
    _mm512_storeu_si512((void*)(oo.data() + i), mul_vec16_p30(av, bv, sv, pv));
  }
  for (size_t i = 0; i < n; ++i) out[i] = oo[i];
}

int main(int argc, char** argv) {
  size_t N = argc > 1 ? (size_t)strtoull(argv[1], nullptr, 10) : 1024;
  size_t passes = argc > 2 ? (size_t)strtoull(argv[2], nullptr, 10) : 20000;
  if (N % 16) N += 16 - (N % 16);
  if (N < 32) N = 32;
  // sanity on the primes/conditions used in this microbenchmark
  if (P50 % (1ULL << 22) != 1 || P50 >= (1ULL << 50)) return 2;

  std::mt19937_64 rng(0xC0FFEE);
  std::vector<u64> a30(N), b30(N), sh30_32(N), sh30_52(N), a50(N), b50(N), sh50(N);
  for (size_t i = 0; i < N; ++i) {
    a30[i] = rng() % P30; b30[i] = rng() % P30;
    sh30_32[i] = shoup32(b30[i], P30);
    sh30_52[i] = shoup52(b30[i], P30);
    a50[i] = rng() % P50; b50[i] = rng() % P50; sh50[i] = shoup52(b50[i], P50);
  }

  // Correctness: 200k random pairs per path plus fixed boundary cases.
  size_t bad_v16 = test_vec16_p30(200000);
  // IFMA tests
  auto ifma_test = [&](u64 p, size_t n, unsigned seed) {
    std::mt19937_64 r(seed);
    std::vector<u64> a(n + 8), b(n + 8), out(n + 8, 0);
    for (size_t i = 0; i < n; ++i) { a[i] = r() % p; b[i] = r() % p; }
    std::vector<u64> sh(n + 8);
    for (size_t i = 0; i < n; ++i) sh[i] = shoup52(b[i], p);
    __m512i pv = _mm512_set1_epi64((long long)p);
    for (size_t i = 0; i < n; i += 8) {
      __m512i av = _mm512_loadu_si512((const void*)(a.data() + i));
      __m512i bv = _mm512_loadu_si512((const void*)(b.data() + i));
      __m512i sv = _mm512_loadu_si512((const void*)(sh.data() + i));
      _mm512_storeu_si512((void*)(out.data() + i), mul_ifma52(av, bv, sv, pv));
    }
    size_t bad = 0;
    for (size_t i = 0; i < n; ++i)
      if (out[i] != mul_ref(a[i], b[i], p)) ++bad;
    // boundary pairs in the first lanes
    u64 vals[] = {0, 1, 2, p - 1, p - 2, p / 2, p / 2 + 1, 3};
    for (int i = 0; i < 8; ++i) {
      u64 av0 = vals[i], bv0 = vals[(i + 3) % 8];
      __m512i av = _mm512_set1_epi64((long long)av0);
      __m512i bv = _mm512_set1_epi64((long long)bv0);
      __m512i sv = _mm512_set1_epi64((long long)shoup52(bv0, p));
      __m512i rr = mul_ifma52(av, bv, sv, pv);
      u64 got[8]; _mm512_storeu_si512((void*)got, rr);
      if (got[0] != mul_ref(av0, bv0, p)) ++bad;
    }
    return bad;
  };
  size_t bad_ifma30 = ifma_test(P30, 200000, 0xAA);
  size_t bad_ifma50 = ifma_test(P50, 200000, 0xBB);

  std::printf("ifma01 N=%zu passes=%zu NTT_prime_p50=%llu (p50 mod 2^22=%llu)\n",
              N, passes, (unsigned long long)P50,
              (unsigned long long)(P50 % (1ULL << 22)));
  std::printf("correctness: v16_p30_mismatch=%zu ifma_p30_mismatch=%zu ifma_p50_mismatch=%zu\n",
              bad_v16, bad_ifma30, bad_ifma50);

  auto print = [&](const char* name, BenchResult r) {
    std::printf("bench %-14s ns_per_elem=%.4f Melem_s=%.2f checksum=%llu\n",
                name, r.ns_per_elem, r.melem_s / 1e6, (unsigned long long)r.checksum);
  };
  print("v16_p30", bench_vec16(a30, b30, sh30_32, passes));
  print("ifma_p30", bench_ifma(a30, b30, sh30_52, P30, passes));
  print("ifma_p50", bench_ifma(a50, b50, sh50, P50, passes));
  print("scalar_p30", bench_scalar(a30, b30, sh30_52, P30, passes / 8));
  print("scalar_p50", bench_scalar(a50, b50, sh50, P50, passes / 8));
  return 0;
}
