// Independent bridge experimental variants. Original Plan and f_bridge.cpp unchanged.
#include "common.hpp"
#include <algorithm>
#include <vector>
#include <memory>
#include <chrono>
#include <omp.h>
#include <sched.h>
#include "n0921e.inc"
#ifndef IB_VARIANT
#define IB_VARIANT 0
#endif
namespace bridge_exp {
using Clock=std::chrono::steady_clock;
static uint64_t elapsed(Clock::time_point a,Clock::time_point b){return std::chrono::duration_cast<std::chrono::nanoseconds>(b-a).count();}
static size_t reverse_slow(size_t x,unsigned k){size_t y=0;while(k--){y=(y<<1)|(x&1);x>>=1;}return y;}
static uint32_t reverse_fast(uint32_t x,unsigned k){
 x=((x&0x55555555u)<<1)|((x>>1)&0x55555555u);
 x=((x&0x33333333u)<<2)|((x>>2)&0x33333333u);
 x=((x&0x0f0f0f0fu)<<4)|((x>>4)&0x0f0f0f0fu);
 x=((x&0x00ff00ffu)<<8)|((x>>8)&0x00ff00ffu);
 x=(x<<16)|(x>>16);return x>>(32-k);
}
struct Bridge {
 size_t n;uint64_t p,r;std::unique_ptr<::Plan> plan;
 std::vector<uint32_t> buf,twist,untwist,perm;
 bool identity=false;
 Bridge(size_t N,uint64_t q,uint64_t root):n(N),p(q),r(root){
  if constexpr(IB_VARIANT==0){
   buf.resize(n);twist.resize(n);untwist.resize(n);perm.resize(n);
   mapping();factors(false);factors(true);plan=std::make_unique<::Plan>(n,1);
  }
 }
 void mapping(){
  auto omega=::power(3,(p-1)/n,p),want=r*r%p;uint64_t x=1;size_t k=0;
  for(;k<n&&x!=want;++k)x=x*omega%p;
  if(k==n||!(k&1))throw std::invalid_argument("root mapping");
  unsigned bits=0;for(size_t m=n;m>1;m>>=1)++bits;
  if constexpr(IB_VARIANT==2){identity=k==1;if(identity)return;}
  perm.resize(n);
  for(size_t j=0;j<n;++j){
   if constexpr(IB_VARIANT==2)perm[reverse_fast(j,bits)]=reverse_fast((j*k)&(n-1),bits);
   else perm[reverse_slow(j,bits)]=reverse_slow((j*k)&(n-1),bits);
  }
 }
 void factors(bool inv){
  auto& t=inv?untwist:twist;t.resize(n);
  uint64_t step=inv?::power(r,p-2,p):r;t[0]=inv?::power(n,p-2,p):1;
  for(size_t j=1;j<n;++j){
   if constexpr(IB_VARIANT==2)t[j]=uint64_t(t[j-1])*step%P;
   else t[j]=uint64_t(t[j-1])*step%p;
  }
 }
 void ensure(bool inv){
  if constexpr(IB_VARIANT!=0){
   if(!plan){buf.resize(n);mapping();plan=std::make_unique<::Plan>(n,1);}
   if((inv?untwist:twist).empty())factors(inv);
  }
 }
 size_t index(size_t i) const {return identity?i:perm[i];}
 size_t bridge_bytes()const{return sizeof(uint32_t)*(buf.capacity()+twist.capacity()+untwist.capacity()+perm.capacity());}
};
template<bool profile> int run(Bridge& z,uint64_t* a,int inv,uint64_t* ns){
 auto n=z.n,p=z.p;
 Clock::time_point t0,t1,t2,t3,t4,t5;
 if constexpr(profile)t0=Clock::now();
 z.ensure(inv!=0);
 if constexpr(profile)t1=Clock::now();
 if constexpr(IB_VARIANT!=2){for(size_t i=0;i<n;++i)if(a[i]>=p)return 2;}
 if constexpr(profile)t2=Clock::now();
 if(!inv){
  if constexpr(IB_VARIANT==2){for(size_t i=0;i<n;++i){if(a[i]>=P)return 2;z.buf[i]=a[i]*z.twist[i]%P;}}
  else for(size_t i=0;i<n;++i)z.buf[i]=a[i]*z.twist[i]%p;
  if constexpr(profile)t3=Clock::now();
  z.plan->dif(z.buf,1);
  if constexpr(profile)t4=Clock::now();
  if constexpr(IB_VARIANT==2){if(z.identity){for(size_t i=0;i<n;++i)a[i]=z.buf[i]%P;}else for(size_t i=0;i<n;++i)a[i]=z.buf[z.perm[i]]%P;}
  else for(size_t i=0;i<n;++i)a[i]=z.buf[z.perm[i]]%p;
 }else{
  if constexpr(IB_VARIANT==2){if(z.identity){for(size_t i=0;i<n;++i){if(a[i]>=P)return 2;z.buf[i]=a[i];}}else for(size_t i=0;i<n;++i){if(a[i]>=P)return 2;z.buf[z.perm[i]]=a[i];}}
  else for(size_t i=0;i<n;++i)z.buf[z.perm[i]]=a[i];
  if constexpr(profile)t3=Clock::now();
  z.plan->dit(z.buf,1);
  if constexpr(profile)t4=Clock::now();
  if constexpr(IB_VARIANT==2){for(size_t i=0;i<n;++i)a[i]=uint64_t(z.buf[(n-i)&(n-1)])*z.untwist[i]%P;}
  else for(size_t i=0;i<n;++i)a[i]=uint64_t(z.buf[(n-i)&(n-1)])*z.untwist[i]%p;
 }
 if constexpr(profile){t5=Clock::now();ns[0]=elapsed(t0,t1);ns[1]=elapsed(t1,t2);ns[2]=elapsed(t2,t3);ns[3]=elapsed(t3,t4);ns[4]=elapsed(t4,t5);ns[5]=elapsed(t0,t5);}
 return 0;
}
}
extern "C" void* d_create(uint64_t n,uint64_t p,uint64_t r) noexcept {try{
 validate(n,p,r);if(n<64||p!=P||!__builtin_cpu_supports("avx2"))return nullptr;
 cpu_set_t mask;CPU_ZERO(&mask);if(sched_getaffinity(0,sizeof(mask),&mask)||CPU_COUNT(&mask)<1)return nullptr;
 force_avx2=!(__builtin_cpu_supports("avx512ifma")&&__builtin_cpu_supports("avx512f"));omp_set_dynamic(0);
 return new bridge_exp::Bridge(n,p,r);
}catch(...){return nullptr;}}
extern "C" int d_run(void* h,uint64_t* a,int inv) noexcept {try{
 if(!h||!a||(inv!=0&&inv!=1))return 1;return bridge_exp::run<false>(*static_cast<bridge_exp::Bridge*>(h),a,inv,nullptr);
}catch(...){return 3;}}
extern "C" int d_run_profile(void* h,uint64_t* a,int inv,uint64_t* ns) noexcept {try{
 if(!h||!a||!ns||(inv!=0&&inv!=1))return 1;return bridge_exp::run<true>(*static_cast<bridge_exp::Bridge*>(h),a,inv,ns);
}catch(...){return 3;}}
extern "C" uint64_t d_bridge_bytes(void* h) noexcept {return h?static_cast<bridge_exp::Bridge*>(h)->bridge_bytes():0;}
extern "C" void d_destroy(void* h) noexcept {delete static_cast<bridge_exp::Bridge*>(h);}
