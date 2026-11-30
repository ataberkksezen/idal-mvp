"""Phase 8: clairvoyant oracle on small instances (NETWORK_ARCHITECTURE.md sec. 8).

Time-expanded MILP (HiGHS via scipy.optimize.milp) over the same world the simulator runs:
- slots of DS seconds; variables x[r, s, tau] = MiB delivered to file request r from source s in slot tau;
- sources: each CDN (per-client throughput series, its price), the ISP edge cache (object placed by a
  binary y_o at time 0 = clairvoyant prefetch, fill charged at the budget CDN price, serve at the edge
  price), every other request for the same object as a peer (same household: LAN, always available
  when the household has a gateway cache, else while the holder is online; other households: within
  the object's authorization scope, holder online, holder uplink share), free;
- peer causality: a peer can only send what it has received in earlier slots;
- every shared link (peering, ISP aggregation, edge egress, household down/up/LAN) is a per-slot
  capacity constraint with the world's background-load series;
- met indicators z_r (binary): all bytes before the deadline slot; every request must finish by the
  horizon (u_r >= 0 is unfinished MiB, heavily penalised).
Objective: min cost s.t. sum z >= M (the reliability of the arm being bounded), so the result is the
cheapest schedule with at least that many deadlines met. The fluid model ignores latency, setup,
timeouts, piece granularity and estimation error, so it is optimistic: (simulated cost - oracle cost)
is an UPPER bound on what any delivery system could save at that reliability.

Variant 'static' adds, for every link shared by several households, a fixed per-household share of
its capacity proportional to the household's access rate (no dynamic coordination of shared links,
every other mechanism and clairvoyance kept). static - joint = the value of shared-link coordination
(capability gap G3) under perfect information.

Not modelled (stated): streams (oracle worlds are file-only), mobile interfaces, chunk overlap between
model versions (no cross-version dedup; conservative for the oracle), storage cost of placements.
"""
import math, sys, time
from collections import defaultdict
import numpy as np
from scipy import sparse
from scipy.optimize import milp, LinearConstraint, Bounds
from . import params as P
from .engine import _eff, LAT, CONC, PIECE

DSLOT = [2.]        # fine slot length (s) while urgent deadlines are possible (arrivals + FINE_TAIL_S);
                    # the design's 10 s rounded short urgent deadlines away
COARSE_S = 30.      # slot length afterwards (background drain)
FINE_TAIL_S = 1800.
import bisect
UNFIN_PEN = 10.     # USD per MiB unfinished (forces completion when feasible)

def file_world(w):
    """Copy of world w with the streaming requests removed (oracle and the compared arms both use it)."""
    import copy
    w2 = copy.copy(w); w2.requests = [q for q in w.requests if q.kind == 'file']
    return w2

def _slot_mean(fn, k0, k1):
    return sum(fn(k) for k in range(k0, k1)) / max(1, k1 - k0)

