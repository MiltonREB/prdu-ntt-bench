"""K5: factorial confirmation of inverse schedule and boundary variants.
No source or library changes. Exclude hash verification and input preparation
from compute timings; record cold setup, six warmups, and cleanup separately."""
import os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[key]='1'
os.environ['OMP_DYNAMIC']='FALSE'
import ctypes as C, json, sys, time, random, resource, statistics as st, subprocess
from pathlib import Path
import numpy as np
from bench import OPS,P,root,reference,sha,digest
from adaptive import fingerprint
from k1_international_shared import aligned
SEED=16091000000
REPS=5
SIZES={4096:180,131072:60,1048576:60,4194304:24}
BASE=('root_io','k4_radix2','k3_avx512','k5_combined','hexl')
def engines(n):return BASE
def dump(p,x):p.write_text(json.dumps(x,indent=2,sort_keys=True)+'\n')
def operands(n,op,rep,case):
    rng=np.random.default_rng(np.random.SeedSequence([SEED,n,OPS.index(op),rep,case]))
    a=aligned(rng.integers(0,P,n,dtype=np.uint64))
    b=aligned(rng.integers(0,P,n,dtype=np.uint64)) if op=='product' else None
    if case==0:
        a.fill(0);a[-1]=P-1
        if b is not None:b.fill(0);b[-1]=1
    elif case==1:
        a.fill(P-1)
        if b is not None:b.fill(P-2)
    return a,b
