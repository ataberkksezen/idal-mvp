"""Delivery methods (arms) for the v6 simulator. Conventional arms are approximations of deployed
systems, built from their public documentation (COMPETITIVE_CAPABILITIES.md); each docstring
states what is approximated and what differs. Every arm sees the same world (sources, caches,
peers, links); arms differ only in which of them they use and how they plan.
"""
from .engine import Arm

class CdnOnly(Arm):
    """Naive reference: one CDN per request (cheapest whose per-client throughput suits the access
    link), HTTP only. Not a primary comparator."""
    name = 'cdn_only'; cdn_set = 'one'; planner = 'single'; aware = False

class CdnCache(Arm):
    """ISP / site cache programme: pull-through edge cache per ISP and the household/site gateway
    cache, LRU; a hit is served from the nearest cache, a miss from one CDN."""
    name = 'cdn_cache'; cdn_set = 'one'; edge = True; gw = True; planner = 'single'; pull_through = True
    def order_key(self, s): return ({'gw': 0, 'edge': 1}.get(s.cls, 2), s.price, s.key)   # transparent caches first

class P2PAssisted(Arm):
    """Approximation of peer-assisted CDNs / BitTorrent with web seeds: one CDN fetches in parallel
    with every discovered authorized peer (rarest-first and choking are not modelled; peers
    serve at their upload share); commercial SDK fee per P2P byte."""
    name = 'p2p_assisted'; cdn_set = 'one'; peers = True; lan_reuse = True; planner = 'parallel'; p2p_fee = True

class DoLike(Arm):
    """Approximation of Microsoft Delivery Optimization + Connected Cache (public docs, 2026-05):
    parallel download from HTTP source, cache (edge = MCC node, gateway = site cache) and
    group-scoped peers; 1 MiB hashed pieces; HTTP fallback always available. Background requests
    delay the HTTP source by `bg_http_delay` s so peers and cache are tried first (DO's
    'Delay background download from HTTP'). Differences: no access to DO's peer-matching
    internals, no per-device bandwidth policies, content scope is not limited to Microsoft."""
    name = 'do_like'; cdn_set = 'one'; edge = True; gw = True; peers = True; lan_reuse = True; planner = 'parallel'
    pull_through = True
    bg_http_delay = 60.
    def filter(self, eng, tr, srcs, t):
        if tr.q.urgent or tr.stream is not None or t - tr.start >= self.bg_http_delay: return srcs
        cheap = [s for s in srcs if s.cls != 'cdn']
        return cheap or srcs

class SharedFair(DoLike):
    """Conventional shared-bandwidth coordination: do_like plus urgency classes on shared links
    (router QoS / DO foreground vs background priority): urgent flows weight 4, background 1."""
    name = 'shared_fair'
    urgent_w = 4.
    def weight(self, eng, tr): return self.urgent_w if (tr.q.urgent or tr.stream is not None) else 1.

class LpMpcIndep(Arm):
    """IDAL iteration 4-5 engine per user, no coordination: fluid port of v5 ReceiverAwareLpMpc
    (LpMpc pattern LP + aggregate-rate re-check, peers derated) over all CDNs, caches, authorized
    peers and household devices."""
    name = 'lpmpc_indep'; cdn_set = 'all'; edge = True; gw = True; peers = True; lan_reuse = True; planner = 'lpmpc_rx'
    cache_policy = 'gdsf'
    pull_through = True      # equal infrastructure access: the same in-path ISP/site cache as cdn_cache and do_like

class LpMpcBA(LpMpcIndep):
    """lpmpc_indep with bottleneck-aware capacity purchasing (engine._ba_filter), deployable
    receiver-side marginal-capacity estimate."""
    name = 'lpmpc_ba'; ba = 'deploy'

class LpMpcBAPerfect(LpMpcIndep):
    """Diagnostic only (not deployable): bottleneck-aware purchasing with perfect knowledge of
    link capacities and every other flow (counterfactual max-min allocation)."""
    name = 'lpmpc_ba_perfect'; ba = 'perfect'

# helpers ----------------------------------------------------------------------------------------
ARMS = {a.name: a for a in (CdnOnly, CdnCache, P2PAssisted, DoLike, SharedFair, LpMpcIndep, LpMpcBA, LpMpcBAPerfect)}
def make_arm(name, **kw):
    a = ARMS[name]()
    for k, v in kw.items(): setattr(a, k, v)
    return a

# --- remaining conventional baselines (Phase 6) ----------------------------------------------------
class EcdnLike(Arm):
    """Approximation of Microsoft eCDN / peer-assisted streaming SDKs (public docs): peers grouped by
    subnet (same household/site or same ISP only), 1 MiB hashed pieces, commercial per-byte P2P fee.
    Streams: while the buffer holds more than `rescue_s` seconds, segments come from peers and caches
    only; below it, HTTP from one CDN joins concurrently (P2P is late). Files: parallel CDN + peers.
    Uses the same in-path cache as do_like (equal infrastructure). Differences: no access to the
    vendor's peer-selection logic or tracker internals."""
    name = 'ecdn_like'; cdn_set = 'one'; edge = True; gw = True; peers = True; lan_reuse = True; planner = 'parallel'
    pull_through = True; p2p_fee = True
    rescue_s = 10.
    def filter(self, eng, tr, srcs, t):
        srcs = [s for s in srcs if not (s.cls == 'peer' and s.ext)]            # subnet groups: same ISP only
        if tr.stream is not None and tr.stream.buffer > self.rescue_s:
            cheap = [s for s in srcs if s.cls != 'cdn']
            if cheap: return cheap
        return srcs

class CoopCost(Arm):
    """C3/VDX-style cost-aware multi-CDN steering plus cooperative caching: all CDNs visible, one CDN
    at a time (the cheapest whose observed goodput meets the deadline rate, else the fastest), the
    region's edge caches hash-partition the catalogue (an object lives in one edge; misses fill the
    owner), cost-aware GDSF eviction, gateway cache and authorized peers in parallel."""
    name = 'coop_cost'; cdn_set = 'all'; edge = True; gw = True; peers = True; lan_reuse = True; planner = 'steer'
    pull_through = True; coop = True; cache_policy = 'gdsf'

# cost-only reference arms (PREREGISTRATION_V6 sec. 8): change prices, not architecture; never
# candidates for "strongest conventional"
class RefBudgetVolume(CdnOnly):
    """Budget CDN at its volume floor price ($0.002/GB), one CDN, HTTP only."""
    name = 'ref_budget_volume'; cdn_set = 'cheapest'; price_override = {'budget': .002}

class RefZeroEgress(CdnOnly):
    """Zero-egress object storage served direct (R2-like): egress free, the whole catalogue stored
    for the horizon at R2 storage price; throughput as the budget CDN (assumption)."""
    name = 'ref_zero_egress'; cdn_set = 'cheapest'; price_override = {'budget': 0.}; catalogue_storage = True

class RefPublicHosting(CdnOnly):
    """Public model hosting for the AI-model family: model bytes free to the publisher, other
    classes at the budget CDN."""
    name = 'ref_public_hosting'; cdn_set = 'cheapest'; free_cls = ('model',)

for _a in (EcdnLike, CoopCost, RefBudgetVolume, RefZeroEgress, RefPublicHosting): ARMS[_a.name] = _a
REFERENCE_ARMS = ('ref_budget_volume', 'ref_zero_egress', 'ref_public_hosting')
CANDIDATES = ('cdn_cache', 'p2p_assisted', 'do_like', 'ecdn_like', 'lpmpc_indep', 'shared_fair', 'coop_cost')
