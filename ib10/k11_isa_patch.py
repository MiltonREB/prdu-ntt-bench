"""K11: controlled ISA selection on experimental copies only."""
import sys
from pathlib import Path
s=Path(sys.argv[1]).read_text()
old='force_avx2=!(__builtin_cpu_supports("avx512ifma")&&__builtin_cpu_supports("avx512f"));'
assert s.count(old)==1
s=s.replace(old,'''#if K11_FORCE_AVX2
 force_avx2=true;
#else
 force_avx2=!(__builtin_cpu_supports("avx512ifma")&&__builtin_cpu_supports("avx512f"));
#endif
 ''')
s+='''
extern "C" int d_k11_isa() noexcept {
 return force_avx2 ? 2 : 512;
}
'''
Path(sys.argv[2]).write_text(s)
