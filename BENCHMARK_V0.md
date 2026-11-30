> This was the repository README during the v0.1–v0.3 feasibility benchmark and iterations 1–4. It is kept unchanged below for its run instructions and results. For an overview of the whole project, see [README.md](README.md).

# IDAL v0.1 — feasibility benchmark

A minimal cost-aware multi-source downloader. No external dependencies, API keys, Docker, real CDN, or AI training needed. Python 3.10+; designed to run on Windows, macOS and Linux. Tested here on Linux only.

## Run

Extract the ZIP, open a terminal in the `idal-mvp` folder, and run:

```powershell
py -3 benchmark.py
```

On Linux/macOS, or if `py` is unavailable:

```bash
python3 benchmark.py
```

For a repeated benchmark (more useful than the bundled smoke test):

```powershell
py -3 benchmark.py --repeats 10 --output results-repeat
```

Change file size and SLA independently, e.g. `--size-mib 16 --deadline 3`, or select scenarios with `--scenarios stable cheap_slowdown peer_dropout cdn_best`. The default deadline is 1.5 seconds for 8 MiB. Stop with Ctrl+C. Each run starts a loopback-only HTTP server on an ephemeral port. No external network traffic is needed.

## What the experiment does

- Creates deterministic random bytes and 256 KiB chunks with SHA-256 hashes.
- Downloads real bytes via HTTP from three logical sources on localhost. A peer can provide 75% of the chunks; edge and CDN can provide all chunks.
- Emulates source latency and goodput by pacing 64 KiB response blocks. Changes source conditions partway through certain transfers. A peer dropout can truncate a response.
- Runs methods independently, with matched content, initial estimates, scenarios and per-source concurrency (one request per source). Hybrid-all is a simple work-conserving baseline; cheap-first is a fixed cost-aware baseline. Cheap-deadline is a stronger fixed baseline: it uses only the cheap sources while their projected finish meets the deadline (same 15% margin as IDAL) and otherwise adds the CDN. Its threshold is not tuned. Select methods with `--methods`.
- Deadline-aware methods (`cheap_deadline`, `idal`) also get three transfer features. Requests time out adaptively, after about 4x the expected chunk time (minimum 0.3 s), instead of after a fixed 5 s. An overdue in-flight request immediately lowers its source's speed estimate. In the endgame, an idle source re-requests a straggling chunk; the first copy to arrive wins and the other is cancelled. A duplicate is only sent when the straggler threatens the deadline. They also apply a recoverability gate, `--degrade` (default 1, which turns it off; see the held-out results below). A cheap plan is allowed only while the deadline could still be met if every non-CDN source suddenly dropped to that fraction of its estimated speed. Otherwise all sources are used until the plan becomes safe again. In practice this buys the CDN early as insurance and drops it once enough work is done. `idal_basic` is the v0.1 IDAL without these features, kept as an ablation. The other baselines keep the v0.1 behaviour.
- IDAL enumerates eligible source subsets, estimates aggregate completion time and coverage constraints, and chooses the least expensive predicted blend that can meet the remaining deadline with a 15% safety margin. If none appears feasible, it uses all available sources. Goodput is updated by exponential smoothing. Failures cause requeue and temporary source backoff.
- Reconstructs every byte and verifies the whole-file SHA-256. Records elapsed time, deadlines, retries, source bytes and synthetic payload cost.

## Files

- `benchmark.py`: runnable source code
- `results/raw.csv`: 16 actual local test runs (one per method/scenario)
- `results/summary.json`: grouped results from that initial test
- `results-v2/`: 5 repeats per method and scenario with the v0.2 methods and no recoverability gate (`--degrade 1`), run on Windows
- `results-v3/`: the same with `--degrade 0.1` (`--repeats 5 --degrade 0.1 --output results-v3`)
- `results-random/train/`: `--degrade` sweep on 12 random training traces (`--scenarios random --repeats 12 --trace-seed-base 0`)
- `results-random/test/`: 24 held-out random traces (`--trace-seed-base 1000`), all methods with `--degrade 1` (`d1/`) plus the deadline-aware methods with `--degrade 0.1` (`d0.1/`)

