#if K13_MODE != 0
#error "Pointwise test requires canonical K13"
#endif
// For 0 <= x < 2^32 and q=floor(v*2^32/P), x*v/P-x*q/2^32 < 1.
// Thus the Shoup remainder lies in [0,2P), even with raw x.
__attribute__((target("avx512f"))) static void point16(uint32_t* x,const uint32_t* y,size_t n){
 const auto c=_mm512_set1_epi32(1299317818),p=_mm512_set1_epi32(P);
 for(size_t j=0;j<n;j+=16){
  auto v=_mm512_loadu_si512(y+j);
  v=_mm512_min_epu32(v,_mm512_sub_epi32(v,_mm512_set1_epi32(int(4u*P))));
  v=_mm512_min_epu32(v,_mm512_sub_epi32(v,_mm512_set1_epi32(2u*P)));
  v=k13canon(v);
  auto even=_mm512_srli_epi64(_mm512_mul_epu32(v,c),32);
  auto odd=_mm512_mul_epu32(_mm512_srli_epi64(v,32),c);
  auto q=_mm512_add_epi32(_mm512_slli_epi32(v,2),_mm512_mask_blend_epi32(0xaaaa,even,odd));
  auto rem=_mm512_sub_epi32(_mm512_setzero_si512(),_mm512_mullo_epi32(q,p));
  q=_mm512_mask_add_epi32(q,_mm512_cmpge_epu32_mask(rem,p),q,_mm512_set1_epi32(1));
  _mm512_storeu_si512(x+j,k13shoup(_mm512_loadu_si512(x+j),v,q));
 }
}
