"""Iteration 3: data generation, fitting and evaluation for the per-download risk predictor.

    py -3 -m research.risk_experiment --split train          # arms + references, 5,320 traces
    py -3 -m research.risk_experiment --split dev
    py -3 -m research.risk_experiment --fit                  # OOF tuning on train -> model.json
    py -3 -m research.risk_experiment --evaluate dev
    py -3 -m research.risk_experiment --split final3 --final # needs research/PREREGISTRATION_V3.md
    py -3 -m research.risk_experiment --evaluate final3

Splits use generator v2 (`traces_v2.make_trace_v2`) with new seed strings:
  train  = v2 'train' (1,520) + 'risk_train' (19 train families x 200 = 3,800)
  dev    = v2 'dev' (760)
  final3 = new, never generated before this study: same composition as the v2 final split
           (final_iid 19x40, final_heldout_family 5x100, final_extended_range 19x20 = 1,640)
Output: research_results_v3/<split>/data.jsonl.gz (one line per trace), manifest.json.
"""
import argparse, gzip, hashlib, json, math, multiprocessing as mp, os, platform, random, sys, time
from pathlib import Path
from .traces_v2 import make_trace_v2, TRAIN_FAMILIES, HELDOUT_FAMILIES
from .sim import simulate, context
from .policies import make_policy
from .risk import RiskSwitch, ARMS, ARM_NAMES, FEATURES, Model
from .analysis import wilson, mcnemar, Boot, mean, pct

ROOT=Path(__file__).resolve().parent
OUT=ROOT.parent/'research_results_v3'
FRACS=(.1,.2)
GIVEUP='deadline'   # every arm and the selector stop buying insurance once the deadline has passed
BASELINE='hybrid_aware'; PRIOR_BEST='lp_mpc[s=1.3,d=1.0,probe]'; CONV='cheap_deadline[s=1.3,d=0.1,probe]'
REFS={'hybrid_aware':('hybrid_aware',{}),'hybrid_all':('hybrid_all',{}),'cdn_only':('cdn_only',{}),
      CONV:('cheap_deadline',dict(safety=1.3,degrade=.1,probe=True)),PRIOR_BEST:('lp_mpc',dict(safety=1.3,degrade=1.,probe=True))}
LAMS=(0.,.05,.1,.2,.3,.5,.75,1.,1.5,2.,3.,5.,10.,1e3)
TAUS=(.5,.6,.7,.8,.85,.9,.925,.95,.97,.98,.99,.995); TOL=.005   # OOF success may be at most 0.5 pp below the baseline's
NONINF=.02; FOLDS=5; MODEL=OUT/'model.json'; PREREG=ROOT/'PREREGISTRATION_V3.md'

def split_items(split):
    if split=='train':
        return [('train',f,'base',i,'train') for f in TRAIN_FAMILIES for i in range(80)]+\
               [('risk_train',f,'base',i,'train') for f in TRAIN_FAMILIES for i in range(200)]
    if split=='dev': return [('dev',f,'base',i,'dev') for f in TRAIN_FAMILIES for i in range(40)]
    if split=='final3':
        return [('final3',f,'base',i,'final_iid') for f in TRAIN_FAMILIES for i in range(40)]+\
               [('final3',f,'base',i,'final_heldout_family') for f in HELDOUT_FAMILIES for i in range(100)]+\
               [('final3',f,'extended',i,'final_extended_range') for f in TRAIN_FAMILIES for i in range(20)]
    raise ValueError(split)

def _row(r): return [bool(r['deadline_met']),round(r['norm_cost'],6),round(r['seconds'],5),round(r['wasted_mib'],5),round(r['decide_ms'],3),bool(r['completed'])]

