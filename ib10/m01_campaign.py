"""Independent-process M01 trials; identical operand cases and randomized arm order."""
import json,os,random,statistics as st,subprocess,sys
from pathlib import Path
p=Path(sys.argv[1])
flags=set((p/'flags.txt').read_text().split())
auto=512 if {'avx512f','avx512ifma'}<=flags else 2
# Actual CPU availability; 4 workers when possible, otherwise 2 on local hosts.
allowed=len(os.sched_getaffinity(0))
threads=sorted(set([1,min(4,allowed)]))
arms=[(a,b) for a in ('prdu_forced_original','prdu_forced_shifted','prdu_auto_original','prdu_auto_shifted') for b in (32,64)]+[('hexl',64),('hexl_shared',64)]
rows=[]
for rep in range(3):
 for n in (4096,131072,1048576):
  for t in threads:
   order=arms.copy()
   random.Random(123891+rep*19+n+t).shuffle(order)
   for a,b in order:
    r=subprocess.run([str(p/'m01_native'),str(p/'libs'),'ib10/k8_oracle.txt',a,str(b),str(n),str(t),'5'],capture_output=True,text=True,timeout=240,check=True)
    x=json.loads(r.stdout);x['rep']=rep
    assert x['status']=='PASS_EXACTNESS' and len(x['samples'])==t
    assert all(len(v)==45 and min(v)>0 for v in x['samples'])
    assert x['isa']==(2 if a.startswith('prdu_forced') else auto if a.startswith('prdu_auto') else 0)
    rows.append(x)
    with (p/'results/raw.jsonl').open('a') as f:f.write(json.dumps(x)+'\n')
groups={}
for x in rows:groups.setdefault((x['arm'],x['bits'],x['n'],x['threads']),[]).append(x)
summary=[]
for (a,b,n,t),rr in sorted(groups.items()):
 assert len(rr)==3
 def op(x,j):return st.median(max(v[i] for v in x['samples']) for i in range(j*3,45,9) for i in range(i,i+3))
 g=dict(arm=a,bits=b,n=n,threads=t,isa=rr[0]['isa'],rss_kib=max(x['peak_rss_kib'] for x in rr),rss_replicas_kib=[x['peak_rss_kib'] for x in rr],bridge_bytes=rr[0]['bridge_bytes'],operand_bytes=rr[0]['operand_bytes'],verified_mixed_calls_s=st.median(45*t*1e9/x['verified_wall_ns'] for x in rr))
 for j,name in enumerate(('forward','inverse','product')):
  g[name+'_us']=st.median(op(x,j) for x in rr)/1000
  if b==32:
   wide=groups[a,64,n,t]
   g[name+'_saving_pct']=st.median(100*(1-op(x,j)/op(y,j)) for x,y in zip(rr,wide))
 summary.append(g)
assert len(rows)==3*3*len(threads)*len(arms)
v=dict(status='PASS_EXACTNESS',auto_isa=auto,workers=threads,processes=len(rows),calls=sum(45*x['threads'] for x in rows),positions=sum(45*x['threads']*x['n'] for x in rows),scope='3 independent processes per configuration; three fixed cases; checked native 32-bit ABI vs same library 64-bit ABI; RSS includes operands, oracle verification, allocator and runtime; memory limits are not enforced; HEXL native ISA not restricted on AVX512 hosts',groups=summary)
(p/'results/summary.json').write_text(json.dumps(v,indent=2)+'\n')
print(json.dumps(v,indent=2))
