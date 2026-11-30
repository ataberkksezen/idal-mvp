"""Oracle headroom sweep (Phase 8, small instances; fresh seed string 'v6oracle', 10 users, 1 h arrivals).
For each instance: simulate every arm on the file-only world; then the clairvoyant MILP gives
  - max_met: the most deadlines any schedule meets;
  - joint(M): min cost meeting >= M deadlines, for each arm's M  -> headroom_arm = 1 - joint(M)/cost_arm;
  - static(M_ref): same with fixed per-household shares of shared links (no link coordination), at the
    strongest-conventional reference M  -> value of shared-link coordination = 1 - joint/static.
    python -m research.netsim.oracle_run OUT.jsonl [workers]
"""
import json, os, sys, time, warnings
from concurrent.futures import ProcessPoolExecutor, as_completed

FAMS = ('household_mixed', 'game_release', 'patch_day', 'model_sites', 'office_site', 'congested_evening',
        'metered_mobile', 'n1_single_flat', 'n2_urgent_uncongested', 'n3_single_vendor')
ARMS = ('cdn_only', 'cdn_cache', 'p2p_assisted', 'do_like', 'shared_fair', 'ecdn_like', 'coop_cost',
        "lpmpc_indep{cdn_set='cheapest'}", 'lpmpc_indep', 'lpmpc_ba', 'joint:hierarchical')

def instance(args):
    warnings.filterwarnings('ignore')
    fam, idx = args
    from .world import make_world
    from .oracle import file_world, solve, max_met
    from .engine import Engine
    from .devrun import build_arm
    w = file_world(make_world('v6oracle', fam, idx, 10, hours=1.))
    out = dict(family=fam, index=idx, n_req=len(w.requests), arms={})
    if not w.requests: return out
    last = 0.
    for spec in ARMS:
        a = build_arm(spec); e = Engine(w, a); s = e.run()
        out['arms'][spec] = dict(cost=s['cost_total'], met=s['n_met'], n=s['n_files'], unfinished=s['n_unfinished'])
        last = max(last, max(r['done'] for r in e.rows))
    H = last + 60.                                     # the oracle may take as long as the slowest arm
    ds = 2.
    out.update(horizon_s=H, ds=ds)
    from . import oracle as O
    O.DSLOT[0] = ds
    t0 = time.time()
    out['max_met'] = max_met(w, H)
    out['n_slots'] = O.build(w, H)[-1]['n_slots']
    cache = {}
    for spec, r in out['arms'].items():
        M = r['met']
        if M not in cache: cache[M] = solve(w, H, M, time_limit=900.)
        r['oracle'] = {k: v for k, v in cache[M].items() if k in ('cost', 'met', 'status', 'mip_gap', 'bound', 'by', 'unfinished_mib')}
    ref = max((out['arms'][a]['met'] for a in ('do_like', 'shared_fair')), default=None)
    out['ref_met'] = ref
    out['joint_ref'] = {k: v for k, v in (cache.get(ref) or solve(w, H, ref, time_limit=900.)).items() if k in ('cost', 'met', 'status', 'bound')}
    out['static_ref'] = {k: v for k, v in solve(w, H, ref, variant='static', time_limit=900.).items() if k in ('cost', 'met', 'status', 'bound')}
    out['oracle_wall_s'] = time.time() - t0
    return json.loads(json.dumps(out, default=float))

if __name__ == '__main__':
    path = sys.argv[1]; workers = int(sys.argv[2]) if len(sys.argv) > 2 else 7
    done = set()
    if os.path.exists(path):
        for line in open(path): d = json.loads(line); done.add((d['family'], d['index']))
    jobs = [(f, i) for f in FAMS for i in range(3) if (f, i) not in done]
    print(len(jobs), 'instances', flush=True)
    with ProcessPoolExecutor(workers) as ex, open(path, 'a') as f:
        futs = {ex.submit(instance, j): j for j in jobs}
        for fu in as_completed(futs):
            try: d = fu.result()
            except Exception as e: print('FAILED', futs[fu], repr(e), flush=True); continue
            f.write(json.dumps(d) + '\n'); f.flush()
            print(d['family'], d['index'], 'req', d['n_req'], 'maxmet', d.get('max_met'), 'ref', d.get('ref_met'),
                  'joint', d.get('joint_ref', {}).get('cost'), 'static', d.get('static_ref', {}).get('cost'),
                  'wall', round(d.get('oracle_wall_s', 0)), flush=True)
