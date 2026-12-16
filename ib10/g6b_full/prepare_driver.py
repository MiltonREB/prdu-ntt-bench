#!/usr/bin/env python3
"""Create new driver sources from pinned M09b benchmark commit, without editing repo."""
import argparse,pathlib,subprocess,hashlib
p=argparse.ArgumentParser();p.add_argument('repo',type=pathlib.Path);p.add_argument('out',type=pathlib.Path);a=p.parse_args()
ref='fbbadc3d57fb318eaa7a6f39647ab58ffda184b2'
expected={'k11_paired.cpp':'c858b378cb226a14791a8b0784a41cae0dc980a8','m07_product.cpp':'909b5d757ab8e4f0b8b99848a3341d3a13332460','k8_sha256.hpp':'d8dab336a0fe7caacbb7c5b028899bece5481d31'}
files={}
for name,sha in expected.items():
    data=subprocess.check_output(['git','-C',str(a.repo),'show',ref+':ib10/'+name]);actual=hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest();assert actual==sha,(name,actual);files[name]=data
for label,salt in [('calibration',0x160601),('holdout',0x160602)]:
    d=a.out/label;d.mkdir(parents=True,exist_ok=False)
    s=files['k11_paired.cpp'].decode();start=s.index('  if (c == 0) {',s.index('static void case_operands'));end=s.index('\n}',start)
    s=s[:start]+f'  lcg_fill(a, mix_seed(n, c, 1) ^ {salt}ULL);\n  lcg_fill(b, mix_seed(n, c, 2) ^ {salt}ULL);'+s[end:]
    (d/'k11_paired.cpp').write_text(s)
    for name in ('m07_product.cpp','k8_sha256.hpp'):(d/name).write_bytes(files[name])
    subprocess.run(['g++','-std=c++17','-O2','-pthread',str(d/'m07_product.cpp'),'-ldl','-o',str(d/'g6_product')],check=True)
    print(label,d/'g6_product')
