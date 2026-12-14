"""Paired synthetic exact-transform test: common contract and frozen F1 interior."""
import os
aff=sorted(os.sched_getaffinity(0));os.sched_setaffinity(0,{aff[0]})
import sys,ctypes as C,hashlib,json,random,statistics,time
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'ib03'))
from qualify import P,root,ref,direct_checks,sha
from bridge_cost.measure import Engine
def main():
 work=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]);out.mkdir(parents=True)
 libs={k:work/('libd_'+k+'.so') for k in ('opt','reciprocal','boundary')}
 rows=[];sizes=(256,1024,4096,131072,1048576)
 with (out/'raw.jsonl').open('w') as f:
  def emit(x):
   rows.append(x);f.write(json.dumps(x)+'\n');f.flush()
  for n in sizes:
   # Test canonical identity mapping and independently selected primitive root.
   r0=pow(3,(P-1)//(2*n),P)
   for root_id,r in enumerate(dict.fromkeys([r0,root(n),pow(r0,3,P)] if n<=4096 else [r0,root(n)])):
    for inv in (False,True):
     for replica in range(2):
      seed=803010000+n*10+root_id*1234+int(inv)*100000000+replica*100
      rng=np.random.default_rng(seed);order=list(libs);random.Random(seed).shuffle(order)
      engines={k:Engine(libs[k],n,r) for k in order}
      try:
       for rep in range(-3,5):
        a=rng.integers(0,P,n,dtype=np.uint64)
        if rep==-3:a.fill(0);a[n//3]=P-1
        if rep==-2:a.fill(P-1)
        expected=ref(a,r,inv)
        if n<=256 and rep==-3:direct_checks(a,expected,r,inv)
        order=list(libs);random.Random(seed+rep).shuffle(order)
        for k in order:
         e=engines[k];b=a.copy();m=e.run(b,inv)
         assert np.array_equal(b,expected),(n,r,inv,k,rep)
         emit(dict(kind='transform',variant=k,n=n,root=r,direction='inverse' if inv else 'forward',replica=replica,rep=rep,create_ns=e.create_ns,**m,bytes=e.bytes(),exact=True,positions=n,input_sha256=sha(a),output_sha256=sha(b),oracle_sha256=sha(expected)))
       # Direction switch and check immutable input on rejection.
       a=rng.integers(0,P,n,dtype=np.uint64);expected=ref(a,r,not inv)
       for k,e in engines.items():
        b=a.copy();m=e.run(b,not inv);assert np.array_equal(b,expected)
        plans=None
        if hasattr(e.lib,'d_plan_count'):
         e.lib.d_plan_count.argtypes=[C.c_void_p];e.lib.d_plan_count.restype=C.c_uint64;plans=e.lib.d_plan_count(e.h)
        emit(dict(kind='switch',variant=k,n=n,root=r,direction='forward' if inv else 'inverse',initial_direction='inverse' if inv else 'forward',replica=replica,**m,bytes=e.bytes(),plans=plans,exact=True,positions=n,input_sha256=sha(a),output_sha256=sha(b),oracle_sha256=sha(expected)))
        for invalid in (P,2**63,2**64-1):
         b=a.copy();b[-1]=invalid;before=b.copy()
         rc=e.lib.d_run(e.h,b.ctypes.data,int(inv));assert rc==2 and np.array_equal(b,before),(k,invalid,rc)
        emit(dict(kind='invalid',variant=k,n=n,root=r,replica=replica,direction='inverse' if inv else 'forward',checks=3))
      finally:
       for e in engines.values():e.close()
 med=statistics.median;groups=[]
 for n in sizes:
  for d in ('forward','inverse'):
   def ops(name):return {(x['root'],x['replica'],x['rep']):x for x in rows if x['kind']=='transform' and x['n']==n and x['direction']==d and x['variant']==name and x['rep']>=0}
   baseline=ops('opt')
   for name in libs:
    oo=ops(name);assert oo.keys()==baseline.keys()
    groups.append(dict(n=n,direction=d,variant=name,samples=len(oo),median_ns=med(x['wall_ns'] for x in oo.values()),saving_percent=med(100*(1-oo[k]['wall_ns']/baseline[k]['wall_ns']) for k in baseline),bridge_bytes=med(x['bytes'] for x in oo.values())))
 exact=[x for x in rows if x.get('exact')]
 report=dict(status='PASS_EXACTNESS',calls=len(exact),positions=sum(x['positions'] for x in exact),invalid_checks=sum(x.get('checks',0) for x in rows),timed=sum(x['kind']=='transform' and x['rep']>=0 for x in rows),affinity=list(os.sched_getaffinity(0)),groups=groups,hashes={k:hashlib.sha256(v.read_bytes()).hexdigest() for k,v in libs.items()},note='Bridge bytes are vector capacities only, not total RSS or plan tables; reciprocal and boundary maintain separate lazy plans per direction. First call rep=-3; no cross-host performance claims.')
 (out/'report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
if __name__=='__main__':main()
