"""Iteration 5 proof of concept: a small multi-source HLS streaming system on loopback.

    py -3 poc/system.py --method lp_mpc --port 8800 [--profile default]

Starts, each on its own 127.0.0.1 port (loopback; networks are *emulated* by per-source pacing,
latency and connection-setup delays; nothing here is an independent internet transfer):
  origin  - holds everything; only the edge cache talks to it (cache fill)
  cdn     - premium HTTP CDN (all segments)            price $0.040/GB
  cdn_b   - budget HTTP CDN (all segments)             price $0.010/GB, slower, one outage
  edge    - pull-through edge cache in front of origin price $0.003/GB + $0.02/GB fill on a miss
  peer_a, peer_b - authorized peers holding the segments they "watched" (subsets)
                   price $0.0003/GB (P2P service fee); peer_b goes offline mid-session;
                   peer_c is NOT authorized and serves corrupted bytes (it must never be used,
                   and if it were, chunk hashes would reject it)
and the acquisition proxy on --port, which serves the player page, the playlists, and every
media segment, acquiring the segment by HTTP Range requests from the sources with the chosen
engine (research/policies.py + research/delivery.py), verifying the SHA-256 of every 256 KiB
range against the manifest, and logging per-segment metrics to poc/logs/<method>.jsonl.
The player tells the proxy its buffer level (query parameter buf), which sets the deadline.
"""
import argparse, concurrent.futures as cf, hashlib, http.client, http.server, json, socketserver, sys, threading, time, urllib.parse
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parent; MEDIA=ROOT/'media'; LOGS=ROOT/'logs'
sys.path.insert(0,str(ROOT.parent))
from research.policies import Context, Req, HybridAware, LpMpc, CheapDeadline
from research.delivery import FixedSource, P2PHybrid

MIB=2**20; BLOCK=16384
PRICE={'cdn':.040,'cdn_b':.010,'edge':.003,'peer_a':.0003,'peer_b':.0003,'peer_c':.0003}   # USD/GB
FILL=.02
PROFILE={  # rate in MiB/s (piecewise over session seconds), first-byte latency, connection setup
 'cdn':   dict(rate=[(0,6.)],lat=.03,setup=.06),
 'cdn_b': dict(rate=[(0,2.5),(50,0.),(58,2.5)],lat=.05,setup=.10),
 'edge':  dict(rate=[(0,4.)],lat=.008,setup=.02),
 'peer_a':dict(rate=[(0,.6),(30,.25),(70,.6)],lat=.04,setup=.6),
 'peer_b':dict(rate=[(0,.5),(80,0.)],lat=.06,setup=.8),
 'peer_c':dict(rate=[(0,1.)],lat=.04,setup=.6),
}
T0=time.monotonic()
def now(): return time.monotonic()-T0
def rate_at(name,t):
    r=0.
    for k,v in PROFILE[name]['rate']:
        if t>=k: r=v
    return r

def holdings(name,man):
    segs=sorted(man['segments'])
    if name in ('cdn','cdn_b','edge','origin'): return set(segs)
    if name=='peer_a': return {s for s in segs if not s.startswith('720p') and int(s[-6:-3])%2==0}
    if name=='peer_b': return {s for s in segs if s.startswith('540p') or (s.startswith('720p') and int(s[-6:-3])<15)}
    return set(segs)                                                     # peer_c: claims everything

class Source(http.server.BaseHTTPRequestHandler):
    protocol_version='HTTP/1.1'
    def log_message(self,*a): pass
    def setup(self):
        super().setup(); time.sleep(PROFILE.get(self.server.name,{}).get('setup',0.))
    def do_GET(self):
        srv=self.server; name=srv.name; path=urllib.parse.unquote(self.path.lstrip('/'))
        if path=='have': return self._send(200,json.dumps(sorted(srv.have)).encode(),'application/json')
        if path not in srv.have: return self._send(404,b'')
        data=srv.fetch(path)
        rng=self.headers.get('Range'); a,b=0,len(data)-1
        if rng and rng.startswith('bytes='):
            x,y=rng[6:].split('-'); a=int(x); b=min(int(y),len(data)-1) if y else len(data)-1
        body=data[a:b+1]
        if name=='peer_c': body=bytes(x^0x5A for x in body)            # corrupted
        time.sleep(PROFILE.get(name,{}).get('lat',0.))
        self.send_response(206 if rng else 200); self.send_header('Content-Length',str(len(body)))
        self.send_header('Content-Type','video/mp2t'); self.end_headers()
        off=0; due=time.monotonic()
        with srv.lock: srv.active+=1
        try:
            while off<len(body):
                r=rate_at(name,now()) if name in PROFILE else 1e3
                if r<=0:
                    self.close_connection=True; return            # outage: connection dropped
                with srv.lock: share=r/max(1,srv.active)
                blk=body[off:off+BLOCK]; due=max(due,time.monotonic())+len(blk)/MIB/share
                time.sleep(max(0.,due-time.monotonic())); self.wfile.write(blk); off+=len(blk)
                with srv.lock: srv.sent+=len(blk)
        except (ConnectionError,OSError): self.close_connection=True
        finally:
            with srv.lock: srv.active-=1
    def _send(self,code,body,ctype='application/octet-stream'):
        self.send_response(code); self.send_header('Content-Length',str(len(body))); self.send_header('Content-Type',ctype); self.end_headers(); self.wfile.write(body)

