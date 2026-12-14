"""Exact synthetic arithmetic; qualification, not ranking."""
import argparse, ctypes as C, hashlib, json, os, platform, time
from pathlib import Path
import numpy as np
P=998244353
def powers(w,n):
 a=np.empty(n,dtype=np.int64);a[0]=1;k=1
 while k<n:
  m=min(k,n-k);a[k:k+m]=a[:m]*pow(w,k,P)%P;k+=m
 return a
def root(n):
 r=pow(3,(P-1)//(2*n),P)
 return int((powers(r*r%P,n)*r%P).min())
def ref(a,r,inv):
 a=np.array(a,dtype=np.int64);n=len(a);w=r*r%P
 idx=np.arange(n,dtype=np.int64);rev=np.zeros(n,dtype=np.int64)
 for _ in range(n.bit_length()-1):rev=(rev<<1)|(idx&1);idx>>=1
 if inv:w=pow(w,-1,P)
 else:a=(a*powers(r,n)%P)[rev]
 m=2
 while m<=n:
  h=m//2;v=a.reshape(-1,m);x=v[:,:h].copy();y=v[:,h:]*powers(pow(w,n//m,P),h)%P
  v[:,:h]=(x+y)%P;v[:,h:]=(x-y)%P;m*=2
 if inv:return a*pow(n,-1,P)%P*powers(pow(r,-1,P),n)%P
 return a[rev]
def direct_checks(a,b,r,inv):
 n=len(a);k=n.bit_length()-1
 def rev(i):return int(f'{i:0{k}b}'[::-1],2)
 positions=range(n) if n==256 else sorted({0,1,n//3,n//2,n-1})
 for j in positions:
  if not inv:
   z=pow(r,2*rev(j)+1,P);expected=sum(int(x)*pow(z,i,P) for i,x in enumerate(a))%P
  else:expected=sum(int(x)*pow(r,-j*(2*rev(i)+1),P) for i,x in enumerate(a))%P*pow(n,-1,P)%P
  if expected!=int(b[j]):raise ValueError(f'direct check failed {j}')
 return len(positions)
def sha(a):return hashlib.sha256(np.asarray(a,dtype='<u8').tobytes()).hexdigest()
class Native:
 def __init__(self,path,n,r):
  self.lib=C.CDLL(str(Path(path).resolve()));l=self.lib
  l.d_create.argtypes=[C.c_uint64]*3;l.d_create.restype=C.c_void_p
  l.d_run.argtypes=[C.c_void_p,C.c_void_p,C.c_int];l.d_run.restype=C.c_int
  l.d_destroy.argtypes=[C.c_void_p];l.d_destroy.restype=None
  self.h=l.d_create(n,P,r)
  if not self.h:raise RuntimeError('create failed')
 def run(self,a,inv):
  rc=self.lib.d_run(self.h,a.ctypes.data,int(inv))
  if rc:raise RuntimeError(f'd_run status {rc}')
 def close(self):self.lib.d_destroy(self.h)
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--lib',required=True);ap.add_argument('--name',required=True);ap.add_argument('--out',required=True);ap.add_argument('--forward-only',action='store_true');args=ap.parse_args()
 aff=sorted(os.sched_getaffinity(0));os.sched_setaffinity(0,{aff[0]})
 out=Path(args.out);out.mkdir();rows=[]
 meta={'name':args.name,'library_sha256':hashlib.sha256(Path(args.lib).read_bytes()).hexdigest(),'platform':platform.platform(),'affinity':list(os.sched_getaffinity(0)),'numpy':np.__version__,'modulus':P,'layout':'natural coefficients / bit-reversed spectrum','scope':'qualification; no cross-host ranking','sizes':[256,1024,4096],'warmups':2}
 (out/'metadata.json').write_text(json.dumps(meta,indent=2)+'\n')
 with (out/'raw.jsonl').open('w') as f:
  for n in (256,1024,4096):
   r=root(n);assert pow(r,n,P)==P-1
   for replica in range(2):
    t=time.perf_counter_ns();engine=Native(args.lib,n,r);setup=time.perf_counter_ns()-t
    try:
     for inv in ([False] if args.forward_only else [False,True]):
      for rep in range(-2,5):
       seed=801000+n*100+replica*10000+rep+int(inv)*100000000
       a=np.random.Generator(np.random.PCG64(seed)).integers(0,P,n,dtype=np.uint64)
       if rep==-2:a.fill(0);a[1]=1
       if rep==-1:a.fill(P-1)
       expected=ref(a,r,inv);checks=direct_checks(a,expected,r,inv) if rep in (-2,0) else 0
       raw=np.empty(n*8+63,dtype=np.uint8);off=(-raw.ctypes.data)%64;b=raw[off:off+n*8].view(np.uint64);b[:]=a
       c=time.process_time_ns();t=time.perf_counter_ns();engine.run(b,inv);wall=time.perf_counter_ns()-t;cpu=time.process_time_ns()-c
       exact=bool(np.array_equal(b,expected))
       row={'engine':args.name,'n':n,'root':r,'direction':'inverse' if inv else 'forward','replica':replica,'rep':rep,'seed':seed,'setup_ns':setup,'wall_ns':wall,'cpu_ns':cpu,'input_sha256':sha(a),'output_sha256':sha(b),'oracle_sha256':sha(expected),'exact':exact,'positions':n,'direct_checks':checks}
       f.write(json.dumps(row)+'\n');f.flush();rows.append(row);print(json.dumps(row),flush=True)
       if not exact:raise ValueError(f'mismatch {n} {inv} {rep}')
    finally:engine.close()
 expected=3*2*(1 if args.forward_only else 2)*7
 assert len(rows)==expected
 summary={'status':'PASS_HOMOLOGATION','engine':args.name,'calls':len(rows),'expected_calls':expected,'positions':sum(x['positions'] for x in rows),'direct_checks':sum(x['direct_checks'] for x in rows),'discrepancies':0}
 (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary))
if __name__=='__main__':main()
