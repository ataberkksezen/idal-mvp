"""Rolling-horizon allocation coordinator, idal_joint[rh] (design sec. 3.1, allocation layer; gap G3).

The hierarchical coordinator (dedup, household shaping, placement; coordinator.py) plus a regional
allocation LP every `rh_period` s. The LP uses only what devices report: their own per-source
goodput, bytes left, deadlines, urgency, current non-CDN rate. Link capacities are *estimated* by the
coordinator from the observed total throughput of its users' flows on each shared link (rolling high
quantile over 5 min); background traffic is invisible to it.

Decision variables: MiB per (transfer, CDN, period) over a geometric grid of periods (~2.4 h).
Objective: CDN price + lateness penalty (urgent: rh_pen x premium price per late MiB; background:
rh_bg_pen x premium price). Constraints: per-client goodput, household line rate net of non-CDN
traffic, estimated ISP aggregation and CDN peering capacity net of streaming load, bytes left,
deadline (or pro-rata pace when the deadline lies beyond the horizon).
The first period becomes the decision, applied after the control delay: which CDNs a transfer may
use (a purchase only where the LP finds it adds deliverable bytes) and, for background transfers, a
rate cap (margin x planned rate) that leaves shared capacity to urgent transfers.
"""
import math
from collections import defaultdict
import numpy as np
from scipy import sparse
from scipy.optimize import linprog
from .coordinator import JointIdal
from .arms import ARMS
from . import params as P

RH_PERIODS = (30., 30., 60., 60., 120., 300., 600., 1200., 2400., 3600.)

