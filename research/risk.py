"""Per-download risk predictor (iteration 3).

Every download opens with the best deployable policy of the v2 study, lp_mpc[s=1.3,d=1.0,probe].
At t_switch = frac * deadline the policy computes a feature vector from what it has observed so
far (Context plus the outcomes of its own requests, never the trace) and picks one of the
insurance arms in ARMS for the rest of the download. Arm 's1.3' continues the opening policy
unchanged, so the switch policy contains the v2 winner as one of its choices.

Because the simulator and the opening policy are deterministic, every arm sees the same
trajectory up to t_switch: the features are identical across arms and the outcome of each arm
is an exact counterfactual. Training data is therefore (features, outcome of every arm), and the
outcome of any selector on a trace equals the outcome of the arm it picks (tested).

Per arm a, two models are fitted on training traces:
  p_a(x) = P(deadline met | x, arm a)   L2-regularised logistic regression (IRLS)
  c_a(x) = E[normalised cost | x, arm a] ridge regression
and one more logistic model
  h(x)   = P(no arm meets the deadline | x)            ("hopeless")
Two selection rules are fitted; the pre-registration fixes which one is deployed:
  lagrange:  arm = argmin_a  c_a(x) + lam * (1 - p_a(x))
  hopeless:  arm = cheap_only if h(x) > tau, else s1.3 (the opening policy continued)
Standard library only. The model is a JSON file; deployable code loads only that file.
"""
import itertools, json, math
from collections import Counter
from .policies import LpMpc

OPENING=dict(safety=1.3,degrade=1.,probe=True)
ARMS=(('s1.0',dict(safety=1.0,degrade=1.)),
      ('s1.15',dict(safety=1.15,degrade=1.)),
      ('s1.3',dict(safety=1.3,degrade=1.)),     # = opening policy continued (v2 best deployable)
      ('s1.6',dict(safety=1.6,degrade=1.)),
      ('s2.2',dict(safety=2.2,degrade=1.)),
      ('s1.3d.3',dict(safety=1.3,degrade=.3)),
      ('s1.3d.1',dict(safety=1.3,degrade=.1)),
      ('s2.2d.1',dict(safety=2.2,degrade=.1)),
      ('all',None),                              # every eligible source, work-conserving
      ('cheap_only','cheap_only'))               # backup only for chunks no eligible cheap source holds
ARM_NAMES=tuple(a for a,_ in ARMS)
FEATURES=('log_size','log_chunk','log_deadline','single_conn','log_cheap_conc','n_cheap','cheap_price_min','cheap_price_mean',
          'cheap_cov','cheap_cov2','done_frac','log_cheap_margin','log_total_margin','log_req_over_cheap','log_req_over_backup',
          'sampled_cheap','fail_rate_cheap','backup_failed','cv_cheap','blocked_cheap','overdue','opening_infeasible','cheap_spread')

def _clip(x,lo=-4.,hi=4.): return max(lo,min(hi,x))
def _log(x): return math.log(max(x,1e-4))

def _margin(work,cap,srcs):
    """Hall's condition slack for the fluid assignment of `work` ({holder set: MiB}) to `srcs`
    with capacities cap[s] MiB: min over source subsets A of cap(A) / (work only A can serve)."""
    srcs=tuple(srcs); need={}
    for p,w in work.items():
        q=frozenset(p)&set(srcs)
        if q and w>0: need[q]=need.get(q,0.)+w
    if not need: return math.inf
    best=math.inf
    for k in range(1,len(srcs)+1):
        for A in itertools.combinations(srcs,k):
            A=frozenset(A); n=sum(w for q,w in need.items() if q<=A)
            if n>0: best=min(best,sum(cap[s] for s in srcs if s in A)/n)
    return best

