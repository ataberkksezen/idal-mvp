"""Final-split analysis (PREREGISTRATION_V6 sec. 1, 2, 4, 6, 7). Prints markdown.
    python -m research.netsim.final_report SELECTED.json FINAL1000.jsonl [FINAL_SECONDARY.jsonl ...]
"""
import json, math, sys
from collections import defaultdict
from . import stats as S
from . import pricing as PR
from .grid import REF, CANDIDATES, REFERENCE, NO_BENEFIT

BIAS = .04
MILESTONES = ((.05, 'minimum interesting (5%)'), (.10, 'promising (10%)'), (.15, 'strong (15%)'), (.20, 'strong (20%)'), (.30, 'exceptional (30%)'))

def pct(v): return f'{v*100:+.1f}%' if v is not None and math.isfinite(v) else 'n/a'
def ci(t): return f'{pct(t[0])} [{pct(t[1])}, {pct(t[2])}]'

def milestone_text(c):
    p, lo, hi = c['cost']
    reached = [n for m, n in MILESTONES if lo > m]; consistent = [n for m, n in MILESTONES if p > m and not lo > m]
    lab = 'within simulator bias (CI lower bound < 4%)' if lo < BIAS else 'beyond the stated simulator bias'
    return (f"reached: {reached[-1] if reached else 'none'}; consistent with data only: "
            f"{', '.join(consistent) if consistent else 'none'}; {lab}")

def service_table(c):
    out = ['| quantity | arm − reference (95% CI) | margin | met |', '|---|---|---|---|']
    for m, (kind, mg, d) in S.MARGINS.items():
        p, lo, hi = c[m]
        if not math.isfinite(p): continue
        ok = m not in c['fails']
        f = (lambda v: f'{v:+.3f}') if kind == 'diff' and m not in ('reliability', 'rebuffer') else pct
        out.append(f"| {m} | {f(p)} [{f(lo)}, {f(hi)}] | {'≥' if d == 'lo' else '≤'} {'-' if d == 'lo' else '+'}{mg:g}{' (ratio)' if kind == 'ratio' else ''} | {'yes' if ok else '**no**'} |")
    return '\n'.join(out)

def main(sel_path, paths):
    sel = json.load(open(sel_path)); s = sel['selection']; tuned = sel['tuned']
    idal, strong = s['idal'], s['strongest_spec']
    recs = S.load(paths)
    def wl(n, fams=None, excl=()):
        return [w for w in S.workloads_of(recs) if w[3] == n and w[0] == 'v6final' and (fams is None or w[1] in fams) and w[1] not in excl]
    main_wl = wl(1000, excl=NO_BENEFIT)
    print('## Primary contrast (v6final, 1,000 users, pooled over families except no-benefit)\n')
    print(f'- IDAL configuration: `{idal}`\n- Strongest conventional: `{strong}` ({s["strongest_rule"]})\n- Workloads: {len(main_wl)}\n')
    c = S.compare(recs, idal, strong, main_wl)
    if c:
        print(f"**Saving: {ci(c['cost'])}** (cost ${c['abs']['arm']['cost']:.2f} vs ${c['abs']['ref']['cost']:.2f})\n")
        print(f"Service-equivalent: **{c['equivalent']}** (failed margins: {c['fails'] or 'none'})\n")
        print(service_table(c)); print()
        print('Milestones: ' + milestone_text(c) + '\n')
    # secondary: each candidate, Holm
    print('## Secondary contrasts (Holm-adjusted one-sided p for saving > 0)\n')
    print('| reference | saving of IDAL (95% CI) | service-equivalent | p (Holm) |\n|---|---|---|---|')
    pv = {}; rows = {}
    for a in CANDIDATES + ('cdn_only',):
        sp = tuned.get(a, {}).get('spec')
        if not sp or sp == strong: continue
        cc = S.compare(recs, idal, sp, main_wl)
        if cc: rows[a] = (sp, cc); pv[a] = S.boot_p(recs, idal, sp, main_wl)
    adj = S.holm(pv)
    for a, (sp, cc) in rows.items():
        print(f"| {a} `{sp}` | {ci(cc['cost'])} | {cc['equivalent']} {cc['fails'] or ''} | {adj[a]:.3f} |")
    print()
    # per family
    print('## Per family (1,000 users; model_sites at 100 users)\n')
    print('| family | workloads | saving of IDAL vs strongest (95% CI) | equivalent | failed margins |\n|---|---|---|---|---|')
    fams = sorted({w[1] for w in S.workloads_of(recs)})
    for f in fams:
        for n in (1000, 100):
            ws = wl(n, fams=(f,))
            if not ws: continue
            cc = S.compare(recs, idal, strong, ws)
            if cc: print(f"| {f} ({n} users) | {len(ws)} | {ci(cc['cost'])} | {cc['equivalent']} | {', '.join(cc['fails'])} |"); break
    print()
    for n in (100, 10):
        ws = wl(n, excl=NO_BENEFIT)
        cc = S.compare(recs, idal, strong, ws) if ws else None
        if cc: print(f"- {n} users: saving {ci(cc['cost'])}, equivalent {cc['equivalent']} {cc['fails'] or ''}")
    print()
    # absolute table per arm
    print('## Every arm, pooled (1,000 users, primary families)\n')
    print('| arm | cost | vs strongest | reliability | p95 urgent (s) | worst-decile slowdown | rebuffer | equivalent to shared_fair |\n|---|---|---|---|---|---|---|---|')
    specs = sorted({sp for (sp, w) in recs if w in main_wl})
    for sp in specs:
        cc = S.compare(recs, sp, REF, main_wl); cs = S.compare(recs, sp, strong, main_wl)
        if not cc or not cs: continue
        m = cc['abs']['arm']
        print(f"| `{sp}` | ${m['cost']:.2f} | {pct(-cs['cost'][0])} | {m['reliability']*100:.2f}% | {m['p95_urgent']:.0f} | {m['worst_decile_slowdown']:.2f} | "
              f"{m['rebuffer']*100 if math.isfinite(m['rebuffer']) else float('nan'):.3f}% | {cc['equivalent']} |")
    print()
    # pricing sensitivity
    raw = {}
    for p in paths:
        for line in open(p):
            d = json.loads(line)
            if d['n_users'] == 1000 and d['split'] == 'v6final' and d['family'] not in NO_BENEFIT: raw[(d['spec'], (d['family'], d['index']))] = d
    print('## Pricing sensitivity (re-priced; decisions made under volume tiers)\n')
    print('| structure | level | IDAL cost | strongest cost | saving |\n|---|---|---|---|---|')
    keys = sorted({k for (_, k) in raw})
    for st in PR.STRUCTURES:
        for lv in PR.LEVELS:
            a = b = 0.
            for k in keys:
                if (idal, k) not in raw or (strong, k) not in raw: continue
                com = {c: .8 * v for c, v in PR.volumes(raw.get((REF, k), raw[(strong, k)])).items()}
                a += PR.reprice(raw[(idal, k)], st, lv, com); b += PR.reprice(raw[(strong, k)], st, lv, com)
            if b: print(f'| {st} | {lv} | ${a:.2f} | ${b:.2f} | {pct(1 - a / b)} |')
    print()

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2:])
