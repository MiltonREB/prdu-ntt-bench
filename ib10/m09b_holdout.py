"""M09: hard cgroup-v2 memory.max limits, zero swap, independent product workers.
Only benchmark children enter the temporary cgroup. The orchestrator stays outside.
"""
import os,sys,json,subprocess,random,statistics as st,time
from pathlib import Path
p=Path(sys.argv[1]).resolve()
root=Path('/sys/fs/cgroup')
if os.geteuid()!=0:
 raise SystemExit('M09b requires delegated cgroup write access or sudo')
def read(path):return path.read_text().strip()
def write(path,s):path.write_text(str(s))
def events(path):return {k:int(v) for k,v in (x.split() for x in read(path).splitlines())}
# Do not alter the host controller configuration. Explicit N/A on unavailable delegation.
if not (root/'cgroup.controllers').exists() or 'memory' not in read(root/'cgroup.subtree_control').split():
 v={'status':'N/A_CGROUP','reason':'memory controller not enabled in root cgroup subtree'}
 (p/'results/summary.json').write_text(json.dumps(v,indent=2)+'\n');print(json.dumps(v));sys.exit(0)
uid=int(os.environ.get('SUDO_UID','0'));gid=int(os.environ.get('SUDO_GID','0'))
def trial(cmd,cap,ident):
 cg=root/f'prdu-m09b-{os.getpid()}-{ident}'
 cg.mkdir()
 try:
  if not all((cg/x).exists() for x in ('memory.max','memory.swap.max','memory.peak','memory.events.local','memory.oom.group')):
   raise RuntimeError('required cgroup v2 memory interfaces unavailable')
  write(cg/'memory.max',cap*1048576)
  write(cg/'memory.swap.max',0)
  write(cg/'memory.oom.group',1)
  assert read(cg/'memory.max')==str(cap*1048576) and read(cg/'memory.swap.max')=='0'
  before=events(cg/'memory.events.local')
  def child():
   write(cg/'cgroup.procs',os.getpid())
   if uid!=0:
    os.setgroups([]);os.setgid(gid);os.setuid(uid)
  env=dict(os.environ,OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',OMP_DYNAMIC='FALSE')
  t=time.monotonic()
  proc=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,preexec_fn=child,env=env)
  timedout=False
  try:out,err=proc.communicate(timeout=240)
  except subprocess.TimeoutExpired:
   timedout=True;proc.kill();out,err=proc.communicate()
  after=events(cg/'memory.events.local')
  delta={k:v-before.get(k,0) for k,v in after.items()}
  peak=int(read(cg/'memory.peak'))
  result=dict(cap_mib=cap,cgroup_peak_bytes=peak,swap_max_bytes=0,memory_events=delta,returncode=proc.returncode,wall_s=time.monotonic()-t)
  if timedout: result.update(status='TIMEOUT',stderr=err[-2000:])
  elif delta.get('oom_kill',0)>0 or delta.get('oom_group_kill',0)>0:
   result.update(status='OOM_KILLED',stderr=err[-2000:])
  elif proc.returncode:
   result.update(status='ALLOCATION_FAILURE' if delta.get('oom',0)>0 else 'ERROR',stderr=err[-2000:],stdout=out[-2000:])
  else:
   x=json.loads(out)
   assert x['status']=='PASS_EXACTNESS'
   result.update(status='PASS_EXACTNESS',native=x)
  return result
 finally:
  cg.rmdir()
# Verify capability using a non-benchmark child before committing to campaign.
try:
 cg=root/f'prdu-m09b-probe-{os.getpid()}';cg.mkdir()
 try:
  assert all((cg/x).exists() for x in ('memory.max','memory.swap.max','memory.peak','memory.events.local','memory.oom.group'))
  write(cg/'memory.max',128*1048576);write(cg/'memory.swap.max',0)
  assert read(cg/'memory.max')==str(128*1048576)
 finally:cg.rmdir()
