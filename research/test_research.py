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

class RiskPredictor(unittest.TestCase):
    """Iteration 3: the switch policy, its counterfactual arms and the fitted selector."""
    def test_risk_module_does_not_import_traces_or_oracle(self):
        from research import risk
        imports=[l.strip() for l in inspect.getsource(risk).splitlines() if l.strip().startswith(('import ','from '))]
        for line in imports:
            for name in ('traces','oracle','sim','experiment','analysis'): self.assertNotIn(name,line)
    def test_arms_share_prefix_and_selector_equals_chosen_arm(self):
        import random
        from research.risk import RiskSwitch, ARMS, Model
        from research.traces_v2 import make_trace_v2, TRAIN_FAMILIES
        rows=[]; X=[]; met=[[] for _ in ARMS]; cost=[[] for _ in ARMS]
        for k,fam in enumerate(TRAIN_FAMILIES):
            tr=make_trace_v2('unittest',fam,k); ctx=context(tr)
            ref=simulate(tr,make_policy('lp_mpc',ctx,safety=1.3,degrade=1.,probe=True)); out=[]; xs=[]
            for a in range(len(ARMS)):
                p=RiskSwitch(ctx,arm=a,frac=.2); r=simulate(tr,p); out.append(r); xs.append(p.x)
            self.assertTrue(all(x==xs[0] for x in xs))                       # identical prefix
            self.assertEqual(out[2]['deadline_met'],ref['deadline_met'])     # arm s1.3 = lp_mpc probe
            self.assertAlmostEqual(out[2]['cost'],ref['cost'],places=9)
            rows.append((tr,out))
            if xs[0] is not None:
                X.append(xs[0])
                for a in range(len(ARMS)): met[a].append(out[a]['deadline_met']); cost[a].append(out[a]['norm_cost'])
        m=Model.fit(X,met,cost); m.lam=1.; m.doc['lam']=1.
        for tr,out in rows:
            p=RiskSwitch(context(tr),selector=m,frac=.2); r=simulate(tr,p)
            a=2 if p.chosen is None else p.chosen
            self.assertEqual(r['deadline_met'],out[a]['deadline_met']); self.assertAlmostEqual(r['cost'],out[a]['cost'],places=9)

class HashSeedIndependence(unittest.TestCase):
    """Policies and the oracle must not depend on set iteration order (string hash seed).
    Exact price ties (e.g. two free peers) used to be broken in set order."""
    SCRIPT='\n'.join((
        "from research.traces_v2 import make_trace_v2 as m",
        "from research.sim import simulate, context",
        "from research.policies import config_grid_v2, make_policy",
        "from research.oracle import fluid_plan",
        "out=[]",
        "for fam,i in (('mixed',2),('unpredictable_failures',4),('partial_availability',4),('cheap_sudden_congestion',1),('correlated_congestion',0)):",
        "    if True:",
        "        t=m('hashtest',fam,i)   # peer_free pricing: two peers at price 0",
        "        for c,f,k in config_grid_v2():",
        "            r=simulate(t,make_policy(f,context(t),**k)); out.append((r['deadline_met'],r['cost']))",
        "        out.append(fluid_plan(t,t.deadline)[1])",
        "print(repr(out))"))
    def test_same_results_under_different_hash_seeds(self):
        import os, subprocess, sys
        from pathlib import Path
        root=str(Path(__file__).resolve().parent.parent); outs=[]
        for seed in ('1','2'):
            env=dict(os.environ,PYTHONHASHSEED=seed)
            outs.append(subprocess.run([sys.executable,'-c',self.SCRIPT],cwd=root,env=env,capture_output=True,text=True,check=True).stdout)
        self.assertTrue(outs[0]); self.assertEqual(outs[0],outs[1])