The `random` scenario (`--scenarios random`) draws one seeded trace per repeat, with seed = `--trace-seed-base` + repeat index. Each trace has random base goodput per source (CDN 4-12, edge 1-8, peer 0.5-5 MiB/s). Each cheap source has a 50% chance of slowing down at a random time between 0.1 and 1.0 s, to 5-50% of its speed or, one time in five, to zero. Use seeds from 0 for tuning and from 1000 for held-out results.
- `benchmark.v0.1.py.bak`: the original v0.1 script

The default command writes fresh results to `results/`; use `--output results-repeat` to preserve the original smoke test. `*_mib` represents body bytes written by the logical server, including partial and duplicate responses; `*_verified_mib` represents accepted chunks. `wasted_mib` is bytes sent minus file size. `timeouts`, `duplicates` and `cancelled` count request outcomes. Headers and other overhead are not priced.

## Interpretation and limitations

This is a feasibility spike, not a production or research-grade benchmark. In the bundled run IDAL met all four deadlines at lower synthetic cost than hybrid-all, but was slower in all four cases. Cheap-first met two deadlines and was less expensive than IDAL in some scenarios. No new network protocol or machine learning is included. Source discovery and permissions are preconfigured; the edge source is another HTTP endpoint, not a real cache. All sources share one host and no actual peer, CDN, encryption, shared last-mile bandwidth cap, or kernel-level link emulation is involved. Cost weights (CDN 1, edge 0.25, peer 0.05 per MiB), deadline, profiles and heuristic safety margin are experimental choices, not market prices or externally validated assumptions. OS timing variation affects results. The fixed baseline and IDAL do not represent mature competing products. The heuristic's estimates are approximate and the prototype does not guarantee deadline satisfaction. The initial result is one run per condition; do not infer statistical significance.

v0.2 results (`results-v2`, 5 runs each, Windows) are slower overall: cdn-only takes about 2.35 s compared with 2.07 s on Linux, probably because of coarser sleep timing. Cheap-deadline matched IDAL closely on deadline passes in every scenario. On median cost, IDAL was cheaper in `stable` (1.20 vs 1.40), cheap-deadline was cheaper in `peer_dropout` (2.37 vs 2.55), and the two were equal in `cheap_slowdown` and `cdn_best`. IDAL's subset search has not yet shown a clear advantage over this simple threshold rule. In `cheap_slowdown`, every cost-aware method missed all 5 deadlines (about 1.65-1.74 s); only hybrid-all passed. The endgame and adaptive timeouts did not fix this. The loss comes from committing to cheap sources before the slowdown, not from the tail. The new features changed IDAL's times within run-to-run noise. Five runs are still too few for firm conclusions.

With the recoverability gate (`results-v3`), `idal` and `cheap_deadline` each passed 4/5 `cheap_slowdown` runs, up from 0/5, and still passed every run in the other scenarios. The insurance has a price. In `stable`, IDAL's median cost rose from 1.20 to 2.14, which is still below hybrid-all's 3.42. In `cheap_slowdown`, the cost-aware methods now cost about the same as hybrid-all (4.46-4.54) and are slightly less reliable, so they gain nothing there. The 0.1 default was chosen from a sweep (0.5, 0.3, 0.2, 0.1; 3 runs each) on these same scenarios. It sits just below the `cheap_slowdown` drop (to 12-16% of the original speed), so it is tuned to the test set and must be checked on held-out traces. IDAL and cheap-deadline remain close; the subset search still shows no clear advantage.

Held-out check. Before running anything, the selection rule was fixed: on the training traces, pick the `--degrade` value with the lowest mean cost among those that pass at most one fewer deadline than hybrid-all. On 12 training traces hybrid-all passed 11. Only IDAL at `f=1` (10/12, mean cost 3.13) and `f=0.05` (10/12, 3.56) qualified, so the rule chose `f=1`: gate off. Cheap-deadline never reached 10/12; its best pass rate at the lowest cost was also at `f=1`. Pass rates did not fall steadily as `f` grew, which suggests 12 traces are dominated by noise.

