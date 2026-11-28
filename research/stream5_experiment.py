"""Iteration 5 runner: source-population streaming study (research/population.py).

    py -3 -m research.stream5_experiment --split dev
    py -3 -m research.stream5_experiment --split final --final      (needs PREREGISTRATION_V5.md)
    py -3 -m research.stream5_experiment --report final

Workloads are stratified over 8 scenarios (index mod 8). Each (workload, method) pair is one
job; viewers inside a workload share caches, peers and network traces, so all statistics use a
cluster bootstrap over workloads (2,000 resamples, seed 20261128).
"""
import argparse, gzip, json, math, multiprocessing as mp, os, random, sys, time
from pathlib import Path
from .population import make_workload, run, Method, SEG, PRICE_SOURCES

ROOT=Path(__file__).resolve().parent; OUT=ROOT.parent/'research_results_v5'; PREREG=ROOT/'PREREGISTRATION_V5.md'
SCEN=('broadband','mixed','mobile','low_bandwidth','severe_congestion','sparse_peers','popular_event','live_event')
N={'dev':16,'final':32}
BASELINE='hybrid_aware'; STRONG=('cdn_single','edge_first','p2p_hybrid')

def methods():
    L=dict(delivery='lp_mpc',cache_price=True,cdn_set='cheapest')          # lean IDAL: cheapest CDN + edge + peers
    M=[# conventional
       Method('cdn_single','cdn_single'),Method('multicdn_perf','multicdn_perf'),Method('multicdn_cost','multicdn_cost'),
       Method('hybrid_aware','hybrid_aware'),Method('p2p_hybrid','p2p_hybrid',edge=False),Method('p2p_edge_hybrid','p2p_hybrid'),
       Method('edge_first','edge_first'),Method('cheap_deadline','cheap_deadline'),
       Method('edge_first+lfu','edge_first',cache='lfu'),Method('edge_first+gdsf','edge_first',cache='gdsf'),
       # IDAL (LP-MPC core)
       Method('idal','lp_mpc',cache_price=True),Method('idal_lean',**L),
       # availability vs scheduling
       Method('hybrid_cdn_only','hybrid_aware',peers=False,edge=False),Method('lp_cdn_only','lp_mpc',peers=False,edge=False),
       # components on lean IDAL (each changes one capability)
       Method('lean-no_edge',**dict(L,edge=False)),Method('lean-no_peers',**dict(L,peers=False)),
       Method('lean-naive_edge_price',**dict(L,cache_price=False)),Method('lean-random_peers',**dict(L,selection='random')),
       Method('lean+lfu',**dict(L,cache='lfu')),Method('lean+gdsf',**dict(L,cache='gdsf')),Method('lean+prefetch',**dict(L,prefetch=3)),
       Method('lean+adaptive_chunk',**dict(L,chunk='adaptive')),Method('lean+coding',**dict(L,coding=True)),
       Method('lean+multi_interface',**dict(L,multi_if=True)),Method('lean+receiver_aware',**dict(L,receiver_aware=True)),
       # matched content: one fixed rendition (rung 2) for everyone
       Method('fixed:cdn_single','cdn_single',abr='fixed',fixed_rung=2),Method('fixed:edge_first','edge_first',abr='fixed',fixed_rung=2),
       Method('fixed:p2p_hybrid','p2p_hybrid',edge=False,abr='fixed',fixed_rung=2),Method('fixed:hybrid_aware','hybrid_aware',abr='fixed',fixed_rung=2),
       Method('fixed:idal_lean',**dict(L,abr='fixed',fixed_rung=2))]
    for a in ('throughput','bola','mpc'):
        M+=[Method(f'{a}:cdn_single','cdn_single',abr=a),Method(f'{a}:idal_lean',**dict(L,abr=a))]
    return M

