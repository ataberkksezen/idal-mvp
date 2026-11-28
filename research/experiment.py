"""Run every deployable configuration and the oracle on one trace split.

    py -3 -m research.experiment --split train
    py -3 -m research.experiment --split final --final --log-configs <config ids...>

Writes research_results/<split>/{runs,sources,oracle,traces}.csv and manifest.json, plus
decisions/<config>.jsonl.gz event logs for --log-configs. The final split refuses to run unless
--final is given and research/PREREGISTRATION.md exists; its SHA-256 goes into the manifest.
"""
import argparse, csv, gzip, hashlib, json, multiprocessing as mp, platform, sys, time
from pathlib import Path
from .traces import make_trace, split_seeds, SPLITS
from .sim import simulate, context
from .policies import config_grid, make_policy
from .oracle import oracle_row, diagnostic_grid, NowcastLpMpc

ROOT=Path(__file__).resolve().parent
OUT=ROOT.parent/'research_results'
RUN_FIELDS=['seed','config','family','safety','degrade','completed','seconds','deadline_met','norm_cost','cost',
            'sent_mib','wasted_mib','failures','timeouts','cancelled','duplicate_requests']
SRC_FIELDS=['seed','config','source','requests','ok','down','dropped','timeouts','cancelled','sent_mib','useful_mib']

def code_hash():
    h=hashlib.sha256()
    for p in sorted(ROOT.glob('*.py')): h.update(p.name.encode()); h.update(p.read_bytes())
    return h.hexdigest()

def work(args):
    seed,log_configs=args
    tr=make_trace(seed); ctx=context(tr); runs=[]; srcs=[]; logs={}
    for cid,fam,kw in config_grid()+diagnostic_grid():
        log=[] if cid in log_configs else None
        pol=NowcastLpMpc(ctx,tr,**kw) if fam=='lp_mpc_nowcast' else make_policy(fam,ctx,**kw)
        r=simulate(tr,pol,log=log)
        runs.append(dict(seed=seed,config=cid,family=fam,safety=kw.get('safety',''),degrade=kw.get('degrade',''),
                         **{k:(round(r[k],6) if isinstance(r[k],float) else r[k]) for k in RUN_FIELDS[5:]}))
        for s,v in r['per_source'].items():
            srcs.append(dict(seed=seed,config=cid,source=s,**{k:(round(x,6) if isinstance(x,float) else x) for k,x in v.items()}))
        if log is not None: logs[cid]=log
    o={k:(round(v,6) if isinstance(v,float) else v) for k,v in oracle_row(tr).items()}
    feat=dict(seed=seed,**tr.features,price_edge=round(tr.price['edge'],4),
              concurrency='/'.join(str(tr.concurrency[s]) for s in tr.sources))
    return runs,srcs,o,feat,logs

def main():
    p=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--split',choices=SPLITS,required=True)
    p.add_argument('--final',action='store_true',help='required to run the untouched final split')
    p.add_argument('--log-configs',nargs='*',default=[],help='config ids whose decision traces to record')
    p.add_argument('--limit',type=int,help='only the first N seeds (smoke tests; not for reported results)')
    p.add_argument('--workers',type=int,default=max(1,mp.cpu_count()-1))
    a=p.parse_args()
    prereg=ROOT/'PREREGISTRATION.md'
    if a.split=='final':
        if not a.final or not prereg.exists(): p.error('final split needs --final and a frozen research/PREREGISTRATION.md')
    known={c for c,_,_ in config_grid()+diagnostic_grid()}
    if set(a.log_configs)-known: p.error(f'unknown configs: {sorted(set(a.log_configs)-known)}')
    seeds=split_seeds(a.split)[:a.limit] if a.limit else split_seeds(a.split)
    out=OUT/(a.split if not a.limit else f'{a.split}-limit{a.limit}'); out.mkdir(parents=True,exist_ok=True)
    t0=time.time(); runs=[]; srcs=[]; oracle=[]; feats=[]; logs={c:[] for c in a.log_configs}
    with mp.Pool(a.workers) as pool:
        for k,(r,s,o,f,lg) in enumerate(pool.imap(work,[(sd,frozenset(a.log_configs)) for sd in seeds],chunksize=4)):
            runs+=r; srcs+=s; oracle.append(o); feats.append(f)
            for c,events in lg.items(): logs[c].append({'seed':f['seed'],'events':events})
            if (k+1)%100==0: print(f'{k+1}/{len(seeds)} traces, {time.time()-t0:.0f}s',flush=True)
    def write(name,rows,fields=None):
        with (out/name).open('w',newline='') as fh:
            w=csv.DictWriter(fh,fieldnames=fields or list(rows[0])); w.writeheader(); w.writerows(rows)
    write('runs.csv',runs,RUN_FIELDS); write('sources.csv',srcs,SRC_FIELDS); write('oracle.csv',oracle); write('traces.csv',feats)
    if logs:
        (out/'decisions').mkdir(exist_ok=True)
        for c,items in logs.items():
            safe=c.replace('[','_').replace(']','').replace(',','_').replace('=','')
            with gzip.open(out/'decisions'/f'{safe}.jsonl.gz','wt') as fh:
                fh.write('# events: [t, kind, source, chunk, request_id, MiB transferred]\n')
                for item in items: fh.write(json.dumps(item)+'\n')
    manifest=dict(split=a.split,seeds=[seeds[0],seeds[-1]],n_traces=len(seeds),configs=len(known),
                  code_sha256=code_hash(),python=sys.version,platform=platform.platform(),
                  prereg_sha256=hashlib.sha256(prereg.read_bytes()).hexdigest() if prereg.exists() else None,
                  seconds=round(time.time()-t0,1),log_configs=a.log_configs)
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(f'{len(seeds)} traces, {len(runs)} runs in {time.time()-t0:.0f}s -> {out}')

if __name__=='__main__': main()
