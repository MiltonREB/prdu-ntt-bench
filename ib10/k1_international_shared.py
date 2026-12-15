"""K1: identical synthetic negacyclic operations, shared plan lifetime, public engines."""
import os,sys,json,time,random,resource,statistics as st,subprocess,ctypes as C
from pathlib import Path
import numpy as np
from bench import OPS,reference,sha,root,P,digest
from adaptive import fingerprint
SEED=11483000000
REPS=3
STEPS=24
COHORTS={'common':((256,4096,131072),('root_io','hexl','seal','openfhe','ibm_scalar')),
         'large':((262144,1048576),('root_io','hexl','seal','openfhe'))}
TRACES=('round_robin','bursts')
def dump(p,x):p.write_text(json.dumps(x,indent=2,sort_keys=True))
def aligned(a):
    buf=np.empty(a.nbytes+63,dtype=np.uint8);off=(-buf.ctypes.data)%64
    x=buf[off:off+a.nbytes].view(np.uint64);x[:]=a
    assert x.ctypes.data%64==0
    return x
def operands(n,op,rep,i,kind,cohort):
    rng=np.random.default_rng(np.random.SeedSequence([SEED,n,OPS.index(op),rep,i,TRACES.index(kind),list(COHORTS).index(cohort)]))
    a=aligned(rng.integers(0,P,n,dtype=np.uint64))
    b=aligned(rng.integers(0,P,n,dtype=np.uint64)) if op=='product' else None
    return a,b
