"""Summarise oracle.jsonl: per instance and pooled per family, the cheapest possible schedule at each
arm's own reliability (headroom = 1 - oracle/arm), and joint vs static link sharing.
    python -m research.netsim.oracle_report research_results_v6/oracle/oracle.jsonl"""
import json, sys
from collections import defaultdict
ARMS = ('cdn_only', 'do_like', 'shared_fair', 'coop_cost', "lpmpc_indep{cdn_set='cheapest'}", 'lpmpc_ba', 'joint:hierarchical')
ds = [json.loads(l) for l in open(sys.argv[1])]
fam = defaultdict(lambda: defaultdict(lambda: [0., 0., 0]))
for d in sorted(ds, key=lambda d: (d['family'], d['index'])):
    if not d.get('arms'): continue
    bad = any(r.get('unfinished') for r in d['arms'].values()) or any((r.get('oracle') or {}).get('unfinished_mib') for r in d['arms'].values())
    print(f"{d['family']:22s}{d['index']} req {d['n_req']:3d} max_met {d.get('max_met')} slots {d.get('n_slots')}" + ('  [EXCLUDED: unfinished requests, not comparable]' if bad else ''))
    for a in ARMS:
        r = d['arms'].get(a); o = (r or {}).get('oracle', {})
        if not r or o.get('cost') is None: print(f'     {a:32s} oracle n/a ({o.get("status")})'); continue
        h = 1 - o['cost'] / r['cost'] if r['cost'] else float('nan')
        print(f"     {a:32s} met {int(r['met']):3d}/{r['n']}  sim ${r['cost']:.4f}  oracle ${o['cost']:.4f}  headroom {h*100:6.1f}%")
        if not bad: f = fam[d['family']][a]; f[0] += r['cost']; f[1] += o['cost']; f[2] += 1
    j, s = d.get('joint_ref', {}).get('cost'), d.get('static_ref', {}).get('cost')
    print(f"     joint@ref {j}  static@ref {s}" + (f"  static-joint {(1 - j / s) * 100:.1f}%" if j and s else '  (static infeasible at ref reliability)' if j and s is None else ''))
print('\npooled per family: headroom = 1 - sum(oracle)/sum(sim) at each arm\'s reliability')
for f, arms in sorted(fam.items()):
    print(f'  {f:22s} n={max(v[2] for v in arms.values())} ' + '  '.join(f'{a.split("{")[0][:12]}{"*" if "cheapest" in a else ""} {(1 - v[1] / v[0]) * 100:5.1f}%' for a, v in arms.items() if v[0]))
