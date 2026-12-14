"""IB10-A: experimental calibrated, operation-specific resident plan.
No changes to any certified core. Canonical 998244353, fixed root per size,
one logical CPU, Linux, published F1 candidates only."""
import ctypes as C
import hashlib,json,os,platform
from pathlib import Path
import numpy as np
P=998244353
ARMS=('opt','reciprocal','vector_sep','boundary')
def digest(path):
 with open(path,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def fingerprint():
 cpu={}
 for line in Path('/proc/cpuinfo').read_text().splitlines():
  if not line.strip() and cpu:break
  k,sep,v=line.partition(':')
  if sep and k.strip() in ('vendor_id','model name','cpu family','model','stepping','flags'):cpu[k.strip()]=v.strip()
 return dict(machine=platform.machine(),cpu=cpu,numpy=np.__version__,workers=1)
class AdaptivePlan:
 def __init__(self,libs,policy,n,root,operation,profile='hot'):
  self.h=None;self.bytes=None
  if profile not in ('hot','cold'):raise ValueError('profile must be hot or cold')
  if len(os.sched_getaffinity(0))!=1:raise RuntimeError('one CPU affinity required')
  p=json.loads(Path(policy).read_text())
  if p['schema']!='ib10-adaptive-v1' or p['fingerprint']!=fingerprint():raise RuntimeError('uncalibrated hardware or runtime')
  row=p['plans'].get(f'{n}:{operation}')
  if row is None or row['root']!=root:raise ValueError('unqualified size, operation or root')
  self.backend=row[profile];self.n=n;self.op=operation
  if self.backend not in ARMS:raise ValueError('invalid policy backend')
  path=Path(libs)/('libd_'+self.backend+'.so')
  if digest(path)!=p['libraries'][self.backend]:raise RuntimeError('library hash mismatch')
  l=self.lib=C.CDLL(str(path))
  l.d_create.argtypes=[C.c_uint64]*3;l.d_create.restype=C.c_void_p
  l.d_run.argtypes=[C.c_void_p,C.c_void_p,C.c_int];l.d_run.restype=C.c_int
  l.d_destroy.argtypes=[C.c_void_p];l.d_destroy.restype=None
  self.h=l.d_create(n,P,root)
  if not self.h:raise RuntimeError('backend plan creation failed')
 def run(self,a,b,op):
  """Benchmark/in-place API; caller must supply canonical, disjoint buffers."""
  if not self.h or op!=self.op:raise RuntimeError('closed or wrong operation')
  def call(x,inv):
   rc=self.lib.d_run(self.h,x.ctypes.data,inv)
   if rc:raise RuntimeError(f'backend status {rc}')
  if op=='product':
   call(a,0);call(b,0);np.multiply(a,b,out=a);np.remainder(a,P,out=a);call(a,1)
  else:call(a,int(op=='inverse'))
  return a
 def execute(self,a,b=None):
  """Checked, input-preserving API. uint64 or integer canonical arrays."""
  def check(v):
   x=np.asarray(v)
   if x.shape!=(self.n,) or x.dtype.kind not in 'iu' or np.any(x<0) or np.any(x>=P):raise ValueError('invalid operand')
   return np.array(x,dtype=np.uint64,order='C',copy=True)
  x=check(a)
  if self.op=='product':y=check(b)
  else:
   if b is not None:raise ValueError('unexpected second operand')
   y=None
  return self.run(x,y,self.op)
 def close(self):
  if self.h:self.lib.d_destroy(self.h);self.h=None
 def __enter__(self):return self
 def __exit__(self,*exc):self.close()
