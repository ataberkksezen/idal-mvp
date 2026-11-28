"""Phase 6 Workstream C: replay one partner's workload with its real prices, sources and slack.

    py -3 analyzer/partner_analyzer.py --partner P01                     # reads research_data/private/P01/
    py -3 analyzer/partner_analyzer.py --demo                            # SYNTHETIC demo partner (analyzer/demo/)

Inputs in the partner folder (after data_request_kit/anonymise.py):
  bill.csv      one row per bill line (data_request_kit/bill_template.csv)
  log.csv       request log sample (data_request_kit/workload_log_template.csv)
  sources.json  the partner's usable sources and simple alternatives (analyzer/sources_example.json)

Method (pre-registered in research/PREREGISTRATION_PHASE6.md):
  - Each logged request is replayed in time order with the LP-MPC planner's allocation for one
    object: minimise cost subject to finishing within the request's slack, with every source's
    deliverable bytes bounded by its rate x slack / safety (1.3, as deployed) and by its remaining
    shared hourly capacity; the cheapest complete source covers the rest. For independent
    sources this greedy fill is the exact optimum of the planner's fluid LP. It is a planner
    replay, not a packet simulation; measured transfer waste (WASTE) is added on top.
  - Partial sources (peers, caches) hold an object only if it was requested at least
    `min_prior_requests` times in the previous `window_h` hours, times their availability.
  - The log sample is scaled to the bill's monthly delivered GB.
  - 95% CIs: bootstrap over days of the log (2,000 resamples, seed 20261128).
  - S = V (p_alt - p_idal) - C_op - C_int/12 against the cheapest simple alternative listed.
Output: research_data/private/<partner>/report.md (never committed) or analyzer/demo/report.md.
"""
import argparse, bisect, csv, json, math, random, sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SAFETY = 1.3; WASTE = .05          # waste: measured 3.6-7.0% extra bytes for lp_mpc (iterations 2-4)
ENG_WEEK = 4000.; C_INT = 4 * ENG_WEEK; C_OP = 1500.   # PREREGISTRATION_PHASE6.md section 3
DEFAULT_SLACK = {'hls_segment': 10., 'live_segment': 4., 'background_update': 3600., 'download': 60.}

def load_csv(p):
    with open(p, newline='', encoding='utf-8') as f: return list(csv.DictReader(f))

def bill_summary(rows):
    gb = sum(float(r['quantity']) for r in rows if r.get('unit', '').strip().upper() == 'GB' and ('transfer' in r['line_item'].lower() or 'egress' in r['line_item'].lower()))
    usd = sum(float(r['amount_usd'] or 0) for r in rows)
    months = len({r['month'] for r in rows}) or 1
    return dict(delivered_gb_month=gb / months, delivery_spend_month=usd / months, blended_per_gb=usd / max(gb, 1e-9))

def replay(log, cfg):
    """Returns per-request (day, gb, cost_idal_usd, cost_alt_backup_usd, met)."""
    srcs = cfg['sources']; backup = min((s for s in srcs if s.get('complete')), key=lambda s: s['price_per_gb'])
    partial = [s for s in srcs if not s.get('complete')]
    seen = defaultdict(list); used = defaultdict(float); rng = random.Random(20261128); out = []
    for r in sorted(log, key=lambda r: r['timestamp_utc']):
        t = r['timestamp_utc']; hour = t[:13]; gb = int(r['object_bytes']) / 1e9
        slack = float(r['slack_seconds']) if r.get('slack_seconds') else DEFAULT_SLACK.get(r.get('request_type'), 10.)
        # availability of partial sources from request history (no future information)
        hist = seen[r['object_id']]; ts = _secs(t)
        k = len(hist) - bisect.bisect_left(hist, ts - 3600 * cfg.get('window_h', 24))
        rest = gb; cost = 0.
        cands = sorted([s for s in srcs if s is not backup and s['price_per_gb'] < backup['price_per_gb']], key=lambda s: s['price_per_gb'])
        for s in cands:
            if not s.get('complete'):
                if k < s.get('min_prior_requests', 1) or rng.random() > s.get('availability', 1.): continue
            cap_rate = s['rate_mib_s'] * 1.048576e-3 * slack / SAFETY                  # GB deliverable in time
            cap_hour = s.get('capacity_gb_per_hour', float('inf')) - used[(s['name'], hour)]
            take = max(0., min(rest, cap_rate, cap_hour))
            used[(s['name'], hour)] += take; cost += take * s['price_per_gb']; rest -= take
            if rest <= 1e-12: break
        backup_rate_gb = backup['rate_mib_s'] * 1.048576e-3 * slack
        met = rest <= backup_rate_gb + 1e-12 or rest <= 1e-12
        cost += rest * backup['price_per_gb']; cost *= 1 + WASTE
        out.append((t[:10], gb, cost, met))
        bisect.insort(hist, ts)
    return out

def _secs(t):
    import datetime as dt
    return dt.datetime.fromisoformat(t.replace('Z', '+00:00')).timestamp()

def alt_cost(a, V):
    if 'tiers' in a:
        left, usd = V, 0.
        for size, rate in a['tiers']:
            take = min(left, size); usd += take * rate; left -= take
            if left <= 0: break
        return usd + a.get('fixed_month', 0.)
    return V * a.get('price_per_gb', 0.) + a.get('fixed_month', 0.)

