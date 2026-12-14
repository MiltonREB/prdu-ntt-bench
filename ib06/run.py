import os,sys,json,time,resource,statistics,random,hashlib,subprocess,platform,math
from pathlib import Path
import numpy as np
def digest(x):return hashlib.sha256(x).hexdigest()
def cpu_total():
 r=resource.getrusage(resource.RUSAGE_SELF);c=resource.getrusage(resource.RUSAGE_CHILDREN)
 return r.ru_utime+r.ru_stime+c.ru_utime+c.ru_stime
def rss():return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
def worker():
 _,_,sdk,input_file,ref_file,threads,version=sys.argv
 sys.path.insert(0,sdk)
 from prdu_ntt.engine import UnifiedNTTEngine
 b=Path(input_file).read_bytes();expected=np.fromfile(ref_file,dtype='<u4')
 requested=int(threads);base_rss=rss()
 c=cpu_total();t=time.perf_counter_ns()
 eng=UnifiedNTTEngine(requested_threads=requested)
 assert eng._fast_correlate is not None,'native Python extension absent'
 create_ns=time.perf_counter_ns()-t
 t1=time.perf_counter_ns();y=eng.correlate(b);first_ns=time.perf_counter_ns()-t1
 start_cpu_ns=(cpu_total()-c)*1e9
 assert np.array_equal(y,expected),'first result mismatch'
 del y
 samples=[];hashes=[]
 for i in range(-3,5):
  c=time.process_time_ns();t=time.perf_counter_ns();y=eng.correlate(b);wall=time.perf_counter_ns()-t;cpu=time.process_time_ns()-c
  assert np.array_equal(y,expected),f'mismatch {i}'
  hashes.append(digest(y.astype('<u4',copy=False).tobytes()))
  del y
  if i>=0:samples.append({'wall_ns':wall,'cpu_ns':cpu})
 stats=eng.stats();peak=rss();eng.close()
 print(json.dumps({'version':version,'requested_threads':requested,'eligible_threads':stats['eligible_threads'],'create_ns':create_ns,'first_ns':first_ns,'startup_ns':create_ns+first_ns,'startup_cpu_ns':start_cpu_ns,'samples':samples,'base_rss_kib':base_rss,'peak_rss_kib':peak,'stats':stats,'exact':True,'checked':len(expected)*9,'output_hashes':hashes,'oracle_sha256':digest(expected.tobytes()),'input_sha256':digest(b)}))
if len(sys.argv)>1 and sys.argv[1]=='worker':
 worker();sys.exit()
sys.path.insert(0,str(Path('harness').resolve()))
from run import Oracle,balanced
def main():
 out=Path('results/ib06').resolve();out.mkdir(parents=True,exist_ok=True)
 sdk={'1.0.0':str(Path('source-v100/sdk/python').resolve()),'1.1.0':str(Path('source-v110/sdk/python').resolve())}
 oracle=Oracle('/tmp/ib06-source-v110/experimental/libn05.so')
 allowed=sorted(os.sched_getaffinity(0));threads=[x for x in (1,2,4) if x<=len(allowed)]
 lengths=[4096,100000,500000,4194304];seeds=list(range(480031,480036))
 meta={'versions':{'1.0.0':'8f480d3c0359d03f627bd6a8bfe62c288ff9207e','1.1.0':'7a76f3122c6fd054276ef4745d213a97186a0c6a'},'mode':'auto','lengths':lengths,'seeds':seeds,'requested_threads':threads,'allowed':allowed,'platform':platform.platform(),'numpy':np.__version__,'bench_sha':os.getenv('GITHUB_SHA'),'scope':'reconstructed SDK; process isolation; RSS includes Python, input and oracle output; setup first result excludes process launch/import; 3 warmups and 5 timed calls'}
 (out/'environment.json').write_text(json.dumps(meta,indent=2)+'\n')
 rows=[]
 with (out/'raw.jsonl').open('w') as log:
  for l in lengths:
   for seed in seeds:
    b=balanced(l,seed);p=out/'input.bin';q=out/'oracle.bin';p.write_bytes(b)
    expected=oracle.run(b).astype('<u4');assert len(expected)==2*l-1
    a=np.frombuffer(b,dtype=np.uint8).astype(np.int64)
    for d in sorted({1,2,l//3,l//2,l-1}):
     r=int(np.dot(a[d:],a[:-d]));assert expected[l-1+d]==l//2-int(a[:d].sum())-r;assert expected[l-1-d]==l//2-int(a[-d:].sum())-r
    q.write_bytes(expected.tobytes());expected_hash=digest(expected.tobytes());del a,expected
    for th in threads:
     order=list(sdk);random.Random(seed+l+th).shuffle(order)
     for v in order:
      env=os.environ.copy();env.update(OMP_NUM_THREADS=str(th),OMP_WAIT_POLICY='PASSIVE',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',LD_PRELOAD=subprocess.check_output(['g++','-print-file-name=libgomp.so.1'],text=True).strip())
      cmd=['taskset','-c',','.join(map(str,allowed[:th])),sys.executable,__file__,'worker',sdk[v],str(p),str(q),str(th),v]
      x=json.loads(subprocess.check_output(cmd,env=env,text=True,timeout=240).strip().splitlines()[-1]);x.update(length=l,seed=seed)
      assert x['input_sha256']==digest(b) and x['oracle_sha256']==expected_hash and x['exact'] and all(h==expected_hash for h in x['output_hashes'])
      rows.append(x);log.write(json.dumps(x)+'\n');log.flush();print(json.dumps(x),flush=True)
    p.unlink();q.unlink()
 assert len(rows)==len(lengths)*len(seeds)*len(threads)*2
 groups=[]
 for l in lengths:
  for th in threads:
   aa={x['seed']:x for x in rows if x['version']=='1.0.0' and x['length']==l and x['requested_threads']==th}
   bb={x['seed']:x for x in rows if x['version']=='1.1.0' and x['length']==l and x['requested_threads']==th}
   paired=[s for s in seeds if aa[s]['eligible_threads']==bb[s]['eligible_threads']]
   def hot(x,k):return statistics.median(y[k] for y in x['samples'])
   g={'length':l,'requested_threads':th,'matched_pairs':len(paired),'eligible_old':[aa[s]['eligible_threads'] for s in seeds],'eligible_new':[bb[s]['eligible_threads'] for s in seeds]}
   for key,fn in [('startup_ns',lambda x:x['startup_ns']),('hot_ns',lambda x:hot(x,'wall_ns')),('hot_cpu_ns',lambda x:hot(x,'cpu_ns')),('peak_rss_kib',lambda x:x['peak_rss_kib']),('table_bytes',lambda x:x['stats']['cached_table_bytes'])]:
    g[key]={'old_median':statistics.median(fn(aa[s]) for s in seeds),'new_median':statistics.median(fn(bb[s]) for s in seeds),'paired_saving_percent':statistics.median(100*(1-fn(bb[s])/fn(aa[s])) for s in paired if fn(aa[s])>0) if any(fn(aa[s])>0 for s in paired) else None}
   groups.append(g)
 report={**meta,'status':'PASS_EXACTNESS','sessions':len(rows),'calls':len(rows)*9,'timed_calls':len(rows)*5,'checked':sum(x['checked'] for x in rows),'groups':groups}
 (out/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report),flush=True)
if __name__=='__main__':main()
