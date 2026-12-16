#!/usr/bin/env python3
"""G6b exploratory native matrix. Separate operand sets; no promotion."""
import argparse, hashlib, json, os, random, statistics as st, subprocess, time
from pathlib import Path
P=Path(__file__).resolve().parent
SIZES=(4096,16384,131072,262144,1048576)
CALL_REPS={4096:60,16384:24,131072:9,262144:6,1048576:3}
CAPS=(128,160,192,224,256,384,512)
REF='fbbadc3d57fb318eaa7a6f39647ab58ffda184b2'
BASE='prdu_auto_original_c0_k13_0'
MIB=1048576

def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,x): p.write_text(json.dumps(x,indent=2,sort_keys=True)+'\n')
def median(v): return st.median(v)
def matrix(isa,workers,mode):
    arms=[(f'prdu_{i}_original_c{c}_k13_0',32) for i in ('forced','auto') for c in range(3)]
    if isa==512: arms += [(f'prdu_auto_original_c{c}_k13_2',32) for c in (0,2)]+[('prdu_auto_shifted_c2_k13_2',32)]
    arms += [(BASE,64),('hexl_shared',64),('hexl',64)]
    caps=CAPS
    if mode=='smoke':
        arms=[(BASE,32),(BASE,64),('hexl_shared',64),('hexl',64)]
        caps=(384,); workers=[1]
    return [(n,c,t,a,b) for n in SIZES for c in caps for t in workers for a,b in arms]

def key(row):return tuple(row[k] for k in ('n','cap_mib','threads','arm','bits'))
def group(rows,replicas):
    groups={}
    for x in rows: groups.setdefault(key(x),[]).append(x)
    good={}
    for k,rr in groups.items():
        if len(rr)!=replicas or {x['rep'] for x in rr}!=set(range(replicas)): raise ValueError('incomplete matrix '+str(k))
        if all(x['status']=='PASS_EXACTNESS' and x['peak_bytes']<=x['cap_mib']*MIB for x in rr):
            good[k]={'key':list(k),'verified_products_s':median([x['verified_products_s'] for x in rr]),'product_us':median([x['product_us'] for x in rr]),'peak_mib':max(x['peak_bytes'] for x in rr)/MIB}
    return good

def choose(groups,scenarios):
    out={}
    for n,cap in scenarios:
        gg=[v for k,v in groups.items() if k[:2]==(n,cap) and k[3].startswith('prdu_') and k[4]==32]
        out[f'{n}:{cap}']=max(gg,key=lambda g:(g['verified_products_s'],-g['peak_mib'],str(g['key']))) if gg else None
    return out

def choose_balanced(groups,rows,scenarios,hybrid=False):
    # M11-inspired policy on full three-replica fresh calibration; no holdout access.
    # External selection is a separate diagnostic, not PRDU performance.
    rates={}
    for r in rows:
        if r['status']=='PASS_EXACTNESS':rates.setdefault(key(r),{})[r['rep']]=r['verified_products_s']
    out={}
    for n,cap in scenarios:
        candidates=[v for k,v in groups.items() if k[:2]==(n,cap) and (hybrid or (k[3].startswith('prdu_') and k[4]==32))]
        if not candidates:
            out[f'{n}:{cap}']=None
            continue
        winner=max(candidates,key=lambda g:(g['verified_products_s'],-g['peak_mib'],str(g['key'])))
        # Prefer C0 only in an actual near-tie on the same worker count;
        # never discard a faster external engine by imposing a PRDU preference.
        selected=winner
        if winner['key'][3].startswith('prdu_'):
            baseline=[g for g in candidates if g['key'][2]==winner['key'][2] and g['key'][3]==BASE and g['key'][4]==32 and g['verified_products_s']>=.98*winner['verified_products_s']]
            if baseline:
                inc=baseline[0]
                w,i=rates[tuple(winner['key'])],rates[tuple(inc['key'])]
                if set(w)==set(i) and median([w[j]/i[j] for j in sorted(w)])<1.02:
                    selected=inc
        out[f'{n}:{cap}']=selected
    return out

