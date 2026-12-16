"""M08: precommitted local calibration + nearest frozen M07 profile.
Scope: shared API32 product, n=1048576, p=998244353.
No four-worker calibration, no use of evaluation outcomes in selection.
A model estimate is not a memory guarantee outside the enforced cgroup.
"""
from statistics import median
from math import ceil
from pathlib import Path
import json
def load():
    return json.loads(Path(__file__).with_name('m08_training.json').read_text())
def required(peak):
    return ceil(peak+max(4,peak*.02))
def calibration_pair(cal,arm,t,cap):
    # Use only successful pairs observed at a cap no larger than the request.
    for c in sorted({x['cap_mib'] for x in cal if x['arm']==arm and x['threads']==t and x['cap_mib']<=cap},reverse=True):
        rr=[x for x in cal if (x['arm'],x['threads'],x['cap_mib'])==(arm,t,c)]
        if len(rr)==2 and all(x['status']=='PASS_EXACTNESS' and x['cgroup_peak_bytes']<=c*1048576 for x in rr):
            return (max(x['cgroup_peak_bytes'] for x in rr)/1048576,median(x['verified_products_s'] for x in rr))
    return None
def policy(training,isa,cap,available,cal,historical_only=False):
    if isa not in (2,512) or cap<=0 or available<1:return None
    candidates=[]
    for arm in sorted({x['arm'] for x in cal}):
        if historical_only and not arm.endswith('_c0_k13_0'):continue
        if isa==2 and arm.endswith('_k13_2'):continue
        data={t:calibration_pair(cal,arm,t,cap) for t in (1,2)}
        for t,val in data.items():
            if val is None:continue
            peak,speed=val
            if t<=available and required(peak)<=cap:
                candidates.append(dict(arm=arm,bits=32,threads=t,required_mib=required(peak),predicted_peak_mib=peak,predicted_products_s=speed,source='local calibration'))
        if available<4 or data[1] is None or data[2] is None:continue
        p1,s1=data[1];p2,s2=data[2]
        if p2<p1 or s1<=0 or s2<=0:continue
        matches=[]
        for source in training['sources']:
            # Only M07 AVX512 host profiles exist. For AVX2-only local hosts,
            # the forced-AVX2 arm is the proxy, not an AVX512 auto profile.
            a=arm
            if isa==2:a=arm.replace('prdu_auto_','prdu_forced_',1)
            elif source['isa']!=isa:continue
            gg={t:[g for g in source['groups'] if g['arm']==a and g['threads']==t] for t in (1,2,4)}
            if not all(gg.values()):continue
            m1,m2,m4=[max(g['peak_cgroup_mib'] for g in gg[t]) for t in (1,2,4)]
            v1,v2,v4=[median(g['verified_products_s'] for g in gg[t]) for t in (1,2,4)]
            if min(v1,v2,v4)<=0:continue
            distance=abs(p1-m1)+abs(p2-m2)+4*abs(s2/s1-v2/v1)
            curvature=max(0,m4-(m2+2*(m2-m1)))
            matches.append((distance,source['job'],v4/v2,curvature,a))
        if not matches:continue
        dist,job,ratio,curvature,matched=min(matches)
        peak=p2+2*(p2-p1)+curvature
        if required(peak)<=cap:
            candidates.append(dict(arm=arm,bits=32,threads=4,required_mib=required(peak),predicted_peak_mib=peak,predicted_products_s=s2*ratio,source='local slope and nearest M07 scaling',training_job=job,training_arm=matched,distance=dist))
    if not candidates:return None
    return max(candidates,key=lambda x:(x['predicted_products_s'],-x['required_mib'],x['arm']))