class SourceServer(socketserver.ThreadingMixIn,http.server.HTTPServer):
    daemon_threads=True; allow_reuse_address=True
    def __init__(self,name,have,origin_port=None):
        super().__init__(('127.0.0.1',0),Source); self.name=name; self.have=have; self.lock=threading.Lock(); self.active=0; self.sent=0
        self.cache={}; self.pending={}; self.origin_port=origin_port; self.fill=0; self.hits=0; self.misses=0
    def fetch(self,path):
        if self.name!='edge': return (MEDIA/path).read_bytes()
        # request collapsing: concurrent misses for one object wait for a single origin fill
        with self.lock:
            if path in self.cache: self.hits+=1; return self.cache[path]
            ev=self.pending.get(path); leader=ev is None
            if leader: ev=self.pending[path]=threading.Event()
        if not leader:
            ev.wait(10)
            with self.lock: self.hits+=1; return self.cache[path]
        c=http.client.HTTPConnection('127.0.0.1',self.origin_port,timeout=10); c.request('GET','/'+path); data=c.getresponse().read(); c.close()
        with self.lock: self.cache[path]=data; self.fill+=len(data); self.misses+=1; self.pending.pop(path).set()
        return data

def start_sources(man):
    origin=SourceServer('origin',holdings('origin',man)); srvs={'origin':origin}
    for n in ('cdn','cdn_b','edge','peer_a','peer_b','peer_c'):
        srvs[n]=SourceServer(n,holdings(n,man),origin_port=origin.server_port)
    for s in srvs.values(): threading.Thread(target=s.serve_forever,kwargs={'poll_interval':.05},daemon=True).start()
    return srvs

# --- acquisition engine over real HTTP ----------------------------------------------------------------
class Pool:
    def __init__(self,port): self.port=port; self.free=[]; self.lock=threading.Lock(); self.cold=0
    def get(self):
        with self.lock:
            if self.free: return self.free.pop()
            self.cold+=1
        return http.client.HTTPConnection('127.0.0.1',self.port,timeout=10)
    def put(self,c):
        with self.lock: self.free.append(c)

def fetch_range(pool,path,a,b,expect,cancel,timeout):
    t0=time.monotonic(); c=pool.get(); got=b''; ok=False
    try:
        c.timeout=max(.2,timeout); c.request('GET','/'+path,headers={'Range':f'bytes={a}-{b}'}); r=c.getresponse()
        if r.status not in (200,206): r.read(); ok=True; return 'down',got,time.monotonic()-t0
        while len(got)<b-a+1:
            if cancel.is_set(): return 'cancelled',got,time.monotonic()-t0
            if time.monotonic()-t0>timeout: return 'timeout',got,time.monotonic()-t0
            x=r.read(min(BLOCK,b-a+1-len(got)))
            if not x: return 'dropped',got,time.monotonic()-t0
            got+=x
        ok=True
        if hashlib.sha256(got).hexdigest()!=expect: return 'corrupt',got,time.monotonic()-t0
        return 'ok',got,time.monotonic()-t0
    except Exception: return 'dropped',got,time.monotonic()-t0
    finally:
        if ok: pool.put(c)
        else: c.close()

STATUS={'ok':'ok','cancelled':'cancelled','timeout':'timeout','down':'down','dropped':'dropped','corrupt':'dropped'}

