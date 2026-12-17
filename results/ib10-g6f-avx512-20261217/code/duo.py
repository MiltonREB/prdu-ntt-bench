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
    s=sub(s,"    scenarios=sorted({k[:2] for k in m})","""    for v in ('13','15'):
        m.extend((n,c,4,'prdu_auto_fused'+v,32) for n in (4096,16384) for c in CAPS)
    scenarios=sorted({k[:2] for k in m})""")
    s=sub(s,"k[3]!='prdu_auto_fused'","not k[3].startswith('prdu_auto_fused')")
    x="    dump(out/'predictions.json',policies)"
    s=sub(s,x,"""    for v in ('13','15'):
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
    p.write_text(sub(p.read_text(),anchor,'bash "$repo/ib10/tuned.sh" "$build" "$repo"\n'+anchor))
if __name__=='__main__':
    s=(here/'g6f_safe.py').read_text()
    for x,y in [('0xa6e84d198b723015','0x3b7c6a7db1179d83'),('381501','651505'),('381601','651605'),('381701','651705')]:
        s=sub(s,x,y)
    s=sub(s,'    target.write_text(src)',"""    src=src.replace("subprocess.run(['bash',str(work/", "from duo import extend; extend(work)\\nsubprocess.run(['bash',str(work/")
    target.write_text(src)""")
    script=here/'run_duo.py'
    script.write_text(s)
    subprocess.run([sys.executable,str(script),*sys.argv[1:]],check=True)
