"""Deployable chunk-acquisition policies, shared by the simulator and the HTTP replay harness.

A policy receives only a Context (static, advertised metadata: sources, prices, connection
limits, which chunks each source advertises, chunk size, deadline) and the outcomes of its
own requests. It never sees source goodput, latency, outages or the bottleneck, past or future,
except through those outcomes. This module must not import the trace generator or the oracle.

The families port the v0.2 algorithms in benchmark.py, generalised to N sources, per-source
connection limits and per-chunk availability:
  cdn_only, hybrid_all, cheap_first, idal_basic  - v0.1 transfer behaviour (5 s timeout, no duplicates)
  cheap_deadline, idal                           - deadline-aware: adaptive timeouts, straggler-aware
                                                   estimates, endgame duplication, optional gate
  hybrid_aware                                   - hybrid_all plus the deadline-aware transfer features
                                                   (a strengthened competitor, new in this iteration)
"""
import itertools, math, random
from collections import Counter
from dataclasses import dataclass

@dataclass(frozen=True)
class Context:
    sources:tuple
    price:dict
    concurrency:dict
    holders:tuple       # holders[i] = frozenset of sources advertising chunk i
    chunk_mib:float
    deadline:float

@dataclass
class Req:
    id:int
    source:str
    chunk:int
    started:float
    timeout:float

