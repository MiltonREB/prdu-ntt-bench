"""K6: international multi-thread comparison under an equal memory budget.

Product operations only, T=1 and T=4 workers, sizes 4096, 131072 and 1048576.
Arms: PRDU shared tables + separate workspaces (`k5_shared`,
`k5_shared_radix2`), PRDU per-worker `root_io`, Intel HEXL per-worker and
shared-object (`hexl_shared`), Microsoft SEAL, OpenFHE and IBM scalar
(per-worker objects; IBM only at n <= 131072, as in K1/K2).

The same declared memory budget (512 MiB peak RSS, measured from the worker
process) applies to every arm. Peak RSS includes the Python/NumPy baseline
shared by all arms in this run; `rss_start_kib` is recorded so the incremental
plan/workspace cost can be read as `peak_rss_kib - rss_start_kib`.
"""
import ctypes as C
import json
import os
import random
import resource
import statistics as st
import subprocess
import sys
import threading
import time
from pathlib import Path

import numpy as np

from bench import P, reference, root, sha
from k1_international_shared import aligned

SEED = 16112000000
REPS = 3
SIZES = {4096: 120, 131072: 24, 1048576: 8}
THREADS = (1, 4)
MEMORY_BUDGET_KIB = 512 * 1024
SHARED_ARMS = ('k5_shared', 'k5_shared_radix2', 'hexl_shared')


def arms(n):
    base = ('root_io', 'k5_shared', 'k5_shared_radix2', 'hexl', 'hexl_shared',
            'seal', 'openfhe')
    return base + (('ibm_scalar',) if n <= 131072 else ())


def dump(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + '\n')


def case_operands(n, case):
    rng = np.random.default_rng(np.random.SeedSequence([SEED, n, case]))
    a = rng.integers(0, P, n, dtype=np.uint64)
    b = rng.integers(0, P, n, dtype=np.uint64)
    if case == 0:
        a.fill(0); a[-1] = P - 1
        b.fill(0); b[-1] = 1
    elif case == 1:
        a.fill(P - 1); b.fill(P - 2)
    return a, b


def product(lib, handle, a, b):
    lib.d_run(handle, a.ctypes.data, 0)
    lib.d_run(handle, b.ctypes.data, 0)
    np.multiply(a, b, out=a)
    np.remainder(a, P, out=a)
    lib.d_run(handle, a.ctypes.data, 1)


def load_lib(libs, arm):
    lib_name = {'hexl_shared': 'hexl'}.get(arm, arm)
    lib = C.CDLL(str(libs / ('libd_' + lib_name + '.so')))
    lib.d_create.argtypes = [C.c_uint64] * 3
    lib.d_create.restype = C.c_void_p
    lib.d_run.argtypes = [C.c_void_p, C.c_void_p, C.c_int]
    lib.d_run.restype = C.c_int
    lib.d_destroy.argtypes = [C.c_void_p]
    lib.d_destroy.restype = None
    return lib


