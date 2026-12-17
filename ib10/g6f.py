"""G6f small products, all G6d arms, T4. No promotion or engine edits."""
from pathlib import Path
import subprocess,sys,shutil

def change(s,x,y):
    assert s.count(x)==1,x
    return s.replace(x,y)

RULES="""
    # All four extra rounds are logged for rank diagnostics, also when
    # neither policy triggers. Only calibration can activate a policy.
    cal=batch('calibration',170501)
    cg=group(cal,5)
    ref=choose_balanced(cg,cal,scenarios)
    block=choose_blocked(cg,cal,scenarios)
    plans={}
    for n,c in scenarios:
        label=f'{n}:{c}'
        keys=[k for k in cg if k[:2]==(n,c) and k[4]==32 and k[3].startswith('prdu_')]
        keys.sort(key=lambda k:(-cg[k]['verified_products_s'],k))
        def spread(k):
            v=[x['verified_products_s'] for x in cal if key(x)==k]
            return (max(v)-min(v))/median(v)
        near=[k for k in keys if cg[k]['verified_products_s']>=.98*cg[keys[0]]['verified_products_s']]
        plans[label]=dict(guard=max(map(spread,keys[:2]))>.05,tie=len(near)>1,
                          near=near,rank=keys,watchdog=(n,c)==(4096,160))
    dump(out/'triggers.json',plans)
    extra=batch('fresh',170601)
    eg=group(extra,4)
    rates={key(r):{} for r in extra}
    for r in extra:
        if key(r) in eg:rates[key(r)][r['rep']]=r['verified_products_s']
    guarded=ref.copy();paired=ref.copy()
    for label,p in plans.items():
        old=tuple(ref[label]['key'])
        if old not in eg:raise RuntimeError('reference lost viability')
        candidates=[k for k in p['rank'] if k in eg]
        ranks=[sorted(candidates,key=lambda k:(-rates[k][i],k)) for i in range(4)]
        p['fresh_ranks']=ranks
        p['stats']={}
        for k in candidates:
            ratio=[rates[k][i]/rates[old][i] for i in range(4)]
            p['stats'][k[3]]=dict(wins=sum(v>1 for v in ratio),ratio=median(ratio),
                                 mean_rank=sum(r.index(k)+1 for r in ranks)/4)
        for tag,dest in [('guard',guarded),('tie',paired)]:
            if not p[tag]:continue
            allowed=[k for k in candidates if tag=='guard' or k in p['near'] or k[3] in (BASE,LAZY)]
            def quality(k):
                s=p['stats'][k[3]]
                return (s['ratio'],-s['mean_rank'],k)
            better=[k for k in allowed if quality(k)[0]>=1.01 and p['stats'][k[3]]['wins']>=3]
            if better:dest[label]=eg[max(better,key=quality)]
    dump(out/'rank.json',plans)
    policies={'balanced':ref,'blocked':block,'stability':guarded,'tie':paired}
    dump(out/'predictions.json',policies)
    ph=digest(out/'predictions.json')
    (out/'preholdout.sha256').write_text(ph+'  predictions.json'+chr(10))
    hold=batch('holdout',170701)
    assert digest(out/'predictions.json')==ph
    hg=group(hold,5)
"""
def prepare(root,work):
    shutil.copytree(root/'ib10/g6b_full',work)
    prep=work/'prepare_g6d.py'
    s=change(prep.read_text(),'sizes=(4096,16384,131072,262144,1048576)','sizes=(4096,16384)')
    s=change(s,'for n in (16384,262144)','for n in (16384,)')
    s=change(s,"salts={'calibration':0x161601,'holdout':0x161602}",
        "salts=dict(calibration=0xa58371f2, fresh0=0x139a40bc, fresh1=0xc8951247, fresh2=0x6f28a935, fresh3=0x27b931ed, holdout=0xe56ca80f)")
    s=change(s,"assert set(hashes['calibration']).isdisjoint(hashes['holdout'])",
             "assert len(set(sum(hashes.values(),[])))==6*18")
    prep.write_text(s)
    p=work/'g6d_native.py'
    s=change(p.read_text(),'m=matrix(isa,workers,a.mode);',"""assert 4 in workers and a.replicas==5 and a.mode=='full'
    workers=[4]
    LAZY='prdu_auto_original_c0_k13_2'
    m=[k for k in matrix(isa,workers,a.mode) if k[0]<=16384]
    """)
    s=change(s,"for phase in ('calibration','holdout'):","for phase in ('calibration','fresh0','fresh1','fresh2','fresh3','holdout'):")
    s=change(s,"        rows=[];exe=drivers/phase/'g6_product';oracle=drivers/f'{phase}_oracle.txt'\n        for rep in range(a.replicas):","""        rows=[]
        for rep in range(4 if phase=='fresh' else 5):
            tag=phase+str(rep) if phase=='fresh' else phase
            exe=drivers/tag/'g6_product';oracle=drivers/f'{tag}_oracle.txt'""")
    s=change(s,'                rng.shuffle(block);order.extend(block)',"""                if phase=='fresh':block=[k for k in block if k[4]==32]
                pair=sorted([k for k in block if k[3] in (BASE,LAZY) and k[4]==32])
                if rep%2:pair.reverse()
                left=[k for k in block if k not in pair]
                rng.shuffle(left);j=rng.randrange(len(left)+1)
                order.extend(left[:j]+pair+left[j:])""")
    s=s[:s.index("    cal=batch('calibration'")]+RULES+s[s.index('    def policy_report(p):'):]
    s=s[:s.index("    report.update(status=")]+"""    report=dict(status='G6F_FOCUSED_T4',isa=isa,policies={k:policy_report(v) for k,v in policies.items()},
        counts={k:len(v) for k,v in [('calibration',cal),('fresh',extra),('holdout',hold)]})
    dump(out/'summary.json',report)
    print(report['counts'],{k:(v['median_pct'],v['max_pct']) for k,v in report['policies'].items()})
if __name__=='__main__':main()
"""
    s=s.replace("trials_per_phase=len(m)*a.replicas","initial_and_holdout_each=len(m)*5,fresh_trials=4*sum(k[4]==32 for k in m)").replace("G6b exploratory: API32/API64 and HEXL; distinct operand sets; not full G6 or production selector","G6f two sizes, T4, separate fresh batches, no promotion")
    p.write_text(s)
if __name__=='__main__':
    root=Path(__file__).resolve().parents[1]
    out=Path(sys.argv[1]).resolve()
    work=out/'protocol'
    prepare(root,work)
    subprocess.run(['bash',str(work/'run_g6d.sh'),str(root),str(out/'native'),'full'],check=True)