class Policy:
    family='base'; aware=False
    def __init__(self,ctx,safety=1.15,degrade=1.,prior=4.,probe=False,max_conn=None):
        self.ctx=ctx; self.safety=safety; self.degrade=degrade; self.probe=probe; self.probed=False; self.max_conn=max_conn
        self.est={s:prior for s in ctx.sources}; self.blocked={s:0. for s in ctx.sources}
        # Backup source: the most expensive source that advertises every chunk (v1: always the CDN).
        complete=[s for s in ctx.sources if all(s in h for h in ctx.holders)]
        self.expensive=max(complete or ctx.sources,key=lambda s:ctx.price[s])
        self.samples={s:[] for s in ctx.sources}; self.exposure=dict.fromkeys(ctx.sources,0.)
        self.oks=Counter(); self.fails=Counter()
        self.cheap=tuple(s for s in ctx.sources if s!=self.expensive)
        self.missing={}
        for i,h in enumerate(ctx.holders): self.missing.setdefault(h,set()).add(i)
        self.n_missing=len(ctx.holders); self.done=set(); self.duplicates=0; self.failures=0
        self.order=lambda x:(self.ctx.price[x],-self.est[x])

    # --- bookkeeping -------------------------------------------------------------------------
    def _take(self,pattern):
        i=min(self.missing[pattern]); self.missing[pattern].discard(i); self.n_missing-=1; return i
    def _put(self,i):
        self.missing[self.ctx.holders[i]].add(i); self.n_missing+=1
    def _patterns(self): return [(p,len(c)) for p,c in self.missing.items() if c]
    def _covers(self,subset):
        ss=set(subset); return bool(ss) and all(p&ss for p,_ in self._patterns())
    def _work(self,inflight):
        return (self.n_missing+len({r.chunk for r in inflight.values()}))*self.ctx.chunk_mib
    def expected(self,s,est,n_on):
        # Expected seconds for one request when n_on requests share source s.
        return self.ctx.chunk_mib*max(1,n_on)/max(est[s],.05)
    def conc(self,s):
        c=self.ctx.concurrency[s]; return c if self.max_conn is None else min(c,self.max_conn)
    def _probe_actions(self,t,on,eligible):
        """Early source activation: one request to every source at the start, to measure it."""
        acts=[]
        if self.probe and not self.probed:
            self.probed=True
            for s in eligible:
                if on[s]>=self.conc(s): continue
                best=None
                for p,c in self.missing.items():
                    if c and s in p:
                        key=(len(p),min(c))
                        if best is None or key<best[0]: best=(key,p)
                if best: acts.append((s,self._take(best[1]),self.timeout(s,on[s]))); on[s]+=1
        return acts
    def timeout(self,s,n_on):
        if not self.aware: return 5.
        return min(5.,max(.3,4*(.02+self.expected(s,self.est,n_on+1))))

    # --- source selection (overridden per family) --------------------------------------------
    def choose(self,t,eligible,est,inflight): return eligible
    def _gate(self,t,eligible,est,inflight):
        """Recoverability gate: True means 'use everything now'."""
        if not self.aware or self.degrade>=1: return False
        worst=sum(est[s]*(1 if s==self.expensive else self.degrade) for s in eligible)
        return t+self._work(inflight)/max(worst,.001)*self.safety>self.ctx.deadline

    # --- main hooks ----------------------------------------------------------------------------
    def estimates(self,t,inflight,on):
        """Per-source goodput estimates used for planning. Deadline-aware policies cap a source's
        estimate when one of its in-flight requests is already overdue (straggler detection)."""
        if not self.aware: return self.est
        view=dict(self.est)
        for r in inflight.values():
            age=t-r.started; s=r.source
            if age>self.expected(s,self.est,on[s]): view[s]=min(view[s],self.ctx.chunk_mib*on[s]/age)
        return view

    def decide(self,t,inflight):
        """Return (new requests as (source, chunk, timeout), next wake time or None)."""
        on=Counter(r.source for r in inflight.values())
        view=self.estimates(t,inflight,on)
        eligible=[s for s in self.ctx.sources if t>=self.blocked[s]]
        actions=self._probe_actions(t,on,eligible)
        active=self.choose(t,eligible,view,inflight); aset=set(active)
        for s in sorted(active,key=self.order):
            while on[s]<self.conc(s):
                best=None
                for p,c in self.missing.items():
                    if c and s in p:
                        key=(len(p&aset),min(c))
                        if best is None or key<best[0]: best=(key,p)
                if best is None: break
                actions.append((s,self._take(best[1]),self.timeout(s,on[s]))); on[s]+=1
        if self.aware: self._endgame_all(t,inflight,view,on,actions)
        return actions,(t+.05 if self.aware else None)

    def _endgame_all(self,t,inflight,view,on,actions):
        for s in sorted(self.ctx.sources,key=self.order):
            if on[s]>=self.conc(s) or t<self.blocked[s]: continue
            if any(c and s in p for p,c in self.missing.items()): continue
            i=self._endgame(s,t,inflight,view,on)
            if i is not None:
                actions.append((s,i,self.timeout(s,on[s]))); on[s]+=1; self.duplicates+=1

    def _endgame(self,s,t,inflight,view,on):
        copies=Counter(r.chunk for r in inflight.values()); best=None
        for r in inflight.values():
            if r.source==s or copies[r.chunk]>1 or s not in self.ctx.holders[r.chunk]: continue
            age=t-r.started
            remaining=max(self.expected(r.source,view,on[r.source])-age,.5*age)
            dup=self.expected(s,view,on[s]+1)
            if dup*self.safety<remaining and t+remaining*self.safety>self.ctx.deadline and (best is None or remaining>best[0]):
                best=(remaining,r.chunk)
        return None if best is None else best[1]

    def _observe(self,t,s,x): pass
    def on_result(self,t,req,status,mib,seconds,share_n,inflight):
        """Outcome of one request. `inflight` excludes it. Returns request ids to cancel."""
        s=req.source; i=req.chunk
        if status!='cancelled': self.exposure[s]+=seconds
        if status=='ok':
            self.oks[s]+=1; self.samples[s]=(self.samples[s]+[self.ctx.chunk_mib*max(1,share_n)/max(seconds,1e-4)])[-10:]
            self._observe(t,s,self.samples[s][-1])
            cancels=[]
            if i not in self.done:
                self.done.add(i); cancels=[r.id for r in inflight.values() if r.chunk==i]
            self.est[s]=.35*self.est[s]+.65*self.ctx.chunk_mib*max(1,share_n)/max(seconds,1e-4)
            return cancels
        if status=='cancelled': return []
        self.failures+=1; self.fails[s]+=1
        if status=='timeout' and mib>0:
            self.est[s]=.35*self.est[s]+.65*max(mib*max(1,share_n)/max(seconds,1e-4),.05)
        else: self.est[s]*=.5
        self.blocked[s]=t+.4
        if i not in self.done and all(r.chunk!=i for r in inflight.values()): self._put(i)
        return []