def features(pol,t,inflight,view,on):
    """Deployable feature vector: only the Context and the policy's own observations."""
    ctx=pol.ctx; x=pol.expensive; cheap=pol.cheap; chunk=ctx.chunk_mib; n=len(ctx.holders)
    T=max(1e-3,ctx.deadline-t)
    work=Counter({p:len(c)*chunk for p,c in pol.missing.items() if c})
    for i in {r.chunk for r in inflight.values()}: work[ctx.holders[i]]+=chunk
    W=sum(work.values()); cap={s:view[s]*T for s in ctx.sources}
    cm=_margin(work,cap,cheap) if cheap else 0.; tm=_margin(work,cap,ctx.sources)
    pc=[ctx.price[s]/max(ctx.price[x],1e-9) for s in cheap] or [1.]
    sampled=[s for s in cheap if pol.samples[s]]
    cvs=[]
    for s in cheap:
        xs=pol.samples[s]
        if len(xs)>=2:
            m=sum(xs)/len(xs); cvs.append(math.sqrt(sum((v-m)**2 for v in xs)/(len(xs)-1))/max(m,1e-6))
    oks=sum(pol.oks[s] for s in cheap); fl=sum(pol.fails[s] for s in cheap)
    est_s=[view[s] for s in sampled]
    overdue=sum(1 for r in inflight.values() if t-r.started>pol.expected(r.source,pol.est,on[r.source]))
    eligible=[s for s in ctx.sources if t>=pol.blocked[s]]
    infeasible=pol.n_missing>0 and pol._plan(t,view,eligible,on) is None
    v=dict(log_size=_log(n*chunk),log_chunk=_log(chunk),log_deadline=_log(ctx.deadline),
           single_conn=float(all(ctx.concurrency[s]==1 for s in ctx.sources)),
           log_cheap_conc=_log(sum(ctx.concurrency[s] for s in cheap) or 1e-4),n_cheap=float(len(cheap)),
           cheap_price_min=min(pc),cheap_price_mean=sum(pc)/len(pc),
           cheap_cov=sum(1 for h in ctx.holders if len(h-{x})>0)/n,cheap_cov2=sum(1 for h in ctx.holders if len(h-{x})>1)/n,
           done_frac=len(pol.done)/n,
           log_cheap_margin=_clip(_log(cm) if cm<math.inf else 4.),log_total_margin=_clip(_log(tm) if tm<math.inf else 4.),
           log_req_over_cheap=_clip(_log(W/T)-_log(sum(view[s] for s in cheap) or 1e-4)) if W>0 else -4.,
           log_req_over_backup=_clip(_log(W/T)-_log(view[x])) if W>0 else -4.,
           sampled_cheap=len(sampled)/max(1,len(cheap)),fail_rate_cheap=fl/(oks+fl+1),backup_failed=float(pol.fails[x]>0),
           cv_cheap=sum(cvs)/len(cvs) if cvs else 0.,blocked_cheap=sum(1 for s in cheap if t<pol.blocked[s])/max(1,len(cheap)),
           overdue=overdue/max(1,len(inflight)),opening_infeasible=float(infeasible),
           cheap_spread=_clip(_log(min(est_s))-_log(max(est_s))) if len(est_s)>=2 else 0.)
    return [v[k] for k in FEATURES]

