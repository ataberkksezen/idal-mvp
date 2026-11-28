"""Iteration 5: representative conventional delivery strategies plus flexible-acquisition variants
of the LP-MPC engine. Like policies.py, nothing here sees the trace: only the Context and the
policy's own request outcomes.

Conventional strategies (approximations of deployed techniques; see ITERATION_5_REPORT.md):
  FixedSource    - single-CDN delivery (one HTTP source per segment)
  P2PHybrid      - peer-assisted HTTP streaming in the style of commercial P2P-CDN SDKs
                   (Streamroot / Peer5 / P2P Media Loader): segments far from their playback
                   deadline are fetched from peers and the edge cache; segments inside the
                   urgent window, or that the peer side cannot cover, go to one HTTP CDN.
Multi-CDN steering (performance- or cost-based choice of one CDN per segment) is done by the
caller choosing FixedSource's source from its own throughput history.
Flexible acquisition:
  CodedLpMpc     - LP-MPC over an erasure-coded segment: any `need` of the n coded chunks
                   suffice; `extra` caps in-flight requests beyond the remaining need
                   (selective redundancy).
"""
from collections import Counter
from .policies import Policy, LpMpc

class FixedSource(Policy):
    family='fixed_source'; aware=True
    def __init__(self,ctx,source,**kw): super().__init__(ctx,**kw); self.source=source
    def choose(self,t,eligible,est,inflight): return [self.source] if self.source in eligible else []
    def _endgame_all(self,*a): return

class P2PHybrid(Policy):
    family='p2p_hybrid'; aware=True
    def __init__(self,ctx,http_source,urgent=6.,**kw):
        super().__init__(ctx,**kw); self.http=http_source; self.urgent=urgent
    def choose(self,t,eligible,est,inflight):
        p2p=[s for s in eligible if s.startswith('p') or s=='edge']
        if self.ctx.deadline-t>self.urgent and p2p and self._covers(p2p):
            # P2P phase: give up on the peers when they cannot finish before the urgent window
            rate=sum(est[s] for s in p2p)
            if t+self._work(inflight)/max(rate,1e-3)<=self.ctx.deadline-self.urgent: return p2p
        return [self.http]+([s for s in p2p] if self.ctx.deadline-t>self.urgent else [])

class CodedLpMpc(LpMpc):
    family='coded_lp_mpc'
    def __init__(self,ctx,need,extra=1,**kw):
        super().__init__(ctx,**kw); self.need=need; self.extra=extra
    def _remaining(self,inflight): return max(0,self.need-len(self.done)-len({r.chunk for r in inflight.values()}))
    def _work(self,inflight):
        return (max(0,self.need-len(self.done)))*self.ctx.chunk_mib
    def _plan(self,t,view,eligible,on):
        from .lp import lp_min
        chunk=self.ctx.chunk_mib; T=max(1e-3,self.ctx.deadline-t)
        pats=[(p,len(c)) for p,c in self.missing.items() if c and p&set(eligible)]
        R=self._remaining_cache
        if not pats or R<=0: return {}
        cap={s:max(view[s]*T/self.safety*(1. if s==self.expensive else self.degrade)/chunk-on[s],0.) for s in eligible}
        keys=[(p,s) for p,_ in pats for s in sorted(p) if s in cap]
        A_ub=[[1. if kp==p else 0. for kp,_ in keys] for p,_ in pats]; b_ub=[float(m) for _,m in pats]
        A_ub+=[[1. if ks==s else 0. for _,ks in keys] for s in cap]; b_ub+=[cap[s] for s in cap]
        st,x,_=lp_min([self.ctx.price[s] for _,s in keys],A_ub,b_ub,[[1.]*len(keys)],[float(R)])
        if st!='optimal': return None
        return {(p,s):v for (p,s),v in zip(keys,x) if v>1e-9}
    def decide(self,t,inflight):
        self._remaining_cache=self._remaining(inflight)
        if self._remaining_cache<=0 and len(inflight)>=self.extra: return [],t+.05
        acts,w=super().decide(t,inflight)
        room=self._remaining_cache+self.extra-len(inflight)
        keep=acts[:max(0,room)]
        for s,i,_ in acts[len(keep):]: self._put(i)          # return chunks not requested
        return keep,w
    def _endgame_all(self,*a): return                        # coding replaces duplicate requests

