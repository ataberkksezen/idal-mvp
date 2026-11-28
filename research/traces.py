"""Reproducible randomized network traces for the IDAL simulator.

A trace is fully determined by its integer seed. It fixes, for one download:
file size, source prices, latencies, per-source connection limits, which chunks each
source holds, per-slot source goodput (0 = down), an optional shared bottleneck, and
the delivery deadline. Only the simulator and the oracle may read the time-varying parts;
deployable policies receive `context(trace)`, which holds static, advertised metadata only.
"""
import math, random
from dataclasses import dataclass

SLOT=0.05            # seconds; goodput is piecewise constant per slot
CHUNK_MIB=0.25
SOURCES=('cdn','edge','peer_a','peer_b')   # cdn is the most expensive source and holds every chunk
CHEAP=SOURCES[1:]
# Disjoint seed ranges. 'final' must not be run until the pre-registered analysis is frozen.
SPLITS={'train':(0,1000),'dev':(100_000,500),'final':(200_000,1000)}

def split_seeds(name):
    base,n=SPLITS[name]; return list(range(base,base+n))

@dataclass
class Trace:
    seed:int
    size_mib:int
    n_chunks:int
    deadline:float
    slot:float
    sources:tuple
    price:dict
    latency:dict
    concurrency:dict
    rate:dict          # source -> list of MiB/s per slot; 0 means the source is down
    bottleneck:list    # shared last-mile cap in MiB/s per slot, or None
    holders:tuple      # holders[i] = frozenset of sources that hold chunk i
    features:dict
    # v2 fields (defaults reproduce v1 behaviour exactly)
    chunk_mib:float=CHUNK_MIB
    setup:dict=None    # extra seconds for a request on a cold (new) connection, per source
    resets:dict=None   # source -> sorted times at which loss bursts reset its connections
    groups:tuple=()    # ((members, caps per slot), ...): shared upstream links, disjoint
    family:str='v1'
    # iteration 5 (defaults reproduce earlier behaviour exactly)
    need:int=None            # erasure coding: done when any `need` of the n_chunks coded chunks arrive
    req_overhead_mib:float=0. # request/response header bytes per request, priced like payload
    @property
    def n_slots(self): return len(self.rate['cdn']) if 'cdn' in self.rate else len(next(iter(self.rate.values())))
    @property
    def horizon(self): return self.n_slots*self.slot
    def slot_of(self,t): return min(max(int(t/self.slot+1e-9),0),self.n_slots-1)

def _logu(r,a,b): return math.exp(r.uniform(math.log(a),math.log(b)))

def make_trace(seed):
    r=random.Random(f'idal-trace-v1-{seed}')
    size=r.choice((2,4,8,16,32)); n=int(round(size/CHUNK_MIB))
    price={'cdn':1.,'edge':r.uniform(.1,.6),'peer_a':r.uniform(0.,.15),'peer_b':r.uniform(0.,.15)}
    latency={'cdn':r.uniform(.01,.05),'edge':r.uniform(.003,.03),'peer_a':r.uniform(.01,.15),'peer_b':r.uniform(.01,.15)}
    single=r.random()<.4
    concurrency={s:(1 if single else r.choices((1,2,4),(.4,.4,.2))[0]) for s in SOURCES}
    base={'cdn':_logu(r,3,15),'edge':_logu(r,1,10),'peer_a':_logu(r,.3,6),'peer_b':_logu(r,.3,6)}
    total=sum(base.values())
    slack=_logu(r,.8,6.)
    deadline=round((max(latency.values())+size/total)*slack,4)
    horizon=min(max(30.,8*deadline),120.); H=math.ceil(horizon/SLOT)
    # Partial content availability.
    frac={'cdn':1.,'edge':1. if r.random()<.3 else r.uniform(.5,1.),'peer_a':r.uniform(.15,1.),'peer_b':r.uniform(.15,1.)}
    holders=tuple(frozenset(s for s in SOURCES if s=='cdn' or r.random()<frac[s]) for _ in range(n))
    # Correlated congestion: one on/off Markov process hits all cheap sources together,
    # and optionally the CDN and the shared bottleneck.
    congested_traces=r.random()<.6
    lam=_logu(r,.05,1.); mean_dur=r.uniform(.2,2.); phi=r.uniform(.1,.6)
    hit_cdn=r.random()<.3; phi_cdn=r.uniform(.5,.9); hit_bn=r.random()<.5; phi_bn=r.uniform(.4,.8)
    cong=[False]*H; state=False
    for k in range(H):
        if congested_traces:
            state=(r.random()>=SLOT/mean_dur) if state else (r.random()<lam*SLOT)
        cong[k]=state
    # Per-source AR(1) noise on log goodput.
    sigma=r.uniform(0.,.35); rho=.95; innov=sigma*math.sqrt(1-rho*rho)
    # Unpredictable failures: Poisson outages, plus permanent peer departure.
    out_rate={'cdn':r.uniform(0.,.03),'edge':r.uniform(0.,.15),'peer_a':r.uniform(0.,.4),'peer_b':r.uniform(0.,.4)}
    out_mean=r.uniform(.1,1.)
    rate={}; departed=0
    for s in SOURCES:
        down=[False]*H
        if out_rate[s]>0:
            t=r.expovariate(out_rate[s])
            while t<horizon:
                d=r.expovariate(1/out_mean)
                if s=='cdn': d=min(d,.5)
                for k in range(int(t/SLOT),min(H,int((t+d)/SLOT)+1)): down[k]=True
                t+=d+r.expovariate(out_rate[s])
        if s.startswith('peer') and r.random()<.2:
            departed+=1
            for k in range(int(r.uniform(0.,1.5*deadline)/SLOT),H): down[k]=True
        x=r.gauss(0.,sigma); series=[]
        for k in range(H):
            x=rho*x+innov*r.gauss(0.,1.)
            if down[k]: series.append(0.); continue
            f=math.exp(x)
            if cong[k]: f*=phi if s!='cdn' else (phi_cdn if hit_cdn else 1.)
            series.append(base[s]*f)
        rate[s]=series
    bn_ratio=None; bottleneck=None
    if r.random()<.5:
        bn_ratio=r.uniform(.35,1.); c0=bn_ratio*total
        bottleneck=[c0*(phi_bn if cong[k] and hit_bn else 1.) for k in range(H)]
    kd=min(H,max(1,math.ceil(deadline/SLOT)))
    binds=bottleneck is not None and any(sum(rate[s][k] for s in SOURCES)>bottleneck[k]+1e-12 for k in range(kd))
    features=dict(
        size_mib=size,slack=round(slack,4),deadline=deadline,
        edge_price=round(price['edge'],4),peer_price=round((price['peer_a']+price['peer_b'])/2,4),
        cheap_capacity_share=round((total-base['cdn'])/total,4),
        cheap_coverage=round(sum(1 for h in holders if len(h)>1)/n,4),
        peer_coverage=round(sum(1 for h in holders if 'peer_a' in h or 'peer_b' in h)/n,4),
        bottleneck_ratio='' if bn_ratio is None else round(bn_ratio,4),bottleneck_binds=binds,
        congestion_frac=round(sum(cong[:kd])/kd,4),congestion_depth=round(1-phi,4) if congested_traces else 0.,
        cheap_outage_frac=round(sum(1 for s in CHEAP for k in range(kd) if rate[s][k]==0)/(len(CHEAP)*kd),4),
        peers_departed=departed,noise_sigma=round(sigma,4),single_connection=single,
        exact_class=single and not binds)
    return Trace(seed,size,n,deadline,SLOT,SOURCES,price,latency,concurrency,rate,bottleneck,holders,features)
