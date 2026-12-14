"""Separate phase instrumentation from uninstrumented speed tests."""
import os
aff=sorted(os.sched_getaffinity(0));os.sched_setaffinity(0,{aff[0]})
import ctypes as C,hashlib,json,random,statistics,time,sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from qualify import P,root,ref,direct_checks,sha
class Engine:
 def __init__(self,path,n,r):
  self.lib=C.CDLL(str(path));l=self.lib
  l.d_create.argtypes=[C.c_uint64]*3;l.d_create.restype=C.c_void_p
  l.d_run.argtypes=[C.c_void_p,C.c_void_p,C.c_int];l.d_run.restype=C.c_int
  l.d_destroy.argtypes=[C.c_void_p];l.d_destroy.restype=None
  self.profile=hasattr(l,'d_run_profile')
  if self.profile:
   l.d_run_profile.argtypes=[C.c_void_p,C.c_void_p,C.c_int,C.POINTER(C.c_uint64)];l.d_run_profile.restype=C.c_int
   l.d_bridge_bytes.argtypes=[C.c_void_p];l.d_bridge_bytes.restype=C.c_uint64
  t=time.perf_counter_ns();self.h=l.d_create(n,P,r);self.create_ns=time.perf_counter_ns()-t
  if not self.h:raise RuntimeError('create failed')
 def bytes(self):return self.lib.d_bridge_bytes(self.h) if self.profile else None
 def run(self,b,inv,profile=False):
  if profile:
   ns=(C.c_uint64*6)()
   if self.lib.d_run_profile(self.h,b.ctypes.data,int(inv),ns):raise RuntimeError('profile failed')
   return dict(zip(('ensure','validation','pre','core','post','total'),ns))
  c=time.process_time_ns();t=time.perf_counter_ns()
  if self.lib.d_run(self.h,b.ctypes.data,int(inv)):raise RuntimeError('run failed')
  return {'wall_ns':time.perf_counter_ns()-t,'cpu_ns':time.process_time_ns()-c}
 def close(self):self.lib.d_destroy(self.h)