class CdnOnly(Policy):
    family='cdn_only'
    def choose(self,t,eligible,est,inflight): return [self.expensive] if self.expensive in eligible else []

class HybridAll(Policy):
    family='hybrid_all'

class HybridAware(Policy):
    family='hybrid_aware'; aware=True

class CheapFirst(Policy):
    family='cheap_first'
    def choose(self,t,eligible,est,inflight):
        cheap=[s for s in eligible if s!=self.expensive]
        return cheap if self._covers(cheap) else eligible

class CheapDeadline(Policy):
    family='cheap_deadline'; aware=True
    def choose(self,t,eligible,est,inflight):
        if self._gate(t,eligible,est,inflight): return eligible
        cheap=[s for s in eligible if s!=self.expensive]
        if not self._covers(cheap): return eligible
        rate=sum(est[s] for s in cheap)
        return cheap if t+self._work(inflight)/max(rate,.001)*self.safety<=self.ctx.deadline else eligible

class IdalBasic(Policy):
    family='idal_basic'
    def choose(self,t,eligible,est,inflight):
        if self._gate(t,eligible,est,inflight): return eligible
        if not self.n_missing: return []
        pats=self._patterns(); work=self._work(inflight); remaining=max(.001,self.ctx.deadline-t)
        chunk=self.ctx.chunk_mib; feasible=[]
        for k in range(1,len(eligible)+1):
            for sub in itertools.combinations(eligible,k):
                ss=set(sub)
                if not all(p&ss for p,_ in pats): continue
                total=sum(est[s] for s in sub); excl=dict.fromkeys(sub,0.)
                for p,c in pats:
                    inter=p&ss
                    if len(inter)==1: excl[next(iter(inter))]+=c*chunk
                bound=max([work/max(total,.001)]+[excl[s]/max(est[s],.001) for s in sub])
                cost=sum(self.ctx.price[s]*est[s] for s in sub)/max(total,.001)
                if bound*self.safety<=remaining: feasible.append((cost,-total,sub))
        return list(min(feasible)[2]) if feasible else eligible

class Idal(IdalBasic):
    family='idal'; aware=True

class LpMpc(Policy):
    """New in this iteration (derived from the oracle's structure, no prediction, no ML).
    At every decision it solves the fluid cost LP for the remaining chunks over the remaining
    time, assuming each source keeps its *estimated* goodput (divided by `safety`; cheap sources
    also scaled by `degrade` as insurance). Sources then fetch only the chunks the plan assigns
    them, except that the cheapest available holder of a chunk may always fetch it. If the plan
    is infeasible the deadline is at risk, and every eligible source is used (as hybrid_all).
    It keeps the deadline-aware transfer features (timeouts, straggler estimates, endgame)."""
    family='lp_mpc'; aware=True
    def _plan(self,t,view,eligible,on):
        from .lp import lp_min
        chunk=self.ctx.chunk_mib; T=max(1e-3,self.ctx.deadline-t)
        pats=[(p,len(c)) for p,c in self.missing.items() if c and p&set(eligible)]
        if not pats: return {}
        cap={}
        for s in eligible:
            c=view[s]*T/self.safety*(1. if s==self.expensive else self.degrade)/chunk-on[s]
            cap[s]=max(c,0.)
        keys=[(p,s) for p,_ in pats for s in sorted(p) if s in cap]
        A_eq=[[1. if kp==p else 0. for kp,_ in keys] for p,_ in pats]; b_eq=[float(m) for _,m in pats]
        A_ub=[[1. if ks==s else 0. for _,ks in keys] for s in cap]; b_ub=[cap[s] for s in cap]
        st,x,_=lp_min([self.ctx.price[s] for _,s in keys],A_ub,b_ub,A_eq,b_eq)
        if st!='optimal': return None
        alloc={}
        for (p,s),v in zip(keys,x):
            if v>1e-9: alloc[(p,s)]=v
        return alloc
    def decide(self,t,inflight):
        on=Counter(r.source for r in inflight.values()); view=self.estimates(t,inflight,on)
        eligible=[s for s in self.ctx.sources if t>=self.blocked[s]]
        actions=self._probe_actions(t,on,eligible)
        alloc=self._plan(t,view,eligible,on) if self.n_missing else {}
        self._dispatch(eligible,alloc,on,actions)
        self._endgame_all(t,inflight,view,on,actions)
        return actions,t+.05
    def _dispatch(self,eligible,alloc,on,actions):
        eset=set(eligible)
        for s in sorted(eligible,key=self.order):
            while on[s]<self.conc(s):
                best=None
                for p,c in self.missing.items():
                    if not c or s not in p: continue
                    if alloc is None: key=(0,len(p&eset),min(c))                       # deadline at risk: work-conserving
                    elif alloc.get((p,s),0)>=1-1e-9 or (alloc.get((p,s),0)>1e-9 and on[s]==0): key=(0,-alloc[(p,s)],min(c))
                    elif min(p&eset,key=lambda x:(self.ctx.price[x],self.ctx.sources.index(x)))==s: key=(1,0,min(c))  # cheapest holder may always fetch (ties: source order)
                    else: continue
                    if best is None or key<best[0]: best=(key,p)
                if best is None: break
                p=best[1]; actions.append((s,self._take(p),self.timeout(s,on[s]))); on[s]+=1
                if alloc and (p,s) in alloc: alloc[(p,s)]-=1

