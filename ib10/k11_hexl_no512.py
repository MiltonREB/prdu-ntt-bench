"""Disable only the AVX512 build probes and native compiler AVX512 emission."""
from pathlib import Path
import sys
root=Path(sys.argv[1])
p=root/'CMakeLists.txt'
s=p.read_text()
for name,flag in [('dq','DQ'),('ifma','IFMA'),('vbmi2','VBMI2')]:
    old='hexl_check_compile_flag("${HEXL_CMAKE_PATH}/test-avx512'+name+'.cpp" HEXL_HAS_AVX512'+flag+')'
    assert s.count(old)==1,old
    s=s.replace(old,'set(HEXL_HAS_AVX512'+flag+' OFF)')
p.write_text(s)
p=root/'hexl/CMakeLists.txt'
s=p.read_text()
old='-march=native -O3'
assert s.count(old)==1
s=s.replace(old,'-march=native -mno-avx512f -mno-avx512dq -mno-avx512ifma -mno-avx512vbmi2 -O3')
p.write_text(s)
