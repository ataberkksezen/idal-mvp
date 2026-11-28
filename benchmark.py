"""IDAL feasibility spike: Python 3.10+, standard library only."""
import argparse, collections, csv, hashlib, http.client, itertools, json, random, statistics, threading, time
import concurrent.futures as cf
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
MIB=1024**2
CHUNK=MIB//4
BLOCK=MIB//16
SOURCES=('cdn','edge','peer')
PRICE={'cdn':1.,'edge':.25,'peer':.05}
METHODS=('cdn_only','hybrid_all','cheap_first','cheap_deadline','idal_basic','idal')
# Deadline-aware methods get adaptive per-request timeouts and endgame duplication.
# The other methods keep the v0.1 transfer behaviour: fixed 5 s timeout, no duplicate requests.
# idal_basic is the v0.1 IDAL scheduler, kept as an ablation of those two features.
DEADLINE_AWARE={'cheap_deadline','idal'}
SAFETY=1.15
SCENARIOS=('stable','cheap_slowdown','peer_dropout','cdn_best')
# 'random' draws a new seeded trace per repeat (seed = --trace-seed-base + repeat index).
# Tune on one seed range and report on another, e.g. base 0 for tuning and 1000 for held-out results.
ALL_SCENARIOS=SCENARIOS+('random',)
Inflight=collections.namedtuple('Inflight','source chunk started cancel')
Result=collections.namedtuple('Result','status data nbytes seconds')

def make_trace(seed):
    """Random per-source base goodput (MiB/s) plus an optional slowdown or dropout of each cheap source."""
    r=random.Random(seed)
    base={'cdn':r.uniform(4,12),'edge':r.uniform(1,8),'peer':r.uniform(.5,5)}
    events={}
    for s in ('edge','peer'):
        if r.random()<.5: events[s]=(r.uniform(.1,1.),0. if r.random()<.2 else r.uniform(.05,.5))  # (start s, fraction kept)
    return base,events

def rate(scenario,s,t,trace=None):
    if scenario=='random':
        base,events=trace; e=events.get(s)
        return base[s]*(e[1] if e and t>=e[0] else 1)
    if scenario=='cheap_slowdown' and t>=.4 and s!='cdn': return {'edge':.85,'peer':.65}[s]
    if scenario=='peer_dropout' and t>=.35 and s=='peer': return 0
    if scenario=='cdn_best': return {'cdn':12.,'edge':1.5,'peer':.8}[s]
    return {'cdn':5.,'edge':7.,'peer':4.}[s]

def sha(b): return hashlib.sha256(b).hexdigest()
def available(s,i): return s!='peer' or i%4!=0
def expected_seconds(s,est): return CHUNK/MIB/max(est[s],.05)

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*_): pass
    def do_GET(self):
        try:
            _,s,idx=self.path.split('/'); i=int(idx)
            if s not in SOURCES or not 0<=i<len(self.server.chunks) or not available(s,i): raise ValueError()
        except ValueError:
            self.send_error(404); return
        elapsed=lambda:time.monotonic()-self.server.start_time
        if not rate(self.server.scenario,s,elapsed(),self.server.trace): self.send_error(503); return
        data=self.server.chunks[i]
        time.sleep({'cdn':.012,'edge':.005,'peer':.008}[s])
        self.send_response(200); self.send_header('Content-Length',str(len(data))); self.end_headers()
        try:
            for offset in range(0,len(data),BLOCK):
                r=rate(self.server.scenario,s,elapsed(),self.server.trace)
                if r<=0: return
                b=data[offset:offset+BLOCK]; time.sleep(len(b)/MIB/r); self.wfile.write(b)
                with self.server.lock: self.server.sent[s]+=len(b)
        except ConnectionError: return  # client cancelled or gave up; includes Windows ConnectionAbortedError

