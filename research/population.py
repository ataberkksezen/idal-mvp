"""Iteration 5: source-population streaming simulator.

A *workload* is one region over a 90-minute window:
  - 3 ISPs; viewers arrive (Poisson) and watch videos from a Zipf-popular catalog of 10/30/60
    minute titles, with a pre-drawn watch plan (start offset, seeks, abandonment) that does
    not depend on the delivery method, so every method delivers the same content positions;
  - access links: low-bandwidth DSL, mobile (real 4G/5G throughput series), or broadband,
    with ISP-wide congestion periods (severe-congestion scenarios have deep ones);
  - a pool of 3 CDNs with list-price-based prices (premium / mid / budget), per-ISP quality
    and congestion events; an optional pull-through edge cache per ISP with finite capacity,
    a replacement policy, cache-fill cost and storage cost;
  - peers = other viewers of the same title who are online, authorized and still hold the
    segment (retention window), with upload capacity shared among their concurrent
    downloaders, churn (departure kills in-flight transfers), same- vs cross-ISP latency,
    a shared per-ISP peer-upload bottleneck, connection-setup (ICE/DTLS) cost, tracker
    discovery latency and signalling overhead.
Every segment request is simulated chunk-by-chunk with research/sim.py (keep-alive pools,
timeouts, losses), so the acquisition engines are the same code as in iterations 1-4.
Viewer requests are processed in global time order; shared state (caches, peer holdings,
peer load) is read at request time.
All prices are USD per GiB (see PRICE_SOURCES); the simulator converts to USD per MiB.
"""
import bisect, dataclasses, heapq, math, random
from collections import Counter, OrderedDict, defaultdict
from .traces import Trace
from .sim import simulate
from .policies import Context, make_policy, HybridAware, CheapDeadline, LpMpc, GiveUp
from .delivery import FixedSource, P2PHybrid, CodedLpMpc, ReceiverAwareLpMpc, EdgeFirst
from . import abr as ABR

MBIT=8.388608                      # Mbit/s per MiB/s
SEG=6.                             # segment duration (s), HLS default
SLOT=.05
LADDERS={'mobile':(.2,.4,.8,1.5,3.),'hd':(.4,.8,1.5,3.,6.),'uhd':(1.5,3.,6.,12.,20.)}   # Mbit/s
PRICE_SOURCES={
 'cdn_premium':'Amazon CloudFront pay-as-you-go, NA/EU tiers: $0.085 (to 10 TB) ... $0.020/GB (>5 PB), retrieved 2026-11-28',
 'cdn_budget':'bunny.net standard $0.01/GB NA/EU; volume network $0.005 -> $0.002/GB, retrieved 2026-11-28',
 'cdn_mid':'assumption: between the two (no public list price used)',
 'p2p_fee':'SwarmCloud P2P SaaS $0.09-0.41 per TB of P2P traffic, retrieved 2026-11-28',
 'storage':'Cloudflare R2 standard $0.015/GB-month (egress free), retrieved 2026-11-28',
 'origin_egress':'scenarios: 0 (R2-like zero egress), 0.02 (committed), 0.09 (cloud internet egress list, assumption)',
 'edge_serve':'assumption: $0.001-0.006/GB amortised own edge hardware, colocation and transit',
}
TIERS=[dict(cdn=.085,cdn_c=.03,cdn_b=.010),dict(cdn=.060,cdn_c=.02,cdn_b=.005),dict(cdn=.040,cdn_c=.015,cdn_b=.004),dict(cdn=.020,cdn_c=.01,cdn_b=.002)]

# ---------------------------------------------------------------------------------------------------
def _logu(r,a,b): return math.exp(r.uniform(math.log(a),math.log(b)))

def _series(r,n,base,sigma=.15,events=0.,depth=(.2,.6),mean_len=60.,outage=0.,out_len=3.):
    """1 s resolution: lognormal AR(1) noise, multiplicative congestion events, outages."""
    rho=.97; x=r.gauss(0,sigma); out=[]; ev_until=-1; f=1.; down_until=-1
    for k in range(n):
        x=rho*x+sigma*math.sqrt(1-rho*rho)*r.gauss(0,1)
        if k>ev_until and r.random()<events: ev_until=k+r.expovariate(1/mean_len); f=r.uniform(*depth)
        if k>ev_until: f=1.
        if k>down_until and r.random()<outage: down_until=k+r.expovariate(1/out_len)
        out.append(0. if k<=down_until else base*math.exp(x)*f)
    return out