def build(w, horizon_s, variant='joint', ds=None):
    DS = ds or DSLOT[0]
    W = w
    t_fine = W.t_arrive + FINE_TAIL_S; edges = [0.]
    while edges[-1] < horizon_s:
        edges.append(edges[-1] + (DS if edges[-1] < t_fine else COARSE_S))
    T0 = edges[:-1]; T1 = edges[1:]
    reqs = [q for q in W.requests if q.kind == "file"]
    S = len(T0)
    kslot = lambda tau: (int(T0[tau]), max(int(T1[tau]), int(T0[tau]) + 1))
    L = lambda tau: T1[tau] - T0[tau]
    lc = {}
    def cap(l, tau):
        key = (l, tau)
        if key not in lc: lc[key] = _slot_mean(W.links[l].cap, *kslot(tau)) * L(tau)
        return lc[key]
    cols = []          # (r index, source tuple, tau, price, ub)
    col_paths = []     # links crossed (with multiplicity) per column
    src_of = defaultdict(list)       # r -> list of col idx
    by_req_src = defaultdict(list)   # (r, src) -> [(tau, col)]
    hh_of = lambda q: W.households[W.devices[q.dev].hh]
    edge_on = [W.edge_cache_mib[i] > 0 for i in range(W.n_isp)]
    objs_r = defaultdict(list)
    for i, q in enumerate(reqs): objs_r[q.obj].append(i)
    for i, q in enumerate(reqs):
        hh = hh_of(q); o = W.objs[q.obj]; a = max(0, bisect.bisect_right(T0, q.t) - 1)
        srcs = []
        for c in W.cdns:
            base, ser = W.cdn_flow[(c, hh.region)]
            fn = lambda k, b=base, s=ser: _eff(b * s[min(k, len(s) - 1)], LAT['cdn'], CONC['cdn'], PIECE['cdn'])
            srcs.append((('cdn', c), P.per_mib(W.price[c]), ((W.peering[(c, hh.isp)], 1), (W.agg_down[hh.isp], 1), (hh.down, 1), (hh.lan, 1)), fn, None))
        if edge_on[hh.isp]:
            srcs.append((('edge', hh.isp), P.per_mib(W.price['edge']), ((W.edge_out[hh.isp], 1), (hh.down, 1), (hh.lan, 1)), None, None))
            # pull-through copy (in-path cache, as the simulator's pull-through arms): free fill, but it can
            # only hold what has already passed through this ISP from a CDN
            srcs.append((('edgept', hh.isp), P.per_mib(W.price['edge']), ((W.edge_out[hh.isp], 1), (hh.down, 1), (hh.lan, 1)), None, None))
        for j in objs_r[q.obj]:
            if j == i: continue
            q2 = reqs[j]; d2 = W.devices[q2.dev]; h2 = W.households[d2.hh]
            if h2.id == hh.id:
                srcs.append((('peer', j), 0., ((hh.lan, 2),), None, ('lan', j, d2, h2.gw_cache_mib > 0)))
                continue
            if o.scope == 'household' or (o.scope == 'isp' and h2.isp != hh.isp): continue
            up = W.links[h2.up].base * d2.up_share
            lat = LAT['peer'] * (2. if h2.isp != hh.isp else 1.)
            fn = lambda k, u=up, l=lat: _eff(u, l, CONC['peer'], PIECE['peer'])
            path = ((h2.up, 1), (hh.down, 1), (hh.lan, 1)) if h2.isp == hh.isp else \
                   ((h2.up, 1), (W.agg_up[h2.isp], 1), (W.agg_down[hh.isp], 1), (hh.down, 1), (hh.lan, 1))
            srcs.append((('peer', j), 0., path, fn, ('wan', j, d2, False)))
        for skey, price, path, fn, peer in srcs:
            for tau in range(a, S):
                k0, k1 = kslot(tau)
                ub = _slot_mean(fn, k0, k1) * L(tau) if fn is not None else math.inf
                if tau == a: ub *= max(0., T1[tau] - q.t) / L(tau)               # arrival inside the slot
                if peer is not None and not peer[3]:          # holder must be online (majority of the slot)
                    mid = (k0 + k1) / 2.
                    if not peer[2].is_online(mid): ub = 0.
                if ub <= 1e-9: continue
                ci = len(cols); cols.append((i, skey, tau, price, ub)); col_paths.append(path)
                src_of[i].append(ci); by_req_src[(i, skey)].append((tau, ci))
    nx = len(cols)
    # extra variables: z_r (binary met), u_r (unfinished MiB), y_(isp,o) (binary placement), cumulative helpers
    R = len(reqs)
    iz = nx; iu = nx + R
    place = sorted({(W.households[W.devices[q.dev].hh].isp, q.obj) for q in reqs if edge_on[W.households[W.devices[q.dev].hh].isp]})
    iy = iu + R; ny = len(place); yidx = {p: iy + n for n, p in enumerate(place)}
    # cumulative helpers for peer causality: Rc[j, tau] = MiB received by j up to and including tau;
    # Sc[(i, j), n] = MiB sent by peer j to i up to its n-th slot
    pairs = sorted(k for k in by_req_src if k[1][0] == 'peer')
    # peer-connected components of requests (union-find): content inside a component can only
    # come from outside it (CDN/edge); peers merely copy it
    par = list(range(len(reqs)))
    def find(x):
        while par[x] != x: par[x] = par[par[x]]; x = par[x]
        return x
    for (i, skey) in pairs: par[find(i)] = find(skey[1])
    comp = defaultdict(list)
    for i in range(len(reqs)): comp[find(i)].append(i)
    comps = [m for m in comp.values() if len(m) > 1]
    need_j = sorted({i for m in comps for i in m})
    ir = iy + ny; Ridx = {}
    for j in need_j:
        for tau in range(S): Ridx[(j, tau)] = ir + len(Ridx)
    isx = ir + len(Ridx); Sidx = {}
    for k in pairs:
        for n in range(len(by_req_src[k])): Sidx[(k, n)] = isx + len(Sidx)
    iE = isx + len(Sidx); Eidx = {}
    for n, m in enumerate(comps):
        for tau in range(S): Eidx[(n, tau)] = iE + len(Eidx)
    # pull-through helpers: C[(isp, obj), tau] = CDN MiB of obj into the ISP so far; EP[(i, n)] = cumulative
    # pull-through MiB to request i up to its n-th slot
    ept = sorted(k for k in by_req_src if k[1][0] == 'edgept')
    io = sorted({(k[1][1], reqs[k[0]].obj) for k in ept})
    iC = iE + len(Eidx); Cidx = {}
    for key in io:
        for tau in range(S): Cidx[(key, tau)] = iC + len(Cidx)
    iP = iC + len(Cidx); EPidx = {}
    for k in ept:
        for n in range(len(by_req_src[k])): EPidx[(k, n)] = iP + len(EPidx)
    nvar = iP + len(EPidx)
    c = np.zeros(nvar); lb = np.zeros(nvar); ub = np.full(nvar, np.inf); integ = np.zeros(nvar)
    for ci, (i, skey, tau, price, u) in enumerate(cols): c[ci] = price; ub[ci] = u
    sizes = np.array([W.objs[q.obj].size for q in reqs])
    c[iu:iu + R] = UNFIN_PEN; ub[iu:iu + R] = sizes
    ub[iz:iz + R] = 1; integ[iz:iz + R] = 1
    for (isp, oid), v in yidx.items():
        c[v] = W.objs[oid].size * P.per_mib(W.price['budget']); ub[v] = 1; integ[v] = 1
    rows, cs, vs, lo, hi = [], [], [], [], []
    def row(entries, l, h):
        r = len(lo)
        for col, val in entries: rows.append(r); cs.append(col); vs.append(val)
        lo.append(l); hi.append(h); return r
    # delivery: sum x + u = size
    for i in range(R):
        row([(ci, 1.) for ci in src_of[i]] + [(iu + i, 1.)], sizes[i], sizes[i])
    # met: sum_{tau < dl} x - size z >= 0
    for i, q in enumerate(reqs):
        dl = bisect.bisect_right(T1, q.deadline + 1e-9)     # slots wholly before the deadline
        fr = (q.deadline - T0[dl]) / L(dl) if dl < S and q.deadline > T0[dl] else 0.   # part of the deadline slot
        row([(ci, 1.) for ci in src_of[i] if cols[ci][2] < dl] + [(ci, fr) for ci in src_of[i] if cols[ci][2] == dl and fr > 0]
            + [(iz + i, -sizes[i])], 0., np.inf)
    # link capacities
    users = defaultdict(list)
    for ci, path in enumerate(col_paths):
        for l, m in path: users[(l, cols[ci][2])].append((ci, float(m)))
    for (l, tau), ent in users.items():
        row(ent, -np.inf, cap(l, tau))
    # static shares (no coordination of shared links)
    if variant == 'static':
        acc = {h.id: W.links[h.down].base for h in W.households}
        hh_on = defaultdict(set)
        for ci, path in enumerate(col_paths):
            h = W.households[W.devices[reqs[cols[ci][0]].dev].hh].id
            for l, m in path: hh_on[l].add(h)
        for (l, tau), ent in users.items():
            hs = hh_on[l]
            if len(hs) < 2: continue
            tot = sum(acc[h] for h in hs); per = defaultdict(list)
            for ci, m in ent: per[W.households[W.devices[reqs[cols[ci][0]].dev].hh].id].append((ci, m))
            for h, e2 in per.items(): row(e2, -np.inf, cap(l, tau) * acc[h] / tot)
    # edge placement: x_edge <= ub * y ; storage capacity per isp
    for ci, (i, skey, tau, price, u) in enumerate(cols):
        if skey[0] == 'edge':
            q = reqs[i]; v = yidx[(skey[1], q.obj)]
            row([(ci, 1.), (v, -min(u, sizes[i]))], -np.inf, 0.)
    for isp in range(W.n_isp):
        ent = [(v, W.objs[oid].size) for (ii, oid), v in yidx.items() if ii == isp]
        if ent: row(ent, -np.inf, W.edge_cache_mib[isp])
    # peer causality via cumulative helpers
    recv = defaultdict(lambda: defaultdict(list))         # j -> tau -> cols
    for ci, (i, skey, tau, price, u) in enumerate(cols): recv[i][tau].append(ci)
    for j in need_j:
        for tau in range(S):
            ent = [(Ridx[(j, tau)], 1.)] + [(cc, -1.) for cc in recv[j].get(tau, ())]
            if tau > 0: ent.append((Ridx[(j, tau - 1)], -1.))
            row(ent, 0., 0.)
    for k in pairs:
        j = k[1][1]; lst = sorted(by_req_src[k])
        for n, (tau, ci) in enumerate(lst):
            ent = [(Sidx[(k, n)], 1.), (ci, -1.)]
            if n > 0: ent.append((Sidx[(k, n - 1)], -1.))
            row(ent, 0., 0.)
            if tau == 0: row([(Sidx[(k, n)], 1.)], -np.inf, 0.)
            else: row([(Sidx[(k, n)], 1.), (Ridx[(j, tau - 1)], -1.)], -np.inf, 0.)
    # distinct content: R_i(tau) <= E_comp(tau) = external (CDN + edge) bytes into the component so far
    for n, m in enumerate(comps):
        for tau in range(S):
            ent = [(Eidx[(n, tau)], 1.)] + [(cc, -1.) for i in m for cc in recv[i].get(tau, ()) if cols[cc][1][0] in ('cdn', 'edge', 'edgept')]
            if tau > 0: ent.append((Eidx[(n, tau - 1)], -1.))
            row(ent, 0., 0.)
            for i in m: row([(Ridx[(i, tau)], 1.), (Eidx[(n, tau)], -1.)], -np.inf, 0.)
    cdn_in = defaultdict(lambda: defaultdict(list)); io_set = set(io)   # (isp, obj) -> tau -> CDN cols
    for ci, (i, skey, tau, price, u) in enumerate(cols):
        if skey[0] == 'cdn':
            isp = W.households[W.devices[reqs[i].dev].hh].isp
            if (isp, reqs[i].obj) in io_set: cdn_in[(isp, reqs[i].obj)][tau].append(ci)
    for key in io:
        for tau in range(S):
            ent = [(Cidx[(key, tau)], 1.)] + [(cc, -1.) for cc in cdn_in[key].get(tau, ())]
            if tau > 0: ent.append((Cidx[(key, tau - 1)], -1.))
            row(ent, 0., 0.)
    for k in ept:
        key = (k[1][1], reqs[k[0]].obj); lst = sorted(by_req_src[k])
        for n, (tau, ci) in enumerate(lst):
            ent = [(EPidx[(k, n)], 1.), (ci, -1.)]
            if n > 0: ent.append((EPidx[(k, n - 1)], -1.))
            row(ent, 0., 0.)
            if tau == 0: row([(EPidx[(k, n)], 1.)], -np.inf, 0.)
            else: row([(EPidx[(k, n)], 1.), (Cidx[(key, tau - 1)], -1.)], -np.inf, 0.)
    A = sparse.csr_matrix((vs, (rows, cs)), shape=(len(lo), nvar))
    meta = dict(ds=DS, n_slots=S, reqs=reqs, cols=cols, iz=iz, iu=iu, R=R, nvar=nvar, S=S, sizes=sizes, yidx=yidx)
    return c, A, np.array(lo), np.array(hi), lb, ub, integ, meta

