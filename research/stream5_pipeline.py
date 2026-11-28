"""Self-driving, resumable iteration-5 pipeline: needs no human or agent between stages.

    py -3 -m research.stream5_pipeline

Safe to rerun at any time (after a crash, restart or power loss): every simulation job is
checkpointed in research_results_v5/<split>/jobs.jsonl, and every stage below is skipped when
already complete. Progress is logged to research_results_v5/PIPELINE_STATUS.txt.
  1. dev run, then dev reports
  2. primary IDAL chosen by the rule pre-registered in research/PREREGISTRATION_V5.md
     (written before any dev result was seen); saved to research_results_v5/primary.json
  3. freeze: dev summary and SHA-256 of every research/*.py and poc/*.py appended to the
     pre-registration (once only)
  4. v5final run, once (resumes if interrupted; never re-generated from scratch)
  5. final reports: research_results_v5/final/report.md and preregistered.md
"""
import hashlib, json, multiprocessing as mp, sys, time, traceback
from pathlib import Path
from . import stream5_experiment as E
from . import stream5_analysis as A

ROOT=Path(__file__).resolve().parent; OUT=E.OUT; STATUS=OUT/'PIPELINE_STATUS.txt'; PRIMARY=OUT/'primary.json'
MARK='## Dev results, primary choice and frozen files (appended by research/stream5_pipeline.py)'

def log(msg):
    OUT.mkdir(parents=True,exist_ok=True); line=f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {msg}"
    with STATUS.open('a',encoding='utf-8') as fh: fh.write(line+'\n')
    print(line,flush=True)

def select_primary():
    """Pre-registered rule: among idal and idal_lean, the lower dev cost per GB among those
    service-equivalent to hybrid_aware (all four margins); if none, the lower dev rebuffer ratio."""
    if PRIMARY.exists(): return json.loads(PRIMARY.read_text())['primary']
    by=A.load('dev'); ids=sorted(by['hybrid_aware']); S=A.Stats(by,ids); rows=[]
    for c in ('idal','idal_lean'):
        cmp=S.compare(c,'hybrid_aware')
        rows.append(dict(candidate=c,service_equivalent=cmp['service_equivalent'],non_inferior=cmp['non_inferior'],
                         cost_per_gb=S.cpg(c,ids),rebuffer=S.metric(c,ids,'rebuffer'),savings_vs_hybrid=cmp['savings'][0]))
    eq=[r for r in rows if r['service_equivalent']]
    pick=min(eq,key=lambda r:r['cost_per_gb']) if eq else min(rows,key=lambda r:r['rebuffer'])
    PRIMARY.write_text(json.dumps(dict(primary=pick['candidate'],rule_branch='cost among equivalent' if eq else 'no candidate equivalent: lower rebuffer',
                                       candidates=rows),indent=1,default=str))
    return pick['candidate']

def freeze(primary):
    pre=E.PREREG; text=pre.read_text(encoding='utf-8')
    if MARK in text: return
    d=json.loads(PRIMARY.read_text()); L=['',MARK,'',f"Frozen on {time.strftime('%Y-%m-%d %H:%M')}, before any `v5final` workload was generated.",'',
        f"**Primary IDAL = `{primary}`** (rule branch: {d['rule_branch']}).",'',
        '| candidate | dev $/GB | dev rebuffer ratio | dev savings vs hybrid_aware | non-inferiority startup / rebuffer / bitrate / QoE | service-equivalent |','|---|---|---|---|---|---|']
    for r in d['candidates']:
        ni=r['non_inferior']
        L.append(f"| `{r['candidate']}` | {r['cost_per_gb']:.5f} | {100*r['rebuffer']:.2f}% | {100*r['savings_vs_hybrid']:.1f}% | "
                 f"{'/'.join('Y' if ni[k] else 'n' for k in ('startup','rebuffer','mbit','qoe'))} | {r['service_equivalent']} |")
    L+=['','Dev reports: `research_results_v5/dev/report.md`, `research_results_v5/dev/preregistered.md`.','','### Frozen files (SHA-256)','']
    files=sorted((ROOT).glob('*.py'))+sorted((ROOT.parent/'poc').glob('*.py'))+[PRIMARY]
    L+=[f'- `{f.relative_to(ROOT.parent).as_posix()}`: `{hashlib.sha256(f.read_bytes()).hexdigest()}`' for f in files]
    pre.write_text(text.rstrip('\n')+'\n'+'\n'.join(L)+'\n',encoding='utf-8')

def main():
    workers=max(1,mp.cpu_count()-1)
    try:
        log('pipeline start (resumes from checkpoints)')
        E.run_split('dev',False,workers); A.report('dev','idal_lean'); log('dev complete; dev reports written')
        primary=select_primary(); log(f'primary IDAL = {primary}')
        freeze(primary); log('pre-registration frozen (dev summary + code hashes)')
        E.run_split('final',True,workers); log('final complete')
        A.report('final',primary); log('final reports written: research_results_v5/final/report.md, preregistered.md')
        log('PIPELINE DONE')
    except SystemExit as e:
        log(f'stopped: {e}'); raise
    except Exception:
        log('ERROR\n'+traceback.format_exc()); raise

if __name__=='__main__': main()
