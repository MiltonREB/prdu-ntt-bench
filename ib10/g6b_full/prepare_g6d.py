#!/usr/bin/env python3
"""Independent fresh references and benchmark-only driver; frozen engine unchanged."""
import argparse, hashlib, json, pathlib, subprocess
import numpy as np
import generate as ref
p=argparse.ArgumentParser();p.add_argument('repo',type=pathlib.Path);p.add_argument('out',type=pathlib.Path);a=p.parse_args()
a.out.mkdir(parents=True,exist_ok=False)
sizes=(4096,16384,131072,262144,1048576)
for n in sizes:
    if n not in ref.ROOTS:ref.ROOTS[n]=pow(3,(ref.P-1)//(2*n),ref.P)
    assert pow(ref.ROOTS[n],n,ref.P)==ref.P-1
salts={'calibration':0x161601,'holdout':0x161602}
for (n,c),expect in ref.HIST.items():assert list(ref.results(n,c).values())==expect
n=16;psi=pow(3,(ref.P-1)//(2*n),ref.P)
x,y=ref.operands(n,2,salts['holdout']);direct=[0]*n
for i,u in enumerate(x):
    for j,v in enumerate(y):direct[(i+j)%n]=(direct[(i+j)%n]+int(u)*int(v)*(1 if i+j<n else -1))%ref.P
assert np.array_equal(ref.transform(ref.transform(x,psi)*ref.transform(y,psi)%ref.P,psi,True),direct)
commit='fbbadc3d57fb318eaa7a6f39647ab58ffda184b2'
expected={'k11_paired.cpp':'c858b378cb226a14791a8b0784a41cae0dc980a8','m07_product.cpp':'909b5d757ab8e4f0b8b99848a3341d3a13332460','k8_sha256.hpp':'d8dab336a0fe7caacbb7c5b028899bece5481d31'}
files={}
for name,sha in expected.items():
    data=subprocess.check_output(['git','-C',str(a.repo),'show',commit+':ib10/'+name])
    assert hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest()==sha
    files[name]=data
hashes={}
for phase,salt in salts.items():
    rows=[]
    for n in sizes:
        for c in range(3):
            for op,h in ref.results(n,c,salt).items():rows.append(f'{n} {op} {c} {h}')
    q=a.out/f'{phase}_oracle.txt';q.write_text('\n'.join(rows)+'\n')
    hashes[phase]=[r.split()[-1] for r in rows]
    d=a.out/phase;d.mkdir()
    src=files['k11_paired.cpp'].decode()
    anchor='  if (n == 4096) return 730033ULL;'
    assert src.count(anchor)==1
    src=src.replace(anchor,anchor+'\n'+ '\n'.join(f'  if (n == {n}) return {ref.ROOTS[n]}ULL;' for n in (16384,262144)))
    start=src.index('  if (c == 0) {',src.index('static void case_operands'));end=src.index('\n}',start)
    src=src[:start]+f'  lcg_fill(a, mix_seed(n, c, 1) ^ {salt}ULL);\n  lcg_fill(b, mix_seed(n, c, 2) ^ {salt}ULL);'+src[end:]
    (d/'k11_paired.cpp').write_text(src)
    for name in ('m07_product.cpp','k8_sha256.hpp'):(d/name).write_bytes(files[name])
    subprocess.run(['g++','-std=c++17','-O2','-pthread',str(d/'m07_product.cpp'),'-ldl','-o',str(d/'g6_product')],check=True)
assert set(hashes['calibration']).isdisjoint(hashes['holdout'])
report=dict(status='PASS_REFERENCE_PREPARATION',sizes=sizes,roots=ref.ROOTS,salts=salts,historical_hashes=12,direct_convolution='PASS',new_hashes={k:len(v) for k,v in hashes.items()},sha256={str(q.relative_to(a.out)):hashlib.sha256(q.read_bytes()).hexdigest() for q in a.out.rglob('*') if q.is_file()})
(a.out/'reference_manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
