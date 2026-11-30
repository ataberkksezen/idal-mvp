"""Flow-level, slotted simulator of a population acquiring content over shared links.

Model (NETWORK_ARCHITECTURE.md sec. 2):
- Time advances in slots of world.dt seconds; idle stretches with no active transfer are skipped.
- Every active transfer opens at most one flow per source. A flow follows a path of links
  (with multiplicity: a relay over Wi-Fi crosses the LAN twice). Each slot the flows get rates
  from weighted max-min fair sharing of link capacities (progressive filling), capped per flow
  by the source's per-client throughput, the source's remaining available bytes, the flow's
  quota from the planner and the bytes still needed. Weighted max-min is the standard fluid model
  of competing TCP flows; it is an assumption checked by the calibration gate (calibrate.py).
- A new flow spends latency (+ connection setup when cold) before its first byte; keep-alive
  connections stay warm for WARM_S after last use.
- Planner (the individual acquisition engine): every PLAN_S, each transfer re-plans from its own
  observed per-source goodput (EWMA; no ground truth). 'lpmpc' solves the fluid cost LP over the
  remaining bytes and time to deadline, which for independent per-source capacities is a
  fractional knapsack solved exactly by price order; the cheapest source may always fetch; if
  the plan is infeasible every source fetches (as policies.LpMpc).
- Every byte sent is priced, including bytes discarded by integrity checks and bytes lost when
  a serving peer leaves. Peer pieces are verified (SHA-256 per 1 MiB piece, DO-like).
- Arms may postpone the start of non-urgent requests and set flow weights (coordination). Data
  never passes through a coordinator; coordination costs are charged per message.
Nothing here is visible to planners except their own flows' outcomes and the source list that
discovery returns.
"""
import math, time as _time
from collections import Counter, OrderedDict, defaultdict
import numpy as np
from scipy import sparse
from . import params as P
from ..population import Cache

EPS = 1e-9
WARM_S = 60.; PLAN_S = 2.; EWMA = .3
PRIOR = {'cdn': 4., 'edge': 4., 'gw': 20., 'peer': .5, 'lanpeer': 5., 'mob': 1.}
LAT = {'cdn': .03, 'edge': .01, 'gw': .002, 'peer': .08, 'lanpeer': .005, 'mob': .05}
SETUP = {'cdn': .1, 'edge': .05, 'gw': .0, 'peer': .8, 'lanpeer': .05, 'mob': .15}   # TLS / ICE+DTLS
# Request pipelining: a source served over `conc` connections, each issuing one request per
# piece and waiting `lat` before its first byte, delivers rate x _eff(): goodput / (1 + lat x
# goodput / (conc x piece)). HTTP range requests to CDNs/caches use large pieces; peers use 1 MiB
# hashed pieces (DO-like) with a few pipelined requests.
CONC = {'cdn': 4, 'edge': 4, 'gw': 4, 'peer': 4, 'lanpeer': 4, 'mob': 4}
PIECE = {'cdn': 8., 'edge': 8., 'gw': 8., 'peer': 1., 'lanpeer': 1., 'mob': 8.}
def _eff(rate, lat, conc, piece):
    return rate / (1. + lat * rate / (conc * piece)) if rate > 0 else 0.
LOST_ON_LEAVE_MIB = .5
K_PEERS = 6                # active peer sources per transfer
MAX_PARTIAL = 4            # partial holders tracked per transfer (2^4 = 16 holder patterns)
EDGE_FILL_MIB_S = 120.     # ~1 Gbit/s edge fill from the CDN (assumption)      # half a 1 MiB piece in flight is wasted when a serving peer leaves

# --- rate allocation -----------------------------------------------------------------------------
def allocate(paths, weights, caps, link_cap):
    """Weighted max-min fair rates by progressive filling.
    paths: list of lists of (link_id, multiplicity); weights, caps: per flow; link_cap: dict link->MiB/s."""
    F = len(paths)
    if F == 0: return np.zeros(0)
    li = {}; rows = []; cols = []; vals = []
    for f, p in enumerate(paths):
        for l, m in p:
            i = li.get(l)
            if i is None: i = li[l] = len(li)
            rows.append(i); cols.append(f); vals.append(float(m))
    rows = np.asarray(rows); cols = np.asarray(cols); vals = np.asarray(vals); L = len(li)
    rem = np.array([link_cap[l] for l in li], dtype=float)
    w = np.asarray(weights, dtype=float); cap = np.asarray(caps, dtype=float)
    rate = np.zeros(F); active = (cap > EPS) & (w > 0)
    fin = np.isfinite(rem)
    for _ in range(L + F + 1):
        if not active.any(): break
        load = np.bincount(rows, weights=vals * (w * active)[cols], minlength=L)
        with np.errstate(divide='ignore', invalid='ignore'):
            dl = np.where(load > EPS, rem / load, np.inf)
            df = np.where(active, (cap - rate) / w, np.inf)
        d = min(dl.min(initial=np.inf), df.min(initial=np.inf))
        if not np.isfinite(d): break
        d = max(d, 0.)
        rate += w * d * active; rem = rem - load * d
        sat = fin & (rem <= 1e-9 * (1 + np.abs(np.where(fin, rem, 0.)))) & (load > EPS)   # infinite links never saturate
        hit = np.bincount(cols, weights=sat[rows].astype(float), minlength=F) > 0
        active &= ~hit & (rate < cap - 1e-9)
    return rate

def _min_cost_assign(pats, order, cap, holds):
    """Exact solution of the planning LP  min sum_s price_s x_s  s.t. each pattern's bytes are
    covered by sources holding it, x_s <= cap_s. The cost depends only on the source, so the
    feasible source totals form a polymatroid and the greedy (cheapest source first, each taking
    as much as an augmenting-path max-flow allows) is optimal. Returns {(pattern, key): MiB}, or
    None if the patterns cannot all be covered (LP infeasible)."""
    P = [p for p, _ in pats]; need = {p: m for p, m in pats}
    flow = {}                                             # (p, key) -> MiB
    left = dict(need)                                     # pattern residual to sink
    srcs = sorted(order, key=lambda s: (s.price, s.key))
    held = {s.key: [p for p in P if holds(s.key, p)] for s in srcs}
    for s in srcs:
        r = cap[s.key]
        while r > 1e-9:
            # BFS: source s -> pattern -> (reverse edge) other source -> pattern ... -> pattern with residual
            prev = {}; frontier = [('s', s.key)]; seen_s = {s.key}; seen_p = set(); end = None
            while frontier and end is None:
                nxt = []
                for kind, node in frontier:
                    for p in held[node]:
                        if p in seen_p: continue
                        seen_p.add(p); prev[('p', p)] = ('s', node)
                        if left[p] > 1e-9: end = p; break
                        for (fp, fk), v in flow.items():
                            if fp == p and v > 1e-9 and fk not in seen_s:
                                seen_s.add(fk); prev[('s', fk)] = ('p', p); nxt.append(('s', fk))
                    if end is not None: break
                frontier = nxt
            if end is None: break
            # bottleneck along the path
            path = []; node = ('p', end)
            while node != ('s', s.key):
                pr = prev[node]; path.append((pr, node)); node = pr
            b = min(r, left[end])
            for (u, v) in path:
                if u[0] == 'p': b = min(b, flow[(u[1], v[1])])     # reverse edge: undo some of v's flow on u
            for (u, v) in path:
                if u[0] == 's': flow[(v[1], u[1])] = flow.get((v[1], u[1]), 0.) + b
                else: flow[(u[1], v[1])] -= b
            left[end] -= b; r -= b
    if sum(left.values()) > 1e-6: return None
    return {kk: v for kk, v in flow.items() if v > 1e-9}