def work(args):
    (sp,fam,rg,i,group),final,model_doc=args
    tr=make_trace_v2(sp,fam,i,rg); ctx=context(tr)
    out=dict(trace=tr.seed,family=fam,group=group,size=tr.size_mib,deadline=tr.deadline,refs={},fracs={})
    for cid,(f,kw) in REFS.items(): out['refs'][cid]=_row(simulate(tr,make_policy(f,ctx,**kw)))
    out['refs']['hybrid_like+giveup']=_row(simulate(tr,RiskSwitch(ctx,arm=ARM_NAMES.index('all'),frac=0.,giveup=GIVEUP)))
    fracs=FRACS if not final else (model_doc['frac'],)
    for fr in fracs:
        arms=[]; x=None
        for a in range(len(ARMS)):
            p=RiskSwitch(ctx,arm=a,frac=fr,giveup=GIVEUP); arms.append(_row(simulate(tr,p)))
            if a==0: x=p.x
            elif p.x!=x: raise AssertionError('features differ across arms')
        out['fracs'][str(fr)]=dict(x=x,arms=arms)
    if final:
        m=Model(model_doc); p=RiskSwitch(ctx,selector=m,frac=model_doc['frac'],giveup=model_doc['giveup']); r=simulate(tr,p)
        out['selector']=dict(run=_row(r),arm=p.chosen,pred=m.predict(p.x) if p.x is not None else None)
        from .oracle import oracle_row
        o=oracle_row(tr,with_time=False)
        out['oracle']={k:(round(v,6) if isinstance(v,float) else v) for k,v in o.items()}
    return out

def code_hash():
    h=hashlib.sha256()
    for p in sorted(ROOT.glob('*.py')): h.update(p.name.encode()); h.update(p.read_bytes())
    return h.hexdigest()

def generate(split,final,workers,suffix=''):
    model_doc=None
    if split=='final3':
        if not final or not PREREG.exists() or not MODEL.exists(): sys.exit('final3 needs --final, research/PREREGISTRATION_V3.md and model.json')
        model_doc=json.loads(MODEL.read_text(encoding='utf-8'))
    # Pinned for the pre-registered final3 run, when policies still broke exact price ties in set
    # (string-hash) order. Ties now follow source order (AUDIT item 17), so the pin is a safeguard.
    os.environ['PYTHONHASHSEED']='0'
    items=split_items(split); out=OUT/(split+suffix); out.mkdir(parents=True,exist_ok=True); t0=time.time(); rows=[]
    with mp.Pool(workers) as pool:
        for k,r in enumerate(pool.imap_unordered(work,[(it,split=='final3',model_doc) for it in items],chunksize=4)):
            rows.append(r)
            if (k+1)%500==0: print(f'{k+1}/{len(items)} {time.time()-t0:.0f}s',flush=True)
    rows.sort(key=lambda d:d['trace'])
    with gzip.open(out/'data.jsonl.gz','wt',encoding='utf-8') as fh:
        for r in rows: fh.write(json.dumps(r)+'\n')
    man=dict(split=split,n_traces=len(rows),arms=ARM_NAMES,fracs=FRACS if split!='final3' else [model_doc['frac']],features=FEATURES,
             refs=list(REFS),pythonhashseed='0',code_sha256=code_hash(),python=sys.version,platform=platform.platform(),seconds=round(time.time()-t0,1))
    if split=='final3':
        man['model_sha256']=hashlib.sha256(MODEL.read_bytes()).hexdigest(); man['prereg_sha256']=hashlib.sha256(PREREG.read_bytes()).hexdigest()
    (out/'manifest.json').write_text(json.dumps(man,indent=2)+'\n',encoding='utf-8')
    print(f'{len(rows)} traces in {time.time()-t0:.0f}s -> {out}')

def load(split):
    with gzip.open(OUT/split/'data.jsonl.gz','rt',encoding='utf-8') as fh: return [json.loads(l) for l in fh]

# --- fitting --------------------------------------------------------------------------------------
def outcome(row,fr,a):
    """(met, cost) of arm a; a download that finished before the switch has one outcome."""
    d=row['fracs'][str(fr)]; r=d['arms'][a]; return r[0],r[1]

def _fit_rows(rows,fr):
    S=[r for r in rows if r['fracs'][str(fr)]['x'] is not None]
    X=[r['fracs'][str(fr)]['x'] for r in S]
    met=[[r['fracs'][str(fr)]['arms'][a][0] for r in S] for a in range(len(ARMS))]
    cost=[[r['fracs'][str(fr)]['arms'][a][1] for r in S] for a in range(len(ARMS))]
    return X,met,cost

