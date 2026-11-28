"""Trace generator v2: scenario families, with whole families and parameter ranges held out.

Every trace is reproducible from (split, family, index, ranges). Families map the Phase D list:
  stable, cdn_sudden_congestion, cdn_gradual_congestion*, cheap_sudden_congestion,
  peer_disconnections, multi_failure*, correlated_congestion, independent_congestion,
  limited_upload, receiver_bottleneck, upstream_bottleneck*, unavailable_cache,
  partial_availability, high_latency, packet_loss, expensive_reliable, cheap_unreliable,
  cheap_reliable, cdn_optimal, impossible_deadline, rapid_flapping*, predictable_congestion*,
  unpredictable_failures, mixed
(* = held out: appears only in the final split). File size, chunk size, deadline slack and
pricing structure are sampled in every family; 'extended' ranges (sizes 1 and 64 MiB, chunks
128 KiB and 1 MiB, slack 0.5-0.8 or 6-10, flat and cdn_commit pricing) appear only in final.
All families run a mild background of outages, noise and an optional receiver bottleneck,
except stable and cheap_reliable. Prices are normalised so the CDN costs 1 per MiB.
"""
import math, random
from .traces import Trace, SLOT, SOURCES, CHEAP

HELDOUT_FAMILIES=('cdn_gradual_congestion','multi_failure','upstream_bottleneck','rapid_flapping','predictable_congestion')
TRAIN_FAMILIES=('stable','cdn_sudden_congestion','cheap_sudden_congestion','peer_disconnections','correlated_congestion',
                'independent_congestion','limited_upload','receiver_bottleneck','unavailable_cache','partial_availability',
                'high_latency','packet_loss','expensive_reliable','cheap_unreliable','cheap_reliable','cdn_optimal',
                'impossible_deadline','unpredictable_failures','mixed')
PEERS=('peer_a','peer_b')
SPLITS_V2={
    'train':[(f,'base',80,'train') for f in TRAIN_FAMILIES],
    'dev':[(f,'base',40,'dev') for f in TRAIN_FAMILIES],
    'final':[(f,'base',40,'final_iid') for f in TRAIN_FAMILIES]
           +[(f,'base',100,'final_heldout_family') for f in HELDOUT_FAMILIES]
           +[(f,'extended',20,'final_extended_range') for f in TRAIN_FAMILIES]}

def split_items(split):
    """[(family, ranges, index, group)] for a split."""
    return [(f,rg,i,g) for f,rg,n,g in SPLITS_V2[split] for i in range(n)]

def _logu(r,a,b): return math.exp(r.uniform(math.log(a),math.log(b)))

