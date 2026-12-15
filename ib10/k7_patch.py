"""K7: AVX2-only and size-threshold ablations of the rooted K5 bridge.

The pinned Plan selects AVX-512-IFMA interior stages when the CPU supports
them. This patch lets an arm force the AVX2 interior path globally
(-DK7_AVX2=1) or below a size threshold (-DK7_THRESHOLD=<n>). Plan tables,
roots and exact arithmetic are unchanged.
"""
from pathlib import Path
import sys

src = Path(sys.argv[1])
out = Path(sys.argv[2])
s = src.read_text()


def rep(old, new):
    global s
    got = s.count(old)
    if got != 1:
        raise RuntimeError(f'expected 1 occurrence of {old!r}, found {got}')
    s = s.replace(old, new)


rep('#ifndef K5_SHARED\n#define K5_SHARED 0\n#endif',
    '#ifndef K5_SHARED\n#define K5_SHARED 0\n#endif\n'
    '#ifndef K7_AVX2\n#define K7_AVX2 0\n#endif\n'
    '#ifndef K7_THRESHOLD\n#define K7_THRESHOLD 0\n#endif')

rep('force_avx2=!(__builtin_cpu_supports("avx512ifma")&&__builtin_cpu_supports("avx512f"));omp_set_dynamic(0);',
    'force_avx2=!(__builtin_cpu_supports("avx512ifma")&&__builtin_cpu_supports("avx512f"));\n'
    '#if K7_AVX2\n'
    ' force_avx2=true;\n'
    '#endif\n'
    '#if K7_THRESHOLD > 0\n'
    ' if(n < K7_THRESHOLD)force_avx2=true;\n'
    '#endif\n'
    ' omp_set_dynamic(0);')

out.write_text(s)
print(f'k7_patch: wrote {out} ({len(s)} bytes)')
