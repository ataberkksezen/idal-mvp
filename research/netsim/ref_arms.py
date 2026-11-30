"""Cost-only reference arms on v6final (PREREGISTRATION_V6 sec. 8): re-price each cdn_only run with
pricing.reference_costs and set it beside IDAL and the strongest conventional arm on the same workload.
Service is cdn_only's (the bytes do not change), so these are cost references, not equivalence tests.
    python -m research.netsim.ref_arms SELECTED.json FINAL.jsonl [...]
"""
import json, sys
from collections import defaultdict
from . import pricing as PR
from .world import make_world
from .grid import NO_BENEFIT

def main(sel_path, paths):
    s = json.load(open(sel_path))['selection']; idal, strong = s['idal'], s['strongest_spec']
    raw = {}
    for p in paths:
        for line in open(p):
            d = json.loads(line)
            if d['split'] != 'v6final' or d['family'] in NO_BENEFIT: continue
            if d['spec'] in ('cdn_only', idal, strong): raw[(d['spec'], d['family'], d['index'], d['n_users'])] = d
    tot = defaultdict(lambda: defaultdict(float)); n = defaultdict(int)
    for (sp, f, i, u), d in sorted(raw.items()):
        if sp != 'cdn_only' or (idal, f, i, u) not in raw or (strong, f, i, u) not in raw: continue
        w = make_world('v6final', f, i, u, hours=d['hours'])
        g = 'model_sites (100 users)' if f == 'model_sites' else f'{u} users, primary families'
        for k, v in PR.reference_costs(d, w).items(): tot[g][k] += v
        tot[g]['cdn_only'] += d['cost_total']; tot[g]['idal'] += raw[(idal, f, i, u)]['cost_total']
        tot[g]['strongest'] += raw[(strong, f, i, u)]['cost_total']; n[g] += 1
    print('| workloads | n | cdn_only | budget volume CDN | zero egress (R2-style) | public hosting | strongest conventional | IDAL |')
    print('|---|---|---|---|---|---|---|---|')
    for g, t in tot.items():
        print(f"| {g} | {n[g]} | ${t['cdn_only']:.2f} | ${t['ref_budget_volume']:.2f} | ${t['ref_zero_egress']:.2f} | "
              f"${t['ref_public_hosting']:.2f} | ${t['strongest']:.2f} | ${t['idal']:.2f} |")

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2:])
