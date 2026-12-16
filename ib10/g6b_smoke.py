"""M09: hard cgroup-v2 memory.max limits, zero swap, independent product workers.
Only benchmark children enter the temporary cgroup. The orchestrator stays outside.
"""
import os,sys,json,subprocess,random,statistics as st,time
from pathlib import Path
p=Path(sys.argv[1]).resolve()
root=Path('/sys/fs/cgroup')
if os.geteuid()!=0:
 raise SystemExit('G6b requires delegated cgroup write access or sudo')
def read(path):return path.read_text().strip()
def write(path,s):path.write_text(str(s))
def events(path):return {k:int(v) for k,v in (x.split() for x in read(path).splitlines())}
# Do not alter the host controller configuration. Explicit N/A on unavailable delegation.
if not (root/'cgroup.controllers').exists() or 'memory' not in read(root/'cgroup.subtree_control').split():
 v={'status':'N/A_CGROUP','reason':'memory controller not enabled in root cgroup subtree'}
 (p/'results/summary.json').write_text(json.dumps(v,indent=2)+'\n');print(json.dumps(v));sys.exit(0)
uid=int(os.environ.get('SUDO_UID','0'));gid=int(os.environ.get('SUDO_GID','0'))
def trial(cmd,cap,ident):
 cg=root/f'prdu-g6b-{os.getpid()}-{ident}'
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
 cg=root/f'prdu-g6b-probe-{os.getpid()}';cg.mkdir()
 try:
  assert all((cg/x).exists() for x in ('memory.max','memory.swap.max','memory.peak','memory.events.local','memory.oom.group'))
  write(cg/'memory.max',128*1048576);write(cg/'memory.swap.max',0)
  assert read(cg/'memory.max')==str(128*1048576)
 finally:cg.rmdir()
except (OSError,AssertionError) as e:
 v={'status':'N/A_CGROUP','reason':str(e)}
 (p/'results/summary.json').write_text(json.dumps(v,indent=2)+'\n');print(json.dumps(v));sys.exit(0)
import hashlib
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def dump(path,obj):path.write_text(json.dumps(obj,indent=2,sort_keys=True)+'\n')
flags=set((p/'flags.txt').read_text().split())
isa=512 if {'avx512f','avx512ifma'}<=flags else 2
sizes=(4096,131072,1048576)
arms=[('prdu_auto_original_c0_k13_0',32),('prdu_auto_original_c0_k13_0',64),('hexl_shared',64),('hexl',64)]
plan=[(n,a,b,r) for n in sizes for a,b in arms for r in range(3)]
cap=384
reps=3
oracles={phase:Path('ib10/g6b_'+phase+'_oracle.txt').resolve() for phase in ('calibration','holdout')}
assert digest(oracles['calibration'])=='e2221e69caa2ccd540f0cbfc1655ba68e0759a51f4f8c5ecb0f5889d039f5bc7'
assert digest(oracles['holdout'])=='d477dbb2d13cbb3fbc036293dc525db07fc84913c0d83a379e1fbc47e787b8d6'
dump(p/'results/plan.json',dict(cells=plan,cap_mib=cap,threads=1,isa=isa,oracle={k:digest(v) for k,v in oracles.items()}))
def batch(phase,seed):
 rows=[]
 order=list(plan);random.Random(seed).shuffle(order)
 for n,a,b,r in order:
  x=trial([str(p/('g6b_'+phase)/'g6_product'),str(p/'libs'),str(oracles[phase]),a,str(b),str(n),'1',str(reps)],cap,phase+'-'+str(len(rows)))
  x.update(n=n,arm=a,bits=b,rep=r,threads=1)
  if x['status']=='PASS_EXACTNESS':
   y=x['native']
   assert (y['n'],y['bits'],y['threads'],y['isa'])==(n,b,1,isa if a.startswith('prdu_') else 0)
   assert y['prefix_hits']==[0] and len(y['samples'])==1 and len(y['samples'][0])==9 and min(y['samples'][0])>0 and y['verified_wall_ns']>0
   assert x['cgroup_peak_bytes']<=cap*1048576
   x.update(verified_products_s=9e9/y['verified_wall_ns'],product_us=st.median(y['samples'][0])/1000)
  rows.append(x)
  with (p/'results'/f'{phase}.jsonl').open('a') as out:out.write(json.dumps(x)+'\n')
  if x['status']!='PASS_EXACTNESS':raise RuntimeError('G6b smoke nonpass '+str(x))
 assert len(rows)==36 and {(x['n'],x['arm'],x['bits'],x['rep']) for x in rows}==set(plan)
 return rows
cal=batch('calibration',610609)
# Precommit diagnostic PRDU baseline decision and entire calibration before holdout.
dump(p/'results/predictions.json',{str(n):dict(arm=arms[0][0],bits=32,threads=1) for n in sizes})
files=[p/'results'/f for f in ('plan.json','calibration.jsonl','predictions.json')]
pre={f.name:digest(f) for f in files}
dump(p/'results/preholdout.json',pre)
hold=batch('holdout',610819)
assert pre=={f.name:digest(f) for f in files}
groups=[]
for n in sizes:
 for a,b in arms:
  rr=[x for x in hold if (x['n'],x['arm'],x['bits'])==(n,a,b)]
  groups.append(dict(n=n,arm=a,bits=b,verified_products_s=st.median(x['verified_products_s'] for x in rr),product_us=st.median(x['product_us'] for x in rr),peak_mib=max(x['cgroup_peak_bytes'] for x in rr)/1048576))
report=dict(status='PASS_G6B_SMOKE_ONLY',isa=isa,trials=len(cal)+len(hold),verified_timed_products=9*(len(cal)+len(hold)),holdout_groups=groups,scope='Three historical sizes, new operands, one worker, 384 MiB; diagnostic only; not G5/G6 approval')
dump(p/'results/summary.json',report);print(json.dumps(report,indent=2))
