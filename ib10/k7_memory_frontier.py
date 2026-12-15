"""K7: same-host replicated memory frontier; post-measurement eligibility only."""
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

SEED = 17122000000
REPS = 2
PROCESS_REPS = 3
SIZES = {4096: 120, 131072: 30, 1048576: 12}
THREADS = (1, 2, 4)
CASES = (0, 1, 2, 3)
BUDGETS = (256, 320, 384, 512, 768, 1024)
MEMORY_BUDGET_KIB = 512 * 1024
SHARED_ARMS = ('k5_shared', 'k5_shared_radix2', 'k7_shared_radix2', 'hexl_shared')


def arms(n):
    base = ('root_io', 'k5_shared', 'k5_shared_radix2', 'k7_shared_radix2', 'hexl', 'hexl_shared',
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
    def call(v, inv):
        rc = lib.d_run(handle, v.ctypes.data, inv)
        if rc != 0:
            raise RuntimeError(f'native return code {rc}')
    call(a, 0)
    call(b, 0)
    np.multiply(a, b, out=a)
    np.remainder(a, P, out=a)
    call(a, 1)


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
    for case in CASES:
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
    barrier = threading.Barrier(threads, timeout=120)
    starts = [0] * threads
    ends = [0] * threads
    hashes = [[] for _ in range(threads)]
    rows = [[] for _ in range(threads)]
    walls = [0] * threads
    errors = []

    def work(k):
        try:
            h = handles[0] if shared else handles[k]
            a = aligned(temps[0][0])
            b = aligned(temps[0][1])
            product(lib, h, a, b)
            assert sha(a) == oracle['0']
            a[:] = temps[0][0]; b[:] = temps[0][1]
            barrier.wait()
            start = time.perf_counter_ns(); starts[k] = start
            local = []
            for rep in range(REPS):
                for i in range(SIZES[n]):
                    case = (i + rep + k) % len(CASES)
                    ta, tb = temps[case]
                    a[:] = ta; b[:] = tb
                    t = time.perf_counter_ns()
                    product(lib, h, a, b)
                    run = time.perf_counter_ns() - t
                    out = sha(a)
                    if out != oracle[str(case)]:
                        raise AssertionError(f'mismatch {arm} n={n} t={threads} case={case}')
                    local.append(run)
                    hashes[k].append([case, out])
            ends[k] = time.perf_counter_ns()
            walls[k] = ends[k] - start
            rows[k] = local
        except BaseException as exc:
            errors.append(repr(exc))
            barrier.abort()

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
    assert len(all_runs) == calls
    steady_wall = max(ends) - min(starts)
    assert steady_wall > 0
    result = dict(
        arm=arm, n=n, threads=threads, shared=shared,
        calls=calls, exact=True,
        median_us=st.median(all_runs) / 1000.0,
        p95_us=sorted(all_runs)[int(0.95 * (len(all_runs) - 1))] / 1000.0,
        parallel_wall_ms=parallel_wall / 1e6,
        max_worker_ms=max(walls) / 1e6,
        throughput_calls_s=calls / (parallel_wall / 1e9),
        steady_verified_calls_s=calls / (steady_wall / 1e9),
        mean_worker_compute_us=sum(all_runs)/calls/1000,
        case_hashes=hashes,
        native_return_checks=3*calls,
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
        for case in CASES:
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
    manifest_libs = {arm: __import__('hashlib').sha256((libs / ('libd_' + ('hexl' if arm=='hexl_shared' else arm) + '.so')).read_bytes()).hexdigest() for arm in arms(4096)}
    dump(out/'libraries.json',manifest_libs)
    with (out/'raw.jsonl').open('w') as log:
        for n in SIZES:
            for t in THREADS:
                if t > len(os.sched_getaffinity(0)): continue
                for replica in range(PROCESS_REPS):
                    order = list(arms(n))
                    random.Random(SEED + n + t + 100*replica).shuffle(order)
                    group = []
                    for arm in order:
                        cmd=[sys.executable,__file__,'worker',str(libs),str(spec_path),str(n),str(t),arm]
                        z=subprocess.run(cmd,capture_output=True,text=True,timeout=600)
                        if z.returncode:
                            raise RuntimeError(f'worker failed {arm} n={n} t={t}: {z.stderr[-4000:]}')
                        row=json.loads(z.stdout.strip().splitlines()[-1])
                        row['replica']=replica
                        assert row['exact'] and row['calls']==t*REPS*SIZES[n]
                        group.append(row)
                        log.write(json.dumps(row)+'\n');log.flush()
                        print(f"PASS n={n} t={t} rep={replica} {arm}: {row['steady_verified_calls_s']:.2f}/s, RSS={row['peak_rss_kib']} KiB",flush=True)
                    assert all(x['case_hashes']==group[0]['case_hashes'] for x in group)
                    all_rows.extend(group)
    groups=[]
    frontier=[]
    for n in SIZES:
        for t in THREADS:
            if t>len(os.sched_getaffinity(0)):continue
            selected=[]
            for arm in arms(n):
                rr=[x for x in all_rows if (x['n'],x['threads'],x['arm'])==(n,t,arm)]
                assert len(rr)==PROCESS_REPS
                g=dict(n=n,threads=t,arm=arm,replicas=len(rr),median_verified_calls_s=st.median(x['steady_verified_calls_s'] for x in rr),median_compute_us=st.median(x['median_us'] for x in rr),max_rss_kib=max(x['peak_rss_kib'] for x in rr),replica_calls_s=[x['steady_verified_calls_s'] for x in rr])
                groups.append(g);selected.append(g)
            for b in BUDGETS:
                eligible=[g for g in selected if g['max_rss_kib']<=b*1024]
                eligible.sort(key=lambda g:g['median_verified_calls_s'],reverse=True)
                frontier.append(dict(n=n,threads=t,budget_mib=b,winner=eligible[0]['arm'] if eligible else None,eligible=eligible))
    summary=dict(status='PASS_EXACTNESS',calls=sum(x['calls'] for x in all_rows),positions=sum(x['n']*x['calls'] for x in all_rows),processes=len(all_rows),native_return_checks=sum(x['native_return_checks'] for x in all_rows),groups=groups,frontier=frontier,scope='same host; K5 and K6 shared and independent controls; four cases including two pseudorandom; independent processes; budgets applied after measurement to maximum RSS across three replicas; no enforced hard memory cap; steady verified throughput includes input copies and hashes; per-product compute latency excludes them')
    dump(out / 'summary.json', summary)
    print(json.dumps(dict(status=summary["status"],calls=summary["calls"],positions=summary["positions"],processes=summary["processes"],groups=summary["groups"]), indent=2), flush=True)


if __name__ == '__main__':
    os.environ.setdefault('OMP_NUM_THREADS', '1')
    if sys.argv[1] == 'worker':
        print(json.dumps(worker(Path(sys.argv[2]), sys.argv[3], int(sys.argv[4]),
                                int(sys.argv[5]), sys.argv[6])))
    else:
        campaign(Path(sys.argv[2]), Path(sys.argv[3]))
