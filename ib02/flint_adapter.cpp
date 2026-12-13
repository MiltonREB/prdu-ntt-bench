// Neutral benchmark adapter: full balanced-correlation contract.
#include <flint/nmod_poly.h>
#include "correction.h"
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <vector>
int main(int argc,char**argv){
 if(argc!=7)return 2;
 int l=std::atoi(argv[3]),threads=std::atoi(argv[4]),reps=std::atoi(argv[5]);
 if(l<2||l%2||threads!=1||reps!=1)return 2;
 std::vector<uint8_t> a(l);std::vector<uint32_t> r(l),out(2*l-1);
 FILE*f=fopen(argv[1],"rb");if(!f)return 3;
 if(fread(a.data(),1,l,f)!=size_t(l)){fclose(f);return 3;}fclose(f);
 nmod_poly_t x,y,z;nmod_poly_init(x,998244353);nmod_poly_init(y,998244353);nmod_poly_init(z,998244353);
 auto call=[&](){
  for(int i=0;i<l;i++){nmod_poly_set_coeff_ui(x,i,a[i]);nmod_poly_set_coeff_ui(y,i,a[l-1-i]);}
  nmod_poly_mul(z,x,y);
  for(int d=0;d<l;d++)r[d]=nmod_poly_get_coeff_ui(z,l-1+d);
  if(!prdu_make_coefficients(a.data(),l,r.data(),out.data()))std::exit(4);
 };
 for(int i=0;i<6;i++)call();
 auto t=std::chrono::steady_clock::now();call();
 auto ns=std::chrono::duration<double,std::nano>(std::chrono::steady_clock::now()-t).count();
 f=fopen(argv[2],"wb");if(!f)return 5;
 auto count=fwrite(out.data(),sizeof(uint32_t),out.size(),f);fclose(f);
 nmod_poly_clear(x);nmod_poly_clear(y);nmod_poly_clear(z);
 if(count!=out.size())return 5;
 printf("%.3f\n",ns);return 0;
}