class RollingHorizonIdal(JointIdal):
    name = 'idal_joint[rh]'
    variant = 'hierarchical'
    track_links = True
    rh_period = 30.; rh_delay = .2; rh_pen = 20.; rh_bg_pen = 2.; rh_cap_margin = 1.25; rh_quantile = .95
    rh_caps = True            # ablation: purchases only, no background rate caps
    rh_on = True              # ablation: allocation layer off (dedup/shaping/placement only)

    def __init__(self):
        super().__init__()
        self.rh = {}; self.rh_queue = []; self.next_rh = 0.; self.obs = defaultdict(list)

    def rate_cap(self, eng, tr, t):
        return min(super().rate_cap(eng, tr, t), self.rh.get(tr.q.id, {}).get('cap', math.inf))

    def filter(self, eng, tr, srcs, t):
        srcs = super().filter(eng, tr, srcs, t)
        allow = self.rh.get(tr.q.id, {}).get('cdns')
        if allow is None: return srcs
        out = [s for s in srcs if s.cls != 'cdn' or s.key[1] in allow]
        return out or srcs

    def on_slot(self, eng, t):
        super().on_slot(eng, t)
        ll = getattr(eng, 'link_load', None)
        if ll:
            for l, v in ll.items():
                if eng.w.links[l].kind in ('agg', 'peering'):
                    h = self.obs[l]; h.append((t, v))
                    while h and h[0][0] < t - 300.: h.pop(0)
        while self.rh_queue and self.rh_queue[0][0] <= t:
            self.rh = self.rh_queue.pop(0)[1]
        if self.rh_on and t >= self.next_rh:
            dec, n = self._allocate(eng, t)
            self.rh_queue.append((t + self.rh_delay, dec)); self.ext_msgs += n
            self.next_rh = t + self.rh_period

    def _cap_est(self, l):
        h = self.obs.get(l)
        if not h: return math.inf                       # never seen loaded: no constraint
        v = sorted(x for _, x in h); return v[int(self.rh_quantile * (len(v) - 1))] * 1.05

    def _allocate(self, eng, t):
        W = eng.w
        trs = [tr for tr in eng.active if tr.stream is None and tr.start <= t and tr.size - tr.got > 1e-6]
        if not trs: return {}, 0
        fr = getattr(eng, 'flow_rate', {})
        rate_by = defaultdict(lambda: defaultdict(float))
        for (q, kk), v in fr.items(): rate_by[q][kk[0]] += v
        lens = RH_PERIODS; ends = np.cumsum(lens); K = len(lens)
        cols = [(i, c, p) for i in range(len(trs)) for c in W.cdns for p in range(K)]
        col_of = {k: j for j, k in enumerate(cols)}
        nv = len(cols) + len(trs)
        cost = np.zeros(nv); ub = np.full(nv, np.inf)
        rows, cs, vs, b = [], [], [], []
        def add(entries, rhs):
            r = len(b)
            for col, v in entries: rows.append(r); cs.append(col); vs.append(v)
            b.append(rhs)
        for j, (i, c, p) in enumerate(cols):
            tr = trs[i]
            cost[j] = P.per_mib(W.price[c])
            ub[j] = max(tr.est.get(('cdn', c), 4.), .05) * lens[p] * 1.2
        nonc = []
        for i, tr in enumerate(trs):
            left = tr.size - tr.got
            other = sum(v for k, v in rate_by[tr.q.id].items() if k != 'cdn'); nonc.append(other)
            jl = len(cols) + i
            cost[jl] = (self.rh_pen if tr.q.urgent else self.rh_bg_pen) * P.per_mib(W.price['premium'])
            add([(col_of[(i, c, p)], 1.) for c in W.cdns for p in range(K)], left)
            slack = tr.q.deadline - t
            if slack <= ends[-1]:
                ps = [p for p in range(K) if ends[p] <= max(slack, lens[0])]
                tgt = left - other * max(slack, 0.)
            else:
                ps = list(range(K)); tgt = left * ends[-1] / slack - other * ends[-1]
            if tgt > 0:
                add([(col_of[(i, c, p)], -1.) for c in W.cdns for p in ps] + [(jl, -1.)], -tgt)
        groups = defaultdict(list)
        for j, (i, c, p) in enumerate(cols):
            tr = trs[i]
            groups[('down', tr.hh.id, p)].append(j)
            groups[('agg', tr.isp, p)].append(j)
            groups[('peer', W.peering[(c, tr.isp)], p)].append(j)
        hh_other = defaultdict(float)
        for i, tr in enumerate(trs): hh_other[tr.hh.id] += nonc[i]
        stream_load = defaultdict(float)
        for tr in eng.active:
            if tr.stream is not None: stream_load[tr.isp] += sum(rate_by[tr.q.id].values())
        for (kind, x, p), js in groups.items():
            if kind == 'down':
                capr = max(W.links[W.households[x].down].base - hh_other[x], 0.)
            elif kind == 'agg':
                capr = self._cap_est(W.agg_down[x])
                if not math.isfinite(capr): continue
                capr = max(capr - stream_load[x], 0.)
            else:
                capr = self._cap_est(x)
                if not math.isfinite(capr): continue
            add([(j, 1.) for j in js], capr * lens[p])
        M = sparse.csr_matrix((vs, (rows, cs)), shape=(len(b), nv))
        res = linprog(cost, A_ub=M, b_ub=np.array(b), bounds=np.column_stack([np.zeros(nv), ub]), method='highs')
        self.stats['rh_solves'] += 1
        if res.x is None: self.stats['rh_fail'] += 1; return {}, len(trs)
        x = res.x; dec = {}
        cheapest = min(W.cdns, key=lambda c: W.price[c])
        for i, tr in enumerate(trs):
            r0 = {c: x[col_of[(i, c, 0)]] / lens[0] for c in W.cdns}
            allow = {c for c, v in r0.items() if v > 1e-3} | {cheapest}
            d = {'cdns': allow}
            if self.rh_caps and not tr.q.urgent:
                d['cap'] = max(self.rh_cap_margin * (sum(r0.values()) + nonc[i]), .05); self.stats['rh_caps'] += 1
            self.stats['rh_buy'] += len(allow - {cheapest})
            dec[tr.q.id] = d
        return dec, len(trs) + len(dec)

ARMS['idal_joint[rh]'] = RollingHorizonIdal
