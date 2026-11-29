"""Summaries of devrun jsonl files.   python -m research.netsim.show FILE.jsonl [family]"""
import json, sys
from collections import defaultdict

def load(path, fam=None):
    out = []
    with open(path) as f:
        for line in f:
            d = json.loads(line)
            if fam is None or d['family'] == fam: out.append(d)
    return out

def svc(d):
    files = [r for r in d['rows'] if r['kind'] == 'file']
    urg = sorted((r['done'] - r['t']) / max(r['deadline'] - r['t'], 1e-9) for r in files if r['urgent'])
    p95 = urg[int(.95 * (len(urg) - 1))] if urg else float('nan')
    by = defaultdict(lambda: [0, 0])
    for r in files: by[(r['cls'], r['urgent'])][0] += r['met']; by[(r['cls'], r['urgent'])][1] += 1
    return dict(rel=sum(r['met'] for r in files) / max(len(files), 1), p95u=p95, by=dict(by))

if __name__ == '__main__':
    ds = load(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
    for d in sorted(ds, key=lambda d: (d['family'], d['index'], d['spec'])):
        s = svc(d); c = {k: round(v, 2) for k, v in sorted(d['cost'].items(), key=lambda x: -x[1]) if v > .005}
        print(f"{d['family']:15s}{d['index']} {d['spec']:40s} ${d['cost_total']:6.2f} rel {s['rel']*100:5.1f}% p95u/T {s['p95u']:5.2f} "
              f"ext {d['ext_mib']/1024:5.0f}GB {c} {d.get('ba_stats', {})}")
        print('      met by (cls,urgent):', {f'{k[0]}{"U" if k[1] else "B"}': f'{v[0]}/{v[1]}' for k, v in sorted(s['by'].items())})