@dataclasses.dataclass
class Viewer:
    id:int; arrival:float; isp:int; access:str; link:list; video:int; plan:list; online_until:float
    authorized:bool; upload:float; cell:list=None
    # filled during simulation
    have:dict=dataclasses.field(default_factory=dict)     # (seg) -> (time obtained, rung)

def make_workload(split,index,scenario=None):
    r=random.Random(f'idal-pop-v5|{split}|{index}')
    from .real_traces import pool
    sc=scenario or r.choice(('broadband','mixed','mobile','low_bandwidth','severe_congestion','sparse_peers','popular_event','live_event'))
    W=7200; tier=r.randrange(4); price=dict(TIERS[tier])
    origin=r.choice((0.,.02,.09)); edge_cost=r.uniform(.001,.006); p2p_fee=r.uniform(.00009,.0004)/1. ; edge_on=r.random()<.7
    cache_gb=r.choice((50,200,1000)); ladder=r.choice(('mobile','hd','hd','uhd')) if sc!='low_bandwidth' else 'mobile'
    buffer_cap=r.choice((10.,30.,60.)); auth=r.uniform(.5,1.) if sc!='sparse_peers' else r.uniform(.1,.4)
    n_titles=r.choice((3,5)) if sc=='popular_event' else (1 if sc=='live_event' else r.choice((50,200))); zipf=r.uniform(.6,1.1)
    titles=[dict(id=i,dur=(W-600. if sc=='live_event' else r.choice((600.,1800.,3600.))),w=1/(i+1)**zipf) for i in range(n_titles)]
    live=sc=='live_event'
    rate_view=r.uniform(.6,1.4)*(1/60.)*{'sparse_peers':.3,'popular_event':4.,'live_event':4.}.get(sc,1.)      # arrivals per second (~36/hour; ~150/hour for events)
    cong={'severe_congestion':(.004,(.05,.3)),'mobile':(.002,(.2,.6))}.get(sc,(.001,(.3,.7)))
    isp_f=[_series(r,W,1.,.05,cong[0],cong[1],120.) for _ in range(3)]
    cdns={}
    for c in ('cdn','cdn_c','cdn_b'):
        q=[r.uniform(.5,1.5) for _ in range(3)]
        cdns[c]=dict(price=price[c],lat=[r.uniform(.01,.06)*(1. if c=='cdn' else r.uniform(1.,2.)) for _ in range(3)],
                     rate=[_series(r,W,_logu(r,15,80)*q[i],.2,.0005,(.1,.5),30.,.00005 if c=='cdn' else .0002,5.) for i in range(3)])
    real=[d for d in pool({'train':'train','dev':'dev','final':'final'}.get(split.replace('v5',''),'train'))]
    viewers=[]; t=r.expovariate(rate_view); vid=0
    max_v=120 if sc in ('popular_event','live_event') else 60
    while t<W-600 and vid<max_v:
        isp=r.randrange(3)
        acc=r.choices(('low','mobile','broadband'),{'broadband':(.1,.2,.7),'mixed':(.25,.35,.4),'mobile':(.1,.8,.1),
              'low_bandwidth':(.8,.15,.05),'severe_congestion':(.2,.3,.5),'sparse_peers':(.2,.3,.5),'popular_event':(.15,.35,.5),'live_event':(.15,.35,.5)}[sc])[0]
        if acc=='low': link=_series(r,W,_logu(r,.15,.6),.1,.002,(.4,.8))
        elif acc=='broadband': link=_series(r,W,_logu(r,3,25),.1,.001,(.3,.7))
        else:
            d=r.choice(real); xs=d['series']; st=r.randrange(len(xs)); link=[max(xs[(st+k)%len(xs)],0.) for k in range(W)]
        link=[a*b for a,b in zip(link,isp_f[isp])]
        ti=r.choices(range(n_titles),[x['w'] for x in titles])[0]; nseg=int(titles[ti]['dur']/SEG)
        start=max(0,int(t/SEG)-3) if live else (0 if r.random()<.8 else r.randrange(nseg))
        watch=min(nseg-start,max(5,int(r.expovariate(1/(.45*nseg)))))
        plan=[]; k=start
        while len(plan)<watch and k<nseg:
            plan.append(k); k+=1
            if not live and r.random()<1/150 and k<nseg-5: k=r.choice((max(0,k-r.randrange(5,30)),min(nseg-1,k+r.randrange(5,60))))   # seek
        linger=r.expovariate(1/600.)
        up=_logu(r,.05,1.5) if acc!='low' else _logu(r,.02,.1)
        cell=None
        if acc=='broadband' and r.random()<.3 and real:
            d=r.choice(real); xs=d['series']; st=r.randrange(len(xs)); cell=[max(xs[(st+k)%len(xs)],0.) for k in range(W)]
        viewers.append(Viewer(vid,t,isp,acc,link,ti,plan,0.,r.random()<auth,up,cell))
        viewers[-1].linger=linger; vid+=1; t+=r.expovariate(rate_view)
    return dict(live=live,split=split,index=index,scenario=sc,tier=tier,price=price,origin=origin,edge_cost=edge_cost,p2p_fee=p2p_fee,edge_on=edge_on,
                cache_mib=cache_gb*1024.,ladder=LADDERS[ladder],ladder_name=ladder,buffer_cap=buffer_cap,titles=titles,cdns=cdns,
                isp_f=isp_f,isp_peer_cap=[_logu(r,5,40) for _ in range(3)],viewers=viewers,W=W,
                disc=r.uniform(.3,2.),peer_setup=r.uniform(.3,1.2),seed=f'{split}|{index}')

