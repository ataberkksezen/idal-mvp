"""Iteration 4 runner: continuous predictive acquisition (research/cpa.py).

    py -3 -m research.cpa_experiment --stage base --split train      # competitors + rule grid
    py -3 -m research.cpa_experiment --select                         # rule controllers per kappa (train)
    py -3 -m research.cpa_experiment --stage rollout --split train    # Q-learning data under the rule
    py -3 -m research.cpa_experiment --fit                            # Q-models, OOF lambda per kappa
    py -3 -m research.cpa_experiment --stage eval --split dev
    py -3 -m research.cpa_experiment --stage eval --split final --final   (needs PREREGISTRATION_V4.md)
    py -3 -m research.cpa_experiment --report dev|final

Fresh seed strings (never used before): v4train, v4dev, v4final; real-trace scenarios draw from
file pools split by file (real_traces.py). Groups: synth_iid, real (train/dev); final adds
final_heldout_family and final_extended_range.
Service-adjusted cost J_kappa = normalised cost + kappa * lateness / deadline, kappa in KAPPAS.
"""
import argparse, gzip, hashlib, json, math, multiprocessing as mp, os, platform, random, sys, time
from pathlib import Path
from .traces_v2 import make_trace_v2, TRAIN_FAMILIES, HELDOUT_FAMILIES
from .real_traces import make_real_trace
from .sim import simulate, context
from .policies import make_policy_v4
from .cpa import Cpa, RuleController, MlController, QModel, A_NAMES, A, EPOCHS, state_features

ROOT=Path(__file__).resolve().parent; OUT=ROOT.parent/'research_results_v4'; PREREG=ROOT/'PREREGISTRATION_V4.md'
KAPPAS=(0.,.5,2.); PRIMARY=.5; TOL=.005; LAMS=(.25,.5,1.,2.,4.,8.,16.)
BASELINE='hybrid_aware'
COMP={'hybrid_aware':('hybrid_aware',{}),'cheap_deadline':('cheap_deadline',dict(safety=1.3,degrade=.1,probe=True)),
      'lp_mpc':('lp_mpc',dict(safety=1.3,degrade=1.,probe=True)),'idal':('idal',dict(safety=1.3,degrade=.3))}
def competitors():
    out={'cdn_only':('cdn_only',{},False),'hybrid_all':('hybrid_all',{},False)}
    for k,(f,kw) in COMP.items(): out[k]=(f,kw,False); out[k+'+giveup']=(f,kw,True)
    return out
def rule_grid():
    g={}
    for tc in (1.5,2.5,4.,math.inf):
        for tt in (1.15,1.4,1.8):
            for th in (0.,.5):
                for post in ('cheap','lp1.3'):
                    for z in (None,1.):
                        g[f'rule[c={tc},t={tt},h={th},post={post},z={z}]']=dict(theta_c=tc,theta_t=tt,theta_h=th,post=post,forecast_z=z)
    return g

def items(split):
    if split=='train': n,nr=100,500
    elif split=='dev': n,nr=30,200
    elif split=='final': n,nr=40,400
    else: raise ValueError(split)
    sp='v4'+split
    out=[('synth',sp,f,'base',i,'synth_iid' if split!='final' else 'final_iid') for f in TRAIN_FAMILIES for i in range(n)]
    out+=[('real',split,'real','base',i,'real' if split!='final' else 'final_real') for i in range(nr)]
    if split=='final':
        out+=[('synth',sp,f,'base',i,'final_heldout_family') for f in HELDOUT_FAMILIES for i in range(100)]
        out+=[('synth',sp,f,'extended',i,'final_extended_range') for f in TRAIN_FAMILIES for i in range(20)]
    return out

def make(it):
    kind,sp,fam,rg,i,_=it
    return make_real_trace(sp,i) if kind=='real' else make_trace_v2(sp,fam,i,rg)

def row(tr,r):
    late=max(0.,r['seconds']-tr.deadline)/tr.deadline
    return [bool(r['deadline_met']),round(r['norm_cost'],6),round(r['seconds'],5),round(late,6),round(r['wasted_mib']/tr.size_mib,5),
            round(r['decide_ms'],3),bool(r['completed']),r['decisions']]
IDX=dict(met=0,cost=1,sec=2,late=3,waste=4,dms=5,done=6,dec=7)

def J(r,kappa): return r[1]+kappa*r[3]

# --- workers ---------------------------------------------------------------------------------------
def w_base(it):
    tr=make(it); c=context(tr); runs={}
    for cid,(f,kw,g) in competitors().items(): runs[cid]=row(tr,simulate(tr,make_policy_v4(f,c,giveup=g,**kw)))
    for cid,kw in rule_grid().items(): runs[cid]=row(tr,simulate(tr,Cpa(c,controller=RuleController(**kw))))
    return dict(trace=str(tr.seed),group=it[-1],family=tr.family,deadline=tr.deadline,size=tr.size_mib,runs=runs)

