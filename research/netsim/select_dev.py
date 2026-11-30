"""Dev selection (PREREGISTRATION_V6 sec. 3 with the sec. 8 tuning deviation).
Stage 1 (tune, 100 users): for each arm in grid.GRID, the cheapest setting service-equivalent to the
reference (shared_fair default); with none, the highest-reliability setting (flagged).
Stage 2 (select, 1,000 users): among the chosen candidate settings that are service-equivalent to
shared_fair, the strongest conventional = lowest pooled cost; the IDAL configuration = lowest-cost
service-equivalent idal_joint setting (tie within 0.5%: fewer control messages).
    python -m research.netsim.select_dev tune  dev100.jsonl OUT.json
    python -m research.netsim.select_dev select dev1000.jsonl tuned.json OUT.json
"""
import json, math, sys
from collections import defaultdict
from . import stats as S
from .grid import GRID_TUNE as GRID, REF, CANDIDATES

def fmt(c):
    p = lambda v: f'{v[0]*100:+.2f}% [{v[1]*100:+.2f}, {v[2]*100:+.2f}]'
    return (f"saving {p(c['cost'])} | rel {p(c['reliability'])} | p95u {p(c['p95_urgent'])} | "
            f"slow90 {p(c['worst_decile_slowdown'])} | equiv {c['equivalent']} {c['fails']}")

def point_fails(c):
    """Margins violated by the point estimate (tuning rule, PREREGISTRATION_V6 sec. 8, 2026-11-29)."""
    f = []
    for m, (kind, mg, d) in S.MARGINS.items():
        p = c[m][0]
        if not math.isfinite(p): continue
        if (d == 'lo' and p < -mg - 1e-12) or (d == 'hi' and p > mg + 1e-12): f.append(m)
    return f

def choose(rows):
    """Per arm: cheapest CI-equivalent setting (tie within 0.5%: less control traffic); else cheapest
    setting equivalent on point estimates; else fewest point-estimate failures, then cheapest."""
    cost = lambda x: x[1]['abs']['arm']['cost']
    def pick(cands):
        best = min(cost(x) for x in cands)
        near = [x for x in cands if cost(x) <= best * 1.005]
        return min(near, key=lambda x: (x[1]['abs']['arm']['ctrl'], cost(x)))
    eq = [x for x in rows if x[1]['equivalent']]
    if eq: sp, c = pick(eq); return sp, c, 'CI-equivalent'
    pe = [x for x in rows if not point_fails(x[1])]
    if pe: sp, c = pick(pe); return sp, c, 'point-equivalent only'
    sp, c = min(rows, key=lambda x: (len(point_fails(x[1])), cost(x)))
    return sp, c, f'NOT equivalent (fewest point failures: {point_fails(c)})'

def tune(path, out, families=None):
    recs = S.load(path, families=families); wl = S.workloads_of(recs)
    res = {}; lines = []
    for arm, specs in GRID.items():
        rows = []
        for sp in specs:
            c = S.compare(recs, sp, REF, wl)
            if c is None: continue
            rows.append((sp, c)); lines.append(f'{arm:13s} {sp:62s} ${c["abs"]["arm"]["cost"]:8.2f} ' + fmt(c))
        if not rows: continue
        sp, c, flag = choose(rows)
        res[arm] = dict(spec=sp, flag=flag, cost=c['abs']['arm']['cost'], saving_vs_ref=c['cost'], n_workloads=c['n_workloads'])
        lines.append(f'  -> {arm}: {sp} ({flag})')
    json.dump(res, open(out, 'w'), indent=1)
    print('\n'.join(lines)); return res

def select(path, tuned_path, out):
    tuned = json.load(open(tuned_path)); recs = S.load(path); wl = S.workloads_of(recs)
    ref = tuned['shared_fair']['spec'] if 'shared_fair' in tuned else REF
    ref = REF if (REF, wl[0]) in recs else ref
    rows = {}
    for arm, t in tuned.items():
        c = S.compare(recs, t['spec'], REF, wl)
        if c is not None: rows[arm] = c; print(f'{arm:13s} {t["spec"]:62s} ${c["abs"]["arm"]["cost"]:9.2f} ' + fmt(c))
    cand = {a: c for a, c in rows.items() if a in CANDIDATES}
    eq = {a: c for a, c in cand.items() if c['equivalent']}
    if eq: strongest = min(eq, key=lambda a: eq[a]['abs']['arm']['cost']); rule = 'lowest cost among service-equivalent'
    else: strongest = max(cand, key=lambda a: cand[a]['abs']['arm']['reliability']); rule = 'fallback: highest reliability'
    sel = dict(strongest=strongest, strongest_spec=tuned[strongest]['spec'], strongest_rule=rule,
               idal=tuned.get('idal_joint', {}).get('spec'), idal_equivalent=rows.get('idal_joint', {}).get('equivalent'))
    json.dump(dict(selection=sel, tuned=tuned), open(out, 'w'), indent=1)
    print(json.dumps(sel, indent=1)); return sel

if __name__ == '__main__':
    if sys.argv[1] == 'tune': tune(sys.argv[2], sys.argv[3])
    else: select(sys.argv[2], sys.argv[3], sys.argv[4])
