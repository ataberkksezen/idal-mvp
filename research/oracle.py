"""Offline oracles with perfect knowledge of the trace. Never used by deployable policies.

Three kinds of result, kept strictly apart:

1. lp_lb (relaxed lower bound, every trace). A fluid LP: chunks are divisible, requests have
   no per-request latency beyond each source's first-byte delay, connection limits and
   failure-induced waste are ignored, and bottleneck sharing is ideal. Any schedule the
   simulator can execute maps to a feasible LP point with no greater cost, so
   lp_lb <= true optimum. If the LP is infeasible, no schedule can meet the deadline.
   Per-source totals X are feasible iff X(A) <= f(A) for every subset A of sources, where
   f(A) = sum_k min(C_k d_k, sum_{s in A} r_sk d_k)  (max-flow/min-cut on source->slot->sink).
2. exact (subset 'exact_class': one connection per source, bottleneck never binding before the
   deadline). Sources are then independent single servers. With all chunks the same size, the
   greedy earliest-feasible-start schedule maximises the number of chunks each source can
   finish by the deadline (completion time is monotone in start time), and the cheapest
   assignment of chunks to sources under those counts is an integral transportation problem.
   The result is the true optimum of the simulator model, and is replayed in the simulator.
3. approx (every trace). Clairvoyant constructive schedules executed in the simulator, so they
   are feasible: rounded, derated LP plans with outage-aware request timing. They are upper
   bounds on the optimum. Analysis also uses best_known = min(approx, exact, any deployable run
   that met the deadline), still an upper bound.
"""
import bisect, itertools, math
from collections import Counter
from .sim import simulate
from .traces import CHUNK_MIB
from .lp import lp_min
from .policies import LpMpc, SAFETIES, DEGRADES

class NowcastLpMpc(LpMpc):
    """DIAGNOSTIC, NOT DEPLOYABLE. lp_mpc given each source's true goodput at the current instant
    (never any future value). Measures the value of perfect current measurement, an upper
    reference for what better estimation or prediction of the present could add."""
    family='lp_mpc_nowcast'
    def __init__(self,ctx,trace,**kw):
        super().__init__(ctx,**kw); self._tr=trace
    def estimates(self,t,inflight,on):
        k=self._tr.slot_of(t); return {s:max(self._tr.rate[s][k],1e-3) for s in self._tr.sources}

DIAGNOSTIC_FAMILIES={'lp_mpc_nowcast'}
def diagnostic_grid():
    return [(f'lp_mpc_nowcast[s={sf},d={dg}]','lp_mpc_nowcast',{'safety':sf,'degrade':dg}) for sf in SAFETIES for dg in DEGRADES]

# ------------------------------------------------------------------------------------------
def capacity_function(trace,t_end,alpha=1.,pipeline=False):
    """f[A] (MiB) for every non-empty subset A of sources, over [0, t_end).
    alpha<1 and pipeline=True are deratings used only to build approximate plans."""
    S=trace.sources; slot=trace.slot; K=min(trace.n_slots,math.ceil(t_end/slot-1e-9))
    subsets=[A for k in range(1,len(S)+1) for A in itertools.combinations(S,k)]
    f=dict.fromkeys(subsets,0.)
    for k in range(K):
        a=k*slot; b=min((k+1)*slot,t_end)
        caps={}
        for s in S:
            span=b-max(a,trace.latency[s])
            r=trace.rate[s][k]
            if pipeline and r>0:
                r*=trace.chunk_mib/(trace.chunk_mib+r*trace.latency[s]/trace.concurrency[s])
            caps[s]=alpha*r*span if span>0 else 0.
        C=None if trace.bottleneck is None else alpha*trace.bottleneck[k]*(b-a)
        gcaps=[(set(m),alpha*c[k]*(b-a)) for m,c in (trace.groups or ())]
        for A in subsets:
            v=0.; rest=set(A)
            for m,gc in gcaps:          # disjoint upstream groups: laminar caps, so f stays a valid cut bound
                inside=rest&m; v+=min(gc,sum(caps[s] for s in S if s in inside)); rest-=inside
            v+=sum(caps[s] for s in S if s in rest)
            f[A]+=v if C is None else min(v,C)
    return f

