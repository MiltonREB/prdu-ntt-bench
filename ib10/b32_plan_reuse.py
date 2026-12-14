"""B3.2: compare same-plan reuse versus recreation on fresh synthetic operands.
No changes to public arithmetic kernels; single CPU; matched integrity checks."""
import os,sys,json,time,random,resource,statistics as st,subprocess
from pathlib import Path
import numpy as np
import b31_public_pilot as prev
from adaptive import P,digest
from bench import OPS,reference,sha
SIZES=(256,4096,131072,262144)
COUNTS=(1,8,32)
REPS=3
ARMS=('opt_reuse','root_recreate','root_reuse','adaptive_recreate','adaptive_reuse')
SEED=7314800000
def operands(n,op,rep,i):
    rng=np.random.default_rng(np.random.SeedSequence([SEED,n,OPS.index(op),rep,i]))
    a=rng.integers(0,P,n,dtype=np.uint64)
    b=rng.integers(0,P,n,dtype=np.uint64) if op=='product' else None
    return a,b
def worker(libs,policy_path,s,arm):
    n,op,r,count,rep=(s[k] for k in ('n','op','root','count','rep'))
    t=time.perf_counter_ns()
    policy=json.loads(policy_path.read_text())
    assert policy['schema']=='ib10-b3-public-pilot'
    row=policy['plans'][f'{n}:{op}']
    assert row['root']==r
    session=prev.Session(libs,policy)
    k='opt' if arm=='opt_reuse' else 'root_io' if arm.startswith('root_') else row['root_hot' if count>1 else 'root_cold']
    reuse=arm.endswith('_reuse')
    init=time.perf_counter_ns()-t
    rows=[];plan=None;final_close=0
    try:
        for i in range(count):
            a,b=operands(n,op,rep,i);ih=sha(a);jh=sha(b) if b is not None else None
            t=time.perf_counter_ns()
            if plan is None:plan=session.plan(n,r,op,k);created=True
            else:created=False
            create=time.perf_counter_ns()-t
            t=time.perf_counter_ns();z=plan.run(a,b,op);run=time.perf_counter_ns()-t
            h=sha(z);assert h==s['oracle'][i]
            close=0
            if not reuse:
                t=time.perf_counter_ns();plan.close();close=time.perf_counter_ns()-t;plan=None
            rows.append(dict(i=i,input=ih,second=jh,output=h,oracle=s['oracle'][i],created=created,create_ns=create,run_ns=run,close_ns=close))
    finally:
        if plan is not None:
            t=time.perf_counter_ns();plan.close();final_close=time.perf_counter_ns()-t
    assert sum(v['created'] for v in rows)==(1 if reuse else count)
    assert len({v['input'] for v in rows})==count
    return dict(arm=arm,backend=k,reuse=reuse,init_ns=init,first_ns=init+rows[0]['create_ns']+rows[0]['run_ns'],total_ns=init+final_close+sum(v['create_ns']+v['run_ns']+v['close_ns'] for v in rows),final_close_ns=final_close,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,rows=rows)
def campaign(libs,train,out):
    out.mkdir(parents=True,exist_ok=False)
    prev.SIZES=SIZES
    policy=prev.calibrate(train,libs)
    pp=out/'policy.json';prev.dump(pp,policy);ph=digest(pp)
    spec=out/'spec.json';pairs=[];calls=positions=0
    with (out/'raw.jsonl').open('w') as log,(out/'pairs.jsonl').open('w') as pl:
        for n in SIZES:
            for op in OPS:
                r=policy['plans'][f'{n}:{op}']['root']
                for rep in range(REPS):
                    oracle=[reference(*operands(n,op,rep,i),r,op) for i in range(max(COUNTS))]
                    for count in COUNTS:
                        s=dict(n=n,op=op,root=r,rep=rep,count=count,oracle=oracle[:count])
                        prev.dump(spec,s)
                        order=list(ARMS);random.Random(SEED+n+rep*17+count+OPS.index(op)*113).shuffle(order)
                        results={}
                        for arm in order:
                            v=json.loads(subprocess.check_output([sys.executable,__file__,'worker',str(libs),str(pp),str(spec),arm],text=True))
                            results[arm]=v;calls+=len(v['rows']);positions+=n*len(v['rows'])
                            log.write(json.dumps(dict(spec=s,**v))+'\n');log.flush()
                        def hashes(v):return [(x['input'],x['second'],x['output'],x['oracle']) for x in v['rows']]
                        assert all(hashes(v)==hashes(results['root_reuse']) for v in results.values())
                        row=dict(n=n,op=op,rep=rep,count=count)
                        for arm,v in results.items():
                            for m in ('backend','first_ns','total_ns','peak_rss_kib'):row[arm+'_'+m]=v[m]
                        pairs.append(row);pl.write(json.dumps(row)+'\n');pl.flush()
                print('PASS',n,op,flush=True)
    assert len(pairs)==len(SIZES)*len(OPS)*REPS*len(COUNTS)
    assert calls==len(SIZES)*len(OPS)*REPS*sum(COUNTS)*len(ARMS)
    assert digest(pp)==ph
    assert all(digest(libs/('libd_'+k+'.so'))==policy['libraries'][k] for k in prev.ARMS)
    summary=dict(status='PASS_EXACTNESS',calls=calls,positions=positions,pairs=len(pairs),policy_sha256=ph,groups={})
    comparisons=[('root_reuse','root_recreate'),('adaptive_reuse','adaptive_recreate'),('adaptive_reuse','root_reuse'),('adaptive_reuse','opt_reuse')]
    for count in (0,*COUNTS):
        rr=[v for v in pairs if not count or v['count']==count]
        group={}
        for a,b in comparisons:
            ratios=[100*(1-v[a+'_total_ns']/v[b+'_total_ns']) for v in rr]
            group[a+'_vs_'+b]=dict(median_saving_pct=st.median(ratios),wins=sum(x>0 for x in ratios),pairs=len(rr))
        summary['groups'][str(count)]=group
    prev.dump(out/'summary.json',summary);print(json.dumps(summary,indent=2))
if __name__=='__main__':
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    if sys.argv[1]=='worker':
        print(json.dumps(worker(Path(sys.argv[2]),Path(sys.argv[3]),json.loads(Path(sys.argv[4]).read_text()),sys.argv[5])))
    else:campaign(*map(Path,sys.argv[2:5]))
