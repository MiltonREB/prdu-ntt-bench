"""M03 exactness and cost/benefit. Pair latencies, isolate RSS in fresh processes."""
import json,os,random,statistics as st,subprocess,sys
from pathlib import Path
p=Path(sys.argv[1]);groups={};pairs=calls=positions=0
for rep in range(3):
 v=json.loads((p/'results'/f'paired_{rep}.json').read_text())
 assert v['status']=='PASS_EXACTNESS' and len(v['rows'])==54
 seen=set()
 for r in v['rows']:
  k=(r['n'],r['op'],r['candidate'],r['baseline'],r['case'])
  assert k not in seen and r['exact'] and r['pairs']==20 and r['candidate_isa']==r['baseline_isa']==2
  seen.add(k)
  a,b=r['candidate_ns'],r['baseline_ns']
  assert len(a)==len(b)==20 and min(a+b)>0
  groups.setdefault(k[:-1],[]).append((rep,r['case'],a,b))
  pairs+=20;calls+=40;positions+=40*r['n']
paired=[]
for (n,op,a,b),rr in sorted(groups.items()):
 assert len(rr)==9 and len({(r,c) for r,c,_,_ in rr})==9
 ss=[100*(1-x/y) for _,_,aa,bb in rr for x,y in zip(aa,bb)]
 paired.append(dict(n=n,op=op,candidate=a,baseline=b,pairs=len(ss),wins=sum(s>0 for s in ss),median_saving_pct=st.median(ss),replica_savings_pct=[st.median(100*(1-x/y) for r,_,aa,bb in rr if r==j for x,y in zip(aa,bb)) for j in range(3)],candidate_us=st.median(x for _,_,aa,_ in rr for x in aa)/1000,baseline_us=st.median(y for _,_,_,bb in rr for y in bb)/1000))
assert calls==6480 and positions==2556887040
threads=sorted(set([1,min(4,len(os.sched_getaffinity(0)))]))
rows=[]
for rep in range(3):
 for n in (4096,131072,1048576):
  for t in threads:
   order=['prdu_forced_pack0','prdu_forced_pack1','prdu_forced_pack2']
   random.Random(98221+rep*19+n+t).shuffle(order)
   for arm in order:
    r=subprocess.run([str(p/'m03_native'),str(p/'libs'),'ib10/k8_oracle.txt',arm,'64',str(n),str(t),'5'],capture_output=True,text=True,timeout=240,check=True)
    x=json.loads(r.stdout);x['rep']=rep
    assert x['status']=='PASS_EXACTNESS' and x['isa']==2 and len(x['samples'])==t
    assert all(len(v)==45 and min(v)>0 for v in x['samples'])
    rows.append(x)
    with (p/'results/raw_rss.jsonl').open('a') as f:f.write(json.dumps(x)+'\n')
gg={}
for x in rows:gg.setdefault((x['arm'],x['n'],x['threads']),[]).append(x)
rss=[]
for (a,n,t),rr in sorted(gg.items()):
 assert len(rr)==3
 base=gg['prdu_forced_pack0',n,t]
 extra=rr[0]['bridge_bytes']-base[0]['bridge_bytes']
 expected=12*n*int(a[-1])
 assert extra==expected,(a,n,extra,expected)
 def op(x,j):return st.median(max(v[i] for v in x['samples']) for start in range(j*3,45,9) for i in range(start,start+3))
 g=dict(arm=a,n=n,threads=t,bridge_bytes=rr[0]['bridge_bytes'],extra_bridge_bytes=extra,peak_rss_kib=max(x['peak_rss_kib'] for x in rr),rss_replicas_kib=[x['peak_rss_kib'] for x in rr],verified_mixed_calls_s=st.median(45*t*1e9/x['verified_wall_ns'] for x in rr))
 for j,name in enumerate(('forward','inverse','product')):
  g[name+'_us']=st.median(op(x,j) for x in rr)/1000
 rss.append(g)
assert len(rows)==3*3*len(threads)*3
v=dict(status='PASS_EXACTNESS',isa=2,paired_calls=calls,paired_positions=positions,paired_pairs=pairs,rss_processes=len(rows),rss_calls=sum(45*x['threads'] for x in rows),rss_positions=sum(45*x['threads']*x['n'] for x in rows),scope='AVX2 forced, API64, original K5 schedule. Packed tables duplicated on purpose, shared across workers; bridge bytes exclude Plan tables, RSS includes harness and oracle. No claim of enforced limits. Mixed throughput includes verification, not product-only throughput.',paired=paired,rss=rss)
(p/'results/summary.json').write_text(json.dumps(v,indent=2)+'\n')
print(json.dumps(v,indent=2))
