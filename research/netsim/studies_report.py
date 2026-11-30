"""Phase 4/5/7 study summaries (dev, 100 users; ladder also on final). Prints markdown.
    python -m research.netsim.studies_report research_results_v6/studies
"""
import json, math, os, sys
from collections import defaultdict
from itertools import combinations
from . import stats as S
from .grid import TOGGLES, ablation_spec, LADDER, GATEWAY, CACHING, REF

LADDER_NAMES = ['A (LP-MPC, CDN only)', 'B (+ discovery: peers, edge)', 'C (+ local reuse: LAN, gateway cache)',
                'D (+ cooperative caching)', 'E (+ network-wide coordination)', 'G (+ gateway, mobile interface = all)']

def pct(v): return f'{v*100:+.1f}%' if v is not None and math.isfinite(v) else 'n/a'

def table(recs, specs, names, base):
    wl = S.workloads_of(recs)
    print('| arm | cost | saving vs base (95% CI) | reliability | p95 urgent (s) | worst-decile slowdown | external GB |\n|---|---|---|---|---|---|---|')
    for nm, sp in zip(names, specs):
        c = S.compare(recs, sp, base, wl)
        if c is None: print(f'| {nm} | not run | | | | | |'); continue
        m = c['abs']['arm']; ext = sum(recs[(sp, w)]['ext'] for w in wl if (sp, w) in recs) / 1024
        print(f"| {nm} | ${m['cost']:.2f} | {pct(c['cost'][0])} [{pct(c['cost'][1])}, {pct(c['cost'][2])}] | {m['reliability']*100:.2f}% | "
              f"{m['p95_urgent']:.0f} | {m['worst_decile_slowdown']:.2f} | {ext:.0f} |")
    print()

def shapley(recs, toggles=TOGGLES):
    """Shapley values of cost over `toggles`; toggles not listed stay off (e.g. B-E with the gateway off)."""
    wl = S.workloads_of(recs)
    cost = {}
    for k in range(len(toggles) + 1):
        for c in combinations(toggles, k):
            sp = ablation_spec(set(c))
            if all((sp, w) in recs for w in wl): cost[frozenset(c)] = sum(recs[(sp, w)]['cost'] for w in wl)
    if len(cost) < 2 ** len(toggles): print(f'Shapley: only {len(cost)} of {2 ** len(toggles)} coalitions complete.\n'); return
    n = len(toggles); fact = math.factorial; base = cost[frozenset()]
    print('| toggle | Shapley contribution to cost | share of base cost |\n|---|---|---|')
    for t in toggles:
        v = 0.
        for k in range(n):
            for c in combinations([x for x in toggles if x != t], k):
                s = frozenset(c); v += fact(k) * fact(n - k - 1) / fact(n) * (cost[s | {t}] - cost[s])
        print(f'| {t} | ${v:+.2f} | {v / base * 100:+.1f}% |')
    print(f'\nBase (A) cost ${base:.2f}; all toggles ${cost[frozenset(toggles)]:.2f} ({(cost[frozenset(toggles)] / base - 1) * 100:+.1f}%).\n')

def main(d):
    j = lambda f: os.path.join(d, f)
    ladder = [ablation_spec(l) for l in LADDER]
    for f, title in (('ladder_dev.jsonl', 'Ablation ladder A→G, v6dev, 100 users'), ('ladder_final.jsonl', 'Ablation ladder A→G, v6final, 100 users')):
        if os.path.exists(j(f)):
            print(f'### {title}\n'); table(S.load(j(f)), ladder, LADDER_NAMES, ladder[0])
    if os.path.exists(j('shapley_dev.jsonl')):
        sh = S.load(j('shapley_dev.jsonl'))
        print('### Shapley values over the five capability toggles (v6dev, 100 users, 3 workloads)\n'); shapley(sh)
        print('### Shapley values over B-E, gateway off (same runs)\n'); shapley(sh, TOGGLES[:4])
    if os.path.exists(j('gateway_dev.jsonl')):
        print('### Gateway modes (v6dev, 100 users; household_mixed, metered_mobile, congested_evening)\n')
        table(S.load(j('gateway_dev.jsonl')), list(GATEWAY.values()), list(GATEWAY), GATEWAY['1_direct'])
    if os.path.exists(j('caching_dev.jsonl')):
        print('### Caching policies (v6dev, 100 users; patch_day, household_mixed, streaming_live, game_release)\n')
        table(S.load(j('caching_dev.jsonl')), list(CACHING.values()), list(CACHING), CACHING['cdn_cache:lru'])

if __name__ == '__main__':
    main(sys.argv[1])
