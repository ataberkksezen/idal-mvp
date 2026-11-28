"""fetch(): deadline- and cost-aware multi-source acquisition of one object.

Adapted from poc/system.py (Engine.acquire), which ran the same loop against an HLS player.
Scheduling is research LpMpc (sdk/idal_sdk/policy.py) or a single-source/all-source baseline.
"""
import concurrent.futures as cf, hashlib, threading, time
from collections import Counter
from dataclasses import dataclass, field
from .policy import Context, Req, Policy, LpMpc

MIB = 2 ** 20
STATUS = {'ok': 'ok', 'cancelled': 'cancelled', 'timeout': 'timeout', 'down': 'down', 'dropped': 'dropped', 'corrupt': 'dropped'}

class FetchError(Exception): pass
class BudgetExceeded(FetchError): pass

@dataclass
class FetchResult:
    data: bytes
    seconds: float
    deadline: float
    met: bool
    cost_usd: float
    bytes_by_source: dict
    statuses: dict
    quarantined: list
    cold_connections: dict
    requests: list = field(default_factory=list)   # telemetry: (source, chunk, status, bytes, start_s, seconds)

class _Single(Policy):
    """Baseline: one source only (e.g. the cheapest complete source)."""
    family = 'single'; aware = True
    def __init__(self, ctx, src, **kw): super().__init__(ctx, **kw); self.src = src
    def choose(self, t, eligible, est, inflight): return [s for s in eligible if s == self.src]
    def _endgame_all(self, t, inflight, view, on, actions): pass        # one source: no cross-source duplicates

class _All(Policy):
    family = 'hybrid'; aware = True

def make_policy(name, ctx, single=None):
    if name == 'lp_mpc': return LpMpc(ctx, safety=1.3, degrade=1.)
    if name == 'single': return _Single(ctx, single or min(ctx.sources, key=lambda s: ctx.price[s]))
    if name == 'all': return _All(ctx)
    raise ValueError(name)

def fetch(manifest, deadline, sources, budget=None, policy='lp_mpc', single=None, max_seconds=None,
          estimates=None, workers=16):
    """Acquire `manifest.name` from `sources` before `deadline` seconds, minimising cost.

    budget       optional USD ceiling for this fetch; exceeding it raises BudgetExceeded
    policy       'lp_mpc' (default), 'single' (one source) or 'all' (every source, work-conserving)
    estimates    optional {source name: MiB/s} carried over from earlier fetches
    Every chunk is SHA-256 checked against the manifest; a source that serves a bad chunk is
    quarantined for the rest of the fetch. A missed deadline does not fail the fetch; it keeps
    going until max_seconds (default 3 x deadline + 30 s), then raises FetchError.
    """
    by = {s.name: s for s in sources if s.has(manifest.name)}
    if not by: raise FetchError('no source holds ' + manifest.name)
    names = tuple(by)
    if budget is not None and manifest.size / 1e9 * min(by[s].price_per_gb for s in names) > budget:
        raise BudgetExceeded('object cannot be delivered within budget even from the cheapest source')
    ctx = Context(names, {s: by[s].price_per_gb for s in names}, {s: by[s].concurrency for s in names},
                  tuple(frozenset(names) for _ in range(manifest.n)), manifest.chunk / MIB, float(deadline))
    pol = make_policy(policy, ctx, single)
    for s in names: pol.est[s] = (estimates or {}).get(s, by[s].prior_mib_s)
    max_seconds = max_seconds or 3 * deadline + 30
    parts = [None] * manifest.n; inflight = {}; nid = 0; sent = Counter(); stats = Counter(); quarantined = []; log = []
    start = time.monotonic(); cold0 = {s: by[s].cold_connections for s in names}
    def spent(): return sum(by[s].price_per_gb * b / 1e9 for s, b in sent.items())
    with cf.ThreadPoolExecutor(max_workers=workers) as ex:
        def submit(acts, t):
            nonlocal nid
            for s, i, to in acts:
                ev = threading.Event(); a, b = manifest.span(i)
                fu = ex.submit(by[s].fetch_range, manifest.name, a, b, ev, to)
                inflight[fu] = (Req(nid, s, i, t, to), ev); nid += 1
        def stop():
            for _, e in inflight.values(): e.set()
        acts, wake = pol.decide(0., {}); submit(acts, 0.)
        while any(p is None for p in parts):
            t = time.monotonic() - start
            if t > max_seconds: stop(); raise FetchError(f'not complete after {max_seconds:.0f} s')
            if len(quarantined) == len(names): stop(); raise FetchError('every source quarantined (integrity failures)')
            if inflight:
                to = .025 if wake is None else max(0., wake - t)
                fin, _ = cf.wait(list(inflight), timeout=to, return_when=cf.FIRST_COMPLETED)
            else:
                fin = set(); time.sleep(.025)
            t = time.monotonic() - start
            for fu in fin:
                req, ev = inflight.pop(fu); st, got, secs = fu.result()
                if st == 'ok' and hashlib.sha256(got).hexdigest() != manifest.chunks[req.chunk]:
                    st = 'corrupt'
                    if req.source not in quarantined: quarantined.append(req.source)
                    pol.blocked[req.source] = float('inf')
                sent[req.source] += len(got); stats[st] += 1
                log.append((req.source, req.chunk, st, len(got), round(req.started, 4), round(secs, 4)))
                if st == 'ok' and parts[req.chunk] is None: parts[req.chunk] = got
                share = 1 + sum(1 for r, _ in inflight.values() if r.source == req.source)
                cancels = pol.on_result(t, req, STATUS[st], len(got) / MIB, secs, share, {r.id: r for r, _ in inflight.values()})
                if req.source in quarantined: pol.blocked[req.source] = float('inf')
                for _, (r, e) in list(inflight.items()):
                    if r.id in cancels: e.set()
            if budget is not None and spent() > budget: stop(); raise BudgetExceeded(f'spent ${spent():.6f} > budget ${budget:.6f}')
            if all(p is not None for p in parts): break
            acts, wake = pol.decide(t, {r.id: r for r, _ in inflight.values()})
            acts = [a for a in acts if a[0] not in quarantined]
            submit(acts, t)
        stop()
    data = b''.join(parts)
    if hashlib.sha256(data).hexdigest() != manifest.sha256: raise FetchError('whole-object hash mismatch')
    secs = time.monotonic() - start
    if estimates is not None: estimates.update({s: pol.est[s] for s in names})
    return FetchResult(data, secs, deadline, secs <= deadline, spent(), dict(sent), dict(stats), quarantined,
                       {s: by[s].cold_connections - cold0[s] for s in names}, log)
