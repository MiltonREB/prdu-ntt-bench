"""Single-runner comparison of qualified adapters, synthetic arithmetic only."""
import os
aff=sorted(os.sched_getaffinity(0))
os.sched_setaffinity(0,{aff[0]})
import argparse, hashlib, json, random, statistics, time, platform
from pathlib import Path
import numpy as np
from qualify import P, root, ref, direct_checks, sha, Native

def main():
 ap=argparse.ArgumentParser()
 ap.add_argument('--work',required=True)
 ap.add_argument('--out',required=True)
 args=ap.parse_args()
 work=Path(args.work).resolve();out=Path(args.out);out.mkdir(parents=True,exist_ok=True)
 arms={'prdu_f1':work/'F1/adapters/libd_prdu_f1.so','hexl':work/'HEXL/adapters/libd_hexl.so','seal':work/'SEAL/adapters/libd_seal.so','openfhe':work/'OpenFHE/adapters/libd_openfhe.so','ibm_scalar':work/'IBM/adapters/libd_ibm_scalar.so'}
 opt=work/'IBM/adapters/libd_ibm_ifma.so'
 if opt.is_file():arms['ibm_ifma']=opt
 for name,path in arms.items():
  q=path.parent.parent/(name+'-results')/'summary.json'
  assert json.loads(q.read_text())['status']=='PASS_HOMOLOGATION', name
 sizes=[256,1024,4096,16384,65536,131072]
 meta={'scope':'paired direct negacyclic NTT, fixed synthetic modulus','p':P,'sizes':sizes,'replicas':2,'timed_reps':5,'warmups':3,'affinity':list(os.sched_getaffinity(0)),'platform':platform.platform(),'numpy':np.__version__,'bench_commit':os.getenv('GITHUB_SHA'),'arms':{k:hashlib.sha256(v.read_bytes()).hexdigest() for k,v in arms.items()},'ifma_inverse':'not supported by adapter','timing':'ABI call including conversion; no plan creation or input copy; CPU process time; RSS not isolated'}
 (out/'environment.json').write_text(json.dumps(meta,indent=2)+'\n')
 rows=[]
 with (out/'raw.jsonl').open('w') as log:
  for n in sizes:
   r=root(n)
   for replica in range(2):
    engines={};plans={}
    try:
     for name,path in arms.items():
      t=time.perf_counter_ns();engines[name]=Native(path,n,r);plans[name]=time.perf_counter_ns()-t
     for inv in (False,True):
      names=[x for x in arms if not(inv and x=='ibm_ifma')]
      for rep in range(-3,5):
       seed=93000000+n*100+replica*10000+rep+int(inv)*100000000
       a=np.random.Generator(np.random.PCG64(seed)).integers(0,P,n,dtype=np.uint64)
       expected=ref(a,r,inv)
       checks=direct_checks(a,expected,r,inv) if rep==0 else 0
       order=list(names);random.Random(seed).shuffle(order)
       raw=np.empty(n*8+63,dtype=np.uint8);off=(-raw.ctypes.data)%64;b=raw[off:off+n*8].view(np.uint64)
       for name in order:
        b[:]=a
        c=time.process_time_ns();t=time.perf_counter_ns();engines[name].run(b,inv);wall=time.perf_counter_ns()-t;cpu=time.process_time_ns()-c
        exact=bool(np.array_equal(b,expected))
        row={'engine':name,'n':n,'direction':'inverse' if inv else 'forward','replica':replica,'rep':rep,'seed':seed,'wall_ns':wall,'cpu_ns':cpu,'setup_ns':plans[name],'root':r,'positions':n,'direct_checks':checks,'exact':exact,'input_sha256':sha(a),'output_sha256':sha(b),'oracle_sha256':sha(expected)}
        log.write(json.dumps(row)+'\n');log.flush();rows.append(row);print(json.dumps(row),flush=True)
        if not exact:raise ValueError('oracle mismatch '+str(row))
    finally:
     for e in engines.values():e.close()
 timed=[x for x in rows if x['rep']>=0]
 expected=len(sizes)*2*8*(2*len(arms)-int('ibm_ifma' in arms))
 assert len(rows)==expected and all(x['exact'] for x in rows)
 groups=[]
 for n in sizes:
  for d in ('forward','inverse'):
   base={(x['replica'],x['rep']):x for x in timed if x['engine']=='prdu_f1' and x['n']==n and x['direction']==d}
   for name in arms:
    rr=[x for x in timed if x['engine']==name and x['n']==n and x['direction']==d]
    if not rr:continue
    groups.append({'engine':name,'n':n,'direction':d,'median_wall_ns':statistics.median(x['wall_ns'] for x in rr),'median_cpu_ns':statistics.median(x['cpu_ns'] for x in rr),'median_paired_prdu_savings_percent':statistics.median(100*(1-base[(x['replica'],x['rep'])]['wall_ns']/x['wall_ns']) for x in rr),'prdu_wins':sum(base[(x['replica'],x['rep'])]['wall_ns']<x['wall_ns'] for x in rr),'pairs':len(rr)})
 summary={'status':'PASS_PAIRED','total_calls':len(rows),'timed_calls':len(timed),'positions':sum(x['positions'] for x in rows),'timed_positions':sum(x['positions'] for x in timed),'direct_formula_checks_unique_inputs':sum(x['direct_checks'] for x in rows if x['engine']=='prdu_f1'),'groups':groups}
 (out/'report.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary),flush=True)
if __name__=='__main__':main()