class RobustMpc(LpMpc):
    """C3, robust allocation: lp_mpc planned on a lower-confidence goodput per source
    (mean - z * sd of its recent request throughputs), scaled by its observed availability
    (Laplace-smoothed share of successful requests)."""
    family='robust_mpc'
    def __init__(self,ctx,z=1.,**kw): super().__init__(ctx,**kw); self.z=z
    def estimates(self,t,inflight,on):
        view=super().estimates(t,inflight,on); out={}
        for s in self.ctx.sources:
            xs=self.samples[s]
            if len(xs)>=2:
                m=sum(xs)/len(xs); sd=math.sqrt(sum((x-m)**2 for x in xs)/(len(xs)-1)); lo=max(m-self.z*sd,.1*m)
            else: lo=(xs[0] if xs else view[s])*max(.1,1-.3*self.z)
            avail=(self.oks[s]+1)/(self.oks[s]+self.fails[s]+2)
            out[s]=min(view[s],lo)*avail
        return out

class MpcHolt(LpMpc):
    """C2, model predictive control with a conventional forecaster: Holt's linear trend on each
    source's request throughputs; plans with the forecast mean over the remaining time."""
    family='mpc_holt'
    def __init__(self,ctx,alpha=.5,beta=.3,**kw):
        super().__init__(ctx,**kw); self.alpha=alpha; self.beta=beta; self.holt={}
    def _observe(self,t,s,x):
        if s not in self.holt: self.holt[s]=(x,0.,t); return
        lv,tr,t0=self.holt[s]; dt=max(t-t0,1e-3)
        nl=self.alpha*x+(1-self.alpha)*(lv+tr*dt)
        self.holt[s]=(nl,self.beta*(nl-lv)/dt+(1-self.beta)*tr,t)
    def estimates(self,t,inflight,on):
        view=super().estimates(t,inflight,on); out=dict(view); H=max(0.,self.ctx.deadline-t)
        for s,(lv,tr,t0) in self.holt.items():
            f=lv+tr*((t-t0)+H/2); out[s]=min(view[s],min(max(f,.2*lv),2*lv))
        return out

