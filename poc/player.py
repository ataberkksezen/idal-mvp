"""Scripted HLS player for the proof of concept (real HTTP, real segments, real time).

    py -3 poc/player.py --methods cdn_single multicdn p2p_hybrid hybrid_aware lp_mpc --repeats 2

For each method: starts poc/system.py's sources and proxy in-process (loopback, emulated
networks), plays the 120 s test stream with BBA-0 (or --fixed <rendition>) and a 20 s buffer
cap, in real time, and records startup delay, stalls, rendition, bytes per source, cost and
integrity (every chunk and segment SHA-256 checked by the proxy; the player re-checks each
segment). Writes poc/results.json.
"""
import argparse, hashlib, http.client, json, re, sys, threading, time
from pathlib import Path
ROOT=Path(__file__).resolve().parent; sys.path.insert(0,str(ROOT))
import system as S

def play(method,port,fixed=None,cap=20.):
    httpd,srvs,eng=S.serve(method,port); th=threading.Thread(target=httpd.serve_forever,daemon=True); th.start()
    man=json.loads((S.MEDIA/'manifest.json').read_text())
    S.T0=time.monotonic()                          # restart the source profiles' clock for this run
    rend=['360p','540p','720p']; rates=[.8,1.6,3.2]; seg_s=4.
    n=len([k for k in man['segments'] if k.startswith('720p')])
    c=http.client.HTTPConnection('127.0.0.1',port,timeout=120)
    c.request('GET','/media/master.m3u8'); c.getresponse().read()
    t0=time.monotonic(); buf=0.; playing=False; startup=None; stalls=0; stall_s=0.; q=[]; ok=0; recs=[]
    for k in range(n):
        if playing and buf>cap-seg_s:
            w=buf-(cap-seg_s); time.sleep(w); buf-=w
        if fixed is not None: r=rend.index(fixed)
        else:
            res,cush=4.,8.; b=buf if playing else 0.
            r=0 if b<=res else (2 if b>=res+cush else (1 if b<res+cush/2 else 2))
        path=f'{rend[r]}/seg{k:03d}.ts'; t=time.monotonic()
        c.request('GET',f'/media/{path}?buf={buf if playing else 2.:.2f}'); data=c.getresponse().read(); dur=time.monotonic()-t
        ok+=hashlib.sha256(data).hexdigest()==man['segments'][path]['sha256']; q.append(rates[r])
        if not playing: startup=time.monotonic()-t0; playing=True; buf=seg_s
        else:
            if dur>buf: stalls+=1; stall_s+=dur-buf; buf=0.
            else: buf-=dur
            buf+=seg_s
    httpd.shutdown(); time.sleep(.2)
    logs=[json.loads(l) for l in (S.LOGS/f'{method}.jsonl').read_text().splitlines() if l.strip()]
    by={}
    for L in logs:
        for s,b in L['bytes'].items(): by[s]=by.get(s,0)+b
    fill=srvs['edge'].fill; cost=sum(L['cost_usd'] for L in logs)+fill/2**30*S.FILL
    played=sum(man['segments'][L['path']]['size'] for L in logs)
    for s in srvs.values(): s.shutdown()
    return dict(method=method,fixed=fixed,startup=startup,stalls=stalls,stall_s=stall_s,mean_mbit=sum(q)/len(q),segments=n,
                integrity=ok/n,bytes=by,edge_fill=fill,cost_usd=cost,cost_per_gb=cost/(played/2**30),played_mib=played/2**20,
                deadline_met=sum(L['met'] for L in logs)/len(logs),peer_c_bytes=by.get('peer_c',0),
                cdn_share=(by.get('cdn',0)+by.get('cdn_b',0))/max(1,sum(by.values())),wall_s=time.monotonic()-t0)

def main():
    p=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--methods',nargs='+',default=['cdn_single','multicdn','p2p_hybrid','hybrid_aware','lp_mpc'])
    p.add_argument('--repeats',type=int,default=1); p.add_argument('--fixed'); p.add_argument('--port',type=int,default=8810)
    a=p.parse_args(); out=[]
    for rep in range(a.repeats):
        for k,m in enumerate(a.methods):
            r=play(m,a.port+rep*20+k,a.fixed); r['repeat']=rep; out.append(r)
            print(json.dumps({x:(round(y,4) if isinstance(y,float) else y) for x,y in r.items() if x!='bytes'}),flush=True)
    f=ROOT/('results.json' if not a.fixed else f'results_fixed_{a.fixed}.json')
    prev=json.loads(f.read_text()) if f.exists() else []
    f.write_text(json.dumps(prev+out,indent=1))

if __name__=='__main__': main()
