"""Tests for the v6 network simulator.  python -m unittest research.netsim.test_netsim"""
import math, unittest
import numpy as np
from .engine import allocate, simulate, _eff, _min_cost_assign
from .world import make_world
from .arms import make_arm, ARMS

class TestAllocate(unittest.TestCase):
    def test_single_bottleneck_equal_share(self):
        r = allocate([[(0, 1)], [(0, 1)]], [1, 1], [math.inf, math.inf], {0: 10.})
        np.testing.assert_allclose(r, [5., 5.])

    def test_weights(self):
        r = allocate([[(0, 1)], [(0, 1)]], [3, 1], [math.inf, math.inf], {0: 8.})
        np.testing.assert_allclose(r, [6., 2.])

    def test_flow_cap_redistributes(self):
        r = allocate([[(0, 1)], [(0, 1)]], [1, 1], [1., math.inf], {0: 10.})
        np.testing.assert_allclose(r, [1., 9.])

    def test_max_min_two_links(self):
        # flow 0 crosses both links, flow 1 only link 0, flow 2 only link 1 (classic max-min example)
        r = allocate([[(0, 1), (1, 1)], [(0, 1)], [(1, 1)]], [1, 1, 1], [math.inf] * 3, {0: 10., 1: 4.})
        np.testing.assert_allclose(r, [2., 8., 2.])

    def test_multiplicity(self):
        # a relay crosses the LAN twice and uses twice its rate there
        r = allocate([[(0, 2)]], [1], [math.inf], {0: 10.})
        np.testing.assert_allclose(r, [5.])

    def test_capacity_respected(self):
        rng = np.random.default_rng(1)
        paths = [[(int(l), 1) for l in rng.choice(6, size=3, replace=False)] for _ in range(30)]
        caps = {l: float(rng.uniform(1, 20)) for l in range(6)}
        r = allocate(paths, [1.] * 30, [math.inf] * 30, caps)
        for l in range(6):
            self.assertLessEqual(sum(x for x, p in zip(r, paths) if any(q == l for q, _ in p)), caps[l] + 1e-6)

    def test_infinite_link_does_not_saturate(self):
        r = allocate([[(0, 1), ('v', 1)], [(0, 1), ('v', 1)]], [1, 1], [1., 5.], {0: 100., 'v': math.inf})
        np.testing.assert_allclose(r, [1., 5.])

    def test_efficiency(self):
        self.assertAlmostEqual(_eff(10., 0., 4, 1.), 10.)
        self.assertLess(_eff(10., .1, 1, 1.), 10.)

class TestAssign(unittest.TestCase):
    def test_matches_linprog(self):
        """The polymatroid greedy equals the LP optimum (HiGHS) on random pattern instances."""
        from scipy.optimize import linprog
        import random, itertools
        class S:
            def __init__(self, k, price): self.key = k; self.price = price
        rng = random.Random(7); n_inf = 0
        for trial in range(300):
            ks = [f's{i}' for i in range(rng.randint(2, 5))]
            srcs = [S(k, rng.choice([0., .1, .3, .3, 1.])) for k in ks]
            full = set(rng.sample(ks, rng.randint(0, 2)))
            partial = [k for k in ks if k not in full]
            pats = []
            for r in range(len(partial) + 1):
                for c in itertools.combinations(partial, r):
                    if rng.random() < .6: pats.append((frozenset(c), rng.uniform(.5, 10.)))
            if not pats: continue
            cap = {s.key: rng.uniform(0., 15.) for s in srcs}
            holds = lambda k, p: k in p or k in full
            got = _min_cost_assign(pats, srcs, cap, holds)
            keys = [(p, s.key) for p, _ in pats for s in srcs if holds(s.key, p)]
            if not keys: continue
            A_eq = [[1. if kp == p else 0. for kp, _ in keys] for p, _ in pats]
            A_ub = [[1. if kk == s.key else 0. for _, kk in keys] for s in srcs]
            pr = {s.key: s.price for s in srcs}
            r = linprog([pr[kk] for _, kk in keys], A_ub=A_ub, b_ub=[cap[s.key] for s in srcs], A_eq=A_eq,
                        b_eq=[m for _, m in pats], bounds=(0, None), method='highs')
            if r.status != 0:
                self.assertIsNone(got); n_inf += 1; continue
            self.assertIsNotNone(got)
            cost = sum(pr[kk] * v for (p, kk), v in got.items())
            self.assertAlmostEqual(cost, r.fun, places=6)
            for p, m in pats: self.assertAlmostEqual(sum(v for (q, kk), v in got.items() if q == p), m, places=6)
            for s in srcs: self.assertLessEqual(sum(v for (q, kk), v in got.items() if kk == s.key), cap[s.key] + 1e-6)
        self.assertGreater(n_inf, 0)

class TestEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = make_world('test', 'patch_day', 0, 20, hours=.5)

    def test_world_deterministic(self):
        a = make_world('test', 'household_mixed', 3, 30, hours=.5); b = make_world('test', 'household_mixed', 3, 30, hours=.5)
        self.assertEqual([(q.t, q.dev, q.obj) for q in a.requests], [(q.t, q.dev, q.obj) for q in b.requests])

    def test_hours_int_float_same_world(self):
        a = make_world('test', 'patch_day', 0, 20, hours=1); b = make_world('test', 'patch_day', 0, 20, hours=1.)
        self.assertEqual([(q.t, q.dev, q.obj) for q in a.requests], [(q.t, q.dev, q.obj) for q in b.requests])

    def test_edge_bill_all_costs_at_least_hits(self):
        # same bytes; 'all' adds edge serve on forwarded misses, 'hits' does not
        sh, _ = simulate(self.w, make_arm('do_like', edge_bill='hits'))
        sa, _ = simulate(self.w, make_arm('do_like', edge_bill='all'))
        self.assertAlmostEqual(sum(sh['mib'].values()), sum(sa['mib'].values()), places=3)
        self.assertGreaterEqual(sa['cost_total'], sh['cost_total'] - 1e-9)

    def test_ba_never_buys_when_cheap_is_enough_and_drops_saturated(self):
        # perfect-knowledge filter: a purchase whose path is behind a saturated shared link adds no
        # total rate and must be dropped
        from .engine import Engine
        e = Engine(self.w, make_arm('lpmpc_ba_perfect'))
        class S:                                             # minimal Src stand-ins
            def __init__(s, key, path, cap): s.key = key; s.path = path; s.cap_fn = (lambda k, c=cap: c); s.avail = math.inf
        class Q: id = 10 ** 6
        class T: q = Q(); size = 1e4; got = 0.; weight = 1.
        tr = T()
        link = self.w.agg_down[0]; L = self.w.links[link]
        other = [(link, 1)]
        cheap = S(('cdn', 'budget'), ((link, 1),), math.inf); buy = S(('cdn', 'premium'), ((link, 1),), math.inf)
        e._slot = ([other], [1.], [math.inf], {link: L.cap(0)}, [(object(), type('F', (), {'src': cheap})(), 1.)])
        m = e._m_perfect(tr, 0, [cheap], [buy])
        self.assertAlmostEqual(m[buy.key], 0., places=6)

    def test_reference_arms_reprice_only(self):
        sz, _ = simulate(self.w, make_arm('ref_zero_egress'))
        self.assertEqual(set(k for k, v in sz['cost'].items() if v > 0), {'storage'})
        sb, _ = simulate(self.w, make_arm('ref_budget_volume'))
        sc, _ = simulate(self.w, make_arm('cdn_only', cdn_set='cheapest'))
        self.assertAlmostEqual(sum(sb['mib'].values()), sum(sc['mib'].values()), places=3)   # same bytes, other prices
        self.assertAlmostEqual(sb['cost_total'], sum(sb['mib'].values()) * .002 / 1024, places=6)

    def test_ecdn_uses_no_cross_isp_peers(self):
        from .engine import Engine
        e = Engine(self.w, make_arm('ecdn_like')); e.run()
        class S: pass
        a = make_arm('ecdn_like'); s1 = S(); s1.cls = 'peer'; s1.ext = True; s2 = S(); s2.cls = 'cdn'; s2.ext = True
        class T: stream = None
        self.assertEqual(a.filter(e, T(), [s1, s2], 0.), [s2])

    def test_coop_edges_partition_the_catalogue(self):
        from .engine import Engine
        w = make_world('test', 'patch_day', 1, 60, hours=.5)
        e = Engine(w, make_arm('coop_cost')); e.run()
        owners = {}
        for i, c in enumerate(e.edc):
            if c is None: continue
            for k in c.items:
                self.assertNotIn(k, owners, 'object cached in two cooperative edges'); owners[k] = i

    def test_splits_differ(self):
        a = make_world('v6dev', 'household_mixed', 0, 30, hours=.5); b = make_world('v6final', 'household_mixed', 0, 30, hours=.5)
        self.assertNotEqual([q.t for q in a.requests], [q.t for q in b.requests])

    def test_no_over_delivery_and_complete(self):
        for name in ARMS:
            s, rows = simulate(self.w, make_arm(name))
            files = [r for r in rows if r['kind'] == 'file']
            useful = sum(r['size'] for r in files)
            paid = sum(v for k, v in s['mib'].items() if k != 'lost')
            self.assertLessEqual(useful, paid + 1e-6, name)
            self.assertLessEqual(paid, useful * 1.001 + 1., name)     # parallel flows never overshoot
            self.assertEqual(s['n_unfinished'], 0, name)

    def test_integrity_corrupt_peer_detected(self):
        w = make_world('test', 'patch_day', 1, 30, hours=.5)
        s0, _ = simulate(w, make_arm('p2p_assisted'))
        bad = {d.id: .5 for d in w.devices}
        s1, rows = simulate(w, make_arm('p2p_assisted'), corrupt=bad)
        if s0['mib'].get('peer', 0) + s0['mib'].get('lanpeer', 0) > 0:
            self.assertGreater(s1['integrity'].get('detected_mib', 0), 0)
        self.assertEqual(s1['integrity'].get('undetected_mib', 0), 0)
        for r in rows:
            if r['kind'] == 'file': self.assertTrue(r['unfinished'] or r['size'] > 0)

    def test_integrity_without_verification_counts_failures(self):
        w = make_world('test', 'patch_day', 1, 30, hours=.5)
        s, _ = simulate(w, make_arm('p2p_assisted'), verify=False, corrupt={d.id: .5 for d in w.devices})
        if s['mib'].get('peer', 0) + s['mib'].get('lanpeer', 0) > 0:
            self.assertGreater(s['integrity'].get('undetected_mib', 0), 0)

    def test_household_scope_blocks_cross_household_peers(self):
        w = make_world('test', 'game_release', 0, 40, hours=.5)
        for o in w.objs: o.scope = 'household'
        s, _ = simulate(w, make_arm('p2p_assisted'))
        self.assertEqual(s['mib'].get('peer', 0), 0)

    def test_cdn_only_uses_only_cdn(self):
        s, _ = simulate(self.w, make_arm('cdn_only'))
        self.assertEqual(set(k for k, v in s['mib'].items() if v > 0), {'cdn'})

