"""Replay simulator traces over real HTTP transfers on loopback, using the same policy code.

    py -3 -m research.http_replay --split dev --n 20 --configs hybrid_aware "idal[s=1.6,d=0.1]"

The server replays one trace: per-source latency, goodput per slot (paced in 64 KiB blocks,
shared equally among that source's active transfers and scaled to the shared bottleneck),
outages (503 before the first byte, truncated response during a transfer) and per-chunk
availability (404). The client is benchmark.py's real HTTP fetch() driven by the policy from
research.policies, with per-source connection limits. Each run is compared with the simulator
result for the same trace and config. Results go to research_results/http_<split>/.
"""
import argparse, csv, hashlib, json, random, sys, threading, time
import concurrent.futures as cf
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from benchmark import fetch                      # the existing HTTP benchmark client
from .traces import make_trace, split_seeds, CHUNK_MIB
from .sim import simulate, context
from .policies import config_grid, make_policy, Req

MIB=1024**2; CHUNK=int(CHUNK_MIB*MIB); BLOCK=MIB//16
OUT=Path(__file__).resolve().parent.parent/'research_results'

class ReplayHandler(BaseHTTPRequestHandler):
    def log_message(self,*_): pass
    def setup(self):
        # Small send buffer: bytes charged as "sent" stay close to bytes the client actually
        # received, instead of megabytes queued in loopback TCP buffers after a cancel.
        import socket
        self.request.setsockopt(socket.SOL_SOCKET,socket.SO_SNDBUF,BLOCK)
        super().setup()
    def do_GET(self):
        srv=self.server; tr=srv.trace
        try:
            _,s,idx=self.path.split('/'); i=int(idx)
            if s not in tr.sources or not 0<=i<tr.n_chunks or s not in tr.holders[i]: raise ValueError()
        except ValueError:
            self.send_error(404); return
        now=lambda:time.monotonic()-srv.start_time
        time.sleep(tr.latency[s])
        if tr.rate[s][tr.slot_of(now())]==0: self.send_error(503); return
        data=srv.chunks[i]
        self.send_response(200); self.send_header('Content-Length',str(len(data))); self.end_headers()
        with srv.lock: srv.active[s]+=1
        try:
            for off in range(0,len(data),BLOCK):
                t=now(); k=tr.slot_of(t); r=tr.rate[s][k]
                if r<=0: return                                  # outage mid-transfer: truncate
                with srv.lock:
                    share=r/max(1,srv.active[s])
                    if tr.bottleneck is not None:
                        tot=sum(tr.rate[x][k] for x in tr.sources if srv.active[x]>0)
                        if tot>tr.bottleneck[k]: share*=tr.bottleneck[k]/tot
                b=data[off:off+BLOCK]; time.sleep(len(b)/MIB/share); self.wfile.write(b)
                with srv.lock: srv.sent[s]+=len(b)
        except ConnectionError: return
        finally:
            with srv.lock: srv.active[s]-=1

STATUS={'ok':'ok','cancelled':'cancelled','timeout':'timeout','http':'down','truncated':'dropped','hash':'dropped','error':'dropped'}

def run_http(trace,policy,cap_seconds):
    rng=random.Random(trace.seed); chunks=[rng.randbytes(CHUNK) for _ in range(trace.n_chunks)]
    hashes=[hashlib.sha256(c).hexdigest() for c in chunks]
    srv=ThreadingHTTPServer(('127.0.0.1',0),ReplayHandler); srv.daemon_threads=True
    srv.trace=trace; srv.chunks=chunks; srv.lock=threading.Lock(); srv.active=Counter(); srv.sent=Counter()
    th=threading.Thread(target=srv.serve_forever,kwargs={'poll_interval':.05},daemon=True); th.start()
    host,port='127.0.0.1',srv.server_port; inflight={}; done=set(); nid=0; finish=None; stats=Counter()
    srv.start_time=start=time.monotonic(); wake=None
    try:
        with cf.ThreadPoolExecutor(max_workers=sum(trace.concurrency.values())+4) as pool:
            def submit(actions,t):
                nonlocal nid
                for s,i,timeout in actions:
                    ev=threading.Event(); req=Req(nid,s,i,t,timeout); nid+=1
                    inflight[pool.submit(fetch,host,port,s,i,hashes[i],ev,timeout)]=(req,ev)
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
                for f in fin:
                    req,ev=inflight.pop(f); r=f.result(); st=STATUS[r.status]; stats[st]+=1
                    if st=='ok' and req.chunk not in done:
                        done.add(req.chunk)
                        if len(done)==trace.n_chunks: finish=t
                    share=1+sum(1 for rq,_ in inflight.values() if rq.source==req.source)
                    cancels=policy.on_result(t,req,st,r.nbytes/MIB,r.seconds,share,view())
                    for fut,(rq,e) in list(inflight.items()):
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
    p.add_argument('--max-size',type=int,default=8,help='only traces with file size <= this many MiB (bounds wall time)')
    p.add_argument('--configs',nargs='+',required=True); p.add_argument('--final',action='store_true')
    a=p.parse_args()
    if a.split=='final' and not a.final: p.error('final split needs --final')
    grid={c:(f,kw) for c,f,kw in config_grid()}
    seeds=[s for s in split_seeds(a.split) if make_trace(s).size_mib<=a.max_size][:a.n]
    out=OUT/f'http_{a.split}'; out.mkdir(parents=True,exist_ok=True); rows=[]
    for seed in seeds:
        tr=make_trace(seed); cap=max(3*tr.deadline+5,10.)
        for cid in a.configs:
            fam,kw=grid[cid]
            h=run_http(tr,make_policy(fam,context(tr),**kw),cap)
            s=simulate(tr,make_policy(fam,context(tr),**kw))
            rows.append(dict(seed=seed,config=cid,size_mib=tr.size_mib,deadline=tr.deadline,
                             http_met=h['deadline_met'],sim_met=s['deadline_met'],http_seconds=round(h['seconds'],4),sim_seconds=round(s['seconds'],4),
                             http_cost=round(h['norm_cost'],4),sim_cost=round(s['norm_cost'],4),http_completed=h['completed'],
                             http_failures=h['failures'],sim_failures=s['failures']))
            r=rows[-1]; print(f"{seed} {cid:28} met http={r['http_met']!s:5} sim={r['sim_met']!s:5}  t {r['http_seconds']:6.2f}/{r['sim_seconds']:6.2f}s  cost {r['http_cost']:.3f}/{r['sim_cost']:.3f}",flush=True)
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
