#define IB_VARIANT 2
// Independent bridge experimental variants. Original Plan and f_bridge.cpp unchanged.
#include "common.hpp"
#include <algorithm>
#include <vector>
#include <memory>
#include <chrono>
#include <omp.h>
#include <sched.h>
#include "n0921root.inc"
#include <immintrin.h>
#ifndef N10_VECTOR_IO
#define N10_VECTOR_IO 0
#endif
#ifndef N03_VEC_SEPARATE
#define N03_VEC_SEPARATE 0
#endif
#ifndef N03_FUSED
#define N03_FUSED 0
#endif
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
 size_t n;uint64_t p,r;std::unique_ptr<::Plan> plan, inverse_plan;
 std::vector<uint32_t> buf,twist,untwist,perm,twistq,untwistq;
 bool identity=false;
 Bridge(size_t N,uint64_t q,uint64_t root):n(N),p(q),r(root){
  if constexpr(IB_VARIANT==0){
   buf.resize(n);twist.resize(n);untwist.resize(n);perm.resize(n);
   mapping();factors(false);factors(true);plan=std::make_unique<::Plan>(n,1);
  }
 }
 // Plan is constructed for omega=psi^2 itself: the requested spectrum
 // already has the correct labels. No root mapping or permutation table.
 void mapping(){identity=true;}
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
   if(buf.empty()){buf.resize(n);mapping();}
   if(inv){if(!inverse_plan)inverse_plan=std::make_unique<::Plan>(n,1,true,uint32_t(r*r%p));}
   else {if(!plan)plan=std::make_unique<::Plan>(n,1,false,uint32_t(r*r%p));}
   if((inv?untwist:twist).empty()){
      factors(inv);
      if constexpr(N03_FUSED || N03_VEC_SEPARATE){auto& t=inv?untwist:twist;auto& q=inv?untwistq:twistq;q.resize(n);for(size_t j=0;j<n;++j)q[j]=(uint64_t(t[j])<<32)/P;}
   }
  }
 }
 size_t index(size_t i) const {return identity?i:perm[i];}
 size_t bridge_bytes()const{return sizeof(uint32_t)*(buf.capacity()+twist.capacity()+untwist.capacity()+perm.capacity()+twistq.capacity()+untwistq.capacity());}
};

