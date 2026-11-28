"""Analysis for the IDAL oracle study. Selection uses the train split only; results are reported
on an evaluation split (dev while developing, final once, after pre-registration).

    py -3 -m research.analysis --select train            # writes research_results/selection.json
    py -3 -m research.analysis --evaluate dev            # report for dev using that selection
    py -3 -m research.analysis --evaluate final

Costs are normalised: delivery cost / (file MiB x CDN price), so CDN-only with no waste = 1.0.
Every run completes the file (late runs keep downloading), so every run has a cost.
"""
import argparse, csv, hashlib, json, math, random
from collections import defaultdict
from pathlib import Path

OUT=Path(__file__).resolve().parent.parent/'research_results'
B=2000; BOOT_SEED=20261128
NONINFERIORITY=0.02       # success-rate margin for "equivalent reliability"
TARGET_SAVINGS=0.30
MEANINGFUL=0.10           # per-trace headroom >= 10% of the reference cost counts as meaningful
TARGET_OFFSETS=(0.,.02,.05,.10)
# Diagnostic families see true current goodput; they are never the reference or part of the deployable envelope.
DIAG={'lp_mpc_nowcast'}
BASELINE='hybrid_aware'   # pre-registered baseline for the savings target (strengthened Hybrid)
EXISTING={'cdn_only','hybrid_all','hybrid_aware','cheap_first','cheap_deadline'}   # competitors that are neither IDAL nor new
def label(fam): return fam+(' (diagnostic: knows current rates, not deployable)' if fam in DIAG else '')

def load(split):
    d=OUT/split
    def rd(n):
        with (d/n).open() as f: return list(csv.DictReader(f))
    runs=defaultdict(dict)
    for r in rd('runs.csv'):
        runs[r['config']][int(r['seed'])]=(r['deadline_met']=='True',float(r['norm_cost']))
    oracle={int(r['seed']):r for r in rd('oracle.csv')}
    traces={int(r['seed']):r for r in rd('traces.csv')}
    families={}
    for r in rd('runs.csv'):
        families.setdefault(r['config'],r['family'])
    seeds=sorted(oracle)
    return runs,oracle,traces,families,seeds

def f(x): return None if x in ('',None) else float(x)

def oracle_arrays(runs,oracle,seeds):
    """Per-trace oracle quantities. *_d: meet the deadline; *_nd: just complete the file."""
    lb_d=[]; lb_nd=[]; bk_d=[]; bk_nd=[]; exact=[]
    for s in seeds:
        o=oracle[s]
        lb_d.append(f(o['lp_lb']) if o['lp_status']=='optimal' else None)
        lb_nd.append(f(o['lp_lb_nodeadline']))
        met=[c for cfg in runs.values() for m,c in [cfg[s]] if m]
        allc=[c for cfg in runs.values() for m,c in [cfg[s]]]+[f(o['approx'])]
        if o['approx_met']=='True': met.append(f(o['approx']))
        if o['exact_status']=='optimal': met.append(f(o['exact'])); allc.append(f(o['exact']))
        bk_d.append(min(met) if met else None); bk_nd.append(min(allc))
        exact.append(o['exact_status'])
    return dict(lb_d=lb_d,lb_nd=lb_nd,bk_d=bk_d,bk_nd=bk_nd,exact=exact)

def oracle_frontier(cost_d,cost_nd):
    """Min mean cost to meet exactly j deadlines, j = 0..F (choose the cheapest upgrades)."""
    N=len(cost_nd); base=sum(cost_nd)
    deltas=sorted(cd-cn for cd,cn in zip(cost_d,cost_nd) if cd is not None)
    out=[base/N]; acc=base
    for dlt in deltas: acc+=dlt; out.append(acc/N)
    return out    # out[j] = mean cost with j successes

def at_reliability(front,R,N):
    j=math.ceil(R*N-1e-9)
    return front[j] if j<len(front) else None

