"""M01: instantiate existing checked boundary and run functions for uint32_t.
No changes to Plan, factors, validation policy, stage ordering or historical ABI.
"""
from pathlib import Path
import sys
s=Path(sys.argv[1]).read_text()
def rep(a,b):
 global s
 assert s.count(a)==1,a
 s=s.replace(a,b)
anchor='// Separate AVX2 twist and untwist; retain the original full DIF/DIT schedule.'
rep(anchor,'''// Narrow API: unsigned canonical validation, no packing/unpacking.
static inline bool input8(const uint32_t* p,V8& result){
 result=load8(p);
 const auto sign=_mm256_set1_epi32(INT32_MIN);
 const auto lim=_mm256_xor_si256(_mm256_set1_epi32(P-1),sign);
 auto bad=_mm256_cmpgt_epi32(_mm256_xor_si256(result,sign),lim);
 return _mm256_movemask_epi8(bad)==0;
}
static inline void output8(uint32_t* p,V8 a){save8(p,a);}
'''+anchor)
for name in ('forward_separate','import_spectrum','forward_boundary'):
 rep('static bool '+name+'(Bridge& z,std::vector<uint32_t>& buf,const uint64_t* a)',
     'template<class Word> static bool '+name+'(Bridge& z,std::vector<uint32_t>& buf,const Word* a)')
for name in ('inverse_separate','export_spectrum','inverse_boundary'):
 rep('static void '+name+'(Bridge& z,std::vector<uint32_t>& buf,uint64_t* a)',
     'template<class Word> static void '+name+'(Bridge& z,std::vector<uint32_t>& buf,Word* a)')
rep('template<bool profile> int run(Bridge& z,uint64_t* a,int inv,uint64_t* ns)',
    'template<bool profile,class Word> int run(Bridge& z,Word* a,int inv,uint64_t* ns)')
# Preserve existing ABI and add narrow entry point.
s+='''
extern "C" int d_run32(void* h,uint32_t* a,int inv) noexcept {try{
 if(!h||!a||(inv!=0&&inv!=1))return 1;
 return bridge_exp::run<false>(*static_cast<bridge_exp::Bridge*>(h),a,inv,nullptr);
}catch(...){return 3;}}
'''
Path(sys.argv[2]).write_text(s)
