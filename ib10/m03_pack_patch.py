"""M03: packed boundary factors for AVX2, generated derivative only.
Mode 0: original. Mode 1: inverse packed. Mode 2: both boundaries packed.
All original tables remain available: explicitly measure the added bytes.
"""
import sys
from pathlib import Path
s=Path(sys.argv[1]).read_text()
def rep(a,b):
 global s
 assert s.count(a)==1,a
 s=s.replace(a,b)
rep('namespace bridge_exp {','''#ifndef M03_MODE
#define M03_MODE 0
#endif
static_assert(M03_MODE>=0 && M03_MODE<=2,"M03 mode");
namespace bridge_exp {''')
rep(' bool identity=false;',' std::vector<uint32_t> m03_fwd,m03_inv;\n bool identity=false;')
rep(' size_t index(size_t i) const {',''' void m03_pack(bool inv){
  if((inv && M03_MODE==0)||(!inv && M03_MODE!=2))return;
  auto& dst=inv?m03_inv:m03_fwd;
  if(!dst.empty())return;
  const size_t h=n/2;
  auto* pl=inv?inverse_plan.get():plan.get();
  const auto& t=inv?untwist:twist;
  const auto& tq=inv?untwistq:twistq;
  dst.resize(6*h);
  for(size_t j=0;j<h;j+=8){
   auto* d=dst.data()+6*j;
   for(size_t k=0;k<8;k++){
    d[k]=t[j+k];d[8+k]=tq[j+k];
    d[16+k]=t[h+j+k];d[24+k]=tq[h+j+k];
    d[32+k]=pl->roots.get()[h-1+j+k];
    d[40+k]=pl->quot.get()[h-1+j+k];
   }
  }
 }
 size_t index(size_t i) const {''')
rep('  }\n }\n void m03_pack(bool inv){','  }\n  if constexpr(M03_MODE!=0)m03_pack(inv);\n }\n void m03_pack(bool inv){')
rep('perm.capacity()+twistq.capacity()+untwistq.capacity()','perm.capacity()+twistq.capacity()+untwistq.capacity()+m03_fwd.capacity()+m03_inv.capacity()')
rep('static bool forward_boundary(Bridge& z,std::vector<uint32_t>& buf,const uint64_t* a){','''static bool forward_boundary(Bridge& z,std::vector<uint32_t>& buf,const uint64_t* a){
 if constexpr(M03_MODE==2){
  const size_t h=z.n/2;
  for(size_t j=0;j<h;j+=8){
   const auto* d=z.m03_fwd.data()+6*j;
   V8 x,y;if(!input8(a+j,x)||!input8(a+h+j,y))return false;
   x=shoup8(x,load8(d),load8(d+8));
   y=shoup8(y,load8(d+16),load8(d+24));
   save8(buf.data()+j,canon(_mm256_add_epi32(x,y)));
   save8(buf.data()+h+j,shoup8(canon(_mm256_sub_epi32(_mm256_add_epi32(x,_mm256_set1_epi32(P)),y)),load8(d+32),load8(d+40)));
  }
  return true;
 }''')
rep('static void inverse_boundary(Bridge& z,std::vector<uint32_t>& buf,uint64_t* a){','''static void inverse_boundary(Bridge& z,std::vector<uint32_t>& buf,uint64_t* a){
 if constexpr(M03_MODE!=0){
  const size_t h=z.n/2;
  for(size_t j=0;j<h;j+=8){
   const auto* d=z.m03_inv.data()+6*j;
   auto x=load8(buf.data()+j),y=shoup8(load8(buf.data()+h+j),load8(d+32),load8(d+40));
   auto u=canon(_mm256_add_epi32(x,y)),v=canon(_mm256_sub_epi32(_mm256_add_epi32(x,_mm256_set1_epi32(P)),y));
   output8(a+j,shoup8(u,load8(d),load8(d+8)));
   output8(a+h+j,shoup8(v,load8(d+16),load8(d+24)));
  }
  return;
 }''')
Path(sys.argv[2]).write_text(s)
