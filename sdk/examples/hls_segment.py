"""Beachhead example 2: live/popular HLS video, one segment per call, deadline = player buffer.

Sources: a budget CDN ($0.005/GB) and authorised WebRTC-style peers at a P2P-SDK fee
($0.0004/GB). Deadline per segment follows the iteration-4 rule (steer the buffer to ~10 s).
Loopback with emulated rates (EMULATED):

    py -3 sdk/examples/hls_segment.py
"""
import os, random, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from idal_sdk import build_manifest, fetch, HttpRangeSource, PeerSource, RangeServer

SEG_S = 6.; BITRATE_MBIT = 6.
segs = {f'720p/seg{i:03d}.ts': random.Random(i).randbytes(int(BITRATE_MBIT * SEG_S / 8 * 2 ** 20)) for i in range(10)}
mans = {k: build_manifest(k, v, chunk=256 * 1024) for k, v in segs.items()}
cdn = RangeServer(segs, rate_mib_s=4.).start(); peer = RangeServer(segs, rate_mib_s=1.2, token='p').start()
sources = [HttpRangeSource('budget_cdn', .005, base_url=cdn.url), PeerSource('peer', .0004, base_url=peer.url, token='p', concurrency=1, prior_mib_s=1.)]
buf, est, cost, stalls = 0., {}, 0., 0.
for name, m in mans.items():
    deadline = max(.5, min(buf, 4. + .5 * (buf - 8.))) if buf > 0 else 1.
    r = fetch(m, deadline, sources, estimates=est)
    stalls += max(0., r.seconds - buf) if buf > 0 else 0.
    buf = max(0., buf - r.seconds) + SEG_S; cost += r.cost_usd
    print(f'{name}: deadline {deadline:4.1f} s, took {r.seconds:4.2f} s, peer share {r.bytes_by_source.get("peer", 0) / m.size:4.0%}, buffer {buf:4.1f} s')
print(f'total cost ${cost:.6f}, stall {stalls:.2f} s')
cdn.stop(); peer.stop()
