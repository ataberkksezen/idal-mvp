"""Replay simulator traces over real HTTP transfers on loopback, using the same policy code.

    py -3 -m research.http_replay --split dev --n 20 --configs hybrid_aware "idal[s=1.6,d=0.1]"
    py -3 -m research.http_replay --v2 --split dev --n 40 --configs hybrid_aware ...

The server replays one trace:
- Per-source first-byte latency, and the setup (handshake) cost on a new connection, or on a
  kept-alive connection after its source had an outage or loss reset.
- Goodput per slot, paced against an absolute schedule in 64 KiB blocks. A source's goodput is
  shared equally among its active transfers and scaled to upstream-group and receiver caps.
- Outages: 503 before the first byte, truncation mid-transfer. Loss resets truncate a transfer
  and close its connection.
- Per-chunk availability: 404.

v1 traces have no setup cost, resets or groups. With --v2 the client keeps HTTP/1.1
connections alive per source (as the v2 simulator assumes). Without it, the client is
benchmark.py's fetch(), which opens one connection per request (as iteration 1 used). Each run
is compared with the simulator result for the same trace and config.
"""
import argparse, bisect, csv, hashlib, http.client, json, random, socket, sys, threading, time
import concurrent.futures as cf
from collections import Counter, defaultdict, namedtuple
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from benchmark import fetch                      # the existing HTTP benchmark client (v1 path)
from .traces import make_trace, split_seeds
from .sim import simulate, context
from .policies import config_grid, config_grid_v2, make_policy, Req

MIB=1024**2; BLOCK=MIB//16
OUT=Path(__file__).resolve().parent.parent/'research_results'
Result=namedtuple('Result','status data nbytes seconds')

def _barrier(tr,s,a,b):
    """True if source s had an outage slot or a loss reset in (a, b]."""
    rs=(tr.resets or {}).get(s)
    if rs:
        j=bisect.bisect_right(rs,a)
        if j<len(rs) and rs[j]<=b: return True
    return any(tr.rate[s][k]==0 for k in range(tr.slot_of(a),tr.slot_of(b)+1))

class ReplayHandler(BaseHTTPRequestHandler):
    protocol_version='HTTP/1.1'
    def log_message(self,*_): pass
    def setup(self):
        # Small send buffer: bytes charged as "sent" stay close to bytes the client received.
        self.request.setsockopt(socket.SOL_SOCKET,socket.SO_SNDBUF,BLOCK)
        super().setup(); self.last_used=None
    def do_GET(self):
        srv=self.server; tr=srv.trace
        try:
            _,s,idx=self.path.split('/'); i=int(idx)
            if s not in tr.sources or not 0<=i<tr.n_chunks or s not in tr.holders[i]: raise ValueError()
        except ValueError:
            self.send_error(404); return
        now=lambda:time.monotonic()-srv.start_time
        t0=now(); cold=self.last_used is None or _barrier(tr,s,self.last_used,t0)
        time.sleep(tr.latency[s]+((tr.setup or {}).get(s,0.) if cold else 0.))
        t1=now()
        if tr.rate[s][tr.slot_of(t1)]==0 or _barrier(tr,s,t0,t1) and (tr.resets or {}).get(s):
            self.close_connection=True; self.send_error(503); return
        data=srv.chunks[i]
        self.send_response(200); self.send_header('Content-Length',str(len(data))); self.end_headers()
        with srv.lock: srv.active[s]+=1
        try:
            due=time.monotonic(); prev=t1; off=0
            while off<len(data):
                t=now(); k=tr.slot_of(t); r=tr.rate[s][k]
                rs=(tr.resets or {}).get(s)
                if r<=0 or (rs and _barrier(tr,s,prev,t)):        # outage or loss burst: truncate and close
                    self.close_connection=True; return
                prev=t
                with srv.lock:
                    share=r/max(1,srv.active[s])
                    for m,caps in (tr.groups or ()):
                        if s in m:
                            tot=sum(tr.rate[x][k] for x in m if srv.active[x]>0)
                            if tot>caps[k]: share*=caps[k]/tot
                    if tr.bottleneck is not None:
                        tot=sum(tr.rate[x][k] for x in tr.sources if srv.active[x]>0)
                        if tot>tr.bottleneck[k]: share*=tr.bottleneck[k]/tot
                # About 20 ms of transfer per block (8-64 KiB): a cancelled request is charged at
                # most one short block, close to the simulator's immediate stop.
                blk=int(min(BLOCK,max(8192,share*MIB*.02)))
                b=data[off:off+blk]; off+=len(b); due=max(due,time.monotonic())+len(b)/MIB/share
                time.sleep(max(0.,due-time.monotonic())); self.wfile.write(b)
                with srv.lock: srv.sent[s]+=len(b)
            self.last_used=now()
        except ConnectionError: self.close_connection=True; return
        finally:
            with srv.lock: srv.active[s]-=1

