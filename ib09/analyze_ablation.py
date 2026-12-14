import csv,json,statistics as st,sys
from pathlib import Path
p=Path(sys.argv[1]); report=json.loads((p/'report.json').read_text())
assert report['status']=='PASS_CAMPAIGN'
raw=[json.loads(l) for l in (p/'raw.jsonl').read_text().splitlines()]
rows=[r for r in raw if r['kind']=='timed']; assert all(r['exact'] for r in rows)
arms=('opt','reciprocal','vector_sep','boundary')
groups={}
for r in rows:
 key=(r['n'],r['op'],r['arm']); k=(r['replica'],r['iteration'])
 d=groups.setdefault(key,{});assert k not in d;d[k]=r
out=[]
for n,op in sorted(set((r['n'],r['op']) for r in rows)):
 for lo,hi in list(zip(arms,arms[1:]))+[('opt','boundary')]:
  a=groups[n,op,lo];b=groups[n,op,hi];assert a.keys()==b.keys()
  assert all((a[k]['input_sha256'],a[k]['second_sha256'],a[k]['output_sha256'])==(b[k]['input_sha256'],b[k]['second_sha256'],b[k]['output_sha256']) for k in a)
  ratios=[b[k]['wall_ns']/a[k]['wall_ns'] for k in a]
  out.append(dict(n=n,operation=op,control=lo,candidate=hi,pairs=len(ratios),wins=sum(x<1 for x in ratios),median_control_ns=st.median(a[k]['wall_ns'] for k in a),median_candidate_ns=st.median(b[k]['wall_ns'] for k in b),median_saving_pct=st.median(100*(1-x) for x in ratios),median_speedup=st.median(1/x for x in ratios)))
with (p/'ablation_pairs.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(out[0]));w.writeheader();w.writerows(out)
print(json.dumps(dict(status='PASS_ABLATION',contrasts=len(out),pairs=sum(x['pairs'] for x in out),scope='reciprocal changes inverse plan and addressing; SIMD separate changes arithmetic and tables; fused changes boundary passes and stage grouping. Not independent additive causal percentages.'),indent=2))