except (OSError,AssertionError) as e:
 v={'status':'N/A_CGROUP','reason':str(e)}
 (p/'results/summary.json').write_text(json.dumps(v,indent=2)+'\n');print(json.dumps(v));sys.exit(0)
flags=set((p/'flags.txt').read_text().split())
auto=512 if {'avx512f','avx512ifma'}<=flags else 2
workers=[t for t in (1,2,4) if t<=len(os.sched_getaffinity(0))]
assert len(os.sched_getaffinity(0))==int(os.environ['M09B_EXPECT_WORKERS']), 'CPU affinity mismatch'
caps=(128,144,160,180,184,188,192,208,212,216,224,256,384)
arms=[(f'prdu_{isa}_original_c{c}_k13_0',32) for isa in ('forced','auto') for c in (0,1,2)]
if auto==512:arms += [(f'prdu_auto_original_c{c}_k13_2',32) for c in (0,2)]+[('prdu_auto_shifted_c2_k13_2',32)]
arms += [('hexl_shared',64),('hexl',64)]
from m08_selector import load,policy,required,calibration_pair
training=load()
n=1048576;reps=3;replicas=2
cal=[]
cal_arms=[a for a,b in arms if a.startswith('prdu')]
def measure_cal(a,t,cap,rep,dest=cal,label='cal'):
 x=trial([str(p/'m09b_product'),str(p/'libs'),str(Path('ib10/k8_oracle.txt').resolve()),a,'32',str(n),str(t),str(reps)],cap,label+'-'+str(len(dest)))
 x.update(rep=rep,arm=a,bits=32,threads=t,n=n)
 if x['status']=='PASS_EXACTNESS':
  y=x['native']
  assert y['isa']==(2 if a.startswith('prdu_forced') else auto)
  assert (y['n'],y['threads'],y['bits'])==(n,t,32)
  assert len(y['samples'])==t and all(len(z)==3*reps and min(z)>0 for z in y['samples'])
  assert y['prefix_hits']==[3*reps if a.endswith('_k13_2') else 0]*t
  x['verified_products_s']=3*reps*t*1e9/y['verified_wall_ns']
  if x['cgroup_peak_bytes']>cap*1048576:x['status']='PEAK_EXCEEDED'
 dest.append(x)
 with (p/('results/calibration.jsonl' if label=='cal' else 'results/'+label+'.jsonl')).open('a') as f:f.write(json.dumps(x)+'\n')
 if x['status']=='ERROR':raise RuntimeError(f'unexplained calibration failure: {x}')
# Calibration separated from all evaluation records. For the 128 MiB target,
# verify a two-worker calibration at 128 only if the 160 MiB probe has margin.
for rep in range(replicas):
 order=[(a,t) for a in cal_arms for t in (1,2) if t in workers]
 random.Random(9153+rep).shuffle(order)
 for a,t in order:measure_cal(a,t,128 if t==1 else 160,rep)
extra=[a for a in cal_arms if calibration_pair(cal,a,2,160) is not None and required(calibration_pair(cal,a,2,160)[0])<=128]
for rep in range(replicas):
 for a in extra:measure_cal(a,2,128,rep)
