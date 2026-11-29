"""Phase 3: joint network-wide acquisition coordinator (NETWORK_ARCHITECTURE.md sec. 3).

`idal_joint` = per-user LP-MPC execution (lpmpc_indep, the v5 receiver-aware engine) plus a
coordinator that issues budgets, never data:

1. Dedup (leader-follower). Concurrent downloads of the same object inside one authorization
   scope (household/site; ISP for objects whose publisher allows peer sharing) elect a leader
   (most progress). A follower drops CDN and mobile sources and pulls the leader's bytes over the
   LAN or peer path, but only if it can still meet its own deadline after the leader's ETA
   (with margin). Removes duplicate external downloads.
2. Shaping (shared-link reservation). On a household/site downlink with urgent or streaming
   traffic active, every non-urgent transfer is rate-capped to 1.25x the rate it needs to meet
   its deadline, so urgent traffic gets the rest. Postponement inside the service constraint.
3. Placement (ISP edge caches). Every placement period, per ISP, an object is placed in the
   edge when the bytes still to be fetched by active requesters plus the recent arrival rate
   times a 30 min window, times the price gap (cheapest CDN - edge serve), exceeds the fill cost
   plus one hour of storage, and at least 2 distinct devices asked. Demand statistics are
   aggregate counts only; no forecasting model (ML is added only if it beats this on dev).

Variants (same mechanisms, different information paths):
- centralized: one coordinator for everything; 30 s decision period, 200 ms control delay;
  every active transfer reports to it (external messages).
- hierarchical: household/site gateway decides dedup and shaping locally (5 s, 20 ms, LAN
  messages); a regional coordinator decides placement (300 s, 200 ms) from per-gateway counts.
- decentralized: no coordinator; each device asks the tracker for concurrent downloaders of its
  object every 10 s (1 s delay) and applies dedup and shaping itself; no placement.
Decisions take effect after the control delay and persist until the next decision; transfers
that start in between run uncoordinated until then (stale information).
"""
import math
from collections import defaultdict, Counter
from .arms import LpMpcIndep, ARMS
from . import params as P

VARIANTS = {
    'centralized':   dict(local_period=30., local_delay=.2, local_external=True, place_period=300., place_delay=.2, can_place=True),
    'hierarchical':  dict(local_period=5., local_delay=.02, local_external=False, place_period=300., place_delay=.2, can_place=True),
    'decentralized': dict(local_period=10., local_delay=1., local_external=True, place_period=None, place_delay=None, can_place=False),
}
FOLLOW_MARGIN = 1.2        # follower needs deadline >= now + margin x (leader ETA) + its own LAN tail
SHAPE_MARGIN = 1.25
SHAPE_SLACK_S = 60.
PLACE_WINDOW_S = 1800.