def _fold_job(args):
    rows,fr,k=args
    tr=[r for j,r in enumerate(rows) if j%FOLDS!=k]; te=[(j,r) for j,r in enumerate(rows) if j%FOLDS==k]
    m=Model.fit(*_fit_rows(tr,fr)); return fr,{j:((m.predict(r['fracs'][str(fr)]['x']),m.p_hopeless(r['fracs'][str(fr)]['x'])) if r['fracs'][str(fr)]['x'] is not None else None) for j,r in te}

def choose_arm(pred,lam): return min(range(len(pred)),key=lambda a:pred[a][1]+lam*(1-pred[a][0]))

def policy_outcomes(rows,fr,preds,lam=None,tau=None):
    met=[]; cost=[]
    for j,r in enumerate(rows):
        if preds[j] is None: a=2
        elif tau is None: a=choose_arm(preds[j][0],lam)
        else: a=ARM_NAMES.index('cheap_only') if preds[j][1]>tau else 2
        m,c=outcome(r,fr,a); met.append(m); cost.append(c)
    return met,cost

def fit(workers):
    rows=load('train'); rng=random.Random(20261128); rng.shuffle(rows)
    base_s=mean([r['refs'][BASELINE][0] for r in rows])
    with mp.Pool(workers) as pool: res=pool.map(_fold_job,[(rows,fr,k) for fr in FRACS for k in range(FOLDS)])
    oof={fr:{} for fr in FRACS}
    for fr,d in res: oof[fr].update(d)
    table=[]
    for fr in FRACS:
        for lam in LAMS:
            m,c=policy_outcomes(rows,fr,oof[fr],lam=lam); table.append(dict(frac=fr,rule='lagrange',lam=lam,tau=None,success=mean(m),cost=mean(c)))
        for tau in TAUS:
            m,c=policy_outcomes(rows,fr,oof[fr],tau=tau); table.append(dict(frac=fr,rule='hopeless',lam=None,tau=tau,success=mean(m),cost=mean(c)))
        m,c=policy_outcomes(rows,fr,oof[fr],tau=2.); table.append(dict(frac=fr,rule='none (s1.3 + give-up)',lam=None,tau=None,success=mean(m),cost=mean(c)))
    ok=[t for t in table if t['success']>=base_s-TOL-1e-12 and t['rule']!='none (s1.3 + give-up)']
    best=min(ok,key=lambda t:t['cost']) if ok else max(table,key=lambda t:t['success'])
    model=Model.fit(*_fit_rows(rows,best['frac'])); model.doc.update(rule=best['rule'],lam=best['lam'],tau=best['tau'],frac=best['frac'],giveup=GIVEUP,trained_on='train (5,320 traces)',
        rules='lagrange: argmin_a c_a(x)+lam*(1-p_a(x)); hopeless: cheap_only if h(x)>tau else s1.3',selected_by='5-fold OOF on train: lowest mean cost with success >= hybrid_aware train success - 0.5 pp',
        oof_table=table,baseline_train_success=base_s)
    MODEL.write_text(model.dumps()+'\n',encoding='utf-8')
    print(f'baseline train success {base_s:.4f}')
    for t in table: print(f"frac={t['frac']} {t['rule']:22} lam={t['lam']} tau={t['tau']} success={t['success']:.4f} cost={t['cost']:.4f}")
    print('selected',best,'->',MODEL)

# --- evaluation -----------------------------------------------------------------------------------
def auc(p,y):
    pos=[a for a,b in zip(p,y) if b]; neg=[a for a,b in zip(p,y) if not b]
    if not pos or not neg: return None
    allv=sorted([(v,1) for v in pos]+[(v,0) for v in neg]); rank=0.; i=0; R=0.
    while i<len(allv):
        j=i
        while j<len(allv) and allv[j][0]==allv[i][0]: j+=1
        r=(i+j+1)/2; R+=r*sum(1 for k in range(i,j) if allv[k][1]); i=j
    return (R-len(pos)*(len(pos)+1)/2)/(len(pos)*len(neg))