# Local calibration at 160 requires that separate startup capacity; never use
# its result for lower-cap predictions unless a low-cap probe also passed.
pred={str(cap):policy(training,auto,cap,max(workers),cal) for cap in caps}
old={str(cap):policy(training,auto,cap,max(workers),cal,historical_only=True) for cap in caps}
# Freeze M08 decisions before separate, bounded local boundary probes.
m08_pred=dict(pred)
boundary=[]
boundary_choices={}
for cap in caps:
 key=str(cap); base=m08_pred[key]
 if base is None:
  boundary_choices[key]=[]
  continue
 shortlist=[]
 for a in cal_arms:
  local=[x for x in cal if x['arm']==a]
  for limit in (2,4):
   if limit not in workers or limit<=base['threads']:continue
   # Relax the *model* threshold only to shortlist candidates. Actual probes
   # always use the requested hard cap; no evaluation result is read here.
   proposal=policy(training,auto,max(160,cap+12),limit,local)
   if not proposal or proposal['threads']!=limit:continue
   if proposal['required_mib']>cap+12:continue
   shortlist.append(proposal)
 # At most two challengers, with distinct arm/worker pairs.
 unique={}
 for q in shortlist:
  k=(q['arm'],q['threads'])
  if k not in unique or q['predicted_products_s']>unique[k]['predicted_products_s']:unique[k]=q
 challengers=sorted(unique.values(),key=lambda q:(-q['predicted_products_s'],q['required_mib'],q['arm'],q['threads']))[:2]
 if not challengers:
  boundary_choices[key]=[]
  continue
 candidates=[base]+challengers
 boundary_choices[key]=[dict(arm=q['arm'],threads=q['threads']) for q in candidates]
 local_rows=[]
 for rep in range(replicas):
  order=list(candidates)
  random.Random(916000+cap*10+rep).shuffle(order)
  for q in order:
   measure_cal(q['arm'],q['threads'],cap,rep,dest=boundary,label='boundary')
   local_rows.append(boundary[-1])
 qualified=[]
 for q in candidates:
  pair=calibration_pair(local_rows,q['arm'],q['threads'],cap)
  if pair is not None:
   peak,speed=pair
   qualified.append(dict(q,required_mib=cap,predicted_peak_mib=peak,predicted_products_s=speed,source='M09 separate exact-cap boundary probes'))
 if qualified:
  winner=max(qualified,key=lambda q:(q['predicted_products_s'],-q['predicted_peak_mib'],q['arm']))
  incumbent=next((q for q in qualified if (q['arm'],q['threads'])==(base['arm'],base['threads'])),None)
  # Do not switch on small differences in two-replica calibration.
  pred[key]=incumbent if incumbent and winner['predicted_products_s']<1.03*incumbent['predicted_products_s'] else winner
 else:
  pred[key]=None
# M09b: independent three-replica, exact-cap variant calibration.
# All PRDU variants and all allowed worker counts are included, except T4
# below 160 MiB (predeclared scope restriction, not a proof of infeasibility).
# This intentionally expensive diagnostic is not a production selector.
m09_pred=dict(pred)
variant=[]
variant_plan={}
variant_reps=3
for cap in caps:
 key=str(cap)
 incumbent=m09_pred[key]
 pairs=[(a,t) for a in cal_arms for t in workers if t!=4 or cap>=160]
 variant_plan[key]=[dict(arm=a,threads=t) for a,t in pairs]
 local=[]
 for rep in range(variant_reps):
  order=list(pairs)
  random.Random(882019+cap*100+rep).shuffle(order)
  for a,t in order:
   measure_cal(a,t,cap,rep,dest=variant,label='variant')
   local.append(variant[-1])
 qualified=[]
 for a,t in pairs:
  rr=[x for x in local if (x['arm'],x['threads'])==(a,t)]
  if len(rr)!=variant_reps or not all(x['status']=='PASS_EXACTNESS' and x['cgroup_peak_bytes']<=cap*1048576 for x in rr):continue
  speeds=[x['verified_products_s'] for x in rr]
  speed=st.median(speeds)
  peak=max(x['cgroup_peak_bytes'] for x in rr)/1048576
  qualified.append(dict(arm=a,bits=32,threads=t,required_mib=cap,predicted_peak_mib=peak,predicted_products_s=speed,relative_range_pct=100*(max(speeds)-min(speeds))/speed,source='M09b independent exact-cap three-replica calibration'))
 if not qualified:
  pred[key]=None
  continue
 winner=max(qualified,key=lambda q:(q['predicted_products_s'],-q['predicted_peak_mib'],q['arm']))
 inc=next((q for q in qualified if incumbent and (q['arm'],q['threads'])==(incumbent['arm'],incumbent['threads'])),None)
 pred[key]=inc if inc and inc['predicted_products_s']>=0.99*winner['predicted_products_s'] else winner
