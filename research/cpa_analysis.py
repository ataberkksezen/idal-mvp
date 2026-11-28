"""Iteration 4 analysis: download study (cpa_experiment eval rows) and streaming study.

Writes research_results_v4/<split>/report.md and summary.json. Paired bootstrap (2,000
resamples, seed 20261128) over traces; equivalence = CI lower bound of the success difference
against the baseline >= -2 pp.
"""
import json, math
from .analysis import wilson, mcnemar, Boot, pct
from .cpa_experiment import load, OUT, KAPPAS, PRIMARY, BASELINE, J, IDX

NONINF=.02
def mean(x): return sum(x)/len(x) if x else float('nan')
def med(x): s=sorted(x); return s[len(s)//2] if s else float('nan')

def _col(G,cid,k): return [r['runs'][cid][IDX[k]] for r in G]

def report(split):
    rows=load(split,'eval'); P=[]; out={}
    methods=list(rows[0]['runs'])
    groups=[('all',rows)]+[(g,[r for r in rows if r['group']==g]) for g in sorted({r['group'] for r in rows})]
    P.append(f'# Iteration 4, download study: {split}\n')
    P.append('Savings and J savings are against `hybrid_aware`; J_kappa = normalised cost + kappa x lateness/deadline. '
             'Lateness (s) is the mean on missed downloads. "dms" = decision time per download (ms).\n')
    sav=lambda a,b:1-mean(a)/mean(b); dif=lambda a,b:mean(a)-mean(b)
    for gname,G in groups:
        N=len(G); bt=Boot(N); sref=[float(x) for x in _col(G,BASELINE,'met')]; cref=_col(G,BASELINE,'cost')
        P.append(f'## {gname} ({N} traces)\n')
        P.append('| method | success [95% CI] | diff (pp) [95% CI] | cost | savings [95% CI] | J0.5 savings [95% CI] | J2 savings | late (s) | waste | dms |')
        P.append('|---|---|---|---|---|---|---|---|---|---|')
        g=out.setdefault(gname,{})
        for cid in methods:
            sm=[float(x) for x in _col(G,cid,'met')]; sc=_col(G,cid,'cost')
            jm=[J(r['runs'][cid],.5) for r in G]; jb=[J(r['runs'][BASELINE],.5) for r in G]
            j2=[J(r['runs'][cid],2.) for r in G]; j2b=[J(r['runs'][BASELINE],2.) for r in G]
            w=wilson(int(sum(sm)),N); d=dif(sm,sref); dl,dh=bt.ci(dif,sm,sref); s=sav(sc,cref); sl,sh=bt.ci(sav,sc,cref); js=sav(jm,jb); jl,jh=bt.ci(sav,jm,jb)
            late=[r['runs'][cid][IDX['sec']]-r['deadline'] for r in G if not r['runs'][cid][0]]
            g[cid]=dict(success=mean(sm),diff=d,diff_ci=(dl,dh),equivalent=dl>=-NONINF,cost=mean(sc),savings=s,savings_ci=(sl,sh),
                        J05_savings=js,J05_ci=(jl,jh),J2_savings=sav(j2,j2b),late_s=mean(late) if late else 0.,
                        waste=mean(_col(G,cid,'waste')),dms=mean(_col(G,cid,'dms')),
                        time_ratio=med([r['runs'][cid][IDX['sec']]/max(r['runs'][BASELINE][IDX['sec']],1e-6) for r in G]))
            P.append(f"| `{cid}` | {pct(mean(sm))} [{pct(w[0])}, {pct(w[1])}] | {100*d:+.1f} [{100*dl:+.1f}, {100*dh:+.1f}] | {mean(sc):.3f} | {pct(s)} [{pct(sl)}, {pct(sh)}] | "
                     f"{pct(js)} [{pct(jl)}, {pct(jh)}] | {pct(sav(j2,j2b))} | {g[cid]['late_s']:.2f} | {pct(g[cid]['waste'])} | {g[cid]['dms']:.1f} |")
        # paired increments
        P.append('\n| comparison | metric | difference [95% CI] | success diff (pp) [95% CI] |\n|---|---|---|---|')
        comps=[]; strong=json.loads((OUT/'selection.json').read_text(encoding='utf-8'))['strongest_competitor']
        for kp in KAPPAS:
            sc_=strong[str(kp)]
            comps+=[(f'rule_plain[k={kp}]',sc_,kp,'CPA rule vs strongest competitor'),
                    (f'rule_forecast[k={kp}]',f'rule_plain[k={kp}]',kp,'statistical forecast vs plain estimates'),
                    (f'ml[k={kp}]',f'rule_plain[k={kp}]',kp,'ML (Q-model) vs CPA rule'),
                    (f'ml[k={kp}]',sc_,kp,'ML vs strongest competitor'),
                    ('risk_switch_v3',sc_,kp,'iteration-3 risk_switch vs strongest competitor')]
            if 'hindsight_switching' in methods: comps+=[('hindsight_switching',sc_,kp,'hindsight switching (foresight) vs strongest competitor'),('hindsight_fixed',sc_,kp,'hindsight fixed action (foresight) vs strongest competitor')]
        comps.append(('lp_mpc+giveup','lp_mpc',0.,'give-up rule on lp_mpc'))
        comps.append(('hybrid_aware+giveup','hybrid_aware',0.,'give-up rule on hybrid_aware'))
        inc=g.setdefault('_increments',{})
        for a,b,kp,label in comps:
            if a not in methods or b not in methods: continue
            ja=[J(r['runs'][a],kp) for r in G]; jb=[J(r['runs'][b],kp) for r in G]
            sa=[float(x) for x in _col(G,a,'met')]; sb=[float(x) for x in _col(G,b,'met')]
            v=sav(ja,jb); lo,hi=bt.ci(sav,ja,jb); d=dif(sa,sb); dl,dh=bt.ci(dif,sa,sb)
            inc[f'{label} [kappa={kp}] {a} vs {b}']=dict(J_savings=v,ci=(lo,hi),diff=d,diff_ci=(dl,dh))
            P.append(f'| {label}: `{a}` vs `{b}` | J{kp} savings | {pct(v)} [{pct(lo)}, {pct(hi)}] | {100*d:+.1f} [{100*dl:+.1f}, {100*dh:+.1f}] |')
        if 'oracle' in G[0]:
            def fo(o,k): return None if o.get(k) in ('',None) else float(o[k])
            lb=[];bk=[]
            for r,s in zip(G,sref):
                o=r['oracle']; dep=[(v[0],v[1]) for k2,v in r['runs'].items()]
                if o.get('approx') not in ('',None): dep.append((o['approx_met'] in (True,'True'),float(o['approx'])))
                if o.get('exact_status')=='optimal': dep.append((True,float(o['exact'])))
                if s: lb.append(fo(o,'lp_lb') if o['lp_status']=='optimal' else fo(o,'lp_lb_nodeadline')); bk.append(min(c for m,c in dep if m))
                else: lb.append(fo(o,'lp_lb_nodeadline')); bk.append(min(c for _,c in dep))
            for name,col in (('fluid LP lower bound (no schedule, any chunking, saves more)',lb),('best known schedule (foresight)',bk)):
                lo,hi=bt.ci(sav,col,cref); P.append(f'\nCost ceiling at the baseline\'s per-trace outcome, {name}: {pct(sav(col,cref))} [{pct(lo)}, {pct(hi)}]')
            g['_ceilings']=dict(lp=sav(lb,cref),best_known=sav(bk,cref))
        P.append('')
    acts={}
    for r in rows:
        for kp,h in r.get('ml_actions',{}).items():
            for a in h: acts.setdefault(kp,{}).setdefault(a,0); acts[kp][a]+=1
    P.append('## ML action usage (decisions, all traces)\n\n'+'\n'.join(f'- kappa={kp}: '+', '.join(f'{a} {n}' for a,n in sorted(v.items(),key=lambda z:-z[1])) for kp,v in acts.items())+'\n')
    (OUT/split/'report.md').write_text('\n'.join(P)+'\n',encoding='utf-8')
    (OUT/split/'summary.json').write_text(json.dumps(out,indent=1,default=float)+'\n',encoding='utf-8')
    print('wrote',OUT/split/'report.md')