def connection_bound(trace,s,t_end):
    """Upper bound on chunks source s can complete by t_end: each of its connections holds one
    request at a time and never transfers faster than the whole source, so it completes at most
    as many chunks as one connection alone at full rate (greedy_starts is optimal for that)."""
    # +1e-6 s keeps the bound valid despite the 1e-7 s restart offsets inside greedy_starts.
    return trace.concurrency[s]*len(greedy_starts(trace,s,t_end+1e-6,max_count=trace.n_chunks,use_setup=False))

def fluid_plan(trace,t_end,alpha=1.,pipeline=False,count_bounds=True):
    """Fluid LP. Returns (status, cost, {(pattern, source): MiB})."""
    pats=Counter(trace.holders); keys=[(p,s) for p in pats for s in sorted(p)]
    f=capacity_function(trace,t_end,alpha,pipeline)
    c=[trace.price[s] for _,s in keys]
    A_eq=[[1. if kp==p else 0. for kp,_ in keys] for p in pats]; b_eq=[pats[p]*trace.chunk_mib for p in pats]
    A_ub=[]; b_ub=[]
    for A,cap in f.items():
        A_ub.append([1. if s in A else 0. for _,s in keys]); b_ub.append(max(cap,0.))
    if count_bounds:
        for s in trace.sources:
            nb=connection_bound(trace,s,t_end)
            if nb<trace.n_chunks:
                A_ub.append([1. if ks==s else 0. for _,ks in keys]); b_ub.append(nb*trace.chunk_mib)
    st,x,val=lp_min(c,A_ub,b_ub,A_eq,b_eq)
    if st!='optimal': return st,None,None
    return st,val,{k:v for k,v in zip(keys,x) if v>1e-12}

# ------------------------------------------------------------------------------------------
def _delay(trace,s,cold,use_setup=True):
    return trace.latency[s]+((trace.setup or {}).get(s,0.) if cold and use_setup else 0.)

def _finish(trace,s,t0,cold=True,use_setup=True):
    """Finish time of a lone request on s started at t0, or (None, (kind, value)) if it would fail:
    ('zero', slot index) when the source is down at first byte or during transfer, ('reset', time)
    when a loss burst hits it, (None) past the horizon."""
    t=t0+_delay(trace,s,cold,use_setup); slot=trace.slot; H=trace.n_slots; need=trace.chunk_mib
    if t>=trace.horizon: return None,None
    k=trace.slot_of(t)
    while True:
        r=trace.rate[s][k]
        if r==0: return None,('zero',k)
        if k>=H-1: f=t+need/r; break
        cap=r*((k+1)*slot-t)
        if cap>=need-1e-12: f=t+need/r; break
        need-=cap; t=(k+1)*slot; k+=1
    rs=(trace.resets or {}).get(s)
    if rs:
        j=bisect.bisect_left(rs,t0-1e-9)
        if j<len(rs) and rs[j]<=f+1e-9: return None,('reset',rs[j])
    return f,None

def greedy_starts(trace,s,t_end,max_count=None,use_setup=True):
    """Earliest-feasible-start sequential schedule for one connection; returns [(start, finish)].
    The first request, and the first after any outage or reset, pays the setup cost; a request
    started the moment the previous one finished reuses the warm connection."""
    tau=0.; out=[]; slot=trace.slot; H=trace.n_slots; cold=True
    while tau<t_end and (max_count is None or len(out)<max_count):
        f,blk=_finish(trace,s,tau,cold,use_setup)
        if f is None:
            if blk is None: break
            kind,v=blk
            if kind=='zero':
                k=v
                while k<H and trace.rate[s][k]==0: k+=1
                if k>=H: break
                tau=max(tau,k*slot-_delay(trace,s,True,use_setup))+1e-7
            else: tau=max(tau,v)+1e-7
            cold=True; continue
        if f>t_end+1e-9: break
        out.append((tau,f)); tau=f; cold=False
    return out

