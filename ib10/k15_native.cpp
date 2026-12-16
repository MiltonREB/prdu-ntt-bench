// K13c: factorial API width / inverse prefix; independent RSS and checked per-worker dispatch.
#define main k11_old_main
#include "k11_paired.cpp"
#undef main
#include <thread>
#include <atomic>
#include <sys/resource.h>
#include <type_traits>
using Run32=int(*)(void*,uint32_t*,int);
static long peak(){struct rusage r{};if(getrusage(RUSAGE_SELF,&r))std::abort();return r.ru_maxrss;}
struct Gate {
 const int n;std::atomic<int> count{0},generation{0};
 explicit Gate(int x):n(x){}
 void wait(){int g=generation.load();if(count.fetch_add(1)==n-1){count=0;generation.fetch_add(1);}else while(generation.load()==g)std::this_thread::yield();}
};
template<class W> int bench(const char* libs,const char* oraclepath,const std::string& arm,int n,int T,int reps){
 auto l=load_lib(libs,arm);if(!l.handle||!l.create||!l.run||!l.destroy)return 2;
 auto run32=reinterpret_cast<Run32>(dlsym(l.handle,"d_run32"));
 if(sizeof(W)==4&&!run32)return 2;
 auto isa=reinterpret_cast<int(*)()>(dlsym(l.handle,"d_k11_isa"));
 auto bridge=reinterpret_cast<uint64_t(*)(void*)>(dlsym(l.handle,"d_bridge_bytes"));
 auto hits=reinterpret_cast<uint64_t(*)()>(dlsym(l.handle,"d_k13_hits"));
 const bool lazy=arm.find("_k13_2")!=std::string::npos;
 if(lazy&&!hits)return 2;
 auto oracle=load_oracle(oraclepath);
 auto run=[&](void* h,W* a,int inv){if constexpr(sizeof(W)==4)return run32(h,a,inv);else return l.run(h,a,inv);};
 auto check=[&](const std::vector<W>& a,int op,int c){
  std::vector<uint64_t> v(a.begin(),a.end());
  return sha_vec(v)==oracle.at(std::to_string(n)+"|"+std::string(op==0?"forward":op==1?"inverse":"product")+"|"+std::to_string(c));
 };
 cpu_set_t allowed;CPU_ZERO(&allowed);if(sched_getaffinity(0,sizeof(allowed),&allowed))return 2;
 std::vector<int> cpus;for(int i=0;i<CPU_SETSIZE;i++)if(CPU_ISSET(i,&allowed))cpus.push_back(i);
 if(T<1||T>int(cpus.size()))return 2;
 std::vector<W> ta[3],tb[3];
 for(int c=0;c<3;c++){std::vector<uint64_t>a,b;case_operands(n,c,a,b);ta[c].assign(a.begin(),a.end());tb[c].assign(b.begin(),b.end());}
 const long rss_input=peak();
 bool shared=arm.rfind("prdu_",0)==0 || arm=="hexl_shared";
 std::vector<void*> hs;
 for(int k=0;k<(shared?1:T);k++){auto h=l.create(n,P,root_for(n));if(!h)return 2;hs.push_back(h);}
 auto calc=[&](void* h,int op,std::vector<W>& x,std::vector<W>& y){
  if(op<2)return run(h,x.data(),op);
  if(run(h,x.data(),0)||run(h,y.data(),0))return 1;
  for(int j=0;j<n;j++)x[j]=W(uint64_t(x[j])*y[j]%P);
  return run(h,x.data(),1);
 };
 // Warm plans serially. Negative tests preserve validation, including high-bit values.
 for(auto h:hs){
  for(int op=0;op<3;op++){auto a=ta[2],b=tb[2];if(calc(h,op,a,b)||!check(a,op,2))return 3;}
  if(isa)for(int inv=0;inv<2;inv++)for(W invalid:{W(P),W(P+1),W(~W(0))}){
   auto a=ta[0];a[n-1]=invalid;if(run(h,a.data(),inv)!=2)return 3;
  }
 }
 const int native=(__builtin_cpu_supports("avx512f")&&__builtin_cpu_supports("avx512ifma"))?512:2;
 if(isa && isa()!=(arm.find("prdu_forced")==0?2:native))return 2;
 if(lazy && native!=512)return 2;
 long rss_plan=peak();uint64_t bytes=0;if(bridge)for(auto h:hs)bytes+=bridge(h);
 // Verification converts to canonical uint64_t representation outside timed region.
 // Peak RSS includes that temporary buffer and input generation.
 Gate gate(T);std::atomic<bool> bad{false};
 std::vector<std::vector<long long>> times(T);
 std::vector<long long> wall(T);
 std::vector<uint64_t> prefix_hits(T);
 std::vector<std::thread> threads;
 for(int k=0;k<T;k++)threads.emplace_back([&,k]{
  cpu_set_t set,actual;CPU_ZERO(&set);CPU_ZERO(&actual);CPU_SET(cpus[k],&set);
  if(sched_setaffinity(0,sizeof(set),&set)||sched_getaffinity(0,sizeof(actual),&actual)||CPU_COUNT(&actual)!=1||!CPU_ISSET(cpus[k],&actual))bad=true;
  auto h=hs[shared?0:k];
  std::vector<W> a(n),b(n);
  for(int op=0;op<3;op++){a=ta[2];b=tb[2];if(calc(h,op,a,b)||!check(a,op,2))bad=true;}
  auto initial_hits=hits?hits():0;
  gate.wait();auto start=Clock::now();
  for(int rep=0;rep<reps;rep++)for(int op=0;op<3;op++)for(int c=0;c<3;c++){
   a=ta[c];b=tb[c];gate.wait();auto t=Clock::now();
   int rc=calc(h,op,a,b);
   times[k].push_back(std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-t).count());
   gate.wait();if(rc||!check(a,op,c))bad=true;
  }
  wall[k]=std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-start).count();
  prefix_hits[k]=hits?hits()-initial_hits:0;
  if(prefix_hits[k]!=(lazy?uint64_t(6)*reps:0))bad=true;
 });
 for(auto& t:threads)t.join();if(bad)return 3;
 long rss_peak=peak();int dispatch=isa?isa():0;
 std::cout<<"{\"status\":\"PASS_EXACTNESS\",\"arm\":\""<<arm<<"\",\"bits\":"<<8*sizeof(W)<<",\"n\":"<<n<<",\"threads\":"<<T<<",\"reps\":"<<reps<<",\"isa\":"<<dispatch<<",\"rss_input_kib\":"<<rss_input<<",\"rss_plan_kib\":"<<rss_plan<<",\"peak_rss_kib\":"<<rss_peak<<",\"bridge_bytes\":"<<bytes<<",\"operand_bytes\":"<<uint64_t(2)*n*T*sizeof(W)<<",\"verified_wall_ns\":"<<*std::max_element(wall.begin(),wall.end())<<",\"samples\":[";
 for(int k=0;k<T;k++){
  if(k)std::cout<<",";std::cout<<"[";
  for(size_t i=0;i<times[k].size();i++)std::cout<<(i?",":"")<<times[k][i];
  std::cout<<"]";
 }
 std::cout<<"],\"prefix_hits\":[";
 for(int k=0;k<T;k++)std::cout<<(k?",":"")<<prefix_hits[k];
 std::cout<<"]}\n";
 for(auto h:hs)l.destroy(h);return 0;
}
int main(int argc,char** argv){
 if(argc!=8)return 2;
 int bits=std::atoi(argv[4]),n=std::atoi(argv[5]),T=std::atoi(argv[6]),r=std::atoi(argv[7]);
 if(r<1)return 2;
 if(bits==32)return bench<uint32_t>(argv[1],argv[2],argv[3],n,T,r);
 if(bits==64)return bench<uint64_t>(argv[1],argv[2],argv[3],n,T,r);
 return 2;
}
