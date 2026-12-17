from statistics import median as med
import sys,json,zipfile,collections,csv,random,hashlib
arms=[str(v)+'-'+o for v in (13,15) for o in ('fused','candidate')]+['hexl','hexl_shared']
tags=['fresh0','fresh1','fresh2','fresh3','calibration','holdout']
rows=[]
for f in sys.argv[1:]:
 z=zipfile.ZipFile(f)
 cpu=next(l.split(':',1)[1].strip() for l in z.read('cpu.txt').decode().splitlines() if 'Model name' in l)
 print(f,cpu,z.read('tools.txt').decode().strip())
 versions=[int(l.split()[-1].split('.')[0]) for l in z.read('tools.txt').decode().splitlines() if l.startswith('g++')]
 assert versions==[13,15]
 hashes={p:h for h,p in (l.split() for l in z.read('checksums.txt').decode().splitlines())}
 known=json.load(open('inputs.json'))
 series=next(k for k,h in known.items() if h['native/drivers/fresh0/g6_product']==hashes['native/drivers/fresh0/g6_product'])
 assert len([p for p in hashes if p.startswith('native/')])==10
 for p,h in hashes.items():
  if p.startswith('native/'):
   assert known[series].get(p,hashlib.sha256(open('simd/'+p.split('/')[-1],'rb').read()).hexdigest() if p not in known[series] else '')==h
 rng=random.Random(231740)
 it=iter(z.open('raw.jsonl'))
 for n in [4096,16384]:
  data=collections.defaultdict(dict)
  for t in tags:
   order=arms.copy();rng.shuffle(order)
   for i in range(6):
    for arm in order[i:]+order[:i]:
     a=json.loads(next(it))
     assert (a['n'],a['tag'],a['block'],a['key'])==(n,t,i,arm)
     assert a['status']=='PASS_EXACTNESS' and a['threads']==4 and a['reps']==(60 if n==4096 else 24)
     assert a['arm']==(arm if arm.startswith('hexl') else 'prdu_auto_fused')
     assert (a['bits'],a['isa'])==((64,0) if arm.startswith('hexl') else (32,512))
     samples=sum(a['samples'],[])
     assert len(samples)==a['reps']*12 and min(samples)>0
     data[arm][t,i]=(len(samples)*1e9/a['verified_wall_ns'],med(samples)/1000)
  rate=lambda x:med(v[0] for v in data[x].values())
  best=max(arms[-2:],key=rate)
  for k in arms:
   ref=k.split('-')[0]+'-fused' if k.endswith('-candidate') else '13-fused'
   rel=lambda x,b:100*(x/b-1)
   gains=[rel(x,data[ref][j][0]) for j,(x,y) in data[k].items()]
   calc=[-rel(y,data[ref][j][1]) for j,(x,y) in data[k].items()]
   batch=[med(gains[j:j+6]) for j in range(0,36,6)]
   row=dict(series=series,file=f,cpu=cpu,n=n,arm=k,pps=round(rate(k),2),us=round(med(y for x,y in data[k].values()),3),reference=ref,paired_pct=round(med(gains),3),calc_reduction_pct=round(med(calc),3),wins36=sum(x>0 for x in gains),wins6=sum(x>0 for x in batch),best_HEXL=best,vs_HEXL_pct=round(rel(rate(k),rate(best)),3))
   rows.append(row);print(n,k,*list(row.values())[5:])
 assert next(it,None) is None
with open('comparacion.csv','w') as file:
 w=csv.DictWriter(file,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