class Chance(LpMpc):
    """C4, stochastic (chance-constrained) insurance. Cheap sources follow a cost LP over the
    cheap sources only. The backup (most expensive complete) source is activated only while a
    Monte Carlo estimate of P(meeting the deadline if the backup stays idle for the next 0.25 s)
    is below q. Futures are sampled from each source's fitted model: log-normal goodput
    (mean = current estimate, spread from recent samples) and an on/off outage process with
    hazard (1 + failures) / (2 + exposure seconds) and 0.5 s mean outages."""
    family='chance'
    def __init__(self,ctx,q=.9,K=32,**kw):
        kw.setdefault('safety',1.)
        super().__init__(ctx,**kw); self.q=q; self.K=K; self.rng=random.Random(20261128)
        self.p_idle=0.; self.next_mc=-1.; self.last_fails=0
    def _cap(self,s,view,T,b):
        xs=self.samples[s]; m=max(view[s],1e-3)
        if len(xs)>=2:
            mu=sum(xs)/len(xs); cv=max(.05,math.sqrt(sum((x-mu)**2 for x in xs)/(len(xs)-1))/max(mu,1e-6))
        else: cv=.5 if xs else 1.
        sg=math.sqrt(math.log(1+cv*cv)); r=m*math.exp(self.rng.gauss(-.5*sg*sg,sg))
        lam=(1+self.fails[s])/(2+self.exposure[s]); pf=1-math.exp(-lam*b); pr=min(1.,b/.5)
        up=True; cap=0.; left=T
        while left>1e-9:
            d=min(b,left)
            if up: cap+=r*d; up=self.rng.random()>=pf
            else: up=self.rng.random()<pr
            left-=d
        return cap
    def _p_idle(self,t,view,inflight):
        T=self.ctx.deadline-t
        if T<=0: return 0.
        b=.25; x=self.expensive; S=self.ctx.sources; chunk=self.ctx.chunk_mib
        # Remaining work per availability pattern (missing plus in-flight chunks).
        work=Counter({p:len(c) for p,c in self.missing.items() if c})
        for i in {r.chunk for r in inflight.values()}: work[self.ctx.holders[i]]+=1
        # Fluid feasibility (Hall's condition): for every subset A of sources, the work that
        # only A can serve must fit in A's capacity.
        subsets=[frozenset(A) for k in range(1,len(S)+1) for A in itertools.combinations(S,k)]
        need={A:sum(n for p,n in work.items() if p<=A)*chunk*self.safety for A in subsets}
        need={A:v for A,v in need.items() if v>0}
        ok=0
        for _ in range(self.K):
            cap={s:self._cap(s,view,(max(0.,T-b) if s==x else T),b) for s in S}
            if all(sum(cap[s] for s in S if s in A)>=v for A,v in need.items()): ok+=1
        return ok/self.K
    def decide(self,t,inflight):
        on=Counter(r.source for r in inflight.values()); view=self.estimates(t,inflight,on)
        eligible=[s for s in self.ctx.sources if t>=self.blocked[s]]
        actions=self._probe_actions(t,on,eligible)
        if t>=self.next_mc or self.failures!=self.last_fails:
            self.p_idle=self._p_idle(t,view,inflight); self.next_mc=t+.2; self.last_fails=self.failures
        x=self.expensive; cheap_el=[s for s in eligible if s!=x]
        alloc=self._plan(t,view,cheap_el,on) if self.n_missing and cheap_el else {}
        self._dispatch(cheap_el,alloc,on,actions)
        if x in eligible and (self.p_idle<self.q or not cheap_el):
            cs=set(cheap_el)
            while on[x]<self.conc(x):
                best=None
                for p,c in self.missing.items():
                    if c and x in p:
                        key=(len(p&cs),min(c))
                        if best is None or key<best[0]: best=(key,p)
                if best is None: break
                actions.append((x,self._take(best[1]),self.timeout(x,on[x]))); on[x]+=1
        self._endgame_all(t,inflight,view,on,actions)
        return actions,t+.05

FAMILIES={c.family:c for c in (CdnOnly,HybridAll,HybridAware,CheapFirst,CheapDeadline,IdalBasic,Idal,LpMpc,RobustMpc,MpcHolt,Chance)}
SAFETIES=(1.0,1.15,1.3,1.6,2.2,3.0)
DEGRADES=(1.,.3,.1)

def config_grid():
    """Every deployable configuration swept in this iteration, as (config_id, family, kwargs)."""
    out=[(f,f,{}) for f in ('cdn_only','hybrid_all','hybrid_aware','cheap_first')]
    out+=[(f'idal_basic[s={sf}]','idal_basic',{'safety':sf}) for sf in SAFETIES]
    for fam in ('cheap_deadline','idal','lp_mpc'):
        out+=[(f'{fam}[s={sf},d={dg}]',fam,{'safety':sf,'degrade':dg}) for sf in SAFETIES for dg in DEGRADES]
    return out

def make_policy(family,ctx,**kw): return FAMILIES[family](ctx,**kw)

