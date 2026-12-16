"""K16: combine K14 compact boundary tables with K13b lazy inverse prefix.

Same native oracle and randomized fresh-process discipline as K15, focused on
the 2x2x2 (schedule x compact x lazy) PRDU matrix against pinned HEXL and
root_io controls. No external SEAL/OpenFHE/IBM in this experiment.
"""
import json, os, random, statistics as st, subprocess, sys
from pathlib import Path

p = Path(sys.argv[1])
flags = set((p / 'flags.txt').read_text().split())
auto = 512 if {'avx512f', 'avx512ifma'} <= flags else 2
threads = sorted(set([1, min(4, len(os.sched_getaffinity(0)))]))
sizes = (4096, 131072, 1048576)
reps = 3
inner = 3
rounds = 9 * inner

prdu_base = [
    ('prdu_auto_original_c0_k0', 32),
    ('prdu_auto_original_c1_k0', 32),
    ('prdu_auto_original_c2_k0', 32),
    ('prdu_auto_shifted_c0_k0', 32),
    ('prdu_auto_shifted_c2_k0', 32),
]
prdu_lazy = [
    ('prdu_auto_original_c0_k13_2', 32),
    ('prdu_auto_original_c1_k13_2', 32),
    ('prdu_auto_original_c2_k13_2', 32),
    ('prdu_auto_shifted_c0_k13_2', 32),
    ('prdu_auto_shifted_c1_k13_2', 32),
    ('prdu_auto_shifted_c2_k13_2', 32),
]
prdu = prdu_base + (prdu_lazy if auto == 512 else [])
external = [('hexl', 64), ('hexl_shared', 64), ('root_io', 64)]


def arms(n):
    return prdu + external


rows = []
for rep in range(reps):
    for n in sizes:
        for t in threads:
            order = arms(n)
            random.Random(610721 + rep * 19 + n + t + 16).shuffle(order)
            for a, b in order:
                r = subprocess.run(
                    [str(p / 'k15_native'), str(p / 'libs'), 'ib10/k8_oracle.txt', a, str(b), str(n), str(t), str(inner)],
                    capture_output=True, text=True, timeout=300, check=True)
                x = json.loads(r.stdout)
                x['rep'] = rep
                assert x['status'] == 'PASS_EXACTNESS'
                assert (x['arm'], x['bits'], x['n'], x['threads']) == (a, b, n, t)
                assert len(x['samples']) == t and all(len(v) == rounds and min(v) > 0 for v in x['samples'])
                if a.startswith('prdu_'):
                    assert x['isa'] == auto
                expected_hits = 6 * inner if a.endswith('_k13_2') else 0
                assert x['prefix_hits'] == [expected_hits] * t, (a, x['prefix_hits'], expected_hits)
                rows.append(x)
                with (p / 'results/raw.jsonl').open('a') as f:
                    f.write(json.dumps(x) + '\n')

groups = {}
for x in rows:
    groups.setdefault((x['arm'], x['bits'], x['n'], x['threads']), []).append(x)


def op(x, j):
    return st.median(max(v[i] for v in x['samples']) for start in range(j * 3, rounds, 9) for i in range(start, start + 3))


summary = []
for (a, b, n, t), rr in sorted(groups.items()):
    assert len(rr) == reps and [x['rep'] for x in rr] == list(range(reps))
    g = dict(arm=a, bits=b, n=n, threads=t, isa=rr[0]['isa'],
             rss_kib=max(x['peak_rss_kib'] for x in rr),
             rss_replicas_kib=[x['peak_rss_kib'] for x in rr],
             bridge_bytes=rr[0]['bridge_bytes'],
             verified_mixed_calls_s=st.median(rounds * t * 1e9 / x['verified_wall_ns'] for x in rr))
    for j, name in enumerate(('forward', 'inverse', 'product')):
        g[name + '_us'] = st.median(op(x, j) for x in rr) / 1000
        g[name + '_replicas_us'] = [op(x, j) / 1000 for x in rr]
        ref = groups['hexl_shared', 64, n, t]
        g[name + '_saving_vs_hexl_shared_pct'] = st.median(
            100 * (1 - op(x, j) / op(y, j)) for x, y in zip(rr, ref))
    summary.append(g)

rankings = []
for n in sizes:
    for t in threads:
        gg = [g for g in summary if g['n'] == n and g['threads'] == t]
        def short(g):
            return dict(arm=g['arm'], bits=g['bits'], product_us=g['product_us'],
                        rss_kib=g['rss_kib'], verified_mixed_calls_s=g['verified_mixed_calls_s'])
        pareto = [g for g in gg if not any(
            h['rss_kib'] <= g['rss_kib'] and h['product_us'] <= g['product_us'] and
            (h['rss_kib'] < g['rss_kib'] or h['product_us'] < g['product_us']) for h in gg)]
        rankings.append(dict(n=n, threads=t,
                             product_ranking=[short(g) for g in sorted(gg, key=lambda x: x['product_us'])],
                             observed_rss_product_pareto=[short(g) for g in sorted(pareto, key=lambda x: x['rss_kib'])]))

assert len(rows) == reps * len(threads) * sum(len(arms(n)) for n in sizes)
v = dict(
    status='PASS_EXACTNESS', auto_isa=auto, workers=threads, processes=len(rows),
    calls=sum(rounds * x['threads'] for x in rows),
    positions=sum(rounds * x['threads'] * x['n'] for x in rows),
    prefix_hits=sum(sum(x['prefix_hits']) for x in rows),
    scope='K16 combines K14 compact boundary tables (K14_MODE 0/1/2) with K13b lazy inverse prefix (K13_MODE 0/2) and K4 original/shifted DIT schedule on API32; pinned HEXL and root_io controls only (no SEAL/OpenFHE/IBM); three fixed operand cases; randomized independent processes; observed RSS not enforced caps; no general claim for other moduli or applications.',
    groups=summary, rankings=rankings)
(p / 'results/summary.json').write_text(json.dumps(v, indent=2) + '\n')
print(json.dumps(v, indent=2))
