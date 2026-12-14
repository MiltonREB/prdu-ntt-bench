import csv,json,statistics as st,sys,ctypes as C
from pathlib import Path
p=Path(sys.argv[1]);report=json.loads((p/'report.json').read_text())
assert report['status']=='PASS_CAMPAIGN'
rows=[json.loads(l) for l in (p/'raw.jsonl').read_text().splitlines()]
valid=[r for r in rows if 'exact' in r]
assert all(r['exact'] and r['output_sha256']==r['oracle_sha256'] for r in valid)
g={}
for r in rows:
 if r['kind']!='timed':continue
 d=g.setdefault((r['n'],r['op'],r['arm']),{});k=(r['replica'],r['iteration']);assert k not in d;d[k]=r
pairs=[]
for n,op in sorted({k[:2] for k in g}):
 for control,candidate in [('vector_sep','root_sep'),('boundary','root_boundary'),('root_boundary','root_io'),('boundary','root_io'),('opt','root_io')]:
  x=g[n,op,control];y=g[n,op,candidate];assert x.keys()==y.keys()
  assert all((x[k]['input_sha256'],x[k]['second_sha256'],x[k]['oracle_sha256'])==(y[k]['input_sha256'],y[k]['second_sha256'],y[k]['oracle_sha256']) for k in x)
  q=[y[k]['wall_ns']/x[k]['wall_ns'] for k in x]
  pairs.append(dict(n=n,operation=op,control=control,candidate=candidate,pairs=len(q),wins=sum(v<1 for v in q),median_saving_pct=st.median(100*(1-v) for v in q),median_control_ns=st.median(r['wall_ns'] for r in x.values()),median_candidate_ns=st.median(r['wall_ns'] for r in y.values())))
with (p/'root_contrasts.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(pairs[0]));w.writeheader();w.writerows(pairs)
print('PASS_ROOT_AUDIT',len(pairs),sum(x['pairs'] for x in pairs))
