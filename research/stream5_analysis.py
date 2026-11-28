"""Iteration 5 pre-registered analysis of the population streaming study.

    py -3 -m research.stream5_analysis --split final --primary idal_lean

Reads research_results_v5/<split>/workloads.json. Every statistic is a ratio of sums over
viewer sessions; confidence intervals come from a cluster bootstrap over workloads (viewers in
one workload share caches, peers and network traces), 2,000 resamples, seed 20261128.
Non-inferiority margins (PREREGISTRATION_V5.md): mean startup <= reference + 0.25 s; rebuffer
ratio <= reference + 0.10 pp; mean bitrate >= reference - 2%; mean QoE >= reference - 0.5.
A margin is met when the 95% CI bound on the difference lies inside it.
"""
import argparse, json, random
from pathlib import Path
from .population import SEG

OUT=Path(__file__).resolve().parent.parent/'research_results_v5'
MARGIN=dict(startup=.25,rebuffer=.001,mbit=-.02,qoe=-.5)
FIXED_COST=(50e3,250e3,1e6)        # USD/year integration + operation (assumption range)

def load(split):
    A=json.loads((OUT/split/'workloads.json').read_text()); by={}
    for a in A: by.setdefault(a['method'],{})[a['workload']]=a
    return by

class Stats:
    def __init__(self,by,ids):
        self.by=by; self.ids=ids; r=random.Random(20261128); self.boot=[[r.choice(ids) for _ in ids] for _ in range(2000)]
    def tot(self,m,k,W): return sum(self.by[m][w].get(k,0.) for w in W)
    def cpg(self,m,W): return (self.tot(m,'cost_usd',W)+self.tot(m,'storage_usd',W))/max(self.tot(m,'played_mib',W),1e-9)*1024
    def cdn_gb(self,m,W): return sum(self.tot(m,k,W) for k in ('mib_cdn_premium','mib_cdn_mid','mib_cdn_budget'))/1024
    def metric(self,m,W,k):
        seg=self.tot(m,'segments',W); vw=self.tot(m,'viewers',W)
        return {'cost':self.cpg(m,W),'startup':self.tot(m,'startup_sum',W)/max(vw,1),'rebuffer':self.tot(m,'stall_s',W)/max(seg*SEG,1e-9),
                'mbit':self.tot(m,'mbit_seg',W)/max(seg,1),'qoe':self.tot(m,'qoe_sum',W)/max(vw,1),
                'cdn_share':self.cdn_gb(m,W)*1024/max(self.tot(m,'played_mib',W),1e-9),
                'ms_seg':self.tot(m,'decide_ms',W)/max(seg,1)}[k]
    def ci(self,f):
        v=sorted(f(W) for W in self.boot); return (v[50],v[1949])
    def compare(self,a,b):
        I=self.ids; out={}
        sav=lambda W:1-self.cpg(a,W)/self.cpg(b,W); out['savings']=(sav(I),self.ci(sav))
        cdn=lambda W:1-self.cdn_gb(a,W)/max(self.cdn_gb(b,W),1e-12); out['cdn_reduction']=(cdn(I),self.ci(cdn))
        for k in ('startup','rebuffer','qoe'):
            f=lambda W,k=k:self.metric(a,W,k)-self.metric(b,W,k); out[k]=(f(I),self.ci(f))
        f=lambda W:self.metric(a,W,'mbit')/self.metric(b,W,'mbit')-1; out['mbit']=(f(I),self.ci(f))
        ni=dict(startup=out['startup'][1][1]<=MARGIN['startup'],rebuffer=out['rebuffer'][1][1]<=MARGIN['rebuffer'],
                mbit=out['mbit'][1][0]>=MARGIN['mbit'],qoe=out['qoe'][1][0]>=MARGIN['qoe'])
        out['non_inferior']=ni; out['service_equivalent']=all(ni.values())
        return out

def fmt(x,pct=False,d=2):
    v,(lo,hi)=x
    return (f'{100*v:+.1f}% [{100*lo:+.1f}, {100*hi:+.1f}]' if pct else f'{v:+.{d}f} [{lo:+.{d}f}, {hi:+.{d}f}]')

