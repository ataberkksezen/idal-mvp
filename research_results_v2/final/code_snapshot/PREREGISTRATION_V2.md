# IDAL v2 study — pre-registration

Frozen on 2026-11-28, before any v2 run on the final split. Everything below was decided on the v2 train split (1,520 traces) and dev split (760 traces).

The iteration-1 final split (`research_results/final`) was run once and has been reported. Its traces come from generator v1 and are never reused here.

## Environment (generator `idal-trace-v2`, `research/traces_v2.py`)

The generator has 24 scenario families covering the 28 requested environment types. File size, chunk size, deadline slack and pricing structure are sampled in every family.

- **Train/dev families (19):**
  - stable
  - cdn_sudden_congestion
  - cheap_sudden_congestion
  - peer_disconnections
  - correlated_congestion
  - independent_congestion
  - limited_upload
  - receiver_bottleneck
  - unavailable_cache
  - partial_availability
  - high_latency
  - packet_loss
  - expensive_reliable
  - cheap_unreliable
  - cheap_reliable
  - cdn_optimal
  - impossible_deadline
  - unpredictable_failures
  - mixed
- **Held out entirely (final only):** cdn_gradual_congestion, multi_failure, upstream_bottleneck, rapid_flapping, predictable_congestion.
- **Held-out parameter ranges (final only):**
  - sizes of 1 and 64 MiB
  - chunks of 128 KiB and 1 MiB
  - deadline slack of 0.5–0.8 or 6–10
  - flat pricing, and cdn_commit pricing (where the edge costs more than the CDN)
- **Final split (2,340 traces), in three groups:**
  - `final_iid`: train families with new seeds, 760 traces.
  - `final_heldout_family`: the held-out families, 500 traces.
  - `final_extended_range`: train families with held-out ranges, 380 traces.
- **Model changes from v1:**
  - A handshake cost on cold connections, with keep-alive reuse.
  - Loss-burst resets of in-flight transfers.
  - Shared upstream groups.
  - Variable chunk size.
  - Backup source = the most expensive complete source.

## Algorithms (`research/policies.py`, `config_grid_v2`: 82 deployable configs)

- **Conventional:**
  - cdn_only
  - hybrid_all
  - hybrid_aware (the pre-registered **baseline**)
  - cheap_first
  - cheap_deadline, including probe variants
- **IDAL:** idal_basic and idal.
- **Phase C (new, non-ML):**
  - lp_mpc (C1, minimum-cost LP allocation)
  - mpc_holt (C2, MPC with a Holt forecast)
  - robust_mpc (C3, lower-confidence capacities)
  - chance (C4, Monte Carlo chance-constrained insurance)
  - The C5 options: early probe and a connection cap.
- **Diagnostic (6, not deployable):** lp_mpc_nowcast.
- **Ablations (4):** keep-alive reuse disabled.
- **Changes made after inspecting train results** (development, not findings):
  - The chance policy's feasibility check was changed to Hall's condition after a train smoke test showed under-insurance.
  - Its grid was extended with q = 0.999 and safety 1.3/1.6.

## Frozen selection (`research_results_v2/selection.json`, SHA-256 `c7657d67c914afe15cd33671eed85ded467b66a65431841021aa227b6bb519b1`)

The baseline is `hybrid_aware`, with train success 67.17% and cost 0.672.

