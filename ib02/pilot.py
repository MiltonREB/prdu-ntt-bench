"""IB02 pilot: one timed call per fresh process and exact frozen N05 comparison.
Warmups are adapter-specific (3 PRDU/HEXL, 6 FFTW/ACL/FLINT/SciPy).
Not a cold-start or final ranking campaign. Only the timed result is checked.
"""
import os
allowed=sorted(os.sched_getaffinity(0))
os.sched_setaffinity(0,{allowed[0]})
import sys, ctypes, random, json, hashlib, math, statistics, subprocess, time, platform
from pathlib import Path
import numpy as np
from scipy import fft, __version__ as scipy_version
sys.path.insert(0,str(Path('harness').resolve()))
from run import Oracle, balanced
D=Path('results/ib02').resolve()
D.mkdir(parents=True,exist_ok=True)
B=Path('harness/build').resolve()
NATIVE=Path('/tmp/native')
oracle=Oracle('/tmp/ntt-source/experimental/libn05.so')
lengths=(524288,1048576,2097152)
seeds=(480031,480032,480033,480034,480035)
engines=('prdu','fftw','acl','hexl','scipy','flint')
def digest(x):return hashlib.sha256(x).hexdigest()
def scipy_call(bits):
 a=np.frombuffer(bits,dtype=np.uint8)
 l=len(a); n=1<<(2*l-2).bit_length()
 z=fft.rfft(a,n=n,workers=1)
 r=np.rint(fft.irfft(z*z.conj(),n=n,workers=1)[:l]).astype(np.int64)
 out=np.zeros(2*l-1,dtype='<u4')
 out[l:]=l//2-np.cumsum(a[:-1],dtype=np.int64)-r[1:]
 out[:l-1]=(l//2-np.cumsum(a[:0:-1],dtype=np.int64)-r[1:])[::-1]
 return out
def scipy_worker(path,out):
 bits=Path(path).read_bytes()
 for _ in range(6):scipy_call(bits)
 t=time.perf_counter_ns();x=scipy_call(bits);dt=time.perf_counter_ns()-t
 x.tofile(out);print(dt)
if len(sys.argv)>1 and sys.argv[1]=='scipy-worker':
 scipy_worker(sys.argv[2],sys.argv[3]);sys.exit(0)
rows=[]; errors=[]
meta={'schema':'ib02-balanced-pilot-v1','stage':'IB02-B-large','candidate_ci_sha':'7a76f3122c6fd054276ef4745d213a97186a0c6a','bench_commit':os.environ.get('GITHUB_SHA'),'cpu_affinity':list(os.sched_getaffinity(0)),'original_affinity':allowed,'platform':platform.platform(),'python':sys.version,'numpy':np.__version__,'scipy':scipy_version,'lengths':lengths,'seeds':seeds,'engines':engines,'operation':'balanced','requested_threads':1,'fftw_plan':'ESTIMATE','warmups':{'prdu':3,'hexl':3,'fftw':6,'acl':6,'flint':6,'scipy':6},'timing':'steady operation only; plan setup and process launch excluded; ACL includes allocations per call; SciPy worker uses the same CPU affinity','exactness':'frozen N05 full output; one timed result per process'}
(D/'environment.json').write_text(json.dumps(meta,indent=2)+'\n')
def save():
 report={**meta,'rows':rows,'errors':errors,'expected':len(lengths)*len(seeds)*len(engines),'status':'PASS_PILOT' if len(rows)==len(lengths)*len(seeds)*len(engines) and not errors else 'INCOMPLETE_OR_FAIL'}
 report['summary']=[{'length':l,'engine':e,'median_ns':statistics.median([r['time_ns'] for r in rows if r['length']==l and r['engine']==e])} for l in lengths for e in engines if any(r['length']==l and r['engine']==e for r in rows)]
 (D/'report.json').write_text(json.dumps(report,indent=2)+'\n')
for l in lengths:
 for seed in seeds:
  bits=balanced(l,seed);p=D/'input.bin';p.write_bytes(bits)
  expected=oracle.run(bits).astype('<u4')
  assert len(expected)==2*l-1
  # Independent direct checks for five lags using the documented correction.
  a=np.frombuffer(bits,dtype=np.uint8).astype(np.int64)
  for d in sorted({1,2,l//3,l//2,l-1}):
   r=int(np.dot(a[d:],a[:-d]))
   assert expected[l-1+d]==l//2-int(a[:d].sum())-r
   assert expected[l-1-d]==l//2-int(a[-d:].sum())-r
  order=list(engines);random.Random(seed+l).shuffle(order)
  for e in order:
   out=D/'output.bin'
   out.unlink(missing_ok=True)
   tail=[str(p),str(out),str(l),'1','1']
   if e=='prdu':cmd=[str(B/'prdu_adapter'),str(NATIVE/'libprdu_ntt.so'),str(NATIVE),*tail]
   elif e=='fftw':cmd=[str(B/'fftw_adapter'),*tail,'0','0']
   elif e=='scipy':cmd=[sys.executable,__file__,'scipy-worker',str(p),str(out)]
   else:cmd=[str(B/(e+'_adapter')),*tail,'0']
   try:
    result=subprocess.run(cmd,check=True,capture_output=True,text=True,timeout=240)
    dt=float(result.stdout.strip())
    if not math.isfinite(dt) or dt<=0:raise ValueError('invalid time')
    x=np.fromfile(out,dtype='<u4')
    if not np.array_equal(x,expected):raise ValueError('N05 disagreement')
    row={'engine':e,'length':l,'ntt_n':1<<(2*l-2).bit_length(),'seed':seed,'time_ns':dt,'input_sha256':digest(bits),'output_sha256':digest(x.tobytes()),'oracle_sha256':digest(expected.tobytes()),'checked':len(x),'exact':True}
    rows.append(row)
    print(json.dumps(row),flush=True)
   except Exception as exc:
    errors.append({'engine':e,'length':l,'seed':seed,'error':str(exc),'stderr':getattr(exc,'stderr','')})
    print(errors[-1],flush=True)
   save()
  p.unlink(missing_ok=True);out.unlink(missing_ok=True)
if errors or len(rows)!=len(lengths)*len(seeds)*len(engines):sys.exit(1)
