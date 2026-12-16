"""K14 independent-process comparisons against full tables on the same ISA."""
import json,os,random,statistics as st,subprocess,sys
from pathlib import Path
p=Path(sys.argv[1])
flags=set((p/'flags.txt').read_text().split())
auto=512 if {'avx512f','avx512ifma'}<=flags else 2
threads=sorted(set([1,min(4,len(os.sched_getaffinity(0)))]))
arms=[(f'prdu_{isa}_compact{mode}',32) for isa in ('forced','auto') for mode in (0,1,2)]+[(f'prdu_{isa}_compact0',64) for isa in ('forced','auto')]
rows=[]
for rep in range(3):
 for n in (4096,131072,1048576):
  for t in threads:
   order=arms.copy()
   random.Random(74189+rep*19+n+t).shuffle(order)
   for a,b in order:
    r=subprocess.run([str(p/'m01_native'),str(p/'libs'),'ib10/k8_oracle.txt',a,str(b),str(n),str(t),'5'],capture_output=True,text=True,timeout=240,check=True)
    x=json.loads(r.stdout);x['rep']=rep
    assert x['status']=='PASS_EXACTNESS' and (x['arm'],x['bits'],x['n'],x['threads'])==(a,b,n,t)
    assert len(x['samples'])==t and all(len(v)==45 and min(v)>0 for v in x['samples'])
    assert x['isa']==(2 if a.startswith('prdu_forced') else auto)
    rows.append(x)
    with (p/'results/raw.jsonl').open('a') as f:f.write(json.dumps(x)+'\n')
groups={}
for x in rows:groups.setdefault((x['arm'],x['bits'],x['n'],x['threads']),[]).append(x)
def op(x,j):return st.median(max(v[i] for v in x['samples']) for start in range(j*3,45,9) for i in range(start,start+3))
summary=[]
for (a,b,n,t),rr in sorted(groups.items()):
 assert len(rr)==3 and [x['rep'] for x in rr]==[0,1,2]
 base=groups[a[:-1]+'0',b,n,t]
 saved=base[0]['bridge_bytes']-rr[0]['bridge_bytes']
 assert saved==4*n*int(a[-1]),(a,n,saved)
 g=dict(arm=a,bits=b,n=n,threads=t,isa=rr[0]['isa'],rss_kib=max(x['peak_rss_kib'] for x in rr),rss_replicas_kib=[x['peak_rss_kib'] for x in rr],bridge_bytes=rr[0]['bridge_bytes'],saved_bridge_bytes=saved,verified_mixed_calls_s=st.median(45*t*1e9/x['verified_wall_ns'] for x in rr))
 for j,name in enumerate(('forward','inverse','product')):
  g[name+'_us']=st.median(op(x,j) for x in rr)/1000
  effects=[100*(1-op(x,j)/op(y,j)) for x,y in zip(rr,base)]
  g[name+'_saving_pct']=st.median(effects)
  g[name+'_replica_savings_pct']=effects
 summary.append(g)
assert len(rows)==3*3*len(threads)*len(arms)
q=json.loads((p/'results/quotients.json').read_text())
assert q['checked']==998244353 and q['mismatches']==0
v=dict(status='PASS_EXACTNESS',auto_isa=auto,workers=threads,processes=len(rows),calls=sum(45*x['threads'] for x in rows),positions=sum(45*x['threads']*x['n'] for x in rows),exhaustive_quotients=q,scope='Randomized independent processes, matching replica IDs; native API32 compact modes against API32 historical; API64 historical controls; RSS includes harness; saved bridge bytes exclude Plan; no hard memory budget. AVX2 boundary reconstruction on both ISA dispatches.',groups=summary)
(p/'results/summary.json').write_text(json.dumps(v,indent=2)+'\n')
print(json.dumps(v,indent=2))
