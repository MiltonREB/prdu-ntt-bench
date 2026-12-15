"""K9: redundant modular-reduction ablation in the boundary export.

`export_spectrum` currently canonicalises every output word four times:
    x = canon(canon(canon(canon(x))));
K9_EXPORT_MODE=1 keeps one canon; K9_EXPORT_MODE=2 removes the export canon.
The sample exactness check (frozen SHA-256 oracle) decides whether the reduced
form is valid; no semantic change is promoted unless it passes.
"""
from pathlib import Path
import sys

src = Path(sys.argv[1])
out = Path(sys.argv[2])
s = src.read_text()

old_macro = '#ifndef K7_THRESHOLD\n#define K7_THRESHOLD 0\n#endif'
if old_macro in s:
    s = s.replace(old_macro, old_macro + '\n#ifndef K9_EXPORT_MODE\n#define K9_EXPORT_MODE 0\n#endif', 1)
else:
    old_macro = '#ifndef K5_SHARED\n#define K5_SHARED 0\n#endif'
    got = s.count(old_macro)
    if got != 1:
        raise RuntimeError(f'macro anchor count {got}')
    s = s.replace(old_macro, old_macro + '\n#ifndef K9_EXPORT_MODE\n#define K9_EXPORT_MODE 0\n#endif', 1)

old = 'auto x=load8(buf.data()+j);x=canon(canon(canon(canon(x))));output8(a+j,x);'
got = s.count(old)
if got != 1:
    raise RuntimeError(f'export canon anchor count {got}')
new = ('auto x=load8(buf.data()+j);\n'
       '#if K9_EXPORT_MODE == 1\n'
       ' x=canon(x);\n'
       '#elif K9_EXPORT_MODE == 2\n'
       ' /* no export canonicalisation */\n'
       '#else\n'
       ' x=canon(canon(canon(canon(x))));\n'
       '#endif\n'
       ' output8(a+j,x);')
s = s.replace(old, new)

out.write_text(s)
print(f'k9_patch: wrote {out} ({len(s)} bytes)')
