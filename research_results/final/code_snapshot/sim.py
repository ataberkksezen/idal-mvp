"""Event-driven simulator for multi-source chunk downloads.

Model (also the model the oracle reasons about):
- A request to source s spends latency[s] before its first byte. If s is down when that
  latency ends, the request fails ('down') having transferred nothing.
- Transferring requests on s share its goodput rate[s][slot] equally. If the total across all
  sources exceeds the shared bottleneck, every request is scaled down proportionally.
- If s goes down (rate 0) while a request is transferring, the request fails ('dropped');
  bytes already sent are still paid for. Policy timeouts and cancellations also end requests.
- Every byte sent is priced, including failed, timed-out, cancelled and duplicate transfers.
- At most concurrency[s] requests may be outstanding on s (latency phase included).
The simulator passes policies only a Context and request outcomes, never the trace.
"""
from collections import Counter, defaultdict
from .policies import Context, Req
from .traces import CHUNK_MIB

EPS=1e-9

def context(trace):
    return Context(trace.sources,dict(trace.price),dict(trace.concurrency),trace.holders,CHUNK_MIB,trace.deadline)

class _Active:
    __slots__=('req','lat_end','mib','timeout_at')
    def __init__(self,req,lat_end,timeout_at): self.req=req; self.lat_end=lat_end; self.mib=0.; self.timeout_at=timeout_at

def simulate(trace,policy,log=None):
    S=trace.sources; rate=trace.rate; bn=trace.bottleneck; slot=trace.slot; H=trace.n_slots
    end=trace.horizon; chunk=CHUNK_MIB; n=trace.n_chunks
    active={}; done=set(); sent=Counter(); useful=Counter(); per=defaultdict(Counter); stats=Counter()
    nid=0; t=0.; finish=None; share_n=Counter()
    def view(): return {i:a.req for i,a in active.items()}
    def submit(actions):
        nonlocal nid
        for s,i,timeout in actions:
            if s not in trace.holders[i]: raise ValueError(f'{s} does not hold chunk {i}')
            if sum(1 for a in active.values() if a.req.source==s)>=trace.concurrency[s]:
                raise ValueError(f'concurrency limit exceeded on {s}')
            req=Req(nid,s,i,t,timeout); nid+=1
            active[req.id]=_Active(req,t+trace.latency[s],t+timeout)
            per[s]['requests']+=1
            if i in done or any(a.req.chunk==i for a in active.values() if a.req.id!=req.id): stats['duplicate_requests']+=1
            if log is not None: log.append((round(t,5),'request',s,i,req.id,0.))
    def finish_req(a,status):
        nonlocal finish
        del active[a.req.id]; s=a.req.source; per[s][status]+=1; stats[status]+=1
        if status=='ok' and a.req.chunk not in done:
            done.add(a.req.chunk); useful[s]+=chunk
            if len(done)==n: finish=t
        if log is not None: log.append((round(t,5),status,s,a.req.chunk,a.req.id,round(a.mib,6)))
        cancels=policy.on_result(t,a.req,status,a.mib,t-a.req.started,share_n[s],view())
        for cid in cancels:
            if cid in active: finish_req(active[cid],'cancelled')
    actions,wake=policy.decide(0.,view()); submit(actions)
    while len(done)<n and t<end-EPS:
        if not active and wake is None: wake=t+.025   # idle poll, as in the HTTP client
        k=trace.slot_of(t)
        tr=[a for a in active.values() if t>=a.lat_end-EPS]
        cnt=Counter(a.req.source for a in tr)
        share={}
        for a in tr: share[a.req.id]=rate[a.req.source][k]/cnt[a.req.source]
        tot=sum(share.values())
        if bn is not None and tot>bn[k]:
            f=bn[k]/tot
            for key in share: share[key]*=f
        share_n=cnt
        tn=min((k+1)*slot,end)
        for a in active.values():
            sh=share.get(a.req.id)
            if sh is None: tn=min(tn,a.lat_end)
            elif sh>0: tn=min(tn,t+(chunk-a.mib)/sh)
            tn=min(tn,a.timeout_at)
        if wake is not None: tn=min(tn,wake)
        tn=max(tn,t)
        dt=tn-t
        for a in tr:
            add=min(chunk-a.mib,share[a.req.id]*dt); a.mib+=add; sent[a.req.source]+=add
        t=tn; k=trace.slot_of(t); results=[]
        for a in list(active.values()):
            s=a.req.source
            if a.mib>=chunk-1e-9: results.append((a,'ok'))
            elif t>=a.lat_end-EPS and rate[s][k]==0: results.append((a,'down' if a.mib==0 else 'dropped'))
            elif t>=a.timeout_at-EPS: results.append((a,'timeout'))
        for a,status in results:
            if a.req.id in active: finish_req(a,status)
        due=wake is not None and t>=wake-EPS
        if (results or due or not active) and len(done)<n:
            actions,w=policy.decide(t,view()); submit(actions)
            wake=None if w is None else max(w,t+1e-3)
    seconds=finish if finish is not None else t
    cost=sum(trace.price[s]*sent[s] for s in S)
    met=finish is not None and finish<=trace.deadline+1e-9
    return dict(completed=finish is not None,seconds=seconds,deadline_met=met,cost=cost,
                norm_cost=cost/trace.size_mib,
                sent_mib=sum(sent.values()),wasted_mib=sum(sent.values())-sum(useful.values()),
                failures=sum(stats[x] for x in ('down','dropped','timeout')),timeouts=stats['timeout'],
                cancelled=stats['cancelled'],duplicate_requests=stats['duplicate_requests'],
                per_source={s:dict(requests=per[s]['requests'],ok=per[s]['ok'],down=per[s]['down'],dropped=per[s]['dropped'],
                                   timeouts=per[s]['timeout'],cancelled=per[s]['cancelled'],
                                   sent_mib=sent[s],useful_mib=useful[s]) for s in S})