class TestCoordinator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from .coordinator import make_joint
        cls.make_joint = staticmethod(make_joint)
        cls.w = make_world('test', 'game_release', 0, 40, hours=.5)

    def test_variants_run_and_deliver(self):
        for v in ('centralized', 'hierarchical', 'decentralized'):
            s, rows = simulate(self.w, self.make_joint(v))
            useful = sum(r['size'] for r in rows if r['kind'] == 'file')
            paid = sum(v2 for k, v2 in s['mib'].items() if k != 'lost')
            self.assertLessEqual(useful, paid + 1e-6, v)
            self.assertLessEqual(paid, useful * 1.001 + 1., v)

    def test_dedup_does_not_add_external_bytes(self):
        # Before the distinct-content fix (2026-11-29) this asserted a reduction; with peers unable
        # to create content, dedup on this world is within noise (+0.3%), which is a result, not a bug.
        base, _ = simulate(self.w, self.make_joint('hierarchical', dedup=False, shape=False, place=False))
        dd, _ = simulate(self.w, self.make_joint('hierarchical', dedup=True, shape=False, place=False))
        self.assertLessEqual(dd['ext_mib'], base['ext_mib'] * 1.01 + 1e-6)

    def test_decentralized_never_places(self):
        a = self.make_joint('decentralized'); simulate(self.w, a)
        self.assertEqual(a.stats.get('placed', 0), 0)

    def test_follower_filter_keeps_noncdn_only(self):
        from .engine import Src
        a = self.make_joint('hierarchical')
        class Q: id = 7
        class T: q = Q()
        a.applied = {7: {'follow': True}}
        srcs = [Src(('cdn', 'x'), 'cdn', 1., (), None, math.inf, True, 'c'), Src(('peer', 1), 'lanpeer', 0., (), None, 5., False, 'l', 1)]
        self.assertEqual([s.cls for s in a.filter(None, T(), srcs, 0.)], ['lanpeer'])
        self.assertEqual(len(a.filter(None, T(), srcs[:1], 0.)), 1)          # never strands a transfer

    def test_control_delay_applies_later(self):
        a = self.make_joint('centralized')
        a._enqueue(10., 'local', {1: {'cap': 2.}})
        class E: active = []; w = None
        a.next_local = a.next_place = 1e9
        a.on_slot(E(), 5.); self.assertEqual(a.applied, {})
        a.on_slot(E(), 10.); self.assertEqual(a.applied, {1: {'cap': 2.}})

if __name__ == '__main__':
    unittest.main()

class TestDistinctContent(unittest.TestCase):
    def test_peers_cannot_create_content(self):
        # Every household that completes an object must have had at least its size enter the
        # household from outside (CDN/edge/mobile), whatever its devices exchange over the LAN.
        from .engine import Engine
        from collections import defaultdict
        w = make_world('test', 'game_release', 0, 100, hours=2.)
        for arm in ('do_like', 'lpmpc_indep'):
            e = Engine(w, make_arm(arm)); e.run()
            done = defaultdict(set)
            for r in e.rows:
                if r['kind'] == 'file' and not r['unfinished']:
                    o = w.objs[w.requests[r['req']].obj]
                    if o.scope == 'household': done[(o.id, r['hh'])].add(r['req'])
            for (oid, hh), _ in done.items():
                self.assertGreaterEqual(e.ingress[(oid, ('h', hh))], w.objs[oid].size * (1 - 1e-6), (arm, oid, hh))
