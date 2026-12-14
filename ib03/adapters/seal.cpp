#include "common.hpp"
#include <seal/seal.h>
#include <seal/util/ntt.h>
extern "C" void* d_create(uint64_t n,uint64_t p,uint64_t r){try{validate(n,p,r);int k=0;for(auto i=n;i>1;i>>=1)++k;auto* z=new seal::util::NTTTables(k,seal::Modulus(p),seal::MemoryManager::GetPool());if(z->get_root()!=r){delete z;return nullptr;}return z;}catch(...){return nullptr;}}
extern "C" int d_run(void* h,uint64_t* a,int inv){try{if(!h||!a||(inv!=0&&inv!=1))return 1;auto& z=*static_cast<seal::util::NTTTables*>(h);if(inv)seal::util::inverse_ntt_negacyclic_harvey(a,z);else seal::util::ntt_negacyclic_harvey(a,z);return 0;}catch(...){return 2;}}
extern "C" void d_destroy(void* h){delete static_cast<seal::util::NTTTables*>(h);}
