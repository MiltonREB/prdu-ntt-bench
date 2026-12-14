#!/usr/bin/env python3
"""Freeze from training only. Audit on independent holdout, never retune."""
import argparse,csv,hashlib,json,statistics as st,os
from pathlib import Path
from adaptive import ARMS,fingerprint,digest
def read(p):
 p=Path(p);report=json.loads((p/'report.json').read_text());assert report['status']=='PASS_CAMPAIGN'
 env=json.loads((p/'environment.json').read_text())
 rows=[json.loads(l) for l in (p/'raw.jsonl').read_text().splitlines()]
 assert all(r['exact'] and r['output_sha256']==r['oracle_sha256'] for r in rows if 'exact' in r)
 assert sum(r['kind']=='timed' for r in rows)==report['timed']
 g={}
 for r in rows:
  if r['kind'] not in ('timed','first'):continue
  key=(r['n'],r['op'],r['arm'],r['kind']);k=(r['replica'],r['iteration'])
  d=g.setdefault(key,{});assert k not in d;d[k]=r
 return p,report,env,g
def pair(g,n,op,a,b,kind):
 x=g[n,op,a,kind];y=g[n,op,b,kind];assert x.keys()==y.keys()
 assert all((x[k]['input_sha256'],x[k]['second_sha256'],x[k]['oracle_sha256'])==(y[k]['input_sha256'],y[k]['second_sha256'],y[k]['oracle_sha256']) for k in x)
 def t(r):return r['wall_ns']+(r['create_ns'] if kind=='first' else 0)
 return [t(x[k])/t(y[k]) for k in x]
def train(a):
 p,report,env,g=read(a.data);assert set(env['arms'])==set(ARMS)
 plans={}
 for n,op in sorted({k[:2] for k in g}):
  root=json.loads((p/f'spec_{n}_{op}_0.json').read_text())['root'];row={'root':root}
  for profile,kind,margin in [('hot','timed',.02),('cold','first',.05)]:
   eligible=['opt']
   for arm in ARMS[1:]:
    ratios=pair(g,n,op,arm,'opt',kind)
    if st.median(ratios)<1-margin and sum(v<1 for v in ratios)*3>=2*len(ratios):eligible.append(arm)
   def med(arm):
    return st.median(r['wall_ns']+(r['create_ns'] if kind=='first' else 0) for r in g[n,op,arm,kind].values())
   row[profile]=min(eligible,key=med)
  plans[f'{n}:{op}']=row
 doc=dict(schema='ib10-adaptive-v1',fingerprint=fingerprint(),libraries=env['libraries'],training_raw_sha256=digest(p/'raw.jsonl'),training_seed_base=1014000000,hot_margin=.02,cold_margin=.05,plans=plans)
 Path(a.policy).write_text(json.dumps(doc,indent=2,sort_keys=True))
 print('POLICY_FROZEN',len(plans),digest(a.policy),flush=True)
def audit(a):
 p,report,env,g=read(a.data);policy=json.loads(Path(a.policy).read_text());assert policy['fingerprint']==fingerprint()
 assert digest(p/'raw.jsonl')!=policy['training_raw_sha256']
 assert all(env['libraries'][k]==v for k,v in policy['libraries'].items())
 rows=[]
 for key,row in policy['plans'].items():
  n,op=key.split(':');n=int(n)
  for profile,kind in [('hot','timed'),('cold','first')]:
   arm='adaptive_'+profile;assert all(r['selected']==row[profile] for r in g[n,op,arm,kind].values())
   ratios=pair(g,n,op,arm,'opt',kind)
   def med(k):return st.median(r['wall_ns']+(r['create_ns'] if kind=='first' else 0) for r in g[n,op,k,kind].values())
   best=min(ARMS,key=med);regret=100*(med(arm)/med(best)-1)
   rows.append(dict(n=n,operation=op,profile=profile,selected=row[profile],holdout_best=best,pairs=len(ratios),wins=sum(x<1 for x in ratios),median_saving_pct=st.median(100*(1-x) for x in ratios),regret_pct=regret,adaptive_ns=med(arm),opt_ns=med('opt')))
 with (p/'selector_audit.csv').open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 summary={}
 for profile in ('hot','cold'):
  rr=[r for r in rows if r['profile']==profile];summary[profile]=dict(groups=len(rr),positive=sum(r['median_saving_pct']>0 for r in rr),median_saving_pct=st.median(r['median_saving_pct'] for r in rr),median_regret_pct=st.median(r['regret_pct'] for r in rr),worst_regret_pct=max(r['regret_pct'] for r in rr),within_5_pct=sum(r['regret_pct']<=5 for r in rr))
 # Performance promotion is a separate gate. Exactness is not speed.
 hot=summary['hot'];summary['promotion']='REVIEW' if hot['positive']>=.8*hot['groups'] and hot['worst_regret_pct']<=10 else 'NOT_PROMOTED'
 summary['status']='PASS_EXACTNESS_AUDIT';summary['policy_sha256']=digest(a.policy)
 (p/'selector_summary.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('action',choices=['train','audit']);p.add_argument('--data',required=True);p.add_argument('--policy',required=True);a=p.parse_args();train(a) if a.action=='train' else audit(a)
