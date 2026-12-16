"""K13c factorial: matched replicate IDs, fresh processes, randomized arm order.
Compare effects on full operations, not sum of gains from different campaigns.
"""
import json,os,random,statistics as st,subprocess,sys
from pathlib import Path
p=Path(sys.argv[1])
threads=sorted(set([1,min(4,len(os.sched_getaffinity(0)))]))
schedules=('original','shifted')
arms=[(f'prdu_auto_{s}_k13_{m}',b) for s in schedules for m in (0,2) for b in (32,64)]+[('prdu_forced_original',32),('prdu_forced_original',64),('hexl',64),('hexl_shared',64)]
rows=[]
for rep in range(3):
 for n in (4096,131072,1048576):
  for t in threads:
   order=arms.copy()
   random.Random(893121+rep*19+n+t).shuffle(order)
   for a,b in order:
    r=subprocess.run([str(p/'k13c_native'),str(p/'libs'),'ib10/k8_oracle.txt',a,str(b),str(n),str(t),'5'],capture_output=True,text=True,timeout=240,check=True)
    x=json.loads(r.stdout);x['rep']=rep
    assert x['status']=='PASS_EXACTNESS' and (x['arm'],x['bits'],x['n'],x['threads'])==(a,b,n,t)
    assert len(x['samples'])==t and all(len(v)==45 and min(v)>0 for v in x['samples'])
    assert x['isa']==(2 if a.startswith('prdu_forced') else 512 if a.startswith('prdu_auto') else 0)
    assert x['prefix_hits']==[30 if a.endswith('_k13_2') else 0]*t
    rows.append(x)
    with (p/'results/raw.jsonl').open('a') as f:f.write(json.dumps(x)+'\n')
groups={}
for x in rows:groups.setdefault((x['arm'],x['bits'],x['n'],x['threads']),[]).append(x)
def op(x,j):return st.median(max(v[i] for v in x['samples']) for start in range(j*3,45,9) for i in range(start,start+3))
summary=[]
for (a,b,n,t),rr in sorted(groups.items()):
 assert len(rr)==3 and [x['rep'] for x in rr]==[0,1,2]
 g=dict(arm=a,bits=b,n=n,threads=t,isa=rr[0]['isa'],rss_kib=max(x['peak_rss_kib'] for x in rr),rss_replicas_kib=[x['peak_rss_kib'] for x in rr],bridge_bytes=rr[0]['bridge_bytes'],operand_bytes=rr[0]['operand_bytes'],verified_mixed_calls_s=st.median(45*t*1e9/x['verified_wall_ns'] for x in rr))
 for j,name in enumerate(('forward','inverse','product')):
  g[name+'_us']=st.median(op(x,j) for x in rr)/1000
  g[name+'_replicas_us']=[op(x,j)/1000 for x in rr]
 summary.append(g)
factorial=[]
def gain(a,b):return 100*(1-a/b)
for s in schedules:
 for n in (4096,131072,1048576):
  for t in threads:
   cells={(m,b):groups[f'prdu_auto_{s}_k13_{m}',b,n,t] for m in (0,2) for b in (32,64)}
   for j,name in enumerate(('forward','inverse','product')):
    a,b,c,d=[[op(x,j) for x in cells[key]] for key in ((0,64),(0,32),(2,64),(2,32))]
    # Positive savings; interaction is multiplicative relative to independent effects.
    effects=dict(api32_old=[gain(y,x) for x,y in zip(a,b)],api32_lazy=[gain(y,x) for x,y in zip(c,d)],lazy_api64=[gain(y,x) for x,y in zip(a,c)],lazy_api32=[gain(y,x) for x,y in zip(b,d)],combined=[gain(y,x) for x,y in zip(a,d)],interaction=[100*(1-w*x/(y*z)) for x,y,z,w in zip(a,b,c,d)])
    hexl=groups['hexl_shared',64,n,t]
    effects['combined_vs_hexl_shared']=[gain(y,op(x,j)) for x,y in zip(hexl,d)]
    factorial.append(dict(schedule=s,n=n,threads=t,op=name,median_saving_pct={k:st.median(v) for k,v in effects.items()},replica_savings_pct=effects))
assert len(rows)==3*3*len(threads)*len(arms)
v=dict(status='PASS_EXACTNESS',auto_isa=512,workers=threads,processes=len(rows),calls=sum(45*x['threads'] for x in rows),positions=sum(45*x['threads']*x['n'] for x in rows),prefix_hits=sum(sum(x['prefix_hits']) for x in rows),scope='Randomized independent processes, matched replica IDs (not back-to-back paired calls), same fixed cases; per-worker prefix execution confirmed; RSS includes benchmark harness; no enforced limits; native HEXL API64 controls; mixed throughput includes verification. Interaction is multiplicative, positive means combined latency below independent-effect prediction.',groups=summary,factorial=factorial)
(p/'results/summary.json').write_text(json.dumps(v,indent=2)+'\n')
print(json.dumps(v,indent=2))