def main():
 work=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]);out.mkdir(parents=True)
 libs={'ref':work/'libd_prdu_f1.so','profile_ref':work/'libd_profile_ref.so','lazy':work/'libd_lazy.so','opt':work/'libd_opt.so'}
 sizes=[256,1024,4096,16384,65536,131072,524288,1048576]
 meta={'p':P,'sizes':sizes,'replicas':2,'timed_reps':5,'warmups':3,'affinity':list(os.sched_getaffinity(0)),'variants':{k:hashlib.sha256(v.read_bytes()).hexdigest() for k,v in libs.items()},'note':'fresh handle per direction and replica; no process-launch time; separate profile calls; bytes count vector capacities, not RSS'}
 (out/'environment.json').write_text(json.dumps(meta,indent=2)+'\n')
 rows=[];starts=[]
 with (out/'raw.jsonl').open('w') as log:
  def add(row):log.write(json.dumps(row)+'\n');log.flush();print(json.dumps(row),flush=True)
  for n in sizes:
   r=root(n)
   for inv in (False,True):
    direction='inverse' if inv else 'forward'
    for replica in range(2):
     seed0=95100000+n*100+replica*10000+int(inv)*100000000
     a=np.random.Generator(np.random.PCG64(seed0)).integers(0,P,n,dtype=np.uint64);expected=ref(a,r,inv)
     if n<=4096 and replica==0:direct_checks(a,expected,r,inv)
     order=list(libs);random.Random(seed0).shuffle(order);engines={}
     try:
      for name in order:
       e=Engine(libs[name],n,r);engines[name]=e;b=a.copy()
       initial=e.bytes();first=e.run(b,inv);assert np.array_equal(b,expected)
       row={'kind':'startup','variant':name,'n':n,'direction':direction,'replica':replica,'seed':seed0,'create_ns':e.create_ns,'first_ns':first['wall_ns'],'total_ns':e.create_ns+first['wall_ns'],'bytes_created':initial,'bytes_first':e.bytes(),'exact':True,'positions':n,'input_sha256':sha(a),'output_sha256':sha(b),'oracle_sha256':sha(expected)}
       starts.append(row);add(row)
      for rep in range(-3,5):
       seed=seed0+rep+20;a=np.random.Generator(np.random.PCG64(seed)).integers(0,P,n,dtype=np.uint64);expected=ref(a,r,inv)
       order=list(libs);random.Random(seed).shuffle(order)
       for name in order:
        e=engines[name];b=a.copy();metrics=e.run(b,inv)
        assert np.array_equal(b,expected),(name,n,direction,rep)
        row={'kind':'operation','variant':name,'n':n,'direction':direction,'replica':replica,'rep':rep,'seed':seed,**metrics,'exact':True,'positions':n,'input_sha256':sha(a),'output_sha256':sha(b),'oracle_sha256':sha(expected),'bytes':e.bytes()}
        rows.append(row);add(row)
       if rep>=0:
        for name in ('profile_ref','lazy','opt'):
         e=engines[name];b=a.copy();ns=e.run(b,inv,True)
         assert np.array_equal(b,expected) and sum(ns[k] for k in ('ensure','validation','pre','core','post'))==ns['total']
         row={'kind':'profile','variant':name,'n':n,'direction':direction,'replica':replica,'rep':rep,'seed':seed,'phase_ns':ns,'exact':True,'positions':n,'input_sha256':sha(a),'output_sha256':sha(b),'oracle_sha256':sha(expected)}
         rows.append(row);add(row)
      # Validate second direction after lazy preparation on the same engine.
      a=np.random.Generator(np.random.PCG64(seed0+111)).integers(0,P,n,dtype=np.uint64);expected=ref(a,r,not inv)
      for name,e in engines.items():
       b=a.copy();m=e.run(b,not inv);assert np.array_equal(b,expected)
       row={'kind':'switch','variant':name,'n':n,'direction':'forward' if inv else 'inverse','initial_direction':direction,'replica':replica,**m,'bytes_both':e.bytes(),'exact':True,'positions':n,'input_sha256':sha(a),'output_sha256':sha(b),'oracle_sha256':sha(expected)}
       rows.append(row);add(row)
     finally:
      for e in engines.values():e.close()
 med=statistics.median;groups=[]
 for n in sizes:
  for d in ('forward','inverse'):
   def op(name):return {(x['replica'],x['rep']):x for x in rows if x['kind']=='operation' and x['variant']==name and x['n']==n and x['direction']==d and x['rep']>=0}
   base=op('ref')
   for name in libs:
    oo=op(name);ss=[x for x in starts if x['variant']==name and x['n']==n and x['direction']==d];bs=[x for x in starts if x['variant']=='ref' and x['n']==n and x['direction']==d]
    pp=[x['phase_ns'] for x in rows if x['kind']=='profile' and x['variant']==name and x['n']==n and x['direction']==d]
    assert len(oo)==10 and len(ss)==2
    g={'variant':name,'n':n,'direction':d,'hot_median_ns':med(x['wall_ns'] for x in oo.values()),'cpu_median_ns':med(x['cpu_ns'] for x in oo.values()),'hot_saving_percent':med(100*(1-oo[k]['wall_ns']/base[k]['wall_ns']) for k in base),'create_median_ns':med(x['create_ns'] for x in ss),'first_median_ns':med(x['first_ns'] for x in ss),'startup_median_ns':med(x['total_ns'] for x in ss),'startup_saving_percent':med(100*(1-x['total_ns']/next(y['total_ns'] for y in bs if y['replica']==x['replica'])) for x in ss),'bytes_first':ss[0]['bytes_first']}
    if pp:
     g['profile_overhead_fraction_percent']=med(100*(x['total']-x['core'])/x['total'] for x in pp)
     g['phase_median_ns']={k:med(x[k] for x in pp) for k in pp[0]}
    groups.append(g)
 expected_rows=len(sizes)*2*2*(8*4+5*3+4);assert len(rows)==expected_rows and len(starts)==len(sizes)*2*2*4
 report={**meta,'status':'PASS_EXACTNESS','calls':len(rows)+len(starts),'positions':sum(x['positions'] for x in rows+starts),'timed_uninstrumented':len(sizes)*2*2*5*4,'groups':groups}
 (out/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report),flush=True)
if __name__=='__main__':main()
