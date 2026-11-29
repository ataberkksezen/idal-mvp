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
    def weight(self, eng, tr): return 4. if (tr.q.urgent or tr.stream is not None) else 1.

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
