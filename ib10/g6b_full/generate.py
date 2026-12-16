#!/usr/bin/env python3
"""Independent scalar/vectorized reference, not a PRDU benchmark or G6 certification."""
import hashlib, json, pathlib, time
import numpy as np
P=998244353
MASK=(1<<64)-1
ROOTS={4096:730033,131072:2192,1048576:421}
BASE=0x9E3779B97F4A7C15
SALTS={'calibration':0x160601,'holdout':0x160602}

def operands(n,c,salt=None):
    def dense(w):
        st=(BASE ^ ((n*0xBF58476D1CE4E5B9)&MASK) ^ ((c*0x94D049BB133111EB)&MASK) ^ ((w*0xD6E8FEB86659FD93)&MASK) ^ (salt or 0))&MASK
        a=np.empty(n,dtype=np.int64)
        for j in range(n):
            st=(st*6364136223846793005+1442695040888963407)&MASK
            a[j]=st%P
        return a
    if salt is None and c==0:
        a=np.zeros(n,dtype=np.int64); b=a.copy();a[-1]=P-1;b[-1]=1;return a,b
    if salt is None and c==1:return np.full(n,P-1,dtype=np.int64),np.full(n,P-2,dtype=np.int64)
    return dense(1),dense(2)

def powers(root,n):
    a=np.empty(n,dtype=np.int64);v=1
    for j in range(n):a[j]=v;v=v*root%P
    return a

def bitrev(n):
    ix=np.arange(n,dtype=np.int64);rev=np.zeros(n,dtype=np.int64)
    for _ in range(n.bit_length()-1):rev=(rev<<1)|(ix&1);ix>>=1
    return rev

def cyclic(a,root,inverse=False):
    n=len(a);root=pow(root,-1,P) if inverse else root
    x=a[bitrev(n)].copy();w=powers(root,n//2)
    h=1
    while h<n:
        y=x.reshape(-1,2*h);u=y[:,:h].copy();v=(y[:,h:]*w[::n//(2*h)])%P
        y[:,:h]=(u+v)%P;y[:,h:]=(u-v)%P;h*=2
    return (x*pow(n,-1,P))%P if inverse else x

def transform(a,psi,inverse=False):
    n=len(a);root=psi*psi%P
    if inverse:return cyclic(a,root,True)*powers(pow(psi,-1,P),n)%P
    return cyclic(a*powers(psi,n)%P,root)

def sha(a):return hashlib.sha256(a.astype('<u8',copy=False).tobytes()).hexdigest()
def results(n,c,salt=None):
    a,b=operands(n,c,salt);psi=ROOTS[n];f=transform(a,psi);inv=transform(a[bitrev(n)],psi,True);prod=transform(f*transform(b,psi)%P,psi,True)
    assert np.array_equal(transform(f,psi,True),a)
    return {k:sha(v) for k,v in [('forward',f[bitrev(n)]),('inverse',inv),('product',prod)]}

# Historical digests fetched from repository; verify orientation and encoding.
HIST={
(4096,0):['2a31133f804c9945422e675d8e93e35ca3c551cb5f185a753b5b698e76fabca8','6eb830abef9fcd974ee2662fac08c7ac3230c6efe95122511d1c9b71dc1fe84a','093e4a32cdf1205a5aa3e2c22cad69544572ff76320b6a2bd426607c211b352d'],
(4096,1):['d2ead43974fcb30ab0fd8f774e12d885f616175e37a6b19c0c302f023130f681','867d952bdc5474b808719665c4c54f4cc9aafe6a9603d29866142804f9e8ede7','d171079f32d2654135536742e3f260613ea0120c6d753ac6e31552d52075f3c9'],
(4096,2):['c3f381ae080ed8f1e67c2c840e91e4caffe340ae6262f75c0f12a14fa0d88d1e','96606cad4fb48c0b22bc64ad80928cc6a56b0b05ee482a6e2f361eedbce38409','03cd65dea7e3b058d1fd57968fea95d1e1b8513e83c182a3acc2853d68132f46'],
(131072,0):['f729c5fd1c596c2fea528f468203649b1522eeb721fcb855f39d66150ec52153','28af8cf22c72320cbda6fd43cd91faf1b59bb94a73a2d696965da2b0ee93a297','f1728c035d1746dd7c7f82c38ece616ba13443ac2214611011eccc33dc23abf8'],
}
# Use only unambiguous copied historical cases here; full historical file can be passed separately.
if __name__=='__main__':
    out=pathlib.Path(__file__).parent; t=time.monotonic();checks=0
    for (n,c),expect in HIST.items():
        actual=list(results(n,c).values());assert actual==expect,(n,c,actual,expect);checks+=3
    # Small direct convolution independent of transform.
    n=16;psi=pow(3,(P-1)//(2*n),P);a,b=operands(n,2,0x160602);naive=[0]*n
    for i,x in enumerate(a):
        for j,y in enumerate(b):naive[(i+j)%n]=(naive[(i+j)%n]+int(x)*int(y)*(1 if i+j<n else -1))%P
    assert np.array_equal(transform(transform(a,psi)*transform(b,psi)%P,psi,True),naive)
    report={'historical_hashes_pass':checks,'direct_convolution_n16':'PASS','new_hashes':{},'scope':'reference preparation only; no native motor performance or G6 pass'}
    for label,salt in SALTS.items():
        rows=[]
        for n in ROOTS:
            for c in range(3):
                for op,digest in results(n,c,salt).items():rows.append(f'{n} {op} {c} {digest}')
        (out/f'{label}_oracle.txt').write_text('\n'.join(rows)+'\n');report['new_hashes'][label]=len(rows)
    assert set(x.split()[-1] for x in (out/'calibration_oracle.txt').read_text().splitlines()).isdisjoint(x.split()[-1] for x in (out/'holdout_oracle.txt').read_text().splitlines())
    report['wall_s']=time.monotonic()-t;(out/'summary.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