def fetch(host,port,s,i,digest,cancel,timeout):
    """Download one chunk. Stops early if `cancel` is set or the whole request exceeds `timeout` seconds.
    Status is one of: ok, cancelled, timeout, http, truncated, hash, error."""
    start=time.monotonic(); got=bytearray()
    done=lambda status,data=None:Result(status,data,len(got),time.monotonic()-start)
    conn=http.client.HTTPConnection(host,port,timeout=timeout)
    try:
        conn.request('GET',f'/{s}/{i}'); response=conn.getresponse()
        if response.status!=200: return done('http')
        length=int(response.getheader('Content-Length','0'))
        while len(got)<length:
            if cancel.is_set(): return done('cancelled')
            if time.monotonic()-start>timeout: return done('timeout')
            b=response.read(min(BLOCK,length-len(got)))
            if not b: return done('truncated')
            got+=b
        data=bytes(got)
        return done('ok',data) if sha(data)==digest else done('hash')
    except TimeoutError: return done('timeout')
    except http.client.IncompleteRead: return done('truncated')
    except (OSError,http.client.HTTPException): return done('error')
    finally: conn.close()

def request_timeout(aware,s,est):
    # Deadline-aware: about 4x the expected transfer time, so a stalled request is abandoned
    # long before the fixed 5 s timeout (which exceeds the whole default 1.5 s deadline).
    return min(5.,max(.3,4*(.02+expected_seconds(s,est)))) if aware else 5.

def endgame_pick(s,inflight,est,now,t,deadline):
    """Pick an in-flight chunk to duplicate on idle source s, or None.
    Duplicate only when the existing copy threatens the deadline and s should finish it sooner."""
    copies=collections.Counter(c.chunk for c in inflight.values())
    best=None
    for c in inflight.values():
        if c.source==s or copies[c.chunk]>1 or not available(s,c.chunk): continue
        age=now-c.started
        # Remaining time of the existing copy; once it is overdue, assume it is at least half done.
        remaining=max(expected_seconds(c.source,est)-age,.5*age)
        if expected_seconds(s,est)*SAFETY<remaining and t+remaining*SAFETY>deadline and (best is None or remaining>best[0]):
            best=(remaining,c.chunk)
    return None if best is None else best[1]

def select(method,missing,inflight,est,blocked,t,deadline,degrade=1.):
    eligible=[s for s in SOURCES if t>=blocked[s]]
    if method=='cdn_only': return ['cdn'] if 'cdn' in eligible else []
    if method=='hybrid_all': return eligible
    cheap=[s for s in eligible if s!='cdn']
    covered=bool(cheap) and all(any(available(s,i) for s in cheap) for i in missing)
    if method=='cheap_first': return cheap if covered else eligible
    work=(len(missing)+len({c.chunk for c in inflight.values()}))*CHUNK/MIB
    if method in DEADLINE_AWARE and degrade<1:
        # Recoverability gate: stay on a cheap plan only while the deadline could still be met if every
        # non-CDN source dropped to `degrade` x its estimate right now. Otherwise use everything until it can.
        worst=sum(est[s]*(1 if s=='cdn' else degrade) for s in eligible)
        if t+work/max(worst,.001)*SAFETY>deadline: return eligible
    if method=='cheap_deadline':
        # Strong fixed baseline: cheap sources only while their projected finish meets the deadline
        # with the same safety margin as IDAL; otherwise add the CDN. Threshold is not tuned.
        if not covered: return eligible
        return cheap if t+work/max(sum(est[s] for s in cheap),.001)*SAFETY<=deadline else eligible
    # IDAL: deadline-aware cost heuristic, no AI or future network information.
    if not missing: return []
    remaining=max(.001,deadline-t)
    feasible=[]
    for k in range(1,len(eligible)+1):
        for subset in itertools.combinations(eligible,k):
            if not all(any(available(s,i) for s in subset) for i in missing): continue
            total=sum(est[s] for s in subset)
            exclusive={s:sum(available(s,i) and sum(available(x,i) for x in subset)==1 for i in missing)*CHUNK/MIB for s in subset}
            bound=max([work/max(total,.001)]+[exclusive[s]/max(est[s],.001) for s in subset])
            cost=sum(PRICE[s]*est[s] for s in subset)/max(total,.001)
            if bound*SAFETY<=remaining: feasible.append((cost,-total,subset))
    return list(min(feasible)[2]) if feasible else eligible