def sequence(n,rep):
    # balanced operation counts (difference at most one); random permutation by triple.
    rng=random.Random(SEED+n+rep);items=[]
    for j in range((SIZES[n]+2)//3):
        ops=list(OPS);rng.shuffle(ops)
        items.extend((op,(j+OPS.index(op))%3) for op in ops)
    return items[:SIZES[n]]
def vmhwm():
    return int(next(x for x in Path('/proc/self/status').read_text().splitlines() if x.startswith('VmHWM:')).split()[1])
def worker(libs,manifest,s,arm):
    m=json.loads(manifest.read_text());assert m['fingerprint']==fingerprint()
    path=libs/('libd_'+arm+'.so');assert digest(path)==m['libraries'][arm]
    rss_before=vmhwm()
    t=time.perf_counter_ns();l=C.CDLL(str(path));load=time.perf_counter_ns()-t
    l.d_create.argtypes=[C.c_uint64]*3;l.d_create.restype=C.c_void_p
    l.d_run.argtypes=[C.c_void_p,C.c_void_p,C.c_int];l.d_run.restype=C.c_int
    l.d_destroy.argtypes=[C.c_void_p];l.d_destroy.restype=None
    n=s['n'];rep=s['rep'];r=s['root']
    t=time.perf_counter_ns();h=l.d_create(n,P,r);create=time.perf_counter_ns()-t
    if not h:raise RuntimeError(f'create failed {arm} n={n}')
    rows=[]; profiles=[]
    try:
        seq=[(op,c) for c in (0,1) for op in OPS]+sequence(n,rep)
        for i,(op,c) in enumerate(seq):
            a,b=operands(n,op,rep,c);ih=sha(a);jh=sha(b) if b is not None else None
            def call(x,inv):
                rc=l.d_run(h,x.ctypes.data,inv)
                if rc:raise RuntimeError(f'{arm} {n} {op} rc={rc}')
            cpu0=time.process_time_ns();t=time.perf_counter_ns()
            if op=='product':
                call(a,0);call(b,0);np.multiply(a,b,out=a);np.remainder(a,P,out=a);call(a,1)
            else:call(a,int(op=='inverse'))
            run=time.perf_counter_ns()-t;cpu=time.process_time_ns()-cpu0
            out=sha(a);expected=s['oracle'][op+':'+str(c)]
            assert out==expected,(arm,n,op,i,c)
            rows.append(dict(i=i,phase='warmup' if i<6 else 'steady',op=op,case=c,input=ih,second=jh,output=out,oracle=expected,run_ns=run,cpu_ns=cpu))
        if arm!='hexl':
            l.d_run_profile.argtypes=[C.c_void_p,C.c_void_p,C.c_int,C.POINTER(C.c_uint64)]
            l.d_run_profile.restype=C.c_int
            for j in range(6):
                for op in ('forward','inverse'):
                    c=j%3;a,_=operands(n,op,rep,c)
                    ns=(C.c_uint64*6)()
                    assert l.d_run_profile(h,a.ctypes.data,int(op=='inverse'),ns)==0
                    assert sha(a)==s['oracle'][op+':'+str(c)]
                    profiles.append(dict(op=op,case=c,ns=list(ns)))
    finally:
        t=time.perf_counter_ns();l.d_destroy(h);close=time.perf_counter_ns()-t
    assert len(rows)==SIZES[n]+6
    assert digest(path)==m['libraries'][arm]
    warm=sum(x['run_ns'] for x in rows[:6]);steady=sum(x['run_ns'] for x in rows[6:])
    return dict(arm=arm,n=n,rep=rep,load_ns=load,create_ns=create,close_ns=close,warm_ns=warm,steady_ns=steady,total_ns=load+create+warm+steady+close,first_ns=load+create+rows[0]['run_ns'],vmhwm_kib=vmhwm(),rss_before_kib=rss_before,ru_maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,rows=rows,profiles=profiles)
def campaign(libs,out):
    out.mkdir(parents=True,exist_ok=False)
    manifest=out/'manifest.json';spec=out/'spec.json'
    dump(manifest,dict(fingerprint=fingerprint(),libraries={a:digest(libs/('libd_'+a+'.so')) for a in engines(256)},sizes=SIZES,reps=REPS,seed=SEED))
    mh=digest(manifest);calls=positions=0;steady_calls=0;results={}
    with (out/'raw.jsonl').open('w') as log:
        for n in SIZES:
            r=root(n)
            assert pow(r,n,P)==P-1 and pow(r,2*n,P)==1
            for rep in range(REPS):
                oracle={}
                for op in OPS:
                    for c in range(3):oracle[op+':'+str(c)]=reference(*operands(n,op,rep,c),r,op)
                s=dict(n=n,rep=rep,root=r,oracle=oracle);dump(spec,s)
                order=list(engines(n));random.Random(SEED+n+rep).shuffle(order)
                group={}
                for arm in order:
                    cmd=[sys.executable,__file__,'worker',str(libs),str(manifest),str(spec),arm]
                    z=subprocess.run(cmd,capture_output=True,text=True)
                    if z.returncode:
                        dump(out/'failure.json',dict(n=n,rep=rep,arm=arm,stderr=z.stderr[-12000:]))
                        raise RuntimeError(z.stderr[-4000:])
                    v=json.loads(z.stdout);group[arm]=v
                    log.write(json.dumps(dict(root=r,**v))+'\n');log.flush()
                    calls+=len(v['rows']);positions+=n*len(v['rows']);steady_calls+=SIZES[n]
                def hashes(v):return [(x['op'],x['case'],x['input'],x['second'],x['output'],x['oracle']) for x in v['rows']]
                assert all(hashes(v)==hashes(group['root_io']) for v in group.values())
                results[n,rep]=group
                print('PASS',n,rep,flush=True)
    expected=sum(REPS*len(engines(n))*(steps+6) for n,steps in SIZES.items())
    assert calls==expected and digest(manifest)==mh
    summary=dict(status='PASS_EXACTNESS',calls=calls,steady_calls=steady_calls,positions=positions,processes=sum(REPS*len(engines(n)) for n in SIZES),discrepancies=0,manifest_sha256=mh,groups=[],scope='single CPU; same modulus/root/bit-reversed spectrum; one resident plan; six verified warmups; only native adapter execution plus common NumPy pointwise product timed in steady; three deterministic cases per operation per replica, repeated; RSS whole process')
    def saving(a,b):return 100*(1-a/b)
    for n in SIZES:
        for arm in engines(n):
            rr=[results[n,j]['root_io'] for j in range(REPS)]
            vv=[results[n,j][arm] for j in range(REPS)]
            q=[saving(a['steady_ns'],b['steady_ns']) for a,b in zip(rr,vv)]
            total=[saving(a['total_ns'],b['total_ns']) for a,b in zip(rr,vv)]
            g=dict(n=n,engine=arm,session_ops=SIZES[n],steady_saving_pct=st.median(q),steady_wins=sum(x>0 for x in q),total_saving_pct=st.median(total),total_wins=sum(x>0 for x in total),sessions=REPS,steady_ms=st.median(x['steady_ns'] for x in vv)/1e6,total_ms=st.median(x['total_ns'] for x in vv)/1e6,first_ms=st.median(x['first_ns'] for x in vv)/1e6,create_ms=st.median(x['create_ns'] for x in vv)/1e6,peak_vmhwm_kib=max(x['vmhwm_kib'] for x in vv),ops={})
            for op in OPS:
                pairs=[(a['run_ns'],b['run_ns']) for x,y in zip(rr,vv) for a,b in zip(x['rows'][6:],y['rows'][6:]) if a['op']==op]
                g['ops'][op]=dict(pairs=len(pairs),root_wins=sum(a<b for a,b in pairs),saving_pct=st.median(saving(a,b) for a,b in pairs),median_us=st.median(b for a,b in pairs)/1000,p95_us=float(np.quantile([b for a,b in pairs],.95))/1000)
            g['profile_us']={}
            for op in ('forward','inverse'):
                pp=[p['ns'] for v in vv for p in v['profiles'] if p['op']==op]
                if pp:g['profile_us'][op]=[st.median(x[i] for x in pp)/1000 for i in range(6)]
            summary['groups'].append(g)
    summary['candidate_vs_hexl']=[]
    for n in SIZES:
        for arm in ('root_io','k4_radix2','k3_avx512','k5_combined'):
            aa=[results[n,j][arm] for j in range(REPS)]
            bb=[results[n,j]['hexl'] for j in range(REPS)]
            q=[saving(a['steady_ns'],b['steady_ns']) for a,b in zip(aa,bb)]
            g=dict(n=n,engine=arm,steady_saving_pct=st.median(q),wins=sum(x>0 for x in q),ops={})
            for op in OPS:
                p=[(x['run_ns'],y['run_ns']) for a,b in zip(aa,bb) for x,y in zip(a['rows'][6:],b['rows'][6:]) if x['op']==op]
                g['ops'][op]=dict(saving_pct=st.median(saving(x,y) for x,y in p),wins=sum(x<y for x,y in p),pairs=len(p),median_us=st.median(x for x,y in p)/1000,hexl_us=st.median(y for x,y in p)/1000)
            summary['candidate_vs_hexl'].append(g)
    summary['factorial']=[]
    for n in SIZES:
        for candidate in ('k4_radix2','k3_avx512','k5_combined'):
            a=[results[n,j][candidate]['steady_ns'] for j in range(REPS)]
            b=[results[n,j]['root_io']['steady_ns'] for j in range(REPS)]
            q=[saving(x,y) for x,y in zip(a,b)]
            summary['factorial'].append(dict(n=n,candidate=candidate,saving_pct=st.median(q),wins=sum(x>0 for x in q),paired_savings_pct=q))
    dump(out/'summary.json',summary);print(json.dumps(summary,indent=2))
if __name__=='__main__':
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    if sys.argv[1]=='worker':print(json.dumps(worker(Path(sys.argv[2]),Path(sys.argv[3]),json.loads(Path(sys.argv[4]).read_text()),sys.argv[5])))
    else:campaign(Path(sys.argv[2]),Path(sys.argv[3]))
