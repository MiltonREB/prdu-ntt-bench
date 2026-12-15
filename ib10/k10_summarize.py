import json,statistics as st,sys
from pathlib import Path
p=Path(sys.argv[1])
rows=[json.loads(l) for f in sorted(p.glob('raw_*.jsonl')) for l in f.read_text().splitlines()]
arms=('k5_shared_radix2','k9_export1','k9_nocanon','hexl','hexl_shared')
keys={(r['n'],r['threads'],r['block'],r['op'],r['case'],r['arm']):r for r in rows}
assert len(rows)==len(keys)==3*2*15*3*3*5
assert all(len(r['ns'])==r['threads'] and min(r['ns'])>0 for r in rows)
groups=[]
for n in (4096,131072,1048576):
 for t in (1,4):
  for op in ('forward','inverse','product'):
   for arm in arms:
    block_savings=[];block_hexl=[];block_lat=[]
    for b in range(15):
     def med(a):
      return st.median(max(keys[n,t,b,op,c,a]['ns']) for c in range(3))
     v,base,h=med(arm),med(arms[0]),med('hexl')
     block_lat.append(v/1000)
     block_savings.append(100*(1-v/base))
     block_hexl.append(100*(1-v/h))
    groups.append(dict(n=n,threads=t,op=op,arm=arm,median_us=st.median(block_lat),saving_vs_base_pct=st.median(block_savings),wins_vs_base=sum(x>0 for x in block_savings),saving_vs_hexl_pct=st.median(block_hexl),wins_vs_hexl=sum(x>0 for x in block_hexl),block_savings_pct=block_savings))
out=dict(status='PASS_EXACTNESS',rounds=len(rows),calls=sum(x['threads'] for x in rows),positions=sum(x['threads']*x['n'] for x in rows),scope='same process per size/thread count; paired identical cases; maximum per-worker compute latency, not throughput; aggregate RSS not comparable; fifteen blocks; fixed three oracle cases; no inference across hosts',groups=groups)
(p/'summary.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
