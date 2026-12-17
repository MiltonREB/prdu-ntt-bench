from pathlib import Path
p=Path("deps/n0921root.inc")
s=p.read_text()
assert s.count("static bool force_avx2=false;")==1
p.write_text(s.replace("static bool force_avx2=false;", """static const bool force_avx2 =
#if K11_FORCE_AVX2
true;
#else
!(__builtin_cpu_supports("avx512ifma") && __builtin_cpu_supports("avx512f"));
#endif"""))
p=Path("fused.cpp")
s=p.read_text()
i=s.index(" #if K11_FORCE_AVX2",s.index('extern "C" void* d_create'))
j=s.index(" omp_set_dynamic",i)
assert s[i:j].count("force_avx2=")==2
p.write_text((s[:i]+s[j:]).replace('#include "n0921root.inc"','#include "deps/n0921root.inc"'))
