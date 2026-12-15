"""Summarize native independent-process repeats separately from instrumented profiles."""
import json,sys,statistics as st
from pathlib import Path
p=Path(sys.argv[1])
rr=[json.loads((p/f'native_{j}.json').read_text()) for j in range(3)]
assert all(r['status']=='PASS_EXACTNESS' and len(r['rows'])==36 for r in rr)
groups={}
for j,r in enumerate(rr):
 for x in r['rows']:
  assert x['exact']
  groups.setdefault((x['n'],x['threads'],x['arm']),[]).append(x)
out=[]
for (n,t,a),rows in sorted(groups.items()):
 assert len(rows)==3
 g=dict(n=n,threads=t,arm=a,peak_rss_kib=max(x['peak_rss_kib'] for x in rows))
 for op in ('forward','inverse','product'):
  z=[x['ops'][op]['median_us'] for x in rows]
  ref=[x['ops'][op]['median_us'] for x in groups[n,t,'hexl']]
  g[op]=dict(median_us=st.median(z),replica_us=z,saving_vs_hexl_pct=st.median(100*(1-u/v) for u,v in zip(z,ref)))
 out.append(g)
pr=[json.loads(x) for j in range(3) for x in (p/f'profile_{j}.jsonl').read_text().splitlines()]
assert len(pr)==810
profiles=[]
for n in (4096,131072,1048576):
 for a in ('profile_original','profile_shifted','profile_radix2'):
  z=[x for x in pr if x['n']==n and x['arm']==a]
  assert len(z)==90
  assert all([(h,r) for h,r,_ in x['stages']]==[(h,r) for h,r,_ in z[0]['stages']] for x in z)
  profiles.append(dict(n=n,arm=a,phase_us=[st.median(x['ns'][i] for x in z)/1000 for i in range(6)],stages=[dict(h=h,radix=r,median_us=st.median(x['stages'][i][2] for x in z)/1000) for i,(h,r,_) in enumerate(z[0]['stages'])]))
result=dict(status='PASS_EXACTNESS',calls=sum(x['calls'] for r in rr for x in r['rows']),positions=sum(x['calls']*x['n'] for r in rr for x in r['rows']),processes=sum(len(r['rows']) for r in rr),profile_calls=len(pr),groups=out,profiles=profiles)
(p/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
