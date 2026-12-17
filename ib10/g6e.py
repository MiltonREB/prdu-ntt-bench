"""G6e exploratory only. Four independent products. Do not promote from this subset."""
from pathlib import Path
import subprocess,sys,shutil
def edit(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b)
def profile(s):
    s=edit(s,' std::vector<long long> wall(T);',''' std::vector<long long> wall(T);
 struct alignas(64) Parts {long long copy=0,wait=0,calc=0,verify=0,setup=0;};
 std::vector<Parts> parts(T);
 auto ns=[](auto d){return std::chrono::duration_cast<std::chrono::nanoseconds>(d).count();};''')
    s=edit(s,'  std::vector<W> a(n),b(n);','''  auto setup=Clock::now();
  std::vector<W> a(n),b(n);
  auto &p=parts[k];p.setup=ns(Clock::now()-setup);''')
    s=edit(s,'   a=ta[c];b=tb[c];gate.wait();auto t=Clock::now();','''   auto z=Clock::now();a=ta[c];b=tb[c];auto y=Clock::now();
   gate.wait();auto t=Clock::now();''')
    s=edit(s,'   gate.wait();if(rc||!check(a,op,c))bad=true;','''   auto u=Clock::now();gate.wait();auto v=Clock::now();
   if(rc||!check(a,op,c))bad=true;
   auto w=Clock::now();
   p.copy+=ns(y-z);p.wait+=ns(t-y)+ns(v-u);
   p.calc+=times[k].back();p.verify+=ns(w-v);''')
    return edit(s,r' std::cout<<"],\"prefix_hits\":[";',r''' std::cout<<"],\"stage_ns\":[";
 for(int k=0;k<T;k++){
  auto &p=parts[k];std::cout<<(k?",":"")<<"["<<p.setup<<","<<p.copy<<","<<p.wait<<","<<p.calc<<","<<p.verify<<"]";
 }
 std::cout<<"],\"prefix_hits\":[";''')
def main():
    root=Path(__file__).resolve().parents[1]
    out=Path(sys.argv[1]).resolve()
    out.mkdir()
    work=out/'protocol'
    shutil.copytree(root/'ib10/g6b_full',work)
    prep=work/'prepare_g6d.py'
    prep.write_text(edit(prep.read_text(),"0x161601,'holdout':0x161602","0x1712A1,'holdout':0x1712B2"))
    runner=work/'g6d_native.py'
    s=edit(runner.read_text(),'m=matrix(isa,workers,a.mode);',"""assert 4 in workers
    workers=[4]
    m=[k for k in matrix(isa,workers,a.mode) if
       (k[0] in (4096,16384) or k[:2]==(1048576,384)) and
       k[3] in (BASE,'prdu_auto_original_c0_k13_2','prdu_forced_original_c0_k13_0','hexl','hexl_shared') and
       (k[4]==32 or k[3].startswith('hexl'))]
    """)
    s=s.replace('810609','171211').replace('810819','171299').replace('COMPLETE_G6D_BLOCKED_EXPERIMENT','G6E_FOCUSED_ONLY')
    s=s.replace('New independent operand salts, five sizes including two unseen, five randomized blocks per phase by default, longer timed batches for small products; five precommitted policies, unchanged all-catalog oracle','G6e restricted catalog; 4 workers, 4k/16k and 1M control, fresh operands')
    runner.write_text(s)
    for mode in ('baseline','profile'):
        if mode=='profile':
            prep.write_text(edit(prep.read_text(),"    subprocess.run(['g++'", """    import g6e
    source=d/'m07_product.cpp'
    source.write_text(g6e.profile(source.read_text()))
    subprocess.run(['g++'"""))
            shutil.copyfile(__file__,work/'g6e.py')
        cmd=['bash',str(work/'run_g6d.sh'),str(root),str(out/mode),'full']
        if mode=='profile':cmd.append(str(out/'baseline/build'))
        subprocess.run(cmd,check=True)
if __name__=='__main__':main()
