"""K9 instrumentation only: time DIT groups on a derivative of K5."""
from pathlib import Path
import sys
s=Path(sys.argv[1]).read_text()
def rep(a,b):
    global s
    assert s.count(a)==1, a
    s=s.replace(a,b)
rep("static void dit_prefix(Bridge& z,std::vector<uint32_t>& buf){", """static thread_local bool k9_active=false;
static thread_local uint64_t k9_h[32],k9_radix[32],k9_ns[32];
static thread_local size_t k9_count=0;
template<class F> static void k9_measure(size_t h,size_t radix,F f){
 if(!k9_active){f();return;}
 auto t=Clock::now(); f(); auto dt=elapsed(t,Clock::now());
 if(k9_count<32){k9_h[k9_count]=h;k9_radix[k9_count]=radix;k9_ns[k9_count++]=dt;}
}
static void dit_prefix(Bridge& z,std::vector<uint32_t>& buf){""")
rep("h512::block16<false>(buf.data(),z.n,p.roots.get(),p.quot.get());h=16;",
    "k9_measure(1,16,[&]{h512::block16<false>(buf.data(),z.n,p.roots.get(),p.quot.get());});h=16;")
# Patch each occurrence in the DIT section only, including optional shifted stage.
a=s.index("static void dit_prefix(")
b=s.index("static void inverse_boundary(",a)
t=s[a:b]
assert t.count("p.stage(buf,h,false,true,1);")==1
assert t.count("p.stage(buf,h,false,false,1);")==2
t=t.replace("p.stage(buf,h,false,true,1);","k9_measure(h,4,[&]{p.stage(buf,h,false,true,1);});")
t=t.replace("p.stage(buf,h,false,false,1);","k9_measure(h,2,[&]{p.stage(buf,h,false,false,1);});")
s=s[:a]+t+s[b:]
s+="""
extern "C" int d_k9_profile(void* h,uint64_t* a,uint64_t* ns,uint64_t* stages,uint64_t* count) noexcept{
 if(!h||!a||!ns||!stages||!count)return 1;
 bridge_exp::k9_count=0;bridge_exp::k9_active=true;
 int rc=d_run_profile(h,a,1,ns);
 bridge_exp::k9_active=false;
 *count=bridge_exp::k9_count;
 for(size_t j=0;j<*count;++j){
  stages[3*j]=bridge_exp::k9_h[j];stages[3*j+1]=bridge_exp::k9_radix[j];stages[3*j+2]=bridge_exp::k9_ns[j];
 }
 return rc;
}
"""
Path(sys.argv[2]).write_text(s)
