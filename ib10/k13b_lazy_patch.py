"""K13b: compare canonical and lazy register-resident inverse DIT prefixes.
Preserve the original block16 as mode 0. Candidate uses canonical AVX512F
Shoup butterflies, permute-XOR partner lanes and masks. No change to forward,
root tables, external validation, scale or untwist. Only runs on native
AVX512 dispatch; no replacement on AVX2.
"""
import sys
from pathlib import Path
s=Path(sys.argv[1]).read_text()
anchor='static void dit_prefix(Bridge& z,std::vector<uint32_t>& buf){'
assert s.count(anchor)==1
s=s.replace(anchor,r'''
#ifndef K13_MODE
#define K13_MODE 0
#endif
#if defined(__x86_64__)
__attribute__((target("avx512f"))) static inline __m512i k13canon(__m512i x){
 return _mm512_min_epu32(x,_mm512_sub_epi32(x,_mm512_set1_epi32(P)));
}
__attribute__((target("avx512f"))) static inline __m512i k13shoup(__m512i x,__m512i w,__m512i q){
 auto e=_mm512_srli_epi64(_mm512_mul_epu32(x,q),32);
 auto o=_mm512_srli_epi64(_mm512_mul_epu32(_mm512_srli_epi64(x,32),_mm512_srli_epi64(q,32)),32);
 auto hi=_mm512_or_si512(e,_mm512_slli_epi64(o,32));
 auto r=_mm512_sub_epi32(_mm512_mullo_epi32(x,w),_mm512_mullo_epi32(hi,_mm512_set1_epi32(P)));
 if constexpr(K13_MODE==2)return r;
 return k13canon(r);
}
template<int H>
__attribute__((target("avx512f"))) static inline __m512i k13stage(__m512i x,__m512i ix,__m512i w,__m512i q){
 constexpr __mmask16 upper=H==1?0xaaaa:H==2?0xcccc:H==4?0xf0f0:0xff00;
 // Upper half of each butterfly multiplied by its twiddle.
 if constexpr(H!=1)x=_mm512_mask_mov_epi32(x,upper,k13shoup(x,w,q));
 auto other=_mm512_permutexvar_epi32(ix,x);
 if constexpr(K13_MODE==2){
  // Invariant: x and the Shoup product are in [0,2P).
  // For canonical w and q=floor(w*2^32/P), the raw Shoup residue
  // is in [0,2P) for any x<2^32. Sums and biased differences are
  // below 4P; unsigned 32-bit wrap is excluded for those operations.
  static_assert(4ULL*P < (1ULL<<32),"lazy butterfly bound");
  const auto two=_mm512_set1_epi32(2*P);
  auto sum=_mm512_add_epi32(x,other);
  auto y=_mm512_mask_sub_epi32(sum,upper,_mm512_add_epi32(other,two),x);
  return _mm512_min_epu32(y,_mm512_sub_epi32(y,two));
 }
 auto u=k13canon(_mm512_add_epi32(x,other));
 auto v=k13canon(_mm512_sub_epi32(_mm512_add_epi32(other,_mm512_set1_epi32(P)),x));
 return _mm512_mask_blend_epi32(upper,u,v);
}
__attribute__((target("avx512f"))) static void k13block16(uint32_t* data,size_t n,const uint32_t* roots,const uint32_t* quot){
 alignas(64) uint32_t ix[4][16],w[4][16],q[4][16];
 for(unsigned stage=0;stage<4;++stage){
  unsigned h=1u<<stage;
  for(unsigned j=0;j<16;++j){
   ix[stage][j]=j^h;
   w[stage][j]=roots[h-1+(j&(h-1))];
   q[stage][j]=quot[h-1+(j&(h-1))];
  }
 }
 const auto i0=_mm512_load_si512(ix[0]),i1=_mm512_load_si512(ix[1]),i2=_mm512_load_si512(ix[2]),i3=_mm512_load_si512(ix[3]);
 const auto w1=_mm512_load_si512(w[1]),w2=_mm512_load_si512(w[2]),w3=_mm512_load_si512(w[3]);
 const auto q1=_mm512_load_si512(q[1]),q2=_mm512_load_si512(q[2]),q3=_mm512_load_si512(q[3]);
 for(size_t j=0;j<n;j+=16){
  auto x=_mm512_loadu_si512(data+j);
  x=k13stage<1>(x,i0,i0,i0);
  x=k13stage<2>(x,i1,w1,q1);
  x=k13stage<4>(x,i2,w2,q2);
  x=k13stage<8>(x,i3,w3,q3);
  if constexpr(K13_MODE==2)x=k13canon(x);
  _mm512_storeu_si512(data+j,x);
 }
}
#endif
'''+anchor)
old='h512::block16<false>(buf.data(),z.n,p.roots.get(),p.quot.get());h=16;'
assert s.count(old)==1
s=s.replace(old,'''if constexpr(K13_MODE!=0)k13block16(buf.data(),z.n,p.roots.get(),p.quot.get());
  else h512::block16<false>(buf.data(),z.n,p.roots.get(),p.quot.get());
  h=16;''')
# Track actual prefix executions separately from ISA selection, without timing instrumentation.
s=s.replace('namespace bridge_exp {','namespace bridge_exp {\nstatic thread_local uint64_t k13_hits=0;')
s=s.replace('if constexpr(K13_MODE!=0)k13block16(buf.data(),z.n,p.roots.get(),p.quot.get());','if constexpr(K13_MODE!=0){++k13_hits;k13block16(buf.data(),z.n,p.roots.get(),p.quot.get());}')
s+='\nextern "C" uint64_t d_k13_hits() noexcept {return bridge_exp::k13_hits;}\n'
Path(sys.argv[2]).write_text(s)