At target 0 pp (train success ≥ the baseline's):
- best deployable: `lp_mpc[s=1.3,d=1.0,probe]`
- cheap_deadline: `cheap_deadline[s=1.3,d=0.1,probe]`, which is also the strongest conventional
- robust_mpc: `robust_mpc[z=0.5,s=1.0]`
- idal, chance and mpc_holt: none reach the target

At −2 pp:
- `idal[s=1.3,d=0.3]`
- `chance[q=0.99,s=1.3,probe]`
- `mpc_holt[s=1.3]`
- `lp_mpc[s=1.3,d=1.0]`

At −5 pp the selections are as listed in the file.

## Primary analyses on final (`research/analysis_v2.py --evaluate final`)

Each analysis is reported for all traces and for each of the three groups.

1. **Maximum feasible reliability:** the bracket from a known feasible schedule to LP feasibility, plus the exact subset.
2. **Cost-savings ceiling against the baseline, at the baseline's reliability.** Same-trace LP-bound and best-known savings, with paired bootstrap CIs (2,000 resamples, seed 20261128). For each of 10/20/30/40/50%:
   - "certainly achievable with perfect foresight" if the best-known CI lower bound is ≥ the threshold
   - "ruled out" if the LP CI upper bound is < the threshold
   - otherwise "possible, not established"
3. **Completion time against the baseline:** the median per-trace reduction for the oracle lower bound, the fastest known schedule and the fastest deployable config. Also the share of traces that are ≥ 30% faster.
4. **Equivalent reliability:** success difference against the baseline, McNemar test, and savings against the baseline and against the strongest conventional config. Equivalent means the CI lower bound on the success difference is ≥ −2 pp.
5. **Success on traces with a known feasible schedule,** for the 99% target.
6. **Gap to the optimum** for the selected configs.
7. **Per-family table** with opportunity classes: high ≥ 40%, moderate 20–40%, low < 20% mean best-known headroom.
8. **Overhead:** decision time per download and per decision, wasted traffic as a share of the file, and cold connections. Also the reuse ablation.

## Decision rules

- **30% target met by a deployable algorithm:** some deployable selection is equivalent to the baseline and its savings CI lower bound is ≥ 30%. This is checked on all final traces and per group.
- **Generalisation:** a selection *generalises* to the held-out families or the extended ranges if, in that group, it is equivalent to the baseline and its savings CI lower bound is > 0.
- **99% reliability:** met only if success on known-feasible traces is ≥ 99%.

## HTTP validation (`research/http_replay.py --v2 --split final --final`)

- Traces: 40 final traces, sampled at an even stride across all final items, size ≤ 8 MiB.
- Configs:
  - `hybrid_aware`
  - `cheap_deadline[s=1.3,d=0.1,probe]`
  - `lp_mpc[s=1.3,d=1.0,probe]`
  - `robust_mpc[z=0.5,s=1.0]`
  - `chance[q=0.999,s=1.6,probe]`
- The keep-alive client is used.
- Reported: outcome agreement with the simulator, and cost and time ratios.

## Decision traces

Event logs on final for the 5 HTTP configs plus `idal[s=1.3,d=0.3]`.

## Known limitations, stated before the final results

- Same model caveats as iteration 1.
- Prices are normalised to CDN = 1.
- Families and their parameter ranges are design choices.
- The chance policy's internal model (independent sources, no bottleneck knowledge) is deliberately simple.
- The oracle uses perfect foresight.
- Adaptive chunk sizing was not implemented: chunk size is fixed per trace, and only compared across traces.

## Code frozen for the final run (SHA-256)

- `__init__.py`: `865710eb92ac7a1a664c5e6a57febcc3c4f0525e7d419d8fff7beab70e1b1a33`
- `analysis.py`: `c7027d997ddfed53d91e756004409a0ec234638d82d1af85abceae12f3853276`
- `analysis_v2.py`: `a68b4d84e4166f2b7124286c79897092fe0fce16066ebd2788fe73043fa6d6c3`
- `experiment.py`: `8c5b311ec06b10a8da36fb43b2513b6ef3fccffa1cb5fe7928ae5a1476036091`
- `experiment_v2.py`: `cddf10c50319aa58ab8b4960de5049ba3a2c0ef9804b75e7a722bd9528438775`
- `http_replay.py`: `e1268ff93e2fb92b066a84fafe56f56e63ebbeace2b5ab76529049e12c00feaf`
- `lp.py`: `eacb1859125dfdd88f1a20aa1320921097363d8b93cb1fda1a79e102aa4eae7f`
- `oracle.py`: `8f1ff4c0672e0d46fba7bf7e2161168322d1b1150d1bb54467c7b2bae194c1d2`
- `policies.py`: `8393a3ed13a9bb34966e85bb32dba4c70406b96f866d4a4a7922f87715c7264d`
- `sim.py`: `1f0580ee52c537ecedfbbc657f250b332021fe0ca08cbc572ffe3e0658a193b8`
- `test_research.py`: `9fe60f8f90b1dc83d8d6215156418f8a629e63d9e73d088eb674fe0a1f3232de`
- `traces.py`: `f3abe32057e58e214973e08b8f7469375fa84ac69c4b9915c874357fefd1a3db`
- `traces_v2.py`: `5b48304cd9270bc96231f4392f4b45167a19b2be519edb21f671e16040253f52`

Dev HTTP check (40 traces, 5 configs, keep-alive client): deadline outcomes agreed with the simulator on 87.5-95% of runs. HTTP cost was 10-19% higher than simulated, and HTTP time ~5-8% longer. The excess concentrates in cheap_sudden_congestion, where slower real transfers miss the deadline and the endgame rule then duplicates straggling chunks onto the CDN. The ordering of methods by cost was the same over HTTP and in simulation. Before this check, the replay server was changed to pace in ~20 ms blocks (8-64 KiB) so that cancelled requests are not charged a whole 64 KiB block.