def choose_blocked(groups,rows,scenarios,hybrid=False):
    # Only fully viable groups enter the normalization; every candidate is
    # compared within the same size/cap/replica randomized block.
    rates={}
    for r in rows:
        if key(r) in groups:
            rates.setdefault(key(r),{})[r['rep']]=r['verified_products_s']
    out={}
    for n,cap in scenarios:
        candidates=[k for k in groups if k[:2]==(n,cap) and (hybrid or (k[3].startswith('prdu_') and k[4]==32))]
        if not candidates:
            out[f'{n}:{cap}']=None
            continue
        ids=sorted(rates[candidates[0]])
        assert all(sorted(rates[k])==ids for k in candidates)
        anchors={j:median([rates[k][j] for k in candidates]) for j in ids}
        assert all(v>0 for v in anchors.values())
        score=lambda k:median([rates[k][j]/anchors[j] for j in ids])
        winner=max(candidates,key=lambda k:(score(k),groups[k]['verified_products_s'],-groups[k]['peak_mib'],str(k)))
        out[f'{n}:{cap}']=dict(groups[winner],blocked_score=score(winner))
    return out

def evaluate(pred,groups,scenarios):
    results=[]
    for n,cap in scenarios:
        gg=[v for k,v in groups.items() if k[:2]==(n,cap)]
        oracle=max(gg,key=lambda g:g['verified_products_s']) if gg else None
        p=pred[f'{n}:{cap}'];selected=groups.get(tuple(p['key'])) if p else None
        result={'n':n,'cap_mib':cap,'prediction':p,'selected':selected,'oracle':oracle,'status':'PASS' if selected else 'N/A_NO_VIABLE' if oracle is None else 'FAIL_SELECTION'}
        if selected and oracle: result['regret_pct']=100*(1-selected['verified_products_s']/oracle['verified_products_s'])
        results.append(result)
    return results

def selftest():
    assert len(matrix(2,[1,2,4],'full'))==945
    assert len(matrix(512,[1,2,4],'full'))==1260
    assert len(matrix(512,[1,2],'full'))==840
    assert len(matrix(2,[1,2,4],'smoke'))==20
    def row(arm,bits,speed,rep,status='PASS_EXACTNESS'):
        return dict(n=4096,cap_mib=128,threads=1,arm=arm,bits=bits,rep=rep,status=status,peak_bytes=16*MIB,verified_products_s=speed,product_us=1)
    rows=[row(BASE,32,100,r) for r in range(3)]+[row('hexl',64,110,r) for r in range(3)]
    g=group(rows,3);p=choose(g,[(4096,128)]);e=evaluate(p,g,[(4096,128)])
    assert abs(e[0]['regret_pct']-100*(1-100/110))<1e-9
    rows[-1]['status']='OOM_KILLED';assert len(group(rows,3))==1
    try:group(rows[:-1],3)
    except ValueError:pass
    else:raise AssertionError('missing replica not rejected')
    assert choose_balanced(g,rows,[(4096,128)])['4096:128']['key'][3]==BASE
    assert choose_balanced(g,rows,[(4096,128)],hybrid=True)['4096:128']['key'][3]=='hexl'
    assert choose_blocked(g,rows,[(4096,128)])['4096:128']['key'][3]==BASE
    assert choose_blocked(g,rows,[(4096,128)],hybrid=True)['4096:128']['key'][3]=='hexl'
    print('PASS_SELFTEST: expanded matrix, blocked policies, pure vs hybrid, regret, OOM and incomplete replica handling')