# --- arm configuration ---------------------------------------------------------------------------
class Arm:
    """Which resources a delivery method uses and how it plans. Subclasses (arms.py) override hooks."""
    name = 'base'
    cdn_set = 'all'          # all | cheapest | one (cdn_only picks one per request)
    edge = False; gw = False; peers = False; lan_reuse = False; mobile = False
    p2p_fee = False; cache_policy = 'lru'; planner = 'lpmpc'; safety = 1.15; peer_derate = .5
    aware = True             # deadline-aware transfer features (adaptive timeouts, endgame duplicates), as Policy.aware
    pull_through = False     # every CDN byte passes the edge cache (misses fill it; edge serve billed per edge_bill)
    edge_bill = None         # None: world feature 'edge_bill', else params.EDGE_BILL ('hits' | 'all')
    # Bottleneck-aware capacity purchasing (marginal capacity estimation before buying a source
    # dearer than the cheapest CDN): None (off) | 'perfect' (diagnostic: counterfactual rate
    # allocation with the true link capacities and every other flow) | 'deploy' (receiver-side
    # estimate from the transfer's own per-source goodput and the device's history; probing).
    price_override = None    # cost-only reference arms: {price key: USD/GB} replacing the world's prices
    free_cls = ()            # object classes delivered free of egress (public model hosting reference)
    catalogue_storage = False  # charge storage of the whole catalogue for the horizon (zero-egress reference)
    coop = False             # cooperative edge caching: hash-partitioned across the region's edges
    gw_mode = None           # gateway study: None (direct) | 'forward' (routed hop) | 'proxy' (application proxy relays over the LAN)
    ba = None; ba_theta = .25; ba_alpha = .4; ba_probe_s = 60.; ba_hopeless = False; ba_ref = 'telemetry'
    def order_key(self, s): return (s.price, s.key)                 # source preference for the planner
    def start_time(self, eng, q): return q.t
    def weight(self, eng, tr): return 1.
    def filter(self, eng, tr, srcs, t): return srcs   # drop sources the method would not use now
    def on_slot(self, eng, t): pass          # coordination hook (coordinators)
    def rate_cap(self, eng, tr, t): return math.inf   # coordinator rate reservation for a transfer (MiB/s)
    def control_messages(self, eng): return 0

# --- transfer state ------------------------------------------------------------------------------
class Transfer:
    __slots__ = ('q', 'obj', 'size', 'got', 'start', 'done_t', 'est', 'quota', 'srcs', 'next_plan', 'flows',
                 'by_src', 'stream', 'hh', 'isp', 'dev', 'weight', 'all_in', 'paid', 'agg', 'agg_n', 'aggh', 'pat', 'partial', 'alloc', 'free', 'dup', 'blocked', 'nh',
                 'probe', 'nobs')
    def __init__(self, q, obj, start, dev, hh):
        self.q = q; self.obj = obj; self.size = obj.size; self.got = 0.; self.start = start; self.done_t = None
        self.est = {}; self.quota = {}; self.srcs = {}; self.next_plan = start; self.flows = {}; self.by_src = Counter()
        self.stream = None; self.dev = dev; self.hh = hh; self.isp = hh.isp; self.weight = 1.; self.all_in = False; self.paid = 0.
        self.agg = None; self.agg_n = 0; self.aggh = []   # observed total goodput (recent plan-period values)
        self.pat = None; self.partial = set(); self.alloc = {}; self.free = {}   # files: holder patterns; plan
        self.dup = None; self.blocked = {}                   # endgame duplicate (dup key, original key); blocked until
        self.nh = None                                       # cache: pattern -> number of discovered holders
        self.probe = {}; self.nobs = Counter()               # bottleneck-aware: next probe time; credited pieces per source

class Stream:
    __slots__ = ('title', 'rung', 'buffer', 'pos_dl', 'played', 'playing', 't_play', 'stall', 'segs', 'seg_left',
                 'rung_bytes', 'watch')
    def __init__(self, title, watch):
        self.title = title; self.rung = 0; self.buffer = 0.; self.pos_dl = 0.; self.played = 0.; self.playing = False
        self.t_play = None; self.stall = 0.; self.segs = []; self.seg_left = P.SEG_S; self.rung_bytes = Counter(); self.watch = watch

class Src:
    """A discovered source for one transfer."""
    __slots__ = ('key', 'cls', 'price', 'path', 'cap_fn', 'avail', 'ext', 'comp', 'holder')
    def __init__(self, key, cls, price, path, cap_fn, avail, ext, comp, holder=None):
        self.key = key; self.cls = cls; self.price = price; self.path = path; self.cap_fn = cap_fn
        self.avail = avail; self.ext = ext; self.comp = comp; self.holder = holder

class Flow:
    """One source of one transfer. Files: `res` = bytes reserved for in-flight pieces (taken out of
    the holder patterns at request time, as LpMpc takes chunks out of `missing`), `prog` = bytes
    of those pieces delivered but not yet credited, `rp` = reserved bytes per pattern (returned to
    the pool if the pieces fail), `last` = time of the last completed piece (timeout clock)."""
    __slots__ = ('src', 'ready', 'bytes', 'res', 'prog', 'rp', 'last', 'dup_of', 'lastc')
    def __init__(self, src, ready):
        self.src = src; self.ready = ready; self.bytes = 0.; self.res = 0.; self.prog = 0.; self.rp = {}
        self.last = ready; self.dup_of = None; self.lastc = None   # lastc: request-time clock for estimates

