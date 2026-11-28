"""Iteration 4: continuous predictive acquisition (CPA).

One acquisition engine (lp_mpc machinery: cost LP over the remaining chunks, deadline-aware
transfer features) whose operating mode is re-chosen during the download, not once:
  - at decision epochs every 10% of the deadline, continuing after the deadline (lateness),
  - and on events: any failed request, or the cost plan turning infeasible.
The mode (ACTIONS) sets source allocation, backup capacity, safety margin and concurrency until
the next decision. Cancellation and reassignment are the engine's (timeouts, straggler caps,
endgame duplicates with first-copy-wins cancellation); every action keeps them. Chunk size is
fixed per trace in this simulator; the value of flexible chunking is bounded by the fluid LP,
which treats work as infinitely divisible.

Controllers (who chooses the action), all with the same action space and observations:
  rule      - non-ML: thresholds on the Hall's-condition capacity margins of cheap sources and of
              all sources, computed from current goodput estimates.
  forecast  - the same rule on statistical forecasts: per-source lower-confidence goodput
              (EWMA mean - z * EWMA sd) times an outage-availability estimate.
  ml        - one-step policy improvement: per-action logistic/ridge models of the outcome of
              taking an action now and following the rule controller afterwards (estimated by
              rollouts in the simulator), choosing argmin E[cost] + lam*P(miss) + kappa*E[late].
Nothing here reads the trace; controllers see only the Context and the policy's own outcomes.
"""
import math
from collections import Counter
from .policies import LpMpc, cheap_mode_actions
from .risk import features as risk_features, _margin, _clip, _log, Scaler, fit_logistic, fit_ridge

ACTIONS=(('cheap',None),            # backup only for chunks no eligible cheap source holds
         ('lp1.0',(1.0,1.,None)),   # (safety, degrade, max_conn)
         ('lp1.3',(1.3,1.,None)),
         ('lp1.6',(1.6,1.,None)),
         ('lp2.2',(2.2,1.,None)),
         ('ins.3',(1.3,.3,None)),   # insured: cheap capacity derated to 30% in the plan
         ('ins.1',(1.3,.1,None)),
         ('all',(1.3,1.,None)),     # every eligible source, work-conserving
         ('lp1.3c1',(1.3,1.,1)))    # one connection per source (fewer handshakes, less parallelism)
A_NAMES=tuple(a for a,_ in ACTIONS); A=len(ACTIONS)
EPOCHS=tuple(round(.1*k,2) for k in range(10))+(1.,1.25,1.5,2.,3.)   # x deadline

class Cpa(LpMpc):
    family='cpa'
    def __init__(self,ctx,controller=None,forced=None,epochs=EPOCHS,events=True,**kw):
        """controller(pol,t,inflight,view,on) -> action index. forced: {epoch index: action}
        overrides the controller at those epochs (rollouts and hindsight search)."""
        kw.setdefault('probe',True); super().__init__(ctx,safety=1.3,degrade=1.,**kw)
        self.controller=controller; self.forced=forced or {}; self.epochs=epochs; self.events=events; self.capture=False; self.captured={}
        self.k=-1; self.action=A_NAMES.index('lp1.3'); self.history=[]; self.last_fail=0; self.was_infeasible=False
        self.mean=dict.fromkeys(ctx.sources); self.var=dict.fromkeys(ctx.sources,0.)
    def _observe(self,t,s,x):
        m=self.mean[s]
        if m is None: self.mean[s]=x; return
        d=x-m; self.mean[s]=m+.3*d; self.var[s]=.7*(self.var[s]+.3*d*d)
    def _apply(self,a):
        self.action=a; p=ACTIONS[a][1]
        if p is not None: self.safety,self.degrade,self.max_conn=p
    def epoch_due(self,t):
        nxt=self.k+1
        return nxt<len(self.epochs) and t>=self.epochs[nxt]*self.ctx.deadline-1e-12
    def decide(self,t,inflight):
        on=Counter(r.source for r in inflight.values()); view=self.estimates(t,inflight,on)
        trig=False
        while self.epoch_due(t): self.k+=1; trig=True
        if self.k in self.forced and trig:
            if self.capture: self.captured[self.k]=state_features(self,t,inflight,view,on)
            self._apply(self.forced[self.k]); self.history.append((round(t,4),self.k,self.forced[self.k],'forced'))
        elif self.controller is not None and (trig or (self.events and self.failures!=self.last_fail)):
            a=self.controller(self,t,inflight,view,on)
            if a!=self.action or trig: self.history.append((round(t,4),self.k,a,'epoch' if trig else 'event'))
            self._apply(a)
        self.last_fail=self.failures
        name=A_NAMES[self.action]
        if name=='cheap':
            acts=self._probe_actions(t,on,[s for s in self.ctx.sources if t>=self.blocked[s]])
            if self.n_missing:
                x=self.expensive; el=[s for s in self.ctx.sources if t>=self.blocked[s] and s!=x]
                alloc=self._plan(t,view,el,on) if el else {}
                self._dispatch(el,alloc,on,acts)
            acts+=self._backup_uncovered(t,on)
            return acts,t+.05
        return super().decide(t,inflight)
    def _backup_uncovered(self,t,on):
        x=self.expensive; acts=[]
        if t<self.blocked[x]: return acts
        es={s for s in self.ctx.sources if t>=self.blocked[s] and s!=x}
        while on[x]<self.conc(x):
            best=None
            for p,c in self.missing.items():
                if c and x in p and not (p&es) and (best is None or min(c)<best[0]): best=(min(c),p)
            if best is None: break
            acts.append((x,self._take(best[1]),self.timeout(x,on[x]))); on[x]+=1
        return acts
    def _plan(self,t,view,eligible,on):
        if A_NAMES[self.action]=='all': return None
        return super()._plan(t,view,eligible,on)