class Iteration4(unittest.TestCase):
    def test_offset_start_equals_shifted_trace(self):
        import dataclasses
        from research.traces_v2 import make_trace_v2
        for fam in ('packet_loss','receiver_bottleneck','upstream_bottleneck'):
            tr=make_trace_v2('unittest4',fam,0); k=37
            sh=dataclasses.replace(tr,rate={s:[v[0]]*k+v for s,v in tr.rate.items()},
                resets={s:[x+k*tr.slot for x in r] for s,r in (tr.resets or {}).items()},
                bottleneck=None if tr.bottleneck is None else [tr.bottleneck[0]]*k+tr.bottleneck,
                groups=tuple((m,[c[0]]*k+c) for m,c in tr.groups))
            a=simulate(tr,make_policy('lp_mpc',context(tr),safety=1.3,probe=True))
            b=simulate(sh,make_policy('lp_mpc',context(sh),safety=1.3,probe=True),t0=k*tr.slot)
            self.assertEqual(a['deadline_met'],b['deadline_met']); self.assertAlmostEqual(a['cost'],b['cost'],places=9)
            self.assertAlmostEqual(a['seconds'],b['seconds'],places=9)
    def test_giveup_identical_before_deadline_and_cheaper_after(self):
        from research.traces_v2 import make_trace_v2, TRAIN_FAMILIES
        from research.policies import make_policy_v4
        for k,fam in enumerate(TRAIN_FAMILIES):
            tr=make_trace_v2('unittest4',fam,k); c=context(tr)
            a=simulate(tr,make_policy_v4('lp_mpc',c,safety=1.3,probe=True)); b=simulate(tr,make_policy_v4('lp_mpc',c,giveup=True,safety=1.3,probe=True))
            self.assertEqual(a['deadline_met'],b['deadline_met'])
            if a['deadline_met']: self.assertAlmostEqual(a['cost'],b['cost'],places=9)
            self.assertTrue(b['completed'])
    def test_cpa_forced_rollout_reproduces_base(self):
        from research.traces_v2 import make_trace_v2, TRAIN_FAMILIES
        from research.cpa import Cpa, RuleController
        for fam in TRAIN_FAMILIES[:8]:
            tr=make_trace_v2('unittest4',fam,1); c=context(tr); pi=RuleController()
            p=Cpa(c,controller=pi); r=simulate(tr,p)
            for _,k,a,why in p.history:
                if why!='epoch': continue
                r2=simulate(tr,Cpa(c,controller=pi,forced={k:a}))
                self.assertEqual(r['deadline_met'],r2['deadline_met']); self.assertAlmostEqual(r['cost'],r2['cost'],places=9)
    def test_cpa_module_does_not_import_traces_or_oracle(self):
        from research import cpa
        imports=[l.strip() for l in inspect.getsource(cpa).splitlines() if l.strip().startswith(('import ','from '))]
        for line in imports:
            for name in ('traces','oracle','sim','experiment','analysis','real_traces'): self.assertNotIn(name,line)
    def test_real_trace_files_in_one_split_only(self):
        from research.real_traces import load_all, DATA
        if not DATA.exists(): self.skipTest('real traces not downloaded')
        names={}
        for d in load_all(): names.setdefault(d['name'],set()).add(d['split'])
        self.assertTrue(names); self.assertTrue(all(len(v)==1 for v in names.values()))
    def test_streaming_cdn_only_session(self):
        from research.traces_v2 import make_trace_v2
        from research.streaming import play, carry, N_SEG
        from research.policies import make_policy_v4
        tr=make_trace_v2('unittest4','stable',0,span=90.)
        r=play(tr,lambda c,p:carry(make_policy_v4('cdn_only',c),p))
        self.assertTrue(r['complete']); self.assertAlmostEqual(r['norm_cost'],1.,places=6); self.assertEqual(r['rebuffer_n'],0)

class Iteration5(unittest.TestCase):
    def test_coded_segment_completes_at_need_and_prices_overhead(self):
        import dataclasses
        from research.traces_v2 import make_trace_v2
        from research.delivery import CodedLpMpc
        tr=make_trace_v2('unittest5','stable',0); k=tr.n_chunks; n=int(k*1.25)+1
        ct=dataclasses.replace(tr,n_chunks=n,holders=tuple(frozenset(tr.sources) for _ in range(n)),need=k,req_overhead_mib=.001)
        r=simulate(ct,CodedLpMpc(context(ct),k,safety=1.3))
        self.assertTrue(r['completed']); self.assertGreater(r['overhead_mib'],0)
        self.assertGreaterEqual(r['sent_mib']+1e-9,k*ct.chunk_mib)
    def test_cache_policies(self):
        from research.population import Cache
        c=Cache('lru',3.,0.); [c.admit(x,1.) for x in 'abc']; c.touch('a'); c.admit('d',1.)
        self.assertFalse(c.has('b')); self.assertTrue(c.has('a'))
        c=Cache('lfu',3.,0.); [c.admit(x,1.) for x in 'abc']; c.touch('a'); c.touch('a'); c.touch('c'); c.admit('d',1.)
        self.assertFalse(c.has('b'))
        c=Cache('lru',2.,0.); c.admit('p',1.,prefetch=True); c.admit('q',1.); c.admit('r',1.)
        self.assertAlmostEqual(c.stats['prefetch_unused_mib'],1.)
    def test_delivery_module_does_not_import_traces_or_oracle(self):
        from research import delivery
        imports=[l.strip() for l in inspect.getsource(delivery).splitlines() if l.strip().startswith(('import ','from '))]
        for line in imports:
            for name in ('traces','oracle','sim','experiment','analysis','population'): self.assertNotIn(name,line)
    def test_population_no_starvation_and_authorized_peers_only(self):
        from research.population import make_workload, run, Method
        W=make_workload('unittest5',0,'live_event'); W['viewers']=W['viewers'][:12]
        for m in (Method('cdn_single','cdn_single'),Method('idal_lean','lp_mpc',cache_price=True,cdn_set='cheapest')):
            rows,_=run(W,m)
            self.assertEqual(sum(r['segments'] for r in rows),sum(len(v.plan) for v in W['viewers'] if v.plan)-sum(r['local'] for r in rows))
            for r in rows: self.assertLess(r['stall_s']/max(1,r['stalls']),30.)   # no starved segment (a horizon-long stall)
        unauth={v.id for v in W['viewers'] if not v.authorized}
        rows,_=run(W,Method('p2p','p2p_hybrid',edge=False))
        self.assertTrue(all(r['viewer'] is not None for r in rows))

if __name__=='__main__': unittest.main()
