#!/usr/bin/env python3
"""Synthetic arithmetic only. Public IB03 adapters; optional extra private adapters.
No mixed-operation ranking. One effective CPU, separate process per configuration."""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'): os.environ[k]='1'
os.environ['OMP_DYNAMIC']='FALSE'
import argparse,ctypes as C,csv,hashlib,json,platform,random,resource,statistics,subprocess,sys,time
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'ib03'))
from qualify import P,root,ref,powers,sha
PUBLIC=('prdu_f1','opt','boundary','hexl','seal','openfhe','ibm_scalar')
RIVALS=('hexl','seal','openfhe','ibm_scalar','ibm_ifma')
OPS=('forward','inverse','product')
SIZES=(256,1024,4096,16384,65536,131072,262144,1048576,4194304)
def seed(n,op,rep,case):return int(os.environ.get('IB10_SEED_BASE','1014000000'))+n*100+OPS.index(op)*1000000000+rep*10+case
def operands(n,op,rep,case):
 rng=np.random.default_rng(seed(n,op,rep,case))
 a=rng.integers(0,P,n,dtype=np.uint64);b=rng.integers(0,P,n,dtype=np.uint64) if op=='product' else None
 if case==0 and rep==0:
  a.fill(0);a[-1 if os.environ.get('IB10_STAGE')!='holdout' else n//2]=P-1
  if b is not None:b.fill(0);b[-1]=1
 elif case==1 and rep==0:a.fill(P-1 if os.environ.get('IB10_STAGE')!='holdout' else P-2)
 return a,b
def cyclic(a,w,inv=False):
 n=len(a);i=np.arange(n,dtype=np.int64);r=np.zeros(n,dtype=np.int64)
 for _ in range(n.bit_length()-1):r=(r<<1)|(i&1);i>>=1
 a=np.asarray(a,dtype=np.int64)[r].copy()
 if inv:w=pow(w,-1,P)
 m=2
 while m<=n:
  h=m//2;v=a.reshape(-1,m);x=v[:,:h].copy();y=v[:,h:]*powers(pow(w,n//m,P),h)%P
  v[:,:h]=(x+y)%P;v[:,h:]=(x-y)%P;m*=2
 return a*pow(n,-1,P)%P if inv else a
def reference(a,b,r,op):
 n=len(a)
 if op!='product':return sha(ref(a,r,op=='inverse'))
 x=np.zeros(2*n,dtype=np.int64);y=x.copy();x[:n]=a;y[:n]=b
 z=cyclic(cyclic(x,r)*cyclic(y,r)%P,r,True);out=(z[:n]-z[n:])%P
 if n<=256:
  d=[0]*n
  for i,u in enumerate(a):
   for j,v in enumerate(b):
    k=i+j;d[k%n]=(d[k%n]+(1 if k<n else -1)*int(u)*int(v))%P
  assert np.array_equal(d,out)
 return sha(out)
def digest(p):
 with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
class Engine:
 def __init__(self,p,arm,n,r):
  self.scalar=arm=='scalar';self.lib=C.CDLL(str(p));l=self.lib
  if self.scalar:
   l.prdu_negacyclic_plan_create.argtypes=[C.c_size_t,C.POINTER(C.c_void_p)];l.prdu_negacyclic_plan_create.restype=C.c_int
   l.prdu_negacyclic_plan_execute_ws.argtypes=[C.c_void_p,C.c_void_p,C.c_void_p,C.c_void_p,C.c_void_p,C.c_size_t];l.prdu_negacyclic_plan_execute_ws.restype=C.c_int
   l.prdu_negacyclic_plan_destroy.argtypes=[C.c_void_p];l.prdu_negacyclic_plan_destroy.restype=None
   l.prdu_negacyclic_plan_table_bytes.argtypes=[C.c_void_p];l.prdu_negacyclic_plan_table_bytes.restype=C.c_size_t
   self.h=C.c_void_p();assert l.prdu_negacyclic_plan_create(n,C.byref(self.h))==0 and self.h
   self.out=np.empty(n,dtype=np.uint32);self.scratch=np.empty(2*n,dtype=np.uint32)
   self.bytes=l.prdu_negacyclic_plan_table_bytes
  else:
   l.d_create.argtypes=[C.c_uint64]*3;l.d_create.restype=C.c_void_p
   l.d_run.argtypes=[C.c_void_p,C.c_void_p,C.c_int];l.d_run.restype=C.c_int
   l.d_destroy.argtypes=[C.c_void_p];l.d_destroy.restype=None
   self.h=l.d_create(n,P,r)
   if not self.h:raise RuntimeError('d_create failed')
   self.bytes=getattr(l,'d_table_bytes',None)
   if self.bytes:self.bytes.argtypes=[C.c_void_p];self.bytes.restype=C.c_size_t
 def run(self,a,b,op):
  l=self.lib
  if self.scalar:
   a=a.astype(np.uint32);b=b.astype(np.uint32)
   rc=l.prdu_negacyclic_plan_execute_ws(self.h,a.ctypes.data,b.ctypes.data,self.out.ctypes.data,self.scratch.ctypes.data,self.scratch.size)
   if rc:raise RuntimeError(f'scalar {rc}')
   return self.out
  def call(x,inv):
   rc=l.d_run(self.h,x.ctypes.data,inv)
   if rc:raise RuntimeError(f'd_run {rc}')
  if op=='product':
   call(a,0);call(b,0);np.multiply(a,b,out=a);np.remainder(a,P,out=a);call(a,1)
  else:call(a,int(op=='inverse'))
  return a
 def close(self):
  (self.lib.prdu_negacyclic_plan_destroy if self.scalar else self.lib.d_destroy)(self.h)
def library(libs,arm):return Path(os.environ['IB10_POLICY']).resolve() if arm.startswith('adaptive_') else libs/('libscalar.so' if arm=='scalar' else 'libd_'+arm+'.so')
def worker(a):
 s=json.loads(Path(a.spec).read_text());n=s['n'];op=s['op'];rep=s['replica'];arm=a.arm;p=library(Path(a.libs),arm)
 os.sched_setaffinity(0,{s['cpu']})
 t=time.perf_counter_ns()
 if arm.startswith('adaptive_'):
  from adaptive import AdaptivePlan
  e=AdaptivePlan(Path(a.libs),p,n,s['root'],op,arm.split('_',1)[1])
 else:e=Engine(p,arm,n,s['root'])
 create=time.perf_counter_ns()-t
 selected=getattr(e,'backend',arm)
 try:
  for i in range(-s['warmups']-1,s['reps']):
   case=0 if i<0 else i%3;x,y=operands(n,op,rep,case)
   xsha=sha(x);ysha=sha(y) if y is not None else None
   c=time.process_time_ns();t=time.perf_counter_ns();z=e.run(x,y,op);wall=time.perf_counter_ns()-t;cpu=time.process_time_ns()-c
   actual=sha(z);expected=s['oracle'][str(case)]
   print(json.dumps(dict(kind='first' if i==-s['warmups']-1 else 'warmup' if i<0 else 'timed',arm=arm,selected=selected,n=n,op=op,replica=rep,iteration=i,case=case,seed=seed(n,op,rep,case),wall_ns=wall,cpu_ns=cpu,create_ns=create,table_bytes=e.bytes(e.h) if e.bytes else None,input_sha256=xsha,second_sha256=ysha,output_sha256=actual,oracle_sha256=expected,exact=actual==expected,positions=n)),flush=True)
   if actual!=expected:raise RuntimeError('exactness failure')
 finally:e.close()
 print(json.dumps(dict(kind='process',arm=arm,selected=selected,n=n,op=op,replica=rep,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,library_sha256=digest(p),affinity=list(os.sched_getaffinity(0)))),flush=True)
def summarize(rows,expected,replicas,out):
 groups=[];lookup={};timed=[r for r in rows if r.get('kind')=='timed'];valid=[r for r in rows if 'exact' in r]
 for r in timed:lookup.setdefault((r['n'],r['op'],r['arm']),{})[(r['replica'],r['iteration'])]=r
 complete=set()
 for key,d in sorted(lookup.items()):
  n,op,arm=key;rr=list(d.values());pp=[r for r in rows if r.get('kind')=='process' and (r['n'],r['op'],r['arm'])==key];ff=[r for r in valid if r['kind']=='first' and (r['n'],r['op'],r['arm'])==key]
  ok=len(d)==expected[key] and len(pp)==replicas and all(r['exact'] for r in rr)
  if ok:complete.add(key)
  groups.append(dict(n=n,operation=op,engine=arm,status='COMPLETE' if ok else 'PARTIAL',samples=len(d),median_ns=statistics.median(r['wall_ns'] for r in rr),p95_ns=float(np.quantile([r['wall_ns'] for r in rr],.95)),median_cpu_ns=statistics.median(r['cpu_ns'] for r in rr),median_create_ns=statistics.median(r['create_ns'] for r in ff) if ff else None,median_first_ns=statistics.median(r['wall_ns'] for r in ff) if ff else None,peak_process_rss_kib=max((r['peak_rss_kib'] for r in pp),default=None)))
 pairs=[]
 for n,op,arm in sorted(complete):
  if arm in RIVALS:continue
  for rival in RIVALS:
   if (n,op,rival) not in complete:continue
   x=lookup[n,op,arm];y=lookup[n,op,rival]
   if x.keys()!=y.keys() or not all((x[k]['input_sha256'],x[k]['second_sha256'],x[k]['oracle_sha256'])==(y[k]['input_sha256'],y[k]['second_sha256'],y[k]['oracle_sha256']) for k in x):continue
   q=[x[k]['wall_ns']/y[k]['wall_ns'] for k in x]
   pairs.append(dict(n=n,operation=op,prdu=arm,rival=rival,pairs=len(q),prdu_wins=sum(v<1 for v in q),median_time_saving_pct=statistics.median(100*(1-v) for v in q),median_speedup=statistics.median(1/v for v in q)))
 report=dict(status='PASS_CAMPAIGN' if complete==set(expected) and all(r['exact'] for r in valid) else 'PARTIAL_OR_FAIL',calls=len(valid),positions=sum(r['positions'] for r in valid),timed=len(timed),discrepancies=sum(not r['exact'] for r in valid),groups=groups)
 (out/'report.json').write_text(json.dumps(report,indent=2))
 with (out/'international_pairs.csv').open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=['n','operation','prdu','rival','pairs','prdu_wins','median_time_saving_pct','median_speedup']);w.writeheader();w.writerows(pairs)
 return report
