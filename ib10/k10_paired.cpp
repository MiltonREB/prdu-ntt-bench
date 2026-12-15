// K10: matched native rounds, resident handles, balanced randomized order.
// One process per size/thread count; aggregate RSS deliberately not ranked.
#define main k8_original_main
#include "k8_native.cpp"
#undef main
struct Arm {std::string name;Lib lib;std::vector<void*> h;};
int main(int argc,char** argv){
 if(argc!=5)return 2;
 int n=std::atoi(argv[3]),T=std::atoi(argv[4]);
 auto oracle=load_oracle(argv[2]);
 cpu_set_t mask;CPU_ZERO(&mask);if(sched_getaffinity(0,sizeof(mask),&mask))return 2;
 std::vector<int> cpus;for(int j=0;j<CPU_SETSIZE;j++)if(CPU_ISSET(j,&mask))cpus.push_back(j);
 if(T<1||T>int(cpus.size()))return 2;
 std::vector<Arm> arms;
 for(auto name:{"k5_shared_radix2","k9_export1","k9_nocanon","hexl","hexl_shared"}){
  Arm a{name,load_lib(argv[1],name),{}};
  if(!a.lib.handle||!a.lib.create||!a.lib.run||!a.lib.destroy)return 2;
  for(int j=0;j<(a.name=="hexl"?T:1);++j){auto h=a.lib.create(n,P,root_for(n));if(!h)return 2;a.h.push_back(h);}
  arms.push_back(std::move(a));
 }
 std::vector<uint64_t> ta[3],tb[3];
 for(int c=0;c<3;c++)case_operands(n,c,ta[c],tb[c]);
 auto calc=[&](Arm& a,int k,int op,std::vector<uint64_t>& x,std::vector<uint64_t>& y){
  auto h=a.h[a.h.size()==1?0:k];
  if(op<2)return a.lib.run(h,x.data(),op);
  if(a.lib.run(h,x.data(),0)||a.lib.run(h,y.data(),0))return 1;
  for(int j=0;j<n;j++)x[j]=x[j]*y[j]%P;
  return a.lib.run(h,x.data(),1);
 };
 auto check=[&](int op,int c,const std::vector<uint64_t>& x){return sha_vec(x)==oracle.at(std::to_string(n)+"|"+OPS[op]+"|"+std::to_string(c));};
 // All lazy plan construction is completed serially.
 for(auto& a:arms)for(int k=0;k<T;k++)for(int op=0;op<3;op++){
  auto x=ta[2],y=tb[2];if(calc(a,k,op,x,y)||!check(op,2,x))return 3;
 }
 struct Task{int block,op,c,arm;};
 std::vector<Task> tasks;
 for(int b=0;b<15;b++)for(int op=0;op<3;op++)for(int c=0;c<3;c++){
  std::vector<int> order{0,1,2,3,4};
  // Rotate the order so every arm occupies every slot equally over five blocks.
  std::mt19937 rng(0xA812B4u+uint32_t(n)+unsigned(op*100+c*10+b/5));
  std::shuffle(order.begin(),order.end(),rng);
  std::rotate(order.begin(),order.begin()+b%5,order.end());
  for(int a:order)tasks.push_back({b,op,c,a});
 }
 SpinBarrier barrier(T);std::atomic<bool> bad{false};
 std::vector<std::vector<long long>> ns(T,std::vector<long long>(tasks.size()));
 std::vector<std::thread> workers;
 for(int k=0;k<T;k++)workers.emplace_back([&,k]{
  cpu_set_t one;CPU_ZERO(&one);CPU_SET(cpus[k],&one);
  if(sched_setaffinity(0,sizeof(one),&one))bad=true;
  std::vector<uint64_t> x(n),y(n);
  for(auto& a:arms)for(int op=0;op<3;op++){x=ta[2];y=tb[2];if(calc(a,k,op,x,y)||!check(op,2,x))bad=true;}
  barrier.wait();
  for(size_t i=0;i<tasks.size();i++){
   const auto z=tasks[i];x=ta[z.c];y=tb[z.c];
   barrier.wait();auto t=Clock::now();
   int rc=calc(arms[z.arm],k,z.op,x,y);
   ns[k][i]=std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-t).count();
   barrier.wait();if(rc||!check(z.op,z.c,x))bad=true;
  }
 });
 for(auto& th:workers)th.join();
 if(bad)return 3;
 for(size_t i=0;i<tasks.size();i++){
  auto z=tasks[i];std::cout<<"{\"n\":"<<n<<",\"threads\":"<<T<<",\"block\":"<<z.block<<",\"op\":\""<<OPS[z.op]<<"\",\"case\":"<<z.c<<",\"arm\":\""<<arms[z.arm].name<<"\",\"ns\":[";
  for(int k=0;k<T;k++)std::cout<<(k?",":"")<<ns[k][i];std::cout<<"]}\n";
 }
 for(auto& a:arms)for(auto h:a.h)a.lib.destroy(h);
 return 0;
}