def wilson(k,n,z=1.96):
    if n==0: return (0.,0.)
    p=k/n; d=1+z*z/n; c=(p+z*z/(2*n))/d; h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return (max(0.,c-h),min(1.,c+h))

def mcnemar(a,b):
    """Exact two-sided McNemar p-value for paired booleans a, b."""
    x=sum(1 for i,j in zip(a,b) if i and not j); y=sum(1 for i,j in zip(a,b) if j and not i); n=x+y
    if n==0: return 1.
    k=min(x,y); p=sum(math.comb(n,i) for i in range(k+1))/2**n
    return min(1.,2*p)

class Boot:
    def __init__(self,N):
        r=random.Random(BOOT_SEED); self.idx=[[r.randrange(N) for _ in range(N)] for _ in range(B)]
    def ci(self,stat,*cols):
        vals=sorted(stat(*[[c[i] for i in ix] for c in cols]) for ix in self.idx)
        return (vals[int(.025*B)],vals[int(.975*B)-1])

def mean(x): return sum(x)/len(x)

def select(split='train'):
    runs,oracle,traces,families,seeds=load(split); N=len(seeds)
    stats={c:(sum(runs[c][s][0] for s in seeds)/N,mean([runs[c][s][1] for s in seeds])) for c in runs}
    ref=BASELINE
    R=stats[ref][0]; sel={}; existing={}
    for off in TARGET_OFFSETS:
        tgt=round(R-off,6); key=f'{off:.2f}'; sel[key]={}
        for fam in sorted(set(families.values())):
            ok=[c for c in runs if families[c]==fam and stats[c][0]>=tgt-1e-12]
            sel[key][fam]=min(ok,key=lambda c:stats[c][1]) if ok else None
        ok=[c for c in runs if families[c] in EXISTING and stats[c][0]>=tgt-1e-12]
        existing[key]=min(ok,key=lambda c:stats[c][1]) if ok else None
    doc=dict(selected_on=split,reference=ref,reference_success=R,reference_cost=stats[ref][1],
             targets={k:round(R-float(k),6) for k in sel},selection=sel,strongest_existing=existing,
             train_stats={c:dict(success=round(v[0],4),mean_cost=round(v[1],4)) for c,v in sorted(stats.items())})
    (OUT/'selection.json').write_text(json.dumps(doc,indent=2)+'\n',encoding='utf-8'); return doc

def bins(t):
    sl=float(t['slack']); bn=t['bottleneck_ratio']; cg=float(t['congestion_frac']); oo=float(t['cheap_outage_frac'])
    ep=float(t['edge_price']); pc=float(t['peer_coverage']); cs=float(t['cheap_capacity_share']); sz=int(t['size_mib'])
    return {
        'deadline slack':'<1.5' if sl<1.5 else ('1.5-3' if sl<3 else '>=3'),
        'shared bottleneck':'none' if bn=='' else ('loose (>=0.7)' if float(bn)>=.7 else 'tight (<0.7)'),
        'congestion (share of time)':'none' if cg==0 else ('<=30%' if cg<=.3 else '>30%'),
        'cheap-source outage time':'<5%' if oo<.05 else ('5-20%' if oo<.2 else '>=20%'),
        'edge price':'<0.25' if ep<.25 else ('0.25-0.45' if ep<.45 else '>=0.45'),
        'peer content coverage':'<50%' if pc<.5 else ('50-80%' if pc<.8 else '>=80%'),
        'cheap capacity share':'<50%' if cs<.5 else ('50-70%' if cs<.7 else '>=70%'),
        'file size':'2-4 MiB' if sz<=4 else ('8 MiB' if sz==8 else '16-32 MiB'),
        'connections':'single' if t['single_connection']=='True' else 'multiple',
        'peer departure':'none' if t['peers_departed']=='0' else '>=1 peer'}

def pct(x,d=1): return '—' if x is None else f'{100*x:.{d}f}%'
def num(x,d=3): return '—' if x is None else f'{x:.{d}f}'

