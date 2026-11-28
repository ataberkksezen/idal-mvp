"""Event-driven simulator for multi-source chunk downloads.

Model (also the model the oracle reasons about):
- A request to source s spends latency[s] before its first byte, plus setup[s] if it needs a new
  (cold) connection. With keep-alive (reuse=True, the default) a connection returns to its
  source's pool after a successful request and the next request on it skips the setup cost.
  Failed, timed-out and cancelled requests close their connection. Outages and loss-burst
  resets on a source close all its connections.
- If s is down when the first-byte delay ends, the request fails ('down') having sent nothing.
- Transferring requests on s share its goodput rate[s][slot] equally. Shared upstream groups,
  then the receiver bottleneck, scale shares down proportionally when exceeded.
- If s goes down, or a loss burst resets it, while a request is in flight, the request fails
  ('dropped'); bytes already sent are still paid for. Policy timeouts and cancellations also end
  requests. Every byte sent is priced, including failed, cancelled and duplicate transfers.
- At most concurrency[s] requests may be outstanding on s.
Policies receive only a Context and request outcomes, never the trace.
v1 traces have no setup cost, resets or groups, so v1 behaviour is unchanged.
"""
import bisect, time as _time
from collections import Counter, defaultdict
from .policies import Context, Req

EPS=1e-9

def context(trace):
    return Context(trace.sources,dict(trace.price),dict(trace.concurrency),trace.holders,trace.chunk_mib,trace.deadline)

class _Active:
    __slots__=('req','lat_end','mib','timeout_at')
    def __init__(self,req,lat_end,timeout_at): self.req=req; self.lat_end=lat_end; self.mib=0.; self.timeout_at=timeout_at

