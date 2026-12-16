"""K15: same native oracle and randomized fresh process comparisons.
External engines are pinned by ib03/sources.lock; full operation including
common pointwise product, not a cryptosystem benchmark.
"""
import json,os,random,statistics as st,subprocess,sys
from pathlib import Path
p=Path(sys.argv[1])
flags=set((p/'flags.txt').read_text().split())
auto=512 if {'avx512f','avx512ifma'}<=flags else 2
threads=sorted(set([1,min(4,len(os.sched_getaffinity(0)))]))
sizes=(4096,131072,1048576)
reps=3; inner=3; rounds=9*inner
prdu=[('prdu_forced_original',32),('prdu_auto_original_k13_0',32),('prdu_auto_shifted_k13_0',32),('prdu_forced_original',64),('prdu_auto_original_k13_0',64)]
prdu += [(f'prdu_{isa}_compact{m}',32) for isa in ('forced','auto') for m in (1,2)]
if auto==512:prdu += [('prdu_auto_original_k13_2',32),('prdu_auto_shifted_k13_2',32)]
external=[('hexl',64),('hexl_shared',64),('seal',64),('openfhe',64),('root_io',64)]
def arms(n):return prdu+external+([('ibm_scalar',64)] if n<=131072 else [])
rows=[]
for rep in range(reps):
 for n in sizes:
  for t in threads:
   order=arms(n)
   random.Random(610721+rep*19+n+t).shuffle(order)
   for a,b in order:
    r=subprocess.run([str(p/'k15_native'),str(p/'libs'),'ib10/k8_oracle.txt',a,str(b),str(n),str(t),str(inner)],capture_output=True,text=True,timeout=300,check=True)
    x=json.loads(r.stdout);x['rep']=rep
    assert x['status']=='PASS_EXACTNESS' and (x['arm'],x['bits'],x['n'],x['threads'])==(a,b,n,t)
    assert len(x['samples'])==t and all(len(v)==rounds and min(v)>0 for v in x['samples'])
    if a.startswith('prdu_'):assert x['isa']==(2 if a.startswith('prdu_forced') else auto)
    assert x['prefix_hits']==[6*inner if a.endswith('_k13_2') else 0]*t
    rows.append(x)
    with (p/'results/raw.jsonl').open('a') as f:f.write(json.dumps(x)+'\n')
groups={}
for x in rows:groups.setdefault((x['arm'],x['bits'],x['n'],x['threads']),[]).append(x)
def op(x,j):return st.median(max(v[i] for v in x['samples']) for start in range(j*3,rounds,9) for i in range(start,start+3))
summary=[]
for (a,b,n,t),rr in sorted(groups.items()):
 assert len(rr)==reps and [x['rep'] for x in rr]==list(range(reps))
 g=dict(arm=a,bits=b,n=n,threads=t,isa=rr[0]['isa'],rss_kib=max(x['peak_rss_kib'] for x in rr),rss_replicas_kib=[x['peak_rss_kib'] for x in rr],bridge_bytes=rr[0]['bridge_bytes'],verified_mixed_calls_s=st.median(rounds*t*1e9/x['verified_wall_ns'] for x in rr))
 for j,name in enumerate(('forward','inverse','product')):
  g[name+'_us']=st.median(op(x,j) for x in rr)/1000
  g[name+'_replicas_us']=[op(x,j)/1000 for x in rr]
  ref=groups['hexl_shared',64,n,t]
  g[name+'_saving_vs_hexl_shared_pct']=st.median(100*(1-op(x,j)/op(y,j)) for x,y in zip(rr,ref))
 summary.append(g)
rankings=[]
for n in sizes:
 for t in threads:
  gg=[g for g in summary if g['n']==n and g['threads']==t]
  def short(g):return dict(arm=g['arm'],bits=g['bits'],product_us=g['product_us'],rss_kib=g['rss_kib'],verified_mixed_calls_s=g['verified_mixed_calls_s'])
  pareto=[g for g in gg if not any(h['rss_kib']<=g['rss_kib'] and h['product_us']<=g['product_us'] and (h['rss_kib']<g['rss_kib'] or h['product_us']<g['product_us']) for h in gg)]
  rankings.append(dict(n=n,threads=t,product_ranking=[short(g) for g in sorted(gg,key=lambda x:x['product_us'])],observed_rss_product_pareto=[short(g) for g in sorted(pareto,key=lambda x:x['rss_kib'])]))
assert len(rows)==reps*len(threads)*sum(len(arms(n)) for n in sizes)
v=dict(status='PASS_EXACTNESS',auto_isa=auto,workers=threads,processes=len(rows),calls=sum(rounds*x['threads'] for x in rows),positions=sum(rounds*x['threads']*x['n'] for x in rows),prefix_hits=sum(sum(x['prefix_hits']) for x in rows),scope='Pinned external native negacyclic adapters, IBM scalar excluded at 1M per prior supported scope; no IBM IFMA inverse; SEAL with HEXL disabled; PRDU API32 vs external API64, also PRDU API64 controls; three fixed operand cases; randomized independent processes, shared PRDU and HEXL shared control, other external plans independent per worker; observed RSS not enforced caps; no combined K14+K13b; no general claim for other moduli or applications.',groups=summary,rankings=rankings)
(p/'results/summary.json').write_text(json.dumps(v,indent=2)+'\n')
print(json.dumps(v,indent=2))
