"""Phase 6 Workstream D: identical-workload pilot across real (or emulated) sources.

    py -3 pilot/run_pilot.py --config pilot/config.json --out pilot/results/<run>
    py -3 pilot/emulated.py                       # loopback + emulated rates, for harness testing

config.json:
  {"network_label": "loopback" | "emulated" | "independent_internet",
   "hosts": {"<source>": "who runs it, where, which access link"},
   "sources": [{"name", "kind": "http"|"s3"|"peer", "url", "price_per_gb", "concurrency", "token"?, "prior_mib_s"?}],
   "objects": [{"manifest": "path/to/<object>.manifest.json"}],
   "deadlines_s": [...], "repeats": 3, "methods": ["single_cheapest", "all_sources", "lp_mpc"]}

Every method sees the same objects, deadlines and sources, in an interleaved order (repeat x
object x deadline x method, method order rotated) so slow drifts in the network hit all methods.
Per fetch it records cost, completion time, deadline met, integrity, cold connections and
per-request (source, bytes, seconds), from which per-source throughput traces are derived.
"""
import argparse, json, os, statistics, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'sdk'))
from idal_sdk import Manifest, fetch, HttpRangeSource, S3CompatibleSource, PeerSource, FetchError

def make_sources(cfg):
    out = []
    for s in cfg['sources']:
        kw = dict(name=s['name'], price_per_gb=s['price_per_gb'], concurrency=s.get('concurrency', 2), prior_mib_s=s.get('prior_mib_s', 4.))
        if s['kind'] == 'peer': out.append(PeerSource(base_url=s['url'], token=s.get('token', ''), **kw))
        elif s['kind'] == 's3': u = s['url'].rstrip('/'); out.append(S3CompatibleSource(signer=lambda o, u=u: f'{u}/{o}', **kw))
        else: out.append(HttpRangeSource(base_url=s['url'], **kw))
    return out

def run(cfg, out):
    out.mkdir(parents=True, exist_ok=True); label = cfg['network_label']
    mans = [Manifest.from_json(Path(o['manifest']).read_text()) for o in cfg['objects']]
    methods = cfg.get('methods', ['single_cheapest', 'all_sources', 'lp_mpc'])
    log = open(out / 'fetches.jsonl', 'w'); k = 0
    for rep in range(cfg.get('repeats', 3)):
        for m in mans:
            for d in cfg['deadlines_s']:
                order = methods[k % len(methods):] + methods[:k % len(methods)]; k += 1
                for meth in order:
                    srcs = make_sources(cfg)                      # fresh pools: every method pays its own setup
                    pol = {'single_cheapest': 'single', 'all_sources': 'all', 'lp_mpc': 'lp_mpc'}[meth]
                    t0 = time.time()
                    try:
                        r = fetch(m, d, srcs, policy=pol); rec = dict(ok=True, seconds=r.seconds, met=r.met, cost_usd=r.cost_usd, bytes=r.bytes_by_source,
                                                                      statuses=r.statuses, quarantined=r.quarantined, cold=r.cold_connections,
                                                                      setup_s={s.name: s.setup_seconds for s in srcs}, requests=r.requests, integrity=1.0)
                    except FetchError as e:
                        rec = dict(ok=False, error=str(e), seconds=time.time() - t0, met=False, integrity=0.0)
                    for s in srcs: s.close()
                    rec.update(network_label=label, method=meth, object=m.name, size=m.size, deadline=d, repeat=rep, wall_start=t0)
                    log.write(json.dumps(rec) + '\n'); log.flush()
                    print(f"[{label}] rep {rep} {m.name} d={d}s {meth:16s} {rec['seconds']:6.2f}s met={rec['met']} cost=${rec.get('cost_usd', float('nan')):.6f}", flush=True)
    log.close(); summarise(out)

def summarise(out):
    R = [json.loads(l) for l in open(out / 'fetches.jsonl')]
    label = R[0]['network_label']; S = {}
    for meth in sorted({r['method'] for r in R}):
        X = [r for r in R if r['method'] == meth]; ok = [r for r in X if r['ok']]
        secs = sorted(r['seconds'] for r in X)
        S[meth] = dict(n=len(X), completed=len(ok), deadline_met=sum(r['met'] for r in X) / len(X), integrity=sum(r['integrity'] for r in X) / len(X),
                       cost_usd=sum(r.get('cost_usd', 0) for r in ok), gb=sum(r['size'] for r in ok) / 1e9,
                       median_s=statistics.median(secs), p95_s=secs[min(len(secs) - 1, int(.95 * len(secs)))],
                       cold_connections=sum(sum(r['cold'].values()) for r in ok), corrupt_chunks=sum(r['statuses'].get('corrupt', 0) for r in ok))
        S[meth]['usd_per_gb'] = S[meth]['cost_usd'] / max(S[meth]['gb'], 1e-12)
    # per-source throughput trace (ok requests only), for one-time simulator recalibration
    tr = {}
    for r in R:
        for src, chunk, st, b, start, secs in r.get('requests', []):
            if st == 'ok' and secs > 0: tr.setdefault(src, []).append(b / 2 ** 20 / secs)
    traces = {s: dict(n=len(v), median_mib_s=statistics.median(v), p10=sorted(v)[int(.1 * len(v))], p90=sorted(v)[int(.9 * len(v))],
                      cv=statistics.pstdev(v) / max(statistics.mean(v), 1e-9)) for s, v in tr.items() if v}
    setup = {}
    for r in R:
        for s, v in r.get('setup_s', {}).items(): setup.setdefault(s, []).extend(v)
    setup = {s: dict(n=len(v), median_s=statistics.median(v)) for s, v in setup.items() if v}
    # non-inferiority of lp_mpc against each comparator (download margins, PREREGISTRATION_PHASE6.md 5.3)
    ni = {}
    if 'lp_mpc' in S:
        for ref in S:
            if ref == 'lp_mpc': continue
            a, b = S['lp_mpc'], S[ref]
            ni[ref] = dict(deadline_diff_pp=100 * (a['deadline_met'] - b['deadline_met']), p95_ratio=a['p95_s'] / max(b['p95_s'], 1e-9),
                           cost_saving=1 - a['usd_per_gb'] / b['usd_per_gb'] if b['usd_per_gb'] > 0 else None,
                           non_inferior_point=(a['deadline_met'] - b['deadline_met'] >= -.02 and a['p95_s'] <= 1.10 * b['p95_s'] and a['integrity'] == 1.0))
    summ = dict(network_label=label, counts_for_pilot_gate=(label == 'independent_internet'), methods=S, source_throughput=traces, connection_setup=setup, lp_mpc_vs=ni)
    (out / 'summary.json').write_text(json.dumps(summ, indent=1) + '\n'); print(json.dumps(summ, indent=1)); return summ

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--config', required=True); p.add_argument('--out', required=True); a = p.parse_args()
    run(json.loads(Path(a.config).read_text()), Path(a.out))
