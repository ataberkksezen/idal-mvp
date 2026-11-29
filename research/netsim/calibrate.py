"""Calibration gate (NETWORK_ARCHITECTURE.md sec. 2.1): flow-level engine vs the chunk-level
simulator of iterations 1-5 (research/sim.py with policies.LpMpc) on the same single-download
traces (v2 generator, fresh seed string 'v6cal').

The fluid world built from a trace has one household (receiver bottleneck = trace bottleneck),
and one 'CDN-like' source per trace source with that source's goodput series as its per-client
cap, its price, latency, setup cost and the share of chunks it holds. Shared upstream groups
become shared links. Loss-burst resets fail the source's in-flight pieces, as in the chunk simulator.

Gate: median relative error of completion time <= 10% and relative error of total cost <= 3%.
    python -m research.netsim.calibrate [n]
"""
import json, math, statistics, sys
from pathlib import Path
from ..traces_v2 import make_trace_v2, TRAIN_FAMILIES
from ..sim import simulate as chunk_sim, context
from ..policies import LpMpc
from . import world as Wd
from .engine import simulate as fluid_sim
from .arms import LpMpcIndep

INF = 1e6

def fluid_world(tr):
    links = []
    def L(name, base, ser=None):
        links.append(Wd.Link(len(links), name, base, ser=ser, per=1., scale=1.)); return links[-1].id
    n = tr.n_slots
    bn = L('down', 0., ser=tr.bottleneck) if tr.bottleneck else L('down', INF)
    hh = Wd.Household(0, 0, 0, 'cal', bn, L('up', INF), L('lan', INF))
    dev = Wd.Device(0, 0, 'pc', INF, 1., True, online=[(0., INF)]); hh.devices = [0]
    obj = Wd.Obj(0, 'file', tr.n_chunks * tr.chunk_mib if tr.need is None else tr.need * tr.chunk_mib, 0, 'household')
    req = Wd.Request(0, 0., 0, 0, tr.deadline, True)
    group_of = {}
    for members, caps in (tr.groups or ()):
        gl = L('group', 0., ser=list(caps))
        for m in members: group_of[m] = gl
    N = lambda s: 'src_' + s          # prefix: trace source names ('edge') must not collide with world price keys
    peering = {(N(s), 0): group_of.get(s, L('peer_' + s, INF)) for s in tr.sources}
    cdn_flow = {(N(s), 0): (1., tr.rate[s]) for s in tr.sources}
    avail = {N(s): sum(1 for h in tr.holders if s in h) / len(tr.holders) for s in tr.sources}
    price = {N(s): tr.price[s] * 1024. for s in tr.sources}; price.update(edge=0., p2p_fee=0., budget=0., premium=0.)
    feats = dict(cdn_avail=avail, src_lat={N(s): v for s, v in tr.latency.items()},
                 src_setup={N(s): v for s, v in (tr.setup or {}).items()},
                 src_conc={N(s): v for s, v in tr.concurrency.items()}, piece_mib=tr.chunk_mib,
                 src_resets={N(s): list(v) for s, v in (tr.resets or {}).items()}, timeout_mode='completion')
    return Wd.World(f'cal|{tr.seed}', 'calibration', 1, tr.slot, n, tr.slot, 0., links, [hh], [dev], [obj], [req],
                    1, 1, tuple(N(s) for s in tr.sources), price, [L('agg', INF)], [L('aggu', INF)], peering, [L('edge', INF)],
                    cdn_flow, [0.], feats, res=tr.slot)

def run(n=50, seed='v6cal'):
    rows = []
    for i in range(n):
        fam = TRAIN_FAMILIES[i % len(TRAIN_FAMILIES)]
        tr = make_trace_v2(seed, fam, i)
        c = chunk_sim(tr, LpMpc(context(tr)))
        w = fluid_world(tr); arm = LpMpcIndep(); arm.edge = arm.gw = arm.peers = arm.lan_reuse = False
        arm.planner = 'lpmpc'                  # the same policy as the chunk side (policies.LpMpc)
        s, fr = fluid_sim(w, arm, plan_s=tr.slot)
        f_t = fr[0]['done'] if fr and not fr[0]['unfinished'] else math.inf
        rows.append(dict(i=i, family=fam, chunk_s=c['seconds'] if c['completed'] else math.inf, fluid_s=f_t,
                         chunk_cost=c['cost'], fluid_cost=s['cost_total'], chunk_met=c['deadline_met'],
                         fluid_met=bool(fr and fr[0]['met'])))
    fin = [r for r in rows if math.isfinite(r['chunk_s']) and math.isfinite(r['fluid_s'])]
    t_err = [abs(r['fluid_s'] - r['chunk_s']) / r['chunk_s'] for r in fin]
    cost_err = abs(sum(r['fluid_cost'] for r in rows) - sum(r['chunk_cost'] for r in rows)) / sum(r['chunk_cost'] for r in rows)
    out = dict(n=n, both_finished=len(fin), median_time_err=statistics.median(t_err) if t_err else None,
               p90_time_err=sorted(t_err)[int(.9 * len(t_err))] if t_err else None, total_cost_err=cost_err,
               signed_cost=(sum(r['fluid_cost'] for r in rows) / sum(r['chunk_cost'] for r in rows)) - 1,
               met_agree=sum(r['chunk_met'] == r['fluid_met'] for r in rows) / n)
    out['gate_pass'] = bool(out['median_time_err'] is not None and out['median_time_err'] <= .10 and cost_err <= .03)
    return out, rows

