#include "common.hpp"
#include "openfhecore.h"
using namespace lbcrypto;
struct Plan{uint64_t n;NativeInteger mod,root;NativeVector a;ChineseRemainderTransformFTT<NativeVector> crt;Plan(uint64_t n_,uint64_t p,uint64_t r):n(n_),mod(p),root(r),a(n,mod){crt.PreCompute(root,2*n,mod);}};
extern "C" void* d_create(uint64_t n,uint64_t p,uint64_t r){try{validate(n,p,r);return new Plan(n,p,r);}catch(...){return nullptr;}}
extern "C" int d_run(void* h,uint64_t* a,int inv){try{if(!h||!a||(inv!=0&&inv!=1))return 1;auto& z=*static_cast<Plan*>(h);for(size_t i=0;i<z.n;++i)z.a[i]=NativeInteger(a[i]);if(inv)z.crt.InverseTransformFromBitReverseInPlace(z.root,2*z.n,&z.a);else z.crt.ForwardTransformToBitReverseInPlace(z.root,2*z.n,&z.a);for(size_t i=0;i<z.n;++i)a[i]=z.a[i].ConvertToInt();return 0;}catch(...){return 2;}}
extern "C" void d_destroy(void* h){delete static_cast<Plan*>(h);}
