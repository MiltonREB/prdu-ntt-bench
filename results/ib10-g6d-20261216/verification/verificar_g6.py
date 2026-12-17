import csv,json,zipfile,hashlib,collections,statistics as st
from pathlib import Path
def digest(x):return hashlib.sha256(x).hexdigest()
rows=[]
for host,num,sha in [('9V45',17047188386,'63479cdc4028c4c2624f594786b7f7362909113e95a78b4c072ad0e4a1fa2a6d'),('9V74',17048463227,'b6680ad9a9f8fa2ee55b2297d8f28323d1ad0af5d52f05ae2df9a8e67d8c091b')]:
 path=Path(str(num)+'.zip')
 assert digest(path.read_bytes())==sha
 z=zipfile.ZipFile(path)
 def read(name):return z.read('evidence/'+name)
 assert digest(read('predictions.json'))==read('preholdout.sha256').decode().split()[0]
 pred=json.loads(read('predictions.json'))
 pol=json.loads(read('summary.json'))['policies']
 for f in ['calibration','holdout']:
  assert digest(z.read('drivers/'+f+'/g6_product'))==json.loads(read('provenance.json'))['driver'][f]
  d=collections.defaultdict(dict)
  for r in map(json.loads,read(f+'.jsonl').splitlines()):
   k=tuple(r[i] for i in ['n','cap_mib','threads','arm','bits'])
   assert r['rep'] not in d[k]
   good=r['status']=='PASS_EXACTNESS'
   assert good or (r['status']=='OOM_KILLED' and r['memory_events']['oom_kill']>0)
   d[k][r['rep']]=r['verified_products_s'] if good and r['peak_bytes']<=k[1]*2**20 else None
  reps=set(next(iter(d.values())))
  assert len(d)==1260 and len(reps)==5 and all(set(x)==reps for x in d.values())
 viable={k:v for k,v in d.items() if None not in v.values()}
 for omit in [None]+sorted(reps):
  score={k:st.median(s for i,s in v.items() if i!=omit) for k,v in viable.items()}
  best=collections.defaultdict(float)
  for k,s in score.items():best[k[:2]]=max(best[k[:2]],s)
  for name,policy in pol.items():
   gaps=[]
   for e in policy['evaluations']:
    n,c=e['n'],e['cap_mib']
    k=tuple(pred[name][f'{n}:{c}']['key'])
    assert k==tuple(e['selected']['key']) and k[:2]==(n,c)
    gap=100*(1-score[k]/best[n,c])
    gaps.append(gap)
    if omit is None:
     assert score[k]==e['selected']['verified_products_s'] and best[n,c]==e['oracle']['verified_products_s']
    rows.append([host,name,'full' if omit is None else omit,*k,score[k],best[n,c],gap])
   assert len(gaps)==len(best)==35
   ok=st.median(gaps)<=2 and max(gaps)<=5
   if omit is None:
    assert ok==policy['thresholds_met'] and abs(max(gaps)-policy['max_pct'])<1e-8 and abs(st.median(gaps)-policy['median_pct'])<1e-8
   if name=='hybrid_control':print(host,omit,round(st.median(gaps),3),round(max(gaps),3),ok)
assert len(rows)==2100
with open('verificacion.csv','w',newline='') as f:
 w=csv.writer(f);w.writerow('host policy omitted n cap threads arm bits pps best gap_pct'.split());w.writerows(rows)