def run(chunks,hashes,expected,method,scenario,deadline,degrade=1.,trace_seed=None):
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    server.chunks=chunks; server.scenario=scenario; server.trace=make_trace(trace_seed) if scenario=='random' else None; server.sent=dict.fromkeys(SOURCES,0); server.lock=threading.Lock()
    thread=threading.Thread(target=server.serve_forever,kwargs={'poll_interval':.05},daemon=True); thread.start()
    host,port='127.0.0.1',server.server_port
    aware=method in DEADLINE_AWARE
    missing=set(range(len(chunks))); output={}; inflight={}; est=dict.fromkeys(SOURCES,4.); blocked=dict.fromkeys(SOURCES,0.); received=dict.fromkeys(SOURCES,0)
    stats=collections.Counter()
    start=time.monotonic(); server.start_time=start
    try:
        # 3 live requests at most (one per source), plus headroom for cancelled requests still closing.
        with cf.ThreadPoolExecutor(max_workers=6) as pool:
            def submit(s,i):
                cancel=threading.Event()
                f=pool.submit(fetch,host,port,s,i,hashes[i],cancel,request_timeout(aware,s,est))
                inflight[f]=Inflight(s,i,time.monotonic(),cancel)
            while missing or inflight:
                now=time.monotonic(); t=now-start
                if t>max(30.,deadline*10): raise RuntimeError('Safety timeout')
                view=est
                if aware:
                    # Straggler detection: an overdue in-flight request caps that source's estimate now,
                    # instead of waiting for it to finish before the slowdown is noticed.
                    view=dict(est)
                    for c in inflight.values():
                        age=now-c.started
                        if age>expected_seconds(c.source,est): view[c.source]=min(view[c.source],CHUNK/MIB/age)
                active=select(method,missing,inflight,view,blocked,t,deadline,degrade)
                busy={c.source for c in inflight.values()}
                for s in sorted(active,key=lambda x:(PRICE[x],-est[x])):
                    if s in busy: continue
                    candidates=[i for i in missing if available(s,i)]
                    if not candidates: continue
                    i=min(candidates,key=lambda i:(sum(available(x,i) for x in active),i)); missing.remove(i)
                    submit(s,i); busy.add(s)
                if aware:
                    # Endgame: an idle source with nothing left to fetch races a straggling chunk.
                    for s in sorted(SOURCES,key=lambda x:(PRICE[x],-est[x])):
                        if s in busy or t<blocked[s] or any(available(s,i) for i in missing): continue
                        i=endgame_pick(s,inflight,view,now,t,deadline)
                        if i is not None: submit(s,i); busy.add(s); stats['duplicates']+=1
                if not inflight: time.sleep(.025); continue
                # Deadline-aware methods wake periodically to re-check for stragglers.
                done,_=cf.wait(inflight,timeout=.05 if aware else None,return_when=cf.FIRST_COMPLETED)
                for f in done:
                    c=inflight.pop(f); r=f.result(); s,i=c.source,c.chunk
                    if r.status=='ok':
                        if i not in output:
                            output[i]=r.data; received[s]+=len(r.data)
                            for other in inflight.values():
                                if other.chunk==i: other.cancel.set()
                        est[s]=.35*est[s]+.65*len(r.data)/MIB/max(r.seconds,.0001)
                        continue
                    if r.status=='cancelled': stats['cancelled']+=1; continue
                    stats['retries']+=1; stats[r.status]+=1
                    if r.status=='timeout' and r.nbytes:
                        # Slow but alive: learn the observed rate instead of just halving.
                        est[s]=.35*est[s]+.65*max(r.nbytes/MIB/max(r.seconds,.0001),.05)
                    else: est[s]*=.5
                    blocked[s]=time.monotonic()-start+.4
                    if i not in output and all(o.chunk!=i for o in inflight.values()): missing.add(i)
        verified=sha(b''.join(output[i] for i in range(len(chunks))))==expected
        seconds=time.monotonic()-start
        assert verified,'File integrity failed'
        with server.lock: sent=dict(server.sent)
        return dict(scenario=scenario,trace_seed='' if trace_seed is None else trace_seed,method=method,degrade=degrade if method in DEADLINE_AWARE else '',seconds=round(seconds,4),deadline_met=seconds<=deadline,deadline_seconds=deadline,verified=verified,
                    retries=stats['retries'],timeouts=stats['timeout'],duplicates=stats['duplicates'],cancelled=stats['cancelled'],
                    cost_units=round(sum(PRICE[s]*sent[s]/MIB for s in SOURCES),4),
                    wasted_mib=round((sum(sent.values())-len(chunks)*CHUNK)/MIB,4),
                    **{f'{s}_mib':round(sent[s]/MIB,4) for s in SOURCES},**{f'{s}_verified_mib':round(received[s]/MIB,4) for s in SOURCES})
    finally:
        server.shutdown(); server.server_close(); thread.join()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--size-mib',type=int,default=8); p.add_argument('--deadline',type=float,default=1.5); p.add_argument('--repeats',type=int,default=1)
    p.add_argument('--scenarios',nargs='+',choices=ALL_SCENARIOS,default=list(SCENARIOS)); p.add_argument('--methods',nargs='+',choices=METHODS,default=list(METHODS))
    p.add_argument('--output',type=Path,default=Path('results')); p.add_argument('--trace-seed-base',type=int,default=1000,help="first trace seed for the 'random' scenario")
    p.add_argument('--degrade',type=float,default=1.,help='recoverability gate for deadline-aware methods: assumed worst-case fraction of cheap-source speed (1 = off)')
    a=p.parse_args()
    if not 1<=a.size_mib<=128 or a.deadline<=0 or a.repeats<1 or not 0<=a.degrade<=1: p.error('size 1..128 MiB; positive deadline and repeats; degrade 0..1')
    rng=random.Random(42); chunks=[rng.randbytes(CHUNK) for _ in range(a.size_mib*4)]; hashes=[sha(c) for c in chunks]; expected=sha(b''.join(chunks)); rows=[]; a.output.mkdir(parents=True,exist_ok=True)
    print(f'{a.size_mib} MiB, deadline {a.deadline}s, degrade {a.degrade}; synthetic cost units; real HTTP transfers',flush=True)
    for scenario in a.scenarios:
        for repeat in range(a.repeats):
            methods=list(a.methods); random.Random(100+repeat).shuffle(methods)
            for method in methods:
                r=run(chunks,hashes,expected,method,scenario,a.deadline,a.degrade,a.trace_seed_base+repeat if scenario=='random' else None); r['repeat']=repeat+1; rows.append(r)
                print(f'{scenario:16} {method:14} {r["seconds"]:6.3f}s cost={r["cost_units"]:5.2f} SLA={r["deadline_met"]} dup={r["duplicates"]} hash={r["verified"]}',flush=True)
    with (a.output/'raw.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    summary=[]
    for scenario in a.scenarios:
        for method in a.methods:
            group=[r for r in rows if r['scenario']==scenario and r['method']==method]
            summary.append(dict(scenario=scenario,method=method,median_seconds=round(statistics.median(r['seconds'] for r in group),4),
                                max_seconds=round(max(r['seconds'] for r in group),4),median_cost_units=round(statistics.median(r['cost_units'] for r in group),4),mean_cost_units=round(statistics.mean(r['cost_units'] for r in group),4),
                                median_wasted_mib=round(statistics.median(r['wasted_mib'] for r in group),4),deadline_passes=sum(r['deadline_met'] for r in group),
                                runs=len(group),all_verified=all(r['verified'] for r in group)))
    (a.output/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(f'Results written to {a.output.resolve()}')

if __name__=='__main__': main()