def svg_frontier(path,points,fronts,title):
    W,Hh,L,Rm,T,Bm=760,460,70,190,40,50
    xs=[p[1] for p in points]+[x for fr in fronts.values() for x,_ in fr]; ys=[p[2] for p in points]+[y for fr in fronts.values() for _,y in fr]
    x0,x1=0.,1.; y0=0.; y1=max(ys)*1.05
    X=lambda x:L+(x-x0)/(x1-x0)*(W-L-Rm); Y=lambda y:Hh-Bm-(y-y0)/(y1-y0)*(Hh-T-Bm)
    pal={'cdn_only':'#8c8c8c','hybrid_all':'#1f77b4','hybrid_aware':'#17becf','cheap_first':'#bcbd22','cheap_deadline':'#ff7f0e','idal_basic':'#9467bd','idal':'#d62728','lp_mpc':'#8c564b'}
    o=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {Hh}" font-family="sans-serif" font-size="12">',
       f'<rect width="{W}" height="{Hh}" fill="#fff"/><text x="{L}" y="22" font-size="14" font-weight="bold">{title}</text>']
    for k in range(6):
        x=k/5; o.append(f'<line x1="{X(x):.1f}" y1="{T}" x2="{X(x):.1f}" y2="{Hh-Bm}" stroke="#eee"/><text x="{X(x):.1f}" y="{Hh-Bm+16}" text-anchor="middle">{int(x*100)}%</text>')
        y=y1*k/5; o.append(f'<line x1="{L}" y1="{Y(y):.1f}" x2="{W-Rm}" y2="{Y(y):.1f}" stroke="#eee"/><text x="{L-6}" y="{Y(y)+4:.1f}" text-anchor="end">{y:.2f}</text>')
    o.append(f'<text x="{(L+W-Rm)/2}" y="{Hh-12}" text-anchor="middle">deadline success rate</text>')
    o.append(f'<text x="16" y="{(T+Hh-Bm)/2}" transform="rotate(-90 16 {(T+Hh-Bm)/2})" text-anchor="middle">mean normalised cost (CDN-only = 1)</text>')
    styles={'oracle lower bound':('#000','4 3'),'oracle best known':('#000',''),'deployable envelope':('#2ca02c','')}
    for name,fr in fronts.items():
        col,dash=styles[name]
        o.append(f'<polyline fill="none" stroke="{col}" stroke-width="2" stroke-dasharray="{dash}" points="'+' '.join(f'{X(x):.1f},{Y(y):.1f}' for x,y in fr)+'"/>')
    for fam,x,y in points: o.append(f'<circle cx="{X(x):.1f}" cy="{Y(y):.1f}" r="3.5" fill="{pal.get(fam,"#333")}" fill-opacity=".85"/>')
    ly=T+10
    for name,(col,dash) in styles.items():
        o.append(f'<line x1="{W-Rm+12}" y1="{ly}" x2="{W-Rm+36}" y2="{ly}" stroke="{col}" stroke-width="2" stroke-dasharray="{dash}"/><text x="{W-Rm+42}" y="{ly+4}">{name}</text>'); ly+=18
    for fam,col in pal.items():
        o.append(f'<circle cx="{W-Rm+24}" cy="{ly}" r="4" fill="{col}"/><text x="{W-Rm+42}" y="{ly+4}">{fam}</text>'); ly+=18
    o.append('</svg>'); Path(path).write_text('\n'.join(o),encoding='utf-8')