# --- engine --------------------------------------------------------------------------------------
class Engine:
    def __init__(self, world, arm, verify=True, corrupt=None, plan_s=PLAN_S):
        if arm.price_override:
            import copy
            world = copy.copy(world); world.price = {**world.price, **arm.price_override}
        self.w = world; self.arm = arm; self.verify = verify; self.corrupt = corrupt or {}; self.plan_s = plan_s
        W = world
        self.cost = Counter(); self.bytes = Counter(); self.ext_mib = 0.; self.net_mib = 0.; self.lan_mib = 0.
        self.integrity = Counter(); self.waste = Counter(); self.dup_count = 0; self.ctrl_msgs = 0; self.cpu_s = Counter(); self.energy_j = 0.
        self.held = [OrderedDict() for _ in W.devices]; self.used = [0.] * len(W.devices)
        self.holders = defaultdict(set)           # obj id -> devices holding (part of) it
        self.spos = defaultdict(dict)              # title -> dev -> (position s, Counter rung->seconds)
        fill_cdn = P.per_mib(W.price['budget'])
        self.gwc = [Cache(arm.cache_policy, h.gw_cache_mib, 0.) if (arm.gw and h.gw_cache_mib > 0) else None for h in W.households]
        self.edc = [Cache(arm.cache_policy, c, fill_cdn) if (arm.edge and c > 0) else None for c in W.edge_cache_mib]
        self.cache_mib_s = 0.                      # integral of cached MiB x seconds (storage cost)
        self.edge_ready = {}                       # (isp, obj) -> time a coordinator-placed copy is filled
        self.coord_cpu_s = 0.                      # coordinator compute (process time), priced
        self.warm = {}                             # (dev, src key) -> last use time
        self.titles = defaultdict(dict)
        for o in W.objs:
            if o.cls == 'stream': self.titles[o.family_id][o.rung] = o
        self.rows = []; self.active = []; self.wall = 0.
        # Timeouts: 'stall' (no bytes for the timeout period; HTTP clients over shared links) by
        # default; 'completion' (a piece must complete in time; sim.py semantics) in calibration.
        self.stall_timeouts = W.features.get('timeout_mode', 'stall') == 'stall'
        self.lat = {('cdn', c): v for c, v in W.features.get('src_lat', {}).items()}
        self.setup = {('cdn', c): v for c, v in W.features.get('src_setup', {}).items()}
        self.edge_bill = arm.edge_bill or W.features.get('edge_bill', P.EDGE_BILL)
        self._slot = None                          # last slot's rate allocation (perfect-knowledge estimator only)
        self.exp = {}                              # (device, source key) -> best goodput this device has seen
        self.ba_stats = Counter()
        self.cdn_ts = Counter()                    # (cdn, 5-min bucket) -> MiB, for re-pricing under other structures
        # Distinct content per sharing group: peers only copy what entered the group from outside
        # (CDN, edge, mobile). Without this cap the independent-piece-set approximation lets two
        # devices pump pieces back and forth and create content (bug found 2026-11-29).
        self.ingress = Counter()                   # (object id, group) -> MiB that entered the group

    # -- discovery ------------------------------------------------------------------------------
    def _cdn_src(self, tr, c, k):
        W = self.w; hh = tr.hh; base, ser = W.cdn_flow[(c, hh.region)]
        gm = self.arm.gw_mode                                 # gateway study: how the household box handles HTTP
        path = ((W.peering[(c, hh.isp)], 1), (W.agg_down[hh.isp], 1), (hh.down, 1), (hh.lan, 2 if gm == 'proxy' else 1))
        av = W.features.get('cdn_avail')                      # calibration worlds: partial holders
        avail = math.inf if av is None else av[c] * (tr.size - tr.got)
        lat = W.features.get('src_lat', {}).get(c, LAT['cdn']); conc = W.features.get('src_conc', {}).get(c, CONC['cdn'])
        if gm == 'forward': lat += .002                         # one more routed hop
        elif gm == 'proxy': lat += .005                         # proxy: extra hop + request relay
        piece = W.features.get('piece_mib', PIECE['cdn'])
        price = 0. if tr.obj.cls in self.arm.free_cls else P.per_mib(W.price[c])
        return Src(('cdn', c), 'cdn', price, path,
                   lambda k, b=base, s=ser, l=lat, n=conc, p=piece, f=W.dt / W.res: _eff(b * s[min(int(k * f + 1e-9), len(s) - 1)], l, n, p),
                   avail, True, 'cdn_' + c)

    def discover(self, tr, t, k):
        W = self.w; arm = self.arm; hh = tr.hh; o = tr.obj; out = []
        cd = W.cdns if arm.cdn_set == 'all' else ((min(W.cdns, key=lambda c: W.price[c]),) if arm.cdn_set == 'cheapest' else (self._pick_one(tr),))
        for c in cd: out.append(self._cdn_src(tr, c, k))
        need = tr.size - tr.got
        if arm.gw and self.gwc[hh.id] is not None:
            a = self._cached(self.gwc[hh.id], tr)
            if a > EPS: out.append(Src(('gw', hh.id), 'gw', 0., ((hh.lan, 1),), None, a, False, 'gw'))
        if arm.edge and arm.coop:
            e = self._owner_edge(hh, o)
            if e is not None and e != hh.isp:
                a = self._cached(self.edc[e], tr)
                if self.edge_ready.get((e, o.id), 0.) > t: a = 0.
                if a > EPS: out.append(Src(('edge', e), 'edge', P.per_mib(W.price['edge']),
                                           ((W.edge_out[e], 1), (W.agg_down[hh.isp], 1), (hh.down, 1), (hh.lan, 1)), None, a, False, 'edge'))
        if arm.edge and self.edc[hh.isp] is not None and (not arm.coop or self._owner_edge(hh, o) == hh.isp):
            a = self._cached(self.edc[hh.isp], tr)
            if self.edge_ready.get((hh.isp, o.id), 0.) > t: a = 0.          # placed copy still filling
            if a > EPS: out.append(Src(('edge', hh.isp), 'edge', P.per_mib(W.price['edge']),
                                       ((W.edge_out[hh.isp], 1), (hh.down, 1), (hh.lan, 1)), None, a, False, 'edge'))
        if arm.peers or arm.lan_reuse:
            for d2 in self._peer_candidates(tr, t):
                dv = W.devices[d2]; h2 = W.households[dv.hh]
                a = self._peer_avail(tr, d2)
                if a <= EPS: continue
                up = W.links[h2.up].base * dv.up_share
                if h2.id == hh.id:
                    out.append(Src(('peer', d2), 'lanpeer', 0., ((hh.lan, 2),), None, a, False, 'lanpeer', d2))
                elif arm.peers:
                    if h2.isp == hh.isp: path = ((h2.up, 1), (hh.down, 1), (hh.lan, 1))
                    else: path = ((h2.up, 1), (W.agg_up[h2.isp], 1), (W.agg_down[hh.isp], 1), (hh.down, 1), (hh.lan, 1))
                    fee = P.per_mib(W.price['p2p_fee']) if arm.p2p_fee else 0.
                    lat = LAT['peer'] * (2. if h2.isp != hh.isp else 1.)
                    out.append(Src(('peer', d2), 'peer', fee, path, lambda k, u=up, l=lat: _eff(u, l, CONC['peer'], PIECE['peer']),
                                   a, h2.isp != hh.isp, 'peer', d2))
        if o.cls != 'stream':                      # cap peer/cache supply by the group's distinct content
            g = self._group(tr); room = self.ingress[(o.id, g)]
            if o.prev is not None: room += o.overlap * min(self.ingress[(o.prev, g)], W.objs[o.prev].size)   # chunk dedup
            room = max(0., room - tr.got)
            ps = [x for x in out if x.cls in ('peer', 'lanpeer', 'gw')]
            tot = sum(x.avail for x in ps)
            if tot > room:
                keep = []
                for x in out:
                    if x.cls in ('peer', 'lanpeer', 'gw'):
                        x.avail = x.avail * room / tot if tot > 0 else 0.
                        if x.avail <= EPS: continue
                    keep.append(x)
                out = keep
        if arm.mobile:
            for d2 in hh.devices:
                dv = W.devices[d2]
                if dv.mob is None or not dv.is_online(t) or d2 == tr.dev.id: continue
                c = min(W.cdns, key=lambda c: W.price[c])
                out.append(Src(('mob', d2), 'mob', P.per_mib(W.price[c] + dv.mob_price), ((dv.mob, 1), (hh.lan, 2)),
                               None, math.inf, True, 'mobile', d2))
        return arm.filter(self, tr, out, t)

    def _owner_edge(self, hh, o):
        """Cooperative caching: the region's edges partition the catalogue by object hash."""
        c = [i for i in range(self.w.n_isp) if i // 2 == hh.region and self.edc[i] is not None]
        if not c: return None
        key = o.family_id if o.cls == 'stream' else o.id
        return c[(key * 2654435761) % 2 ** 32 % len(c)]

    def _pick_one(self, tr):
        W = self.w; need = P.mbit(25.)
        ok = [c for c in W.cdns if W.cdn_flow[(c, tr.hh.region)][0] >= need]
        return min(ok or W.cdns, key=lambda c: W.price[c])

    def _cached(self, cache, tr):
        o = tr.obj
        if o.cls == 'stream':
            key = ('s', o.family_id, o.rung)
            if not cache.has(key): return 0.
            held_s = cache.items[key] / self._br(o)
            return max(0., (held_s - tr.stream.pos_dl) * self._br(o))
        if cache.has(o.id): return o.size - tr.got
        if o.prev is not None and cache.has(o.prev): return o.overlap * o.size * (1 - tr.got / o.size)   # chunk dedup
        return 0.

    def _br(self, o):
        return P.mbit(P.LADDER_MBIT[o.rung])

    def _peer_candidates(self, tr, t):
        W = self.w; o = tr.obj; hh = tr.hh; scope = o.scope
        cand = self.spos[o.family_id].keys() if o.cls == 'stream' else (self.holders[o.id] | (self.holders[o.prev] if o.prev is not None else set()))
        out = []
        for d2 in cand:
            if d2 == tr.dev.id: continue
            dv = W.devices[d2]; h2 = W.households[dv.hh]
            if h2.id != hh.id:
                if not self.arm.peers: continue
                if scope == 'household': continue
                if scope == 'isp' and h2.isp != hh.isp: continue
            if not dv.is_online(t): continue
            out.append(d2)
        # Keep K_PEERS active peers (BitTorrent unchokes ~4-8; iteration 5 used 6): same household or
        # site first, then same ISP, then most bytes held.
        if len(out) > K_PEERS:
            def pref(d2):
                h2 = W.households[W.devices[d2].hh]
                held = self.held[d2].get(o.id, 0.) if o.cls != 'stream' else self.spos[o.family_id].get(d2, (0., None))[0]
                return (h2.id != hh.id, h2.isp != hh.isp, -held, d2)
            out = sorted(out, key=pref)[:K_PEERS]
        return out

    def _group(self, tr):
        """The set of devices that can exchange this object's pieces with the requester."""
        sc = tr.obj.scope
        if not self.arm.peers or sc == 'household': return ('h', tr.hh.id)
        if sc == 'isp': return ('i', tr.isp)
        return ('a',)

    def _ingress(self, tr, cls, x):
        if cls in ('cdn', 'edge', 'mob') and tr.stream is None:
            self.ingress[(tr.obj.id, self._group(tr))] += x

    def _peer_avail(self, tr, d2):
        o = tr.obj
        if o.cls == 'stream':
            pos, rs = self.spos[o.family_id].get(d2, (0., Counter()))
            tot = sum(rs.values()) or 1.
            return max(0., pos - tr.stream.pos_dl) * rs[o.rung] / tot * self._br(o)
        h = self.held[d2].get(o.id, 0.)
        a = h * (1 - tr.got / o.size)          # independent random piece sets
        if o.prev is not None: a = max(a, self.held[d2].get(o.prev, 0.) / max(o.size, EPS) * o.overlap * (o.size - tr.got))
        return a

    # -- planning -------------------------------------------------------------------------------
    def plan(self, tr, t, k):
        srcs = self.discover(tr, t, k)
        tr.srcs = {s.key: s for s in srcs}; tr.nh = None
        for key in list(tr.flows):
            if key in tr.srcs: tr.flows[key].src = tr.srcs[key]; tr.flows[key].bytes = 0.
            else: self._fail(tr, key, 'gone')
        for s in srcs:
            if s.key not in tr.est: tr.est[s.key] = PRIOR[s.cls]
        # eligible sources: not blocked after a failure (Policy.decide: t >= blocked[s])
        order = sorted((x for x in srcs if tr.blocked.get(x.key, -1.) <= t), key=self.arm.order_key)
        if tr.agg is not None: tr.aggh = (tr.aggh + [tr.agg])[-5:]
        if tr.stream is not None:
            self._plan_stream(tr, order); return
        self._patterns(tr, srcs)
        order = [x for x in order if x.key in tr.srcs]          # partial sources beyond the tracked set are dropped
        if not order: return
        tr.alloc = {}; tr.free = {}
        need = tr.size - tr.got; T = max(1e-3, tr.q.deadline - t)
        mode = self.arm.planner
        if mode == 'single':
            self._free_all(tr, order[:1]); return
        if mode == 'parallel':
            self._free_all(tr, order); return
        view = self._view(tr, t)
        if mode == 'steer':
            # conventional cost-aware multi-CDN steering: every cache/peer source in parallel, plus ONE
            # CDN - the cheapest whose observed goodput (with the others) meets the deadline rate,
            # else the fastest
            cd = sorted((x for x in order if x.cls == 'cdn'), key=lambda x: (x.price, x.key))
            ot = [x for x in order if x.cls != 'cdn']
            have = sum(view[x.key] for x in ot) / self.arm.safety; req = need / T; pick = None
            for c in cd:
                if have + view[c.key] / self.arm.safety >= req: pick = c; break
            if pick is None and cd: pick = max(cd, key=lambda x: (view[x.key], -x.price))
            self._free_all(tr, ot + ([pick] if pick else [])); return
        if self.arm.ba:
            order, cheap = self._ba_filter(tr, t, k, order, view, need, T)
        alloc = self._lp(tr, order, T, 1., None, view)
        if alloc is None and mode == 'lpmpc_rx' and tr.aggh:
            # v5 ReceiverAwareLpMpc: re-check an infeasible plan against the observed aggregate
            agg = max(tr.aggh); tot = sum(view[s.key] for s in order) or 1e-3
            scale = max(1., min(4., agg / tot))
            if need / T <= agg / self.arm.safety: alloc = self._lp(tr, order, T, scale, agg * T, view)
            if alloc is None:
                T2 = max(T, need / max(agg, 1e-3) * self.arm.safety * 1.05)
                alloc = self._lp(tr, order, T2, scale, agg * T2, view)
        if alloc is None:                                   # deadline at risk: work-conserving (as LpMpc)
            if self.arm.ba and self.arm.ba_hopeless and not tr.q.urgent and len(cheap) < len(order):
                # still infeasible with every purchase that adds capacity: a background request
                # misses its deadline either way, so it buys nothing
                self.ba_stats['hopeless_skip'] += 1; order = cheap
            self._free_all(tr, order); return
        tr.alloc = alloc
        for p, m in tr.pat.items():                         # the cheapest eligible holder may always fetch
            if m <= EPS: continue
            hs = [s for s in order if self._holds(tr, s.key, p)]
            if hs:
                c = min(hs, key=lambda s: (s.price, s.key)); tr.free.setdefault(c.key, set()).add(p)

    # -- bottleneck-aware capacity purchasing ---------------------------------------------------
    def _ba_filter(self, tr, t, k, order, view, need, T):
        """Marginal capacity estimation. A 'purchase' is a source dearer than the cheapest CDN the
        transfer can use (mid/premium CDN, metered mobile). If the cheap sources alone can meet the
        deadline the LP buys nothing anyway. Otherwise each purchase gets an estimate m_s of the
        receiver throughput it adds; sources with m_s < ba_theta x (their own goodput estimate)
        mostly compete with existing transfers on a saturated element and are dropped; the rest
        enter the plan capped at m_s. Returns (filtered order, cheap order)."""
        cdn = [s.price for s in order if s.cls == 'cdn']
        if not cdn: return order, order
        p0 = min(cdn)
        buy = [s for s in order if s.cls in ('cdn', 'mob') and s.price > p0 * (1 + 1e-9) + 1e-15]
        if not buy: return order, order
        cheap = [s for s in order if s not in buy]
        if self._lp(tr, cheap, T, 1., None, view) is not None:
            return order, cheap                              # no purchase needed (the LP would buy none)
        m = self._m_perfect(tr, k, cheap, buy) if self.arm.ba == 'perfect' else self._m_deploy(tr, t, cheap, buy, view)
        keep = []
        for s in buy:
            v = max(view.get(s.key, .05), .05)
            if m[s.key] >= self.arm.ba_theta * v and m[s.key] > .01:
                keep.append(s); view[s.key] = min(view[s.key], m[s.key]); self.ba_stats['buy'] += 1
            else: self.ba_stats['skip'] += 1
        keys = {s.key for s in cheap + keep}
        return [s for s in order if s.key in keys], cheap

    def _ba_stream(self, tr, order):
        cdn = [s.price for s in order if s.cls == 'cdn']
        if not cdn: return order
        p0 = min(cdn)
        buy = [s for s in order if s.cls in ('cdn', 'mob') and s.price > p0 * (1 + 1e-9) + 1e-15]
        if not buy: return order
        cheap = [s for s in order if s not in buy]; view = dict(tr.est)
        m = self._m_perfect(tr, self._k, cheap, buy) if self.arm.ba == 'perfect' else self._m_deploy(tr, self.now - self.w.dt, cheap, buy, view)
        keep = {s.key for s in buy if m[s.key] >= self.arm.ba_theta * max(view.get(s.key, .05), .05) and m[s.key] > .01}
        self.ba_stats['stream_buy'] += len(keep); self.ba_stats['stream_skip'] += len(buy) - len(keep)
        return [s for s in order if s not in buy or s.key in keep]

    def _m_perfect(self, tr, k, cheap, buy):
        """Diagnostic estimator with perfect knowledge: re-run last slot's weighted max-min
        allocation (true capacities, every other transfer's flows as they were) with this
        transfer on its cheap sources only, then with each purchase added; m_s is the increase of
        the *total* rate over all flows, so bytes taken from other transfers count as zero."""
        if self._slot is None: return {s.key: math.inf for s in buy}
        paths, wts, caps, lc, fl = self._slot
        bk = {s.key for s in buy}; links = self.w.links
        base = [i for i, (x, f, _) in enumerate(fl) if not (x is tr and f.src.key in bk)]
        P0 = [paths[i] for i in base]; W0 = [wts[i] for i in base]; C0 = [caps[i] for i in base]
        lc = dict(lc); vk = ('tr', tr.q.id); lc.setdefault(vk, math.inf)
        have = {f.src.key for x, f, _ in fl if x is tr}
        left = max(tr.size - tr.got, EPS)
        def cap_of(s):
            c = left / self.w.dt
            return min(c, s.cap_fn(k)) if s.cap_fn is not None else min(c, s.avail / self.w.dt)
        for s in cheap:                                      # the transfer's cheap sources are on
            if s.key in have: continue
            P0.append(s.path + ((vk, 1),)); W0.append(tr.weight); C0.append(cap_of(s))
        for p in P0:
            for l, _ in p:
                if l not in lc: lc[l] = links[l].cap(k)
        r0 = allocate(P0, W0, C0, lc).sum(); out = {}
        for s in buy:
            p = s.path + ((vk, 1),)
            for l, _ in p:
                if l not in lc: lc[l] = links[l].cap(k)
            r1 = allocate(P0 + [p], W0 + [tr.weight], C0 + [cap_of(s)], lc).sum()
            out[s.key] = max(0., r1 - r0)
        return out

    def _m_deploy(self, tr, t, cheap, buy, view):
        """Deployable receiver-side estimate (no ground truth, no other transfer's data):
        - the receiver's own link is full (aggregate >= 90% of access/LAN line rate): m_s = 0;
        - a purchase already measured: m_s = its goodput if it runs at >= ba_alpha of the best
          goodput this device has seen from it (not held back by the network), else 0;
        - an unmeasured purchase while a cheap CDN flow runs well below its own best (a network
          bottleneck that the purchase probably shares): 0, except a one-plan-period probe every
          ba_probe_s; with no such sign: m_s = its estimate."""
        W = self.w; hh = tr.hh; acc = min(W.links[hh.down].base, W.links[hh.lan].base)
        out = {}
        if (tr.agg or 0.) >= .9 * acc:
            self.ba_stats['rx_full'] += 1
            return {s.key: 0. for s in buy}
        a = self.arm.ba_alpha; dev = tr.dev.id; ref = self.arm.ba_ref
        def expect(key):
            # 'telemetry': the source's typical per-client goodput in this region (a multi-CDN
            # steering service's RUM median; here the CDN's base throughput) capped by the line
            # rate; 'self': the best goodput this device has measured from the source
            if ref == 'telemetry' and key[0] == 'cdn':
                c = key[1]; base = W.cdn_flow[(c, hh.region)][0]
                return min(acc, _eff(base, self.lat.get(key, LAT['cdn']), self._conc(tr.srcs[key]) if key in tr.srcs else CONC['cdn'], PIECE['cdn']))
            return self.exp.get((dev, key), PRIOR['cdn'])
        def held_back(key):
            return tr.nobs[key] >= 2 and tr.est.get(key, 0.) < a * expect(key)
        shared = any(c.cls == 'cdn' and c.key in tr.flows and held_back(c.key) for c in cheap)
        for s in buy:
            measured = tr.nobs[s.key] >= 2
            if measured and not held_back(s.key): out[s.key] = view.get(s.key, 0.)
            elif measured or shared:
                due = tr.probe.get(s.key)
                if due is None or t >= due:                   # (re-)probe for one plan period
                    tr.probe[s.key] = t + self.arm.ba_probe_s; tr.nobs[s.key] = 0
                    out[s.key] = view.get(s.key, 0.); self.ba_stats['probe'] += 1
                elif not measured and t < due - self.arm.ba_probe_s + 3 * self.plan_s:
                    out[s.key] = view.get(s.key, 0.)          # probe still being measured
                else: out[s.key] = 0.
            else: out[s.key] = view.get(s.key, 0.)
        return out

    def _free_all(self, tr, order):
        for s in order:
            tr.free[s.key] = {p for p in tr.pat if self._holds(tr, s.key, p)}

    def _view(self, tr, t):
        """Planning estimates (Policy.estimates): a source whose in-flight pieces are overdue is
        capped at the goodput it has shown since its last completed piece."""
        view = dict(tr.est)
        if not self.arm.aware: return view
        for kk, f in tr.flows.items():
            if f.res + f.prog <= EPS or f.dup_of is not None: continue
            age = t - (f.lastc if f.lastc is not None else f.ready)
            w = self._commit(f.src); exp_t = w / max(view.get(kk, .05), .05)
            if age > exp_t: view[kk] = min(view[kk], w / age)
        return view

    def _lp(self, tr, order, T, scale, total, view=None):
        """Fluid cost LP over the remaining bytes by holder pattern (LpMpc._plan; with `total`,
        ReceiverAwareLpMpc._solve). Returns {(pattern, key): MiB} or None if infeasible."""
        pats = [(p, m) for p, m in tr.pat.items() if m > EPS]
        if not pats: return {}
        rx = self.arm.planner == 'lpmpc_rx'
        cap = {}
        for s in order:
            f = (self.arm.peer_derate if rx and s.cls in ('peer', 'lanpeer') else 1.)
            cap[s.key] = max((view or tr.est)[s.key] * scale * T / self.arm.safety * f, 0.)
        keys = [(p, s.key) for p, _ in pats for s in order if self._holds(tr, s.key, p)]
        if not keys: return None
        if total is not None and sum(m for _, m in pats) > total + 1e-9: return None
        return _min_cost_assign(pats, order, cap, lambda kk, p: self._holds(tr, kk, p))

    def _plan_stream(self, tr, order):
        need = self._stream_need(tr); T = 10.; left = need
        if not order: tr.quota = {}; return
        if self.arm.planner == 'parallel': tr.quota = {s.key: math.inf for s in order}; return
        if self.arm.planner == 'single': tr.quota = {order[0].key: math.inf}; return
        q = {}
        for i, s in enumerate(order):
            take = min(left, s.avail, tr.est[s.key] * T / self.arm.safety)
            q[s.key] = math.inf if i == 0 else take; left -= take
        if left > EPS:
            if self.arm.ba:                                  # bottleneck-aware: buy only capacity that adds rate
                order = self._ba_stream(tr, order)
            q = {s.key: math.inf for s in order}
        tr.quota = {kk: v for kk, v in q.items() if v > EPS}

    # -- per-slot byte allowances, endgame (files) ----------------------------------------------
    def _commit(self, s):
        """Bytes a source holds in flight: concurrency x piece size (one request per piece)."""
        return self._conc(s) * self._piece(s)

    def _conc(self, s):
        f = self.w.features
        return f.get('src_conc', {}).get(s.key[1], CONC[s.cls]) if s.cls == 'cdn' else CONC[s.cls]

    def _piece(self, s): return self.w.features.get('piece_mib', PIECE[s.cls])

    def _allowances(self, tr, t):
        """Per-source byte allowance for this slot. Files: sources the plan lets fetch may top up
        their reservations; flows with reserved pieces finish them even if the plan moved on."""
        if tr.stream is not None:
            return {kk: min(q, (tr.srcs[kk].avail - (tr.flows[kk].bytes if kk in tr.flows else 0.)) if kk in tr.srcs else 0.)
                    for kk, q in tr.quota.items()}
        rem = tr.size - tr.got; pat = tr.pat; dr = defaultdict(float)
        for (p, kk), v in tr.alloc.items():
            if v > EPS: dr[kk] += min(v, pat.get(p, 0.))
        for kk, ps in tr.free.items():
            for p in ps:
                if (p, kk) not in tr.alloc: dr[kk] += pat.get(p, 0.)
        al = {}
        for kk, v in dr.items():
            if v <= EPS or kk not in tr.srcs or tr.blocked.get(kk, -1.) > t: continue
            al[kk] = min(v, rem)
        for kk, f in tr.flows.items():
            if f.res > EPS and kk not in al: al[kk] = 0.
        # sources request pieces in the policy's order (price, then estimate), as Policy.decide
        return dict(sorted(al.items(), key=lambda kv: (tr.srcs[kv[0]].price, -tr.est.get(kv[0], 0.), kv[0])
                           if kv[0] in tr.srcs else (math.inf, 0., kv[0])))

    def _reserve(self, tr, f, allow):
        if f.dup_of is not None: return
        # in-flight window (concurrency x piece) plus the pieces it will request within this slot
        # (a completed request is replaced at once), sized from its own goodput estimate
        win = self._commit(f.src) + 1.5 * self.w.dt * max(tr.est.get(f.src.key, .05), .05)
        top = min(allow, win - f.res - f.prog)
        if top <= EPS: return
        got = self._draw(tr, f.src.key, top)
        for p, x in got.items(): f.rp[p] = f.rp.get(p, 0.) + x
        f.res += sum(got.values())

    def _credit(self, tr, f):
        """Completed pieces become useful bytes (after hash verification)."""
        s = f.src; piece = self._piece(s)
        x = f.prog if f.res <= 1e-9 else math.floor(f.prog / piece + 1e-9) * piece
        if x <= 1e-12: return
        tot = f.res + f.prog
        for p in list(f.rp):                                  # credited bytes leave the reservation
            f.rp[p] -= f.rp[p] * x / tot
        el = max(self.now - (f.lastc if f.lastc is not None else f.ready), 1e-4)
        tr.est[s.key] = .35 * tr.est.get(s.key, PRIOR[s.cls]) + .65 * x / el
        if self.arm.ba == 'deploy':
            tr.nobs[s.key] += 1; dk = (tr.dev.id, s.key)
            if tr.nobs[s.key] >= 2 and tr.est[s.key] > self.exp.get(dk, PRIOR[s.cls]): self.exp[dk] = tr.est[s.key]
        f.prog -= x; f.last = self.now; f.lastc = self.now
        good = x
        if s.cls in ('peer', 'lanpeer') and s.holder in self.corrupt:
            bad = x * self.corrupt[s.holder]
            if self.verify:                                   # failed pieces are refetched from full holders
                self.integrity['detected_mib'] += bad; good -= bad
                tr.pat[frozenset()] = tr.pat.get(frozenset(), 0.) + bad
            else: self.integrity['undetected_mib'] += bad
        tr.got = min(tr.size, tr.got + good); tr.by_src[s.cls] += good; self._ingress(tr, s.cls, good)
        self._hold(tr.dev.id, tr.obj, tr.got)

    def _fail(self, tr, key, why):
        """In-flight pieces fail (timeout, reset, source gone): delivered bytes are wasted, the
        reservation returns to the pool, the connection closes (LpMpc.on_result)."""
        f = tr.flows.pop(key, None)
        if f is None: return
        if f.dup_of is None:
            for p, x in f.rp.items():
                if x > 1e-12: tr.pat[p] = tr.pat.get(p, 0.) + x
        self.waste[why] += f.prog
        self.warm.pop((tr.dev.id, key), None)
        if why == 'timeout':
            el = max(self.now - f.last, 1e-3)
            tr.est[key] = .35 * tr.est[key] + .65 * max(f.prog / el, .05)
        elif why != 'gone': tr.est[key] = tr.est.get(key, PRIOR[f.src.cls]) * .5
        if why != 'gone': tr.blocked[key] = self.now + .4
        if tr.dup is not None and key in tr.dup:
            other = tr.dup[0] if key == tr.dup[1] else None
            if other is not None and other in tr.flows:      # the original failed: the duplicate carries on alone
                fd = tr.flows[other]; fd.dup_of = None; fd.rp = dict(f.rp); fd.prog = 0.; fd.last = self.now
            tr.dup = None

    def _after_slot(self, tr, t, t1):
        """Timeouts, loss-burst resets, endgame duplicates (files)."""
        resets = self.w.features.get('src_resets')
        for key, f in list(tr.flows.items()):
            if f.res + f.prog <= EPS or f.ready > t1: continue
            if resets and key[0] == 'cdn':
                ts = resets.get(key[1], ())
                if any(t < x <= t1 for x in ts): self._fail(tr, key, 'reset'); continue
            if f.src.cap_fn is not None and f.src.cap_fn(int(t / self.w.dt + 1e-9)) <= 0.:
                self._fail(tr, key, 'down'); continue                # source down: in-flight requests drop (sim.py)
            exp_t = self._piece(f.src) * self._conc(f.src) / max(tr.est.get(key, .05), .05)
            tmo = min(5., max(.3, 4 * (.02 + exp_t))) if self.arm.aware else 5.
            if f.dup_of is None and t1 - max(f.last, f.ready) > tmo:
                self._fail(tr, key, 'timeout')
        if tr.dup is not None:
            dk, sk = tr.dup; fd = tr.flows.get(dk); fs = tr.flows.get(sk)
            if fd is None: tr.dup = None
            elif fs is None or fs.res + fs.prog <= EPS:       # the original finished first
                self.waste['dup'] += fd.prog; tr.flows.pop(dk); tr.dup = None
            elif fd.res <= 1e-9:                              # the duplicate won: the pieces are done
                x = fs.res + fs.prog; self.waste['dup'] += fs.prog; tr.flows.pop(sk)
                tr.got = min(tr.size, tr.got + x); tr.by_src[fd.src.cls] += x; self._ingress(tr, fd.src.cls, x); self._hold(tr.dev.id, tr.obj, tr.got)
                fd.dup_of = None; fd.prog = 0.; fd.rp = {}; fd.last = t1; tr.dup = None
        if tr.dup is None and self.arm.aware and self.arm.planner != 'single' and sum(tr.pat.values()) <= 1e-9:
            self._start_dup(tr, t1)

    def _start_dup(self, tr, t):
        """LpMpc._endgame: an idle full holder duplicates the straggler's in-flight pieces if it would
        finish them sooner (with margin) and the deadline is at risk."""
        late = [(f.res / max(tr.est.get(kk, .05), .05), kk) for kk, f in tr.flows.items() if f.res > EPS and f.dup_of is None]
        if not late: return
        rem_t, slow = max(late)
        if t + rem_t * self.arm.safety <= tr.q.deadline: return
        fs = tr.flows[slow]; work = fs.res + fs.prog
        for s in sorted(tr.srcs.values(), key=self.arm.order_key):
            kk = s.key; f = tr.flows.get(kk)
            if kk == slow or (f is not None and f.res + f.prog > EPS) or tr.blocked.get(kk, -1.) > t: continue
            if not self._holds(tr, kk, frozenset()): continue
            if work / max(tr.est.get(kk, .05), .05) * self.arm.safety < rem_t:
                if f is None:
                    cold = (t - self.warm.get((tr.dev.id, kk), -1e9)) > WARM_S
                    f = Flow(s, t + self.lat.get(kk, LAT[s.cls]) + (self.setup.get(kk, SETUP[s.cls]) if cold else 0.))
                    tr.flows[kk] = f
                f.dup_of = slow; f.res = work; f.prog = 0.; f.rp = {}
                tr.dup = (kk, slow); self.dup_count += 1; return

    # -- holder patterns (files) -------------------------------------------------------------
    def _patterns(self, tr, srcs):
        """Remaining bytes split by which partial sources hold them (independent piece sets when a
        partial source first appears), as LpMpc.missing. Full holders hold every pattern."""
        rem = tr.size - tr.got
        if tr.pat is None: tr.pat = {frozenset(): rem}
        if rem <= EPS: return
        known = set().union(*tr.pat)
        # Track at most MAX_PARTIAL partial sources (most bytes first): patterns grow as 2^k. The
        # rest are not used by this transfer until a tracked one leaves (stated approximation).
        cand = sorted((x for x in srcs if x.key not in known and x.avail < rem * (1 - 1e-6)), key=lambda x: -x.avail)
        for x in cand[max(0, MAX_PARTIAL - len(known)):]: tr.srcs.pop(x.key, None); tr.nh = None
        for s in cand[:max(0, MAX_PARTIAL - len(known))]:
            if s.key in known or s.avail >= rem * (1 - 1e-6): continue
            f = min(1., s.avail / rem); new = {}
            for p, m in tr.pat.items():
                if m <= EPS: continue
                new[p | {s.key}] = new.get(p | {s.key}, 0.) + m * f
                new[p] = new.get(p, 0.) + m * (1 - f)
            tr.pat = new; known.add(s.key)
        tr.pat = {p: m for p, m in tr.pat.items() if m > 1e-9}
        tr.partial = known

    def _holds(self, tr, key, p):
        """Partial sources hold the patterns that name them; every other discovered source is a full holder."""
        if key in p: return True
        return key in tr.srcs and key not in tr.partial

    def _nh(self, tr):
        """Number of discovered sources holding each pattern (cached until the source set changes)."""
        if tr.nh is None or len(tr.nh) != len(tr.pat):
            keys = list(tr.srcs); tr.nh = {p: sum(1 for kk in keys if self._holds(tr, kk, p)) for p in tr.pat}
        return tr.nh

    def _drawable(self, tr, key):
        """Bytes source `key` may fetch now: its plan allocation plus the patterns it may fetch freely."""
        a = sum(min(v, tr.pat.get(p, 0.)) for (p, kk), v in tr.alloc.items() if kk == key)
        a += sum(tr.pat.get(p, 0.) for p in tr.free.get(key, ()) if (p, key) not in tr.alloc)
        return min(a, tr.size - tr.got)

    def _draw(self, tr, key, b, anywhere=False):
        """Reserve up to b bytes for `key`: its allocated patterns first, then its free patterns
        (scarcest first). Returns {pattern: MiB}."""
        out = {}
        for x in sorted((x for x in tr.alloc if x[1] == key), key=lambda x: -tr.alloc[x]):
            if b <= EPS: break
            p = x[0]; y = min(tr.alloc[x], tr.pat.get(p, 0.), b)
            tr.alloc[x] -= y; tr.pat[p] = tr.pat.get(p, 0.) - y; b -= y; out[p] = out.get(p, 0.) + y
        if b > EPS:
            nh = self._nh(tr)
            fp = [p for p in tr.pat if self._holds(tr, key, p)] if anywhere else list(tr.free.get(key, ()))
            if len(fp) > 1: fp = sorted(fp, key=lambda p: (nh.get(p, 0), -tr.pat.get(p, 0.)))
            for p in fp:
                if b <= EPS: break
                y = min(tr.pat.get(p, 0.), b); tr.pat[p] = tr.pat.get(p, 0.) - y; b -= y; out[p] = out.get(p, 0.) + y
        return out

    def _stream_need(self, tr):
        st = tr.stream; br = self._br(tr.obj)
        target = P.STREAM_BUFFER_CAP * .66
        return max(0., (target - st.buffer + 10.) * br)

    # -- main loop ------------------------------------------------------------------------------
    def run(self):
        c0 = _time.perf_counter(); W = self.w; arm = self.arm; dt = W.dt
        pend = sorted(((arm.start_time(self, q), q) for q in W.requests), key=lambda x: (x[0], x[1].id)); pi = 0
        k = 0; links = W.links
        while k < W.n_slots and (pi < len(pend) or self.active):
            t = k * dt; self.now = t + dt; self._k = k
            if not self.active and pi < len(pend) and pend[pi][0] > t + dt:
                k = int(pend[pi][0] / dt); continue
            while pi < len(pend) and pend[pi][0] < t + dt:
                st, q = pend[pi]; pi += 1; self._begin(q, max(st, t))
            c1 = _time.process_time(); arm.on_slot(self, t); self.coord_cpu_s += _time.process_time() - c1
            # plan and build flows
            paths, wts, caps, fl = [], [], [], []; vcap = {}
            # bytes still to deliver at slot start (got + bytes of in-flight pieces already received)
            got0 = {id(tr): tr.got + sum(f.prog for f in tr.flows.values() if f.dup_of is None) for tr in self.active if tr.stream is None}
            self._dsl = Counter()                  # bytes delivered per transfer in this slot
            for tr in self.active:
                if tr.start > t + dt: continue
                if t >= tr.next_plan:
                    self.plan(tr, t, k)
                    # re-plan every PLAN_S, or 20 times per remaining deadline window if shorter
                    tr.next_plan = t + min(self.plan_s, max(dt, (tr.q.deadline - t) / 20.))
                need = (tr.size - tr.got) if tr.stream is None else self._stream_room(tr)
                if need <= EPS: continue
                tr.weight = arm.weight(self, tr)
                for key, allow in list(self._allowances(tr, t).items()):
                    s = tr.srcs.get(key)
                    if s is None: continue
                    if s.holder is not None and not W.devices[s.holder].is_online(t):     # serving device left
                        if tr.stream is None: self._fail(tr, key, 'leave')
                        else:
                            f = tr.flows.pop(key, None)
                            if f is not None and f.bytes > 0: self.cost[s.comp] += LOST_ON_LEAVE_MIB * s.price; self.bytes['lost'] += LOST_ON_LEAVE_MIB
                        del tr.srcs[key]; tr.nh = None; continue
                    f = tr.flows.get(key)
                    if f is None:
                        cold = (t - self.warm.get((tr.dev.id, key), -1e9)) > WARM_S
                        lat = self.lat.get(key, LAT[s.cls]); su = self.setup.get(key, SETUP[s.cls])
                        t0 = max(t, tr.start)                       # a request arriving mid-slot starts then
                        f = Flow(s, t0 + lat + (su if cold else 0.)); f.lastc = t0; tr.flows[key] = f
                    if tr.stream is None: self._reserve(tr, f, allow); allow = f.res
                    if f.ready >= t + dt: continue
                    frac = min(1., (t + dt - max(f.ready, t)) / dt)
                    c = min(allow, need if tr.stream is not None else allow) / dt
                    if s.cap_fn is not None: c = min(c, s.cap_fn(k))
                    c *= frac
                    if c <= EPS: continue
                    paths.append(s.path + ((('tr', tr.q.id), 1),)); wts.append(tr.weight); caps.append(c); fl.append((tr, f, frac))
                    vcap[('tr', tr.q.id)] = min(need / dt if tr.stream is not None else math.inf, arm.rate_cap(self, tr, t))
            if fl:
                lc = {l: (vcap[l] if isinstance(l, tuple) else links[l].cap(k)) for p in paths for l, _ in p}
                rates = allocate(paths, wts, caps, lc)
                if arm.ba == 'perfect': self._slot = (paths, wts, caps, lc, fl)
                if getattr(arm, 'track_links', False):           # coordinator telemetry: per-link and per-flow rates
                    ll = Counter(); fr = {}
                    for (tr, f, frac), rate, pth in zip(fl, rates, paths):
                        fr[(tr.q.id, f.src.key)] = rate
                        for l, m in pth:
                            if not isinstance(l, tuple): ll[l] += rate * m
                    self.link_load = ll; self.flow_rate = fr
                tot = Counter()
                for (tr, f, frac), rate in zip(fl, rates): tot[id(tr)] += rate
                for tr in {id(x[0]): x[0] for x in fl}.values():
                    a = tot[id(tr)]; tr.agg = a if tr.agg is None else (1 - EWMA) * tr.agg + EWMA * a; tr.agg_n += 1
                for (tr, f, frac), rate, p in zip(fl, rates, paths):
                    b = rate * dt
                    if b <= EPS:
                        if tr.stream is not None: tr.est[f.src.key] = (1 - EWMA) * tr.est[f.src.key]
                        continue
                    self._account(tr, f, b, p)
                    if tr.stream is not None:
                        tr.est[f.src.key] = (1 - EWMA) * tr.est[f.src.key] + EWMA * (rate / max(frac, EPS))
                        if arm.ba == 'deploy':
                            tr.nobs[f.src.key] += 1; dk = (tr.dev.id, f.src.key)
                            if tr.est[f.src.key] > self.exp.get(dk, PRIOR[f.src.cls]): self.exp[dk] = tr.est[f.src.key]
                    self.warm[(tr.dev.id, f.src.key)] = t + dt
            for tr in self.active:
                if tr.stream is None and tr.flows: self._after_slot(tr, t, t + dt)
            # streams play; transfers finish
            for tr in self.active:
                if tr.stream is not None: self._play(tr, t, dt)
            done = [tr for tr in self.active if self._finished(tr, t + dt)]
            for tr in done: self._end(tr, self._done_time(tr, t, dt, got0))
            if done: self.active = [tr for tr in self.active if tr.done_t is None]
            self._storage_tick(dt)
            k += 1
        for tr in list(self.active): self._end(tr, W.n_slots * dt, unfinished=True)
        self.ctrl_msgs += arm.control_messages(self)
        self.cost['control'] += self.ctrl_msgs * P.CONTROL_MSG_BYTES / 2 ** 20 * P.per_mib(W.price['premium'])
        self.cost['compute'] += self.coord_cpu_s / 3600. * P.COMPUTE_VCPU_H
        self.cost['storage'] += self.cache_mib_s / 1024. / 3600. * P.STORAGE_GB_MONTH / P.HOURS_PER_MONTH
        if arm.catalogue_storage:                          # origin storage of every object for the horizon
            cat = sum(o.size for o in W.objs)
            self.cost['storage'] += cat / 1024. * P.STORAGE_GB_MONTH * (W.n_slots * dt / 3600.) / P.HOURS_PER_MONTH
        self.wall = _time.perf_counter() - c0
        return self.summary()

    def _begin(self, q, start):
        W = self.w; dev = W.devices[q.dev]; hh = W.households[dev.hh]; o = W.objs[q.obj]
        tr = Transfer(q, o, start, dev, hh)
        if q.kind == 'stream': tr.stream = Stream(q.title, q.watch_s); tr.size = math.inf
        self.active.append(tr)

    def _stream_room(self, tr):
        st = tr.stream; br = self._br(tr.obj)
        if st.played + st.buffer >= st.watch: return 0.
        return max(0., (P.STREAM_BUFFER_CAP - st.buffer) * br)

    def _account(self, tr, f, b, path):
        s = f.src; W = self.w
        cost = b * s.price; self.cost[s.comp] += cost; tr.paid += cost
        if s.cls == 'cdn': self.cdn_ts[(s.key[1], int(self.now // 300.))] += b      # 5-min billing samples
        if s.cls == 'cdn' and self.arm.pull_through and self.edge_bill == 'all' and self.edc[tr.isp] is not None:   # misses pass the edge
            self.cost['edge'] += b * P.per_mib(W.price['edge'])
        self.bytes[s.cls] += b
        if s.ext: self.ext_mib += b
        for l, m in path:
            if isinstance(l, tuple): continue
            self.net_mib += b * m
            if W.links[l].kind == 'lan': self.lan_mib += b * m
        good = b
        if tr.stream is None:                                 # files: pieces credit on completion (_credit)
            self._dsl[id(tr)] += b
            f.bytes += b; f.res = max(0., f.res - b); f.prog += b
            if self.stall_timeouts and b > 1e-9: f.last = self.now     # progress resets a stall timeout
            if f.dup_of is None: self._credit(tr, f)
            self.cpu_s['hash'] += b * P.CPU_S_PER_MIB['hash']
            if s.cls in ('peer', 'lanpeer', 'mob'):
                self.cpu_s['crypto'] += b * P.CPU_S_PER_MIB['crypto']
                self.energy_j += b * P.ENERGY_J_PER_MIB['cell' if s.cls == 'mob' else 'wifi']
            return
        if s.cls in ('peer', 'lanpeer') and s.holder in self.corrupt:
            bad = b * self.corrupt[s.holder]
            if self.verify: self.integrity['detected_mib'] += bad; good -= bad
            else: self.integrity['undetected_mib'] += bad
        self.cpu_s['hash'] += b * P.CPU_S_PER_MIB['hash']
        if s.cls in ('peer', 'lanpeer', 'mob'):
            self.cpu_s['crypto'] += b * P.CPU_S_PER_MIB['crypto']
            self.energy_j += b * P.ENERGY_J_PER_MIB['cell' if s.cls == 'mob' else 'wifi']
        f.bytes += b; tr.by_src[s.cls] += good
        if False: pass
        else:
            st = tr.stream; secs = good / self._br(tr.obj)
            st.buffer += secs; st.pos_dl += secs; st.rung_bytes[st.rung] += good
            pos, rs = self.spos[st.title].get(tr.dev.id, (0., Counter())); rs[st.rung] += secs
            self.spos[st.title][tr.dev.id] = (st.pos_dl, rs)
            st.seg_left -= secs
            if st.seg_left <= 0: self._next_rung(tr)

    def _next_rung(self, tr):
        st = tr.stream; b = st.buffer
        if b < P.BBA_RESERVOIR: r = 0
        elif b > P.BBA_RESERVOIR + P.BBA_CUSHION: r = len(P.LADDER_MBIT) - 1
        else: r = int((b - P.BBA_RESERVOIR) / P.BBA_CUSHION * (len(P.LADDER_MBIT) - 1))
        st.segs.append(P.LADDER_MBIT[st.rung]); st.seg_left += P.SEG_S
        if r != st.rung:
            st.rung = r; tr.obj = self.titles[st.title][r]; tr.next_plan = 0.; tr.flows = {}

    def _play(self, tr, t, dt):
        st = tr.stream
        if not st.playing:
            if st.buffer >= 2. or st.pos_dl >= st.watch: st.playing = True; st.t_play = t + dt
            return
        left = st.watch - st.played
        if left <= 0: return
        adv = min(dt, st.buffer, left)
        st.played += adv; st.buffer -= adv
        if adv < min(dt, left) - EPS: st.stall += min(dt, left) - adv

    def _done_time(self, tr, t, dt, got0):
        """Completion inside the slot, interpolated from the bytes credited during it (files);
        streams end at the slot end."""
        if tr.stream is not None: return t + dt
        g0 = got0.get(id(tr))
        if g0 is None: return t + dt
        need = tr.size - g0; gained = self._dsl.get(id(tr), 0.)      # delivered, not credited, bytes
        frac = min(1., max(0., need / gained)) if gained > 1e-12 else 1.
        return max(tr.start, t) + (t + dt - max(tr.start, t)) * frac

    def _finished(self, tr, t):
        if tr.stream is not None: return tr.stream.played >= tr.stream.watch - EPS
        return tr.got >= tr.size - 1e-6

    def _hold(self, d, o, mib):
        h = self.held[d]; old = h.get(o.id, 0.); h[o.id] = mib; h.move_to_end(o.id)
        self.used[d] += mib - old; self.holders[o.id].add(d)
        cap = self.w.devices[d].storage_mib
        while self.used[d] > cap and len(h) > 1:
            v, sz = h.popitem(last=False)
            if v == o.id: h[v] = sz; h.move_to_end(v, last=False); break
            self.used[d] -= sz; self.holders[v].discard(d)

    def _end(self, tr, t, unfinished=False):
        tr.done_t = t
        o = tr.obj; q = tr.q
        row = dict(req=q.id, dev=q.dev, hh=tr.hh.id, cls=o.cls, size=0. if tr.stream else tr.got, urgent=q.urgent, t=q.t,
                   start=tr.start, done=t, deadline=q.deadline, met=(t <= q.deadline + 1e-6) and not unfinished,
                   unfinished=unfinished, cost=tr.paid, **{'mib_' + kk: v for kk, v in tr.by_src.items()})
        if tr.stream is not None:
            st = tr.stream; segs = st.segs or [P.LADDER_MBIT[st.rung]]
            sw = sum(abs(a - b) for a, b in zip(segs, segs[1:]))
            startup = (st.t_play - q.t) if st.t_play is not None else st.watch
            qoe = (sum(segs) - sw - P.LADDER_MBIT[-1] * (st.stall + startup)) / len(segs)
            row.update(kind='stream', played=st.played, stall=st.stall, startup=startup, bitrate=sum(segs) / len(segs),
                       qoe=qoe, size=sum(st.rung_bytes.values()))
            ed = self._owner_edge(tr.hh, o) if self.arm.coop else tr.isp
            for c in (self.gwc[tr.hh.id], self.edc[ed] if ed is not None else None):
                if c is not None:
                    for r, b in st.rung_bytes.items():
                        key = ('s', st.title, r)
                        if c.has(key): c.touch(key)
                        else: c.admit(key, b)
        else:
            row['kind'] = 'file'
            self._admit(tr)
        self.rows.append(row)

    def place_edge(self, isp, o, t):
        """Coordinator placement: fill the ISP edge cache with object o from the cheapest CDN. Charged
        as fill bytes (external traffic); usable after fill time at the edge's fill rate. The fill
        path is not simulated on the shared links (stated simplification)."""
        c = self.edc[isp]; W = self.w
        if c is None or c.has(o.id) or o.size > c.cap: return False
        c.admit(o.id, o.size, prefetch=True)
        if not c.has(o.id): return False
        self.cost['fill'] += o.size * P.per_mib(W.price['budget']); self.ext_mib += o.size
        self.edge_ready[(isp, o.id)] = t + o.size / EDGE_FILL_MIB_S
        return True

    def _admit(self, tr):
        o = tr.obj; W = self.w
        ed = self._owner_edge(tr.hh, o) if self.arm.coop else tr.isp
        for c, fill_extra in ((self.gwc[tr.hh.id], False), (self.edc[ed] if ed is not None else None, True)):
            if c is None: continue
            if c.has(o.id): c.touch(o.id); continue
            if fill_extra:
                if not self.arm.pull_through: continue      # only pull-through edges fill on demand
                # the edge saw only the bytes that came via CDN or itself; the rest is filled from CDN
                missing = max(0., o.size - tr.by_src['cdn'] - tr.by_src['edge'])
                self.cost['fill'] += missing * P.per_mib(W.price['budget']); self.ext_mib += missing
            c.admit(o.id, o.size)

    def _storage_tick(self, dt):
        s = 0.
        for c in self.edc:
            if c is not None: s += c.used
        self.cache_mib_s += s * dt

    # -- results --------------------------------------------------------------------------------
    def summary(self):
        rows = self.rows; files = [r for r in rows if r['kind'] == 'file']; streams = [r for r in rows if r['kind'] == 'stream']
        total = sum(self.cost.values()); mib = sum(self.bytes.values())
        out = dict(arm=self.arm.name, world=self.w.seed, family=self.w.family, n_users=self.w.n_users,
                   cost_total=total, cost=dict(self.cost), mib=dict(self.bytes), ext_mib=self.ext_mib, net_mib=self.net_mib,
                   lan_mib=self.lan_mib, delivered_mib=sum(r['size'] for r in rows),
                   n_files=len(files), n_met=sum(r['met'] for r in files), n_unfinished=sum(r['unfinished'] for r in rows),
                   n_streams=len(streams), stall_s=sum(r['stall'] for r in streams), played_s=sum(r['played'] for r in streams),
                   startup_s=sum(r['startup'] for r in streams), qoe_sum=sum(r['qoe'] for r in streams),
                   bitrate_sum=sum(r['bitrate'] for r in streams),
                   integrity=dict(self.integrity), waste_mib=dict(self.waste), ctrl_msgs=self.ctrl_msgs, coord_cpu_s=self.coord_cpu_s, cpu_s=dict(self.cpu_s), energy_j=self.energy_j,
                   wall_s=self.wall, start_hour=self.w.start_hour,
                   cdn_ts={f'{c}|{b}': v for (c, b), v in self.cdn_ts.items()},
                   cdn_price={c: self.w.price[c] for c in self.w.cdns})
        return out

def simulate(world, arm, **kw):
    e = Engine(world, arm, **kw); s = e.run(); return s, e.rows
