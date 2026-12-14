"""Generate an isolated Plan derivative. Abort if pinned anchors change."""
from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text()
def replace_exact(old,new):
 global s
 if s.count(old)!=1:raise RuntimeError(f'expected one anchor {old!r}, found {s.count(old)}')
 s=s.replace(old,new)
replace_exact('explicit Plan(size_t size,int threads,bool inverse=false)',
              'explicit Plan(size_t size,int threads,bool inverse=false,uint32_t root_override=0)')
replace_exact('wlen=power(inverse?power(G,P-2):G,(P-1)/n)',
              'wlen=root_override?(inverse?power(root_override,P-2):root_override):power(inverse?power(G,P-2):G,(P-1)/n)')
p.with_name('n0921root.inc').write_text(s)