def worker(libs, spec_path, n, threads, arm):
    spec = json.loads(Path(spec_path).read_text())[str(n)]
    r = spec['root']
    oracle = spec['oracle']
    rss_start = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    lib = load_lib(libs, arm)
    temps = []
    for case in (0, 1):
        a, b = case_operands(n, case)
        temps.append((aligned(a), aligned(b)))
    shared = arm in SHARED_ARMS
    t0 = time.perf_counter_ns()
    if shared:
        handles = [lib.d_create(n, P, r)]
    else:
        handles = [lib.d_create(n, P, r) for _ in range(threads)]
    create_ns = time.perf_counter_ns() - t0
    if any(h is None for h in handles):
        raise RuntimeError(f'create failed {arm} n={n}')
    if shared:
        wa, wb = aligned(temps[0][0]), aligned(temps[0][1])
        product(lib, handles[0], wa, wb)
    barrier = threading.Barrier(threads)
    rows = [[] for _ in range(threads)]
    walls = [0] * threads
    errors = []

    def work(k):
        try:
            h = handles[0] if shared else handles[k]
            a = aligned(temps[0][0])
            b = aligned(temps[0][1])
            product(lib, h, a, b)
            a[:] = temps[0][0]; b[:] = temps[0][1]
            barrier.wait()
            start = time.perf_counter_ns()
            local = []
            for rep in range(REPS):
                for i in range(SIZES[n]):
                    case = (i + rep + k) % 2
                    ta, tb = temps[case]
                    a[:] = ta; b[:] = tb
                    t = time.perf_counter_ns()
                    product(lib, h, a, b)
                    run = time.perf_counter_ns() - t
                    out = sha(a)
                    if out != oracle[str(case)]:
                        raise AssertionError(f'mismatch {arm} n={n} t={threads} case={case}')
                    local.append(run)
            walls[k] = time.perf_counter_ns() - start
            rows[k] = local
        except BaseException as exc:
            errors.append(repr(exc))

    wall_start = time.perf_counter_ns()
    ts = [threading.Thread(target=work, args=(k,)) for k in range(threads)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    parallel_wall = time.perf_counter_ns() - wall_start
    if errors:
        raise RuntimeError('; '.join(errors))
    peak_rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    bridge_bytes = 0
    try:
        lib.d_bridge_bytes.argtypes = [C.c_void_p]
        lib.d_bridge_bytes.restype = C.c_uint64
        bridge_bytes = sum(int(lib.d_bridge_bytes(h)) for h in handles)
    except AttributeError:
        pass
    calls = threads * REPS * SIZES[n]
    all_runs = [x for r in rows for x in r]
    result = dict(
        arm=arm, n=n, threads=threads, shared=shared,
        calls=calls, exact=True,
        median_us=st.median(all_runs) / 1000.0,
        p95_us=sorted(all_runs)[int(0.95 * (len(all_runs) - 1))] / 1000.0,
        parallel_wall_ms=parallel_wall / 1e6,
        max_worker_ms=max(walls) / 1e6,
        throughput_calls_s=calls / (parallel_wall / 1e9),
        create_ms=create_ns / 1e6,
        rss_start_kib=rss_start,
        peak_rss_kib=peak_rss,
        plan_rss_delta_kib=peak_rss - rss_start,
        memory_budget_kib=MEMORY_BUDGET_KIB,
        within_budget=bool(peak_rss <= MEMORY_BUDGET_KIB),
        bridge_bytes=bridge_bytes,
        per_worker_median_us=[st.median(r) / 1000.0 for r in rows],
    )
    for h in handles:
        lib.d_destroy(h)
    return result


def campaign(libs, out):
    out.mkdir(parents=True, exist_ok=False)
    spec = {}
    for n in SIZES:
        r = root(n)
        oracle = {}
        for case in (0, 1):
            a, b = case_operands(n, case)
            oracle[str(case)] = reference(a, b, r, 'product')
        spec[str(n)] = dict(root=r, oracle=oracle)
    spec_path = out / 'spec.json'
    dump(spec_path, spec)
    dump(out / 'manifest.json', dict(
        seed=SEED, reps=REPS, sizes=SIZES, threads=THREADS,
        memory_budget_kib=MEMORY_BUDGET_KIB,
        arms={str(n): list(arms(n)) for n in SIZES},
        host=os.uname().nodename,
        mode='international multi-thread under equal peak-RSS budget (product only)',
    ))
    all_rows = []
    for n in SIZES:
        for t in THREADS:
            order = list(arms(n))
            random.Random(SEED + n + t).shuffle(order)
            for arm in order:
                cmd = [sys.executable, __file__, 'worker', str(libs), str(spec_path),
                       str(n), str(t), arm]
                z = subprocess.run(cmd, capture_output=True, text=True)
                if z.returncode:
                    raise RuntimeError(f'worker failed {arm} n={n} t={t}: {z.stderr[-800:]}')
                row = json.loads(z.stdout.strip().splitlines()[-1])
                all_rows.append(row)
                print(f"PASS n={n} t={t} {arm}: {row['median_us']:.2f} us/call, "
                      f"wall={row['parallel_wall_ms']:.2f} ms, rss={row['peak_rss_kib']} KiB, "
                      f"budget={'OK' if row['within_budget'] else 'OVER'}", flush=True)
    summary = dict(
        status='PASS_EXACTNESS', seed=SEED, reps=REPS, sizes=SIZES,
        threads=THREADS, memory_budget_kib=MEMORY_BUDGET_KIB,
        arms={str(n): list(arms(n)) for n in SIZES},
        rows=all_rows,
        scope=('one host, product only, same operands per thread/case; exactness '
               'against frozen reference oracle on every timed call; PRDU shared '
               'arms share one handle and use per-thread workspaces; HEXL has '
               'per-worker and shared-object arms; SEAL/OpenFHE/IBM use one object '
               'per worker; same declared 512 MiB peak-RSS budget for every arm; '
               'peak RSS includes the common Python/NumPy baseline'),
    )
    dump(out / 'summary.json', summary)
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == '__main__':
    os.environ.setdefault('OMP_NUM_THREADS', '1')
    if sys.argv[1] == 'worker':
        print(json.dumps(worker(Path(sys.argv[2]), sys.argv[3], int(sys.argv[4]),
                                int(sys.argv[5]), sys.argv[6])))
    else:
        campaign(Path(sys.argv[2]), Path(sys.argv[3]))