# --- caches -----------------------------------------------------------------------------------------
class Cache:
    """Edge cache of whole segments (key = (title, seg, rung)), capacity in MiB.
    lru: least recently used; lfu: least frequently used (with insertion-time tie break);
    gdsf: GreedyDual-Size-Frequency with cost = fill price x size (cost-aware)."""
    def __init__(self,policy,cap,fill_price):
        self.policy=policy; self.cap=cap; self.used=0.; self.items=OrderedDict(); self.freq=Counter(); self.L=0.; self.pri={}
        self.fill_price=fill_price; self.prefetched=set(); self.stats=Counter()
    def has(self,k): return k in self.items
    def touch(self,k):
        self.freq[k]+=1
        if self.policy=='lru': self.items.move_to_end(k)
        if self.policy=='gdsf': self.pri[k]=self.L+self.freq[k]*(self.fill_price+1e-6)
        if k in self.prefetched: self.prefetched.discard(k); self.stats['prefetch_used']+=1
    def admit(self,k,size,prefetch=False):
        if k in self.items or size>self.cap: return
        while self.used+size>self.cap and self.items:
            if self.policy=='lru': v,sz=self.items.popitem(last=False)
            elif self.policy=='lfu':
                v=min(self.items,key=lambda x:self.freq[x]); sz=self.items.pop(v)
            else:
                v=min(self.items,key=lambda x:self.pri.get(x,0.)); sz=self.items.pop(v); self.L=self.pri.get(v,0.); self.pri.pop(v,None)
            self.used-=sz
            if v in self.prefetched: self.prefetched.discard(v); self.stats['prefetch_unused_mib']+=sz
        self.items[k]=size; self.used+=size; self.freq[k]+=0
        if self.policy=='gdsf': self.pri[k]=self.L+max(1,self.freq[k])*(self.fill_price+1e-6)
        if prefetch: self.prefetched.add(k)

# --- one method over one workload ----------------------------------------------------------------------
@dataclasses.dataclass(frozen=True)
class Method:
    name:str
    delivery:str                 # cdn_single | multicdn_perf | multicdn_cost | hybrid_aware | p2p_hybrid | cheap_deadline | lp_mpc
    abr:str='bba'                # bba | throughput | bola | mpc | fixed
    peers:bool=True; edge:bool=True
    selection:str='proximity'    # random | proximity | capacity
    cache:str='lru'              # lru | lfu | gdsf
    prefetch:int=0               # segments pushed into the edge after a fetch of a popular title
    chunk:str='fixed'            # fixed (256 KiB) | adaptive
    cache_price:bool=False       # edge priced at serve cost + origin fill on a known miss (cache-aware acquisition)
    coding:bool=False
    multi_if:bool=False
    giveup:bool=False
    fixed_rung:int=None
    transfer:str='conservative'  # aware (v0.2: 4x timeouts, endgame duplicates) | conservative (16x timeouts, duplicates only to rescue late peer transfers)
    receiver_aware:bool=False    # ReceiverAwareLpMpc (access-link-aware planning, derated peers)
    cdn_set:str='all'            # all | cheapest (only the cheapest CDN is offered to the engine)

