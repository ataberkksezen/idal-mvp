"""Beachhead example 1: a game patch / model-weight file with hours of slack.

Sources: a zero-egress bucket (R2-style S3-compatible URL, $0/GB egress), two authorised peers
(free) and a budget CDN ($0.005/GB) as the always-complete backup.
Runs on loopback with emulated rates (EMULATED, not an internet measurement):

    py -3 sdk/examples/large_object_patch.py
"""
import os, random, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from idal_sdk import build_manifest, fetch, HttpRangeSource, S3CompatibleSource, PeerSource, RangeServer

data = random.Random(1).randbytes(64 * 2 ** 20)
man = build_manifest('patch-1.2.3.pak', data, chunk=4 * 2 ** 20)   # in production: from the publisher, signed
objs = {man.name: data}
bucket = RangeServer(objs, rate_mib_s=6.).start(); cdn = RangeServer(objs, rate_mib_s=20.).start()
p1 = RangeServer(objs, rate_mib_s=3., token='t1').start(); p2 = RangeServer(objs, rate_mib_s=2., token='t2', outage=(4., 99.)).start()
sources = [HttpRangeSource('budget_cdn', .005, base_url=cdn.url, concurrency=4),
           S3CompatibleSource('r2_bucket', 0., signer=lambda o: f'{bucket.url}/{o}', concurrency=4),
           PeerSource('peer_1', 0., base_url=p1.url, token='t1', concurrency=1, prior_mib_s=2.),
           PeerSource('peer_2', 0., base_url=p2.url, token='t2', concurrency=1, prior_mib_s=2.)]
for deadline in (60., 6.):
    r = fetch(man, deadline, sources)
    print(f'deadline {deadline:>4.0f} s: {r.seconds:5.2f} s met={r.met} cost=${r.cost_usd:.6f} '
          f'bytes={ {k: round(v / 2**20, 1) for k, v in r.bytes_by_source.items()} } MiB quarantined={r.quarantined}')
for s in (bucket, cdn, p1, p2): s.stop()
