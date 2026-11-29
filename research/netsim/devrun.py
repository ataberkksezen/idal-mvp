"""Parallel runner for (world x arm-spec) jobs with a resumable jobs.jsonl.

An arm spec is 'name' or 'name{k=v,...}' (values parsed as Python literals), or 'joint:variant{...}'.
    python -m research.netsim.devrun OUT.jsonl SPLIT FAMILIES INDICES USERS HOURS ARMSPEC[;ARMSPEC...] [workers]
e.g. python -m research.netsim.devrun r.jsonl test game_release 0 100 2 "do_like;lpmpc_indep;lpmpc_ba{pull_through=True}"
"""
import ast, json, os, sys, time, warnings
from concurrent.futures import ProcessPoolExecutor, as_completed

def parse_spec(spec):
    name, kw = spec, {}
    if '{' in spec:
        name, rest = spec.split('{', 1); rest = rest.rstrip('}')
        for part in filter(None, rest.split(',')):
            k, v = part.split('=', 1); kw[k.strip()] = ast.literal_eval(v.strip())
    return name, kw

def build_arm(spec):
    name, kw = parse_spec(spec)
    if name.startswith('joint:'):
        from .coordinator import make_joint
        a = make_joint(name.split(':', 1)[1])
        for k, v in kw.items(): setattr(a, k, v)
    else:
        from .arms import make_arm
        a = make_arm(name, **kw)
    a.name = spec
    return a

def job(args):
    warnings.filterwarnings('ignore')
    split, fam, idx, n, hours, spec = args
    from .world import make_world
    from .engine import Engine
    w = make_world(split, fam, idx, n, hours=hours)
    a = build_arm(spec); e = Engine(w, a)
    c0 = time.process_time(); s = e.run()
    s['cpu_s'] = dict(s['cpu_s']); s['job_cpu_s'] = time.process_time() - c0
    s.update(split=split, family=fam, index=idx, spec=spec, hours=hours, ba_stats=dict(e.ba_stats),
             coord_stats=dict(getattr(a, 'stats', {})))
    s['rows'] = e.rows
    return json.loads(json.dumps(s, default=float))

def key(d): return (d['split'], d['family'], d['index'], d['n_users'], d['hours'], d['spec'])

def run(out, jobs, workers=7):
    done = set()
    if os.path.exists(out):
        with open(out) as f:
            for line in f:
                try: done.add(key(json.loads(line)))
                except Exception: pass
    todo = [j for j in jobs if (j[0], j[1], j[2], j[3], j[4], j[5]) not in done]
    print(f'{len(jobs)} jobs, {len(todo)} to run', flush=True)
    with ProcessPoolExecutor(workers) as ex, open(out, 'a') as f:
        futs = {ex.submit(job, j): j for j in todo}
        for fu in as_completed(futs):
            j = futs[fu]
            try: d = fu.result()
            except Exception as e:
                print('FAILED', j, repr(e), flush=True); continue
            f.write(json.dumps(d) + '\n'); f.flush()
            print(f"{d['family']:16s} {d['index']} n={d['n_users']} {d['spec']:42s} ${d['cost_total']:8.2f} met {d['n_met']}/{d['n_files']} "
                  f"stall {d['stall_s']:6.0f} cpu {d['job_cpu_s']:5.0f}s", flush=True)

if __name__ == '__main__':
    out, split, fams, idxs, n, hours, specs = sys.argv[1:8]
    workers = int(sys.argv[8]) if len(sys.argv) > 8 else 7
    jobs = [(split, fam, int(i), int(n), float(hours), s) for fam in fams.split(',') for i in idxs.split(',') for s in specs.split(';')]
    run(out, jobs, workers)
