"""Cost-aware chunk scheduling policy for the IDAL SDK.

Extracted verbatim from research/policies.py (classes Context, Req, Policy, LpMpc) so the SDK
runs the same code that was evaluated in iterations 2-5. No ML, no prediction: LpMpc solves the
fluid min-cost LP over the remaining chunks with its own goodput estimates at every decision.
Only change: the LP import points at the SDK copy of the solver.
"""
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