def w_rollout(args):
    it,rule_kw=args; tr=make(it); c=context(tr); pi=RuleController(**rule_kw)
    p=Cpa(c,controller=pi); base=row(tr,simulate(tr,p)); reached=[k for (_,k,_,why) in p.history if why=='epoch']
    out=[]
    for k in reached:
        x=None; res=[]
        for a in range(A):
            q=Cpa(c,controller=pi,forced={k:a}); q.capture=True; r=row(tr,simulate(tr,q)); res.append(r)
            if x is None: x=q.captured.get(k)
        if x is not None: out.append(dict(k=k,x=x,res=res))
    return dict(trace=str(tr.seed),group=it[-1],base=base,epochs=out)

def build_ml(doc,kappa):
    m=QModel(doc['q']); return MlController(m,doc['lam'][str(kappa)],kappa)

def w_eval(args):
    it,sel,final=args; tr=make(it); c=context(tr); runs={}
    for cid,(f,kw,g) in competitors().items(): runs[cid]=row(tr,simulate(tr,make_policy_v4(f,c,giveup=g,**kw)))
    # iteration-3 frozen risk_switch, as a competitor
    from .risk import RiskSwitch, Model
    d3=json.loads((ROOT.parent/'research_results_v3'/'model.json').read_text(encoding='utf-8'))
    runs['risk_switch_v3']=row(tr,simulate(tr,RiskSwitch(c,selector=Model(d3),frac=d3['frac'],giveup=d3['giveup'])))
    for name,kw in sel['rules'].items(): runs[name]=row(tr,simulate(tr,Cpa(c,controller=RuleController(**kw))))
    ml=json.loads((OUT/'qmodel.json').read_text(encoding='utf-8'))
    hist={}
    for kp in KAPPAS:
        p=Cpa(c,controller=build_ml(ml,kp)); runs[f'ml[k={kp}]']=row(tr,simulate(tr,p)); hist[str(kp)]=[A_NAMES[a] for _,_,a,_ in p.history]
    extra={}
    if final:
        # hindsight ceilings of the expanded action space, for the primary kappa (foresight: not deployable)
        pi=RuleController(**sel['rules'][f'rule_plain[k={PRIMARY}]']); score=lambda r:(not r[0],J(r,PRIMARY))
        fixed=[row(tr,simulate(tr,Cpa(c,forced={0:a}))) for a in range(A)]
        runs['hindsight_fixed']=min(fixed,key=score)
        forced={}; best=None; k=0
        while k<len(EPOCHS):
            cands=[]
            for a in range(A):
                q=Cpa(c,controller=pi,forced={**forced,k:a}); r=row(tr,simulate(tr,q))
                cands.append((score(r),a,r,[kk for (_,kk,_,why) in q.history if why in ('epoch','forced')]))
            sc,a,r,reached=min(cands,key=lambda z:z[0]); forced[k]=a; best=r
            nxt=[kk for kk in reached if kk>k]
            if not nxt: break
            k=nxt[0]
        runs['hindsight_switching']=best
        from .oracle import oracle_row
        o=oracle_row(tr,with_time=False); extra['oracle']={kk:(round(v,6) if isinstance(v,float) else v) for kk,v in o.items()}
    return dict(trace=str(tr.seed),group=it[-1],family=tr.family,deadline=tr.deadline,size=tr.size_mib,runs=runs,ml_actions=hist,**extra)

def code_hash():
    h=hashlib.sha256()
    for p in sorted(ROOT.glob('*.py')): h.update(p.name.encode()); h.update(p.read_bytes())
    return h.hexdigest()

def run(stage,split,workers,final=False):
    os.environ['PYTHONHASHSEED']='0'
    its=items(split); out=OUT/split; out.mkdir(parents=True,exist_ok=True); t0=time.time()
    if stage=='base': jobs=its; fn=w_base
    elif stage=='rollout':
        sel=json.loads((OUT/'selection.json').read_text(encoding='utf-8')); jobs=[(it,sel['rules'][f'rule_plain[k={PRIMARY}]']) for it in its]; fn=w_rollout
    else:
        if split=='final' and (not final or not PREREG.exists()): sys.exit('final needs --final and research/PREREGISTRATION_V4.md')
        sel=json.loads((OUT/'selection.json').read_text(encoding='utf-8')); jobs=[(it,sel,split=='final') for it in its]; fn=w_eval
    rows=[]
    with mp.Pool(workers) as pool:
        for k,r in enumerate(pool.imap_unordered(fn,jobs,chunksize=2)):
            rows.append(r)
            if (k+1)%250==0: print(f'{stage} {split}: {k+1}/{len(jobs)} {time.time()-t0:.0f}s',flush=True)
    rows.sort(key=lambda d:d['trace'])
    with gzip.open(out/f'{stage}.jsonl.gz','wt',encoding='utf-8') as fh:
        for r in rows: fh.write(json.dumps(r)+'\n')
    man=dict(stage=stage,split=split,n=len(rows),code_sha256=code_hash(),python=sys.version,platform=platform.platform(),seconds=round(time.time()-t0,1))
    if stage=='eval' and split=='final': man['prereg_sha256']=hashlib.sha256(PREREG.read_bytes()).hexdigest()
    (out/f'{stage}_manifest.json').write_text(json.dumps(man,indent=2)+'\n',encoding='utf-8')
    print(f'{stage} {split}: {len(rows)} traces in {time.time()-t0:.0f}s')