// Boundary-only AVX2 operations; interior stages are the unmodified historical F1 Plan.
using V8=__m256i;
static inline V8 load8(const uint32_t* p){return _mm256_loadu_si256(reinterpret_cast<const V8*>(p));}
static inline void save8(uint32_t* p,V8 x){_mm256_storeu_si256(reinterpret_cast<V8*>(p),x);}
static inline V8 canon(V8 x){return _mm256_min_epu32(x,_mm256_sub_epi32(x,_mm256_set1_epi32(P)));}
static inline V8 shoup8(V8 x,V8 w,V8 q){
 auto e=_mm256_srli_epi64(_mm256_mul_epu32(x,q),32);
 auto o=_mm256_srli_epi64(_mm256_mul_epu32(_mm256_srli_epi64(x,32),_mm256_srli_epi64(q,32)),32);
 auto hi=_mm256_or_si256(e,_mm256_slli_epi64(o,32));
 return canon(_mm256_sub_epi32(_mm256_mullo_epi32(x,w),_mm256_mullo_epi32(hi,_mm256_set1_epi32(P))));
}
static inline bool input8(const uint64_t* p,V8& result){
 auto a=_mm256_loadu_si256(reinterpret_cast<const V8*>(p)),b=_mm256_loadu_si256(reinterpret_cast<const V8*>(p+4));
 const auto sign=_mm256_set1_epi64x(INT64_MIN),lim=_mm256_xor_si256(_mm256_set1_epi64x(P-1),sign);
 auto bad=_mm256_or_si256(_mm256_cmpgt_epi64(_mm256_xor_si256(a,sign),lim),_mm256_cmpgt_epi64(_mm256_xor_si256(b,sign),lim));
 if(_mm256_movemask_epi8(bad))return false;
 const auto ix=_mm256_setr_epi32(0,2,4,6,0,2,4,6);
 result=_mm256_permute2x128_si256(_mm256_permutevar8x32_epi32(a,ix),_mm256_permutevar8x32_epi32(b,ix),0x20);
 return true;
}
static inline void output8(uint64_t* p,V8 a){
 _mm256_storeu_si256(reinterpret_cast<V8*>(p),_mm256_cvtepu32_epi64(_mm256_castsi256_si128(a)));
 _mm256_storeu_si256(reinterpret_cast<V8*>(p+4),_mm256_cvtepu32_epi64(_mm256_extracti128_si256(a,1)));
}
// Separate AVX2 twist and untwist; retain the original full DIF/DIT schedule.
static bool forward_separate(Bridge& z,const uint64_t* a){
 for(size_t j=0;j<z.n;j+=8){
  V8 x;if(!input8(a+j,x))return false;
  save8(z.buf.data()+j,shoup8(x,load8(z.twist.data()+j),load8(z.twistq.data()+j)));
 }
 return true;
}
static void inverse_separate(Bridge& z,uint64_t* a){
 for(size_t j=0;j<z.n;j+=8)
  output8(a+j,shoup8(canon(load8(z.buf.data()+j)),load8(z.untwist.data()+j),load8(z.untwistq.data()+j)));
}
static bool import_spectrum(Bridge& z,const uint64_t* a){
 for(size_t j=0;j<z.n;j+=8){V8 x;if(!input8(a+j,x))return false;save8(z.buf.data()+j,x);}
 return true;
}
static void export_spectrum(Bridge& z,uint64_t* a){
 for(size_t j=0;j<z.n;j+=8){auto x=load8(z.buf.data()+j);x=canon(canon(canon(canon(x))));output8(a+j,x);}
}
static bool forward_boundary(Bridge& z,const uint64_t* a){
 auto h=z.n/2;auto p=z.plan.get();const auto w=p->roots.get()+h-1,q=p->quot.get()+h-1;
 for(size_t j=0;j<h;j+=8){
  V8 x,y;if(!input8(a+j,x)||!input8(a+h+j,y))return false;
  x=shoup8(x,load8(z.twist.data()+j),load8(z.twistq.data()+j));
  y=shoup8(y,load8(z.twist.data()+h+j),load8(z.twistq.data()+h+j));
  save8(z.buf.data()+j,canon(_mm256_add_epi32(x,y)));
  save8(z.buf.data()+h+j,shoup8(canon(_mm256_sub_epi32(_mm256_add_epi32(x,_mm256_set1_epi32(P)),y)),load8(w+j),load8(q+j)));
 }
 return true;
}
static void dif_rest(Bridge& z){
 auto& p=*z.plan;size_t len=z.n/2;unsigned k=0;for(size_t x=len;x>1;x>>=1)++k;
 if(k&1){p.stage(z.buf,len/2,true,false,1);len/=2;}
#if AVX
 if(!force_avx2 && z.n>=32 && p.simd && __builtin_cpu_supports("avx512f")){
  for(;len>16;len/=4)p.stage(z.buf,len/4,true,true,1);
  if(len==16){h512::block16<true>(z.buf.data(),z.n,p.roots.get(),p.quot.get());return;}
 }
#endif
 for(;len>=4;len/=4)p.stage(z.buf,len/4,true,true,1);
}
static void dit_prefix(Bridge& z){
 auto& p=*z.inverse_plan;size_t h=1;
#if AVX
 if(!force_avx2 && z.n>=32 && p.simd && __builtin_cpu_supports("avx512f")){
  h512::block16<false>(z.buf.data(),z.n,p.roots.get(),p.quot.get());h=16;
 }
#endif
 while(h<z.n/2){
  if(h*4<=z.n/2){p.stage(z.buf,h,false,true,1);h*=4;}
  else{p.stage(z.buf,h,false,false,1);h*=2;}
 }
}
static void inverse_boundary(Bridge& z,uint64_t* a){
 auto h=z.n/2;auto p=z.inverse_plan.get();auto w=p->roots.get()+h-1,q=p->quot.get()+h-1;
 for(size_t j=0;j<h;j+=8){
  auto x=load8(z.buf.data()+j),y=shoup8(load8(z.buf.data()+h+j),load8(w+j),load8(q+j));
  auto u=canon(_mm256_add_epi32(x,y)),v=canon(_mm256_sub_epi32(_mm256_add_epi32(x,_mm256_set1_epi32(P)),y));
  output8(a+j,shoup8(u,load8(z.untwist.data()+j),load8(z.untwistq.data()+j)));
  output8(a+h+j,shoup8(v,load8(z.untwist.data()+h+j),load8(z.untwistq.data()+h+j)));
 }
}

