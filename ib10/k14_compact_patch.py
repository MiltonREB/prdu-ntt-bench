"""K14: exact on-demand Shoup quotient reconstruction in AVX2.
Mode 0: historical boundary tables; 1: omit inverse quotient table;
2: omit both quotient tables. Plan roots/quotients are unchanged.
"""
from pathlib import Path
import sys
s=Path(sys.argv[1]).read_text()
def rep(a,b,n=1):
 global s
 assert s.count(a)==n,(a,s.count(a),n)
 s=s.replace(a,b)
rep('namespace bridge_exp {','''#ifndef K14_MODE
#define K14_MODE 0
#endif
static_assert(K14_MODE>=0 && K14_MODE<=2,"K14 mode");
namespace bridge_exp {''')
rep('q.resize(n);for(size_t j=0;j<n;++j)q[j]=(uint64_t(t[j])<<32)/P;', '''if(!(K14_MODE==2 || (K14_MODE==1 && inv))){
       q.resize(n);for(size_t j=0;j<n;++j)q[j]=(uint64_t(t[j])<<32)/P;
      }''')
anchor='static inline V8 canon(V8 x)'
rep(anchor,r'''// M=floor(2^64/P), C=M-4*2^32. For w<P,
// q0=floor(w*M/2^32) is either q or q-1, where q=floor(w*2^32/P).
// The exact residual is below 2P<2^32; its low word is -q0*P.
// Thus a single correction gives the exact historical quotient.
static_assert(P==998244353u,"K14 constants only valid for the pinned modulus");
static_assert(2ULL*P < (1ULL<<32),"K14 remainder bound");
static inline V8 k14quot(V8 w){
 const auto c=_mm256_set1_epi32(1299317818);
 const auto e=_mm256_srli_epi64(_mm256_mul_epu32(w,c),32);
 const auto o=_mm256_srli_epi64(_mm256_mul_epu32(_mm256_srli_epi64(w,32),c),32);
 auto high=_mm256_or_si256(e,_mm256_slli_epi64(o,32));
 auto q0=_mm256_add_epi32(_mm256_slli_epi32(w,2),high);
 auto rem=_mm256_sub_epi32(_mm256_setzero_si256(),_mm256_mullo_epi32(q0,_mm256_set1_epi32(P)));
 auto sign=_mm256_set1_epi32(INT32_MIN);
 auto mask=_mm256_cmpgt_epi32(_mm256_xor_si256(rem,sign),_mm256_xor_si256(_mm256_set1_epi32(P-1),sign));
 return _mm256_sub_epi32(q0,mask);
}
template<bool inverse>
static inline V8 k14factor_q(const std::vector<uint32_t>& w,const std::vector<uint32_t>& q,size_t j){
 if constexpr(K14_MODE==2 || (K14_MODE==1 && inverse))return k14quot(load8(w.data()+j));
 else return load8(q.data()+j);
}
'''+anchor)
# Replace only boundary-factor quotient loads; Plan stage quotients remain unchanged.
for name,inv in [('twist','false'),('untwist','true')]:
 for idx in ('j','h+j'):
  old=f'load8(z.{name}q.data()+{idx})'
  n=s.count(old)
  assert n>=1,old
  s=s.replace(old,f'k14factor_q<{inv}>(z.{name},z.{name}q,{idx})')
s+=r'''
// Full-domain exhaustive quotient comparison using the same vector function.
extern "C" uint64_t d_k14_verify_quotients() noexcept {
 alignas(32) uint32_t a[8],b[8];
 for(uint64_t j=0;j<P;j+=8){
  for(unsigned k=0;k<8;k++)a[k]=(j+k<P)?uint32_t(j+k):0;
  bridge_exp::save8(b,bridge_exp::k14quot(bridge_exp::load8(a)));
  for(unsigned k=0;k<8 && j+k<P;k++)
   if(b[k]!=(uint64_t(a[k])<<32)/P)return j+k+1;
 }
 return 0;
}
'''
Path(sys.argv[2]).write_text(s)
