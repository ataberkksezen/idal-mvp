"""Pre-registered statistics (PREREGISTRATION_V6 sec. 4 and 7): paired cluster bootstrap over workloads,
ratio-of-sums, two-sided 95% intervals, service-equivalence margins.

Records come from devrun jsonl files (compact rows). A workload is (split, family, index, n_users).
"""
import json, math
from collections import defaultdict
import numpy as np

SEED = 20261128; B = 2000
MARGINS = {   # metric: (kind, margin, direction)  direction 'lo': lower CI bound >= -margin; 'hi': upper <= margin
    'reliability': ('diff', .005, 'lo'),
    'p95_urgent': ('ratio', .05, 'hi'),
    'startup': ('diff', .25, 'hi'),
    'rebuffer': ('diff', .001, 'hi'),
    'bitrate': ('ratio', .02, 'lo'),
    'qoe': ('diff', .5, 'lo'),
    'worst_decile_slowdown': ('ratio', .10, 'hi'),
}

def load(paths, n_users=None, split=None, families=None):
    recs = {}
    for p in ([paths] if isinstance(paths, str) else paths):
        for line in open(p):
            d = json.loads(line)
            if n_users is not None and d['n_users'] != n_users: continue
            if split is not None and d['split'] != split: continue
            if families is not None and d['family'] not in families: continue
            recs[(d['spec'], (d['split'], d['family'], d['index'], d['n_users']))] = summarize(d)
    return recs

def summarize(d):
    f = [r for r in d['rows'] if r[0] == 'f']; s = [r for r in d['rows'] if r[0] == 's']
    # file row: f, cls, urgent, t, done, deadline, met, unfinished, size, ideal, cost
    urg = np.array([r[4] - r[3] for r in f if r[2]], dtype=float)
    slow = np.array([(r[4] - r[3]) / r[9] for r in f], dtype=float)
    return dict(cost=d['cost_total'], met=sum(r[6] for r in f), n=len(f), urg=urg, slow=slow,
                ns=len(s), startup=sum(r[1] for r in s), stall=sum(r[2] for r in s), played=sum(r[3] for r in s),
                bitrate=sum(r[4] for r in s), qoe=sum(r[5] for r in s), ext=d['ext_mib'], cost_by=d['cost'],
                cpu=d.get('job_cpu_s', 0.), ctrl=d.get('ctrl_msgs', 0))

def _metrics(rs):
    """Pooled metrics over a list of workload summaries (ratio of sums)."""
    n = sum(r['n'] for r in rs); ns = sum(r['ns'] for r in rs); played = sum(r['played'] for r in rs)
    urg = np.concatenate([r['urg'] for r in rs]) if rs else np.zeros(0)
    slow = np.concatenate([r['slow'] for r in rs]) if rs else np.zeros(0)
    return dict(cost=sum(r['cost'] for r in rs), ctrl=sum(r['ctrl'] for r in rs),
                reliability=sum(r['met'] for r in rs) / n if n else math.nan,
                p95_urgent=float(np.percentile(urg, 95)) if len(urg) else math.nan,
                worst_decile_slowdown=float(np.percentile(slow, 90)) if len(slow) else math.nan,
                startup=sum(r['startup'] for r in rs) / ns if ns else math.nan,
                rebuffer=sum(r['stall'] for r in rs) / played if played > 0 else math.nan,
                bitrate=sum(r['bitrate'] for r in rs) / ns if ns else math.nan,
                qoe=sum(r['qoe'] for r in rs) / ns if ns else math.nan)

def _contrast(ma, mr, metric):
    kind = MARGINS[metric][0] if metric in MARGINS else 'ratio'
    a, r = ma[metric], mr[metric]
    if metric == 'cost': return 1. - a / r if r else math.nan      # saving of a vs r
    if kind == 'diff': return a - r
    return a / r - 1. if r else math.nan

def compare(recs, arm, ref, workloads, seed=SEED, b=B):
    """Paired cluster bootstrap of arm vs ref over the given workloads. Returns
    {metric: (point, lo, hi)} with 'cost' = saving of arm relative to ref, and 'equivalent' (bool)
    plus the list of failed margins."""
    wl = [w for w in workloads if (arm, w) in recs and (ref, w) in recs]
    A = [recs[(arm, w)] for w in wl]; R = [recs[(ref, w)] for w in wl]
    if not wl: return None
    ma, mr = _metrics(A), _metrics(R)
    metrics = ['cost'] + list(MARGINS)
    point = {m: _contrast(ma, mr, m) for m in metrics}
    rng = np.random.default_rng(seed); n = len(wl); draws = defaultdict(list)
    for _ in range(b):
        idx = rng.integers(0, n, n)
        a2 = _metrics([A[i] for i in idx]); r2 = _metrics([R[i] for i in idx])
        for m in metrics: draws[m].append(_contrast(a2, r2, m))
    out = {}
    for m in metrics:
        v = np.array(draws[m], dtype=float); v = v[np.isfinite(v)]
        lo, hi = (np.percentile(v, 2.5), np.percentile(v, 97.5)) if len(v) else (math.nan, math.nan)
        out[m] = (point[m], float(lo), float(hi))
    fails = []
    for m, (kind, mg, d) in MARGINS.items():
        p, lo, hi = out[m]
        if not math.isfinite(p): continue                       # metric not applicable (e.g. no streams)
        if d == 'lo' and not lo >= -mg - 1e-12: fails.append(m)
        if d == 'hi' and not hi <= mg + 1e-12: fails.append(m)
    out['equivalent'] = not fails; out['fails'] = fails; out['n_workloads'] = n
    out['abs'] = dict(arm=ma, ref=mr)
    return out

def workloads_of(recs):
    return sorted({w for (_, w) in recs})

def holm(pvals):
    """Holm step-down adjusted p-values (dict name -> p)."""
    items = sorted(pvals.items(), key=lambda x: x[1]); m = len(items); adj = {}; run = 0.
    for k, (name, p) in enumerate(items):
        run = max(run, min(1., (m - k) * p)); adj[name] = run
    return adj

def boot_p(recs, arm, ref, workloads, threshold=0., seed=SEED, b=B):
    """One-sided bootstrap p-value for 'saving > threshold' (share of resamples with saving <= threshold)."""
    wl = [w for w in workloads if (arm, w) in recs and (ref, w) in recs]
    A = [recs[(arm, w)] for w in wl]; R = [recs[(ref, w)] for w in wl]
    rng = np.random.default_rng(seed); n = len(wl); c = 0
    ca = np.array([x['cost'] for x in A]); cr = np.array([x['cost'] for x in R])
    for _ in range(b):
        idx = rng.integers(0, n, n)
        if 1. - ca[idx].sum() / cr[idx].sum() <= threshold: c += 1
    return (c + 1) / (b + 1)
