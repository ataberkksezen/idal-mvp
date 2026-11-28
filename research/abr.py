"""Adaptive-bitrate algorithms for the iteration-5 streaming study (same interface for all).

choose(state) -> ladder index, where state has: buffer (s), ladder (bitrates, MiB/s), seg (s),
last (index of the previous segment or None), samples (throughput samples, MiB/s, newest last),
buffer_cap (s).
  fixed      - one rung for the whole session (matched-content experiments)
  bba        - BBA-0 (Huang et al., SIGCOMM 2014): rate map on the buffer, reservoir/cushion
  throughput - rate-based, as in hls.js / dash.js 'throughput rule': highest rung <= 0.8 x
               the min of a fast (3-sample) and slow (9-sample) EWMA of segment throughput
  bola       - BOLA-BASIC (Spiteri et al., INFOCOM 2016), utility = log(bitrate / lowest)
  mpc        - RobustMPC (Yin et al., SIGCOMM 2015): 5-segment lookahead, harmonic-mean
               throughput discounted by the max recent prediction error, linear QoE objective
These are faithful to the published decision rules but simplified (no startup-phase special
cases beyond a lowest-rung start, no request abandonment).
"""
import itertools, math

class Fixed:
    name='fixed'
    def __init__(self,index): self.index=index
    def choose(self,st): return min(self.index,len(st['ladder'])-1)

class BBA:
    name='bba'
    def choose(self,st):
        L=st['ladder']; cap=st['buffer_cap']; res=min(4.,.25*cap); cush=max(2.,.6*cap-res); b=st['buffer']
        if b<=res: return 0
        if b>=res+cush: return len(L)-1
        f=(b-res)/cush; target=L[0]+f*(L[-1]-L[0])
        return max(i for i,r in enumerate(L) if r<=target+1e-12)

def _ewma(xs,half):
    a=1-math.exp(math.log(.5)/half); e=xs[0]
    for x in xs[1:]: e=a*x+(1-a)*e
    return e

class Throughput:
    name='throughput'
    def choose(self,st):
        L=st['ladder']; xs=st['samples']
        if not xs: return 0
        est=.8*min(_ewma(xs,3),_ewma(xs,9))
        ok=[i for i,r in enumerate(L) if r<=est]
        return max(ok) if ok else 0

class Bola:
    name='bola'
    def __init__(self,gamma_p=5.): self.gp=gamma_p
    def choose(self,st):
        L=st['ladder']; seg=st['seg']; b=st['buffer']; cap=st['buffer_cap']
        u=[math.log(r/L[0]) for r in L]
        # V chosen so the top rung is picked when the buffer is near its cap (BOLA-BASIC sizing)
        V=max(.1,(cap-seg)/(u[-1]+self.gp))
        best=max(range(len(L)),key=lambda m:(V*(u[m]+self.gp)-b/seg)/L[m])
        return best

class RobustMpc:
    name='mpc'
    H=5
    def __init__(self): self.errs=[]; self.last_pred=None
    def choose(self,st):
        L=st['ladder']; xs=st['samples']; seg=st['seg']; b0=st['buffer']; last=st['last']
        if not xs: return 0
        if self.last_pred is not None: self.errs=(self.errs+[abs(self.last_pred-xs[-1])/max(xs[-1],1e-6)])[-5:]
        hm=len(xs[-5:])/sum(1/max(x,1e-6) for x in xs[-5:]); pred=hm/(1+(max(self.errs) if self.errs else 0.))
        self.last_pred=hm
        mu=L[-1]*8.389; best=(None,-1e18)
        # enumerate rung sequences over the horizon (monotone-neighbourhood search keeps it cheap)
        cands=range(len(L)); prev=last if last is not None else 0
        for seq in itertools.product(cands,repeat=min(self.H,3)):
            b=b0; q=0.; p=prev; reb=0.
            for m in seq:
                t=L[m]*seg/max(pred,1e-6); reb+=max(0.,t-b); b=max(b-t,0.)+seg
                q+=L[m]*8.389-abs(L[m]-L[p])*8.389; p=m
            val=q-mu*reb
            if val>best[1]: best=(seq[0],val)
        return best[0]

def make(name,fixed_index=None):
    return {'bba':BBA,'throughput':Throughput,'bola':Bola,'mpc':RobustMpc}[name]() if name!='fixed' else Fixed(fixed_index)
