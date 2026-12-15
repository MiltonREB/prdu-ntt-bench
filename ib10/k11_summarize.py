"""K11 paired summaries: aggregate raw matched latencies, not ratios of medians."""
from pathlib import Path
import json,statistics as st,sys
p=Path(sys.argv[1])
flags=set((p/'flags.txt').read_text().split())
auto=512 if {'avx512f','avx512ifma'}<=flags else 2
groups={}
calls=positions=pairs=0
for env,count in [('native',5),('no512',3)]:
 for rep in range(3):
  v=json.loads((p/'results'/f'{env}_{rep}.json').read_text())
  assert v['status']=='PASS_EXACTNESS' and len(v['rows'])==count*27
  seen=set()
  for r in v['rows']:
   k=(env,r['n'],r['op'],r['case'],r['candidate'],r['baseline'])
   assert k not in seen and r['exact'] and r['pairs']==20
   seen.add(k)
   a,b=r['candidate_ns'],r['baseline_ns']
   assert len(a)==len(b)==20 and min(a+b)>0
   for name,isa in [(r['candidate'],r['candidate_isa']),(r['baseline'],r['baseline_isa'])]:
    assert isa==(2 if name.startswith('prdu_forced') else auto if name.startswith('prdu_auto') else 0)
   z=[100*(1-x/y) for x,y in zip(a,b)]
   g=groups.setdefault((env,r['n'],r['op'],r['candidate'],r['baseline']),[])
   g.append(dict(rep=rep,case=r['case'],savings=z,candidate_ns=a,baseline_ns=b,cpu=r['cpu']))
   pairs+=len(a);calls+=2*len(a);positions+=2*len(a)*r['n']
out=[]
for (env,n,op,a,b),g in sorted(groups.items()):
 assert len(g)==9 and len({(x['rep'],x['case']) for x in g})==9
 ss=[s for x in g for s in x['savings']]
 out.append(dict(environment=env,n=n,op=op,candidate=a,baseline=b,pairs=len(ss),wins=sum(s>0 for s in ss),median_saving_pct=st.median(ss),replica_savings_pct=[st.median(s for x in g if x['rep']==r for s in x['savings']) for r in range(3)],candidate_us=st.median(s for x in g for s in x['candidate_ns'])/1000,baseline_us=st.median(s for x in g for s in x['baseline_ns'])/1000))
assert calls==25920 and positions==10227548160,(calls,positions)
assert len({x['cpu'] for g in groups.values() for x in g})==1
v=dict(status='PASS_EXACTNESS',host=(p/'host.txt').read_text().splitlines(),prdu_auto_dispatch=auto,forced_hexl='experimental upstream build without AVX512; not a physical AVX2 host emulation',pairs=pairs,calls=calls,positions=positions,groups=out,scope='single native thread, 3 fresh process repetitions, 20 alternating pairs per case, 3 fixed oracle cases, 3 sizes and 3 operations; no individual RSS comparison; no cross-host aggregation')
(p/'results'/'summary.json').write_text(json.dumps(v,indent=2)+'\n')
print(json.dumps(v,indent=2))
