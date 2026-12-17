"""G6f T4. Evaluate both policies independently vs the same full catalog. No promotion."""
from pathlib import Path
import sys,subprocess
here=Path(__file__).resolve().parent
def sub(s,x,y):
    assert s.count(x)==1,x
    return s.replace(x,y)
def extend(work):
    p=work/'g6d_native.py'
    s=p.read_text()
    s=sub(s,"    scenarios=sorted({k[:2] for k in m})","""    for v in ('13','15','v13','v15'):
        m.extend((n,c,4,'prdu_auto_fused'+v,32) for n in (4096,16384) for c in CAPS)
    scenarios=sorted({k[:2] for k in m})""")
    s=sub(s,"k[3]!='prdu_auto_fused'","not k[3].startswith('prdu_auto_fused')")
    x="    dump(out/'predictions.json',policies)"
    s=sub(s,x,"""    for v in ('13','15','v13','v15'):
        policy={}
        for n,c in scenarios:
            label=f'{n}:{c}'
            incumbent=tuple(ref[label]['key'])
            k=(n,c,4,'prdu_auto_fused'+v,32)
            assert k in cg and k in eg
            ratios=[rates[k][i]/rates[incumbent][i] for i in range(4)]
            policy[label]=eg[k] if prefer_product(n,4,True,ratios) else ref[label]
        policies['tuned'+v]=policy
"""+x)
    p.write_text(s)
    p=work/'run_g6d.sh'
    anchor='sudo "$py" "$here/g6d_native.py"'
    p.write_text(sub(p.read_text(),anchor,'bash "$repo/ib10/vecbuild.sh" "$build" "$repo"\n'+anchor))
if __name__=='__main__':
    s=(here/'g6f_safe.py').read_text()
    for x,y in [('0xa6e84d198b723015','0x5169ebc4f1d3a29b'),('381501','651505'),('381601','651605'),('381701','651705')]:
        s=sub(s,x,y)
    import os,hashlib
    tag=os.environ['V16_TAG']
    val=int(hashlib.sha256(('V16/'+tag).encode()).hexdigest()[:16],16)
    s=sub(s,'0x5169ebc4f1d3a29b',hex(val))
    for i,k in enumerate(('651505','651605','651705')):
        s=sub(s,k,str((val>>32)*10+i))
    s=sub(s,'    target.write_text(src)',"""    src=src.replace("subprocess.run(['bash',str(work/", "from vecstudy import extend; extend(work)\\nsubprocess.run(['bash',str(work/")
    target.write_text(src)""")
    script=here/'run_vec.py'
    script.write_text(s)
    subprocess.run([sys.executable,str(script),*sys.argv[1:]],check=True)
