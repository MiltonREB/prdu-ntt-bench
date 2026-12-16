"""M06: hard cgroup-v2 memory.max limits, zero swap, independent product workers.
Only benchmark children enter the temporary cgroup. The orchestrator stays outside.
"""
import os,sys,json,subprocess,random,statistics as st,time
from pathlib import Path
p=Path(sys.argv[1]).resolve()
root=Path('/sys/fs/cgroup')
if os.geteuid()!=0:
 raise SystemExit('M06 requires delegated cgroup write access or sudo')
def read(path):return path.read_text().strip()
def write(path,s):path.write_text(str(s))
def events(path):return {k:int(v) for k,v in (x.split() for x in read(path).splitlines())}
# Do not alter the host controller configuration. Explicit N/A on unavailable delegation.
if not (root/'cgroup.controllers').exists() or 'memory' not in read(root/'cgroup.subtree_control').split():
 v={'status':'N/A_CGROUP','reason':'memory controller not enabled in root cgroup subtree'}
 (p/'results/summary.json').write_text(json.dumps(v,indent=2)+'\n');print(json.dumps(v));sys.exit(0)
uid=int(os.environ.get('SUDO_UID','0'));gid=int(os.environ.get('SUDO_GID','0'))
def trial(cmd,cap,ident):
 cg=root/f'prdu-m06b-{os.getpid()}-{ident}'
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
 cg=root/f'prdu-m06b-probe-{os.getpid()}';cg.mkdir()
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
workers=[t for t in (1,2,4,8) if t<=len(os.sched_getaffinity(0))]
arms=[(a,b) for a in ('prdu_forced_original','prdu_auto_original') for b in (32,64)]+[('prdu_forced_shifted',32),('prdu_auto_shifted',32),('hexl',64),('hexl_shared',64)]
from m06_selector import policy as old_policy,load
from m06b_selector import policy
training=load()
caps=(128,160,184,192,200,208,216,224,256,384)
n=1048576;reps=3
# Measure only one and two workers before predicting all budgets.
# These calibration records are distinct from all subsequent evaluation trials.
cal=[]
cal_arms=[a for a,b in arms if a.startswith('prdu') and b==32]
for rep in range(2):
 order=[(t,a) for t in (1,2) if t in workers for a in cal_arms]
 random.Random(51389+rep).shuffle(order)
 for t,a in order:
  cap=128 if t==1 else 160
  x=trial([str(p/'m06b_product'),str(p/'libs'),str(Path('ib10/k8_oracle.txt').resolve()),a,'32',str(n),str(t),str(reps)],cap,'cal-'+str(len(cal)))
  x.update(rep=rep,arm=a,bits=32,threads=t,n=n)
  if x['status']=='PASS_EXACTNESS':
   y=x['native']
   assert y['isa']==(2 if a.startswith('prdu_forced') else auto)
   assert (y['n'],y['threads'],y['bits'])==(n,t,32)
   assert len(y['samples'])==t and all(len(z)==3*reps and min(z)>0 for z in y['samples'])
   x['verified_products_s']=3*reps*t*1e9/y['verified_wall_ns']
   if x['cgroup_peak_bytes']>cap*1048576:x['status']='PEAK_EXCEEDED'
  cal.append(x)
  with (p/'results/calibration.jsonl').open('a') as f:f.write(json.dumps(x)+'\n')
  if x['status']=='ERROR':raise RuntimeError(f'unexplained calibration failure: {x}')
predictions={str(cap):policy(training,auto,cap,max(workers),cal) for cap in caps}
old_predictions={str(cap):old_policy(training,auto,cap,max(workers)) for cap in caps}
(p/'results/predictions.json').write_text(json.dumps({'M06b':predictions,'M06':old_predictions},indent=2)+'\n')
rows=[]
for rep in range(2):
 order=[(cap,t,a,b) for cap in (128,160,184,192,200,208,216,224,256,384) for t in workers for a,b in arms]
 random.Random(761323+rep).shuffle(order)
 for cap,t,a,b in order:
  x=trial([str(p/'m06b_product'),str(p/'libs'),str(Path('ib10/k8_oracle.txt').resolve()),a,str(b),str(n),str(t),str(reps)],cap,len(rows))
  x.update(rep=rep,arm=a,bits=b,threads=t,n=n)
  if x['status']=='PASS_EXACTNESS':
   y=x['native'];assert y['isa']==(2 if a.startswith('prdu_forced') else auto if a.startswith('prdu_auto') else 0)
   assert len(y['samples'])==t and all(len(z)==3*reps and min(z)>0 for z in y['samples'])
   assert y['n']==n and y['threads']==t and y['bits']==b
   round_ns=[max(z[i] for z in y['samples']) for i in range(3*reps)]
   x.update(product_us=st.median(round_ns)/1000,compute_products_s=3*reps*t*1e9/sum(round_ns),verified_products_s=3*reps*t*1e9/y['verified_wall_ns'],rss_kib=y['peak_rss_kib'])
  rows.append(x)
  with (p/'results/raw.jsonl').open('a') as f:f.write(json.dumps(x)+'\n')
  if x['status']=='ERROR':raise RuntimeError(f'unexplained benchmark failure: {x}')
