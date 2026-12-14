"""B3.1 public pilot with matched integrity overhead. Session orchestration only; frozen arithmetic unchanged."""
import os, sys, json, time, random, resource, statistics as st, subprocess
from pathlib import Path
import ctypes as C
from adaptive import AdaptivePlan, fingerprint, digest, P
from bench import Engine, operands, reference, sha, OPS
ARMS=('opt','reciprocal','vector_sep','boundary','root_sep','root_boundary','root_io')
TEST=('opt','root_io','b3','opt_checked','root_io_checked','b31')
SIZES=(256,4096,131072)
COUNTS=(1,8)
def dump(p,obj):
    Path(p).write_text(json.dumps(obj,indent=2,sort_keys=True))
def calibrate(train,libs):
    train=Path(train)
    env=json.loads((train/'environment.json').read_text())
    report=json.loads((train/'report.json').read_text())
    assert report['status']=='PASS_CAMPAIGN' and set(env['arms'])==set(ARMS)
    assert all(digest(libs/('libd_'+k+'.so'))==env['libraries'][k] for k in ARMS)
    g={}; calls=0
    for line in (train/'raw.jsonl').open():
        r=json.loads(line)
        if 'exact' in r:
            assert r['exact'] and r['output_sha256']==r['oracle_sha256']
            calls+=1
        if r['kind'] in ('timed','first'):
            d=g.setdefault((r['n'],r['op'],r['arm'],r['kind']),{})
            key=(r['replica'],r['iteration']); assert key not in d; d[key]=r
    assert calls==report['calls']
    def choose(n,op,arms,kind,margin):
        def get(k):return g[n,op,k,kind]
        def t(r):return r['wall_ns']+(r['create_ns'] if kind=='first' else 0)
        base=get('opt'); ok=['opt']
        for k in arms[1:]:
            x=get(k); assert x.keys()==base.keys()
            assert all(all(x[i][f]==base[i][f] for f in ('input_sha256','second_sha256','oracle_sha256')) for i in x)
            ratios=[t(x[i])/t(base[i]) for i in x]
            if st.median(ratios)<1-margin and sum(v<1 for v in ratios)*3>=2*len(ratios):ok.append(k)
        return min(ok,key=lambda k:st.median(t(r) for r in get(k).values()))
    plans={}
    for n in SIZES:
        for op in OPS:
            root=json.loads((train/f'spec_{n}_{op}_0.json').read_text())['root']
            plans[f'{n}:{op}']=dict(root=root,hot=choose(n,op,ARMS[:4],'timed',.02),cold=choose(n,op,ARMS[:4],'first',.05),root_cold=choose(n,op,ARMS,'first',.05),root_hot=choose(n,op,ARMS,'timed',.02))
    return dict(schema='ib10-b3-public-pilot',fingerprint=fingerprint(),libraries=env['libraries'],plans=plans,training_sha256=digest(train/'raw.jsonl'))
class Session:
    def __init__(self,libs,policy):
        self.libs=libs;self.policy=policy;self.loaded={};self.aff=os.sched_getaffinity(0)
        assert len(self.aff)==1 and policy['fingerprint']==fingerprint()
    def plan(self,n,r,op,k):
        assert os.sched_getaffinity(0)==self.aff
        assert k in ARMS and self.policy['plans'][f'{n}:{op}']['root']==r
        if k not in self.loaded:
            path=self.libs/('libd_'+k+'.so');assert digest(path)==self.policy['libraries'][k]
            l=C.CDLL(str(path));l.d_create.argtypes=[C.c_uint64]*3;l.d_create.restype=C.c_void_p
            l.d_run.argtypes=[C.c_void_p,C.c_void_p,C.c_int];l.d_run.restype=C.c_int
            l.d_destroy.argtypes=[C.c_void_p];l.d_destroy.restype=None;self.loaded[k]=l
        p=AdaptivePlan.__new__(AdaptivePlan);p.h=None;p.bytes=None;p.backend=k;p.n=n;p.op=op;p.lib=self.loaded[k]
        p.h=p.lib.d_create(n,P,r)
        if not p.h:raise RuntimeError('plan creation failed')
        return p