def load(split,stage):
    with gzip.open(OUT/split/f'{stage}.jsonl.gz','rt',encoding='utf-8') as fh: return [json.loads(l) for l in fh]
def mean(x): return sum(x)/len(x) if x else float('nan')

# --- selection (train only) -------------------------------------------------------------------------
def select():
    rows=load('train','base'); base_s=mean([r['runs'][BASELINE][0] for r in rows]); sel={'rules':{},'train_baseline_success':base_s,'table':{}}
    grid=rule_grid()
    for kp in KAPPAS:
        for fam,flt in (('plain',lambda kw:kw['forecast_z'] is None),('forecast',lambda kw:kw['forecast_z'] is not None)):
            cands=[]
            for cid,kw in grid.items():
                if not flt(kw): continue
                s=mean([r['runs'][cid][0] for r in rows]); j=mean([J(r['runs'][cid],kp) for r in rows])
                cands.append((j,s,cid))
            ok=[c for c in cands if c[1]>=base_s-TOL]; best=min(ok) if ok else max(cands,key=lambda c:c[1])
            sel['rules'][f'rule_{fam}[k={kp}]']=grid[best[2]]; sel['table'][f'rule_{fam}[k={kp}]']=dict(config=best[2],train_J=best[0],train_success=best[1])
    # strongest competitor per kappa (train): lowest mean J among competitor configs meeting the same success constraint
    sel['strongest_competitor']={}
    for kp in KAPPAS:
        c=[(mean([J(r['runs'][cid],kp) for r in rows]),cid) for cid in competitors() if mean([r['runs'][cid][0] for r in rows])>=base_s-TOL]
        sel['strongest_competitor'][str(kp)]=min(c)[1]
    (OUT/'selection.json').write_text(json.dumps(sel,indent=2)+'\n',encoding='utf-8'); print(json.dumps(sel['table'],indent=1),sel['strongest_competitor']); return sel

# --- Q-model fit and OOF lambda ------------------------------------------------------------------------
def _flatten(rows):
    X=[];acts=[];met=[];cost=[];late=[]
    for r in rows:
        for e in r['epochs']:
            for a,res in enumerate(e['res']): X.append(e['x']); acts.append(a); met.append(res[0]); cost.append(res[1]); late.append(res[3])
    return X,acts,met,cost,late

def _oof_job(args):
    fold_rows_train,test_items,qdoc=args; out=[]
    for it in test_items:
        tr=make(it); c=context(tr); res={}
        for kp in KAPPAS:
            for lam in LAMS:
                res[f'{kp}|{lam}']=row(tr,simulate(tr,Cpa(c,controller=MlController(QModel(qdoc),lam,kp))))
        out.append(res)
    return out

def fit(workers,folds=5):
    rows=load('train','rollout'); its={str(make_seed(it)):it for it in items('train')}
    rng=random.Random(20261128); order=sorted(rows,key=lambda r:r['trace']); rng.shuffle(order)
    base=load('train','base'); bs={r['trace']:r['runs'][BASELINE][0] for r in base}; base_s=mean(list(bs.values()))
    jobs=[]
    for f in range(folds):
        tr=[r for j,r in enumerate(order) if j%folds!=f]; te=[its[r['trace']] for j,r in enumerate(order) if j%folds==f]
        q=QModel.fit(*_flatten(tr)).doc
        for chunk in range(0,len(te),25): jobs.append((None,te[chunk:chunk+25],q))
    with mp.Pool(workers) as pool: parts=pool.map(_oof_job,jobs)
    allres=[x for p in parts for x in p]
    lam={}; table={}
    for kp in KAPPAS:
        cands=[]
        for l in LAMS:
            rs=[x[f'{kp}|{l}'] for x in allres]; cands.append((mean([J(r,kp) for r in rs]),mean([r[0] for r in rs]),l))
        table[str(kp)]=cands; ok=[c for c in cands if c[1]>=base_s-TOL]; best=min(ok) if ok else max(cands,key=lambda c:c[1]); lam[str(kp)]=best[2]
    q=QModel.fit(*_flatten(rows)).doc
    (OUT/'qmodel.json').write_text(json.dumps(dict(q=q,lam=lam,oof_table=table,train_baseline_success=base_s,
        trained_on='rollouts under rule_plain[k=0.5] on v4 train',features=29,actions=A_NAMES))+'\n',encoding='utf-8')
    for kp,c in table.items(): print('kappa',kp,[(l,round(j,4),round(s,4)) for j,s,l in c],'->',lam[kp])