def config_grid_v2():
    """Configurations swept in the v2 study (Phase C), as (config_id, family, kwargs)."""
    out=[(f,f,{}) for f in ('cdn_only','hybrid_all','hybrid_aware','cheap_first')]
    out+=[(f'idal_basic[s={sf}]','idal_basic',{'safety':sf}) for sf in (1.0,1.3,1.6)]
    S4=(1.0,1.3,1.6,2.2); D3=(1.,.3,.1)
    for fam in ('cheap_deadline','idal','lp_mpc'):
        out+=[(f'{fam}[s={sf},d={dg}]',fam,{'safety':sf,'degrade':dg}) for sf in S4 for dg in D3]
    out+=[(f'lp_mpc[s={sf},d={dg},probe]','lp_mpc',{'safety':sf,'degrade':dg,'probe':True}) for sf in (1.0,1.3,1.6) for dg in (1.,.3)]
    out+=[(f'cheap_deadline[s={sf},d={dg},probe]','cheap_deadline',{'safety':sf,'degrade':dg,'probe':True}) for sf in (1.3,1.6) for dg in (.3,.1)]
    out+=[(f'robust_mpc[z={z},s={sf}{",probe" if pr else ""}]','robust_mpc',{'z':z,'safety':sf,'probe':pr})
          for z in (.5,1.,2.) for sf in (1.0,1.3) for pr in (False,True)]
    out+=[(f'mpc_holt[s={sf}]','mpc_holt',{'safety':sf}) for sf in (1.0,1.3,1.6)]
    out+=[(f'chance[q={q}{",probe" if pr else ""}]','chance',{'q':q,'probe':pr}) for q in (.8,.9,.95,.99) for pr in (False,True)]
    out+=[(f'chance[q={q},s={sf},probe]','chance',{'q':q,'safety':sf,'probe':True}) for q,sf in ((.999,1.),(.99,1.3),(.999,1.3),(.999,1.6))]
    out+=[('hybrid_aware[conn1]','hybrid_aware',{'max_conn':1}),('lp_mpc[s=1.3,d=1.0,conn1]','lp_mpc',{'safety':1.3,'degrade':1.,'max_conn':1})]
    return out

# --- iteration 4: give-up for every policy ------------------------------------------------------
def cheap_mode_actions(pol,t,inflight):
    """Cost mode for a download whose deadline has passed: cheap sources fetch everything they
    hold (work-conserving, cheapest first); the backup fetches only chunks that no eligible cheap
    source holds. No duplicates. Uses only the policy's own state."""
    on=Counter(r.source for r in inflight.values()); x=pol.expensive; acts=[]
    el=[s for s in pol.ctx.sources if t>=pol.blocked[s] and s!=x]; es=set(el)
    for s in sorted(el,key=pol.order):
        while on[s]<pol.conc(s):
            best=None
            for p,c in pol.missing.items():
                if c and s in p:
                    key=(len(p&es),min(c))
                    if best is None or key<best[0]: best=(key,p)
            if best is None: break
            acts.append((s,pol._take(best[1]),pol.timeout(s,on[s]))); on[s]+=1
    if t>=pol.blocked[x]:
        while on[x]<pol.conc(x):
            best=None
            for p,c in pol.missing.items():
                if c and x in p and not (p&es) and (best is None or min(c)<best[0]): best=(min(c),p)
            if best is None: break
            acts.append((x,pol._take(best[1]),pol.timeout(x,on[x]))); on[x]+=1
    return acts

class GiveUp:
    """Wraps any policy: after the deadline has passed, insurance has no value for the deadline,
    so switch to cheap_mode_actions. Applied identically to every competitor in iteration 4."""
    def __init__(self,inner): self.__dict__['inner']=inner
    def __getattr__(self,k): return getattr(self.inner,k)
    def decide(self,t,inflight):
        if t>self.inner.ctx.deadline: return cheap_mode_actions(self.inner,t,inflight),t+.05
        return self.inner.decide(t,inflight)
    def on_result(self,*a): return self.inner.on_result(*a)

def make_policy_v4(family,ctx,giveup=False,**kw):
    p=make_policy(family,ctx,**kw); return GiveUp(p) if giveup else p
