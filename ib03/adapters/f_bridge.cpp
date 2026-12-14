// IB01.9 bridge with real historical Plan, never a fixture.
#include "common.hpp"
#include <algorithm>
#include <vector>
#include <memory>
#include <omp.h>
#include <sched.h>
#include "n0921e.inc"
namespace ib9 {
static size_t reverse_bits(size_t x,unsigned k){size_t y=0;while(k--){y=(y<<1)|(x&1);x>>=1;}return y;}
struct Bridge {
 size_t n; uint64_t p,r; std::unique_ptr<::Plan> plan;
 std::vector<uint32_t> buf,twist,untwist,perm;
 Bridge(size_t N,uint64_t q,uint64_t root):n(N),p(q),r(root),buf(n),twist(n),untwist(n),perm(n){
  auto omega=::power(3,(p-1)/n,p),want=r*r%p;uint64_t x=1;size_t k=0;
  for(;k<n && x!=want;++k)x=x*omega%p;
  if(k==n || !(k&1))throw std::invalid_argument("root mapping");
  unsigned bits=0;for(size_t m=n;m>1;m>>=1)++bits;
  for(size_t j=0;j<n;++j)perm[reverse_bits(j,bits)]=reverse_bits((j*k)&(n-1),bits);
  auto ri=::power(r,p-2,p),ni=::power(n,p-2,p);twist[0]=1;untwist[0]=ni;
  for(size_t j=1;j<n;++j){twist[j]=uint64_t(twist[j-1])*r%p;untwist[j]=uint64_t(untwist[j-1])*ri%p;}
  plan=std::make_unique<::Plan>(n,1);
 }
};
}
extern "C" void* d_create(uint64_t n,uint64_t p,uint64_t r) noexcept {try{
 validate(n,p,r);if(n<64||p!=P||!__builtin_cpu_supports("avx2"))return nullptr;
 cpu_set_t mask;CPU_ZERO(&mask);if(sched_getaffinity(0,sizeof(mask),&mask)||CPU_COUNT(&mask)<1)return nullptr;
 force_avx2=!(__builtin_cpu_supports("avx512ifma")&&__builtin_cpu_supports("avx512f"));omp_set_dynamic(0);
 return new ib9::Bridge(n,p,r);
}catch(...){return nullptr;}}
extern "C" int d_run(void* h,uint64_t* a,int inv) noexcept {try{
 if(!h||!a||(inv!=0&&inv!=1))return 1;
 auto& z=*static_cast<ib9::Bridge*>(h);auto n=z.n,p=z.p;
 for(size_t i=0;i<n;++i)if(a[i]>=p)return 2;
 if(!inv){
  for(size_t i=0;i<n;++i)z.buf[i]=a[i]*z.twist[i]%p;
  z.plan->dif(z.buf,1);
  for(size_t i=0;i<n;++i)a[i]=z.buf[z.perm[i]]%p;
 }else{
  for(size_t i=0;i<n;++i)z.buf[z.perm[i]]=a[i];
  z.plan->dit(z.buf,1);
  for(size_t i=0;i<n;++i)a[i]=uint64_t(z.buf[(n-i)&(n-1)])*z.untwist[i]%p;
 }
 return 0;
}catch(...){return 3;}}
extern "C" void d_destroy(void* h) noexcept {delete static_cast<ib9::Bridge*>(h);}
