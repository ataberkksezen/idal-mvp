"""v2 study runner: scenario families, Phase C algorithms, oracle with completion-time bounds.

    py -3 -m research.experiment_v2 --split train
    py -3 -m research.experiment_v2 --split final --final --log-configs <ids...>

Writes research_results_v2/<split>/{runs,sources,oracle,traces}.csv and manifest.json.
Config kinds (column `kind`): deployable, diagnostic (lp_mpc_nowcast: knows current goodput),
ablation (deployable config run with keep-alive connection reuse disabled).
"""
import argparse, csv, gzip, hashlib, json, multiprocessing as mp, platform, sys, time
from pathlib import Path
from .traces_v2 import make_trace_v2, split_items, SPLITS_V2
from .sim import simulate, context
from .policies import config_grid_v2, make_policy
from .oracle import oracle_row, NowcastLpMpc

ROOT=Path(__file__).resolve().parent
OUT=ROOT.parent/'research_results_v2'
ABLATE=('hybrid_aware','lp_mpc[s=1.3,d=1.0]','idal[s=1.6,d=0.1]','cheap_deadline[s=1.6,d=0.1]')
RUN_FIELDS=['trace','family','group','config','kind','cfamily','completed','seconds','deadline_met','norm_cost','cost','sent_mib',
            'wasted_mib','failures','timeouts','cancelled','duplicate_requests','cold_connections','decisions','decide_ms']
SRC_FIELDS=['trace','config','source','requests','ok','down','dropped','timeouts','cancelled','sent_mib','useful_mib']

def all_configs():
    dep=config_grid_v2(); by={c:(f,kw) for c,f,kw in dep}
    out=[(c,f,kw,'deployable') for c,f,kw in dep]
    out+=[(f'lp_mpc_nowcast[s={sf},d={dg}]','lp_mpc_nowcast',{'safety':sf,'degrade':dg},'diagnostic') for sf in (1.0,1.3,1.6) for dg in (1.,.3)]
    out+=[(c+'~noreuse',by[c][0],dict(by[c][1],_reuse=False),'ablation') for c in ABLATE]
    return out

def code_hash():
    h=hashlib.sha256()
    for p in sorted(ROOT.glob('*.py')): h.update(p.name.encode()); h.update(p.read_bytes())
    return h.hexdigest()

def work(args):
    (family,ranges,index,group),split,log_configs=args
    tr=make_trace_v2(split,family,index,ranges); ctx=context(tr); runs=[]; srcs=[]; logs={}
    for cid,fam,kw,kind in all_configs():
        kw=dict(kw); reuse=kw.pop('_reuse',True); log=[] if cid in log_configs else None
        pol=NowcastLpMpc(ctx,tr,**kw) if fam=='lp_mpc_nowcast' else make_policy(fam,ctx,**kw)
        r=simulate(tr,pol,log=log,reuse=reuse)
        runs.append(dict(trace=tr.seed,family=family,group=group,config=cid,kind=kind,cfamily=fam,
                         **{k:(round(r[k],6) if isinstance(r[k],float) else r[k]) for k in RUN_FIELDS[6:]}))
        if kind!='ablation':
            for s,v in r['per_source'].items():
                srcs.append(dict(trace=tr.seed,config=cid,source=s,**{k:(round(x,6) if isinstance(x,float) else x) for k,x in v.items()}))
        if log is not None: logs[cid]=log
    o={k:(round(v,6) if isinstance(v,float) else v) for k,v in oracle_row(tr,with_time=True).items()}; o['seed']=tr.seed
    feat=dict(trace=tr.seed,group=group,**tr.features,concurrency='/'.join(str(tr.concurrency[s]) for s in tr.sources))
    return runs,srcs,o,feat,logs

def main():
    p=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--split',choices=SPLITS_V2,required=True); p.add_argument('--final',action='store_true')
    p.add_argument('--log-configs',nargs='*',default=[]); p.add_argument('--limit',type=int)
    p.add_argument('--out-suffix',default='',help='write to research_results_v2/<split><suffix> (re-runs that must not overwrite)')
    p.add_argument('--workers',type=int,default=max(1,mp.cpu_count()-1))
    a=p.parse_args()
    prereg=ROOT/'PREREGISTRATION_V2.md'
    if a.split=='final' and (not a.final or not prereg.exists()): p.error('final split needs --final and research/PREREGISTRATION_V2.md')
    known={c for c,*_ in all_configs()}
    if set(a.log_configs)-known: p.error(f'unknown configs: {sorted(set(a.log_configs)-known)}')
    items=split_items(a.split)
    if a.limit: items=items[::max(1,len(items)//a.limit)][:a.limit]
    out=OUT/((a.split if not a.limit else f'{a.split}-limit{a.limit}')+a.out_suffix); out.mkdir(parents=True,exist_ok=True)
    t0=time.time(); runs=[]; srcs=[]; oracle=[]; feats=[]; logs={c:[] for c in a.log_configs}
    with mp.Pool(a.workers) as pool:
        for k,(r,s,o,f,lg) in enumerate(pool.imap_unordered(work,[(it,a.split,frozenset(a.log_configs)) for it in items],chunksize=2)):
            runs+=r; srcs+=s; oracle.append(o); feats.append(f)
            for c,ev in lg.items(): logs[c].append({'trace':f['trace'],'events':ev})
            if (k+1)%250==0: print(f'{k+1}/{len(items)} traces, {time.time()-t0:.0f}s',flush=True)
    key=lambda d:d['trace'] if 'trace' in d else d['seed']
    runs.sort(key=lambda d:(d['trace'],d['config'])); srcs.sort(key=lambda d:(d['trace'],d['config'],d['source']))
    oracle.sort(key=key); feats.sort(key=key)
    def write(name,rows,fields=None):
        with (out/name).open('w',newline='') as fh:
            w=csv.DictWriter(fh,fieldnames=fields or list(rows[0])); w.writeheader(); w.writerows(rows)
    write('runs.csv',runs,RUN_FIELDS); write('sources.csv',srcs,SRC_FIELDS); write('oracle.csv',oracle); write('traces.csv',feats)
    if logs:
        (out/'decisions').mkdir(exist_ok=True)
        for c,itm in logs.items():
            safe=''.join(ch if ch.isalnum() or ch in '._-' else '_' for ch in c)
            with gzip.open(out/'decisions'/f'{safe}.jsonl.gz','wt') as fh:
                fh.write('# events: [t, kind, source, chunk, request_id, MiB transferred]\n')
                for x in itm: fh.write(json.dumps(x)+'\n')
    (out/'manifest.json').write_text(json.dumps(dict(split=a.split,n_traces=len(items),configs=len(known),code_sha256=code_hash(),
        python=sys.version,platform=platform.platform(),prereg_sha256=hashlib.sha256(prereg.read_bytes()).hexdigest() if prereg.exists() else None,
        seconds=round(time.time()-t0,1),log_configs=a.log_configs),indent=2)+'\n')
    print(f'{len(items)} traces, {len(runs)} runs in {time.time()-t0:.0f}s -> {out}')

if __name__=='__main__': main()
