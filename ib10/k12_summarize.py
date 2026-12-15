import json,statistics as st,sys
from pathlib import Path
p=Path(sys.argv[1]);flags=set((p/'flags.txt').read_text().split())
isa=512 if {'avx512f','avx512ifma'}<=flags else 2
groups={};calls=positions=pairs=0
for rep in range(3):
 v=json.loads((p/'results'/f'native_{rep}.json').read_text())
 assert v['status']=='PASS_EXACTNESS' and len(v['rows'])==162
 seen=set()
 for r in v['rows']:
  k=(r['n'],r['op'],r['candidate'],r['baseline'],r['case'])
  assert k not in seen and r['exact'] and r['pairs']==20
  seen.add(k)
  a,b=r['candidate_ns'],r['baseline_ns']
  assert len(a)==len(b)==20 and min(a+b)>0
  for name,i in ((r['candidate'],r['candidate_isa']),(r['baseline'],r['baseline_isa'])):
   assert i==(isa if name.startswith('prdu_auto') else 0)
  groups.setdefault(k[:-1],[]).append((rep,r['case'],a,b))
  pairs+=20;calls+=40;positions+=40*r['n']
out=[]
for (n,op,a,b),rr in sorted(groups.items()):
 assert len(rr)==9 and len({(r,c) for r,c,_,_ in rr})==9
 savings=[100*(1-x/y) for _,_,aa,bb in rr for x,y in zip(aa,bb)]
 out.append(dict(n=n,op=op,candidate=a,baseline=b,pairs=len(savings),wins=sum(s>0 for s in savings),median_saving_pct=st.median(savings),replica_savings_pct=[st.median(100*(1-x/y) for r,_,aa,bb in rr if r==j for x,y in zip(aa,bb)) for j in range(3)],candidate_us=st.median(x for _,_,aa,_ in rr for x in aa)/1000,baseline_us=st.median(y for _,_,_,bb in rr for y in bb)/1000))
assert calls==19440 and positions==7670661120
v=dict(status='PASS_EXACTNESS',isa_dispatch=isa,calls=calls,pairs=pairs,positions=positions,scope='single pinned CPU; three processes; fixed oracle; no RSS ranking; no cross-host aggregation',groups=out)
(p/'results'/'summary.json').write_text(json.dumps(v,indent=2)+'\n')
print(json.dumps(v,indent=2))
