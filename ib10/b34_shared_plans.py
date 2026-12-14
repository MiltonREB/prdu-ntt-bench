"""B3.4: cross-operation plan sharing vs operation-specific cache; sequential public arithmetic only."""
import os,sys,json,time,random,resource,statistics as st,subprocess,ctypes as C
from pathlib import Path
from collections import OrderedDict
import b31_public_pilot as prev
import b32_plan_reuse as source
from adaptive import digest
from bench import OPS,reference,sha
SIZES=(256,4096,131072,262144)
SEED=9314800000
source.SEED=SEED
REPS=3
STEPS=48
TRACES=('local','round_robin','bursts','interleaved')
ARMS={k:(8,8*1024**2) for k in ('root_separate','root_shared','opt_separate','opt_shared','adaptive_separate','adaptive_shared')}
def trace(kind,rep):
    keys=[(n,op) for n in SIZES for op in OPS]
    rng=random.Random(SEED+rep)
    rng.shuffle(keys)
    if kind=='interleaved':
        ns=list(SIZES);rng.shuffle(ns)
        return [(ns[(i//12)%len(ns)],OPS[i%3]) for i in range(STEPS)]
    if kind=='local':
        hot=keys[:2]
        return [keys[2+i//12] if i%12==11 else hot[i%2] for i in range(STEPS)]
    if kind=='round_robin':return [keys[i%len(keys)] for i in range(STEPS)]
    return [keys[(i//6)%len(keys)] for i in range(STEPS)]
def worker(libs,pp,s,arm):
    cap,budget=ARMS[arm]
    t=time.perf_counter_ns()
    policy=json.loads(pp.read_text())
    assert policy['schema']=='ib10-b3-public-pilot'
    session=prev.Session(libs,policy)
    cache=OrderedDict();resident=0;max_resident=0;max_entries=0
    init=time.perf_counter_ns()-t
    hits=misses=evictions=bypasses=cross_hits=0;rows=[];final_close=0
    def evict():
        nonlocal resident,evictions
        _,(q,b)=cache.popitem(last=False)
        q.close();resident-=b;evictions+=1
    try:
        for i,d in enumerate(s['steps']):
            n,op,r=d['n'],d['op'],d['root']
            a,b=source.operands(n,op,s['rep'],i);ih=sha(a);jh=sha(b) if b is not None else None
            t=time.perf_counter_ns()
            row=policy['plans'][f'{n}:{op}'];assert row['root']==r
            k='opt' if arm.startswith('opt') else row['root_hot'] if arm.startswith('adaptive') else 'root_io'
            key=(k,n,r) if arm.endswith('_shared') else (k,n,r,op)
            hit=key in cache
            if hit:
                plan,old_size=cache.pop(key);resident-=old_size;hits+=1
                assert plan.n==n and plan.backend==k
                if plan.op!=op:
                    assert arm.endswith('_shared')
                    cross_hits+=1
                    plan.op=op
            else:
                misses+=1
                plan=session.plan(n,r,op,k)
                old_size=0
            keep=False
            try:
                query=plan.lib.d_bridge_bytes
                query.argtypes=[C.c_void_p];query.restype=C.c_uint64
                before=int(query(plan.h))
                if hit:assert before==old_size
                acquire=time.perf_counter_ns()-t
                t=time.perf_counter_ns();z=plan.run(a,b,op);run=time.perf_counter_ns()-t
                h=sha(z);assert h==d['oracle']
                t=time.perf_counter_ns()
                # Lazy buffers become materialized inside run(), not d_create().
                size=int(query(plan.h));assert size>0
                if cap and size<=budget:
                    while cache and (len(cache)>=cap or resident+size>budget):evict()
                    cache[key]=(plan,size);resident+=size;keep=True
                else:bypasses+=1
                assert resident==sum(v[1] for v in cache.values())
                assert len(cache)<=cap and resident<=budget
                max_resident=max(max_resident,resident);max_entries=max(max_entries,len(cache))
            finally:
                if not keep:plan.close()
            close=time.perf_counter_ns()-t
            rows.append(dict(i=i,n=n,op=op,backend=k,hit=hit,bridge_bytes_before=before,bridge_bytes=size,resident_bridge_bytes=resident,entries=len(cache),input=ih,second=jh,output=h,oracle=d['oracle'],acquire_ns=acquire,run_ns=run,close_ns=close))
    finally:
        t=time.perf_counter_ns()
        for q,_ in cache.values():q.close()
        cache.clear();final_close=time.perf_counter_ns()-t
    assert hits+misses==len(rows)==STEPS
    assert 0<=cross_hits<=hits
    if arm.endswith('_separate'):assert cross_hits==0
    if s['kind']=='interleaved' and arm=='root_shared':assert cross_hits>0
    assert len({v['input'] for v in rows})==STEPS
    return dict(arm=arm,cross_hits=cross_hits,hits=hits,misses=misses,evictions=evictions,bypasses=bypasses,max_resident_bridge_bytes=max_resident,max_entries=max_entries,entry_cap=cap,bridge_budget_bytes=budget,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,init_ns=init,final_close_ns=final_close,total_ns=init+final_close+sum(v['acquire_ns']+v['run_ns']+v['close_ns'] for v in rows),first_ns=init+rows[0]['acquire_ns']+rows[0]['run_ns'],rows=rows)
def campaign(libs,train,out):
    out.mkdir(parents=True,exist_ok=False)
    prev.SIZES=SIZES
    p=prev.calibrate(train,libs);pp=out/'policy.json';prev.dump(pp,p);ph=digest(pp)
    spec=out/'spec.json';pairs=[];calls=positions=0
    with (out/'raw.jsonl').open('w') as log,(out/'pairs.jsonl').open('w') as pl:
        for kind in TRACES:
            for rep in range(REPS):
                steps=[]
                for i,(n,op) in enumerate(trace(kind,rep)):
                    r=p['plans'][f'{n}:{op}']['root']
                    steps.append(dict(n=n,op=op,root=r,oracle=reference(*source.operands(n,op,rep,i),r,op)))
                s=dict(kind=kind,rep=rep,steps=steps);prev.dump(spec,s)
                order=list(ARMS);random.Random(SEED+rep+100*TRACES.index(kind)).shuffle(order)
                results={}
                for arm in order:
                    v=json.loads(subprocess.check_output([sys.executable,__file__,'worker',str(libs),str(pp),str(spec),arm],text=True))
                    results[arm]=v;calls+=len(v['rows']);positions+=sum(x['n'] for x in v['rows'])
                    log.write(json.dumps(dict(kind=kind,rep=rep,**v))+'\n');log.flush()
                def hashes(v):return [(x['n'],x['op'],x['input'],x['second'],x['output'],x['oracle']) for x in v['rows']]
                assert all(hashes(v)==hashes(results['root_separate']) for v in results.values())
                row=dict(kind=kind,rep=rep)
                for arm,v in results.items():
                    for m in ('total_ns','first_ns','cross_hits','hits','misses','evictions','bypasses','max_resident_bridge_bytes','max_entries','peak_rss_kib'):row[arm+'_'+m]=v[m]
                pairs.append(row);pl.write(json.dumps(row)+'\n');pl.flush()
                print('PASS',kind,rep,flush=True)
    assert len(pairs)==len(TRACES)*REPS and calls==len(pairs)*STEPS*len(ARMS)
    assert digest(pp)==ph
    assert all(digest(libs/('libd_'+k+'.so'))==p['libraries'][k] for k in prev.ARMS)
    summary=dict(status='PASS_EXACTNESS',calls=calls,positions=positions,pairs=len(pairs),policy_sha256=ph,groups={},memory_scope='retained bridge buffers after each completed operation only; excludes native core tables, allocator and transient active plan; RSS measured separately')
    comps=[('root_shared','root_separate'),('opt_shared','opt_separate'),('adaptive_shared','adaptive_separate'),('adaptive_shared','root_shared'),('opt_shared','root_shared')]
    for kind in ('all',*TRACES):
        rr=[v for v in pairs if kind=='all' or v['kind']==kind]
        group={}
        for a,b in comps:
            q=[100*(1-v[a+'_total_ns']/v[b+'_total_ns']) for v in rr]
            group[a+'_vs_'+b]=dict(median_saving_pct=st.median(q),wins=sum(x>0 for x in q),pairs=len(rr))
        group['cache']={a:dict(hit_pct=100*sum(v[a+'_hits'] for v in rr)/(len(rr)*STEPS),cross_hits=sum(v[a+'_cross_hits'] for v in rr),max_resident_bridge_bytes=max(v[a+'_max_resident_bridge_bytes'] for v in rr),max_entries=max(v[a+'_max_entries'] for v in rr),max_rss_kib=max(v[a+'_peak_rss_kib'] for v in rr)) for a in ARMS}
        summary['groups'][kind]=group
    prev.dump(out/'summary.json',summary);print(json.dumps(summary,indent=2))
if __name__=='__main__':
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    if sys.argv[1]=='worker':
        print(json.dumps(worker(Path(sys.argv[2]),Path(sys.argv[3]),json.loads(Path(sys.argv[4]).read_text()),sys.argv[5])))
    else:campaign(*map(Path,sys.argv[2:5]))
