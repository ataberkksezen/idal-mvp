"""Correctness checks for the simulator, policies and oracle. Uses training seeds only.

    py -3 -m unittest research.test_research -v
"""
import inspect, unittest
from research import policies, sim
from research.oracle import lp_min, oracle_row, fluid_plan, exact_solution, greedy_starts, ClairvoyantPlan
from research.policies import config_grid, make_policy, Context
from research.sim import simulate, context
from research.traces import make_trace, split_seeds, SPLITS

SEEDS=range(0,80)

class Traces(unittest.TestCase):
    def test_deterministic(self):
        a,b=make_trace(7),make_trace(7)
        self.assertEqual(a.rate,b.rate); self.assertEqual(a.holders,b.holders); self.assertEqual(a.deadline,b.deadline)
    def test_splits_disjoint(self):
        sets=[set(split_seeds(s)) for s in SPLITS]
        self.assertEqual(sum(map(len,sets)),len(set().union(*sets)))
        self.assertGreaterEqual(sum(map(len,sets)),1000)
    def test_cdn_holds_everything(self):
        for s in SEEDS: self.assertTrue(all('cdn' in h for h in make_trace(s).holders))

class NoFutureKnowledge(unittest.TestCase):
    def test_context_is_static_metadata(self):
        fields=set(Context.__dataclass_fields__)
        self.assertEqual(fields,{'sources','price','concurrency','holders','chunk_mib','deadline'})
    def test_policy_module_does_not_import_traces_or_oracle(self):
        imports=[l.strip() for l in inspect.getsource(policies).splitlines() if l.strip().startswith(('import ','from '))]
        self.assertTrue(imports)
        for line in imports:
            for name in ('traces','oracle','sim','experiment','analysis'): self.assertNotIn(name,line)
    def test_simulator_gives_policies_only_context(self):
        src=inspect.getsource(sim.simulate)
        self.assertNotIn('policy.trace',src); self.assertIn('policy.decide(',src)

class Simplex(unittest.TestCase):
    def test_small(self):
        st,x,v=lp_min([1,2],[[1,0]],[3],[[1,1]],[5]); self.assertEqual(st,'optimal'); self.assertAlmostEqual(v,7)
        self.assertEqual(lp_min([1,1],[[1,1]],[1],[[1,1]],[2])[0],'infeasible')
    def test_degenerate(self):
        st,x,v=lp_min([1,1,1],[[1,1,0],[0,1,1]],[1,1],[[1,1,1],[1,1,1]],[1,1]); self.assertEqual(st,'optimal'); self.assertAlmostEqual(v,1)

class Engine(unittest.TestCase):
    def test_all_configs_complete_and_conserve_bytes(self):
        for s in range(0,20):
            tr=make_trace(s)
            for cid,fam,kw in config_grid():
                r=simulate(tr,make_policy(fam,context(tr),**kw))
                self.assertTrue(r['completed'],(s,cid))
                useful=sum(v['useful_mib'] for v in r['per_source'].values())
                self.assertAlmostEqual(useful,tr.size_mib,6)
                self.assertGreaterEqual(r['sent_mib']+1e-9,useful)
                self.assertGreaterEqual(r['norm_cost']+1e-9,min(tr.price.values()))

class OracleBounds(unittest.TestCase):
    """Validity of the three oracle kinds against every deployable run on the same traces."""
    @classmethod
    def setUpClass(cls):
        cls.rows=[]
        for s in SEEDS:
            tr=make_trace(s)
            runs=[simulate(tr,make_policy(f,context(tr),**kw)) for _,f,kw in config_grid()]
            cls.rows.append((tr,oracle_row(tr),[r['norm_cost'] for r in runs if r['deadline_met']]))
    def test_lp_lower_bound(self):
        for tr,o,met in self.rows:
            if o['lp_status']=='optimal':
                for c in met+([o['approx']] if o['approx_met'] else []): self.assertGreaterEqual(c,o['lp_lb']-1e-6,tr.seed)
            else:
                self.assertEqual(met,[],tr.seed); self.assertFalse(o['approx_met'],tr.seed)
    def test_exact_is_optimal_and_replays(self):
        n=0
        for tr,o,met in self.rows:
            if o['exact_status']=='optimal':
                n+=1
                self.assertTrue(o['exact_replay_met']); self.assertAlmostEqual(o['exact_replay_cost'],o['exact'],6)
                self.assertGreaterEqual(o['exact'],o['lp_lb']-1e-6)
                for c in met+([o['approx']] if o['approx_met'] else []): self.assertGreaterEqual(c,o['exact']-1e-6,tr.seed)
            elif o['exact_status']=='infeasible':
                self.assertEqual(met,[],tr.seed); self.assertFalse(o['approx_met'],tr.seed)
        self.assertGreater(n,5)
    def test_nodeadline_bound(self):
        for tr,o,met in self.rows:
            self.assertLessEqual(o['lp_lb_nodeadline'],(o['lp_lb'] if o['lp_status']=='optimal' else 9)+1e-6)