# --- state summary shared by controllers ----------------------------------------------------------
def margins(pol,t,inflight,view,forecast_z=None):
    """(cheap margin, total margin): Hall's-condition capacity / remaining work over the time left
    to the deadline (or 1 s past it), using estimates or lower-confidence forecasts."""
    ctx=pol.ctx; chunk=ctx.chunk_mib; T=max(ctx.deadline-t,.25)
    work=Counter({p:len(c)*chunk for p,c in pol.missing.items() if c})
    for i in {r.chunk for r in inflight.values()}: work[ctx.holders[i]]+=chunk
    rate={}
    for s in ctx.sources:
        r=view[s]
        if forecast_z is not None and pol.mean[s] is not None:
            sd=math.sqrt(max(pol.var[s],0.)); r=min(r,max(pol.mean[s]-forecast_z*sd,.1*pol.mean[s]))
            r*=(pol.oks[s]+1)/(pol.oks[s]+pol.fails[s]+2)
        rate[s]=r
    cap={s:rate[s]*T for s in ctx.sources}
    return (_margin(work,cap,pol.cheap) if pol.cheap else 0.),_margin(work,cap,ctx.sources)

class RuleController:
    """Non-ML controller. Before the deadline: cheap-only if the cheap margin >= theta_c; the LP at
    the given safety if the total margin >= theta_t; 'hopeless' mode if the total margin < theta_h;
    otherwise every source. After the deadline: the `post` action."""
    def __init__(self,theta_c=2.,theta_t=1.3,theta_h=0.,lp='lp1.3',hopeless='cheap',post='cheap',forecast_z=None,mid='all'):
        self.__dict__.update(theta_c=theta_c,theta_t=theta_t,theta_h=theta_h,lp=A_NAMES.index(lp),hopeless=A_NAMES.index(hopeless),
                             post=A_NAMES.index(post),z=forecast_z,mid=A_NAMES.index(mid))
    def __call__(self,pol,t,inflight,view,on):
        if t>pol.ctx.deadline: return self.post
        mc,mt=margins(pol,t,inflight,view,self.z)
        if mc>=self.theta_c: return A_NAMES.index('cheap')
        if mt>=self.theta_t: return self.lp
        if mt<self.theta_h: return self.hopeless
        return self.mid

def state_features(pol,t,inflight,view,on):
    """risk.py's 23 deployable features plus decision-time features."""
    x=risk_features(pol,t,inflight,view,on)
    mc,mt=margins(pol,t,inflight,view,1.)
    d=pol.ctx.deadline
    return x+[t/d,float(t>d),_clip(_log(mc) if mc<math.inf else 4.),_clip(_log(mt) if mt<math.inf else 4.),
              float(pol.action==A_NAMES.index('cheap')),float(pol.action==A_NAMES.index('all'))]

class QModel:
    """Per-action models of the rollout outcome: P(meet), E[cost], E[lateness / deadline]."""
    def __init__(self,doc): self.doc=doc; self.mu=doc['mu']; self.sd=doc['sd']
    @staticmethod
    def fit(X,acts,met,cost,late,l2=1.):
        sc=Scaler(X); Z=[sc(x) for x in X]; arms={}
        for a in range(A):
            idx=[k for k,b in enumerate(acts) if b==a]
            if len(idx)<20: continue
            Za=[Z[k] for k in idx]
            arms[A_NAMES[a]]=dict(p=fit_logistic(Za,[float(met[k]) for k in idx],l2),c=fit_ridge(Za,[cost[k] for k in idx],l2),
                                  l=fit_ridge(Za,[late[k] for k in idx],l2),n=len(idx))
        return QModel(dict(mu=sc.mu,sd=sc.sd,arms=arms))
    def predict(self,x):
        z=[1.]+[(v-m)/s for v,m,s in zip(x,self.mu,self.sd)]; out={}
        for a,m in self.doc['arms'].items():
            dot=lambda w:sum(u*v for u,v in zip(w,z))
            out[A_NAMES.index(a)]=(1/(1+math.exp(-_clip(dot(m['p']),-30,30))),dot(m['c']),max(0.,dot(m['l'])))
        return out
    def choose(self,x,lam,kappa,allowed=None):
        pr=self.predict(x)
        return min((a for a in pr if allowed is None or a in allowed),key=lambda a:pr[a][1]+lam*(1-pr[a][0])+kappa*pr[a][2])

class MlController:
    def __init__(self,qmodel,lam,kappa): self.q=qmodel; self.lam=lam; self.kappa=kappa
    def __call__(self,pol,t,inflight,view,on):
        return self.q.choose(state_features(pol,t,inflight,view,on),self.lam,self.kappa)
