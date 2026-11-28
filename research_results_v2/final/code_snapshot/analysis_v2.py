"""Analysis for the v2 study. Selections use train only; reports cover any evaluation split,
overall and per held-out group (final_iid, final_heldout_family, final_extended_range).

    py -3 -m research.analysis_v2 --select            # train -> research_results_v2/selection.json
    py -3 -m research.analysis_v2 --evaluate dev
    py -3 -m research.analysis_v2 --evaluate final
"""
import argparse, csv, json, math, statistics
from collections import defaultdict
from pathlib import Path
from .analysis import wilson, mcnemar, Boot, oracle_frontier, at_reliability, svg_frontier, pct, num, mean, B

OUT=Path(__file__).resolve().parent.parent/'research_results_v2'
BASELINE='hybrid_aware'
CONVENTIONAL={'cdn_only','hybrid_all','hybrid_aware','cheap_first','cheap_deadline'}
OFFSETS=(0.,.02,.05)
NONINF=.02; TARGET=.30; THRESHOLDS=(.10,.20,.30,.40,.50)

def f(x): return None if x in ('',None) else float(x)

def load(split):
    d=OUT/split
    rd=lambda n:list(csv.DictReader((d/n).open()))
    runs=defaultdict(dict); meta={}
    for r in rd('runs.csv'):
        runs[r['config']][r['trace']]=dict(met=r['deadline_met']=='True',cost=float(r['norm_cost']),sec=float(r['seconds']),
            waste=float(r['wasted_mib']),dms=float(r['decide_ms']),dec=int(r['decisions']),cold=int(r['cold_connections']))
        meta[r['config']]=(r['kind'],r['cfamily'])
    oracle={r['seed']:r for r in rd('oracle.csv')}; traces={r['trace']:r for r in rd('traces.csv')}
    return runs,meta,oracle,traces,sorted(traces)

def per_trace_oracle(runs,meta,oracle,ids):
    out={}
    for t in ids:
        o=oracle[t]; met=[]; allc=[f(o['approx'])]; secs=[f(o['fastest_seconds'])]
        for c,v in runs.items():
            if meta[c][0]=='ablation': continue
            x=v[t]; allc.append(x['cost']); secs.append(x['sec'])
            if x['met']: met.append(x['cost'])
        if o['approx_met']=='True': met.append(f(o['approx']))
        if o['exact_status']=='optimal': met.append(f(o['exact'])); allc.append(f(o['exact']))
        out[t]=dict(lb_d=f(o['lp_lb']) if o['lp_status']=='optimal' else None,lb_nd=f(o['lp_lb_nodeadline']),
                    bk_d=min(met) if met else None,bk_nd=min(allc),t_lb=f(o['min_time_lb']),t_bk=min(secs),exact=o['exact_status'])
    return out

def select():
    runs,meta,oracle,traces,ids=load('train'); N=len(ids)
    st={c:(sum(runs[c][t]['met'] for t in ids)/N,mean([runs[c][t]['cost'] for t in ids])) for c in runs if meta[c][0]!='ablation'}
    R=st[BASELINE][0]; sel={}; conv={}
    fams=sorted({meta[c][1] for c in st})
    for off in OFFSETS:
        k=f'{off:.2f}'; tgt=R-off
        sel[k]={fm:min([c for c in st if meta[c][1]==fm and st[c][0]>=tgt-1e-12],key=lambda c:st[c][1],default=None) for fm in fams}
        conv[k]=min([c for c in st if meta[c][1] in CONVENTIONAL and meta[c][0]=='deployable' and st[c][0]>=tgt-1e-12],key=lambda c:st[c][1],default=None)
        best=min([c for c in st if meta[c][0]=='deployable' and st[c][0]>=tgt-1e-12],key=lambda c:st[c][1],default=None)
        sel[k]['_best_deployable']=best
    doc=dict(selected_on='train',baseline=BASELINE,baseline_success=R,baseline_cost=st[BASELINE][1],targets={f'{o:.2f}':R-o for o in OFFSETS},
             selection=sel,strongest_conventional=conv,train_stats={c:dict(success=round(v[0],4),cost=round(v[1],4)) for c,v in sorted(st.items())})
    (OUT/'selection.json').write_text(json.dumps(doc,indent=2)+'\n',encoding='utf-8'); return doc

