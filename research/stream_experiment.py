"""Iteration 4 streaming benchmark runner (research/streaming.py).

    py -3 -m research.stream_experiment --split dev
    py -3 -m research.stream_experiment --split final --final     (needs PREREGISTRATION_V4.md)
    py -3 -m research.stream_experiment --report final

No streaming-specific tuning: every controller is the one frozen from the download study.
Sessions use fresh seed strings (v4sdev, v4sfinal) with a 90 s event span, and real-trace
sessions draw from the dev / final file pools.
"""
import argparse, gzip, json, multiprocessing as mp, os, time
from pathlib import Path
from .traces_v2 import make_trace_v2, TRAIN_FAMILIES, HELDOUT_FAMILIES
from .real_traces import make_real_trace
from .policies import make_policy_v4
from .streaming import play, carry, SESSION
from .cpa import Cpa, RuleController
from .cpa_experiment import COMP, OUT, PREREG, build_ml
from .analysis import Boot, pct

SPAN=SESSION+30.
def items(split):
    n,nr,nh={'dev':(6,80,0),'final':(12,160,24)}[split]
    out=[('synth','v4s'+split,f,i,'stream_iid') for f in TRAIN_FAMILIES for i in range(n)]
    out+=[('real',split,'real',i,'stream_real') for i in range(nr)]
    out+=[('synth','v4s'+split,f,i,'stream_heldout_family') for f in HELDOUT_FAMILIES for i in range(nh)]
    return out

def make(it):
    kind,sp,fam,i,_=it
    return make_real_trace(sp,i,span=SPAN) if kind=='real' else make_trace_v2(sp,fam,i,'base',span=SPAN)

def methods():
    sel=json.loads((OUT/'selection.json').read_text(encoding='utf-8')); ml=json.loads((OUT/'qmodel.json').read_text(encoding='utf-8'))
    m={'cdn_only':lambda c,p:carry(make_policy_v4('cdn_only',c),p)}
    for k,(f,kw) in COMP.items():
        m[k]=(lambda f,kw:lambda c,p:carry(make_policy_v4(f,c,**kw),p))(f,kw)
        m[k+'+giveup']=(lambda f,kw:lambda c,p:carry(make_policy_v4(f,c,giveup=True,**kw),p))(f,kw)
    for kp in (.5,2.):
        rk=sel['rules'][f'rule_plain[k={kp}]']
        m[f'rule_plain[k={kp}]']=(lambda rk:lambda c,p:carry(Cpa(c,controller=RuleController(**rk)),p))(rk)
        m[f'ml[k={kp}]']=(lambda kp:lambda c,p:carry(Cpa(c,controller=build_ml(ml,kp)),p))(kp)
    return m

def work(it):
    tr=make(it); return dict(trace=str(tr.seed),group=it[-1],family=tr.family,runs={k:play(tr,f) for k,f in methods().items()})

def run(split,final,workers):
    if split=='final' and (not final or not PREREG.exists()): raise SystemExit('final needs --final and PREREGISTRATION_V4.md')
    os.environ['PYTHONHASHSEED']='0'; out=OUT/('stream_'+split); out.mkdir(parents=True,exist_ok=True); t0=time.time(); rows=[]
    with mp.Pool(workers) as pool:
        for k,r in enumerate(pool.imap_unordered(work,items(split),chunksize=1)):
            rows.append(r)
            if (k+1)%100==0: print(f'{k+1} sessions {time.time()-t0:.0f}s',flush=True)
    rows.sort(key=lambda d:d['trace'])
    with gzip.open(out/'sessions.jsonl.gz','wt',encoding='utf-8') as fh:
        for r in rows: fh.write(json.dumps(r)+'\n')
    print(f'{len(rows)} sessions in {time.time()-t0:.0f}s'); report(split)

def report(split):
    out=OUT/('stream_'+split)
    with gzip.open(out/'sessions.jsonl.gz','rt',encoding='utf-8') as fh: rows=[json.loads(l) for l in fh]
    mean=lambda x:sum(x)/len(x); sav=lambda a,b:1-mean(a)/mean(b); dif=lambda a,b:mean(a)-mean(b)
    P=[f'# Iteration 4, streaming study: {split}\n','Cost savings and differences are against `hybrid_aware` on the same sessions. '
       'Rebuffer = seconds of frozen video per session; QoE per segment (Yin et al. linear form, Mbit/s units).\n']
    summ={}
    for gname,G in [('all',rows)]+[(g,[r for r in rows if r['group']==g]) for g in sorted({r['group'] for r in rows})]:
        N=len(G); bt=Boot(N); B='hybrid_aware'; cb=[r['runs'][B]['norm_cost'] for r in G]
        P.append(f'## {gname} ({N} sessions)\n\n| method | cost | savings [95% CI] | startup (s) | rebuffer s/session [diff 95% CI] | rebuffer events | sessions with stall | mean Mbit/s | QoE [diff 95% CI] | waste | ms/session |')
        P.append('|---|---|---|---|---|---|---|---|---|---|---|')
        for m in G[0]['runs']:
            c=[r['runs'][m]['norm_cost'] for r in G]; rb=[r['runs'][m]['rebuffer_s'] for r in G]; rbb=[r['runs'][B]['rebuffer_s'] for r in G]
            q=[r['runs'][m]['qoe'] for r in G]; qb=[r['runs'][B]['qoe'] for r in G]
            lo,hi=bt.ci(sav,c,cb); rl,rh=bt.ci(dif,rb,rbb); ql,qh=bt.ci(dif,q,qb)
            summ.setdefault(gname,{})[m]=dict(cost=mean(c),savings=sav(c,cb),savings_ci=(lo,hi),rebuffer=mean(rb),rebuffer_diff_ci=(rl,rh),qoe=mean(q),qoe_diff_ci=(ql,qh),
                startup=mean([r['runs'][m]['startup'] for r in G]),stall_share=mean([float(r['runs'][m]['rebuffer_s']>0) for r in G]),mbit=mean([r['runs'][m]['mean_mbit'] for r in G]))
            P.append(f"| `{m}` | {mean(c):.3f} | {pct(sav(c,cb))} [{pct(lo)}, {pct(hi)}] | {mean([r['runs'][m]['startup'] for r in G]):.2f} | {mean(rb):.2f} [{dif(rb,rbb):+.2f}: {rl:+.2f}, {rh:+.2f}] | "
                     f"{mean([r['runs'][m]['rebuffer_n'] for r in G]):.2f} | {pct(summ[gname][m]['stall_share'])} | {summ[gname][m]['mbit']:.1f} | {mean(q):.2f} [{dif(q,qb):+.2f}: {ql:+.2f}, {qh:+.2f}] | "
                     f"{pct(mean([r['runs'][m]['waste'] for r in G]))} | {mean([r['runs'][m]['decide_ms'] for r in G]):.0f} |")
        P.append('')
    (out/'report.md').write_text('\n'.join(P)+'\n',encoding='utf-8'); (out/'summary.json').write_text(json.dumps(summ,indent=1)+'\n',encoding='utf-8')
    print('wrote',out/'report.md')

def main():
    p=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--split',choices=('dev','final')); p.add_argument('--final',action='store_true'); p.add_argument('--report')
    p.add_argument('--workers',type=int,default=max(1,mp.cpu_count()-1)); a=p.parse_args()
    if a.split: run(a.split,a.final,a.workers)
    if a.report: report(a.report)

if __name__=='__main__': main()
