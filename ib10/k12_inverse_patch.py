"""K12 isolated fusion of the final two inverse DIT layers and untwist.

All earlier layers, inputs, roots, tables and forward operations are unchanged.
Canonicalize each input lane before the new two-layer boundary so the Shoup
and add/sub operations have explicit canonical inputs. Four reductions suffice
for every uint32_t since 5*998244353 > 2**32. No promotion without oracle tests.
"""
from pathlib import Path
import sys
s=Path(sys.argv[1]).read_text()
def rep(a,b):
    global s
    assert s.count(a)==1,a
    s=s.replace(a,b)
a=s.index('static void dit_prefix(')
b=s.index('static void inverse_boundary(',a)
t=s[a:b]
assert t.count('z.n/2')==3
t=t.replace('z.n/2','limit')
t=t.replace('auto& p=*z.inverse_plan;size_t h=1;', '''auto& p=*z.inverse_plan;size_t h=1;
 const size_t limit=K12_FUSE ? z.n/4 : z.n/2;''')
# Existing 16-point initial block is valid even at n=64 (limit=16).
s=s[:a]+t+s[b:]
rep('template<bool profile> int run(',r'''
// K12: combine h=n/4 and h=n/2 DIT butterflies with final untwist.
// The workspace is read only during this boundary, all outputs are external.
static inline V8 k12canonical(V8 x){
 return canon(canon(canon(canon(x))));
}
static inline V8 k12add(V8 x,V8 y){return canon(_mm256_add_epi32(x,y));}
static inline V8 k12sub(V8 x,V8 y){
 return canon(_mm256_sub_epi32(_mm256_add_epi32(x,_mm256_set1_epi32(P)),y));
}
static void k12inverse(Bridge& z,std::vector<uint32_t>& buf,uint64_t* a){
 const size_t h=z.n/4;
 auto* p=z.inverse_plan.get();
 const auto* w=p->roots.get();const auto* q=p->quot.get();
 for(size_t j=0;j<h;j+=8){
  auto x0=k12canonical(load8(buf.data()+j));
  auto x1=shoup8(k12canonical(load8(buf.data()+h+j)),load8(w+h-1+j),load8(q+h-1+j));
  auto x2=k12canonical(load8(buf.data()+2*h+j));
  auto x3=shoup8(k12canonical(load8(buf.data()+3*h+j)),load8(w+h-1+j),load8(q+h-1+j));
  auto u0=k12add(x0,x1),u1=k12sub(x0,x1);
  auto u2=shoup8(k12add(x2,x3),load8(w+2*h-1+j),load8(q+2*h-1+j));
  auto u3=shoup8(k12sub(x2,x3),load8(w+3*h-1+j),load8(q+3*h-1+j));
  auto store=[&](size_t k,V8 v){
   output8(a+k,shoup8(v,load8(z.untwist.data()+k),load8(z.untwistq.data()+k)));
  };
  store(j,k12add(u0,u2));store(2*h+j,k12sub(u0,u2));
  store(h+j,k12add(u1,u3));store(3*h+j,k12sub(u1,u3));
 }
}
template<bool profile> int run(''')
rep('if constexpr(N03_FUSED)inverse_boundary(z,buf,a);',
    'if constexpr(K12_FUSE)k12inverse(z,buf,a);else if constexpr(N03_FUSED)inverse_boundary(z,buf,a);')
Path(sys.argv[2]).write_text(s)