def trace(sizes,kind,rep):
    keys=[(n,op) for n in sizes for op in OPS];random.Random(SEED+rep).shuffle(keys)
    return [keys[(i if kind=='round_robin' else i//4)%len(keys)] for i in range(STEPS)]
def worker(libs,manifest,s,arm,mode):
    t=time.perf_counter_ns()
    m=json.loads(manifest.read_text());assert m['fingerprint']==fingerprint()
    path=libs/('libd_'+arm+'.so');assert digest(path)==m['libraries'][arm]
    l=C.CDLL(str(path))
    l.d_create.argtypes=[C.c_uint64]*3;l.d_create.restype=C.c_void_p
    l.d_run.argtypes=[C.c_void_p,C.c_void_p,C.c_int];l.d_run.restype=C.c_int
    l.d_destroy.argtypes=[C.c_void_p];l.d_destroy.restype=None
    init=time.perf_counter_ns()-t
    cache={};rows=[];hits=0;peak_objects=0;final_close=0
    try:
        for i,d in enumerate(s['steps']):
            n,op,r=d['n'],d['op'],d['root']
            a,b=operands(n,op,s['rep'],i,s['kind'],s['cohort']);ih=sha(a);jh=sha(b) if b is not None else None
            t=time.perf_counter_ns();key=(n,r);hit=key in cache
            if hit:h=cache[key];hits+=1
            else:
                h=l.d_create(n,P,r)
                if not h:raise RuntimeError(f'plan failure {arm} {n}')
                if mode=='shared':cache[key]=h
            peak_objects=max(peak_objects,len(cache) if mode=='shared' else 1)
            acquire=time.perf_counter_ns()-t
            def call(x,inv):
                rc=l.d_run(h,x.ctypes.data,inv)
                if rc:raise RuntimeError(f'{arm} {n} {op} status={rc}')
            try:
                t=time.perf_counter_ns()
                if op=='product':
                    call(a,0);call(b,0);np.multiply(a,b,out=a);np.remainder(a,P,out=a);call(a,1)
                else:call(a,int(op=='inverse'))
                run=time.perf_counter_ns()-t
                out=sha(a);assert out==d['oracle'],(arm,n,op,i)
            finally:
                t=time.perf_counter_ns()
                if mode=='recreate':l.d_destroy(h)
                close=time.perf_counter_ns()-t
            rows.append(dict(i=i,n=n,op=op,hit=hit,input=ih,second=jh,output=out,oracle=d['oracle'],acquire_ns=acquire,run_ns=run,close_ns=close))
    finally:
        t=time.perf_counter_ns()
        for h in cache.values():l.d_destroy(h)
        final_close=time.perf_counter_ns()-t
    assert len(rows)==STEPS and len({v['input'] for v in rows})==STEPS
    assert hits== (STEPS-len({(d['n'],d['root']) for d in s['steps']}) if mode=='shared' else 0)
    assert digest(path)==m['libraries'][arm]
    return dict(arm=arm,mode=mode,hits=hits,peak_objects=peak_objects,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,init_ns=init,final_close_ns=final_close,first_ns=init+rows[0]['acquire_ns']+rows[0]['run_ns'],total_ns=init+final_close+sum(v['acquire_ns']+v['run_ns']+v['close_ns'] for v in rows),rows=rows)
def campaign(libs,out):
    out.mkdir(parents=True,exist_ok=False)
    engines=sorted(set(a for _,arms in COHORTS.values() for a in arms))
    manifest=out/'manifest.json'
    dump(manifest,dict(fingerprint=fingerprint(),libraries={a:digest(libs/('libd_'+a+'.so')) for a in engines}))
    mh=digest(manifest);spec=out/'spec.json';pairs=[];calls=positions=0
    with (out/'raw.jsonl').open('w') as log,(out/'pairs.jsonl').open('w') as pl:
        for cohort,(sizes,arms) in COHORTS.items():
            roots={n:root(n) for n in sizes}
            for kind in TRACES:
                for rep in range(REPS):
                    steps=[]
                    for i,(n,op) in enumerate(trace(sizes,kind,rep)):
                        r=roots[n];steps.append(dict(n=n,op=op,root=r,oracle=reference(*operands(n,op,rep,i,kind,cohort),r,op)))
                    s=dict(cohort=cohort,kind=kind,rep=rep,steps=steps);dump(spec,s)
                    order=[(a,m) for a in arms for m in ('recreate','shared')]
                    random.Random(SEED+rep+100*TRACES.index(kind)).shuffle(order);results={}
                    for a,m in order:
                        v=json.loads(subprocess.check_output([sys.executable,__file__,'worker',str(libs),str(manifest),str(spec),a,m],text=True))
                        results[a+'_'+m]=v;calls+=len(v['rows']);positions+=sum(x['n'] for x in v['rows'])
                        log.write(json.dumps(dict(spec=s,**v))+'\n');log.flush()
                    def hashes(v):return [(x['n'],x['op'],x['input'],x['second'],x['output'],x['oracle']) for x in v['rows']]
                    assert all(hashes(v)==hashes(results['root_io_shared']) for v in results.values())
                    row=dict(cohort=cohort,kind=kind,rep=rep)
                    for a,v in results.items():
                        for key in ('total_ns','first_ns','hits','peak_objects','peak_rss_kib'):row[a+'_'+key]=v[key]
                    pairs.append(row);pl.write(json.dumps(row)+'\n');pl.flush()
                    print('PASS',cohort,kind,rep,flush=True)
    assert len(pairs)==12 and calls==2592 and digest(manifest)==mh
    summary=dict(status='PASS_EXACTNESS',calls=calls,positions=positions,pairs=len(pairs),manifest_sha256=mh,groups={},scope='one CPU, equal shared objects per size/root, no equal-byte cap; time includes verified library initialization and plan lifetime, excludes operand generation and oracle hashing; common NumPy pointwise product')
    for cohort,(_,arms) in COHORTS.items():
        for kind in ('all',*TRACES):
            rr=[v for v in pairs if v['cohort']==cohort and (kind=='all' or v['kind']==kind)]
            g={}
            for a in arms:
                q=[100*(1-v['root_io_shared_total_ns']/v[a+'_shared_total_ns']) for v in rr]
                own=[100*(1-v[a+'_shared_total_ns']/v[a+'_recreate_total_ns']) for v in rr]
                g[a]=dict(root_saving_pct=st.median(q),root_wins=sum(x>0 for x in q),pairs=len(rr),own_reuse_saving_pct=st.median(own),median_shared_ms=st.median(v[a+'_shared_total_ns'] for v in rr)/1e6,max_rss_kib=max(v[a+'_shared_peak_rss_kib'] for v in rr))
            summary['groups'][cohort+':'+kind]=g
    dump(out/'summary.json',summary);print(json.dumps(summary,indent=2))
if __name__=='__main__':
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    if sys.argv[1]=='worker':
        print(json.dumps(worker(Path(sys.argv[2]),Path(sys.argv[3]),json.loads(Path(sys.argv[4]).read_text()),sys.argv[5],sys.argv[6])))
    else:campaign(Path(sys.argv[2]),Path(sys.argv[3]))