def evaluate(split):
    sel=json.loads((OUT/'selection.json').read_text())
    runs,oracle,traces,families,seeds=load(split); N=len(seeds); bt=Boot(N)
    S={c:[runs[c][s][0] for s in seeds] for c in runs}; C={c:[runs[c][s][1] for s in seeds] for c in runs}
    oa=oracle_arrays(runs,oracle,seeds)
    ref=sel['reference']; sref=S[ref]; cref=C[ref]; Rref=mean(sref); Cref=mean(cref)
    lines=[]; P=lines.append; summary={}
    P(f'# IDAL oracle study — {split} split ({N} traces)\n')
    P(f'Selections were made on `{sel["selected_on"]}`. Reference = pre-registered baseline `{ref}` (Hybrid with the deadline-aware transfer features; the strongest Hybrid variant).')
    P(f'Costs are normalised (CDN-only, no waste = 1.0). Confidence intervals: 95%, Wilson for rates, paired bootstrap ({B} resamples) otherwise.\n')
    # --- maximum feasible reliability
    lpF=sum(1 for x in oa['lb_d'] if x is not None); bkF=sum(1 for x in oa['bk_d'] if x is not None)
    ex=[i for i,e in enumerate(oa['exact']) if e!='not_applicable']; exF=sum(1 for i in ex if oa['exact'][i]=='optimal')
    P('## Maximum feasible deadline reliability\n')
    P('| quantity | rate | 95% CI |\n|---|---|---|')
    P(f'| upper bound: fluid LP feasible | {pct(lpF/N)} | {pct(wilson(lpF,N)[0])}–{pct(wilson(lpF,N)[1])} |')
    P(f'| lower bound: a feasible schedule is known | {pct(bkF/N)} | {pct(wilson(bkF,N)[0])}–{pct(wilson(bkF,N)[1])} |')
    P(f'| exact (exact-class subset, {len(ex)} traces) | {pct(exF/max(1,len(ex)))} | {pct(wilson(exF,len(ex))[0])}–{pct(wilson(exF,len(ex))[1])} |')
    P(f'| reference `{ref}` | {pct(Rref)} | {pct(wilson(sum(sref),N)[0])}–{pct(wilson(sum(sref),N)[1])} |')
    best_dep=max((c for c in S if families[c] not in DIAG),key=lambda c:mean(S[c]))
    P(f'| best deployable config on this split (in-sample) `{best_dep}` | {pct(mean(S[best_dep]))} | |\n')
    summary['max_reliability']=dict(lp_upper=lpF/N,known_lower=bkF/N,exact_subset=exF/max(1,len(ex)),exact_subset_n=len(ex),reference=Rref)
    # --- oracle frontiers and theoretical savings
    fLB=oracle_frontier(oa['lb_d'],oa['lb_nd']); fBK=oracle_frontier(oa['bk_d'],oa['bk_nd'])
    oLB=at_reliability(fLB,Rref,N); oBK=at_reliability(fBK,Rref,N)
    same_lb=[(oa['lb_d'][i] if sref[i] else oa['lb_nd'][i]) for i in range(N)]
    same_bk=[(oa['bk_d'][i] if sref[i] else oa['bk_nd'][i]) for i in range(N)]
    sav=lambda a,b:1-mean(a)/mean(b)
    ci_same_lb=bt.ci(sav,same_lb,cref); ci_same_bk=bt.ci(sav,same_bk,cref)
    P('## Theoretical maximum cost savings at the reference reliability\n')
    P(f'Reference `{ref}`: success {pct(Rref)}, mean cost {num(Cref)}. The true optimum lies between the LP lower bound and the best known feasible schedule.\n')
    P('| oracle comparison | oracle mean cost | savings vs reference | 95% CI |\n|---|---|---|---|')
    P(f'| same traces as reference succeeds on — LP lower bound (max possible savings) | {num(mean(same_lb))} | {pct(sav(same_lb,cref))} | {pct(ci_same_lb[0])}–{pct(ci_same_lb[1])} |')
    P(f'| same traces — best known feasible (savings certainly achievable with clairvoyance) | {num(mean(same_bk))} | {pct(sav(same_bk,cref))} | {pct(ci_same_bk[0])}–{pct(ci_same_bk[1])} |')
    P(f'| frontier at equal success rate — LP lower bound | {num(oLB)} | {pct(None if oLB is None else 1-oLB/Cref)} | |')
    P(f'| frontier at equal success rate — best known | {num(oBK)} | {pct(None if oBK is None else 1-oBK/Cref)} | |')
    dep=[c for c in runs if families[c] not in DIAG]
    pf=[(min(C[c][i] for c in dep if S[c][i]) if sref[i] else min(C[c][i] for c in dep)) for i in range(N)]
    ci_pf=bt.ci(sav,pf,cref)
    P(f'| same traces — hindsight portfolio: cheapest deployable config per trace (diagnostic) | {num(mean(pf))} | {pct(sav(pf,cref))} | {pct(ci_pf[0])}–{pct(ci_pf[1])} |\n')
    P('The portfolio row needs no knowledge of the network, only of which existing config will turn out cheapest on each trace. It bounds what a perfect per-trace config selector (for example a learned one) could add on top of today\'s algorithms.\n')
    summary['theoretical_savings']=dict(portfolio=sav(pf,cref),portfolio_ci=ci_pf,same_traces_lb=sav(same_lb,cref),same_traces_lb_ci=ci_same_lb,same_traces_bk=sav(same_bk,cref),
                                        same_traces_bk_ci=ci_same_bk,frontier_lb=None if oLB is None else 1-oLB/Cref,frontier_bk=None if oBK is None else 1-oBK/Cref)
    # --- exact subset
    if ex:
        exs=[i for i in ex]; ex_cost=[(f(oracle[seeds[i]]['exact']) if (oa['exact'][i]=='optimal' and sref[i]) else oa['bk_nd'][i]) for i in exs]
        P(f'Exact-class subset ({len(exs)} traces: one connection per source, bottleneck never binding): the optimum is known exactly. '
          f'On the traces the reference succeeds on, exact optimum mean cost {num(mean([ex_cost[k] for k,i in enumerate(exs) if sref[i]]) if any(sref[i] for i in exs) else None)} '
          f'vs reference {num(mean([cref[i] for i in exs if sref[i]]) if any(sref[i] for i in exs) else None)}.\n')
    # --- configs table
    P('## Every deployable configuration on this split\n')
    P('| config | success | 95% CI | mean cost | savings vs reference |\n|---|---|---|---|---|')
    rows=sorted(runs,key=lambda c:(-mean(S[c]),mean(C[c])))
    for c in rows:
        k=sum(S[c]); w=wilson(k,N); P(f'| `{c}`{" (diagnostic)" if families[c] in DIAG else ""} | {pct(k/N)} | {pct(w[0])}–{pct(w[1])} | {num(mean(C[c]))} | {pct(1-mean(C[c])/Cref)} |')
    P('')
    # --- matched reliability
    P('## Comparison at equivalent reliability (configs chosen on train)\n')
    P(f'Each family\'s cheapest config whose **train** success was at least the target. "Equivalent" means the success difference vs the reference has a 95% CI lower bound >= -{NONINFERIORITY*100:.0f} pp. '
      f'The {TARGET_SAVINGS*100:.0f}% target counts as met only if equivalent and the savings CI lower bound >= {TARGET_SAVINGS*100:.0f}%.\n')
    summary['matched']={}
    for off,fams in sel['selection'].items():
        tgt=sel['targets'][off]
        P(f'### Target train success >= {pct(tgt)} (reference minus {float(off)*100:.0f} pp)\n')
        P('| family | config | success | Δ success vs ref [CI] | McNemar p | mean cost | savings vs ref [CI] | equivalent | 30% target |\n|---|---|---|---|---|---|---|---|---|')
        for fam,c in fams.items():
            if c is None: P(f'| {label(fam)} | none reaches target on train | | | | | | | |'); continue
            ds=mean(S[c])-Rref; dci=bt.ci(lambda a,b:mean(a)-mean(b),[float(x) for x in S[c]],[float(x) for x in sref])
            sv=1-mean(C[c])/Cref; sci=bt.ci(sav,C[c],cref); eq=dci[0]>=-NONINFERIORITY; hit=eq and sci[0]>=TARGET_SAVINGS
            P(f'| {label(fam)} | `{c}` | {pct(mean(S[c]))} | {ds*100:+.1f} pp [{dci[0]*100:+.1f}, {dci[1]*100:+.1f}] | {mcnemar(S[c],sref):.3g} | {num(mean(C[c]))} | {pct(sv)} [{pct(sci[0])}, {pct(sci[1])}] | {"yes" if eq else "no"} | {"met" if hit else ("point estimate only" if eq and sv>=TARGET_SAVINGS else "no")} |')
            summary['matched'].setdefault(off,{})[fam]=dict(config=c,success=mean(S[c]),d_success=ds,d_success_ci=dci,savings=sv,savings_ci=sci,equivalent=eq,target_met=hit)
        P('')
    # --- head to head against the strongest existing competitor
    P('## IDAL and lp_mpc against the strongest existing competitor at the same target\n')
    P('Strongest existing competitor = cheapest config on train, among cdn_only / hybrid_all / hybrid_aware / cheap_first / cheap_deadline, that reaches the target.\n')
    P('| target | competitor | challenger | Δ success [CI] | McNemar p | savings vs competitor [CI] |\n|---|---|---|---|---|---|')
    summary['vs_existing']={}
    for off,ex_c in sel['strongest_existing'].items():
        if ex_c is None: continue
        for fam in ('idal','lp_mpc','lp_mpc_nowcast'):
            c=sel['selection'][off].get(fam)
            if not c: P(f'| {pct(sel["targets"][off])} | `{ex_c}` | {label(fam)}: none reaches target | | | |'); continue
            ds=mean(S[c])-mean(S[ex_c]); dci=bt.ci(lambda a,b:mean(a)-mean(b),[float(x) for x in S[c]],[float(x) for x in S[ex_c]])
            sv=1-mean(C[c])/mean(C[ex_c]); sci=bt.ci(sav,C[c],C[ex_c])
            P(f'| {pct(sel["targets"][off])} | `{ex_c}` | `{c}`{" (diagnostic)" if fam in DIAG else ""} | {ds*100:+.1f} pp [{dci[0]*100:+.1f}, {dci[1]*100:+.1f}] | {mcnemar(S[c],S[ex_c]):.3g} | {pct(sv)} [{pct(sci[0])}, {pct(sci[1])}] |')
            summary['vs_existing'].setdefault(off,{})[fam]=dict(competitor=ex_c,config=c,d_success=ds,d_success_ci=dci,savings=sv,savings_ci=sci)
    P('')
    # --- gap to the optimum
    P('## Gap between the algorithms and the optimum\n')
    P('On each config\'s own success set, the optimum (same traces met, others merely completed) costs between the LP lower bound and the best known schedule.\n')
    P('| target | config | mean cost | optimum on same success set (LB – best known) | excess over optimum | share of baseline→LB opportunity captured |\n|---|---|---|---|---|---|')
    summary['gap']={}
    for off in sel['selection']:
        for fam in ('idal','lp_mpc','cheap_deadline','lp_mpc_nowcast'):
            c=sel['selection'][off].get(fam)
            if not c: continue
            si=S[c]; ci_=C[c]
            o_lb=[(oa['lb_d'][i] if si[i] else oa['lb_nd'][i]) for i in range(N)]
            o_bk=[(oa['bk_d'][i] if si[i] else oa['bk_nd'][i]) for i in range(N)]
            cap_lb=(Cref-mean(ci_))/(Cref-mean(same_lb)) if Cref>mean(same_lb) else None
            P(f'| {pct(sel["targets"][off])} | `{c}`{" (diagnostic)" if fam in DIAG else ""} | {num(mean(ci_))} | {num(mean(o_lb))} – {num(mean(o_bk))} | {pct(mean(ci_)/mean(o_bk)-1)} – {pct(mean(ci_)/mean(o_lb)-1)} | {pct(cap_lb)} |')
            summary['gap'].setdefault(off,{})[fam]=dict(config=c,cost=mean(ci_),opt_lb=mean(o_lb),opt_bk=mean(o_bk),captured=cap_lb)
    P('')
    # --- conditions
    P('## Where the opportunity is\n')
    P(f'Per trace where the reference met the deadline: headroom = reference cost - optimum (bracketed by the LB and best known). "Meaningful" = best-known headroom >= {MEANINGFUL*100:.0f}% of the reference cost on that trace.\n')
    idal_main=sel['selection']['0.00'].get('idal')
    groups=defaultdict(lambda:defaultdict(list))
    for i,s in enumerate(seeds):
        if not sref[i] or oa['lb_d'][i] is None: continue
        hb=(cref[i]-oa['bk_d'][i])/cref[i]; hl=(cref[i]-oa['lb_d'][i])/cref[i]
        cap=None
        if idal_main and cref[i]-oa['lb_d'][i]>1e-9: cap=(cref[i]-C[idal_main][i])/(cref[i]-oa['lb_d'][i]) if S[idal_main][i] else None
        for k,v in bins(traces[s]).items(): groups[k][v].append((hl,hb,cap))
    summary['conditions']={}
    for k,vals in groups.items():
        P(f'**{k}**\n\n| bin | traces | headroom vs optimum (LB–best known) | meaningful | IDAL capture* |\n|---|---|---|---|---|')
        for v,items in sorted(vals.items()):
            hl=mean([a for a,_,_ in items]); hb=mean([b for _,b,_ in items]); mf=sum(1 for _,b,_ in items if b>=MEANINGFUL)/len(items)
            caps=[c for *_,c in items if c is not None]; cm=mean(caps) if caps else None
            P(f'| {v} | {len(items)} | {pct(hb)}–{pct(hl)} | {pct(mf,0)} | {pct(cm,0)} |')
            summary['conditions'].setdefault(k,{})[v]=dict(n=len(items),headroom_bk=hb,headroom_lb=hl,meaningful=mf,idal_capture=cm)
        P('')
    P(f'*IDAL capture: mean per-trace share of (reference − LB) that `{idal_main}` saved, on traces both met.\n')
    # --- frontier chart
    pts=[(families[c],mean(S[c]),mean(C[c])) for c in runs if families[c] not in DIAG]
    env=[]; best=float('inf')
    for c in sorted((c for c in runs if families[c] not in DIAG),key=lambda c:(-mean(S[c]),mean(C[c]))):
        if mean(C[c])<best: best=mean(C[c]); env.append((mean(S[c]),mean(C[c])))
    env.sort()
    fl=[(j/N,y) for j,y in enumerate(fLB)][::max(1,N//200)]+[((len(fLB)-1)/N,fLB[-1])]
    fb=[(j/N,y) for j,y in enumerate(fBK)][::max(1,N//200)]+[((len(fBK)-1)/N,fBK[-1])]
    svg_frontier(OUT/split/'frontier.svg',pts,{'oracle lower bound':fl,'oracle best known':fb,'deployable envelope':env},
                 f'Cost vs reliability, {split} split ({N} traces)')
    P(f'![frontier](frontier.svg)\n')
    (OUT/split/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    (OUT/split/'summary.json').write_text(json.dumps(summary,indent=2,default=float)+'\n',encoding='utf-8')
    print(f'wrote {OUT/split/"report.md"}')
    return summary

def main():
    p=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--select'); p.add_argument('--evaluate')
    a=p.parse_args()
    if a.select: d=select(a.select); print('reference',d['reference'],d['reference_success'])
    if a.evaluate: evaluate(a.evaluate)

if __name__=='__main__': main()