def exact_solution(trace):
    """True optimum for exact_class traces: (status, cost, plan {source: [(start, chunk)]})."""
    if not trace.features['exact_class']: return 'not_applicable',None,None
    starts={s:greedy_starts(trace,s,trace.deadline) for s in trace.sources}
    pats=Counter(trace.holders); keys=[(p,s) for p in pats for s in sorted(p)]
    c=[trace.price[s]*trace.chunk_mib for _,s in keys]
    A_eq=[[1. if kp==p else 0. for kp,_ in keys] for p in pats]; b_eq=[float(pats[p]) for p in pats]
    A_ub=[[1. if ks==s else 0. for _,ks in keys] for s in trace.sources]; b_ub=[float(len(starts[s])) for s in trace.sources]
    st,x,val=lp_min(c,A_ub,b_ub,A_eq,b_eq)
    if st!='optimal': return 'infeasible',None,None
    counts={k:int(round(v)) for k,v in zip(keys,x)}
    assert all(abs(v-round(v))<1e-6 for v in x),'transportation vertex not integral'
    pool={p:sorted(i for i,h in enumerate(trace.holders) if h==p) for p in pats}; plan={s:[] for s in trace.sources}
    for (p,s),cnt in counts.items():
        for _ in range(cnt): plan[s].append(pool[p].pop())
    plan={s:[(starts[s][j][0],ch) for j,ch in enumerate(sorted(plan[s]))] for s in plan}
    return 'optimal',sum(ci*round(v) for ci,v in zip(c,x)),plan

# ------------------------------------------------------------------------------------------
class ClairvoyantPlan:
    """Executes a fixed chunk-to-source plan with knowledge of the trace. Oracle only.
    mode='timed': start each planned request at its planned time (exact schedules).
    mode='queue': keep each source busy with its queue, never starting a request the trace
    says will fail; optionally let idle sources steal work from the source projected to
    finish last; queues of sources that never come back move to the CDN."""
    def __init__(self,trace,plan,mode='queue',steal=False):
        self.tr=trace; self.mode=mode; self.steal=steal; self.done=set()
        self.queue={s:list(v) for s,v in plan.items()}
        self.first={s:None for s in trace.sources}; self.last=dict.fromkeys(trace.sources,0.); self.count=Counter(); self.assign={}
    def _safe(self,s,t,n_on):
        tr=self.tr; k=tr.slot_of(t+tr.latency[s]); r=tr.rate[s][k]
        if r==0: return False
        dur=_delay(tr,s,True)+tr.chunk_mib*(n_on+1)/r
        rs=(tr.resets or {}).get(s)
        if rs:
            j=bisect.bisect_left(rs,t)
            if j<len(rs) and rs[j]<=t+1.5*dur: return False
        return all(tr.rate[s][j]>0 for j in range(k,min(tr.n_slots,tr.slot_of(t+1.5*dur)+1)))
    def _dead(self,s,t):
        return all(r==0 for r in self.tr.rate[s][self.tr.slot_of(t):])
    def decide(self,t,inflight):
        tr=self.tr; on=Counter(r.source for r in inflight.values()); acts=[]; wake=None
        if self.mode=='timed':
            for s,q in self.queue.items():
                while q and q[0][0]<=t+1e-7 and on[s]<tr.concurrency[s]:
                    acts.append((s,q.pop(0)[1],1e9)); on[s]+=1
                if q: wake=q[0][0] if wake is None else min(wake,q[0][0])
            return acts,wake
        for s in tr.sources:
            q=self.queue[s]
            if q and self._dead(s,t):
                self.queue[tr.sources[0]].extend(q); q.clear()
        if self.steal:
            for s in tr.sources:
                while on[s]<tr.concurrency[s] and not self.queue[s]:
                    rate_now=lambda x:max(tr.rate[x][tr.slot_of(t)],1e-6)
                    proj={x:t+len(self.queue[x])*tr.chunk_mib/rate_now(x) for x in tr.sources if self.queue[x]}
                    victim=next((x for x in sorted(proj,key=proj.get,reverse=True)
                                 if any(s in tr.holders[i] for i in self.queue[x])),None)
                    if victim is None: break
                    mine=t+tr.chunk_mib*(on[s]+1)/rate_now(s)+tr.latency[s]
                    if mine>=proj[victim]: break
                    i=next(i for i in reversed(self.queue[victim]) if s in tr.holders[i])
                    self.queue[victim].remove(i); self.queue[s].append(i)
        for s in tr.sources:
            q=self.queue[s]
            while q and on[s]<tr.concurrency[s]:
                if not self._safe(s,t,on[s]):
                    nb=(tr.slot_of(t)+1)*tr.slot; wake=nb if wake is None else min(wake,nb); break
                acts.append((s,q.pop(0),1e9)); on[s]+=1
        return acts,wake
    def on_result(self,t,req,status,mib,seconds,share_n,inflight):
        if status=='ok':
            s=req.source; self.done.add(req.chunk); self.count[s]+=1; self.last[s]=t; self.assign[req.chunk]=s
            if self.first[s] is None: self.first[s]=req.started
            return []
        if status!='cancelled' and req.chunk not in self.done:
            if self.mode=='timed': self.queue[req.source].insert(0,(t,req.chunk))
            else: self.queue[req.source].insert(0,req.chunk)
        return []