def evaluate(split,md_path=None):
    rows=load(split); doc=json.loads(MODEL.read_text(encoding='utf-8')); m=Model(doc); fr=doc['frac']; lam=doc['lam']; rule=doc['rule']
    lines=[]; P=lines.append
    def cols(rows):
        C={}
        for cid in rows[0]['refs']: C[cid]=([r['refs'][cid][0] for r in rows],[r['refs'][cid][1] for r in rows],[r['refs'][cid][2] for r in rows])
        for a,name in enumerate(ARM_NAMES): C[f'arm:{name}']=tuple([r['fracs'][str(fr)]['arms'][a][k] for r in rows] for k in (0,1,2))
        sm=[];sc=[];ss=[];arms=[]
        for r in rows:
            x=r['fracs'][str(fr)]['x']
            if 'selector' in r: s=r['selector']['run']; a=r['selector']['arm']
            else:
                a=None if x is None else m.choose(x); s=r['fracs'][str(fr)]['arms'][2 if a is None else a]
            sm.append(s[0]); sc.append(s[1]); ss.append(s[2]); arms.append(a)
        C['risk_switch']=(sm,sc,ss)
        hb=[]
        for r in rows:
            A=r['fracs'][str(fr)]['arms']; okc=[x[1] for x in A if x[0]]
            hb.append((True,min(okc)) if okc else (False,min(x[1] for x in A)))
        C['hindsight_arm']=([h[0] for h in hb],[h[1] for h in hb],[0.]*len(rows))
        return C,arms
    groups=[('all',rows)]+[(g,[r for r in rows if r['group']==g]) for g in sorted({r['group'] for r in rows}) if len({r['group'] for r in rows})>1]
    P(f'# Risk predictor evaluation: {split}\n\nModel: switch at {fr} x deadline, rule={rule}, lam={lam}, tau={doc["tau"]}, give-up={doc["giveup"]}. '
      f'Lateness = mean seconds past the deadline on missed downloads.\n')
    summary={}
    for gname,G in groups:
        N=len(G); C,arms=cols(G); bt=Boot(N); sref,cref,_=C[BASELINE]
        P(f'## {gname} ({N} traces)\n\n| method | success | 95% CI | mean cost | savings vs {BASELINE} [95% CI] | vs {PRIOR_BEST} [95% CI] | diff vs baseline (pp) [95% CI] | McNemar p | lateness (s) |')
        P('|---|---|---|---|---|---|---|---|---|')
        sav=lambda a,b:1-mean(a)/mean(b); dif=lambda a,b:mean(a)-mean(b)
        for cid,(sm,sc,ssec) in C.items():
            late=[x-r['deadline'] for x,ok,r in zip(ssec,sm,G) if not ok] if cid!='hindsight_arm' else []
            w=wilson(sum(sm),N); lo,hi=bt.ci(sav,sc,cref); lo2,hi2=bt.ci(sav,sc,C[PRIOR_BEST][1]); dl,dh=bt.ci(dif,[float(v) for v in sm],[float(v) for v in sref])
            P(f'| `{cid}` | {pct(mean(sm))} | {pct(w[0])}–{pct(w[1])} | {mean(sc):.3f} | {pct(sav(sc,cref))} [{pct(lo)}, {pct(hi)}] | {pct(sav(sc,C[PRIOR_BEST][1]))} [{pct(lo2)}, {pct(hi2)}] | '
              f'{100*dif([float(v) for v in sm],[float(v) for v in sref]):+.1f} [{100*dl:+.1f}, {100*dh:+.1f}] | {mcnemar(sm,sref):.3g} | {mean(late) if late else 0:.2f} |')
            if cid in ('risk_switch',PRIOR_BEST,'hindsight_arm','arm:s1.3','hybrid_like+giveup',CONV):
                summary.setdefault(gname,{})[cid]=dict(success=mean(sm),cost=mean(sc),savings=sav(sc,cref),ci=(lo,hi),vs_prior=sav(sc,C[PRIOR_BEST][1]),vs_prior_ci=(lo2,hi2),
                    diff=dif([float(v) for v in sm],[float(v) for v in sref]),diff_ci=(dl,dh),equivalent=dl>=-NONINF)
        # Increments: the learned predictor over the same rule without it, and the rule over lp_mpc.
        P('\n| comparison | savings [95% CI] | success diff (pp) [95% CI] | McNemar p |\n|---|---|---|---|')
        for a_,b_,label in (('risk_switch','arm:s1.3','predictor: risk_switch vs lp_mpc + give-up'),
                            ('arm:s1.3',PRIOR_BEST,'give-up rule: lp_mpc + give-up vs lp_mpc')):
            sa,ca,_=C[a_]; sb,cb,_=C[b_]; fa=[float(v) for v in sa]; fb=[float(v) for v in sb]
            lo,hi=bt.ci(sav,ca,cb); dl,dh=bt.ci(dif,fa,fb)
            P(f'| {label} | {pct(sav(ca,cb))} [{pct(lo)}, {pct(hi)}] | {100*dif(fa,fb):+.1f} [{100*dl:+.1f}, {100*dh:+.1f}] | {mcnemar(sa,sb):.3g} |')
            summary.setdefault(gname,{})[label]=dict(savings=sav(ca,cb),ci=(lo,hi),diff=dif(fa,fb),diff_ci=(dl,dh),adds_value=lo>0 and dl>=-NONINF)
        cnt={}
        for a in arms: cnt[a]=cnt.get(a,0)+1
        P('\nArms chosen: '+', '.join(f"{'no switch' if a is None else ARM_NAMES[a]} {n}" for a,n in sorted(cnt.items(),key=lambda kv:-kv[1]))+'\n')
        # calibration and discrimination of the success model, per arm (labels exist for every arm)
        P('| arm | AUC | Brier | mean p | observed |\n|---|---|---|---|---|')
        S=[r for r in G if r['fracs'][str(fr)]['x'] is not None]
        for a,name in enumerate(ARM_NAMES):
            pr=[m.predict(r['fracs'][str(fr)]['x'])[a][0] for r in S]; y=[r['fracs'][str(fr)]['arms'][a][0] for r in S]
            au=auc(pr,y); P(f"| {name} | {'—' if au is None else f'{au:.3f}'} | {mean([(p-v)**2 for p,v in zip(pr,y)]):.3f} | {mean(pr):.3f} | {mean([float(v) for v in y]):.3f} |")
        yh=[not any(v[0] for v in r['fracs'][str(fr)]['arms']) for r in S]; ph=[m.p_hopeless(r['fracs'][str(fr)]['x']) for r in S]
        au=auc(ph,yh); P(f"| hopeless (no arm meets) | {'—' if au is None else f'{au:.3f}'} | {mean([(p-v)**2 for p,v in zip(ph,yh)]):.3f} | {mean(ph):.3f} | {mean([float(v) for v in yh]):.3f} |")
        P('')
        if 'oracle' in G[0]:
            def g(o,k): return None if o.get(k) in ('',None) else float(o[k])
            same_lb=[]; same_bk=[]
            for k,(r,s) in enumerate(zip(G,sref)):
                o=r['oracle']; runs=[(v[0][k],v[1][k]) for name,v in C.items() if name!='hindsight_arm']
                if o.get('approx') not in ('',None): runs.append((o['approx_met'] in (True,'True'),float(o['approx'])))
                if o.get('exact_status')=='optimal': runs.append((True,float(o['exact'])))
                if s:
                    same_lb.append(g(o,'lp_lb') if o['lp_status']=='optimal' else g(o,'lp_lb_nodeadline'))
                    same_bk.append(min(c for mm,c in runs if mm))
                else:
                    same_lb.append(g(o,'lp_lb_nodeadline')); same_bk.append(min(c for _,c in runs))
            for name,col in (('fluid LP lower bound (no schedule saves more)',same_lb),('best known schedule (foresight)',same_bk)):
                P(f'Ceiling at the baseline\'s per-trace outcome, {name}: {pct(sav(col,cref))} [{", ".join(pct(v) for v in bt.ci(sav,col,cref))}]\n')
            summary.setdefault(gname,{}).update(lp_ceiling=sav(same_lb,cref),bk_ceiling=sav(same_bk,cref))
    txt='\n'.join(lines)+'\n'
    (md_path or OUT/split/'evaluation.md').write_text(txt,encoding='utf-8'); (OUT/split/'summary.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    print(txt)

def http_check(split,n,final):
    """Replay a stride sample of traces over real loopback HTTP (keep-alive client)."""
    import csv
    from .http_replay import run_http
    if split=='final3' and not final: sys.exit('final3 needs --final')
    doc=json.loads(MODEL.read_text(encoding='utf-8')); items=split_items(split); step=max(1,len(items)//(4*n))
    traces=[make_trace_v2(sp,fm,i,rg) for sp,fm,rg,i,g in items[::step]]; traces=[t for t in traces if t.size_mib<=8][:n]
    cfgs={BASELINE:lambda c:make_policy('hybrid_aware',c),PRIOR_BEST:lambda c:make_policy('lp_mpc',c,safety=1.3,degrade=1.,probe=True),
          'risk_switch':lambda c:RiskSwitch(c,selector=Model(doc),frac=doc['frac'],giveup=doc['giveup'])}
    out=OUT/f'http_{split}'; out.mkdir(parents=True,exist_ok=True); rows=[]
    for tr in traces:
        cap=max(3*tr.deadline+5,10.)
        for cid,mk in cfgs.items():
            hp=mk(context(tr)); h=run_http(tr,hp,cap,keepalive=True); sp_=mk(context(tr)); sm=simulate(tr,sp_)
            rows.append(dict(trace=tr.seed,family=tr.family,config=cid,http_met=h['deadline_met'],sim_met=sm['deadline_met'],
                             http_seconds=round(h['seconds'],4),sim_seconds=round(sm['seconds'],4),http_cost=round(h['norm_cost'],4),sim_cost=round(sm['norm_cost'],4),
                             http_arm=getattr(hp,'chosen',''),sim_arm=getattr(sp_,'chosen','')))
            r=rows[-1]; print(f"{tr.seed} {cid:28} met {r['http_met']!s:5}/{r['sim_met']!s:5} cost {r['http_cost']:.3f}/{r['sim_cost']:.3f} arm {r['http_arm']}/{r['sim_arm']}",flush=True)
    with (out/'runs.csv').open('w',newline='') as fh:
        w=csv.DictWriter(fh,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    summ={}
    for cid in cfgs:
        g=[r for r in rows if r['config']==cid]
        summ[cid]=dict(n=len(g),http_success=mean([r['http_met'] for r in g]),sim_success=mean([r['sim_met'] for r in g]),
                       agreement=mean([r['http_met']==r['sim_met'] for r in g]),http_mean_cost=mean([r['http_cost'] for r in g]),
                       sim_mean_cost=mean([r['sim_cost'] for r in g]),arm_agreement=mean([r['http_arm']==r['sim_arm'] for r in g]) if cid=='risk_switch' else None)
    (out/'summary.json').write_text(json.dumps(summ,indent=2)+'\n',encoding='utf-8')
    for c,v in summ.items(): print(c,v)

def main():
    p=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--split',choices=('train','dev','final3')); p.add_argument('--final',action='store_true')
    p.add_argument('--fit',action='store_true'); p.add_argument('--evaluate',help='a directory under research_results_v3, e.g. dev or final3')
    p.add_argument('--out-suffix',default='',help='write to research_results_v3/<split><suffix> (re-runs that must not overwrite)')
    p.add_argument('--http',choices=('dev','final3')); p.add_argument('--n',type=int,default=40)
    p.add_argument('--workers',type=int,default=max(1,mp.cpu_count()-1))
    a=p.parse_args()
    if a.split: generate(a.split,a.final,a.workers,a.out_suffix)
    if a.fit: fit(a.workers)
    if a.evaluate: evaluate(a.evaluate)
    if a.http: http_check(a.http,a.n,a.final)

if __name__=='__main__': main()