def make_trace_v2(split,family,index,ranges='base',span=None):
    """span (seconds, iteration 4 streaming): place time-varying events over [0, span] instead of
    the download deadline, with a horizon of span + 60 s. span=None reproduces v2 exactly."""
    r=random.Random(f'idal-trace-v2|{split}|{family}|{index}|{ranges}')
    ext=ranges=='extended'
    size=r.choice((1,64)) if ext else r.choice((2,4,8,16,32))
    chunk=r.choice((.125,1.)) if ext else r.choice((.25,.5))
    n=max(1,int(round(size/chunk)))
    pricing=r.choice(('flat','cdn_commit')) if ext else r.choice(('tiered','peer_free','edge_cheap'))
    price={'cdn':1.}
    if pricing=='tiered': price.update(edge=r.uniform(.1,.6),peer_a=r.uniform(0,.15),peer_b=r.uniform(0,.15))
    elif pricing=='peer_free': price.update(edge=r.uniform(.1,.6),peer_a=0.,peer_b=0.)
    elif pricing=='edge_cheap': price.update(edge=r.uniform(.02,.15),peer_a=r.uniform(.05,.2),peer_b=r.uniform(.05,.2))
    elif pricing=='flat': price.update(edge=r.uniform(.7,.95),peer_a=r.uniform(.6,.9),peer_b=r.uniform(.6,.9))
    else: price.update(edge=r.uniform(1.1,1.6),peer_a=r.uniform(.2,.6),peer_b=r.uniform(.2,.6))   # CDN commit: edge dearer than CDN
    lat={'cdn':r.uniform(.01,.05),'edge':r.uniform(.003,.03),'peer_a':r.uniform(.01,.15),'peer_b':r.uniform(.01,.15)}
    if family=='high_latency':
        k=r.uniform(3,6); lat={s:min(.6,v*k) for s,v in lat.items()}
    setup={s:lat[s]*r.uniform(1,3) for s in SOURCES}            # TCP/TLS handshake on a new connection
    single=r.random()<.4
    conc={s:(1 if single else r.choices((1,2,4),(.4,.4,.2))[0]) for s in SOURCES}
    base={'cdn':_logu(r,3,15),'edge':_logu(r,1,10),'peer_a':_logu(r,.3,6),'peer_b':_logu(r,.3,6)}
    if family=='limited_upload': base.update(peer_a=_logu(r,.1,.8),peer_b=_logu(r,.1,.8))
    if family=='cheap_reliable': base.update(edge=_logu(r,4,12),peer_a=_logu(r,2,8),peer_b=_logu(r,2,8))
    if family=='cdn_optimal': base.update(cdn=_logu(r,15,40),edge=_logu(r,.5,2),peer_a=_logu(r,.1,1),peer_b=_logu(r,.1,1))
    total=sum(base.values())
    if family=='impossible_deadline': slack=_logu(r,.25,.7)
    elif ext: slack=_logu(r,.5,.8) if r.random()<.5 else _logu(r,6,10)
    else: slack=_logu(r,.8,6.)
    deadline=round((max(lat.values())+max(setup.values())+size/total)*slack,4)
    D=span or deadline
    horizon=span+60. if span else min(max(30.,8*deadline,3*size/base['cdn']+10),120.); H=math.ceil(horizon/SLOT)
    kd=min(H,max(1,math.ceil(deadline/SLOT)))
    # availability
    frac={'edge':1. if r.random()<.3 else r.uniform(.5,1.),'peer_a':r.uniform(.15,1.),'peer_b':r.uniform(.15,1.)}
    if family=='partial_availability': frac={'edge':r.uniform(.2,.6),'peer_a':r.uniform(.05,.4),'peer_b':r.uniform(.05,.4)}
    edge_unreachable=False
    if family=='unavailable_cache':
        if r.random()<.5: frac['edge']=0.
        else: edge_unreachable=True
    holders=tuple(frozenset(['cdn']+[s for s in CHEAP if r.random()<frac[s]]) for _ in range(n))
    # time-varying components
    mult={s:[1.]*H for s in SOURCES}; down={s:[False]*H for s in SOURCES}; resets={s:[] for s in SOURCES}
    def at(t): return min(H,max(0,int(t/SLOT)))
    def scale(s,t0,t1,f):
        for k in range(at(t0),at(t1)): mult[s][k]*=f
    def outage(s,t0,t1):
        for k in range(at(t0),min(H,at(t1)+1)): down[s][k]=True
    def poisson_outages(s,rate,mean,cap=None):
        if rate<=0: return
        t=r.expovariate(rate)
        while t<horizon:
            d=r.expovariate(1/mean); d=min(d,cap) if cap else d
            outage(s,t,t+d); t+=d+r.expovariate(rate)
    def markov(srcs,lam,mean_dur,f):
        state=False
        for k in range(H):
            state=(r.random()>=SLOT/mean_dur) if state else (r.random()<lam*SLOT)
            if state:
                for s in srcs: mult[s][k]*=f
    def depart(s,t):
        for k in range(at(t),H): down[s][k]=True
    def poisson_resets(s,rate):
        if rate<=0: return
        t=r.expovariate(rate)
        while t<horizon: resets[s].append(round(t,6)); t+=r.expovariate(rate)
    background=family not in ('stable','cheap_reliable')
    sigma=r.uniform(0.,.05) if family in ('stable','cheap_reliable') else r.uniform(0.,.35)
    bottleneck=None; groups=()
    if background:
        for s in CHEAP: poisson_outages(s,r.uniform(0.,.1),r.uniform(.1,.6))
        for p in PEERS:
            if r.random()<.1: depart(p,r.uniform(0,1.5*D))
        if r.random()<.3: bottleneck=r.uniform(.5,1.)*total
    def apply(fam):
        nonlocal bottleneck,groups
        t0=r.uniform(.1,.8)*D
        if fam=='cdn_sudden_congestion': scale('cdn',t0,t0+(r.uniform(.5,3.) if r.random()<.5 else horizon),r.uniform(.1,.4))
        elif fam=='cdn_gradual_congestion':
            span=r.uniform(1.,4.); f=r.uniform(.1,.4)
            for k in range(at(t0),H):
                x=min(1.,(k*SLOT-t0)/span); mult['cdn'][k]*=1-(1-f)*x
        elif fam=='cheap_sudden_congestion':
            f=r.uniform(.05,.3); t1=t0+(r.uniform(.5,3.) if r.random()<.5 else horizon)
            for s in CHEAP: scale(s,t0,t1,f)
        elif fam=='peer_disconnections':
            for p in PEERS:
                if r.random()<.7: depart(p,r.uniform(0,1.2*D))
        elif fam=='multi_failure':
            for _ in range(r.choice((1,2))):
                t=r.uniform(.05,.9)*D; d=r.uniform(.3,2.)
                hit=r.sample(CHEAP,r.choice((2,3)))+(['cdn'] if r.random()<.5 else [])
                for s in hit: outage(s,t,t+d)
        elif fam=='correlated_congestion': markov(SOURCES,_logu(r,.1,1.),r.uniform(.3,2.),r.uniform(.1,.5))
        elif fam=='independent_congestion':
            for s in SOURCES: markov((s,),_logu(r,.1,1.),r.uniform(.3,2.),r.uniform(.1,.5))
        elif fam=='receiver_bottleneck': bottleneck=r.uniform(.3,.7)*total
        elif fam=='upstream_bottleneck':
            members=('edge','peer_a','peer_b') if r.random()<.5 else PEERS
            cap=r.uniform(.3,.8)*sum(base[s] for s in members); groups=((members,[cap]*H),)
        elif fam=='unavailable_cache':
            if edge_unreachable: outage('edge',0.,horizon)
        elif fam=='packet_loss':
            for s in SOURCES: poisson_resets(s,r.uniform(.5,3.) if s!='cdn' else r.uniform(0.,.3))
            for s in CHEAP:
                x=0.
                for k in range(H):
                    x=.9*x+.1*r.uniform(0,.6); mult[s][k]*=1-x
        elif fam=='expensive_reliable':
            for s in CHEAP: poisson_outages(s,r.uniform(.2,.6),r.uniform(.2,1.))
        elif fam=='cheap_unreliable':
            for s in CHEAP: poisson_outages(s,r.uniform(.5,1.5),r.uniform(.2,1.5))
            for p in PEERS:
                if r.random()<.4: depart(p,r.uniform(0,D))
        elif fam=='rapid_flapping':
            for s in CHEAP:
                if r.random()<.7:
                    per=r.uniform(.2,1.); duty=r.uniform(.4,.8); ph=r.uniform(0,per)
                    for k in range(H):
                        if ((k*SLOT+ph)%per)>duty*per: down[s][k]=True
        elif fam=='predictable_congestion':
            per=r.uniform(1.,4.); f=r.uniform(.1,.4); ph=r.uniform(0,per)
            for k in range(H):
                if ((k*SLOT+ph)%per)<per/2:
                    for s in CHEAP: mult[s][k]*=f
        elif fam=='unpredictable_failures':
            for s in CHEAP: poisson_outages(s,r.uniform(.3,1.),r.uniform(.1,1.))
            poisson_outages('cdn',r.uniform(.05,.2),r.uniform(.1,.4),cap=.5)
            for s in SOURCES: poisson_resets(s,r.uniform(0.,.5))
    if family=='mixed':
        for fam in r.sample(('cdn_sudden_congestion','cheap_sudden_congestion','independent_congestion','packet_loss',
                             'peer_disconnections','receiver_bottleneck','partial_availability'),r.choice((2,3))):
            apply(fam)
    else: apply(family)
    if family=='expensive_reliable': sigma_cdn=.02
    else: sigma_cdn=sigma
    rho=.95; rate={}
    for s in SOURCES:
        sg=sigma_cdn if s=='cdn' else sigma; innov=sg*math.sqrt(1-rho*rho); x=r.gauss(0.,sg); series=[]
        for k in range(H):
            x=rho*x+innov*r.gauss(0.,1.)
            series.append(0. if down[s][k] else base[s]*math.exp(x)*mult[s][k])
        rate[s]=series
    # The CDN must stay usable: keep its final 5 seconds up.
    for k in range(max(0,H-int(5/SLOT)),H):
        if rate['cdn'][k]==0: rate['cdn'][k]=base['cdn']
    bn=None if bottleneck is None else [bottleneck]*H
    binds=bn is not None and any(sum(rate[s][k] for s in SOURCES)>bn[k]+1e-12 for k in range(kd))
    gbinds=any(any(sum(rate[s][k] for s in m)>c[k]+1e-12 for k in range(kd)) for m,c in groups)
    features=dict(family=family,ranges=ranges,pricing=pricing,size_mib=size,chunk_mib=chunk,n_chunks=n,slack=round(slack,4),deadline=deadline,
        edge_price=round(price['edge'],4),peer_price=round((price['peer_a']+price['peer_b'])/2,4),
        cheap_capacity_share=round((total-base['cdn'])/total,4),
        cheap_coverage=round(sum(1 for h in holders if len(h)>1)/n,4),
        peer_coverage=round(sum(1 for h in holders if 'peer_a' in h or 'peer_b' in h)/n,4),
        bottleneck_ratio='' if bottleneck is None else round(bottleneck/total,4),bottleneck_binds=binds,upstream_group=bool(groups),
        congestion_frac=round(sum(1 for s in CHEAP for k in range(kd) if 0<mult[s][k]<.7)/(len(CHEAP)*kd),4),
        cheap_outage_frac=round(sum(1 for s in CHEAP for k in range(kd) if rate[s][k]==0)/(len(CHEAP)*kd),4),
        resets_before_deadline=sum(1 for s in SOURCES for t in resets[s] if t<deadline),
        noise_sigma=round(sigma,4),single_connection=single,mean_latency=round(sum(lat.values())/4,4),
        exact_class=single and not binds and not gbinds)
    seed=f'{split}|{family}|{ranges}|{index}'
    return Trace(seed,size,n,deadline,SLOT,SOURCES,price,lat,conc,rate,bn,holders,features,
                 chunk_mib=chunk,setup=setup,resets=resets,groups=groups,family=family)