def run_network(n=50, seed='v6cal'):
    """Network-model check with identical, trivial policies in both simulators (single CDN source;
    every source in parallel), so differences come from the network model, not from the planner."""
    from ..policies import CdnOnly, HybridAll
    from .engine import Arm
    class FSingle(Arm):
        name = 'single'; planner = 'single'; aware = False                          # CdnOnly is not deadline-aware
        def order_key(self, s): return (0 if s.key == ('cdn', 'src_cdn') else 1, s.key)
    class FPar(Arm): name = 'parallel'; planner = 'parallel'; aware = False      # HybridAll is not deadline-aware
    out = {}
    for label, cp, fa in (('cdn_only', CdnOnly, FSingle), ('hybrid_all', HybridAll, FPar)):
        te, sg = [], []; cc = fc = 0.
        for i in range(n):
            tr = make_trace_v2(seed, TRAIN_FAMILIES[i % len(TRAIN_FAMILIES)], i)
            c = chunk_sim(tr, cp(context(tr))); s, fr = fluid_sim(fluid_world(tr), fa(), plan_s=tr.slot)
            if c['completed'] and fr and not fr[0]['unfinished']:
                e = (fr[0]['done'] - c['seconds']) / c['seconds']; te.append(abs(e)); sg.append(e)
            cc += c['cost']; fc += s['cost_total']
        out[label] = dict(n=len(te), median_time_err=statistics.median(te), median_signed=statistics.median(sg),
                          p90_time_err=sorted(te)[int(.9 * len(te))], total_cost_err=fc / cc - 1)
    return out

def scale_trace(tr, size=256., chunk=1.):
    """A v2 trace scaled to a large download (default 256 MiB in 1 MiB pieces): same sources,
    prices, latencies, setup costs, resets and shares of pieces held; deadline scaled with size;
    goodput, bottleneck and group series tiled over the longer horizon (<= 900 s). Diagnostic for
    the transfer sizes the v6 experiments use; the v2 generator stops at 64 MiB."""
    import dataclasses, random
    r = random.Random(f'v6large|{tr.seed}')
    n = int(size / chunk); f = size / (tr.n_chunks * tr.chunk_mib)
    frac = {s: sum(1 for h in tr.holders if s in h) / len(tr.holders) for s in tr.sources}
    holders = tuple(frozenset(s for s in tr.sources if frac[s] >= 1 or r.random() < frac[s]) | {'cdn'} for _ in range(n))
    dl = tr.deadline * f; H = min(int(math.ceil(max(3 * dl, 60.) / tr.slot)), int(900 / tr.slot))
    tile = lambda xs: [xs[k % len(xs)] for k in range(H)]
    return dataclasses.replace(tr, size_mib=size, n_chunks=n, chunk_mib=chunk, holders=holders, deadline=dl,
                               rate={s: tile(v) for s, v in tr.rate.items()},
                               bottleneck=tile(tr.bottleneck) if tr.bottleneck else None,
                               groups=tuple((m, tile(list(c))) for m, c in (tr.groups or ())))

def run_large(n=20, seed='v6cal'):
    """LP-MPC and all-parallel on scaled 256 MiB traces (fluid re-plans every 4 slots)."""
    from ..policies import HybridAll
    from .engine import Arm
    class FPar(Arm): name = 'parallel'; planner = 'parallel'; aware = False
    out = {}
    for label in ('lpmpc', 'hybrid_all'):
        te, sg = [], []; cc = fc = 0.
        for i in range(n):
            tr = scale_trace(make_trace_v2(seed, TRAIN_FAMILIES[i % len(TRAIN_FAMILIES)], i))
            c = chunk_sim(tr, LpMpc(context(tr)) if label == 'lpmpc' else HybridAll(context(tr)))
            if label == 'lpmpc':
                arm = LpMpcIndep(); arm.edge = arm.gw = arm.peers = arm.lan_reuse = False; arm.planner = 'lpmpc'
            else: arm = FPar()
            s, fr = fluid_sim(fluid_world(tr), arm, plan_s=tr.slot * 4)
            if c['completed'] and fr and not fr[0]['unfinished']:
                x = (fr[0]['done'] - c['seconds']) / c['seconds']; te.append(abs(x)); sg.append(x)
            cc += c['cost']; fc += s['cost_total']
        out[label] = dict(n=len(te), median_time_err=statistics.median(te), median_signed=statistics.median(sg),
                          p90_time_err=sorted(te)[int(.9 * len(te))], total_cost_err=fc / cc - 1)
    return out

if __name__ == '__main__':
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 50
    seed = sys.argv[2] if len(sys.argv) > 2 else 'v6cal'
    out, rows = run(n, seed); net = run_network(n, seed); large = run_large(min(n, 20), seed)
    d = Path(__file__).resolve().parents[2] / 'research_results_v6' / 'calibration'; d.mkdir(parents=True, exist_ok=True)
    (d / f'calibration_{seed}.json').write_text(json.dumps(dict(summary=out, network_model=net, large=large, rows=rows), indent=1, default=str))
    print(json.dumps(dict(lpmpc=out, network_model=net, large_256mib=large), indent=1))
