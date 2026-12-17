import sys,json,zipfile,hashlib,csv,statistics as st,collections
med=st.median
rows=[]
def audit(path):
 z=zipfile.ZipFile(path)
 def read(p):return z.read('native/'+p)
 def obj(p):return json.loads(read('evidence/'+p+'.json'))
 def sha(p):return hashlib.sha256(read(p)).hexdigest()
 host=next(i.split(':',1)[1].strip() for i in read('build/host.txt').decode().splitlines() if 'Model name' in i)
 prov=obj('provenance');plan=obj('plan')
 print(path,host,plan['isa'])
 assert prov['plan_sha256']==sha('evidence/plan.json')
 assert prov['build_commit']=='fbbadc3d57fb318eaa7a6f39647ab58ffda184b2'
 assert sha('evidence/predictions.json')==read('evidence/preholdout.sha256').decode().split()[0]
 assert sha('drivers/reference_manifest.json')==prov['reference_manifest_sha256']
 for p,h in prov['driver'].items():assert sha('drivers/'+p+'/g6_product')==h
 assert set(obj('predictions')) >= {'default32','tuned13','tuned15'}
 assert sha('build/fused.cpp')=='fe61f5750395cad60d544a6a4709b4fb62366f8b31cb59845d46ec83788b7042'
 for name,h in prov['libs'].items():assert sha('build/libs/libd_'+name+'.so')==h
 print(read('build/tuned.txt').decode().splitlines()[:2])
 manifest=json.loads(read('drivers/reference_manifest.json'))
 assert manifest['salts']=={k:v^0x3b7c6a7db1179d83 for k,v in dict(calibration=0xa58371f2,fresh0=0x139a40bc,fresh1=0xc8951247,fresh2=0x6f28a935,fresh3=0x27b931ed,holdout=0xe56ca80f).items()}
 hashes=[]
 for p,h in prov['oracle'].items():
  f='drivers/'+p+'_oracle.txt'
  assert sha(f)==h
  hashes.extend(s.split()[-1] for s in read(f).splitlines())
 assert len(hashes)==len(set(hashes))==108
 assert set(hashes).isdisjoint(open('oldhashes.txt','rb').read().split())
 matrix=set(tuple(k) for k in plan['rows'])
 fused=any(k[3]=='prdu_auto_fused' for k in matrix)
 assert len(matrix)==14*((12 if plan['isa']==512 else 9)+3*int(fused))
 def arm(x):return tuple(x[i] for i in ('n','cap_mib','threads','arm','bits'))
 def load(phase):
  raw_metrics={};data=collections.defaultdict(dict);order=collections.defaultdict(list)
  t=0
  for x in map(json.loads,z.open('native/evidence/'+phase+'.jsonl')):
   k=arm(x);i=x['rep'];v=x['native'];assert i not in data[k]
   assert x['status']==v['status']=='PASS_EXACTNESS' and x['peak_bytes']<=k[1]*2**20 and x['swap_max_bytes']==0
   assert abs(x['verified_products_s']-3*x['call_reps']*4e9/v['verified_wall_ns'])<1e-6
   if phase=='holdout':
    metrics.setdefault(k,[]).append((x['product_us'],x['peak_bytes']/2**20))
   data[k][i]=x['verified_products_s'];order[k[:2],i].append(k);t+=x['wall_s']
  assert set(data)=={k for k in matrix if phase!='fresh' or k[-1]==32}
  assert all(set(r)==set(range(4 if phase=='fresh' else 5)) for r in data.values())
  if plan['isa']==512:
   for (sc,i),b in order.items():
    ids=[next(j for j,k in enumerate(b) if k[3]=='prdu_auto_original_c0_k13_'+suffix and k[4]==32) for suffix in ('0','2')]
    assert ids[1]-ids[0]==(-1 if i%2 else 1)
  print(phase,sum(map(len,data.values())),round(t,2))
  return data
 metrics={}
 cal=load('calibration');fresh=load('fresh');test=load('holdout')
 pred=obj('predictions');report=obj('summary')
 rate=lambda d,k:med(d[k].values())
 for n,c in sorted(set(k[:2] for k in matrix)):
  label=f'{n}:{c}'
  candidates=sorted([k for k in fresh if k[:2]==(n,c)],key=lambda k:(-rate(cal,k),k))
  band=[k for k in candidates if rate(cal,k)>=.98*rate(cal,candidates[0])]
  def spread(k):return (max(cal[k].values())-min(cal[k].values()))/rate(cal,k)
  flags=dict(stability=max(map(spread,candidates[:2]))>.05,tie=len(band)>1)
  ranks=[sorted(candidates,key=lambda k:(-fresh[k][i],k)) for i in range(4)]
  base=tuple(pred['balanced'][label]['key'])
  best=max(rate(test,k) for k in test if k[:2]==(n,c))
  own=max(rate(test,k) for k in candidates)
  for name in pred:
   win=tuple(pred[name][label]['key'])
   if name in flags:
    ok=[]
    for k in candidates:
     if name=='tie' and k not in band and k[3] not in ['prdu_auto_original_c0_k13_0','prdu_auto_original_c0_k13_2']:continue
     v=[fresh[k][i]/fresh[base][i] for i in range(4)]
     if sum(x>1 for x in v)>=3 and med(v)>=1.01:ok.append((med(v),-sum(r.index(k) for r in ranks),k))
    assert win==(max(ok)[2] if flags[name] and ok else base)
   if name in ('default32','tuned13','tuned15'):
    fk=(n,c,4,'prdu_auto_fused'+('' if name=='default32' else name[-2:]),32)
    v=[fresh[fk][i]/fresh[base][i] for i in range(4)]
    assert win==(base if sum(x<1 for x in v)>=3 and med(v)<=.98 else fk)
   if name=='fused_guard':
    fk=(n,c,4,'prdu_auto_fused',32)
    v=[fresh[fk][i]/fresh[base][i] for i in range(4)]
    assert win==(fk if sum(x>1 for x in v)>=3 and med(v)>=1.01 else base)
   chosen=rate(test,win)
   usec=lambda k:med(v[0] for v in metrics[k])
   peak=lambda k:max(v[1] for v in metrics[k])
   rows.append(dict(file=path,phase='product' if fused else 'selector',product_us=usec(win),speedup_compute_pct=100*(1-usec(win)/usec(base)),peak_mib=peak(win),extra_mib=peak(win)-peak(base),host=host,isa=plan['isa'],n=n,cap=c,policy=name,trigger=flags.get(name,''),changed=win!=base,selected=win[3],pps=chosen,gain_pct=100*(chosen/rate(test,base)-1),gap_pct=100*(1-chosen/best),engine_gap=100*(1-own/best),fresh_winners=len(set(r[0] for r in ranks)),rank_min=min(r.index(win)+1 for r in ranks),rank_max=max(r.index(win)+1 for r in ranks)))
 for v in ['13','15']:
  for n in (4096,16384):
   klist=[k for k in test if k[0]==n and k[3]=='prdu_auto_fused'+v]
   print(v,n,'direct gap',med(100*(1-rate(test,k)/max(rate(test,j) for j in test if j[:2]==k[:2])) for k in klist))
 for name,p in report['policies'].items():
  a=[r for r in rows if r['file']==path and r['policy']==name]
  gaps=[r['gap_pct'] for r in a]
  assert len(a)==14 and med(gaps)==p['median_pct'] and max(gaps)==p['max_pct']
  assert p['thresholds_met']==(med(gaps)<=2 and max(gaps)<=5)
  print(name,round(med(gaps),3),round(max(gaps),3),sum(bool(r['trigger']) for r in a),sum(r['gain_pct']>0 for r in a),sum(r['gain_pct']<0 for r in a),[(r['n'],r['cap'],round(r['gap_pct'],2)) for r in a if r['gap_pct']>5])
for path in sys.argv[1:]:audit(path)
with open('resultados.csv','w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