def make_seed(it): return make(it).seed

def http_check(split,n,final):
    """Loopback HTTP replay (keep-alive client) of a stride sample of `split` traces <= 8 MiB."""
    import csv
    from .http_replay import run_http
    if split=='final' and (not final or not PREREG.exists()): sys.exit('final needs --final and PREREGISTRATION_V4.md')
    sel=json.loads((OUT/'selection.json').read_text(encoding='utf-8')); ml=json.loads((OUT/'qmodel.json').read_text(encoding='utf-8'))
    its=items(split); step=max(1,len(its)//(4*n)); trs=[t for t in (make(it) for it in its[::step]) if t.size_mib<=8][:n]
    cfg={'hybrid_aware':lambda c:make_policy_v4('hybrid_aware',c),'lp_mpc':lambda c:make_policy_v4('lp_mpc',c,**COMP['lp_mpc'][1]),
         'lp_mpc+giveup':lambda c:make_policy_v4('lp_mpc',c,giveup=True,**COMP['lp_mpc'][1]),
         f'rule_plain[k={PRIMARY}]':lambda c:Cpa(c,controller=RuleController(**sel['rules'][f'rule_plain[k={PRIMARY}]'])),
         f'ml[k={PRIMARY}]':lambda c:Cpa(c,controller=build_ml(ml,PRIMARY))}
    out=OUT/f'http_{split}'; out.mkdir(parents=True,exist_ok=True); rows=[]
    for tr in trs:
        for cid,mk in cfg.items():
            h=run_http(tr,mk(context(tr)),max(3*tr.deadline+5,10.),keepalive=True); s=simulate(tr,mk(context(tr)))
            late=lambda sec:max(0.,sec-tr.deadline)/tr.deadline
            rows.append(dict(trace=tr.seed,family=tr.family,config=cid,http_met=h['deadline_met'],sim_met=s['deadline_met'],http_cost=round(h['norm_cost'],4),
                             sim_cost=round(s['norm_cost'],4),http_seconds=round(h['seconds'],4),sim_seconds=round(s['seconds'],4),
                             http_J05=round(h['norm_cost']+.5*late(h['seconds']),4),sim_J05=round(s['norm_cost']+.5*late(s['seconds']),4)))
            print(rows[-1]['trace'],cid,rows[-1]['http_met'],rows[-1]['sim_met'],rows[-1]['http_cost'],rows[-1]['sim_cost'],flush=True)
    with (out/'runs.csv').open('w',newline='') as fh:
        w=csv.DictWriter(fh,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    summ={}
    for cid in cfg:
        g=[r for r in rows if r['config']==cid]
        summ[cid]=dict(n=len(g),http_success=mean([r['http_met'] for r in g]),sim_success=mean([r['sim_met'] for r in g]),agreement=mean([r['http_met']==r['sim_met'] for r in g]),
                       http_cost=mean([r['http_cost'] for r in g]),sim_cost=mean([r['sim_cost'] for r in g]),http_J05=mean([r['http_J05'] for r in g]),sim_J05=mean([r['sim_J05'] for r in g]))
    (out/'summary.json').write_text(json.dumps(summ,indent=2)+'\n',encoding='utf-8')
    for c,v in summ.items(): print(c,{k:round(x,4) if isinstance(x,float) else x for k,x in v.items()})

def main():
    p=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--stage',choices=('base','rollout','eval')); p.add_argument('--split',choices=('train','dev','final'))
    p.add_argument('--final',action='store_true'); p.add_argument('--select',action='store_true'); p.add_argument('--fit',action='store_true')
    p.add_argument('--report'); p.add_argument('--workers',type=int,default=max(1,mp.cpu_count()-1))
    p.add_argument('--http',choices=('dev','final')); p.add_argument('--n',type=int,default=40)
    a=p.parse_args()
    if a.stage: run(a.stage,a.split,a.workers,a.final)
    if a.select: select()
    if a.fit: fit(a.workers)
    if a.http: http_check(a.http,a.n,a.final)
    if a.report:
        from .cpa_analysis import report; report(a.report)

if __name__=='__main__': main()
