"""Private scratch per worker. Only the new test arm uses the fused API."""
import g6f
from g6f import change,Path,sys,subprocess
root=Path(__file__).resolve().parents[1]
out=Path(sys.argv[1]).resolve()
work=out/'protocol'
g6f.prepare(root,work)
(work/'fused.inc').write_text("\n// Benchmark-only product for a prewarmed shared C0 plan. Both spectra use\n// the same ordering. Each worker owns its two scratch arrays.\nnamespace bridge_exp {\nstatic inline V8 reduce_word(V8 x){\n x=_mm256_min_epu32(x,_mm256_sub_epi32(x,_mm256_set1_epi32(int(4u*P))));\n x=_mm256_min_epu32(x,_mm256_sub_epi32(x,_mm256_set1_epi32(2u*P)));\n return canon(x);\n}\nextern \"C\" int g6f_product32(void* h,uint32_t* a,const uint32_t* b) noexcept {\n try {\n  if(!h||!a||!b)return 1;\n  auto& z=*static_cast<Bridge*>(h);\n  if((z.n!=4096 && z.n!=16384)||!z.plan||!z.inverse_plan||\n     z.twistq.size()!=z.n||z.untwistq.size()!=z.n)return 1;\n  static thread_local std::vector<uint32_t> x,y;\n  x.resize(z.n);y.resize(z.n);\n  if(!forward_boundary(z,x,a)||!forward_boundary(z,y,b))return 2;\n  dif_rest(z,x);dif_rest(z,y);\n  for(size_t j=0;j<z.n;j+=8){\n   auto u=reduce_word(load8(x.data()+j));\n   auto v=reduce_word(load8(y.data()+j));\n   save8(x.data()+j,shoup8(u,v,k14quot(v)));\n  }\n  dit_prefix(z,x);\n  inverse_boundary(z,x,a);\n  return 0;\n }catch(...){return 3;}\n}\n}\n")
(work/'patch.py').write_text("from pathlib import Path\nimport sys\np=Path(sys.argv[1])\ns=p.read_text()\na='  if(op<2)return run(h,x.data(),op);'\nb=' for(auto h:hs){'\nassert s.count(a)==s.count(b)==1\ns=s.replace(' auto calc=',\"\"\" auto fused=reinterpret_cast<int(*)(void*,uint32_t*,const uint32_t*)>(dlsym(l.handle,\"g6f_product32\"));\n if(bool(fused)!=(arm.find(\"prdu_auto_fused\")==0))return 2;\n auto calc=\"\"\").replace(a,a+\"\"\"\n  if constexpr(sizeof(W)==4){if(fused)return fused(h,x.data(),y.data());}\"\"\")\ns=s.replace('  if(isa)for(int inv=',\"\"\"  if constexpr(sizeof(W)==4){if(fused){\n   for(int side=0;side<2;++side)for(int j:{0,n/2,n-1})for(W v:{W(P),W(P+1),W(~W(0))}){\n    auto a=ta[0],b=tb[0];(side?b:a)[j]=v;\n    if(fused(h,a.data(),b.data())!=2)return 3;\n   }\n  }}\n  if(isa)for(int inv=\"\"\")\np.write_text(s)\n")
p=work/'prepare_g6d.py'
s=change(p.read_text(),"    subprocess.run(['g++'", """    subprocess.run([sys.executable,str(pathlib.Path(__file__).with_name('patch.py')),str(d/'m07_product.cpp')],check=True)
    subprocess.run(['g++'""")
s=change(s,'import argparse','import sys, argparse')
s=change(s,'for (n,c),expect','salts={k:v^0x75ab42cd9e651329 for k,v in salts.items()}\nfor (n,c),expect')
p.write_text(s)
p=work/'run_g6d.sh'
s=change(p.read_text(),'p.with_name(\'run_g6b_build_only.sh\').write_text(s[:s.index(anchor)])',"""code=s[:s.index(anchor)]
spot='sha256sum "$w/"*.cpp'
assert code.count(spot)==1
code=code.replace(spot,'''cat "$w/k16.cpp" ib10/fused.inc > "$w/fused.cpp"
build_arm prdu_auto_fused 0 0 0 0 "$w/fused.cpp"
'''+spot)
p.with_name('run_g6b_build_only.sh').write_text(code)""")
s=change(s,' (cd "$tmp/bench";',' cp "$here/fused.inc" "$tmp/bench/ib10/"\n (cd "$tmp/bench";')
p.write_text(s)
p=work/'g6d_native.py'
s=change(p.read_text(),'    scenarios=sorted({k[:2] for k in m})',"""    m.extend((n,c,4,'prdu_auto_fused',32) for n in (4096,16384) for c in CAPS)
    scenarios=sorted({k[:2] for k in m})""")
s=change(s,'    ref=choose_balanced(cg,cal,scenarios)\n    block=choose_blocked(cg,cal,scenarios)',"""    frozen={k:g for k,g in cg.items() if k[3]!='prdu_auto_fused'}
    ref=choose_balanced(frozen,cal,scenarios)
    block=choose_blocked(frozen,cal,scenarios)""")
s=change(s,"    dump(out/'predictions.json',policies)","""    policies['fused_only']={}
    policies['fused_guard']={}
    for n,c in scenarios:
        label=f'{n}:{c}'
        k=(n,c,4,'prdu_auto_fused',32)
        policies['fused_only'][label]=cg[k]
        stg=plans[label]['stats']['prdu_auto_fused']
        policies['fused_guard'][label]=eg[k] if stg['wins']>=3 and stg['ratio']>=1.01 else ref[label]
    dump(out/'predictions.json',policies)""")
s=s.replace('G6F_FOCUSED_T4','G6F_PRODUCT_T4').replace('170501','191501').replace('170601','191601').replace('170701','191701')
p.write_text(s)
subprocess.run(['bash',str(work/'run_g6d.sh'),str(root),str(out/'native'),'full'],check=True)
