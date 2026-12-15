"""K3 isolated bridge derivative; pinned source anchors required."""
from pathlib import Path
import sys
src=Path(sys.argv[1]);out=Path(sys.argv[2]);s=src.read_text()
def rep(old,new):
    global s
    assert s.count(old)==1,old
    s=s.replace(old,new)
rep('template<bool profile> int run(',r'''
#ifndef K3_MODE
#define K3_MODE 0
#endif
// Identical low-word arithmetic to the AVX2 boundary, widened to 16 lanes.
// No changes to Plan, roots, or admissible residue ranges.
#if defined(__x86_64__)
__attribute__((target("avx512f"))) static inline __m512i k3canon(__m512i x){
 return _mm512_min_epu32(x,_mm512_sub_epi32(x,_mm512_set1_epi32(P)));
}
__attribute__((target("avx512f"))) static inline __m512i k3shoup(__m512i x,__m512i w,__m512i q){
 auto e=_mm512_srli_epi64(_mm512_mul_epu32(x,q),32);
 auto o=_mm512_srli_epi64(_mm512_mul_epu32(_mm512_srli_epi64(x,32),_mm512_srli_epi64(q,32)),32);
 auto hi=_mm512_or_si512(e,_mm512_slli_epi64(o,32));
 return k3canon(_mm512_sub_epi32(_mm512_mullo_epi32(x,w),_mm512_mullo_epi32(hi,_mm512_set1_epi32(P))));
}
__attribute__((target("avx512f"))) static inline void k3output(uint64_t* p,__m512i x){
 _mm512_storeu_si512(p,_mm512_cvtepu32_epi64(_mm512_castsi512_si256(x)));
 _mm512_storeu_si512(p+8,_mm512_cvtepu32_epi64(_mm512_extracti64x4_epi64(x,1)));
}
__attribute__((target("avx512f"))) static void k3inverse512(Bridge& z,uint64_t* a){
 const size_t h=z.n/2;auto p=z.inverse_plan.get();
 auto w=p->roots.get()+h-1,q=p->quot.get()+h-1;
 for(size_t j=0;j<h;j+=16){
  auto x=_mm512_loadu_si512(z.buf.data()+j);
  auto y=k3shoup(_mm512_loadu_si512(z.buf.data()+h+j),_mm512_loadu_si512(w+j),_mm512_loadu_si512(q+j));
  auto u=k3canon(_mm512_add_epi32(x,y));
  auto v=k3canon(_mm512_sub_epi32(_mm512_add_epi32(x,_mm512_set1_epi32(P)),y));
  k3output(a+j,k3shoup(u,_mm512_loadu_si512(z.untwist.data()+j),_mm512_loadu_si512(z.untwistq.data()+j)));
  k3output(a+h+j,k3shoup(v,_mm512_loadu_si512(z.untwist.data()+h+j),_mm512_loadu_si512(z.untwistq.data()+h+j)));
 }
}
#endif
template<bool profile> int run(''')
rep('if constexpr(N03_FUSED)dit_prefix(z);else z.inverse_plan->dit(z.buf,1);','if constexpr(K3_MODE==2)z.inverse_plan->dit(z.buf,1);else if constexpr(N03_FUSED)dit_prefix(z);else z.inverse_plan->dit(z.buf,1);')
rep('if constexpr(N03_FUSED)inverse_boundary(z,a);','''if constexpr(K3_MODE==2)inverse_separate(z,a);
  else if constexpr(K3_MODE==1){
#if defined(__x86_64__)
   if(__builtin_cpu_supports("avx512f"))k3inverse512(z,a);else inverse_boundary(z,a);
#else
   inverse_boundary(z,a);
#endif
  }
  else if constexpr(N03_FUSED)inverse_boundary(z,a);''')
out.write_text(s)
