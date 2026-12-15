"""M02: cache-local prefix of the inverse DIT, isolated AVX2 candidate.
Each tile completes the first log2(tile) radix-2 layers before the next tile.
Subsequent layers retain K5's original grouped schedule. No root or ABI change.
"""
import sys
from pathlib import Path
s=Path(sys.argv[1]).read_text()
anchor='static void dit_prefix(Bridge& z,std::vector<uint32_t>& buf){'
assert s.count(anchor)==1
s=s.replace(anchor,r'''
#ifndef M02_TILE
#define M02_TILE 0
#endif
// Canonical butterflies, with Shoup multiplication using the existing tables.
static inline uint32_t m02mul(uint32_t x,uint32_t w,uint32_t q){
 uint32_t y=uint32_t(uint64_t(x)*w)-uint32_t((uint64_t(x)*q>>32)*P);
 return y>=P?y-P:y;
}
static size_t m02prefix(Bridge& z,std::vector<uint32_t>& buf){
 const size_t tile=std::min(size_t(M02_TILE),z.n/2);
 auto& p=*z.inverse_plan;
 const auto* w=p.roots.get();const auto* q=p.quot.get();
 // The checked import_spectrum has produced canonical uint32_t residues.
 // Each butterfly below maintains that invariant.
 for(size_t off=0;off<z.n;off+=tile){
  for(size_t h=1;h<tile;h*=2){
   for(size_t k=off;k<off+tile;k+=2*h){
    if(h<8){
     for(size_t j=0;j<h;++j){
      uint32_t x=buf[k+j],y=m02mul(buf[k+h+j],w[h-1+j],q[h-1+j]);
      uint32_t u=x+y,v=x+P-y;
      buf[k+j]=u>=P?u-P:u;buf[k+h+j]=v>=P?v-P:v;
     }
    }else{
     for(size_t j=0;j<h;j+=8){
      auto x=load8(buf.data()+k+j);
      auto y=shoup8(load8(buf.data()+k+h+j),load8(w+h-1+j),load8(q+h-1+j));
      save8(buf.data()+k+j,canon(_mm256_add_epi32(x,y)));
      save8(buf.data()+k+h+j,canon(_mm256_sub_epi32(_mm256_add_epi32(x,_mm256_set1_epi32(P)),y)));
     }
    }
   }
  }
 }
 return tile;
}
'''+anchor)
old='auto& p=*z.inverse_plan;size_t h=1;'
assert s.count(old)==1
s=s.replace(old,old+r'''
#if M02_TILE > 0
 static_assert((M02_TILE & (M02_TILE-1))==0,"tile must be power of two");
 static_assert(K11_FORCE_AVX2 && K4_MODE==0,"M02 only on original AVX2 schedule");
 h=m02prefix(z,buf);
#endif
''')
# Force_avx2 already excludes the historical AVX512 prefix.
Path(sys.argv[2]).write_text(s)