def section(P,title,runs,meta,po,ids,sel,boot_seed_n,full=True):
    N=len(ids); bt=Boot(N)
    S={c:[runs[c][t]['met'] for t in ids] for c in runs}; C={c:[runs[c][t]['cost'] for t in ids] for c in runs}
    sref=S[BASELINE]; cref=C[BASELINE]; Rref=mean(sref); Cref=mean(cref)
    sav=lambda a,b:1-mean(a)/mean(b); dif=lambda a,b:mean(a)-mean(b)
    lb_d=[po[t]['lb_d'] for t in ids]; lb_nd=[po[t]['lb_nd'] for t in ids]; bk_d=[po[t]['bk_d'] for t in ids]; bk_nd=[po[t]['bk_nd'] for t in ids]
    out={}
    P(f'## {title} ({N} traces)\n')
    lpF=sum(x is not None for x in lb_d); bkF=sum(x is not None for x in bk_d)
    ex=[t for t in ids if po[t]['exact']!='not_applicable']; exF=sum(po[t]['exact']=='optimal' for t in ex)
    P('**Maximum feasible deadline reliability**\n\n| quantity | rate | 95% CI |\n|---|---|---|')
    for name,k,n in (('upper bound (fluid LP feasible)',lpF,N),('lower bound (feasible schedule known)',bkF,N),(f'exact, exact-class subset ({len(ex)} traces)',exF,len(ex)),(f'baseline `{BASELINE}`',sum(sref),N)):
        w=wilson(k,n) if n else (0,0); P(f'| {name} | {pct(k/n if n else None)} | {pct(w[0])}–{pct(w[1])} |')
    feas=[i for i,x in enumerate(bk_d) if x is not None]
    out['reliability']=dict(lp=lpF/N,known=bkF/N,baseline=Rref)
    # savings ceiling
    same_lb=[(lb_d[i] if sref[i] else lb_nd[i]) for i in range(N)]; same_bk=[(bk_d[i] if sref[i] else bk_nd[i]) for i in range(N)]
    s_lb=sav(same_lb,cref); s_bk=sav(same_bk,cref); ci_lb=bt.ci(sav,same_lb,cref); ci_bk=bt.ci(sav,same_bk,cref)
    dep=[c for c in runs if meta[c][0]=='deployable']
    pf=[(min(C[c][i] for c in dep if S[c][i]) if sref[i] else min(C[c][i] for c in dep)) for i in range(N)]; ci_pf=bt.ci(sav,pf,cref)
    P(f'\n**Cost-savings ceiling at the baseline\'s reliability** (baseline success {pct(Rref)}, mean cost {num(Cref)}; the oracle meets exactly the traces the baseline meets)\n')
    P('| bound | savings vs baseline | 95% CI |\n|---|---|---|')
    P(f'| LP lower bound (no schedule can save more) | {pct(s_lb)} | {pct(ci_lb[0])}–{pct(ci_lb[1])} |')
    P(f'| best known clairvoyant schedule (certainly achievable with perfect foresight) | {pct(s_bk)} | {pct(ci_bk[0])}–{pct(ci_bk[1])} |')
    P(f'| hindsight portfolio of deployable configs (diagnostic) | {pct(sav(pf,cref))} | {pct(ci_pf[0])}–{pct(ci_pf[1])} |\n')
    P('| cost reduction | with perfect foresight |\n|---|---|')
    verdict={}
    for th in THRESHOLDS:
        v='certainly achievable' if ci_bk[0]>=th else ('ruled out' if ci_lb[1]<th else 'possible, not established')
        verdict[f'{th:.0%}']=v; P(f'| {th:.0%} | {v} |')
    out['ceiling']=dict(lb=s_lb,lb_ci=ci_lb,bk=s_bk,bk_ci=ci_bk,portfolio=sav(pf,cref),verdicts=verdict)
    # completion time
    tb=[runs[BASELINE][t]['sec'] for t in ids]; tl=[po[t]['t_lb'] for t in ids]; tk=[po[t]['t_bk'] for t in ids]
    fastest_dep=min(dep,key=lambda c:statistics.median([runs[c][t]['sec']/runs[BASELINE][t]['sec'] for t in ids]))
    tf=[runs[fastest_dep][t]['sec'] for t in ids]
    med=lambda xs:statistics.median(xs)
    P(f'\n**Completion time vs baseline** (median per-trace reduction)\n\n| schedule | median time reduction | share of traces >= 30% faster |\n|---|---|---|')
    for name,xs in (('oracle lower bound (no schedule is faster)',tl),('fastest known schedule',tk),(f'fastest deployable config `{fastest_dep}`',tf)):
        red=[1-x/y for x,y in zip(xs,tb) if x is not None and y>0]
        P(f'| {name} | {pct(med(red))} | {pct(sum(r>=.3 for r in red)/len(red))} |')
    out['time']=dict(lb=med([1-x/y for x,y in zip(tl,tb)]),bk=med([1-x/y for x,y in zip(tk,tb)]),fastest_dep=fastest_dep,dep=med([1-x/y for x,y in zip(tf,tb)]))
    # matched comparisons
    P('\n**Equivalent-reliability comparisons** (configs chosen on train; equivalent = success-difference CI lower bound >= -2 pp)\n')
    P('| target | family | config | success | success on feasible traces | Δ success vs baseline [CI] | McNemar p | savings vs baseline [CI] | savings vs strongest conventional [CI] | equivalent | 30% target |\n|---|---|---|---|---|---|---|---|---|---|---|')
    out['matched']={}
    for off,fams in sel['selection'].items():
        cv=sel['strongest_conventional'][off]
        for fam,c in sorted(fams.items()):
            if c is None or c not in S: continue
            if not full and fam not in ('_best_deployable','idal','chance','robust_mpc','lp_mpc','cheap_deadline','lp_mpc_nowcast'): continue
            ds=dif(S[c],sref); dci=bt.ci(dif,[float(x) for x in S[c]],[float(x) for x in sref])
            sv=sav(C[c],cref); sci=bt.ci(sav,C[c],cref)
            svc=sav(C[c],C[cv]) if cv else None; scc=bt.ci(sav,C[c],C[cv]) if cv else (None,None)
            sf=sum(S[c][i] for i in feas)/len(feas) if feas else None
            eq=dci[0]>=-NONINF; hit=eq and sci[0]>=TARGET
            lab=fam+(' (diagnostic)' if meta[c][0]=='diagnostic' else '')
            P(f'| -{float(off)*100:.0f} pp | {lab} | `{c}` | {pct(mean(S[c]))} | {pct(sf)} | {ds*100:+.1f} [{dci[0]*100:+.1f}, {dci[1]*100:+.1f}] | {mcnemar(S[c],sref):.2g} | {pct(sv)} [{pct(sci[0])}, {pct(sci[1])}] | {pct(svc)} [{pct(scc[0])}, {pct(scc[1])}] | {"yes" if eq else "no"} | {"met" if hit else "no"} |')
            out['matched'].setdefault(off,{})[fam]=dict(config=c,success=mean(S[c]),feasible_success=sf,d_success=ds,d_ci=dci,savings=sv,savings_ci=sci,vs_conventional=svc,vs_conventional_ci=scc,equivalent=eq,target_met=hit)
    # gap
    P('\n**Gap to the optimum** (on each config\'s own success set)\n\n| config | mean cost | optimum (LB – best known) | share of baseline→LB opportunity captured |\n|---|---|---|---|')
    out['gap']={}
    for fam in ('_best_deployable','idal','chance','robust_mpc','lp_mpc','cheap_deadline'):
        c=sel['selection']['0.00'].get(fam)
        if not c or c in out['gap']: continue
        ol=[(lb_d[i] if S[c][i] and lb_d[i] is not None else lb_nd[i]) for i in range(N)]
        ob=[(bk_d[i] if S[c][i] and bk_d[i] is not None else bk_nd[i]) for i in range(N)]
        cap=(Cref-mean(C[c]))/(Cref-mean(same_lb)) if Cref>mean(same_lb) else None
        P(f'| `{c}` | {num(mean(C[c]))} | {num(mean(ol))} – {num(mean(ob))} | {pct(cap)} |')
        out['gap'][c]=dict(cost=mean(C[c]),opt_lb=mean(ol),opt_bk=mean(ob),captured=cap)
    P('')
    return out