class RiskSwitch(LpMpc):
    """Opens as lp_mpc[s=1.3,d=1.0,probe]; at frac * deadline switches to ARMS[arm], or to the
    arm chosen by `selector(features)`. A download that finishes before the switch never switches."""
    family='risk_switch'
    def __init__(self,ctx,arm=None,selector=None,frac=.15,giveup=None,**kw):
        super().__init__(ctx,**{**OPENING,**kw}); self.giveup=giveup; self.gave_up=None
        self.arm=arm; self.selector=selector; self.frac=frac
        self.switched=False; self.x=None; self.chosen=None; self.all_sources=False; self.no_backup=False
    def decide(self,t,inflight):
        if not self.switched and t>=self.frac*self.ctx.deadline-1e-12:
            self.switched=True
            on=Counter(r.source for r in inflight.values()); view=self.estimates(t,inflight,on)
            self.x=features(self,t,inflight,view,on)
            a=self.arm if self.selector is None else self.selector(self.x)
            self.chosen=a; p=ARMS[a][1]
            if p is None: self.all_sources=True
            elif p=='cheap_only': self.no_backup=True; self.safety=1.
            else: self.safety=p['safety']; self.degrade=p['degrade']
        if self.giveup and not self.no_backup and self._lost(t,inflight): self.no_backup=True; self.gave_up=t
        if self.no_backup: return self._decide_cheap(t,inflight)
        return super().decide(t,inflight)
    def _lost(self,t,inflight):
        """Deadline judged lost, so insurance has no value: 'deadline' = it has passed;
        'infeasible' = it has passed, or no plan using every eligible source at its current
        estimate (no safety factor) meets it."""
        if t>self.ctx.deadline: return True
        if self.giveup!='infeasible' or t<self.frac*self.ctx.deadline or not self.n_missing: return False
        on=Counter(r.source for r in inflight.values()); view=self.estimates(t,inflight,on)
        el=[s for s in self.ctx.sources if t>=self.blocked[s]]
        sf,dg=self.safety,self.degrade; self.safety=1.; self.degrade=1.
        try: return LpMpc._plan(self,t,view,el,on) is None
        finally: self.safety,self.degrade=sf,dg
    def _decide_cheap(self,t,inflight):
        """Cost-first remainder: cheap sources follow the cost LP (work-conserving among themselves
        when it is infeasible); the backup fetches only chunks no eligible cheap source holds."""
        on=Counter(r.source for r in inflight.values()); view=self.estimates(t,inflight,on); x=self.expensive
        el=[s for s in self.ctx.sources if t>=self.blocked[s] and s!=x]; es=set(el); actions=[]
        alloc=self._plan(t,view,el,on) if self.n_missing and el else {}
        self._dispatch(el,alloc,on,actions)
        if t>=self.blocked[x]:
            while on[x]<self.conc(x):
                best=None
                for p,c in self.missing.items():
                    if c and x in p and not (p&es) and (best is None or min(c)<best[0]): best=(min(c),p)
                if best is None: break
                actions.append((x,self._take(best[1]),self.timeout(x,on[x]))); on[x]+=1
        self._endgame_all(t,inflight,view,on,actions)
        return actions,t+.05
    def _endgame_all(self,t,inflight,view,on,actions):
        if not self.no_backup: return super()._endgame_all(t,inflight,view,on,actions)
        x=self.expensive; c=self.conc
        self.conc=lambda s:0 if s==x else c(s)      # no duplicates on the backup
        try: super()._endgame_all(t,inflight,view,on,actions)
        finally: self.conc=c
    def _plan(self,t,view,eligible,on):
        return None if self.all_sources else super()._plan(t,view,eligible,on)

# --- models (standard library) -------------------------------------------------------------------
def _solve(A,b):
    n=len(b); M=[row[:]+[b[i]] for i,row in enumerate(A)]
    for c in range(n):
        p=max(range(c,n),key=lambda r:abs(M[r][c])); M[c],M[p]=M[p],M[c]
        piv=M[c][c] if abs(M[c][c])>1e-12 else 1e-12
        for r in range(n):
            if r!=c and M[r][c]!=0:
                f=M[r][c]/piv; Mr=M[r]; Mc=M[c]
                for k in range(c,n+1): Mr[k]-=f*Mc[k]
    return [M[i][n]/(M[i][i] if abs(M[i][i])>1e-12 else 1e-12) for i in range(n)]

def _gram(Z,w=None):
    d=len(Z[0]); G=[[0.]*d for _ in range(d)]
    for k,z in enumerate(Z):
        wk=1. if w is None else w[k]
        for i in range(d):
            zi=z[i]*wk
            if zi==0: continue
            Gi=G[i]
            for j in range(i,d): Gi[j]+=zi*z[j]
    for i in range(d):
        for j in range(i): G[i][j]=G[j][i]
    return G

