"""K5: separate per-execution workspace from shared plan tables.

Applies to the pinned rooted bridge (and to the K4-patched copy). The data
members of Bridge (plan, inverse_plan, twist/untwist tables, perm) stay
read-only during d_run; the mutable buffer is either z.buf (default) or a
thread-local buffer when compiled with -DK5_SHARED=1. That lets one plan handle
be shared by concurrent workers, each with its own workspace.
"""
from pathlib import Path
import sys

src = Path(sys.argv[1])
out = Path(sys.argv[2])
s = src.read_text()


def rep(old, new, n=1):
    global s
    got = s.count(old)
    if got != n:
        raise RuntimeError(f'expected {n} occurrence(s) of {old!r}, found {got}')
    s = s.replace(old, new)


rep('#ifndef IB_VARIANT\n#define IB_VARIANT 0\n#endif',
    '#ifndef IB_VARIANT\n#define IB_VARIANT 0\n#endif\n'
    '#ifndef K5_SHARED\n#define K5_SHARED 0\n#endif')

# The shared handle must not allocate its own internal workspace.
rep('if(buf.empty()){buf.resize(n);mapping();}',
    'if(buf.empty()){if constexpr(!K5_SHARED){buf.resize(n);mapping();}else{if(!identity){mapping();}}}')

# All buffer uses in the stage/boundary functions become an explicit argument.
s = s.replace('z.buf', 'buf')
rep('static bool forward_separate(Bridge& z,const uint64_t* a){',
    'static bool forward_separate(Bridge& z,std::vector<uint32_t>& buf,const uint64_t* a){')
rep('static void inverse_separate(Bridge& z,uint64_t* a){',
    'static void inverse_separate(Bridge& z,std::vector<uint32_t>& buf,uint64_t* a){')
rep('static bool import_spectrum(Bridge& z,const uint64_t* a){',
    'static bool import_spectrum(Bridge& z,std::vector<uint32_t>& buf,const uint64_t* a){')
rep('static void export_spectrum(Bridge& z,uint64_t* a){',
    'static void export_spectrum(Bridge& z,std::vector<uint32_t>& buf,uint64_t* a){')
rep('static bool forward_boundary(Bridge& z,const uint64_t* a){',
    'static bool forward_boundary(Bridge& z,std::vector<uint32_t>& buf,const uint64_t* a){')
rep('static void dif_rest(Bridge& z){',
    'static void dif_rest(Bridge& z,std::vector<uint32_t>& buf){')
rep('static void dit_prefix(Bridge& z){',
    'static void dit_prefix(Bridge& z,std::vector<uint32_t>& buf){')
rep('static void inverse_boundary(Bridge& z,uint64_t* a){',
    'static void inverse_boundary(Bridge& z,std::vector<uint32_t>& buf,uint64_t* a){')

# Call sites inside run().
rep('dif_rest(z)', 'dif_rest(z,buf)')
rep('dit_prefix(z)', 'dit_prefix(z,buf)')
rep('forward_boundary(z,a)', 'forward_boundary(z,buf,a)')
rep('forward_separate(z,a)', 'forward_separate(z,buf,a)')
rep('export_spectrum(z,a)', 'export_spectrum(z,buf,a)')
rep('import_spectrum(z,a)', 'import_spectrum(z,buf,a)')
rep('inverse_boundary(z,a)', 'inverse_boundary(z,buf,a)')
rep('inverse_separate(z,a)', 'inverse_separate(z,buf,a)')

# Select the workspace: thread-local for shared handles, z.buf otherwise.
rep(' auto n=z.n,p=z.p;',
    ' auto n=z.n,p=z.p;\n'
    '#if K5_SHARED\n'
    ' static thread_local std::vector<uint32_t> tls_buf;\n'
    ' tls_buf.resize(n);\n'
    ' auto& buf = tls_buf;\n'
    '#else\n'
    ' auto& buf = z.buf;\n'
    '#endif')

out.write_text(s)
print(f'k5_patch: wrote {out} ({len(s)} bytes)')
