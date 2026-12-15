"""K12: per-stage profiler for the rooted K4 radix-2 bridge.

Adds d_profile_stages(handle, a, inv, out, maxpairs): out[0] = pair count,
out[1+2*i] = label, out[2+2*i] = ns. Labels: -1 forward_boundary,
-2 export_spectrum, -3 import_spectrum, -4 inverse_boundary, -5 block16,
h > 0 = stage with half-length h (or radix-4 group h).
Applied after k4_patch + k5_patch; compile with -DK4_MODE=2 and K5_SHARED=0.
"""
from pathlib import Path
import sys

src = Path(sys.argv[1])
out = Path(sys.argv[2])
s = src.read_text()

anchor = 'extern "C" void* d_create(uint64_t n,uint64_t p,uint64_t r) noexcept {'
got = s.count(anchor)
if got != 1:
    raise RuntimeError(f'create anchor count {got}')

code = r'''
extern "C" int d_profile_stages(void* hh, uint64_t* a, int inv, uint64_t* out, int maxpairs) noexcept {
 try {
  if (!hh || !a || !out || maxpairs < 0) return 1;
  using namespace bridge_exp;
  auto& z = *static_cast<Bridge*>(hh);
  long long cnt = 0;
  auto push = [&](long long label, long long ns) {
   if (cnt < maxpairs) { out[1 + 2 * cnt] = uint64_t(label); out[2 + 2 * cnt] = uint64_t(ns); ++cnt; }
  };
  auto now = []() { return Clock::now(); };
  z.ensure(inv != 0);
  if (!inv) {
   auto t = now(); if (!forward_boundary(z, z.buf, a)) return 2; push(-1, elapsed(t, now()));
   auto& p = *z.plan;
   size_t len = z.n / 2; unsigned k = 0; for (size_t x = len; x > 1; x >>= 1) ++k;
   if (k & 1) { t = now(); p.stage(z.buf, len / 2, true, false, 1); len /= 2; push(len * 2, elapsed(t, now())); }
#if AVX
   if (!force_avx2 && z.n >= 32 && p.simd && __builtin_cpu_supports("avx512f")) {
    for (; len > 16; len /= 4) { t = now(); p.stage(z.buf, len / 4, true, true, 1); push(len / 4, elapsed(t, now())); }
    if (len == 16) { t = now(); h512::block16<true>(z.buf.data(), z.n, p.roots.get(), p.quot.get()); push(-5, elapsed(t, now())); len = 0; }
   }
#endif
   for (; len >= 4; len /= 4) { t = now(); p.stage(z.buf, len / 4, true, true, 1); push(len / 4, elapsed(t, now())); }
   t = now(); export_spectrum(z, z.buf, a); push(-2, elapsed(t, now()));
  } else {
   auto t = now(); if (!import_spectrum(z, z.buf, a)) return 2; push(-3, elapsed(t, now()));
   auto& p = *z.inverse_plan; size_t h = 1;
#if AVX
   if (!force_avx2 && z.n >= 32 && p.simd && __builtin_cpu_supports("avx512f")) {
    t = now(); h512::block16<false>(z.buf.data(), z.n, p.roots.get(), p.quot.get()); push(-5, elapsed(t, now())); h = 16;
   }
#endif
   while (h < z.n / 2) { t = now(); p.stage(z.buf, h, false, false, 1); push(h, elapsed(t, now())); h *= 2; }
   t = now(); inverse_boundary(z, z.buf, a); push(-4, elapsed(t, now()));
  }
  out[0] = uint64_t(cnt);
  return 0;
 } catch (...) { return 3; }
}

'''
s = s.replace(anchor, code + anchor, 1)
out.write_text(s)
print(f'k12_patch: wrote {out} ({len(s)} bytes)')