def _queues_from(trace,y):
    """Round a fluid plan {(pattern, source): MiB} to whole chunks per source."""
    pats=Counter(trace.holders); pool={p:sorted(i for i,h in enumerate(trace.holders) if h==p) for p in pats}
    queues={s:[] for s in trace.sources}
    for p,m in pats.items():
        share=[(s,y.get((p,s),0.)/trace.chunk_mib) for s in sorted(p)]
        base={s:int(math.floor(v+1e-9)) for s,v in share}; left=m-sum(base.values())
        for s,_ in sorted(share,key=lambda sv:-(sv[1]-math.floor(sv[1]+1e-9)))[:max(left,0)]: base[s]+=1
        ids=pool[p]
        for s in sorted(p):
            queues[s]+=ids[:base[s]]; ids=ids[base[s]:]
    return {s:sorted(q) for s,q in queues.items()}

class _Search:
    """Simulation-driven plan search: every candidate plan is executed in the simulator."""
    def __init__(self,trace,budget):
        self.tr=trace; self.budget=budget; self.sims=0
    def run(self,queues,steal=False):
        self.sims+=1; pol=ClairvoyantPlan(self.tr,queues,steal=steal); r=simulate(self.tr,pol)
        r['last']=dict(pol.last); r['count']=dict(pol.count); r['first']=dict(pol.first); r['assign']=dict(pol.assign); return r
    def eff(self,r,s):
        """Effective MiB/s source s achieved under this plan (or a trace-based guess if unused)."""
        tr=self.tr
        if r['count'].get(s): return r['count'][s]*tr.chunk_mib/max(r['last'][s]-r['first'][s],1e-3)
        k=max(1,tr.slot_of(tr.deadline)); m=sum(tr.rate[s][:k])/k
        return max(m*tr.chunk_mib/(tr.chunk_mib+max(m,1e-6)*tr.latency[s]/tr.concurrency[s]),1e-3)
    def repair(self,q,max_iter=30):
        tr=self.tr; S=tr.sources; dl=tr.deadline; r=None
        for _ in range(max_iter):
            if self.sims>=self.budget: break
            r=self.run(q)
            if r['deadline_met']: return r,q
            eff={s:self.eff(r,s) for s in S}
            proj={s:(r['last'][s] if r['count'].get(s) else tr.latency[s]) for s in S}
            moved=0
            for s in sorted(S,key=lambda x:-proj[x]):
                if proj[s]<=dl: continue
                k=max(1,math.ceil((proj[s]-dl)*eff[s]/tr.chunk_mib))
                for i in [i for i in reversed(q[s]) if len(tr.holders[i])>1][:k]:
                    cands=[x for x in S if x in tr.holders[i] and x!=s]
                    fits=[x for x in cands if proj[x]+tr.chunk_mib/eff[x]<=dl]
                    x=min(fits,key=lambda x:tr.price[x]) if fits else min(cands,key=lambda x:proj[x]+tr.chunk_mib/eff[x])
                    q[s].remove(i); q[x].append(i); proj[x]+=tr.chunk_mib/eff[x]; moved+=1
            if not moved: break
        return r,q
    def improve(self,r,q):
        """Move batches of chunks from expensive to cheaper sources while the deadline still holds."""
        tr=self.tr; S=tr.sources; best=(r,q)
        for s in sorted(S,key=lambda x:-tr.price[x]):
            movable=lambda qq:[i for i in qq[s] if any(tr.price[x]<tr.price[s] for x in tr.holders[i])]
            b=max(1,len(movable(best[1]))//2)
            while b>=1 and self.sims<self.budget:
                r0,q0=best; eff={x:self.eff(r0,x) for x in S}
                proj={x:(r0['last'][x] if r0['count'].get(x) else tr.latency[x]) for x in S}
                q1={x:list(v) for x,v in q0.items()}; moved=0
                for i in movable(q1)[-b:]:
                    cands=[x for x in S if x in tr.holders[i] and tr.price[x]<tr.price[s]]
                    x=min(cands,key=lambda x:proj[x]+tr.chunk_mib/eff[x])
                    q1[s].remove(i); q1[x].append(i); proj[x]+=tr.chunk_mib/eff[x]; moved+=1
                if not moved: break
                r1=self.run(q1)
                if r1['deadline_met'] and r1['cost']<r0['cost']-1e-12: best=(r1,q1)
                else: b//=2
        return best

def approx_oracle(trace,budget=80):
    """Cheapest deadline-meeting clairvoyant schedule found (feasible by construction, since it is
    executed in the simulator), or the fastest one found if none meets the deadline."""
    search=_Search(trace,budget); found=[]; fallback=None
    for alpha in (1.,.7):
        st,_,y=fluid_plan(trace,trace.deadline,alpha,pipeline=True)
        if st!='optimal': continue
        r,q=search.repair(_queues_from(trace,y))
        if r is not None and r['deadline_met']:
            r,q=search.improve(r,q); r['oracle_variant']=f'lp{alpha}+repair+improve'; found.append(r)
        elif r is not None and (fallback is None or r['seconds']<fallback['seconds']): fallback=r
    all_cdn={**{s:[] for s in trace.sources},trace.sources[0]:list(range(trace.n_chunks))}
    r=search.run(all_cdn,steal=True); r['oracle_variant']='fastest'; fastest_s=r['seconds']
    if r['deadline_met']:
        found.append(r)
        q={s:sorted(i for i,x in r['assign'].items() if x==s) for s in trace.sources}
        r2=search.run(q)
        if r2['deadline_met']:
            r2,_=search.improve(r2,q); r2['oracle_variant']='fastest+improve'; found.append(r2)
    elif fallback is None or r['seconds']<fallback['seconds']: fallback=r
    best=min(found,key=lambda x:x['cost']) if found else fallback
    best.setdefault('oracle_variant','repair-unmet'); best['oracle_attempts']=search.sims; best['oracle_alpha']=''; best['fastest_seconds']=min(fastest_s,best['seconds'])
    return best

def min_time_lb(trace,rel=.005):
    """Smallest t for which the fluid LP (with connection-count cuts) can deliver the whole file:
    a valid lower bound on any schedule's completion time (bisection to 0.5%)."""
    lo,hi=0.,trace.horizon
    if fluid_plan(trace,hi)[0]!='optimal': return hi
    while hi-lo>rel*hi:
        mid=(lo+hi)/2
        if fluid_plan(trace,mid)[0]=='optimal': hi=mid
        else: lo=mid
    return hi

def oracle_row(trace,with_time=False):
    st,lb,_=fluid_plan(trace,trace.deadline)
    _,lb_nd,_=fluid_plan(trace,trace.horizon)
    ex_st,ex_cost,ex_plan=exact_solution(trace)
    ex_replay=None
    if ex_st=='optimal':
        ex_replay=simulate(trace,ClairvoyantPlan(trace,ex_plan,mode='timed'))
    ap=approx_oracle(trace)
    size=trace.size_mib
    return dict(seed=trace.seed,
        lp_status=st,lp_lb=(lb/size if lb is not None else ''),lp_lb_nodeadline=lb_nd/size,
        exact_status=ex_st,exact=(ex_cost/size if ex_cost is not None else ''),
        exact_replay_met=('' if ex_replay is None else ex_replay['deadline_met']),
        exact_replay_cost=('' if ex_replay is None else ex_replay['norm_cost']),
        approx_met=ap['deadline_met'],approx=ap['norm_cost'],approx_seconds=ap['seconds'],
        fastest_seconds=ap['fastest_seconds'],min_time_lb=(min_time_lb(trace) if with_time else ''),
        approx_alpha=ap['oracle_alpha'],approx_variant=ap['oracle_variant'],approx_attempts=ap['oracle_attempts'])
