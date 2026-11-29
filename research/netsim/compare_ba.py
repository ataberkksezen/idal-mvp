"""Per-world comparison of bottleneck-aware purchasing against baselines (diagnostic; seed 'test').
    python -m research.netsim.compare_ba FILE.jsonl"""
import json, sys
from collections import defaultdict
from .show import svc

ARMS = ('cdn_only', 'do_like', 'lpmpc_indep', 'lpmpc_ba', 'lpmpc_ba_perfect')
ds = defaultdict(dict)
for line in open(sys.argv[1]):
    d = json.loads(line); ds[(d['family'], d['index'])][d['spec']] = d
tot = defaultdict(lambda: defaultdict(float))
for (fam, i), arms in sorted(ds.items()):
    print(f'{fam} {i}')
    for a in ARMS:
        if a not in arms: continue
        d = arms[a]; s = svc(d)
        buy = sum(v for k, v in d['cost'].items() if k in ('cdn_premium', 'cdn_mid'))
        print(f"   {a:18s} ${d['cost_total']:7.2f} (premium+mid ${buy:6.2f})  met {d['n_met']:3d}/{d['n_files']}  "
              f"p95 urgent t/T {s['p95u']:5.2f}  stall {d['stall_s']:6.0f}s  cpu {d['job_cpu_s']:4.0f}s")
        t = tot[fam][a]
        for k, v in (('cost', d['cost_total']), ('met', d['n_met']), ('n', d['n_files']), ('stall', d['stall_s'])):
            tot[fam + '#' + a][k] += v
print('\npooled per family (ratio of sums):')
for fam in sorted({f for f, _ in ds}):
    ref = tot[fam + '#do_like']['cost'] or float('nan')
    for a in ARMS:
        t = tot[fam + '#' + a]
        if not t['n'] and not t['cost']: continue
        print(f"   {fam:16s} {a:18s} ${t['cost']:7.2f}  vs do_like {t['cost'] / ref - 1:+6.1%}  "
              f"reliability {t['met'] / max(t['n'], 1):6.1%}  stall {t['stall']:6.0f}s")