def evaluate(split):
    sel=json.loads((OUT/'selection.json').read_text())
    runs,meta,oracle,traces,ids=load(split); po=per_trace_oracle(runs,meta,oracle,ids)
    lines=[]; P=lines.append; summary={}
    P(f'# IDAL v2 study — {split} split\n')
    P(f'Selections made on train. Baseline: `{BASELINE}`. Costs normalised (CDN-only with no waste = 1.0). 95% CIs: Wilson for rates, paired bootstrap ({B} resamples) otherwise.\n')
    summary['all']=section(P,'All traces',runs,meta,po,ids,sel,0)
    groups=sorted({traces[t]['group'] for t in ids})
    if len(groups)>1:
        for g in groups:
            gi=[t for t in ids if traces[t]['group']==g]
            summary[g]=section(P,f'Group `{g}`',runs,meta,po,gi,sel,0,full=False)
    # per family
    best=sel['selection']['0.00']['_best_deployable']; ch=sel['selection']['0.00'].get('chance')
    P('## Per scenario family\n')
    P(f'Baseline `{BASELINE}` vs the train-selected best deployable config `{best}`, and the oracle headroom on traces the baseline meets. Opportunity class: high if mean best-known headroom >= 40%, moderate 20–40%, low < 20%.\n')
    P('| family | traces | baseline success | best-deployable success | best-deployable savings | known-feasible | headroom (best known – LB) | opportunity |\n|---|---|---|---|---|---|---|---|')
    summary['families']={}
    for fam in sorted({traces[t]['family'] for t in ids}):
        fi=[t for t in ids if traces[t]['family']==fam]
        sb=mean([runs[BASELINE][t]['met'] for t in fi]); cb=mean([runs[BASELINE][t]['cost'] for t in fi])
        sd=mean([runs[best][t]['met'] for t in fi]); cd=mean([runs[best][t]['cost'] for t in fi])
        kf=mean([po[t]['bk_d'] is not None for t in fi])
        hb=[1-po[t]['bk_d']/runs[BASELINE][t]['cost'] for t in fi if runs[BASELINE][t]['met'] and po[t]['bk_d'] is not None]
        hl=[1-po[t]['lb_d']/runs[BASELINE][t]['cost'] for t in fi if runs[BASELINE][t]['met'] and po[t]['lb_d'] is not None]
        hbm=mean(hb) if hb else None; hlm=mean(hl) if hl else None
        cls='—' if hbm is None else ('high' if hbm>=.4 else ('moderate' if hbm>=.2 else 'low'))
        P(f'| {fam} | {len(fi)} | {pct(sb)} | {pct(sd)} | {pct(1-cd/cb)} | {pct(kf)} | {pct(hbm)} – {pct(hlm)} | {cls} |')
        summary['families'][fam]=dict(n=len(fi),baseline_success=sb,best_success=sd,best_savings=1-cd/cb,known_feasible=kf,headroom_bk=hbm,headroom_lb=hlm,opportunity=cls)
    # overhead and reuse ablation
    P('\n## Overhead, wasted traffic and connection reuse\n')
    P('| config | decision time per download (mean / p95 ms) | per decision (µs) | wasted traffic (% of file) | cold connections per download |\n|---|---|---|---|---|')
    show=[BASELINE,best]+[c for c in (ch,sel['selection']['0.00'].get('idal'),sel['selection']['0.00'].get('robust_mpc'),sel['selection']['0.00'].get('lp_mpc')) if c]
    size={t:float(traces[t]['size_mib']) for t in ids}
    for c in dict.fromkeys(show):
        d=[runs[c][t]['dms'] for t in ids]; dec=sum(runs[c][t]['dec'] for t in ids)
        w=mean([runs[c][t]['waste']/size[t] for t in ids]); cold=mean([runs[c][t]['cold'] for t in ids])
        P(f'| `{c}` | {mean(d):.2f} / {sorted(d)[int(.95*len(d))]:.2f} | {1000*sum(d)/max(dec,1):.0f} | {pct(w)} | {cold:.1f} |')
    P('\n| ablation: keep-alive reuse disabled | Δ success | Δ mean cost |\n|---|---|---|')
    for c in runs:
        if meta[c][0]=='ablation':
            base=c.split('~')[0]
            P(f'| `{base}` | {100*(mean([runs[c][t]["met"] for t in ids])-mean([runs[base][t]["met"] for t in ids])):+.1f} pp | {mean([runs[c][t]["cost"] for t in ids])-mean([runs[base][t]["cost"] for t in ids]):+.3f} |')
    # frontier chart
    N=len(ids); S={c:[runs[c][t]['met'] for t in ids] for c in runs}; C={c:[runs[c][t]['cost'] for t in ids] for c in runs}
    fLB=oracle_frontier([po[t]['lb_d'] for t in ids],[po[t]['lb_nd'] for t in ids]); fBK=oracle_frontier([po[t]['bk_d'] for t in ids],[po[t]['bk_nd'] for t in ids])
    dep=[c for c in runs if meta[c][0]=='deployable']
    env=[]; bc=float('inf')
    for c in sorted(dep,key=lambda c:(-mean(S[c]),mean(C[c]))):
        if mean(C[c])<bc: bc=mean(C[c]); env.append((mean(S[c]),mean(C[c])))
    env.sort(); step=max(1,N//200)
    svg_frontier(OUT/split/'frontier.svg',[(meta[c][1],mean(S[c]),mean(C[c])) for c in dep],
                 {'oracle lower bound':[(j/N,y) for j,y in enumerate(fLB)][::step]+[((len(fLB)-1)/N,fLB[-1])],
                  'oracle best known':[(j/N,y) for j,y in enumerate(fBK)][::step]+[((len(fBK)-1)/N,fBK[-1])],'deployable envelope':env},
                 f'Cost vs reliability, v2 {split} ({N} traces)')
    P('\n![frontier](frontier.svg)\n')
    (OUT/split/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    (OUT/split/'summary.json').write_text(json.dumps(summary,indent=2,default=float)+'\n',encoding='utf-8')
    print('wrote',OUT/split/'report.md')

def main():
    p=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--select',action='store_true'); p.add_argument('--evaluate')
    a=p.parse_args()
    if a.select: d=select(); print('baseline success',round(d['baseline_success'],4),'best deployable at 0pp:',d['selection']['0.00']['_best_deployable'])
    if a.evaluate: evaluate(a.evaluate)

if __name__=='__main__': main()