def report(split,primary):
    by=load(split); ids=sorted(by['hybrid_aware']); S=Stats(by,ids); P=[]; summ={}
    P.append(f'# Iteration 5 pre-registered comparisons ({split}, {len(ids)} workloads; primary IDAL = `{primary}`)\n')
    P.append('Savings = 1 - cost per delivered GB / reference (all costs: CDN/edge/peer traffic, cache fill, prefetch, storage, P2P fee, signalling). '
             'CDN reduction = 1 - CDN GB / reference CDN GB. Differences are method minus reference. NI = non-inferiority margin met (startup +0.25 s, rebuffer +0.10 pp, bitrate -2%, QoE -0.5).\n')
    def table(title,pairs):
        P.append(f'## {title}\n\n| comparison | savings [95% CI] | CDN traffic reduction | startup diff (s) | rebuffer diff (pp) | bitrate diff | QoE diff | NI startup/rebuffer/bitrate/QoE | service-equivalent |')
        P.append('|---|---|---|---|---|---|---|---|---|')
        for a,b in pairs:
            if a not in by or b not in by: continue
            c=S.compare(a,b); summ[f'{a} vs {b}']=c; ni=c['non_inferior']
            rb=(100*c['rebuffer'][0],(100*c['rebuffer'][1][0],100*c['rebuffer'][1][1]))
            P.append(f"| `{a}` vs `{b}` | {fmt(c['savings'],True)} | {fmt(c['cdn_reduction'],True)} | {fmt(c['startup'])} | {fmt(rb)} | {fmt(c['mbit'],True)} | {fmt(c['qoe'])} | "
                     f"{'/'.join('Y' if ni[k] else 'n' for k in ('startup','rebuffer','mbit','qoe'))} | {'**yes**' if c['service_equivalent'] else 'no'} |")
        P.append('')
    conv=('cdn_single','multicdn_perf','multicdn_cost','p2p_hybrid','p2p_edge_hybrid','edge_first','edge_first+lfu','edge_first+gdsf','cheap_deadline')
    table('1. IDAL against hybrid delivery (the ~30% reproduction question)',[(primary,'hybrid_aware'),('idal','hybrid_aware'),('idal_lean','hybrid_aware')])
    table('2. IDAL against strong conventional delivery',[(primary,c) for c in conv])
    table('3. Matched content (fixed rendition for every method)',[('fixed:idal_lean',f'fixed:{c}') for c in ('hybrid_aware','cdn_single','edge_first','p2p_hybrid')])
    table('4. Component increments (each lean variant against `idal_lean`; positive savings = the variant is cheaper)',
          [(c,'idal_lean') for c in ('lean-no_edge','lean-no_peers','lean-naive_edge_price','lean-random_peers','lean+lfu','lean+gdsf','lean+prefetch',
                                     'lean+adaptive_chunk','lean+coding','lean+multi_interface','lean+receiver_aware','idal')])
    table('5. Source availability vs scheduling',[('hybrid_aware','hybrid_cdn_only'),('lp_cdn_only','hybrid_cdn_only'),('idal','hybrid_aware'),
                                                   ('lp_cdn_only','cdn_single'),('multicdn_cost','cdn_single'),('edge_first+gdsf','edge_first'),('edge_first+lfu','edge_first')])
    table('6. Robustness to the ABR algorithm (same ABR on both sides)',[(f'{a}:idal_lean',f'{a}:cdn_single') for a in ('throughput','bola','mpc')]+[('idal_lean','cdn_single')])
    # by scenario and by CDN price tier, point estimates against the best conventional method per subgroup
    P.append('## 7. Where savings exist (point estimates; best conventional = cheapest of the conventional methods in that subgroup)\n')
    P.append('| subgroup | workloads | best conventional ($/GB) | idal_lean $/GB | idal_lean vs best conventional | idal_lean vs hybrid_aware | rebuffer diff vs best conventional (pp) |\n|---|---|---|---|---|---|---|')
    groups=[('scenario',sc,[w for w in ids if by['hybrid_aware'][w]['scenario']==sc]) for sc in sorted({by['hybrid_aware'][w]['scenario'] for w in ids})]
    groups+=[('CDN volume tier',t,[w for w in ids if by['hybrid_aware'][w]['tier']==t]) for t in sorted({by['hybrid_aware'][w]['tier'] for w in ids})]
    groups+=[('origin egress $/GB',o,[w for w in ids if by['hybrid_aware'][w]['origin']==o]) for o in sorted({by['hybrid_aware'][w]['origin'] for w in ids})]
    for kind,val,W in groups:
        if not W: continue
        best=min(conv,key=lambda c:S.cpg(c,W)); cb=S.cpg(best,W); ci_=S.cpg('idal_lean',W)
        P.append(f"| {kind} = {val} | {len(W)} | `{best}` {cb:.5f} | {ci_:.5f} | {100*(1-ci_/cb):+.1f}% | {100*(1-ci_/S.cpg('hybrid_aware',W)):+.1f}% | "
                 f"{100*(S.metric('idal_lean',W,'rebuffer')-S.metric(best,W,'rebuffer')):+.2f} |")
    P.append('')
    # economics: break-even volumes
    P.append('## 8. Economics: annual delivery volume needed to recover integration and operating costs\n')
    P.append('| reference | savings per delivered GB (USD) [95% CI] | break-even at $50k/yr | at $250k/yr | at $1M/yr |\n|---|---|---|---|---|')
    for ref in ('hybrid_aware','cdn_single','edge_first','p2p_hybrid'):
        d=lambda W,ref=ref:S.cpg(ref,W)-S.cpg(primary,W); v=d(ids); lo,hi=S.ci(d)
        cells=[('never (no savings)' if v<=0 else f'{F/v/1e6:,.1f} PB/yr') for F in FIXED_COST]
        P.append(f'| `{ref}` | {v:.5f} [{lo:.5f}, {hi:.5f}] | '+' | '.join(cells)+' |')
    P.append('')
    P.append('## 9. Overhead\n\n| method | decision ms per segment | CDN share of delivered bytes |\n|---|---|---|')
    for m in ('cdn_single','edge_first','p2p_hybrid','hybrid_aware','cheap_deadline','idal','idal_lean','lean+coding','lean+multi_interface'):
        if m in by: P.append(f"| `{m}` | {S.metric(m,ids,'ms_seg'):.2f} | {100*S.metric(m,ids,'cdn_share'):.0f}% |")
    (OUT/split/'preregistered.md').write_text('\n'.join(P)+'\n',encoding='utf-8')
    (OUT/split/'preregistered.json').write_text(json.dumps(summ,indent=1,default=str)+'\n',encoding='utf-8')
    print('wrote',OUT/split/'preregistered.md')

def main():
    p=argparse.ArgumentParser(); p.add_argument('--split',required=True); p.add_argument('--primary',default='idal_lean'); a=p.parse_args()
    report(a.split,a.primary)

if __name__=='__main__': main()
