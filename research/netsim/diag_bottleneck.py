"""Diagnostic: where does an arm buy CDN capacity, and what limits those flows?

For every slot and every flow, classify what binds its rate:
  'src'   - the source's own per-client throughput / quota (rate ~= cap),
  'hh'    - the receiving household's downlink or LAN,
  'agg'   - the ISP aggregation link,
  'peer'  - the CDN-ISP peering link,
  'tr'    - the transfer's coordinator rate cap.
Bytes and dollars are summed by (source class/CDN, binding element). Bytes bought from a non-cheapest
CDN while a *shared* element binds are capacity purchases that cannot raise the receiver's total
rate unless they displace someone else's bytes on that element.
    python -m research.netsim.diag_bottleneck game_release 100 2 lpmpc_indep,do_like
"""
import sys, time
from collections import Counter, defaultdict
import numpy as np
from . import engine as E
from .world import make_world
from .arms import make_arm

def classify(eng, paths, caps, rates, k):
    W = eng.w; out = []
    lc = {}
    for p in paths:
        for l, _ in p:
            if l not in lc: lc[l] = eng._lc_cache[l]
    load = Counter()
    for p, r in zip(paths, rates):
        for l, m in p: load[l] += r * m
    for p, c, r in zip(paths, caps, rates):
        if r >= c * (1 - 1e-6): out.append('src'); continue
        best = None
        for l, m in p:
            cap = lc[l]
            if cap <= 0 or load[l] >= cap * (1 - 1e-6):
                if isinstance(l, tuple): best = 'tr'; break
                kind = W.links[l].kind
                best = {'down': 'hh', 'lan': 'hh', 'agg': 'agg', 'peering': 'peer', 'edge': 'edge', 'up': 'up'}.get(kind, kind)
                break
        out.append(best or 'src')
    return out

def run(fam, n, hours, arm_names, split='test', index=0):
    w = make_world(split, fam, index, n, hours=hours)
    res = {}
    for an in arm_names:
        arm = make_arm(an) if an in __import__('research.netsim.arms', fromlist=['ARMS']).ARMS else None
        if arm is None:
            from .coordinator import make_joint; arm = make_joint('hierarchical')
        eng = E.Engine(w, arm)
        tally = defaultdict(lambda: [0., 0.])          # (src key, binding) -> [MiB, USD]
        orig = E.allocate
        def alloc(paths, weights, caps, link_cap, _eng=eng):
            r = orig(paths, weights, caps, link_cap)
            _eng._lc_cache = link_cap
            _eng._last = (paths, caps, r)
            return r
        E.allocate = alloc
        acc = eng._account
        def account(tr, f, b, path, _eng=eng):
            paths, caps, rates = _eng._last
            # find this flow's binding (path identity is unique per (transfer, source) in a slot)
            i = _eng._idx.get(id(path))
            bind = _eng._bind[i] if i is not None else '?'
            key = f.src.key[1] if f.src.cls == 'cdn' else f.src.cls
            tally[(key, bind)][0] += b; tally[(key, bind)][1] += b * f.src.price
            return acc(tr, f, b, path)
        eng._account = account
        # wrap allocate to compute bindings once per slot
        def alloc2(paths, weights, caps, link_cap, _eng=eng):
            r = orig(paths, weights, caps, link_cap)
            _eng._lc_cache = link_cap
            _eng._bind = classify(_eng, paths, caps, r, None)
            _eng._idx = {id(p): i for i, p in enumerate(paths)}
            _eng._last = (paths, caps, r)
            return r
        E.allocate = alloc2
        t0 = time.time(); s = eng.run(); E.allocate = orig
        rows = eng.rows
        files = [r for r in rows if r['kind'] == 'file']
        game = [r for r in files if r['cls'] == 'game']
        res[an] = dict(summary=s, tally=dict(tally), rows=rows)
        print(f"== {an}: ${s['cost_total']:.2f}  met {s['n_met']}/{s['n_files']}  game met {sum(r['met'] for r in game)}/{len(game)}"
              f"  urgent-game met {sum(r['met'] for r in game if r['urgent'])}/{sum(1 for r in game if r['urgent'])}  wall {time.time()-t0:.0f}s")
        print('   cost by component:', {k: round(v, 3) for k, v in sorted(s['cost'].items(), key=lambda x: -x[1])})
        tot = sum(v[0] for v in tally.values())
        for (key, bind), (mib, usd) in sorted(tally.items(), key=lambda x: -x[1][1])[:14]:
            print(f"   {key:9s} bound-by {bind:5s} {mib/1024:8.1f} GB ({mib/tot*100:5.1f}%)  ${usd:6.2f}")
    return w, res

if __name__ == '__main__':
    fam = sys.argv[1]; n = int(sys.argv[2]); h = float(sys.argv[3]); arms = sys.argv[4].split(',')
    run(fam, n, h, arms)