def analyse(folder, title):
    bill = bill_summary(load_csv(folder / 'bill.csv')); log = load_csv(folder / 'log.csv'); cfg = json.loads((folder / 'sources.json').read_text())
    rows = replay(log, cfg); V = cfg.get('delivered_gb_month') or bill['delivered_gb_month']
    days = sorted({d for d, *_ in rows}); by = defaultdict(lambda: [0., 0., 0, 0])
    for d, gb, c, m in rows: x = by[d]; x[0] += gb; x[1] += c; x[2] += m; x[3] += 1
    def p_idal(D):
        g = sum(by[d][0] for d in D); return sum(by[d][1] for d in D) / max(g, 1e-12)
    alts = {a['name']: alt_cost(a, V) + a.get('integration_weeks', 1) * ENG_WEEK / 12 for a in cfg['alternatives']}
    best = min(alts, key=alts.get); alt_month = alts[best]
    def S(D, mp=1., mc=1.):
        return (alt_month - [a for a in cfg['alternatives'] if a['name'] == best][0].get('integration_weeks', 1) * ENG_WEEK / 12) * mp \
               - V * p_idal(D) * mp - C_OP * mc - C_INT * mc / 12
    r = random.Random(20261128); boot = sorted(S([r.choice(days) for _ in days]) for _ in range(2000))
    s0 = S(days); lo, hi = boot[49], boot[1949]
    grid = {f'{mp}x prices, {mc}x costs': S(days, mp, mc) for mp in (.5, 1., 1.5) for mc in (.5, 1., 1.5)}
    gross = s0 + C_INT / 12; be = C_INT / gross if gross > 0 else float('inf')
    met = sum(x[2] for x in by.values()) / max(sum(x[3] for x in by.values()), 1)
    share = s0 / max(bill['delivery_spend_month'], 1e-9)
    gate1 = s0 >= 5000 and share >= .20; gate2 = min(grid.values()) > 0 and be < 12
    tpl = (ROOT / 'analyzer' / 'REPORT_TEMPLATE.md').read_text(encoding='utf-8')
    fill = dict(TITLE=title, V=f'{V:,.0f}', SPEND=f"${bill['delivery_spend_month']:,.0f}", BLENDED=f"${bill['blended_per_gb']:.4f}",
                N=f'{len(rows):,}', DAYS=str(len(days)), PIDAL=f'${p_idal(days):.5f}', MET=f'{100*met:.1f}%',
                ALTS='\n'.join(f'| {k} | ${v:,.0f} |' for k, v in sorted(alts.items(), key=lambda x: x[1])), BEST=best, BESTUSD=f'${alt_month:,.0f}',
                S=f'${s0:,.0f}', CI=f'[${lo:,.0f}, ${hi:,.0f}]', SHARE=f'{100*share:.1f}%', BE='never' if be == float('inf') else f'{be:.1f} months',
                GRID='\n'.join(f'| {k} | ${v:,.0f} |' for k, v in grid.items()),
                GATE1='met' if gate1 else 'NOT met', GATE2='met' if gate2 else 'NOT met', PRODUCTS=cfg.get('existing_products', 'not provided'))
    for k, v in fill.items(): tpl = tpl.replace('{{' + k + '}}', v)
    (folder / 'report.md').write_text(tpl, encoding='utf-8')
    res = dict(S=s0, ci=(lo, hi), share=share, breakeven=be, grid=grid, best_alt=best, p_idal=p_idal(days), met=met, gate1=gate1, gate2=gate2)
    (folder / 'result.json').write_text(json.dumps(res, indent=1, default=str) + '\n'); return res

def make_demo(folder):
    """SYNTHETIC partner: 30 days of a VoD service, 1,000 titles, 20,000 requests/day sample."""
    folder.mkdir(parents=True, exist_ok=True); r = random.Random(1)
    with open(folder / 'log.csv', 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['timestamp_utc', 'object_id', 'object_bytes', 'client_id', 'client_region', 'client_network', 'request_type', 'slack_seconds', 'concurrency_at_request', 'served_by', 'bytes_served', 'completion_seconds', 'deadline_met'])
        for d in range(30):
            for k in range(2000):
                title = min(int(r.paretovariate(1.1)), 1000); h = r.choices(range(24), weights=[1, 1, 1, 1, 1, 1, 2, 3, 3, 3, 3, 3, 4, 4, 4, 5, 6, 8, 10, 10, 9, 6, 3, 2])[0]
                ts = f'2026-10-{d+1:02d}T{h:02d}:{r.randrange(60):02d}:{r.randrange(60):02d}Z'
                w.writerow([ts, f'o{title}_{r.randrange(300)}', 4_500_000, f'c{r.randrange(5000)}', 'eu', 'residential', 'hls_segment', r.choice((10, 20, 30)), 1, 'cdn', 4_500_000, 1.0, 1])
    with open(folder / 'bill.csv', 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['month', 'provider', 'service', 'region', 'tier_or_plan', 'line_item', 'quantity', 'unit', 'unit_price_usd', 'amount_usd', 'committed_volume', 'commit_price_usd', 'commit_term_months', 'notes'])
        w.writerow(['2026-10', 'PremiumCDN', 'cdn', 'NA/EU', 'payg', 'data transfer out', 800000, 'GB', .03, 24000, '', '', '', ''])
    (folder / 'sources.json').write_text(json.dumps(json.loads((ROOT / 'analyzer' / 'sources_example.json').read_text()), indent=1))

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--partner'); p.add_argument('--demo', action='store_true'); a = p.parse_args()
    if a.demo:
        f = ROOT / 'analyzer' / 'demo'; make_demo(f); res = analyse(f, 'SYNTHETIC DEMO PARTNER (not real data)')
    elif a.partner:
        f = ROOT / 'research_data' / 'private' / a.partner
        if not f.exists(): sys.exit(f'{f} not found: run data_request_kit/anonymise.py first')
        res = analyse(f, f'Partner {a.partner}')
    else: p.error('--partner or --demo')
    print(json.dumps({k: v for k, v in res.items() if k != 'grid'}, default=str, indent=1)); print('report:', f / 'report.md')

if __name__ == '__main__': main()
