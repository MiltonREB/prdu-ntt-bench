"""Concrete root-key isolation and guarded handle reuse.
Independent handles vs one serialized handle per key, not concurrent same-handle execution.
No claim of immutable native table sharing or C++ memory-model proof."""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
os.environ['OMP_DYNAMIC']='FALSE'
import ctypes as C, threading, time, json, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from bench import P,OPS,root,reference,sha,digest
from k1_international_shared import aligned
WORKERS=4
SIZES=(256,4096,131072)
REPS=4
def main(lib,out):
    out.mkdir(parents=True,exist_ok=False)
    l=C.CDLL(str(lib.resolve()))
    l.d_create.argtypes=[C.c_uint64]*3;l.d_create.restype=C.c_void_p
    l.d_run.argtypes=[C.c_void_p,C.c_void_p,C.c_int];l.d_run.restype=C.c_int
    l.d_destroy.argtypes=[C.c_void_p];l.d_destroy.restype=None
    l.d_bridge_bytes.argtypes=[C.c_void_p];l.d_bridge_bytes.restype=C.c_uint64
    keys=[]
    for n in SIZES:
        r=root(n);q=pow(r,3,P)
        assert r!=q and pow(q,n,P)==P-1
        keys.extend([('negacyclic',P,n,r,'root_io','bitrev'),('negacyclic',P,n,q,'root_io','bitrev')])
    tasks=[]
    wrong_root_checks=0
    for worker in range(WORKERS):
        for k,key in enumerate(keys):
            _,_,n,r,_,_=key
            for j in range(REPS):
                op=OPS[(worker+j+k)%3]
                rng=np.random.default_rng(np.random.SeedSequence([15081000000,worker,k,j]))
                a=aligned(rng.integers(0,P,n,dtype=np.uint64));b=aligned(rng.integers(0,P,n,dtype=np.uint64)) if op=='product' else None
                oracle=reference(a,b,r,op)
                if op=='forward' and worker==0:
                    other=keys[k^1][3]
                    assert reference(a,b,other,op)!=oracle
                    wrong_root_checks+=1
                tasks.append((worker,key,j,op,a,b,oracle))
    rows=[]
    summary={}
    for mode in ('independent','guarded_shared'):
        handles={};locks={}
        def hkey(worker,key):return (worker,key) if mode=='independent' else key
        try:
            for worker in range(WORKERS):
                for key in keys:
                    hk=hkey(worker,key)
                    if hk in handles:continue
                    _,_,n,r,_,_=key
                    h=l.d_create(n,P,r)
                    assert h and h not in handles.values()
                    handles[hk]=h;locks[hk]=threading.Lock()
            # Creation and destruction are deliberately outside concurrent work.
            barrier=threading.Barrier(WORKERS)
            def execute(worker):
                local=[];barrier.wait(timeout=60)
                for _,key,j,op,a,b,oracle in (t for t in tasks if t[0]==worker):
                    x=aligned(a);y=aligned(b) if b is not None else None
                    hk=hkey(worker,key);h=handles[hk]
                    t0=time.perf_counter_ns()
                    with locks[hk]:
                        t1=time.perf_counter_ns()
                        def call(v,inv):
                            rc=l.d_run(h,v.ctypes.data,inv)
                            if rc:raise RuntimeError((key,op,rc))
                        if op=='product':
                            call(x,0);call(y,0);np.multiply(x,y,out=x);np.remainder(x,P,out=x);call(x,1)
                        else:call(x,int(op=='inverse'))
                        t2=time.perf_counter_ns()
                    actual=sha(x);assert actual==oracle,(mode,worker,key,j,op)
                    local.append(dict(mode=mode,worker=worker,key=key,j=j,op=op,input=sha(a),second=sha(b) if b is not None else None,output=actual,oracle=oracle,wait_ns=t1-t0,run_ns=t2-t1))
                return local
            t=time.perf_counter_ns()
            with ThreadPoolExecutor(max_workers=WORKERS) as pool:
                batch=[x for result in pool.map(execute,range(WORKERS)) for x in result]
            elapsed=time.perf_counter_ns()-t
            assert len(batch)==len(tasks)
            summary[mode]=dict(handles=len(handles),calls=len(batch),positions=sum(x['key'][2] for x in batch),elapsed_ns=elapsed,bridge_bytes=sum(l.d_bridge_bytes(h) for h in handles.values()))
            rows.extend(batch)
        finally:
            for h in handles.values():l.d_destroy(h)
    def compare(mode):return sorted((x['worker'],x['key'],x['j'],x['op'],x['input'],x['second'],x['output'],x['oracle']) for x in rows if x['mode']==mode)
    assert compare('independent')==compare('guarded_shared')
    assert len(rows)==2*WORKERS*len(keys)*REPS
    report=dict(status='PASS_GUARDED_REUSE',calls=len(rows),positions=sum(x['key'][2] for x in rows),wrong_root_checks=wrong_root_checks,discrepancies=0,workers=WORKERS,affinity=sorted(os.sched_getaffinity(0)),library_sha256=digest(lib),modes=summary,scope='negacyclic only; fixed modulus/backend/layout; roots distinguished; each mutable native handle serialized; no simultaneous same-handle access; bridge bytes exclude core Plan tables and allocation overhead; elapsed includes Python/oracle hashing, not ranking')
    (out/'raw.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))
    (out/'summary.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]))