Results on the 24 held-out traces (1.5 s deadline, 8 MiB):

| method | deadline passes | mean cost | median s | max s |
|---|---|---|---|---|
| cdn_only | 0/24 | 8.00 | 1.89 | 2.73 |
| hybrid_all | 21/24 | 4.65 | 1.07 | 1.95 |
| cheap_first | 7/24 | 1.33 | 2.34 | 14.33 |
| cheap_deadline (`f=1`) | 17/24 | 3.79 | 1.40 | 1.85 |
| idal_basic | 13/24 | 3.39 | 1.45 | 2.97 |
| idal (`f=1`) | 18/24 | 3.76 | 1.41 | 1.86 |
| cheap_deadline (`f=0.1`) | 19/24 | 4.00 | 1.34 | 1.76 |
| idal (`f=0.1`) | 17/24 | 3.92 | 1.37 | 1.76 |

- The v0.2 transfer features help clearly: IDAL passes 18/24 against 13/24 for `idal_basic`, and its worst time drops from 2.97 s to 1.86 s.
- IDAL costs 19% less than hybrid-all on average but passes 3 fewer deadlines; hybrid-all itself fails 3 traces. That is a cost-for-reliability trade, not a free win.
- The recoverability gate shows no consistent benefit on held-out traces: +2 passes for cheap-deadline and -1 for IDAL, at about 4-6% more cost. The `cheap_slowdown` result above did not generalise, so the default is off.
- IDAL and cheap-deadline are still within one pass and 1% cost of each other. The subset search has not beaten a simple threshold rule.
- 24 traces are still few: a difference of 1-2 passes is within noise.

## Next validation gates

1. Repeat with varied and held-out traces, deadlines and cost ratios. Record deadline pass rates, p95 completion times and mean costs, including failed runs. Add a strong cost-aware baseline with threshold tuning on separate training traces.
2. Add shared bottlenecks, real link emulation and independent physical machines, and measure CPU, memory, wasted bytes and protocol overhead. Compare costs only at comparable quality and reliability.
3. Evaluate real authorized file transfers across distinct network paths; validate actual delivery and peer bandwidth economics.
4. Only then add a small predictive ML model and compare with the same heuristic using held-out traces.

## Research iterations (oracle, simulator, Phase C algorithms)

The results are summarised in [RESEARCH_REPORT.md](RESEARCH_REPORT.md). The comparison audit is in `research/AUDIT.md`, and the frozen analysis plans are `research/PREREGISTRATION*.md`. Everything is standard-library Python 3.10+.

```powershell
py -3 -m unittest research.test_research
py -3 -m research.experiment_v2 --split train
py -3 -m research.analysis_v2 --select --evaluate dev
py -3 -m research.http_replay --v2 --split dev --n 20 --configs hybrid_aware "lp_mpc[s=1.3,d=1.0,probe]"
```

Iteration 3 adds a per-download risk predictor (`research/risk.py`; plan in `research/PREREGISTRATION_V3.md`):

```powershell
py -3 -m research.risk_experiment --split train
py -3 -m research.risk_experiment --fit
py -3 -m research.risk_experiment --evaluate dev
```

Iteration 4 (continuous controller, lateness-priced objective, real 4G/5G traces, streaming benchmark) is in [ITERATION_4_REPORT.md](ITERATION_4_REPORT.md); plan in `research/PREREGISTRATION_V4.md`:

```powershell
py -3 -m research.cpa_experiment --stage base --split train
py -3 -m research.cpa_experiment --select
py -3 -m research.stream_experiment --split dev
```

The real traces must first be placed in `research_data/real_traces/` (see the report for sources and licences).

The final splits (`--split final --final`, `--split final3 --final` for iteration 3, and `v4final` / `v4sfinal` for iteration 4) were each run once, after pre-registration. Re-running them reproduces the same numbers, because the traces are seeded.