(p/'results/predictions.json').write_text(json.dumps({'unified':pred,'m08':m08_pred,'m09':m09_pred,'historical_only':old,'boundary_shortlists':boundary_choices,'variant_plan':variant_plan},indent=2)+'\n')
import hashlib
(p/'results/preholdout.sha256').write_text(hashlib.sha256((p/'results/predictions.json').read_bytes()).hexdigest()+'  predictions.json\n')
# Distinct evaluation replicas; none is used to choose a candidate.
replicas=3
rows=[]
for rep in range(replicas):
 order=[(cap,t,a,b) for cap in caps for t in workers for a,b in arms]
 random.Random(1278163+rep).shuffle(order)
 for cap,t,a,b in order:
  x=trial([str(p/'m09b_product'),str(p/'libs'),str(Path('ib10/k8_oracle.txt').resolve()),a,str(b),str(n),str(t),str(reps)],cap,len(rows))
  x.update(rep=rep,arm=a,bits=b,threads=t,n=n)
  if x['status']=='PASS_EXACTNESS':
   y=x['native']
   assert y['isa']==(2 if a.startswith('prdu_forced') else auto if a.startswith('prdu_auto') else 0)
   assert len(y['samples'])==t and all(len(z)==3*reps and min(z)>0 for z in y['samples'])
   assert (y['n'],y['threads'],y['bits'])==(n,t,b)
   assert y['prefix_hits']==[3*reps if a.endswith('_k13_2') else 0]*t
   round_ns=[max(z[i] for z in y['samples']) for i in range(3*reps)]
   x.update(product_us=st.median(round_ns)/1000,compute_products_s=3*reps*t*1e9/sum(round_ns),verified_products_s=3*reps*t*1e9/y['verified_wall_ns'],rss_kib=y['peak_rss_kib'])
  rows.append(x)
  with (p/'results/raw.jsonl').open('a') as f:f.write(json.dumps(x)+'\n')
  if x['status']=='ERROR':raise RuntimeError(f'unexplained benchmark failure: {x}')
groups=[]
for cap in caps:
 for t in workers:
  for a,b in arms:
   rr=[x for x in rows if (x['cap_mib'],x['threads'],x['arm'],x['bits'])==(cap,t,a,b)]
   assert len(rr)==replicas
   good=[x for x in rr if x['status']=='PASS_EXACTNESS']
   g=dict(cap_mib=cap,threads=t,arm=a,bits=b,outcomes=[x['status'] for x in rr],passes=len(good),peak_cgroup_mib=max(x['cgroup_peak_bytes'] for x in rr)/1048576)
   if len(good)==replicas and g['peak_cgroup_mib']<=cap:
    g.update(product_us=st.median(x['product_us'] for x in good),verified_products_s=st.median(x['verified_products_s'] for x in good),compute_products_s=st.median(x['compute_products_s'] for x in good),peak_rss_mib=max(x['rss_kib'] for x in good)/1024)
   groups.append(g)
eligible=[g for g in groups if 'verified_products_s' in g]
frontier=[]
for cap in caps:
 gg=[g for g in eligible if g['cap_mib']==cap]
 base=[g for g in gg if g['arm'] in ('prdu_forced_original_c0_k13_0','prdu_auto_original_c0_k13_0')]
 hexl=[g for g in gg if g['arm'].startswith('hexl')]
 def best(v):return max(v,key=lambda g:g['verified_products_s']) if v else None
 w,b,h=best(gg),best(base),best(hexl)
 frontier.append(dict(cap_mib=cap,winner=w,baseline_best=b,hexl_best=h,improvement_vs_baseline_pct=100*(w['verified_products_s']/b['verified_products_s']-1) if w and b else None))