template<bool profile> int run(Bridge& z,uint64_t* a,int inv,uint64_t* ns){
 auto n=z.n,p=z.p;
 Clock::time_point t0,t1,t2,t3,t4,t5;
 if constexpr(profile)t0=Clock::now();
 z.ensure(inv!=0);
 if constexpr(profile)t1=Clock::now();
 if constexpr(IB_VARIANT!=2){for(size_t i=0;i<n;++i)if(a[i]>=p)return 2;}
 if constexpr(profile)t2=Clock::now();
 if(!inv){
  if constexpr(N03_FUSED){if(!forward_boundary(z,a))return 2;}
  else if constexpr(N03_VEC_SEPARATE){if(!forward_separate(z,a))return 2;}
  else if constexpr(IB_VARIANT==2){for(size_t i=0;i<n;++i){if(a[i]>=P)return 2;z.buf[i]=a[i]*z.twist[i]%P;}}
  else for(size_t i=0;i<n;++i)z.buf[i]=a[i]*z.twist[i]%p;
  if constexpr(profile)t3=Clock::now();
  if constexpr(N03_FUSED)dif_rest(z);else z.plan->dif(z.buf,1);
  if constexpr(profile)t4=Clock::now();
  if constexpr(N10_VECTOR_IO){export_spectrum(z,a);}
  else if constexpr(IB_VARIANT==2){if(z.identity){for(size_t i=0;i<n;++i)a[i]=z.buf[i]%P;}else for(size_t i=0;i<n;++i)a[i]=z.buf[z.perm[i]]%P;}
  else for(size_t i=0;i<n;++i)a[i]=z.buf[z.perm[i]]%p;
 }else{
  if constexpr(N10_VECTOR_IO){if(!import_spectrum(z,a))return 2;}
  else if constexpr(IB_VARIANT==2){if(z.identity){for(size_t i=0;i<n;++i){if(a[i]>=P)return 2;z.buf[i]=a[i];}}else for(size_t i=0;i<n;++i){if(a[i]>=P)return 2;z.buf[z.perm[i]]=a[i];}}
  else for(size_t i=0;i<n;++i)z.buf[z.perm[i]]=a[i];
  if constexpr(profile)t3=Clock::now();
  if constexpr(N03_FUSED)dit_prefix(z);else z.inverse_plan->dit(z.buf,1);
  if constexpr(profile)t4=Clock::now();
  if constexpr(N03_FUSED)inverse_boundary(z,a);
  else if constexpr(N03_VEC_SEPARATE)inverse_separate(z,a);
  else for(size_t i=0;i<n;++i)a[i]=uint64_t(z.buf[i])*z.untwist[i]%P;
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
extern "C" uint64_t d_plan_count(void* h) noexcept {if(!h)return 0;auto& z=*static_cast<bridge_exp::Bridge*>(h);return bool(z.plan)+bool(z.inverse_plan);}
extern "C" void d_destroy(void* h) noexcept {delete static_cast<bridge_exp::Bridge*>(h);}