def trial(cmd,cap,ident,root):
    cg=root/f'prdu-g6d-{os.getpid()}-{ident}';cg.mkdir()
    try:
        def write(k,v):(cg/k).write_text(str(v))
        def read(k):return (cg/k).read_text().strip()
        def events():return {k:int(v) for k,v in (z.split() for z in read('memory.events.local').splitlines())}
        write('memory.max',cap*MIB);write('memory.swap.max',0);write('memory.oom.group',1)
        assert read('memory.max')==str(cap*MIB) and read('memory.swap.max')=='0'
        before=events();uid=int(os.environ.get('SUDO_UID','0'));gid=int(os.environ.get('SUDO_GID','0'))
        def child():
            write('cgroup.procs',os.getpid())
            if uid:os.setgroups([]);os.setgid(gid);os.setuid(uid)
        env=dict(os.environ,OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',OMP_DYNAMIC='FALSE')
        t=time.monotonic();pr=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,preexec_fn=child,env=env)
        timeout=False
        try:out,err=pr.communicate(timeout=240)
        except subprocess.TimeoutExpired:timeout=True;pr.kill();out,err=pr.communicate()
        delta={k:v-before.get(k,0) for k,v in events().items()};peak=int(read('memory.peak'))
        r=dict(peak_bytes=peak,wall_s=time.monotonic()-t,memory_events=delta,returncode=pr.returncode,swap_max_bytes=0)
        if timeout:r.update(status='TIMEOUT',stderr=err[-2000:])
        elif delta.get('oom_kill',0) or delta.get('oom_group_kill',0):r.update(status='OOM_KILLED',stderr=err[-2000:])
        elif pr.returncode:r.update(status='ERROR',stderr=err[-2000:],stdout=out[-2000:])
        else:
            x=json.loads(out);assert x['status']=='PASS_EXACTNESS';r.update(status='PASS_EXACTNESS',native=x)
        if r['status']=='PASS_EXACTNESS' and peak>cap*MIB:r['status']='PEAK_EXCEEDED'
        return r
    finally:cg.rmdir()

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--selftest',action='store_true');ap.add_argument('--plan-only',action='store_true');ap.add_argument('--build',type=Path);ap.add_argument('--drivers',type=Path);ap.add_argument('--out',type=Path);ap.add_argument('--mode',choices=['smoke','full'],default='smoke');ap.add_argument('--replicas',type=int,default=5);a=ap.parse_args()
    if a.selftest:selftest();return
    if a.out is None or a.replicas<2:ap.error('--out required, replicas >=2')
    flags=set(next(x for x in Path('/proc/cpuinfo').read_text().splitlines() if x.startswith('flags')).split())
    if 'avx2' not in flags:raise SystemExit('N/A_ISA: AVX2 unavailable')
    isa=512 if {'avx512f','avx512ifma'}<=flags else 2
    workers=[t for t in (1,2,4) if t<=len(os.sched_getaffinity(0))]
    m=matrix(isa,workers,a.mode);scenarios=sorted({k[:2] for k in m});out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
    plan=dict(isa=isa,workers=workers,mode=a.mode,replicas=a.replicas,rows=[list(x) for x in m],trials_per_phase=len(m)*a.replicas,call_reps=CALL_REPS,block_order='randomized size/cap blocks; randomized arms within each block; independent phase seeds',scope='G6b exploratory: API32/API64 and HEXL; distinct operand sets; not full G6 or production selector')
    dump(out/'plan.json',plan)
    if a.plan_only:print(json.dumps({k:v for k,v in plan.items() if k!='rows'},indent=2));return
    if not a.build or not a.drivers:raise SystemExit('--build and --drivers required')
    build=a.build.resolve();drivers=a.drivers.resolve();root=Path('/sys/fs/cgroup')
    if os.geteuid()!=0 or 'memory' not in (root/'cgroup.subtree_control').read_text().split() or not os.access(root,os.W_OK):
        dump(out/'summary.json',{'status':'N/A_CGROUP'});raise SystemExit('N/A_CGROUP: requires writable delegated cgroup v2 memory controller')
    if (build/'commit.txt').read_text().strip()!=REF:raise SystemExit('build commit mismatch')
    subprocess.run(['sha256sum','-c',str(build/'libraries.sha256')],check=True,cwd=build)
    provenance={'build_commit':REF,'plan_sha256':digest(out/'plan.json'),'oracle':{},'driver':{},'libs':{},'affinity':sorted(os.sched_getaffinity(0))}
    for phase in ('calibration','holdout'):
        provenance['oracle'][phase]=digest(drivers/f'{phase}_oracle.txt');provenance['driver'][phase]=digest(drivers/phase/'g6_product')
    for _,_,_,arm,_ in m:
        name='hexl' if arm=='hexl_shared' else arm;lib=build/'libs'/f'libd_{name}.so';provenance['libs'][name]=digest(lib)
    provenance['reference_manifest_sha256']=digest(drivers/'reference_manifest.json')
    dump(out/'provenance.json',provenance)
    def batch(phase,seed):
        rows=[];exe=drivers/phase/'g6_product';oracle=drivers/f'{phase}_oracle.txt'
        for rep in range(a.replicas):
            rng=random.Random(seed+rep)
            block_order=list(scenarios);rng.shuffle(block_order)
            order=[]
            for sc in block_order:
                block=[k for k in m if k[:2]==sc]
                rng.shuffle(block);order.extend(block)
            for n,cap,t,arm,bits in order:
                reps=CALL_REPS[n]
                r=trial([str(exe),str(build/'libs'),str(oracle),arm,str(bits),str(n),str(t),str(reps)],cap,f'{phase}-{len(rows)}',root)
                r.update(n=n,cap_mib=cap,threads=t,arm=arm,bits=bits,rep=rep,call_reps=reps)
                if r['status']=='PASS_EXACTNESS':
                    x=r['native'];assert (x['n'],x['threads'],x['bits'])==(n,t,bits)
                    assert x['isa']==(2 if arm.startswith('prdu_forced') else isa if arm.startswith('prdu_auto') else 0)
                    assert x['prefix_hits']==[3*reps if arm.endswith('_k13_2') else 0]*t
                    assert len(x['samples'])==t and all(len(v)==3*reps and min(v)>0 for v in x['samples']) and x['verified_wall_ns']>0
                    r.update(verified_products_s=3*reps*t*1e9/x['verified_wall_ns'],product_us=median([max(v[i] for v in x['samples']) for i in range(3*reps)])/1000)
                rows.append(r)
                with (out/f'{phase}.jsonl').open('a') as f:f.write(json.dumps(r)+'\n')
                if r['status'] not in ('PASS_EXACTNESS','OOM_KILLED'):raise RuntimeError('unexplained failure: '+str(r))
        return rows
    cal=batch('calibration',810609);cg=group(cal,a.replicas)
    pred=choose(cg,scenarios)
    pure=choose_balanced(cg,cal,scenarios)
    hybrid=choose_balanced(cg,cal,scenarios,hybrid=True)
    blocked=choose_blocked(cg,cal,scenarios)
    blocked_hybrid=choose_blocked(cg,cal,scenarios,hybrid=True)
    dump(out/'predictions.json',{'g6b_control':pred,'balanced_prdu32':pure,'hybrid_control':hybrid,'blocked_prdu32':blocked,'blocked_hybrid':blocked_hybrid})
    ph=digest(out/'predictions.json');(out/'preholdout.sha256').write_text(ph+'  predictions.json\n')
    hold=batch('holdout',810819);assert digest(out/'predictions.json')==ph
    ev=evaluate(pred,group(hold,a.replicas),scenarios);regs=[r['regret_pct'] for r in ev if 'regret_pct' in r];eligible=[r for r in ev if r['status']!='N/A_NO_VIABLE']
    report=dict(status='COMPLETE_G6B_EXPLORATORY',mode=a.mode,isa=isa,counts={p:{s:sum(r['status']==s for r in rr) for s in ('PASS_EXACTNESS','OOM_KILLED')} for p,rr in [('calibration',cal),('holdout',hold)]},calibration_wall_s=sum(r['wall_s'] for r in cal),holdout_wall_s=sum(r['wall_s'] for r in hold),eligible=len(eligible),passes=sum(r['status']=='PASS' for r in eligible),regret_median_pct=median(regs) if regs else None,regret_max_pct=max(regs) if regs else None,evaluations=ev,scope='Exploratory, no G6 promotion; selected PRDU API32 only; oracle includes controls; fixed historical sizes, fresh operands, product throughput.')
    # Retain the G6b control and original all-catalog oracle.
    # Both new policies are frozen before holdout. Report internal gap separately.
    hg=group(hold,a.replicas)
    def policy_report(p):
        ev=evaluate(p,hg,scenarios)
        for r in ev:
            rr=[g for k,g in hg.items() if k[:2]==(r['n'],r['cap_mib']) and k[3].startswith('prdu_') and k[4]==32]
            own=max(rr,key=lambda g:g['verified_products_s'],default=None)
            r['best_prdu32']=own
            if own and r['oracle']:
                r['catalog_gap_pct']=100*(1-own['verified_products_s']/r['oracle']['verified_products_s'])
            if own and r['selected'] and r['selected']['key'][3].startswith('prdu_') and r['selected']['key'][4]==32:
                r['internal_regret_pct']=100*(1-r['selected']['verified_products_s']/own['verified_products_s'])
        el=[r for r in ev if r['status']!='N/A_NO_VIABLE']
        rs=[r['regret_pct'] for r in ev if 'regret_pct' in r]
        ps=sum(r['status']=='PASS' for r in el)
        return dict(eligible=len(el),passes=ps,median_pct=median(rs) if rs else None,max_pct=max(rs) if rs else None,thresholds_met=bool(rs and len(rs)==len(el)==ps and median(rs)<=2 and max(rs)<=5),external_choices=sum(bool(r['selected'] and not r['selected']['key'][3].startswith('prdu_')) for r in ev),evaluations=ev)
    report.update(status='COMPLETE_G6D_BLOCKED_EXPERIMENT',policies={k:policy_report(v) for k,v in [('g6b_control',pred),('balanced_prdu32',pure),('hybrid_control',hybrid),('blocked_prdu32',blocked),('blocked_hybrid',blocked_hybrid)]},scope='New independent operand salts, five sizes including two unseen, five randomized blocks per phase by default, longer timed batches for small products; five precommitted policies, unchanged all-catalog oracle; hybrid is external control; G6 pending; no promotion.')
    dump(out/'summary.json',report)
    print(json.dumps({**{k:v for k,v in report.items() if k not in ('evaluations','policies')},'policies':{k:{a:b for a,b in v.items() if a!='evaluations'} for k,v in report['policies'].items()}},indent=2))
if __name__=='__main__':main()