class Engine:
    def __init__(self,method,srvs,man):
        self.method=method; self.man=man; self.pools={n:Pool(s.server_port) for n,s in srvs.items() if n!='origin'}
        # discovery: ask every candidate source what it holds (authorization list excludes peer_c)
        self.authorized={'cdn','cdn_b','edge','peer_a','peer_b'}; self.have={}
        for n,p in self.pools.items():
            if n not in self.authorized: continue
            c=p.get(); c.request('GET','/have'); self.have[n]=set(json.loads(c.getresponse().read())); p.put(c)
        self.est={}; self.lock=threading.Lock(); self.edge_cached=set()
    def acquire(self,path,deadline):
        info=self.man['segments'][path]; size=info['size']; C=self.man['chunk']; n=len(info['chunks'])
        srcs=tuple(s for s in ('cdn','cdn_b','edge','peer_a','peer_b') if path in self.have.get(s,()))
        if self.method=='cdn_single': srcs=('cdn_b',)
        if self.method=='multicdn': srcs=tuple(s for s in srcs if s.startswith('cdn'))
        price={s:PRICE[s]/1024+(0. if (s!='edge' or path in self.edge_cached or self.method!='lp_mpc') else FILL/1024) for s in srcs}
        ctx=Context(srcs,price,{s:(2 if s.startswith(('cdn','edge')) else 1) for s in srcs},tuple(frozenset(srcs) for _ in range(n)),C/MIB,deadline)
        if self.method=='cdn_single': pol=FixedSource(ctx,'cdn_b')
        elif self.method=='hybrid_aware': pol=HybridAware(ctx)
        elif self.method=='p2p_hybrid': pol=P2PHybrid(ctx,'cdn_b',urgent=4.)
        elif self.method=='multicdn': pol=LpMpc(ctx,safety=1.3,degrade=1.)
        else: pol=LpMpc(ctx,safety=1.3,degrade=1.)
        for s in srcs:
            if s in self.est: pol.est[s]=self.est[s]
            elif s.startswith('peer'): pol.est[s]=.5
        pol._endgame_all=lambda *a: None; bt=pol.timeout; pol.timeout=lambda s,k,b=bt:b(s,k)*4.
        parts=[None]*n; inflight={}; nid=0; start=time.monotonic(); sent=Counter(); stats=Counter()
        with cf.ThreadPoolExecutor(max_workers=12) as ex:
            def submit(acts,t):
                nonlocal nid
                for s,i,to in acts:
                    ev=threading.Event(); a=i*C; b=min(size,(i+1)*C)-1
                    fu=ex.submit(fetch_range,self.pools[s],path,a,b,info['chunks'][i],ev,to); inflight[fu]=(Req(nid,s,i,t,to),ev); nid+=1
            acts,wake=pol.decide(0.,{}); submit(acts,0.)
            while any(p is None for p in parts):
                t=time.monotonic()-start
                if t>60: raise RuntimeError('segment acquisition exceeded 60 s')
                to=None if wake is None else max(0.,wake-t)
                fin,_=cf.wait(list(inflight),timeout=to if inflight else .025,return_when=cf.FIRST_COMPLETED) if inflight else (set(),None)
                if not inflight: time.sleep(.025)
                t=time.monotonic()-start
                for fu in fin:
                    req,ev=inflight.pop(fu); st,got,secs=fu.result(); sent[req.source]+=len(got); stats[st]+=1
                    if st=='ok' and parts[req.chunk] is None: parts[req.chunk]=got
                    share=1+sum(1 for r,_ in inflight.values() if r.source==req.source)
                    cancels=pol.on_result(t,req,STATUS[st],len(got)/MIB,secs,share,{r.id:r for r,_ in inflight.values()})
                    for _,(r,e) in list(inflight.items()):
                        if r.id in cancels: e.set()
                acts,wake=pol.decide(t,{r.id:r for r,_ in inflight.values()}); submit(acts,t)
            for _,(r,e) in inflight.items(): e.set()
        data=b''.join(parts); assert hashlib.sha256(data).hexdigest()==info['sha256']
        if 'edge' in sent and sent['edge']>0: self.edge_cached.add(path)
        with self.lock:
            for s in srcs: self.est[s]=pol.est[s]
        secs=time.monotonic()-start
        cost=sum(PRICE[s]*b/2**30 for s,b in sent.items())
        return data,dict(path=path,deadline=deadline,seconds=secs,met=secs<=deadline,bytes={s:b for s,b in sent.items()},cost_usd=cost,stats=dict(stats),size=size)

