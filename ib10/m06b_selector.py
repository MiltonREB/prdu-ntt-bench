"""M06b: calibrate one/two workers, predict four without observing their results.
Calibration uses actual budget caps (128 and 160 MiB); a prediction only
uses calibration obtained at or below the requested cap. No guarantee for
unseen workloads. No production retry policy or automatic fallback after OOM.
"""
from statistics import median
from math import ceil
def policy(training,isa,cap,available,cal):
    candidates=[]
    for arm in sorted({x['arm'] for x in cal}):
        data={}
        for t in (1,2):
            rr=[x for x in cal if x['arm']==arm and x['threads']==t and x['cap_mib']<=cap]
            if len(rr)==2 and all(x['status']=='PASS_EXACTNESS' for x in rr):
                data[t]=(max(x['cgroup_peak_bytes'] for x in rr)/1048576,median(x['verified_products_s'] for x in rr))
        for t,(peak,speed) in data.items():
            required=ceil(peak+max(4,peak*.02))
            if t<=available and required<=cap:
                candidates.append(dict(arm=arm,bits=32,threads=t,required_mib=required,predicted_peak_mib=peak,predicted_products_s=speed,source='local calibration'))
        if available<4 or not all(t in data for t in (1,2)):continue
        peak1,speed1=data[1];peak2,speed2=data[2]
        if peak2<peak1:continue
        peak=peak2+2*(peak2-peak1)
        required=ceil(peak+max(4,peak*.02))
        if required>cap:continue
        matches=[]
        for source in training['sources']:
            if source['isa']!=isa:continue
            gg={t:[g for g in source['groups'] if g['arm']==arm and g['threads']==t] for t in (1,2,4)}
            if not all(gg.values()):continue
            m1,m2,m4=[max(g['peak_cgroup_mib'] for g in gg[t]) for t in (1,2,4)]
            s2,s4=[median(g['verified_products_s'] for g in gg[t]) for t in (2,4)]
            distance=abs(peak1-m1)+abs(peak2-m2)
            # Inflate projection if closest training observation shows positive curvature.
            curvature=max(0,m4-(m2+2*(m2-m1)))
            matches.append((distance,source['job'],s4/s2,curvature))
        if not matches:continue
        distance,job,ratio,curvature=min(matches)
        peak+=curvature
        required=ceil(peak+max(4,peak*.02))
        if required<=cap:
            candidates.append(dict(arm=arm,bits=32,threads=4,required_mib=required,predicted_peak_mib=peak,predicted_products_s=speed2*ratio,source='local 1/2 worker calibration + nearest training memory profile',training_job=job,training_distance_mib=distance))
    if not candidates:return None
    return max(candidates,key=lambda x:(x['predicted_products_s'],-x['required_mib'],x['arm']))
