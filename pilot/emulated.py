"""Emulated pilot (loopback, paced servers): tests the pilot harness end to end. Its results are
EMULATED and cannot pass the pilot gate.

    py -3 pilot/emulated.py [--size-mib 48] [--repeats 2]

Beachhead workload: large objects with slack (model shards / game patch files).
Sources, with rates drawn from residential-uplink and budget-CDN-like ranges (assumptions):
  r2_bucket   zero-egress bucket       $0/GB       ~5 MiB/s, slow random walk
  budget_cdn  budget CDN               $0.005/GB   ~15 MiB/s
  peer_home   authorised residential   $0/GB       ~2 MiB/s, drops out for 20 s every 90 s
"""
import argparse, json, math, os, random, sys, tempfile
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE.parent / 'sdk')); sys.path.insert(0, str(HERE))
from idal_sdk import build_manifest, RangeServer
import run_pilot

def walk(base, seed, sigma=.25):
    r = random.Random(seed); pts = [base]
    for _ in range(4000): pts.append(max(.2 * base, min(2 * base, pts[-1] * math.exp(r.gauss(0, sigma * .1)))))
    return lambda t: pts[min(int(t * 4), len(pts) - 1)]

def main():
    p = argparse.ArgumentParser(); p.add_argument('--size-mib', type=int, default=48); p.add_argument('--repeats', type=int, default=2); a = p.parse_args()
    tmp = Path(tempfile.mkdtemp(prefix='idal_pilot_')); objs = {}; objects = []
    for i in range(2):
        name = f'model-shard-{i:02d}.safetensors'; data = random.Random(i).randbytes(a.size_mib * 2 ** 20); objs[name] = data
        mf = tmp / (name + '.manifest.json'); mf.write_text(build_manifest(name, data, chunk=4 * 2 ** 20).to_json()); objects.append(dict(manifest=str(mf)))
    peer_rate = lambda t: 0. if (t % 90) > 70 else 2.
    srv = dict(r2_bucket=RangeServer(objs, rate_mib_s=walk(5., 1), latency=.03, setup_s=.05).start(),
               budget_cdn=RangeServer(objs, rate_mib_s=15., latency=.02, setup_s=.04).start(),
               peer_home=RangeServer(objs, rate_mib_s=peer_rate, latency=.05, setup_s=.3, token='peer-token').start())
    cfg = dict(network_label='emulated', hosts={k: 'loopback 127.0.0.1, paced by RangeServer (emulated)' for k in srv},
               sources=[dict(name='budget_cdn', kind='http', url=srv['budget_cdn'].url, price_per_gb=.005, concurrency=4),
                        dict(name='r2_bucket', kind='s3', url=srv['r2_bucket'].url, price_per_gb=0., concurrency=4),
                        dict(name='peer_home', kind='peer', url=srv['peer_home'].url, price_per_gb=0., concurrency=1, token='peer-token', prior_mib_s=2.)],
               objects=objects, deadlines_s=[30., 6.], repeats=a.repeats, methods=['single_cheapest', 'all_sources', 'lp_mpc'])
    out = HERE / 'results' / 'emulated'
    (out).mkdir(parents=True, exist_ok=True); (out / 'config.json').write_text(json.dumps(cfg, indent=1))
    run_pilot.run(cfg, out)
    # raw server-side upload traces
    with open(out / 'upload_traces.jsonl', 'w') as fh:
        for k, s in srv.items():
            for r in s.log: fh.write(json.dumps(dict(source=k, **r)) + '\n')
    for s in srv.values(): s.stop()

if __name__ == '__main__': main()