K_PEERS=6; RETAIN=300.; CHUNK=.25; REQ_OVH=600/2**20; PEER_PRIOR=.5   # new peers start at 0.5 MiB/s for every method

def _price_mib(usd_gb): return usd_gb/1024.

def run(W,m):
    """Simulate every viewer of workload W under method m. Returns per-viewer rows and workload totals."""
    rng=random.Random(f"{W['seed']}|{m.name}")     # only for random peer selection (method-specific by design)
    L=W['ladder']; Lm=[x/MBIT for x in L]; cap=W['buffer_cap']; target=min(cap/2,15.)
    caches=[Cache(m.cache,W['cache_mib'],W['origin']) for _ in range(3)] if (W['edge_on'] and m.edge) else None
    peer_load=defaultdict(list)                   # viewer id -> times it served a segment
    V=W['viewers']; byid={v.id:v for v in V}
    for v in V: v.have={}; v.online_until=math.inf
    st={v.id:dict(k=0,t=v.arrival,buf=0.,playing=False,startup=None,stall=0.,stalls=0,q=[],samples=[],prev=None,warm={},
                  bytes=Counter(),cost=0.,dms=0.,sw=0.,last=None,abr=ABR.make(m.abr,m.fixed_rung),played=0.,local=0,done=False) for v in V}
    tot=Counter(); heap=[(v.arrival,v.id) for v in V]; heapq.heapify(heap)
    while heap:
        t,vid=heapq.heappop(heap); v=byid[vid]; s=st[vid]
        if s['k']>=len(v.plan): continue
        seg=v.plan[s['k']]
        if s['playing'] and s['buf']>cap-SEG:                  # buffer full: wait
            w=s['buf']-(cap-SEG); s['buf']-=w; heapq.heappush(heap,(t+w,vid)); s['t']=t+w; continue
        pub=(seg+1)*SEG if W['live'] else 0.
        if t<pub:                                                # live: wait for publication
            if s['playing']:
                gap=pub-t
                if gap>s['buf']: s['stalls']+=1; s['stall']+=gap-s['buf']
                s['buf']=max(0.,s['buf']-gap)
            heapq.heappush(heap,(pub,vid)); continue
        if seg in v.have:                                        # local reuse (seek back)
            s['local']+=1; s['k']+=1; s['buf']+=SEG if s['playing'] else 0.; s['played']+=SEG; heapq.heappush(heap,(t,vid)); continue
        abrst=dict(buffer=s['buf'] if s['playing'] else 0.,ladder=Lm,seg=SEG,last=s['last'],samples=s['samples'],buffer_cap=cap)
        rung=s['abr'].choose(abrst)
        size=Lm[rung]*SEG; dl=max(.25,min(s['buf'],SEG+.5*(s['buf']-target))) if s['playing'] else 2.
        tr,meta=_segment_trace(W,m,v,seg,rung,size,t,dl,caches,peer_load,byid,rng,s)
        ctx=Context(tr.sources,dict(tr.price),dict(tr.concurrency),tr.holders,tr.chunk_mib,tr.deadline)
        meta['agg']=max(s['samples'][-5:]) if s['samples'] else None
        pol=_policy(m,ctx,tr,meta,s['prev'])
        r=simulate(tr,pol,warm_init=s['warm'])
        s['warm']=r['warm']; s['prev']=pol; s['dms']+=r['decide_ms']+(2.*size if m.coding else 0.)
        dur=r['seconds'] if r['completed'] else tr.horizon
        # traffic and cost accounting by source class
        for src,ps in r['per_source'].items():
            cls=meta['cls'][src]; mib=ps['sent_mib']+ps['requests']*REQ_OVH
            s['bytes'][cls]+=mib; s['cost']+=mib*meta['usd_mib'][src]
            if src.endswith('@cell'): s['bytes']['cellular']+=mib
            if cls=='peer' and ps['useful_mib']>0: peer_load[int(src[1:].split('@')[0])].append(t)
        if caches is not None and r['per_source'].get('edge',{}).get('requests',0)+r['per_source'].get('edge@cell',{}).get('requests',0)>0:
            c=caches[v.isp]; key=(v.video,seg,rung)
            if c.has(key): c.touch(key); tot['edge_hits']+=1
            else:
                tot['edge_misses']+=1; tot['fill_mib']+=size; s['cost']+=size*_price_mib(W['origin']); c.admit(key,size); c.touch(key)
            if m.prefetch and W['titles'][v.video]['w']>=.05:          # push the next segments of popular titles
                for j in range(1,m.prefetch+1):
                    k2=(v.video,seg+j,rung)
                    if not c.has(k2) and seg+j<int(W['titles'][v.video]['dur']/SEG):
                        c.admit(k2,size,prefetch=True); tot['prefetch_mib']+=size; s['cost']+=size*_price_mib(W['origin'])
        s['cost']+=meta['signal_mib']*_price_mib(W['price']['cdn_b'])
        s['bytes']['signal']+=meta['signal_mib']
        # player
        sample=size/max(dur,1e-3); s['samples']=(s['samples']+[sample])[-20:]   # measured segment throughput (all methods)
        if s['last'] is not None: s['sw']+=abs(L[rung]-L[s['last']])
        s['last']=rung; s['q'].append(L[rung])
        if not s['playing']:
            s['startup']=t+dur-v.arrival; s['playing']=True; s['buf']=SEG
        else:
            if dur>s['buf']: s['stalls']+=1; s['stall']+=dur-s['buf']; s['buf']=0.
            else: s['buf']-=dur
            s['buf']+=SEG
        s['played']+=SEG; v.have[seg]=(t+dur,rung); s['k']+=1
        if s['k']>=len(v.plan):
            v.online_until=t+dur+s['buf']+v.linger; s['done']=True
        else: heapq.heappush(heap,(t+dur,vid))
    rows=[]
    for v in V:
        s=st[v.id]
        if not s['q']: continue
        watch=s['played']; mu=L[-1]
        qoe=(sum(s['q'])-mu*s['stall']-s['sw']-mu*(s['startup'] or 0.))/max(1,len(s['q']))
        rows.append(dict(viewer=v.id,access=v.access,isp=v.isp,title_min=W['titles'][v.video]['dur']/60,segments=len(s['q']),local=s['local'],
                         startup=s['startup'],stall_s=s['stall'],stalls=s['stalls'],rebuffer_ratio=s['stall']/max(watch,1e-9),
                         mean_mbit=sum(s['q'])/len(s['q']),switches=s['sw'],qoe=qoe,cost_usd=s['cost'],decide_ms=s['dms'],
                         **{f'mib_{k}':round(x,4) for k,x in s['bytes'].items() if not k.startswith('_')},played_mib=sum(q/MBIT*SEG for q in s['q'])))
    hours=W['W']/3600.
    if caches is not None:
        tot['storage_usd']=sum(c.cap for c in caches)/1024*.015*hours/720
        tot['prefetch_unused_mib']=sum(c.stats['prefetch_unused_mib'] for c in caches)+sum(c.items[k] for c in caches for k in c.prefetched)
        tot['prefetch_used']=sum(c.stats['prefetch_used'] for c in caches)
    return rows,dict(tot)

