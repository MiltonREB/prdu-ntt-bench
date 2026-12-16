"""K16: integrated lazy/compact factorial in API32, identical source controls.
Each fresh process has the frozen oracle, fixed operand cases, CPU affinity,
and per-worker prefix witness from K15. No training or selection from holdout.
"""
import json,os,random,statistics as st,subprocess,sys
from pathlib import Path
p=Path(sys.argv[1])
flags=set((p/'flags.txt').read_text().split())
auto=512 if {'avx512f','avx512ifma'}<=flags else 2
threads=sorted(set([1,min(4,len(os.sched_getaffinity(0)))]))
sizes=(4096,131072,1048576)
inner=3;rounds=9*inner
def name(isa,s,c,m):return f'prdu_{isa}_{s}_c{c}_k13_{m}'
arms=[(name(isa,s,c,m),32) for isa in ('forced','auto') for s in ('original','shifted') for c in (0,1,2) for m in ((0,2) if isa=='auto' and auto==512 else (0,))]
arms += [(name('auto',s,0,0),64) for s in ('original','shifted')]+[('hexl',64),('hexl_shared',64)]
rows=[]
for rep in range(3):
 for n in sizes:
  for t in threads:
   order=arms.copy()
   random.Random(165319+rep*19+n+t).shuffle(order)
   for a,b in order:
    r=subprocess.run([str(p/'k15_native'),str(p/'libs'),'ib10/k8_oracle.txt',a,str(b),str(n),str(t),str(inner)],capture_output=True,text=True,timeout=240,check=True)
    x=json.loads(r.stdout);x['rep']=rep
    assert x['status']=='PASS_EXACTNESS' and (x['arm'],x['bits'],x['n'],x['threads'])==(a,b,n,t)
    assert len(x['samples'])==t and all(len(v)==rounds and min(v)>0 for v in x['samples'])
    assert x['isa']==(2 if a.startswith('prdu_forced') else auto if a.startswith('prdu_auto') else 0)
    assert x['prefix_hits']==[6*inner if a.endswith('_k13_2') else 0]*t
    rows.append(x)
    with (p/'results/raw.jsonl').open('a') as f:f.write(json.dumps(x)+'\n')
groups={}
for x in rows:groups.setdefault((x['arm'],x['bits'],x['n'],x['threads']),[]).append(x)
def op(x,j):return st.median(max(v[i] for v in x['samples']) for start in range(j*3,rounds,9) for i in range(start,start+3))
def save(rr,base,j):return [100*(1-op(x,j)/op(y,j)) for x,y in zip(rr,base)]
summary=[]
for (a,b,n,t),rr in sorted(groups.items()):
 assert len(rr)==3 and [x['rep'] for x in rr]==[0,1,2]
 g=dict(arm=a,bits=b,n=n,threads=t,isa=rr[0]['isa'],rss_kib=max(x['peak_rss_kib'] for x in rr),rss_replicas_kib=[x['peak_rss_kib'] for x in rr],bridge_bytes=rr[0]['bridge_bytes'],verified_mixed_calls_s=st.median(rounds*t*1e9/x['verified_wall_ns'] for x in rr))
 if a.startswith('prdu_'):
  _,isa,s,c,_,m=a.split('_')
  base=groups[name(isa,s,0,int(m)),b,n,t]
  g['saved_bridge_bytes']=base[0]['bridge_bytes']-rr[0]['bridge_bytes']
  assert g['saved_bridge_bytes']==4*n*int(c[1:])
  baseline=groups[name(isa,s,0,0),b,n,t]
 else:baseline=groups['hexl_shared',64,n,t]
 for j,label in enumerate(('forward','inverse','product')):
  g[label+'_us']=st.median(op(x,j) for x in rr)/1000
  g[label+'_replicas_us']=[op(x,j)/1000 for x in rr]
  g[label+'_saving_pct']=st.median(save(rr,baseline,j))
  g[label+'_replica_savings_pct']=save(rr,baseline,j)
  g[label+'_saving_vs_hexl_shared_pct']=st.median(save(rr,groups['hexl_shared',64,n,t],j))
 summary.append(g)
factorial=[]
if auto==512:
 for s in ('original','shifted'):
  for c in (1,2):
   for n in sizes:
    for t in threads:
     cells=[groups[name('auto',s,k,m),32,n,t] for k,m in ((0,0),(0,2),(c,0),(c,2))]
     for j,label in enumerate(('forward','inverse','product')):
      a,b,c0,d=[[op(x,j) for x in rr] for rr in cells]
      effects=dict(lazy_full=[100*(1-y/x) for x,y in zip(a,b)],lazy_compact=[100*(1-y/x) for x,y in zip(c0,d)],compact_historical=[100*(1-y/x) for x,y in zip(a,c0)],compact_lazy=[100*(1-y/x) for x,y in zip(b,d)],combined=[100*(1-y/x) for x,y in zip(a,d)],interaction=[100*(1-w*x/(y*z)) for x,y,z,w in zip(a,b,c0,d)])
      factorial.append(dict(schedule=s,compact=c,n=n,threads=t,op=label,median_saving_pct={k:st.median(v) for k,v in effects.items()},replica_savings_pct=effects))
rankings=[]
for n in sizes:
 for t in threads:
  gg=[g for g in summary if g['n']==n and g['threads']==t]
  def short(g):return {k:g[k] for k in ('arm','bits','product_us','rss_kib','verified_mixed_calls_s')}
  pareto=[g for g in gg if not any(h['rss_kib']<=g['rss_kib'] and h['product_us']<=g['product_us'] and (h['rss_kib']<g['rss_kib'] or h['product_us']<g['product_us']) for h in gg)]
  rankings.append(dict(n=n,threads=t,product_ranking=[short(g) for g in sorted(gg,key=lambda g:g['product_us'])],observed_rss_product_pareto=[short(g) for g in sorted(pareto,key=lambda g:g['rss_kib'])]))
assert len(rows)==3*len(sizes)*len(threads)*len(arms)
q=json.loads((p/'results/quotients.json').read_text())
assert q['checked']==998244353 and q['mismatches']==0
v=dict(status='PASS_EXACTNESS',auto_isa=auto,workers=threads,processes=len(rows),calls=sum(rounds*x['threads'] for x in rows),positions=sum(rounds*x['threads']*x['n'] for x in rows),prefix_hits=sum(sum(x['prefix_hits']) for x in rows),exhaustive_quotients=q,scope='API32 integrated factorial, API64 historical and native HEXL controls; no lazy execution on AVX2-only; independent randomized processes; measured RSS not hard cap; no runtime selector integration; three fixed oracle cases.',groups=summary,factorial=factorial,rankings=rankings)
(p/'results/summary.json').write_text(json.dumps(v,indent=2)+'\n')
print(json.dumps(v,indent=2))