def worker(libs,policy_path,s,arm):
    n,op,r,count,rep,profile=(s[k] for k in ('n','op','root','count','rep','profile'))
    t=time.perf_counter_ns();sess=None;k='opt'
    if arm in ('opt_checked','root_io_checked','b31'):
        p=json.loads(policy_path.read_text());row=p['plans'][f'{n}:{op}']
        assert p['schema']=='ib10-b3-public-pilot' and row['root']==r
        sess=Session(libs,p)
        k={'opt_checked':'opt','root_io_checked':'root_io'}.get(arm,row['root_hot'] if count>=8 and profile=='hot' else row['root_cold'])
    elif arm in ('resident','b3'):
        p=json.loads(policy_path.read_text());row=p['plans'][f'{n}:{op}']
        assert p['schema']=='ib10-b3-public-pilot' and row['root']==r
        if arm=='resident' or (n<=4096 and count>=8):
            sess=Session(libs,p);k=row[profile]
        else:
            assert p['fingerprint']==fingerprint()
            k='opt' if n<=4096 else row['root_cold']
            assert k in ARMS and digest(libs/('libd_'+k+'.so'))==p['libraries'][k]
    elif arm=='root_io':k=arm
    init=time.perf_counter_ns()-t;rows=[]
    for i in range(count):
        x,y=operands(n,op,rep,i%3);ih=sha(x);jh=sha(y) if y is not None else None
        t=time.perf_counter_ns();e=sess.plan(n,r,op,k) if sess else Engine(libs/('libd_'+k+'.so'),k,n,r);create=time.perf_counter_ns()-t
        try:
            t=time.perf_counter_ns();z=e.run(x,y,op);run=time.perf_counter_ns()-t
            actual=sha(z);expected=s['oracle'][str(i%3)]
            assert actual==expected
        finally:
            t=time.perf_counter_ns();e.close();close=time.perf_counter_ns()-t
        rows.append(dict(i=i,input=ih,second=jh,output=actual,oracle=expected,create_ns=create,run_ns=run,close_ns=close))
    return dict(arm=arm,backend=k,resident=bool(sess),init_ns=init,first_ns=init+rows[0]['create_ns']+rows[0]['run_ns'],total_ns=init+sum(v['create_ns']+v['run_ns']+v['close_ns'] for v in rows),peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,rows=rows)
def campaign(libs,train,out):
    out.mkdir(parents=True,exist_ok=False)
    p=calibrate(train,libs);policy_path=out/'policy.json';dump(policy_path,p);ph=digest(policy_path)
    os.environ['IB10_STAGE']='holdout';os.environ['IB10_SEED_BASE']='6314800000'
    spec_path=out/'spec.json';pairs=[];calls=0
    with (out/'raw.jsonl').open('w') as log,(out/'pairs.jsonl').open('w') as pl:
        for n in SIZES:
            for op in OPS:
                r=p['plans'][f'{n}:{op}']['root']
                for rep in range(2):
                    oracle={str(i):reference(*operands(n,op,rep,i),r,op) for i in range(3)}
                    for profile in ('cold','hot'):
                        for count in COUNTS:
                            s=dict(n=n,op=op,root=r,count=count,rep=rep,profile=profile,oracle=oracle)
                            dump(spec_path,s);order=list(TEST);random.Random(n+rep*17+count+OPS.index(op)*113+(profile=='hot')).shuffle(order);results={}
                            for arm in order:
                                v=json.loads(subprocess.check_output([sys.executable,__file__,'worker',str(libs),str(policy_path),str(spec_path),arm],text=True))
                                results[arm]=v;calls+=len(v['rows']);log.write(json.dumps(dict(spec=s,**v))+'\n');log.flush()
                            def hashes(v):return [(x['input'],x['second'],x['output'],x['oracle']) for x in v['rows']]
                            assert all(hashes(v)==hashes(results['opt']) for v in results.values())
                            b=results['b31'];row=dict(n=n,op=op,rep=rep,profile=profile,count=count,backend=b['backend'],resident=b['resident'])
                            for arm,v in results.items():
                                for m in ('first_ns','total_ns','peak_rss_kib'):row[arm+'_'+m]=v[m]
                                if arm!='b31':row['saving_vs_'+arm]=100*(1-b['total_ns']/v['total_ns'])
                            pairs.append(row);pl.write(json.dumps(row)+'\n');pl.flush()
                print('PASS',n,op,flush=True)
    assert len(pairs)==72 and calls==1944 and digest(policy_path)==ph
    assert all(digest(libs/('libd_'+k+'.so'))==p['libraries'][k] for k in ARMS)
    summary=dict(status='PASS_EXACTNESS',calls=calls,pairs=len(pairs),policy_sha256=ph,groups={})
    for label,rr in [('all',pairs),('small_repeated',[v for v in pairs if v['n']<=4096 and v['count']>=8]),('small_single',[v for v in pairs if v['n']<=4096 and v['count']==1]),('large',[v for v in pairs if v['n']>4096])]:
        summary['groups'][label]={k:dict(median_saving_pct=st.median(v['saving_vs_'+k] for v in rr),wins=sum(v['saving_vs_'+k]>0 for v in rr),pairs=len(rr)) for k in TEST if k!='b31'}
    dump(out/'summary.json',summary);print(json.dumps(summary,indent=2))
if __name__=='__main__':
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    if sys.argv[1]=='worker':
        print(json.dumps(worker(Path(sys.argv[2]),Path(sys.argv[3]),json.loads(Path(sys.argv[4]).read_text()),sys.argv[5])))
    else:campaign(*map(Path,sys.argv[2:5]))