def simulate(trace,policy,log=None,reuse=True,t0=0.,warm_init=None):
    """t0: start the download at absolute trace time t0 (the policy sees times relative to t0).
    warm_init: idle keep-alive connections per source carried over from an earlier download;
    the result's 'warm' gives the pool left at the end (both used by the streaming benchmark)."""
    S=trace.sources; rate=trace.rate; bn=trace.bottleneck; slot=trace.slot
    end=trace.horizon; chunk=trace.chunk_mib; n=trace.n_chunks if trace.need is None else trace.need
    ovh=trace.req_overhead_mib; overhead=Counter()
    setup=trace.setup or {}; resets=trace.resets or {}; groups=trace.groups or ()
    active={}; done=set(); sent=Counter(); useful=Counter(); per=defaultdict(Counter); stats=Counter()
    warm=Counter(warm_init or {}); nid=0; t=float(t0); finish=None; share_n=Counter(); decide_s=0.; decisions=0
    def view(): return {i:a.req for i,a in active.items()}
    def decide():
        nonlocal decide_s,decisions
        c0=_time.perf_counter(); out=policy.decide(t-t0,view()); decide_s+=_time.perf_counter()-c0; decisions+=1
        return out[0],(None if out[1] is None else out[1]+t0)
    def submit(actions):
        nonlocal nid
        for s,i,timeout in actions:
            if s not in trace.holders[i]: raise ValueError(f'{s} does not hold chunk {i}')
            if sum(1 for a in active.values() if a.req.source==s)>=trace.concurrency[s]:
                raise ValueError(f'concurrency limit exceeded on {s}')
            req=Req(nid,s,i,t-t0,timeout); nid+=1
            delay=trace.latency[s]
            if reuse and warm[s]>0: warm[s]-=1
            else: delay+=setup.get(s,0.); stats['cold_connections']+=1
            active[req.id]=_Active(req,t+delay,t+timeout)
            per[s]['requests']+=1; overhead[s]+=ovh
            if i in done or any(a.req.chunk==i for a in active.values() if a.req.id!=req.id): stats['duplicate_requests']+=1
            if log is not None: log.append((round(t-t0,5),'request',s,i,req.id,0.))
    def finish_req(a,status):
        nonlocal finish
        del active[a.req.id]; s=a.req.source; per[s][status]+=1; stats[status]+=1
        if status=='ok':
            if reuse: warm[s]+=1
            if a.req.chunk not in done:
                done.add(a.req.chunk); useful[s]+=chunk
                if len(done)==n: finish=t
        if log is not None: log.append((round(t-t0,5),status,s,a.req.chunk,a.req.id,round(a.mib,6)))
        cancels=policy.on_result(t-t0,a.req,status,a.mib,t-t0-a.req.started,share_n[s],view())
        for cid in cancels:
            if cid in active: finish_req(active[cid],'cancelled')
    def next_reset(s,after):
        rs=resets.get(s)
        if not rs: return None
        j=bisect.bisect_right(rs,after+EPS)
        return rs[j] if j<len(rs) else None
    actions,wake=decide(); submit(actions)
    while len(done)<n and t<end-EPS:
        if not active and wake is None: wake=t+.025   # idle poll, as in the HTTP client
        k=trace.slot_of(t)
        tr=[a for a in active.values() if t>=a.lat_end-EPS]
        cnt=Counter(a.req.source for a in tr)
        share={a.req.id:rate[a.req.source][k]/cnt[a.req.source] for a in tr}
        for members,caps in groups:
            g=[a for a in tr if a.req.source in members]; tot=sum(share[a.req.id] for a in g)
            if tot>caps[k]:
                for a in g: share[a.req.id]*=caps[k]/tot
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
        for s in S:
            nr=next_reset(s,t-2*EPS)
            if nr is not None and nr>t+EPS: tn=min(tn,nr)
        if wake is not None: tn=min(tn,wake)
        tn=max(tn,t); dt=tn-t
        for a in tr:
            add=min(chunk-a.mib,share[a.req.id]*dt); a.mib+=add; sent[a.req.source]+=add
        t=tn; k=trace.slot_of(t); results=[]
        hit=set()
        for s in S:
            rs=resets.get(s)
            if rs:
                j=bisect.bisect_left(rs,t-1e-7)
                if j<len(rs) and rs[j]<=t+1e-7: hit.add(s)
        for s in S:
            if rate[s][k]==0 or s in hit: warm[s]=0
        for a in list(active.values()):
            s=a.req.source
            if a.mib>=chunk-1e-9: results.append((a,'ok'))
            elif s in hit: results.append((a,'down' if a.mib==0 else 'dropped'))
            elif t>=a.lat_end-EPS and rate[s][k]==0: results.append((a,'down' if a.mib==0 else 'dropped'))
            elif t>=a.timeout_at-EPS: results.append((a,'timeout'))
        for a,status in results:
            if a.req.id in active: finish_req(a,status)
        due=wake is not None and t>=wake-EPS
        if (results or due or not active) and len(done)<n:
            actions,w=decide(); submit(actions)
            wake=None if w is None else max(w,t+1e-3)
    seconds=(finish if finish is not None else t)-t0
    cost=sum(trace.price[s]*(sent[s]+overhead[s]) for s in S)
    met=finish is not None and finish-t0<=trace.deadline+1e-9
    return dict(completed=finish is not None,seconds=seconds,deadline_met=met,cost=cost,
                norm_cost=cost/trace.size_mib,
                sent_mib=sum(sent.values()),overhead_mib=sum(overhead.values()),wasted_mib=sum(sent.values())-sum(useful.values()),
                failures=sum(stats[x] for x in ('down','dropped','timeout')),timeouts=stats['timeout'],
                cancelled=stats['cancelled'],duplicate_requests=stats['duplicate_requests'],
                cold_connections=stats['cold_connections'],decisions=decisions,decide_ms=1000*decide_s,warm=dict(warm),
                per_source={s:dict(requests=per[s]['requests'],ok=per[s]['ok'],down=per[s]['down'],dropped=per[s]['dropped'],
                                   timeouts=per[s]['timeout'],cancelled=per[s]['cancelled'],
                                   sent_mib=sent[s],useful_mib=useful[s]) for s in S})