PAGE='''<!doctype html><html><head><meta charset="utf-8"><title>IDAL PoC player</title>
<script src="https://cdn.jsdelivr.net/npm/hls.js@1.5.13/dist/hls.min.js"></script></head>
<body style="font-family:sans-serif;background:#111;color:#eee"><h3>IDAL proof of concept (method: METHOD)</h3>
<video id="v" width="640" controls muted autoplay></video><pre id="log"></pre>
<script>
const v=document.getElementById('v'),log=document.getElementById('log');let t0=performance.now(),started=null,stalls=0,stallMs=0,stallAt=null,levels=[];
function buf(){const b=v.buffered;for(let i=0;i<b.length;i++){if(v.currentTime>=b.start(i)&&v.currentTime<=b.end(i))return b.end(i)-v.currentTime}return 0}
const hls=new Hls({xhrSetup:(xhr,url)=>{if(url.endsWith('.ts'))xhr.open('GET',url+'?buf='+buf().toFixed(2))}});
hls.loadSource('/media/master.m3u8');hls.attachMedia(v);
hls.on(Hls.Events.LEVEL_SWITCHED,(e,d)=>levels.push([((performance.now()-t0)/1000).toFixed(1),d.level]));
v.addEventListener('playing',()=>{if(started===null)started=(performance.now()-t0)/1000;if(stallAt!==null){stallMs+=performance.now()-stallAt;stallAt=null}});
v.addEventListener('waiting',()=>{if(started!==null){stalls++;stallAt=performance.now()}});
setInterval(()=>{const m={t:(performance.now()-t0)/1000,startup:started,stalls,stall_s:stallMs/1000,level:hls.currentLevel,levels,pos:v.currentTime,ended:v.ended};
log.textContent=JSON.stringify(m,null,1);fetch('/metrics',{method:'POST',body:JSON.stringify(m)})},1000);
</script></body></html>'''

def serve(method,port):
    man=json.loads((MEDIA/'manifest.json').read_text()); srvs=start_sources(man); eng=Engine(method,srvs,man)
    LOGS.mkdir(exist_ok=True); logf=(LOGS/f'{method}.jsonl').open('w')
    class Proxy(http.server.BaseHTTPRequestHandler):
        protocol_version='HTTP/1.1'
        def log_message(self,*a): pass
        def do_POST(self):
            body=self.rfile.read(int(self.headers.get('Content-Length',0)))
            (LOGS/f'{method}_player.json').write_bytes(body); self._send(204,b'')
        def do_GET(self):
            u=urllib.parse.urlparse(self.path); q=urllib.parse.parse_qs(u.query); path=u.path.lstrip('/')
            if path in ('','player.html'): return self._send(200,PAGE.replace('METHOD',method).encode(),'text/html')
            if path=='stats':
                return self._send(200,json.dumps({n:dict(sent=s.sent,fill=s.fill,hits=s.hits,misses=s.misses) for n,s in srvs.items()}).encode(),'application/json')
            if not path.startswith('media/'): return self._send(404,b'')
            rel=path[6:]
            if rel.endswith('.m3u8'): return self._send(200,(MEDIA/rel).read_bytes(),'application/vnd.apple.mpegurl')
            buf=float(q.get('buf',['4'])[0]); deadline=max(.5,min(buf,4.+.5*(buf-8.)))
            data,rec=eng.acquire(rel,deadline); rec['buffer']=buf; rec['t']=now()
            logf.write(json.dumps(rec)+'\n'); logf.flush()
            self._send(200,data,'video/mp2t')
        def _send(self,code,body,ctype='application/octet-stream'):
            self.send_response(code); self.send_header('Content-Length',str(len(body))); self.send_header('Content-Type',ctype)
            self.send_header('Access-Control-Allow-Origin','*'); self.end_headers(); self.wfile.write(body)
    class S(socketserver.ThreadingMixIn,http.server.HTTPServer): daemon_threads=True; allow_reuse_address=True
    httpd=S(('127.0.0.1',port),Proxy); print(f'proxy on http://127.0.0.1:{port}/ method={method}',flush=True)
    return httpd,srvs,eng

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--method',default='lp_mpc',choices=('cdn_single','multicdn','hybrid_aware','p2p_hybrid','lp_mpc')); p.add_argument('--port',type=int,default=8800)
    a=p.parse_args(); httpd,_,_=serve(a.method,a.port); httpd.serve_forever()