class QuietServer(ThreadingHTTPServer):
    daemon_threads=True
    def handle_error(self,request,client_address): pass   # clients closing idle keep-alive connections

class Pool:
    """Per-source pool of idle HTTP/1.1 keep-alive connections."""
    def __init__(self,host,port): self.host=host; self.port=port; self.idle=defaultdict(list); self.lock=threading.Lock()
    def get(self,s,timeout):
        with self.lock:
            if self.idle[s]: c=self.idle[s].pop(); return c,True
        return http.client.HTTPConnection(self.host,self.port,timeout=timeout),False
    def put(self,s,c):
        with self.lock: self.idle[s].append(c)

def fetch_keepalive(pool,s,i,digest,cancel,timeout):
    start=time.monotonic(); got=bytearray()
    done=lambda st,d=None:Result(st,d,len(got),time.monotonic()-start)
    for attempt in (0,1):
        conn,reused=pool.get(s,timeout); ok=False
        try:
            if conn.sock is not None: conn.sock.settimeout(timeout)
            conn.request('GET',f'/{s}/{i}'); resp=conn.getresponse()
            if resp.status!=200: resp.read(); conn.close(); return done('http')
            length=int(resp.getheader('Content-Length','0'))
            while len(got)<length:
                if cancel.is_set(): return done('cancelled')
                if time.monotonic()-start>timeout: return done('timeout')
                b=resp.read(min(BLOCK,length-len(got)))
                if not b: return done('truncated')
                got+=b
            data=bytes(got); ok=hashlib.sha256(data).hexdigest()==digest
            return done('ok',data) if ok else done('hash')
        except (http.client.RemoteDisconnected,BrokenPipeError,ConnectionResetError) as e:
            if reused and not got and attempt==0: conn.close(); continue   # stale kept-alive connection: reconnect once
            return done('truncated')
        except TimeoutError: return done('timeout')
        except http.client.IncompleteRead: return done('truncated')
        except (OSError,http.client.HTTPException): return done('error')
        finally:
            if ok: pool.put(s,conn)
            else: conn.close()
    return done('error')

STATUS={'ok':'ok','cancelled':'cancelled','timeout':'timeout','http':'down','truncated':'dropped','hash':'dropped','error':'dropped'}

def run_http(trace,policy,cap_seconds,keepalive=False):
    chunk=int(trace.chunk_mib*MIB)
    rng=random.Random(str(trace.seed)); chunks=[rng.randbytes(chunk) for _ in range(trace.n_chunks)]
    hashes=[hashlib.sha256(c).hexdigest() for c in chunks]
    srv=QuietServer(('127.0.0.1',0),ReplayHandler)
    srv.trace=trace; srv.chunks=chunks; srv.lock=threading.Lock(); srv.active=Counter(); srv.sent=Counter()
    th=threading.Thread(target=srv.serve_forever,kwargs={'poll_interval':.05},daemon=True); th.start()
    host,port='127.0.0.1',srv.server_port; inflight={}; done=set(); nid=0; finish=None; stats=Counter()
    pool=Pool(host,port) if keepalive else None
    srv.start_time=start=time.monotonic(); wake=None
    try:
        with cf.ThreadPoolExecutor(max_workers=sum(trace.concurrency.values())+4) as ex:
            def submit(actions,t):
                nonlocal nid
                for s,i,timeout in actions:
                    ev=threading.Event(); req=Req(nid,s,i,t,timeout); nid+=1
                    fut=ex.submit(fetch_keepalive,pool,s,i,hashes[i],ev,timeout) if keepalive else ex.submit(fetch,host,port,s,i,hashes[i],ev,timeout)
                    inflight[fut]=(req,ev)
            view=lambda:{rq.id:rq for rq,_ in inflight.values()}
            acts,wake=policy.decide(0.,view()); submit(acts,0.)
            while len(done)<trace.n_chunks:
                t=time.monotonic()-start
                if t>cap_seconds: break
                if not inflight and wake is None: wake=t+.025
                timeout=None if wake is None else max(0.,wake-t)
                fin,_=cf.wait(list(inflight),timeout=timeout,return_when=cf.FIRST_COMPLETED) if inflight else (set(),None)
                if not inflight and timeout: time.sleep(timeout)
                t=time.monotonic()-start
                for fu in fin:
                    req,ev=inflight.pop(fu); r=fu.result(); st=STATUS[r.status]; stats[st]+=1
                    if st=='ok' and req.chunk not in done:
                        done.add(req.chunk)
                        if len(done)==trace.n_chunks: finish=t
                    share=1+sum(1 for rq,_ in inflight.values() if rq.source==req.source)
                    cancels=policy.on_result(t,req,st,r.nbytes/MIB,r.seconds,share,view())
                    for _,(rq,e) in list(inflight.items()):
                        if rq.id in cancels: e.set()
                due=wake is not None and t>=wake-1e-9
                if (fin or due or not inflight) and len(done)<trace.n_chunks:
                    acts,w=policy.decide(t,view()); submit(acts,t); wake=None if w is None else max(w,t+1e-3)
            for _,(rq,e) in inflight.items(): e.set()
    finally:
        srv.shutdown(); srv.server_close(); th.join()
    with srv.lock: sent=dict(srv.sent)
    cost=sum(trace.price[s]*sent.get(s,0)/MIB for s in trace.sources)
    return dict(completed=finish is not None,seconds=finish if finish is not None else time.monotonic()-start,
                deadline_met=finish is not None and finish<=trace.deadline,norm_cost=cost/trace.size_mib,failures=stats['down']+stats['dropped']+stats['timeout'])

