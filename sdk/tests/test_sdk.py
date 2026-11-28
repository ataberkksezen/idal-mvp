"""SDK tests (loopback, emulated networks).   py -3 -m unittest discover -s sdk/tests -t sdk"""
import os, random, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from idal_sdk import build_manifest, fetch, HttpRangeSource, PeerSource, S3CompatibleSource, RangeServer, FetchError, BudgetExceeded

DATA = random.Random(7).randbytes(8 * 2 ** 20)
M = build_manifest('obj.bin', DATA, chunk=256 * 1024)
OBJ = {'obj.bin': DATA}

class Base(unittest.TestCase):
    def setUp(self): self.servers = []
    def tearDown(self):
        for s in self.servers: s.stop()
    def srv(self, **kw):
        s = RangeServer(dict(OBJ), **kw).start(); self.servers.append(s); return s

class TestIntegrity(Base):
    def test_corrupt_peer_quarantined_and_object_intact(self):
        cdn = self.srv(rate_mib_s=8.); bad = self.srv(rate_mib_s=20., corrupt=True)
        src = [HttpRangeSource('cdn', .01, base_url=cdn.url), PeerSource('peer', 0., base_url=bad.url)]
        r = fetch(M, 5., src)
        self.assertEqual(r.data, DATA); self.assertIn('peer', r.quarantined); self.assertGreater(r.statuses.get('corrupt', 0), 0)
    def test_unauthorised_peer_rejected(self):
        cdn = self.srv(rate_mib_s=8.); p = self.srv(rate_mib_s=20., token='secret')
        src = [HttpRangeSource('cdn', .01, base_url=cdn.url), PeerSource('peer', 0., base_url=p.url, token='wrong')]
        r = fetch(M, 5., src)
        self.assertEqual(r.data, DATA); self.assertEqual(r.bytes_by_source.get('peer', 0), 0)
    def test_authorised_peer_used(self):
        cdn = self.srv(rate_mib_s=8.); p = self.srv(rate_mib_s=8., token='secret')
        src = [HttpRangeSource('cdn', .01, base_url=cdn.url), PeerSource('peer', 0., base_url=p.url, token='secret')]
        r = fetch(M, 10., src)
        self.assertEqual(r.data, DATA); self.assertGreater(r.bytes_by_source.get('peer', 0), 0)
    def test_s3_compatible_signer(self):
        s = self.srv(); src = [S3CompatibleSource('r2', 0., signer=lambda o: f'{s.url}/{o}?X-Amz-Signature=test')]
        self.assertEqual(fetch(M, 5., src).data, DATA)

class TestDeadline(Base):
    def test_loose_deadline_prefers_cheap(self):
        cdn = self.srv(rate_mib_s=8.); cheap = self.srv(rate_mib_s=3.)
        src = lambda: [HttpRangeSource('cdn', .05, base_url=cdn.url), HttpRangeSource('cheap', .002, base_url=cheap.url, prior_mib_s=3.)]
        r = fetch(M, 8., src())
        self.assertTrue(r.met); self.assertGreater(r.bytes_by_source.get('cheap', 0), .8 * len(DATA))
        allr = fetch(M, 8., src(), policy='all')
        self.assertLess(r.cost_usd, allr.cost_usd)
    def test_tight_deadline_buys_capacity(self):
        cdn = self.srv(rate_mib_s=10.); cheap = self.srv(rate_mib_s=1.)
        src = [HttpRangeSource('cdn', .05, base_url=cdn.url), HttpRangeSource('cheap', .002, base_url=cheap.url, prior_mib_s=1.)]
        r = fetch(M, 2., src)
        self.assertTrue(r.met, r.seconds); self.assertGreater(r.bytes_by_source.get('cdn', 0), .5 * len(DATA))
    def test_single_policy_uses_one_source(self):
        a = self.srv(rate_mib_s=4.); b = self.srv(rate_mib_s=20.)
        src = [HttpRangeSource('cheap', 0., base_url=a.url), HttpRangeSource('fast', .05, base_url=b.url)]
        r = fetch(M, .5, src, policy='single')
        self.assertEqual(set(r.bytes_by_source), {'cheap'}); self.assertFalse(r.met)
    def test_connection_reuse(self):
        s = self.srv(rate_mib_s=20.); r = fetch(M, 5., [HttpRangeSource('cdn', .01, base_url=s.url, concurrency=2)])
        self.assertLessEqual(r.cold_connections['cdn'], 2)

class TestFailure(Base):
    def test_source_outage_mid_transfer(self):
        cdn = self.srv(rate_mib_s=6.); peer = self.srv(rate_mib_s=6., outage=(.4, 99.))
        src = [HttpRangeSource('cdn', .05, base_url=cdn.url), PeerSource('peer', 0., base_url=peer.url, prior_mib_s=6.)]
        r = fetch(M, 4., src)
        self.assertEqual(r.data, DATA); self.assertGreater(r.bytes_by_source['cdn'], 0)
    def test_dead_host(self):
        cdn = self.srv(rate_mib_s=8.)
        src = [HttpRangeSource('cdn', .05, base_url=cdn.url), PeerSource('peer', 0., base_url='http://127.0.0.1:9')]
        self.assertEqual(fetch(M, 5., src).data, DATA)
    def test_all_sources_down_raises(self):
        with self.assertRaises(FetchError):
            fetch(M, .5, [HttpRangeSource('a', .01, base_url='http://127.0.0.1:9')], max_seconds=2.)
    def test_all_corrupt_raises(self):
        bad = self.srv(corrupt=True)
        with self.assertRaises(FetchError): fetch(M, 2., [PeerSource('p', 0., base_url=bad.url)], max_seconds=5.)
    def test_budget(self):
        s = self.srv()
        with self.assertRaises(BudgetExceeded): fetch(M, 5., [HttpRangeSource('cdn', 1000., base_url=s.url)], budget=.001)

if __name__ == '__main__': unittest.main()
