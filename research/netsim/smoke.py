"""Smoke comparison of baselines and idal_joint variants (not a pre-registered experiment).
   python research/netsim/smoke.py household_mixed,game_release 100 2   # families, users, hours"""
import sys, time, warnings; warnings.filterwarnings('ignore')
sys.path.insert(0, __import__('os').path.abspath(__import__('os').path.join(__import__('os').path.dirname(__file__), '..', '..')))
from research.netsim.world import make_world
from research.netsim.arms import make_arm
from research.netsim.coordinator import make_joint
from research.netsim.engine import Engine
fams = sys.argv[1].split(','); n = int(sys.argv[2]); hours = float(sys.argv[3])
for fam in fams:
    w = make_world('test', fam, 0, n, hours=hours); print(fam, len(w.requests), flush=True)
    arms = [make_arm(a) for a in ('do_like', 'shared_fair', 'lpmpc_indep')] + [make_joint(v) for v in ('centralized', 'hierarchical', 'decentralized')]
    for a in arms:
        t0 = time.time(); e = Engine(w, a); s = e.run()
        print(f"  {a.name:28s} ${s['cost_total']:7.2f} ext {s['ext_mib']/1024:5.0f}GB met {s['n_met']}/{s['n_files']} unf {s['n_unfinished']} stall {s['stall_s']:5.0f} msgs {s['ctrl_msgs']} wall {time.time()-t0:4.0f}s", dict(getattr(a, 'stats', {})), flush=True)