def solve(w, horizon_s, min_met, variant='joint', time_limit=900., mip_gap=1e-3):
    c, A, lo, hi, lb, ub, integ, m = build(w, horizon_s, variant)
    cons = [LinearConstraint(A, lo, hi)]
    if min_met is not None:
        e = np.zeros(m['nvar']); e[m['iz']:m['iz'] + m['R']] = 1
        cons.append(LinearConstraint(e.reshape(1, -1), min_met, np.inf))
    t0 = time.time()
    res = milp(c, constraints=cons, integrality=integ, bounds=Bounds(lb, ub),
               options=dict(time_limit=time_limit, mip_rel_gap=mip_gap, disp=False))
    out = dict(status=res.status, msg=res.message, wall_s=time.time() - t0, nvar=m['nvar'], nrow=A.shape[0])
    if res.x is None: return out
    x = res.x
    unfin = float(x[m['iu']:m['iu'] + m['R']].sum())
    met = int(round(x[m['iz']:m['iz'] + m['R']].sum()))
    cost = float(c @ x) - UNFIN_PEN * unfin + unfin * P.per_mib(w.price['budget'])   # unfinished: cheapest CDN
    by = defaultdict(float)
    for ci, (i, skey, tau, price, u) in enumerate(m['cols']): by[skey[0]] += x[ci] * price
    by['fill'] = float(sum(c[v] * x[v] for v in m['yidx'].values()))
    out.update(cost=cost, met=met, unfinished_mib=unfin, by=dict(by), mip_gap=getattr(res, 'mip_gap', None),
               bound=float(getattr(res, 'mip_dual_bound', float('nan')) or float('nan')) - UNFIN_PEN * unfin)
    return out

def max_met(w, horizon_s, variant='joint', time_limit=300.):
    """Maximum number of deadlines any schedule can meet (cost ignored)."""
    c, A, lo, hi, lb, ub, integ, m = build(w, horizon_s, variant)
    c2 = np.zeros_like(c); c2[m['iz']:m['iz'] + m['R']] = -1.; c2[m['iu']:m['iu'] + m['R']] = 1e-3
    res = milp(c2, constraints=[LinearConstraint(A, lo, hi)], integrality=integ, bounds=Bounds(lb, ub),
               options=dict(time_limit=time_limit, mip_rel_gap=1e-4, disp=False))
    return None if res.x is None else int(round(res.x[m['iz']:m['iz'] + m['R']].sum()))
