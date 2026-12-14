#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "ntt_reference.h"
#ifdef IB_IFMA
#include "ntt_avx512_ifma.h"
#include "pre_compute.h"
#endif
struct plan {uint64_t n,p,ni;uint64_t *w,*wc,*wi,*wic;
#ifdef IB_IFMA
uint64_t *expanded,*expanded_con;
#endif
};
static uint64_t pw(uint64_t a,uint64_t e,uint64_t p){uint64_t r=1;for(;e;e>>=1,a=a*a%p)if(e&1)r=r*a%p;return r;}
static uint64_t rev(uint64_t a,uint64_t n){uint64_t r=0;for(;n>1;n>>=1,a>>=1)r=2*r+(a&1);return r;}
void d_destroy(void* h){struct plan*z=h;if(!z)return;free(z->w);free(z->wc);free(z->wi);free(z->wic);
#ifdef IB_IFMA
free(z->expanded);free(z->expanded_con);
#endif
free(z);}
void* d_create(uint64_t n,uint64_t p,uint64_t root){if(p!=998244353||n<256||n>131072||(n&(n-1))||(p-1)%(2*n)||root>=p||pw(root,n,p)!=p-1)return NULL;
#ifdef IB_IFMA
if(!__builtin_cpu_supports("avx512ifma")||!__builtin_cpu_supports("avx512f"))return NULL;
#endif
struct plan*z=calloc(1,sizeof(*z));if(!z)return NULL;z->n=n;z->p=p;z->ni=pw(n,p-2,p);z->w=calloc(n,8);z->wc=calloc(n,8);z->wi=calloc(n,8);z->wic=calloc(n,8);if(!z->w||!z->wc||!z->wi||!z->wic){d_destroy(z);return NULL;}uint64_t a=1,b=1,ri=pw(root,p-2,p);for(uint64_t i=0;i<n;++i){uint64_t k=rev(i,n);z->w[k]=a;z->wi[k]=b;z->wc[k]=((__uint128_t)a<<64)/p;z->wic[k]=((__uint128_t)b<<64)/p;a=a*root%p;b=b*ri%p;}
#ifdef IB_IFMA
z->expanded=aligned_alloc(64,5*n*8);z->expanded_con=aligned_alloc(64,5*n*8);if(!z->expanded||!z->expanded_con){d_destroy(z);return NULL;}memset(z->expanded,0,5*n*8);memset(z->expanded_con,0,5*n*8);expand_w_r4_avx512_ifma(z->expanded,z->w,n,p,0);calc_w_con(z->expanded_con,z->expanded,5*n,p,52);
#endif
return z;}
int d_run(void*h,uint64_t*a,int inv){if(!h||!a||(inv!=0&&inv!=1))return 1;struct plan*z=h;
#ifdef IB_IFMA
if(inv)return 3;fwd_ntt_radix4_avx512_ifma(a,z->n,z->p,z->expanded,z->expanded_con);
#else
if(inv){mul_op_t ni={z->ni,((__uint128_t)z->ni<<64)/z->p};inv_ntt_ref_harvey(a,z->n,z->p,ni,64,z->wi,z->wic);}else fwd_ntt_ref_harvey(a,z->n,z->p,z->w,z->wc);
#endif
return 0;}