def main():
    p=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--split',required=True); p.add_argument('--n',type=int,default=20)
    p.add_argument('--max-size',type=float,default=8,help='only traces with file size <= this many MiB (bounds wall time)')
    p.add_argument('--configs',nargs='+',required=True); p.add_argument('--final',action='store_true')
    p.add_argument('--v2',action='store_true',help='v2 traces (scenario families) with keep-alive client')
    a=p.parse_args()
    if a.split=='final' and not a.final: p.error('final split needs --final')
    if a.v2:
        from .traces_v2 import split_items, make_trace_v2
        grid={c:(f,kw) for c,f,kw in config_grid_v2()}
        items=split_items(a.split); step=max(1,len(items)//(4*a.n))
        traces=[make_trace_v2(a.split,fm,i,rg) for fm,rg,i,g in items[::step]]
        traces=[t for t in traces if t.size_mib<=a.max_size][:a.n]; out=OUT.parent/'research_results_v2'/f'http_{a.split}'
    else:
        grid={c:(f,kw) for c,f,kw in config_grid()}
        traces=[t for t in (make_trace(s) for s in split_seeds(a.split)) if t.size_mib<=a.max_size][:a.n]; out=OUT/f'http_{a.split}'
    out.mkdir(parents=True,exist_ok=True); rows=[]
    for tr in traces:
        cap=max(3*tr.deadline+5,10.)
        for cid in a.configs:
            fam,kw=grid[cid]
            h=run_http(tr,make_policy(fam,context(tr),**kw),cap,keepalive=a.v2)
            s=simulate(tr,make_policy(fam,context(tr),**kw))
            rows.append(dict(trace=tr.seed,family=tr.family,config=cid,size_mib=tr.size_mib,deadline=tr.deadline,
                             http_met=h['deadline_met'],sim_met=s['deadline_met'],http_seconds=round(h['seconds'],4),sim_seconds=round(s['seconds'],4),
                             http_cost=round(h['norm_cost'],4),sim_cost=round(s['norm_cost'],4),http_completed=h['completed'],
                             http_failures=h['failures'],sim_failures=s['failures']))
            r=rows[-1]; print(f"{tr.seed} {cid:30} met http={r['http_met']!s:5} sim={r['sim_met']!s:5}  t {r['http_seconds']:6.2f}/{r['sim_seconds']:6.2f}s  cost {r['http_cost']:.3f}/{r['sim_cost']:.3f}",flush=True)
    with (out/'runs.csv').open('w',newline='') as fh:
        w=csv.DictWriter(fh,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    summ={}
    for cid in a.configs:
        g=[r for r in rows if r['config']==cid]
        summ[cid]=dict(n=len(g),http_success=sum(r['http_met'] for r in g)/len(g),sim_success=sum(r['sim_met'] for r in g)/len(g),
                       agreement=sum(r['http_met']==r['sim_met'] for r in g)/len(g),
                       http_mean_cost=sum(r['http_cost'] for r in g)/len(g),sim_mean_cost=sum(r['sim_cost'] for r in g)/len(g),
                       median_time_ratio=sorted(r['http_seconds']/r['sim_seconds'] for r in g)[len(g)//2])
    (out/'summary.json').write_text(json.dumps(summ,indent=2)+'\n',encoding='utf-8')
    for c,v in summ.items(): print(c,{k:round(x,3) if isinstance(x,float) else x for k,x in v.items()})

if __name__=='__main__': main()
