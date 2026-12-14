#include "common.hpp"
#include <hexl/hexl.hpp>
extern "C" void* d_create(uint64_t n,uint64_t p,uint64_t r){try{validate(n,p,r);return new intel::hexl::NTT(n,p,r);}catch(...){return nullptr;}}
extern "C" int d_run(void* h,uint64_t* a,int inv){try{if(!h||!a||(inv!=0&&inv!=1))return 1;auto& z=*static_cast<intel::hexl::NTT*>(h);if(inv)z.ComputeInverse(a,a,1,1);else z.ComputeForward(a,a,1,1);return 0;}catch(...){return 2;}}
extern "C" void d_destroy(void* h){delete static_cast<intel::hexl::NTT*>(h);}