class _SeqPlan:
    """Brute-force executor: each source fetches its assigned chunks one after another and retries
    a failed chunk 1 ms later. Uses no oracle code, only the simulator."""
    def __init__(self,plan): self.q={s:list(v) for s,v in plan.items()}; self.done=set()
    def decide(self,t,inflight):
        busy={r.source for r in inflight.values()}; acts=[]
        for s,q in self.q.items():
            if q and s not in busy: acts.append((s,q.pop(0),1e9))
        return acts,(t+.001 if any(self.q.values()) else None)
    def on_result(self,t,req,status,mib,seconds,share_n,inflight):
        if status=='ok': self.done.add(req.chunk)
        elif req.chunk not in self.done: self.q[req.source].insert(0,req.chunk)
        return []

def _tiny(seed,outages):
    import itertools as it, random as rnd
    from research.traces import Trace
    r=rnd.Random(seed); S=('cdn','edge','peer_a'); n=r.choice((3,4,5)); H=200; slot=.05; chunk=.25
    base={'cdn':r.uniform(1,4),'edge':r.uniform(.5,4),'peer_a':r.uniform(.3,3)}
    rate={s:[base[s]]*H for s in S}; resets={s:[] for s in S}
    if outages:
        for s in S[1:]:
            a=r.randrange(0,30); b=a+r.randrange(1,10)
            for k in range(a,b): rate[s][k]=0.
            resets[s]=sorted(round(r.uniform(0,2),4) for _ in range(r.choice((0,1,2))))
    holders=tuple(frozenset(['cdn']+[s for s in S[1:] if r.random()<.6]) for _ in range(n))
    price={'cdn':1.,'edge':r.uniform(.1,.6),'peer_a':r.uniform(0,.2)}
    lat={s:r.uniform(.005,.05) for s in S}; setup={s:lat[s]*r.uniform(0,2) for s in S}
    deadline=r.uniform(.3,2.)
    feat=dict(exact_class=True)
    return Trace(f'tiny{seed}',n*chunk,n,deadline,slot,S,price,lat,{s:1 for s in S},rate,None,holders,feat,
                 chunk_mib=chunk,setup=setup,resets=resets,groups=(),family='tiny')

class BruteForceOracle(unittest.TestCase):
    """Independent check of the exact solver and the LP bound on small instances."""
    def brute(self,tr):
        import itertools as it
        best=None
        for assign in it.product(*[sorted(h) for h in tr.holders]):
            plan={s:[i for i,a in enumerate(assign) if a==s] for s in tr.sources}
            r=simulate(tr,_SeqPlan(plan))
            if r['deadline_met'] and (best is None or r['norm_cost']<best): best=r['norm_cost']
        return best
    def check(self,outages):
        equal=0; n=0
        for seed in range(40):
            tr=_tiny(seed,outages); bf=self.brute(tr)
            st,cost,plan=exact_solution(tr); lb=fluid_plan(tr,tr.deadline)
            if bf is None:
                if not outages: self.assertEqual(st,'infeasible',seed)
                continue
            n+=1
            self.assertEqual(st,'optimal',seed)
            ex=cost/tr.size_mib
            self.assertLessEqual(ex,bf+1e-6,seed)                  # exact never worse than brute force
            if not outages: self.assertAlmostEqual(ex,bf,6,seed)  # and equal when no failures occur
            equal+=abs(ex-bf)<1e-6
            self.assertEqual(lb[0],'optimal'); self.assertLessEqual(lb[1]/tr.size_mib,ex+1e-6,seed)
            rep=simulate(tr,ClairvoyantPlan(tr,plan,mode='timed'))
            self.assertTrue(rep['deadline_met'],seed); self.assertAlmostEqual(rep['norm_cost'],ex,6)
        self.assertGreater(n,10)
    def test_constant_rates_with_setup(self): self.check(False)
    def test_outages_and_resets(self): self.check(True)

if __name__=='__main__': unittest.main()