def job(args):
    split,i,m=args; W=make_workload('v5'+split,i,SCEN[i%len(SCEN)]); t0=time.time()
    rows,tot=run(W,m)
    agg=dict(workload=i,scenario=W['scenario'],method=m.name,viewers=len(rows),tier=W['tier'],edge_on=W['edge_on'],origin=W['origin'],
             ladder=W['ladder_name'],buffer_cap=W['buffer_cap'],seconds=time.time()-t0,**tot)
    for k in ('cost_usd','stall_s','stalls','played_mib','decide_ms','segments','local'):
        agg[k]=sum(r[k] for r in rows)
    agg['startup_sum']=sum(r['startup'] for r in rows); agg['mbit_seg']=sum(r['mean_mbit']*r['segments'] for r in rows)
    agg['qoe_sum']=sum(r['qoe'] for r in rows); agg['switch_sum']=sum(r['switches'] for r in rows)
    for k in {k for r in rows for k in r if k.startswith('mib_')}: agg[k]=sum(r.get(k,0.) for r in rows)
    agg['fill_usd']=tot.get('fill_mib',0.)/1024*W['origin']+tot.get('prefetch_mib',0.)/1024*W['origin']
    agg['storage_usd']=tot.get('storage_usd',0.)
    return dict(agg=agg,viewers=[dict(r,method=m.name,workload=i,scenario=W['scenario']) for r in rows])

def _done_jobs(ck):
    """(workload, method) pairs already checkpointed; a torn last line (crash mid-write) is ignored."""
    done={}
    if ck.exists():
        for line in ck.read_text(encoding='utf-8').splitlines():
            try: r=json.loads(line)
            except ValueError: continue
            done[(r['agg']['workload'],r['agg']['method'])]=r
    return done

def run_split(split,final,workers):
    """Resumable: every finished (workload, method) job is appended to <split>/jobs.jsonl and
    fsynced at once; a restarted run skips the jobs already there."""
    if split=='final' and (not final or not PREREG.exists()): sys.exit('final needs --final and research/PREREGISTRATION_V5.md')
    os.environ['PYTHONHASHSEED']='0'; out=OUT/split; out.mkdir(parents=True,exist_ok=True)
    ck=out/'jobs.jsonl'; done=_done_jobs(ck)
    jobs=[(split,i,m) for i in range(N[split]) for m in methods() if (i,m.name) not in done]
    # longest first (event workloads) for better load balance
    jobs.sort(key=lambda j:-(SCEN[j[1]%len(SCEN)] in ('popular_event','live_event')))
    print(f'{split}: {len(done)} jobs already checkpointed, {len(jobs)} to run',flush=True)
    t0=time.time()
    if jobs:
        if ck.exists() and ck.stat().st_size and not ck.read_bytes().endswith(b'\n'):
            with ck.open('ab') as fh: fh.write(b'\n')          # close a torn line before appending
        with ck.open('a',encoding='utf-8') as fh, mp.Pool(workers) as pool:
            for k,r in enumerate(pool.imap_unordered(job,jobs,chunksize=1)):
                fh.write(json.dumps(r)+'\n'); fh.flush(); os.fsync(fh.fileno())
                if (k+1)%25==0: print(f'{k+1}/{len(jobs)} jobs {time.time()-t0:.0f}s',flush=True)
    compile_split(split,time.time()-t0)

def compile_split(split,seconds=0.):
    out=OUT/split; done=_done_jobs(out/'jobs.jsonl')
    want={(i,m.name) for i in range(N[split]) for m in methods()}
    missing=want-set(done)
    if missing: sys.exit(f'{split}: {len(missing)} jobs missing; rerun to resume')
    aggs=[done[k]['agg'] for k in sorted(want)]
    (out/'workloads.json').write_text(json.dumps(aggs,indent=0))
    with gzip.open(out/'viewers.jsonl.gz','wt',encoding='utf-8') as fh:
        for k in sorted(want):
            for v in done[k]['viewers']: fh.write(json.dumps(v)+'\n')
    (out/'manifest.json').write_text(json.dumps(dict(split=split,workloads=N[split],methods=[m.name for m in methods()],seconds_last_session=round(seconds),
        prices=PRICE_SOURCES),indent=1))
    print(f'{split}: compiled {len(want)} jobs'); report(split)