class JointIdal(LpMpcIndep):
    name = 'idal_joint'
    variant = 'hierarchical'
    dedup = True; shape = True; place = True

    def __init__(self):
        self.applied = {}; self.queue = []; self.next_local = 0.; self.next_place = 0.
        self.seen = set(); self.arrivals = defaultdict(list)        # (isp, obj) -> arrival times
        self.ext_msgs = 0; self.lan_msgs = 0; self.stats = Counter()

    @property
    def cfg(self): return VARIANTS[self.variant]

    # -- hooks used by the engine -----------------------------------------------------------
    def rate_cap(self, eng, tr, t):
        return self.applied.get(tr.q.id, {}).get('cap', math.inf)

    def filter(self, eng, tr, srcs, t):
        if self.applied.get(tr.q.id, {}).get('follow'):
            rest = [s for s in srcs if s.cls not in ('cdn', 'mob')]
            if rest: return rest
        return srcs

    def control_messages(self, eng):
        eng.stats_lan_msgs = self.lan_msgs
        return self.ext_msgs

    def on_slot(self, eng, t):
        cfg = self.cfg
        for tr in eng.active:                                         # aggregate demand counts
            if tr.q.id not in self.seen:
                self.seen.add(tr.q.id); self.arrivals[(tr.isp, tr.obj.id)].append(tr.q.t)
        while self.queue and self.queue[0][0] <= t:
            _, kind, dec = self.queue.pop(0)
            if kind == 'local': self.applied = dec
            else:
                for isp, o in dec:
                    if eng.place_edge(isp, o, t): self.stats['placed'] += 1; self.stats['placed_mib'] += o.size
        if (self.dedup or self.shape) and t >= self.next_local:
            dec, n_msgs = self._local(eng, t)
            self._enqueue(t + cfg['local_delay'], 'local', dec)
            if cfg['local_external']: self.ext_msgs += n_msgs
            else: self.lan_msgs += n_msgs
            self.next_local = t + cfg['local_period']
        if self.place and cfg['can_place'] and t >= self.next_place:
            dec, n_msgs = self._placement(eng, t)
            self._enqueue(t + cfg['place_delay'], 'place', dec); self.ext_msgs += n_msgs
            self.next_place = t + cfg['place_period']

    def _enqueue(self, at, kind, dec):
        self.queue.append((at, kind, dec)); self.queue.sort(key=lambda x: x[0])

    # -- dedup + shaping --------------------------------------------------------------------
    def _local(self, eng, t):
        dec = {}; W = eng.w; files = [tr for tr in eng.active if tr.stream is None and tr.start <= t]
        n_msgs = len(eng.active) + 1
        if self.dedup:
            groups = defaultdict(list)
            for tr in files:
                o = tr.obj
                scope = tr.hh.id if (o.scope == 'household' or not self.peers) else ('isp', tr.isp)
                groups[(o.id, scope)].append(tr)
            for (oid, _), trs in groups.items():
                if len(trs) < 2: continue
                lead = max(trs, key=lambda x: (x.got, -x.q.t))
                rate = lead.agg or 1e-3
                eta = (lead.size - lead.got) / max(rate, 1e-3)
                for tr in trs:
                    if tr is lead: continue
                    lan = W.links[tr.hh.lan].base if tr.hh.id == lead.hh.id else W.links[lead.hh.up].base
                    tail = (tr.size - tr.got) / max(min(lan, W.links[tr.hh.down].base), 1e-3) * .1
                    if t + FOLLOW_MARGIN * eta + tail <= tr.q.deadline:
                        dec.setdefault(tr.q.id, {})['follow'] = True; self.stats['follow_decisions'] += 1
                        n_msgs += 1
        if self.shape:
            by_hh = defaultdict(list)
            for tr in eng.active:
                if tr.start <= t: by_hh[tr.hh.id].append(tr)
            for hid, trs in by_hh.items():
                if not any(x.q.urgent or x.stream is not None for x in trs): continue
                for tr in trs:
                    if tr.q.urgent or tr.stream is not None: continue
                    slack = tr.q.deadline - t - SHAPE_SLACK_S
                    if slack <= 0: continue
                    dec.setdefault(tr.q.id, {})['cap'] = SHAPE_MARGIN * (tr.size - tr.got) / slack
                    self.stats['shape_decisions'] += 1; n_msgs += 1
        return dec, n_msgs

    # -- edge placement ---------------------------------------------------------------------
    def _placement(self, eng, t):
        W = eng.w; out = []; n_msgs = 0
        p_cdn = P.per_mib(min(W.price[c] for c in W.cdns)); p_edge = P.per_mib(W.price['edge'])
        gap = p_cdn - p_edge
        if gap <= 0: return out, len({tr.hh.id for tr in eng.active})
        need = defaultdict(float); devs = defaultdict(set)
        for tr in eng.active:
            if tr.stream is not None: continue
            if self.applied.get(tr.q.id, {}).get('follow'): continue      # already served from a peer
            need[(tr.isp, tr.obj.id)] += tr.size - tr.got; devs[(tr.isp, tr.obj.id)].add(tr.dev.id)
        n_msgs += len({tr.hh.id for tr in eng.active})                    # one aggregate report per gateway
        for key, arr in self.arrivals.items():
            recent = [x for x in arr if t - PLACE_WINDOW_S <= x <= t]
            if len(set(recent)) + len(devs.get(key, ())) < 2: continue
            isp, oid = key; o = W.objs[oid]
            if o.cls == 'stream' or eng.edc[isp] is None or eng.edc[isp].has(oid): continue
            # bytes still needed by active requesters + half an object per recent arrival (repeat demand)
            future = need.get(key, 0.) + .5 * len(recent) * o.size
            storage = o.size / 1024. * P.STORAGE_GB_MONTH / P.HOURS_PER_MONTH
            if future * gap > o.size * P.per_mib(W.price['budget']) + storage:
                out.append((isp, o)); n_msgs += 1
        return out, n_msgs

def make_joint(variant='hierarchical', **kw):
    a = JointIdal(); a.variant = variant
    for k, v in kw.items(): setattr(a, k, v)
    a.name = 'idal_joint' if variant == 'hierarchical' and not kw else f'idal_joint[{variant}' + ''.join(f',{k}={v}' for k, v in kw.items()) + ']'
    return a

ARMS['idal_joint'] = JointIdal