def campaign(a):
 out=Path(a.out).resolve();out.mkdir(parents=True,exist_ok=False);libs=Path(a.libs).resolve();cpu=min(os.sched_getaffinity(0));os.sched_setaffinity(0,{cpu})
 sizes,reps,replicas,warmups={'pilot':(SIZES[:6],15,3,3),'large':(SIZES[6:],30,3,3),'full':(SIZES,30,3,3),'adaptive':(SIZES[:8],9,3,3)}[a.profile]
 arms=tuple(a.arms.split(',')) if a.arms else PUBLIC
 if library(libs,'ibm_ifma').is_file() and 'ibm_ifma' not in arms:arms+=('ibm_ifma',)
 if any(not library(libs,k).is_file() for k in arms):raise RuntimeError('missing required library')
 def active(n,op):return [k for k in arms if (k!='ibm_ifma' or op=='forward') and (k!='scalar' or op=='product') and (k not in ('ibm_scalar','ibm_ifma') or n<=131072)]
 expected={(n,op,k):reps*replicas for n in sizes for op in OPS for k in active(n,op)}
 (out/'environment.json').write_text(json.dumps(dict(profile=a.profile,p=P,arms=arms,sizes=sizes,reps=reps,replicas=replicas,warmups=warmups,affinity=[cpu],platform=platform.platform(),numpy=np.__version__,libraries={k:digest(library(libs,k)) for k in arms},scope='synthetic arithmetic, one CPU; composite product includes common NumPy pointwise multiplication; scalar native product only; RSS whole process'),indent=2))
 (out/'host.txt').write_text(subprocess.getoutput('lscpu; cat /sys/fs/cgroup/cpu.max 2>/dev/null'))
 exclusions=[dict(n=n,op=op,arm=k,reason='pinned IBM adapter supports n<=131072' if k in ('ibm_scalar','ibm_ifma') and n>131072 else 'operation not supported by adapter') for n in sizes for op in OPS for k in arms if k not in active(n,op)]
 (out/'exclusions.json').write_text(json.dumps(exclusions,indent=2))
 rows=[]
 with (out/'raw.jsonl').open('w') as log:
  for n in sizes:
   r=root(n)
   for op in OPS:
    for rep in range(replicas):
     s=dict(n=n,root=r,op=op,replica=rep,cpu=cpu,warmups=warmups,reps=reps,oracle={str(c):reference(*operands(n,op,rep,c),r,op) for c in range(3)})
     p=out/f'spec_{n}_{op}_{rep}.json';p.write_text(json.dumps(s))
     order=active(n,op);random.Random(seed(n,op,rep,9)).shuffle(order)
     for k in order:
      z=subprocess.run([sys.executable,__file__,'--worker','--spec',str(p),'--libs',str(libs),'--arm',k],capture_output=True,text=True)
      for line in z.stdout.splitlines():rows.append(json.loads(line));log.write(line+'\n');log.flush()
      if z.returncode:
       (out/'failure.json').write_text(json.dumps(dict(n=n,op=op,arm=k,rep=rep,stderr=z.stderr[-6000:]),indent=2));summarize(rows,expected,replicas,out);raise RuntimeError(z.stderr[-2000:])
     print('PASS',n,op,rep,flush=True)
 report=summarize(rows,expected,replicas,out)
 print(json.dumps({k:v for k,v in report.items() if k!='groups'}),flush=True)
 assert report['status']=='PASS_CAMPAIGN'
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--worker',action='store_true');p.add_argument('--spec');p.add_argument('--arm');p.add_argument('--arms');p.add_argument('--libs',required=True);p.add_argument('--out');p.add_argument('--profile',choices=['pilot','large','full','adaptive'],default='pilot');a=p.parse_args();worker(a) if a.worker else campaign(a)