# --- analysis ---------------------------------------------------------------------------------------
def report(split):
    out=OUT/split; A=json.loads((out/'workloads.json').read_text())
    by={}
    for a in A: by.setdefault(a['method'],{})[a['workload']]=a
    ids=sorted(by[BASELINE]); rng=random.Random(20261128); B=2000
    boot=[[rng.choice(ids) for _ in ids] for _ in range(B)]
    def tot(m,k,W): return sum(by[m][w].get(k,0.) for w in W)
    def cpg(m,W): return (tot(m,'cost_usd',W)+tot(m,'storage_usd',W))/max(tot(m,'played_mib',W),1e-9)*1024
    def stat(m,W):
        seg=tot(m,'segments',W); vw=tot(m,'viewers',W); watch=seg*SEG
        cdn=tot(m,'mib_cdn_premium',W)+tot(m,'mib_cdn_mid',W)+tot(m,'mib_cdn_budget',W)
        traffic=sum(tot(m,k,W) for k in ('mib_cdn_premium','mib_cdn_mid','mib_cdn_budget','mib_edge','mib_peer','mib_signal'))+tot(m,'fill_mib',W)+tot(m,'prefetch_mib',W)
        return dict(cost_per_gb=cpg(m,W),cdn_share=cdn/max(tot(m,'played_mib',W),1e-9),traffic_ratio=traffic/max(tot(m,'played_mib',W),1e-9),
                    rebuffer_ratio=tot(m,'stall_s',W)/max(watch,1e-9),startup=tot(m,'startup_sum',W)/max(vw,1),
                    mbit=tot(m,'mbit_seg',W)/max(seg,1),qoe=tot(m,'qoe_sum',W)/max(vw,1),decide_ms_per_seg=tot(m,'decide_ms',W)/max(seg,1),
                    peer_share=tot(m,'mib_peer',W)/max(tot(m,'played_mib',W),1e-9),edge_share=tot(m,'mib_edge',W)/max(tot(m,'played_mib',W),1e-9),
                    signal_share=tot(m,'mib_signal',W)/max(tot(m,'played_mib',W),1e-9))
    def ci(f):
        v=sorted(f(W) for W in boot); return (v[int(.025*B)],v[int(.975*B)-1])
    P=[f'# Iteration 5, population streaming study: {split} ({len(ids)} workloads, {sum(by[BASELINE][w]["viewers"] for w in ids)} viewer sessions per method)\n',
       'Cluster bootstrap over workloads. Savings = 1 - cost per delivered GB / reference. Rebuffer ratio = stalled s / played s.\n']
    summ={}
    for ref in [r for r in (BASELINE,'cdn_single','edge_first','p2p_hybrid') if r in by]:
        P.append(f'## Against `{ref}`\n\n| method | $/GB | savings [95% CI] | CDN share | traffic / played | peer | edge | rebuffer ratio (diff pp) [95% CI] | startup (s) diff [95% CI] | Mbit/s (diff %) [95% CI] | QoE diff [95% CI] | ms/segment |')
        P.append('|---|---|---|---|---|---|---|---|---|---|---|---|')
        for m in by:
            if set(by[m])!=set(ids): continue
            if ref!=BASELINE and m.split(':')[0] in ('fixed','throughput','bola','mpc') and not m.startswith(ref.split(':')[0]): pass
            s=stat(m,ids); r=stat(ref,ids)
            sav=lambda W:1-cpg(m,W)/cpg(ref,W); lo,hi=ci(sav)
            drb=lambda W:stat(m,W)['rebuffer_ratio']-stat(ref,W)['rebuffer_ratio']; rl,rh=ci(drb)
            dsu=lambda W:stat(m,W)['startup']-stat(ref,W)['startup']; ul,uh=ci(dsu)
            dmb=lambda W:stat(m,W)['mbit']/stat(ref,W)['mbit']-1; ml,mh=ci(dmb)
            dq=lambda W:stat(m,W)['qoe']-stat(ref,W)['qoe']; ql,qh=ci(dq)
            summ.setdefault(ref,{})[m]=dict(**s,savings=sav(ids),savings_ci=(lo,hi),rebuffer_diff=drb(ids),rebuffer_ci=(rl,rh),startup_diff=dsu(ids),startup_ci=(ul,uh),
                                           mbit_diff=dmb(ids),mbit_ci=(ml,mh),qoe_diff=dq(ids),qoe_ci=(ql,qh))
            P.append(f"| `{m}` | {s['cost_per_gb']:.5f} | {100*sav(ids):.1f}% [{100*lo:.1f}, {100*hi:.1f}] | {100*s['cdn_share']:.0f}% | {s['traffic_ratio']:.3f} | {100*s['peer_share']:.1f}% | {100*s['edge_share']:.1f}% | "
                     f"{100*s['rebuffer_ratio']:.2f}% ({100*drb(ids):+.2f}) [{100*rl:+.2f}, {100*rh:+.2f}] | {s['startup']:.2f} ({dsu(ids):+.2f}) [{ul:+.2f}, {uh:+.2f}] | "
                     f"{s['mbit']:.2f} ({100*dmb(ids):+.1f}%) [{100*ml:+.1f}, {100*mh:+.1f}] | {s['qoe']:.2f} ({dq(ids):+.2f}) [{ql:+.2f}, {qh:+.2f}] | {s['decide_ms_per_seg']:.2f} |")
        P.append('')
    # by scenario (point estimates against cdn_single and hybrid_aware)
    P.append('## By scenario: cost per GB and savings of `idal` (point estimates)\n\n| scenario | workloads | hybrid_aware $/GB | cdn_single $/GB | p2p_hybrid $/GB | idal $/GB | idal vs hybrid | idal vs cdn_single | idal vs p2p_hybrid | idal peer share | idal rebuffer diff vs cdn_single (pp) |')
    P.append('|---|---|---|---|---|---|---|---|---|---|---|')
    for sc in (sorted({by[BASELINE][w]['scenario'] for w in ids}) if all(m in by for m in ('hybrid_aware','cdn_single','edge_first','p2p_hybrid','idal','idal_lean')) else []):
        W=[w for w in ids if by[BASELINE][w]['scenario']==sc]; c={m:cpg(m,W) for m in ('hybrid_aware','cdn_single','edge_first','p2p_hybrid','idal','idal_lean')}
        si=stat('idal_lean',W); sc_=stat('cdn_single',W); bc=min(c['cdn_single'],c['edge_first'],c['p2p_hybrid'])
        P.append(f"| {sc} | {len(W)} | {c['hybrid_aware']:.5f} | {c['cdn_single']:.5f} | {c['edge_first']:.5f} | {c['p2p_hybrid']:.5f} | {c['idal']:.5f} | {c['idal_lean']:.5f} | {100*(1-c['idal_lean']/c['hybrid_aware']):.1f}% | {100*(1-c['idal_lean']/bc):.1f}% | {100*si['peer_share']:.1f}% | {100*(si['rebuffer_ratio']-sc_['rebuffer_ratio']):+.2f} |")
    P.append('')
    (out/'report.md').write_text('\n'.join(P)+'\n',encoding='utf-8'); (out/'summary.json').write_text(json.dumps(summ,indent=1)+'\n',encoding='utf-8')
    print('wrote',out/'report.md')

def main():
    p=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--split',choices=('dev','final')); p.add_argument('--final',action='store_true'); p.add_argument('--report')
    p.add_argument('--workers',type=int,default=max(1,mp.cpu_count()-1)); a=p.parse_args()
    if a.split: run_split(a.split,a.final,a.workers)
    if a.report: report(a.report)

if __name__=='__main__': main()
