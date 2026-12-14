#pragma once
#include <cstdint>
#include <cstddef>
#include <stdexcept>
inline uint64_t power(uint64_t a,uint64_t e,uint64_t p){uint64_t r=1;while(e){if(e&1)r=r*a%p;a=a*a%p;e>>=1;}return r;}
inline void validate(uint64_t n,uint64_t p,uint64_t root){if(n<2||n>(1u<<22)||(n&(n-1))||p!=998244353||(p-1)%(2*n)||root>=p||power(root,n,p)!=p-1)throw std::invalid_argument("shape/root");}