class Scaler:
    def __init__(self,X):
        d=len(X[0]); n=len(X)
        self.mu=[sum(r[j] for r in X)/n for j in range(d)]
        self.sd=[max(1e-6,math.sqrt(sum((r[j]-self.mu[j])**2 for r in X)/n)) for j in range(d)]
    def __call__(self,x): return [1.]+[(v-m)/s for v,m,s in zip(x,self.mu,self.sd)]

def fit_logistic(Z,y,l2=1.,iters=25):
    d=len(Z[0]); w=[0.]*d
    for _ in range(iters):
        p=[1/(1+math.exp(-_clip(sum(a*b for a,b in zip(w,z)),-30,30))) for z in Z]
        g=[sum((p[k]-y[k])*Z[k][j] for k in range(len(Z)))+(l2*w[j] if j else 0.) for j in range(d)]
        H=_gram(Z,[max(q*(1-q),1e-6) for q in p])
        for j in range(1,d): H[j][j]+=l2
        step=_solve(H,g); w=[a-b for a,b in zip(w,step)]
        if max(abs(s) for s in step)<1e-6: break
    return w

def fit_ridge(Z,y,l2=1.):
    d=len(Z[0]); G=_gram(Z)
    for j in range(1,d): G[j][j]+=l2
    return _solve(G,[sum(Z[k][j]*y[k] for k in range(len(Z))) for j in range(d)])

class Model:
    """Per-arm success and cost models plus the selection rule; serialisable to JSON."""
    def __init__(self,doc): self.doc=doc; self.mu=doc['mu']; self.sd=doc['sd']; self.lam=doc.get('lam'); self.tau=doc.get('tau')
    @staticmethod
    def fit(X,met,cost,l2=1.):
        """X: feature rows; met[a][k], cost[a][k]: outcome of arm a on row k."""
        sc=Scaler(X); Z=[sc(x) for x in X]
        arms={ARM_NAMES[a]:dict(p=fit_logistic(Z,[float(v) for v in met[a]],l2),c=fit_ridge(Z,cost[a],l2)) for a in range(len(ARMS))}
        hope=fit_logistic(Z,[float(not any(met[a][k] for a in range(len(ARMS)))) for k in range(len(X))],l2)
        return Model(dict(features=FEATURES,arms_order=ARM_NAMES,mu=sc.mu,sd=sc.sd,l2=l2,arms=arms,hopeless=hope,rule='lagrange',lam=None,tau=None))
    def _z(self,x): return [1.]+[(v-m)/s for v,m,s in zip(x,self.mu,self.sd)]
    def predict(self,x):
        z=self._z(x); out=[]
        for a in ARM_NAMES:
            m=self.doc['arms'][a]; s=sum(u*v for u,v in zip(m['p'],z))
            out.append((1/(1+math.exp(-_clip(s,-30,30))),sum(u*v for u,v in zip(m['c'],z))))
        return out    # [(p_meet, cost)] per arm
    def p_hopeless(self,x):
        return 1/(1+math.exp(-_clip(sum(u*v for u,v in zip(self.doc['hopeless'],self._z(x))),-30,30)))
    def choose(self,x,lam=None,tau=None,rule=None):
        rule=rule or self.doc.get('rule','lagrange')
        if rule=='hopeless':
            tau=self.tau if tau is None else tau
            return ARM_NAMES.index('cheap_only') if self.p_hopeless(x)>tau else ARM_NAMES.index('s1.3')
        lam=self.lam if lam is None else lam
        pr=self.predict(x); return min(range(len(pr)),key=lambda a:pr[a][1]+lam*(1-pr[a][0]))
    def __call__(self,x): return self.choose(x)
    def dumps(self): return json.dumps(self.doc,indent=1)
    @staticmethod
    def load(path):
        from pathlib import Path
        return Model(json.loads(Path(path).read_text(encoding='utf-8')))
