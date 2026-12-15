// Native phase and DIT group profiler; not used for latency ranking.
#define main k8_original_main
#include "k8_native.cpp"
#undef main
int main(int argc,char** argv){
 if(argc!=5){std::cerr<<"usage: k9_profile libs oracle arm n\n";return 2;}
 const std::string arm=argv[3];const int n=std::atoi(argv[4]);
 auto oracle=load_oracle(argv[2]);auto l=load_lib(argv[1],arm);
 if(!l.handle||!l.create||!l.run||!l.destroy)return 2;
 auto fn=reinterpret_cast<int(*)(void*,uint64_t*,uint64_t*,uint64_t*,uint64_t*)>(dlsym(l.handle,"d_k9_profile"));
 if(!fn)return 2;
 cpu_set_t allowed,one;CPU_ZERO(&allowed);CPU_ZERO(&one);
 if(sched_getaffinity(0,sizeof(allowed),&allowed))return 2;
 int cpu=-1;for(int i=0;i<CPU_SETSIZE;++i)if(CPU_ISSET(i,&allowed)){cpu=i;break;}
 if(cpu<0)return 2;CPU_SET(cpu,&one);
 if(sched_setaffinity(0,sizeof(one),&one))return 2;
 auto h=l.create(n,P,root_for(n));if(!h)return 2;
 std::vector<uint64_t> a[3],b[3],v;
 for(int c=0;c<3;++c){case_operands(n,c,a[c],b[c]);v=a[c];if(l.run(h,v.data(),0))return 2;if(sha_vec(v)!=oracle.at(std::to_string(n)+"|forward|"+std::to_string(c)))return 3;v=a[c];if(l.run(h,v.data(),1))return 2;if(sha_vec(v)!=oracle.at(std::to_string(n)+"|inverse|"+std::to_string(c)))return 3;}
 for(int j=0;j<30;++j){
  int c=j%3;v=a[c];uint64_t ns[6]={},stages[96]={},count=0;
  if(fn(h,v.data(),ns,stages,&count)||count==0||count>32)return 2;
  if(sha_vec(v)!=oracle.at(std::to_string(n)+"|inverse|"+std::to_string(c)))return 3;
  std::cout<<"{\"arm\":\""<<arm<<"\",\"n\":"<<n<<",\"cpu\":"<<cpu<<",\"case\":"<<c<<",\"ns\":[";
  for(int k=0;k<6;++k)std::cout<<(k?",":"")<<ns[k];
  std::cout<<"],\"stages\":[";
  for(size_t k=0;k<count;++k)std::cout<<(k?",":"")<<"["<<stages[3*k]<<","<<stages[3*k+1]<<","<<stages[3*k+2]<<"]";
  std::cout<<"]}\n";
 }
 l.destroy(h);return 0;
}
