"""Pricing sensitivity (PREREGISTRATION_V6 sec. 5): re-price a run's CDN bytes under the five structures
at three price levels. Decisions were made with the world's (volume-tier) prices; only the bill
changes (stated limitation: arms do not re-optimise for the other structures).

Structures (CDN egress only; edge, storage, fees, control, compute unchanged):
- tiers:      as simulated (volume-tier list price of the drawn tier)               [primary]
- flat:       tier-0 list price for every byte (no volume discount)
- tod:        x1.5 at 18-23 h local, x0.7 at 0-7 h, x1 otherwise
- p95:        95th percentile of 5-min rates (Mbit/s) x (USD/GB x 100) per Mbit/s-month, pro rata
- committed:  commit = 80% of the reference arm's volume per CDN at 0.7x price (paid even if unused),
              overage at 1.2x price
Levels: CDN prices x0.5 (low), x1 (base), x2 (high).
"""
import math
from collections import defaultdict
from . import params as P

STRUCTURES = ('tiers', 'flat', 'tod', 'p95', 'committed'); LEVELS = {'low': .5, 'base': 1., 'high': 2.}

def _ts(d):
    out = defaultdict(dict)
    for k, v in d['cdn_ts'].items():
        c, b = k.split('|'); out[c][int(b)] = v
    return out

def cdn_cost(d):
    return sum(v for k, v in d['cost'].items() if k.startswith('cdn_'))

def reprice(d, structure, level=1., commit=None):
    """Total cost of run summary d under the structure and price level. commit: {cdn: MiB}."""
    other = d['cost_total'] - cdn_cost(d); ts = _ts(d); pr = d['cdn_price']; f = LEVELS.get(level, level)
    tot = 0.
    for c, series in ts.items():
        p = pr[c] * f; vol = sum(series.values())
        if structure == 'tiers': tot += vol * P.per_mib(p)
        elif structure == 'flat':
            tier0 = P.CDN_TIERS[0][c] * f; tot += vol * P.per_mib(tier0)
        elif structure == 'tod':
            for b, v in series.items():
                h = (d['start_hour'] + b * 300. / 3600.) % 24
                m = 1.5 if 18 <= h < 23 else (.7 if h < 7 else 1.)
                tot += v * P.per_mib(p) * m
        elif structure == 'p95':
            n = max(series) + 1 if series else 1
            rates = sorted(series.get(b, 0.) / 300. * P.MBIT for b in range(n))
            p95 = rates[int(.95 * (len(rates) - 1))]
            tot += p95 * p * 100. * (n * 300. / 3600.) / P.HOURS_PER_MONTH
        elif structure == 'committed':
            cm = (commit or {}).get(c, 0.)
            tot += cm * P.per_mib(p) * .7 + max(0., vol - cm) * P.per_mib(p) * 1.2
    for c in pr:                                                  # committed volume also billed when unused
        if structure == 'committed' and c not in ts: tot += (commit or {}).get(c, 0.) * P.per_mib(pr[c] * f) * .7
    return other + tot

def volumes(d):
    return {c: sum(s.values()) for c, s in _ts(d).items()}

def reference_costs(d, w):
    """Cost-only reference arms by re-pricing a cdn_only run d on world w (PREREGISTRATION_V6 sec. 8):
    the same bytes, other prices. budget_volume: every CDN byte at $0.002/GB; zero_egress: egress
    free, the whole catalogue stored for the run's horizon at R2 price; public_hosting: model bytes free
    (model share of CDN bytes from the per-request rows), other bytes as billed."""
    cdn_mib = sum(v for k, v in d['mib'].items() if k == 'cdn')
    other = d['cost_total'] - cdn_cost(d)
    hours = (max(int(k.split('|')[1]) for k in d['cdn_ts']) + 1) * 300. / 3600. if d['cdn_ts'] else 1.
    cat = sum(o.size for o in w.objs)
    rows = [r for r in d['rows'] if r[0] == 'f']
    model_cost = sum(r[10] for r in rows if r[1] == 'model')
    return dict(ref_budget_volume=other + cdn_mib * P.per_mib(.002),
                ref_zero_egress=other + cat / 1024. * P.STORAGE_GB_MONTH * hours / P.HOURS_PER_MONTH,
                ref_public_hosting=d['cost_total'] - model_cost)