class ReceiverAwareLpMpc(LpMpc):
    """LP-MPC for heterogeneous sources behind one access link (iteration 5).
    - agg: the player's recent aggregate throughput (max of the last 5 segment throughputs),
      a client-side observation of what the access link delivers.
    - Per-source estimates are depressed when sources share the access link, so an infeasible
      plan is re-checked against the aggregate: if the deadline cannot be met even at link speed,
      extra (expensive) sources cannot help, and the engine plans the earliest link-limited finish
      at minimum cost; otherwise per-source capacities are rescaled to the aggregate and re-solved.
    - Peer capacity is derated by peer_derate in the plan (churn, shared uplinks, setup)."""
    family='ra_lp_mpc'
    def __init__(self,ctx,agg=None,peer_derate=.5,**kw):
        super().__init__(ctx,**kw); self.agg=agg; self.peer_derate=peer_derate
    def _solve(self,t,view,eligible,on,T,scale):
        from .lp import lp_min
        chunk=self.ctx.chunk_mib
        pats=[(p,len(c)) for p,c in self.missing.items() if c and p&set(eligible)]
        if not pats: return {}
        cap={}
        for s in eligible:
            f=(1. if s==self.expensive else self.degrade)*(self.peer_derate if s.startswith('p') else 1.)
            cap[s]=max(view[s]*scale*T/self.safety*f/chunk-on[s],0.)
        keys=[(p,s) for p,_ in pats for s in sorted(p) if s in cap]
        A_eq=[[1. if kp==p else 0. for kp,_ in keys] for p,_ in pats]; b_eq=[float(m) for _,m in pats]
        A_ub=[[1. if ks==s else 0. for _,ks in keys] for s in cap]; b_ub=[cap[s] for s in cap]
        if self.agg:   # the access link caps the total
            A_ub.append([1.]*len(keys)); b_ub.append(max(self.agg*T/chunk-sum(on.values()),0.))
        st,x,_=lp_min([self.ctx.price[s] for _,s in keys],A_ub,b_ub,A_eq,b_eq)
        if st!='optimal': return None
        return {(p,s):v for (p,s),v in zip(keys,x) if v>1e-9}
    def _plan(self,t,view,eligible,on):
        T=max(1e-3,self.ctx.deadline-t)
        alloc=self._solve(t,view,eligible,on,T,1.)
        if alloc is not None or not self.agg: return alloc
        W=(self.n_missing+sum(on.values()))*self.ctx.chunk_mib
        tot=sum(view[s] for s in eligible) or 1e-3
        scale=max(1.,min(4.,self.agg/tot))                    # undo sharing-depressed estimates
        if W/T<=self.agg/self.safety:
            alloc=self._solve(t,view,eligible,on,T,scale)
            if alloc is not None: return alloc
        # deadline infeasible at link speed: earliest link-limited finish, cheapest sources first
        T2=max(T,W/max(self.agg,1e-3)*self.safety*1.05)
        alloc=self._solve(t,view,eligible,on,T2,scale)
        return alloc

class EdgeFirst(Policy):
    """Classic operator cache tier (ISP-embedded edge, pull-through from origin): every chunk is
    requested from the edge; one HTTP CDN is added only when the edge cannot finish in time by
    its own estimate (or is unavailable)."""
    family='edge_first'; aware=True
    def __init__(self,ctx,http_source,**kw): super().__init__(ctx,**kw); self.http=http_source
    def choose(self,t,eligible,est,inflight):
        if 'edge' in eligible:
            if t+self._work(inflight)/max(est['edge'],1e-3)*1.3<=self.ctx.deadline: return ['edge']
            return ['edge',self.http]
        return [self.http]
