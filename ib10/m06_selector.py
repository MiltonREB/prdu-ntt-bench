"""Frozen evidence-based selector; no calibration against holdout results.
Scope: q=998244353, n=1048576, product-only, API32, shared warmed plans.
Budget is cgroup MiB for the measured harness, not a guarantee for arbitrary callers.
"""
import json,math
from pathlib import Path
def policy(training,isa,cap,available):
    if isa not in (2,512) or cap<=0 or available<1:
        return None
    hosts=[s for s in training['sources'] if s['isa']==isa]
    if not hosts:return None
    tables=[]
    for host in hosts:
        t={}
        for g in host['groups']:
            if g['threads']>available or g['bits']!=32:continue
            key=(g['arm'],g['threads'])
            d=t.setdefault(key,[])
            d.append(g)
        tables.append(t)
    common=set.intersection(*(set(t) for t in tables))
    candidates=[]
    for key in sorted(common):
        observations=[t[key] for t in tables]
        peak=max(g['peak_cgroup_mib'] for gs in observations for g in gs)
        # Fixed headroom chosen before the holdout: 4 MiB or 2%, whichever is larger.
        required=math.ceil(peak+max(4,peak*.02))
        if required>cap:continue
        # Median across tested caps for robustness, normalize across hardware.
        from statistics import median
        scores=[]
        for table,gs in zip(tables,observations):
            best=max(median(x['verified_products_s'] for x in gg) for gg in table.values())
            scores.append(median(x['verified_products_s'] for x in gs)/best)
        candidates.append(dict(arm=key[0],bits=32,threads=key[1],training_peak_mib=peak,required_mib=required,score=min(scores)))
    if not candidates:return None
    return max(candidates,key=lambda x:(x['score'],-x['required_mib'],x['arm']=='prdu_auto_original',x['arm']))
def load():
    return json.loads(Path(__file__).with_name('m06_training.json').read_text())
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('--isa',type=int,required=True)
    p.add_argument('--cap',type=int,required=True)
    p.add_argument('--workers',type=int,required=True)
    a=p.parse_args()
    print(json.dumps(policy(load(),a.isa,a.cap,a.workers),indent=2))