def _segment_trace(W,m,v,seg,rung,size,t,deadline,caches,peer_load,byid,rng,s):
    H=max(30.,4*deadline); n_slot=int(H/SLOT); k0=int(t)
    def win(series,scale=1.):
        out=[]
        for j in range(n_slot):
            k=min(len(series)-1,k0+int(j*SLOT)); out.append(series[k]*scale)
        return out
    srcs=[]; rate={}; lat={}; conc={}; price={}; cls={}; usd={}; setup={}; decide_usd={}
    cdn_items=list(W['cdns'].items())
    if m.cdn_set=='cheapest': cdn_items=[min(cdn_items,key=lambda kv:kv[1]['price'])]
    for c,d in cdn_items:
        srcs.append(c); rate[c]=win(d['rate'][v.isp]); lat[c]=d['lat'][v.isp]; conc[c]=2; setup[c]=2*lat[c]
        usd[c]=_price_mib(d['price']); cls[c]={'cdn':'cdn_premium','cdn_c':'cdn_mid','cdn_b':'cdn_budget'}[c]
    if caches is not None:
        hit=caches[v.isp].has((v.video,seg,rung))
        srcs.append('edge'); rate['edge']=[60.*W['isp_f'][v.isp][min(len(W['isp_f'][v.isp])-1,k0+int(j*SLOT))] for j in range(n_slot)]
        lat['edge']=.004 if hit else .004+.08+size/40.; conc['edge']=2; setup['edge']=.008; usd['edge']=_price_mib(W['edge_cost']); cls['edge']='edge'
        decide_usd['edge']=_price_mib(W['edge_cost']+(0. if hit else W['origin'])) if m.cache_price else usd['edge']
    peers=[]
    if m.peers and t>=v.arrival+W['disc']:
        cands=[u for u in byid.values() if u.id!=v.id and u.video==v.video and u.authorized and u.arrival<=t<u.online_until
               and seg in u.have and u.have[seg][1]==rung and u.have[seg][0]<=t and t-u.have[seg][0]<=RETAIN]
        if m.selection=='random': rng.shuffle(cands)
        elif m.selection=='proximity': cands.sort(key=lambda u:(u.isp!=v.isp,u.id))
        else: cands.sort(key=lambda u:(-(u.upload/(1+sum(1 for x in peer_load[u.id] if t-x<10))),u.id))
        peers=cands[:K_PEERS]
    for u in peers:
        name=f'p{u.id}'; srcs.append(name); load=1+sum(1 for x in peer_load[u.id] if t-x<10)
        same=u.isp==v.isp; up=u.upload/load*(1. if same else .6)
        end=int((u.online_until-t)/SLOT) if u.online_until<math.inf else n_slot
        rate[name]=[up if j<end else 0. for j in range(n_slot)]; lat[name]=rng.uniform(.015,.04) if same else rng.uniform(.05,.15)
        conc[name]=1; setup[name]=W['peer_setup']; usd[name]=_price_mib(W['p2p_fee']); cls[name]='peer'
    n=max(1,math.ceil(size/(_chunk_size(m,s,size))-1e-9)); ch=size/n
    holders=tuple(frozenset(srcs) for _ in range(n))
    need=None
    if m.coding:
        k=n; n=int(math.ceil(k*1.25)); holders=tuple(frozenset(srcs) for _ in range(n)); need=k
    groups=[]
    same_isp=tuple(x for x in srcs if x.startswith('p') and byid[int(x[1:])].isp==v.isp)
    if same_isp: groups.append((same_isp,[W['isp_peer_cap'][v.isp]*W['isp_f'][v.isp][min(len(W['isp_f'][v.isp])-1,k0+int(j*SLOT))] for j in range(n_slot)]))
    bn=win(v.link)
    if m.multi_if and v.cell is not None:
        # every source reachable over both interfaces: virtual sources 'x@cell' share the cellular link
        base=list(srcs)
        for x in base:
            y=x+'@cell'; srcs.append(y); rate[y]=list(rate[x]); lat[y]=lat[x]+.03; conc[y]=conc[x]; setup[y]=setup[x]+.05; usd[y]=usd[x]; cls[y]=cls[x]
        holders=tuple(frozenset(h|{x+'@cell' for x in h}) for h in holders)
        groups=[(tuple(base),bn),(tuple(x+'@cell' for x in base),win(v.cell))]+groups
        bn=None
        groups=_disjoint(groups)
    tr=Trace(f"{W['seed']}|{v.id}|{seg}",size,n,deadline,SLOT,tuple(srcs),{x:decide_usd.get(x.split('@')[0],usd[x]) for x in srcs},lat,conc,rate,bn,holders,{},
             chunk_mib=ch,setup=setup,resets={},groups=tuple(groups),family='pop',need=need,req_overhead_mib=REQ_OVH)
    signal=(len(peers)*30/1024+SEG/10*1/1024) if peers else 0.
    return tr,dict(cls=cls,usd_mib=usd,signal_mib=signal,need=need)

