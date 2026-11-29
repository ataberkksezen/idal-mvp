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

if __name__ == '__main__':
    unittest.main()