assert len(rows)==replicas*len(caps)*len(workers)*len(arms)
q=json.loads((p/'results/quotients.json').read_text())
assert q['checked']==998244353 and q['mismatches']==0
v=dict(status='COMPLETE_UNIFIED_BUDGET_CATALOG',auto_isa=auto,workers=workers,trials=len(rows),counts={s:sum(x['status']==s for x in rows) for s in sorted({x['status'] for x in rows})},verified_product_calls=sum(3*reps*x['threads'] for x in rows if x['status']=='PASS_EXACTNESS'),prefix_hits=sum(sum(x['native']['prefix_hits']) for x in rows if x['status']=='PASS_EXACTNESS'),exhaustive_quotients=q,frontier=frontier,groups=groups,scope='Hard cgroup v2 caps and zero swap; integrated PRDU API32 catalog; native HEXL API64 controls; same three fixed product cases; lazy only on actual AVX512 dispatch; two successful replicas required; observed catalog for future independent selector test, not a selector validation.')
evaluations=[]
for f in frontier:
 cap=f['cap_mib'];winner=f['winner']
 def find(choice):
  return next((g for g in groups if choice and (g['cap_mib'],g['arm'],g['bits'],g['threads'])==(cap,choice['arm'],choice['bits'],choice['threads'])),None)
 a,b=find(pred[str(cap)]),find(old[str(cap)])
 m=find(m08_pred[str(cap)])
 z=find(m09_pred[str(cap)])
 def ok(g):return bool(g and 'verified_products_s' in g)
 def regret(g):return 100*(1-g['verified_products_s']/winner['verified_products_s']) if ok(g) and winner else None
 evaluations.append(dict(cap_mib=cap,prediction=pred[str(cap)],selected=a,selector_pass=ok(a),regret_pct=regret(a),historical_prediction=old[str(cap)],historical_selected=b,historical_pass=ok(b),historical_regret_pct=regret(b),gain_vs_historical_selector_pct=100*(a['verified_products_s']/b['verified_products_s']-1) if ok(a) and ok(b) else None,oracle=winner,m09_prediction=m09_pred[str(cap)],m09_selected=z,m09_pass=ok(z),m09_regret_pct=regret(z),gain_vs_m09_pct=100*(a['verified_products_s']/z['verified_products_s']-1) if ok(a) and ok(z) else None,m08_prediction=m08_pred[str(cap)],m08_selected=m,m08_pass=ok(m),m08_regret_pct=regret(m),gain_vs_m08_pct=100*(a['verified_products_s']/m['verified_products_s']-1) if ok(a) and ok(m) else None))
v.update(status='COMPLETE_VARIANT_SELECTOR_HOLDOUT',calibration_trials=len(cal),calibration_passes=sum(x['status']=='PASS_EXACTNESS' for x in cal),calibration_wall_s=sum(x['wall_s'] for x in cal),boundary_trials=len(boundary),boundary_passes=sum(x['status']=='PASS_EXACTNESS' for x in boundary),boundary_wall_s=sum(x['wall_s'] for x in boundary),boundary_shortlists=boundary_choices,variant_trials=len(variant),variant_passes=sum(x['status']=='PASS_EXACTNESS' for x in variant),variant_wall_s=sum(x['wall_s'] for x in variant),variant_plan=variant_plan,selector_passes=sum(e['selector_pass'] for e in evaluations),selector_attempts=len(caps),selector_abstentions=sum(e['prediction'] is None for e in evaluations),predictions=pred,historical_predictions=old,evaluations=evaluations,scope='Independent holdout of frozen M07 catalog; local 1/2-worker calibration plus separate exact-cap boundary probes with at most two higher-worker challengers per cap; M09b additional three-replica exact-cap calibration across PRDU variants and worker counts (T4 only at >=160 MiB); predictions precommitted and hashed before evaluation. Boundary and variant probe costs reported separately. 160 MiB startup capacity for separate calibration; lower-cap prediction uses only lower-cap probes. AVX2-only uses forced-AVX2 training proxy. Product n=1048576, cgroup zero swap, three independent evaluation replicas. Historical-only selector uses same model restricted to C0/K13=0. Calibration overhead excluded from steady-state throughput. Not runtime integration or general memory guarantee.')
(p/'results/summary.json').write_text(json.dumps(v,indent=2)+'\n')
print(json.dumps(v,indent=2))