def _disjoint(groups):
    """sim.py applies groups independently; keep the interface groups and drop peer groups that
    would overlap them (the per-interface caps dominate)."""
    seen=set(); out=[]
    for mem,caps in groups:
        if seen & set(mem): continue
        out.append((mem,caps)); seen|=set(mem)
    return out

def _chunk_size(m,s,size):
    if m.chunk=='fixed': return CHUNK
    # adaptive: aim each request at ~0.3 s at the recently measured segment throughput
    rate=(s['samples'][-1] if s['samples'] else 1.)
    c=max(1/16,min(1.,rate*.3)); p=2**round(math.log2(c))
    return min(size,p)

def _policy(m,ctx,tr,meta,prev):
    cdns=[x for x in ctx.sources if x in ('cdn','cdn_c','cdn_b')]
    cheapest=min(cdns,key=lambda x:ctx.price[x])
    def est_of(x):
        if prev is None: return None
        inner=getattr(prev,'inner',prev); return inner.est.get(x)
    d=m.delivery
    if d=='cdn_single': p=FixedSource(ctx,cheapest)
    elif d in ('multicdn_perf','multicdn_cost'):
        ests={x:est_of(x) for x in cdns}
        known={x:e for x,e in ests.items() if e is not None}
        if d=='multicdn_perf': pick=max(known,key=known.get) if known else cheapest
        else:
            need=tr.size_mib/max(tr.deadline,.25)*1.25
            ok=[x for x in sorted(cdns,key=lambda x:ctx.price[x]) if known.get(x,1e9)>=need]
            pick=ok[0] if ok else (max(known,key=known.get) if known else cheapest)
        p=FixedSource(ctx,pick)
    elif d=='hybrid_aware': p=HybridAware(ctx)
    elif d=='p2p_hybrid': p=P2PHybrid(ctx,cheapest)
    elif d=='edge_first': p=EdgeFirst(ctx,cheapest)
    elif d=='cheap_deadline': p=CheapDeadline(ctx,safety=1.3,degrade=.1,probe=prev is None)
    elif d=='lp_mpc':
        if meta['need']: p=CodedLpMpc(ctx,meta['need'],safety=1.3,degrade=1.,probe=prev is None)
        elif m.receiver_aware: p=ReceiverAwareLpMpc(ctx,agg=meta.get('agg'),safety=1.3,degrade=1.,probe=prev is None)
        else: p=LpMpc(ctx,safety=1.3,degrade=1.,probe=prev is None)
    else: raise ValueError(d)
    if prev is not None:
        inner=getattr(prev,'inner',prev)
        for x in ctx.sources:
            if x in inner.est: p.est[x]=inner.est[x]; p.samples[x]=list(inner.samples[x]); p.oks[x]=inner.oks[x]; p.fails[x]=inner.fails[x]
            elif x.startswith('p'): p.est[x]=PEER_PRIOR
    else:
        for x in ctx.sources:
            if x.startswith('p'): p.est[x]=PEER_PRIOR
    if m.transfer=='conservative':
        # On a viewer-side bottleneck, duplicates and early timeouts waste the scarce link (iteration-5
        # finding); the same setting is applied to every method.
        # duplicates only to rescue a late transfer from a peer (P2P SDKs fall back to HTTP likewise)
        bend=p._endgame
        def endgame(s,t,inflight,view,on,p=p,bend=bend):
            sub={k:r for k,r in inflight.items() if r.source.startswith('p') or r.source==s}
            return bend(s,t,sub,view,on) if any(r.source.startswith('p') for r in sub.values()) else None
        p._endgame=endgame
        base=p.timeout; p.timeout=lambda s,n,b=base:b(s,n)*4.
        # Deadline-feasible dispatch: no new chunk for a source that cannot finish it before the
        # deadline (by its own estimate), unless it is the fastest source. Same rule for every method.
        bconc=p.conc; bdecide=p.decide
        def decide(t,inflight,p=p,bdecide=bdecide):
            p._now=t; return bdecide(t,inflight)
        protect={x for x in (getattr(p,'source',None),getattr(p,'http',None)) if x}
        def conc(s,p=p,bconc=bconc,protect=protect):
            t=getattr(p,'_now',0.); left=p.ctx.deadline-t; fastest=max(p.est,key=p.est.get)
            if s not in protect and s!=fastest and p.ctx.chunk_mib/max(p.est[s],1e-3)>max(left,0.):
                return 0
            return bconc(s)
        p.decide=decide; p.conc=conc
    return GiveUp(p) if m.giveup else p
