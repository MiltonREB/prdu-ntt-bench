"""Prospective policy, frozen before fresh evaluation. Restricted to G6f T4."""
from pathlib import Path
import sys,subprocess

def prefer_product(n, workers, compatible, ratios):
    if not compatible or n not in (4096,16384) or workers!=4:
        return False
    from statistics import median
    from math import isfinite
    if len(ratios)!=4 or not all(isfinite(r) and r>0 for r in ratios):
        raise ValueError('four valid calibration pairs required')
    return not (sum(r<1 for r in ratios)>=3 and median(ratios)<=.98)

if __name__=='__main__':
    import inspect
    assert prefer_product(16384,4,True,[.95,.98,1.03,1.06])
    assert not prefer_product(4096,4,True,[.96,.97,.98,1.05])
    assert not prefer_product(4096,4,False,[])
    assert not prefer_product(4096,2,True,[])
    assert not prefer_product(131072,4,True,[])
    src=Path(__file__).with_name('g6f_product.py').read_text()
    for old,new in [('0x75ab42cd9e651329','0xa6e84d198b723015'),('191501','381501'),('191601','381601'),('191701','381701')]:
        assert src.count(old)==1
        src=src.replace(old,new)
    anchor="    dump(out/'predictions.json',policies)\"\"\")"
    assert src.count(anchor)==1
    source=inspect.getsource(prefer_product)
    src=src.replace(anchor,"""    policies['default32']={}
    for n,c in scenarios:
        label=f'{n}:{c}'
        k=(n,c,4,'prdu_auto_fused',32)
        incumbent=tuple(ref[label]['key'])
        compatible=k in cg and k in eg
        ratios=[rates[k][i]/rates[incumbent][i] for i in range(4)] if compatible else []
        policies['default32'][label]=eg[k] if prefer_product(n,4,compatible,ratios) else ref[label]
""" + anchor)
    src=src.replace('p.write_text(s)\nsubprocess.run', 'p.write_text('+repr(source)+'+s)\nsubprocess.run')
    import os
    os.environ["G7_DISPATCH_PATCH"]=str(Path(__file__).resolve().with_name("g7_fix_dispatch.py"))
    # Apply only after the frozen reference libraries have been compiled.
    build='build_arm prdu_auto_fused 0 0 0 0 "$w/fused.cpp"'
    assert src.count(build)==1
    cmd='mkdir -p "$w/deps"\ncp "$deps/n0921root.inc" "$w/deps/"\n(cd "$w"; python3 "$G7_DISPATCH_PATCH")\n'
    src=src.replace(build, cmd+build)
    target=Path(__file__).with_name('run_default32.py')
    target.write_text(src)
    subprocess.run([sys.executable,str(target),*sys.argv[1:]],check=True)