groups=[]
for cap in (128,160,184,192,200,208,216,224,256,384):
 for t in workers:
  for a,b in arms:
   rr=[x for x in rows if (x['cap_mib'],x['threads'],x['arm'],x['bits'])==(cap,t,a,b)]
   assert len(rr)==2
   good=[x for x in rr if x['status']=='PASS_EXACTNESS']
   g=dict(cap_mib=cap,threads=t,arm=a,bits=b,outcomes=[x['status'] for x in rr],passes=len(good),peak_cgroup_mib=max(x['cgroup_peak_bytes'] for x in rr)/1048576)
   if len(good)==2 and g['peak_cgroup_mib']<=cap:
    g.update(product_us=st.median(x['product_us'] for x in good),verified_products_s=st.median(x['verified_products_s'] for x in good),compute_products_s=st.median(x['compute_products_s'] for x in good),peak_rss_mib=max(x['rss_kib'] for x in good)/1024)
   groups.append(g)
frontier=[]
for cap in (128,160,184,192,200,208,216,224,256,384):
 g=[x for x in groups if x['cap_mib']==cap and x['passes']==2 and x['peak_cgroup_mib']<=cap]
 frontier.append(dict(cap_mib=cap,winner=max(g,key=lambda x:x['verified_products_s']) if g else None))
# Nondomination uses measured peak cgroup memory and median verified product throughput.
# Preserve cap as a condition: this is an observed frontier, not a predicted minimum.
eligible=[g for g in groups if g['passes']==2 and g['peak_cgroup_mib']<=g['cap_mib']]
def dominates(a,b):
 return (a['peak_cgroup_mib']<=b['peak_cgroup_mib'] and a['verified_products_s']>=b['verified_products_s']
         and (a['peak_cgroup_mib']<b['peak_cgroup_mib'] or a['verified_products_s']>b['verified_products_s']))
pareto=[g for g in eligible if not any(dominates(h,g) for h in eligible)]
pareto.sort(key=lambda g:g['peak_cgroup_mib'])
v=dict(status='COMPLETE_PARETO_MATRIX',pareto=pareto,auto_isa=auto,workers=workers,trials=len(rows),counts={s:sum(x['status']==s for x in rows) for s in sorted({x['status'] for x in rows})},verified_product_calls=sum(3*reps*x['threads'] for x in rows if x['status']=='PASS_EXACTNESS'),scope='per-process cgroup v2 memory.max; swap disabled; includes charged file cache and harness, not just RSS; only configurations successful in both replicas and with measured cgroup peak within the cap are ranked; native HEXL control; verified product throughput includes copies and oracle hashing; compute throughput excludes those costs',frontier=frontier,groups=groups)
evaluations=[]
for f in frontier:
 cap=f['cap_mib'];pred=predictions[str(cap)];best=f['winner']
 selected=next((g for g in groups if pred and g['cap_mib']==cap and g['arm']==pred['arm'] and g['bits']==pred['bits'] and g['threads']==pred['threads']),None)
 fixed=next((g for g in groups if g['cap_mib']==cap and g['arm']=='prdu_auto_original' and g['bits']==32 and g['threads']==max(workers)),None)
 ok=bool(selected and selected['passes']==2 and selected['peak_cgroup_mib']<=cap)
 old=old_predictions[str(cap)]
 old_selected=next((g for g in groups if old and g['cap_mib']==cap and g['arm']==old['arm'] and g['bits']==old['bits'] and g['threads']==old['threads']),None)
 old_ok=bool(old_selected and old_selected['passes']==2 and old_selected['peak_cgroup_mib']<=cap)
 evaluations.append(dict(old_prediction=old,old_selected=old_selected,old_pass=old_ok,old_regret_pct=100*(1-old_selected['verified_products_s']/best['verified_products_s']) if old_ok and best else None,cap_mib=cap,prediction=pred,selected=selected,fixed_auto_max_workers=fixed,oracle=best,selector_pass=ok,regret_pct=100*(1-selected['verified_products_s']/best['verified_products_s']) if ok and best else None))
v.update(status='COMPLETE_CALIBRATED_SELECTOR_HOLDOUT',calibration_trials=len(cal),calibration_passes=sum(x['status']=='PASS_EXACTNESS' for x in cal),old_predictions=old_predictions,predictions=predictions,evaluations=evaluations,selector_passes=sum(e['selector_pass'] for e in evaluations),selector_attempts=sum(e['prediction'] is not None for e in evaluations),scope='Frozen M04/M05 training plus separate local one/two-worker calibration. Predictions recorded before evaluation; no four-worker calibration. Calibration at 128/160 MiB used only at equal/higher cap; not total startup time. New runner allocations, not necessarily new CPU models. Product-only n=1048576. Cgroup hard cap, both replicas exact. Compare M06 against M06b and external oracle. No runtime production integration.')
(p/'results/summary.json').write_text(json.dumps(v,indent=2)+'\n')
print(json.dumps(v,indent=2))
