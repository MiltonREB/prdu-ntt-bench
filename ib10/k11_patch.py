"""K11: fast-path ablations for small sizes and the inverse DIT prefix.

K11_NOCHECK=1   skip the input bounds check in input8 (caller promises inputs < P).
K11_NOBLOCK16=1 skip the fused AVX-512 block16 prefix in dit_prefix and start the
                inverse DIT schedule from h=1 using the per-stage path.
K11_NOCHECK=2   additionally skip conversion? (not implemented; value 1 only)

All arithmetic and plan tables are unchanged; exactness is checked against the
frozen oracle by the native benchmark.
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
        raise RuntimeError(f'expected 1 occurrence, found {got}: {old[:80]!r}')
    s = s.replace(old, new)


rep('#ifndef K5_SHARED\n#define K5_SHARED 0\n#endif',
    '#ifndef K5_SHARED\n#define K5_SHARED 0\n#endif\n'
    '#ifndef K11_NOCHECK\n#define K11_NOCHECK 0\n#endif\n'
    '#ifndef K11_NOBLOCK16\n#define K11_NOBLOCK16 0\n#endif')

# Input validation block inside input8.
old = (' const auto sign=_mm256_set1_epi64x(INT64_MIN),lim=_mm256_xor_si256(_mm256_set1_epi64x(P-1),sign);\n'
       ' auto bad=_mm256_or_si256(_mm256_cmpgt_epi64(_mm256_xor_si256(a,sign),lim),_mm256_cmpgt_epi64(_mm256_xor_si256(b,sign),lim));\n'
       ' if(_mm256_movemask_epi8(bad))return false;\n')
new = ('#if !K11_NOCHECK\n'
       ' const auto sign=_mm256_set1_epi64x(INT64_MIN),lim=_mm256_xor_si256(_mm256_set1_epi64x(P-1),sign);\n'
       ' auto bad=_mm256_or_si256(_mm256_cmpgt_epi64(_mm256_xor_si256(a,sign),lim),_mm256_cmpgt_epi64(_mm256_xor_si256(b,sign),lim));\n'
       ' if(_mm256_movemask_epi8(bad))return false;\n'
       '#endif\n')
rep(old, new)

# AVX-512 block16 prefix. Note K4 (if applied) does not touch these lines.
old2 = (' if(!force_avx2 && z.n>=32 && p.simd && __builtin_cpu_supports("avx512f")){\n'
        '  h512::block16<false>(buf.data(),z.n,p.roots.get(),p.quot.get());h=16;\n'
        ' }\n')
new2 = ('#if !K11_NOBLOCK16\n'
        ' if(!force_avx2 && z.n>=32 && p.simd && __builtin_cpu_supports("avx512f")){\n'
        '  h512::block16<false>(buf.data(),z.n,p.roots.get(),p.quot.get());h=16;\n'
        ' }\n'
        '#endif\n')
rep(old2, new2)

out.write_text(s)
print(f'k11_patch: wrote {out} ({len(s)} bytes)')
