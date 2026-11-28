"""Iteration 4: segment-based streaming benchmark.

A 60 s video in 2 s segments is played from a multi-source delivery network (same sources,
prices, outages, bottlenecks and real-trace dynamics as the download study, over a long
session). The player:
  - downloads one segment at a time, while the buffer is below BUFFER_MAX seconds;
  - starts playback when the first segment has arrived (startup delay = its arrival time);
  - stalls (rebuffers) whenever the next segment has not arrived when the buffer runs dry, and
    resumes as soon as it arrives. Missing a segment deadline is never free: every second past it
    is a second of frozen video.
Quality: the same buffer-based ABR (BBA-0: reservoir 4 s, cushion 8 s) for every delivery method,
over a 4-level ladder (0.5, 1, 2, 4 MiB/s, i.e. 4.2-33.6 Mbit/s). A delivery method that keeps the
buffer fuller therefore also earns higher quality. Each segment is one download for the delivery
policy: its deadline is the time until that segment is due for playback (the current buffer), its
chunks follow the trace's per-source availability (deadline rule:
SEG + 0.5 x (buffer - 10 s), capped by the buffer, floor 0.25 s, steering the buffer to 10 s), and goodput estimates and warm keep-alive
connections carry over from one segment to the next.
QoE per session (Yin et al., SIGCOMM 2015, linear form, bitrates in Mbit/s):
  QoE = sum_k q_k - MU * rebuffer_seconds - sum_k |q_k - q_(k-1)| - MU_S * startup_seconds,
  MU = MU_S = 33.6 (the top bitrate), reported per segment.
Cost: price x MiB sent (wasted bytes included) / MiB of video delivered; CDN-only ~ 1.
"""
import dataclasses, math
from .sim import simulate, context

SEG=2.; SESSION=60.; N_SEG=int(SESSION/SEG); BUFFER_MAX=20.; LADDER=(.5,1.,2.,4.); TARGET=10.
MBIT=8*1024*1024/1e6; MU=LADDER[-1]*MBIT; MU_S=MU; RESERVOIR=4.; CUSHION=8.; MIN_DEADLINE=.25

def bba(buffer_s):
    if buffer_s<=RESERVOIR: return 0
    if buffer_s>=RESERVOIR+CUSHION: return len(LADDER)-1
    return min(len(LADDER)-1,int((buffer_s-RESERVOIR)/CUSHION*len(LADDER)))

def _segment(trace,k,q,deadline):
    chunk=trace.chunk_mib; size=LADDER[q]*SEG; n=max(1,math.ceil(size/chunk-1e-9)); H=len(trace.holders)
    holders=tuple(trace.holders[(k*7919+i)%H] for i in range(n))
    return dataclasses.replace(trace,size_mib=n*chunk,n_chunks=n,deadline=deadline,holders=holders)

def play(trace,make_policy):
    """make_policy(ctx, prev_policy) -> policy for one segment. Returns session metrics."""
    t=0.; buf=0.; playing=False; startup=None; stalls=0; stall_s=0.; warm={}; prev=None
    cost=0.; sent=0.; useful=0.; quals=[]; dms=0.; decisions=0; done=0
    for k in range(N_SEG):
        if playing and buf>BUFFER_MAX:                 # wait for room in the buffer
            wait=buf-BUFFER_MAX; t+=wait; buf-=wait
        q=bba(buf if playing else 0.)
        # Segment deadline (same rule for every method): steer the buffer towards TARGET seconds.
        # At the target a segment must arrive within its own duration; above it there is slack,
        # below it the deadline tightens. Never later than the buffer itself (that would stall).
        dl=max(MIN_DEADLINE,min(buf,SEG+.5*(buf-TARGET))) if playing else SEG
        seg=_segment(trace,k,q,dl)
        if t>=trace.horizon-1: break
        pol=make_policy(context(seg),prev); r=simulate(seg,pol,t0=t,warm_init=warm)
        warm=r['warm']; prev=pol; cost+=r['cost']; sent+=r['sent_mib']; dms+=r['decide_ms']; decisions+=r['decisions']
        if not r['completed']: break
        useful+=seg.size_mib; dur=r['seconds']; quals.append(LADDER[q]*MBIT); done+=1
        if not playing:
            startup=t+dur; t+=dur; playing=True; buf=SEG
        else:
            if dur>buf: stalls+=1; stall_s+=dur-buf; buf=0.
            else: buf-=dur
            t+=dur; buf+=SEG
    complete=done==N_SEG
    if not complete:                                    # unfinished session: the rest is frozen video
        stall_s+=(N_SEG-done)*SEG; stalls+=1
    sw=sum(abs(a-b) for a,b in zip(quals[1:],quals[:-1]))
    qoe=(sum(quals)-MU*stall_s-sw-MU_S*(startup or SESSION))/N_SEG
    return dict(complete=complete,startup=startup if startup is not None else SESSION,rebuffer_s=stall_s,rebuffer_n=stalls,
                mean_mbit=sum(quals)/max(1,len(quals)),switches=sw,qoe=qoe,norm_cost=cost/max(useful,1e-9),
                waste=(sent-useful)/max(useful,1e-9),decide_ms=dms,decisions=decisions)

def carry(pol,prev):
    """Carry goodput estimates and sample history from the previous segment's policy."""
    if prev is None: return pol
    inner=getattr(prev,'inner',prev); tgt=getattr(pol,'inner',pol)
    for s in tgt.ctx.sources:
        tgt.est[s]=inner.est[s]; tgt.samples[s]=list(inner.samples[s]); tgt.oks[s]=inner.oks[s]; tgt.fails[s]=inner.fails[s]
        tgt.exposure[s]=inner.exposure[s]
        if hasattr(tgt,'mean') and hasattr(inner,'mean'): tgt.mean[s]=inner.mean[s]; tgt.var[s]=inner.var[s]
    tgt.probe=False      # sources were measured on earlier segments
    return pol
