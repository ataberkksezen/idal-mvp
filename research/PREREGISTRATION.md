# IDAL oracle study — pre-registration

Written and frozen on 2026-11-28, before any run on the final split. Everything below was decided using the train split (1,000 traces) and the dev split (500 traces) only.

## Question

Can delivery cost be cut substantially further, at equivalent deadline reliability, before any machine learning? In particular, is a 30% cost reduction at equivalent reliability achievable?

## Data

- Generator `idal-trace-v1` (`research/traces.py`). Each trace is fully determined by its seed.
- Splits, with disjoint seeds:
  - train: 0–999
  - dev: 100000–100499
  - final: 200000–200999
- Final has not been run before this document was frozen. The seeds 1000–1023 inspected in the earlier `benchmark.py --scenarios random` work come from a different generator and are not used.
- Each trace draws:
  - File size from 2 to 32 MiB, with 256 KiB chunks.
  - 4 sources (cdn, edge, peer_a, peer_b), with random prices (cdn 1, edge 0.1–0.6, peers 0–0.15) and random latencies.
  - Per-source connection limits.
  - Partial availability of chunks on the edge and peers.
  - Log-normal AR(1) goodput noise.
  - Correlated congestion that hits all cheap sources together, and optionally the CDN and the bottleneck.
  - Poisson outages and permanent peer departures.
  - A shared bottleneck in 50% of traces.
  - A deadline of 0.8–6× slack over the nominal all-source transfer time.

## Algorithms

- **Deployable families** (64 configs, `research/policies.py`): cdn_only, hybrid_all, hybrid_aware, cheap_first, cheap_deadline, idal_basic, idal and lp_mpc.
  - All are swept over safety margins {1.0, 1.15, 1.3, 1.6, 2.2, 3.0}. The deadline-aware families are also swept over recoverability degrade {1, 0.3, 0.1}.
  - hybrid_aware (Hybrid with the deadline-aware transfer features) and lp_mpc (a fluid-LP planner using its own estimates) are new in this iteration.
  - lp_mpc was designed after inspecting train/dev results. It is a pre-registered candidate, not a finding.
- **Diagnostic** (18 configs, not deployable): lp_mpc_nowcast is given true current goodput, never future values.
- **Information boundary:** deployable policies receive only static, advertised metadata and their own request outcomes. This is enforced by the simulator interface and tested in `research/test_research.py`.

## Oracle

- **lp_lb:** a fluid LP lower bound, valid by construction. It uses polymatroid capacity constraints over slots and the bottleneck, plus valid per-connection completion-count cuts.
- **exact:** the true optimum on the exact class (one connection per source, bottleneck never binding). It is replayed in the simulator.
- **approx:** a clairvoyant, simulation-verified schedule search, giving a feasible upper bound. `best_known` = the minimum over approx, exact and any run that met its deadline.

## Frozen selection (from train)

From `research_results/selection.json`, SHA-256 `48b45502245bf6f0e623fdf2f1817b1056302923c09b5fbccd89ecf58dfb684e`:

- **Baseline:** `hybrid_aware`, with train success 62.0% and mean normalised cost 0.648.
- **Targets:** train success ≥ baseline − {0, 2, 5, 10} pp. For each target, each family's selection is its cheapest config reaching the target on train. The strongest existing competitor is the cheapest config among cdn_only, hybrid_all, hybrid_aware, cheap_first and cheap_deadline that reaches it.
- **Selections at the baseline's reliability:**
  - cheap_deadline: `cheap_deadline[s=1.6,d=0.1]`
  - idal: `idal[s=1.6,d=0.1]`
  - lp_mpc: `lp_mpc[s=1.15,d=0.3]`
  - diagnostic: `lp_mpc_nowcast[s=1.6,d=1.0]`

## Primary analyses on final (`research/analysis.py --evaluate final`)

1. **Maximum feasible reliability.** It is reported as a bracket: from the share of traces with a known feasible schedule, to the share where the LP is feasible. Both get Wilson 95% CIs.
2. **Theoretical maximum savings against the baseline, at the baseline's reliability:**
   - Same-trace savings: the oracle meets exactly the traces the baseline meets.
   - Two bounds: the LP lower bound gives the upper bound on savings, and best_known gives savings that are certainly achievable with clairvoyance.
   - Paired bootstrap 95% CIs: 2,000 resamples, seed 20261128.
   - Frontier versions at an equal success rate are also reported.
3. **Equivalent reliability.** For each target and family:
   - Success difference against the baseline, with a paired bootstrap CI and an exact McNemar p.
   - Savings against the baseline, with a paired bootstrap CI.
   - "Equivalent" means the CI lower bound on the success difference is ≥ −2 pp.
4. **IDAL and lp_mpc against the strongest existing competitor** at each target, using paired comparisons.
5. **Gap to the optimum** for each selected config, on its own success set.
6. **Conditions.** Per-trace headroom against the optimum, on traces the baseline meets, by these pre-defined bins:
   - slack
   - bottleneck
   - congestion
   - cheap-source outage time
   - edge price
   - peer coverage
   - cheap capacity share
   - file size
   - connections
   - peer departure

   Labels: **high** opportunity if mean best-known headroom is ≥ 40%, **moderate** if 20–40%, **low** if < 20%. A trace is "meaningful" if its headroom is ≥ 10%.
7. **Hindsight portfolio (diagnostic):** the cheapest deployable config per trace among those that met the deadline. It bounds what perfect per-trace config selection could add.

## Decision rules for the 30% target

- **Achieved by a deployable algorithm:** some deployable selection is equivalent to the baseline and its savings CI lower bound is ≥ 30%.
- **Achievable in principle (with perfect foresight):** the best_known same-trace savings CI lower bound is ≥ 30%.
- **Ruled out even with perfect foresight:** the LP-bound same-trace savings CI upper bound is < 30%.
- **Otherwise:** undetermined. The gap between deployable and clairvoyant is reported as the open question.

## HTTP validation (`research/http_replay.py`)

- Traces: the first 30 final seeds with file size ≤ 8 MiB.
- Configs, all train-selected at the baseline's reliability: `hybrid_aware`, `cheap_deadline[s=1.6,d=0.1]`, `idal[s=1.6,d=0.1]` and `lp_mpc[s=1.15,d=0.3]`.
- Reported: deadline-outcome agreement with the simulator, mean cost over HTTP against simulated, and the median time ratio.
- HTTP results are a fidelity check. They are not the primary evidence.

## Decision traces

Event-level decision logs on final, for the 4 configs above plus `lp_mpc_nowcast[s=1.6,d=1.0]`.

## Known limitations, stated before the final results

- The simulator is a model:
  - Fluid sharing within 50 ms slots.
  - No TCP dynamics.
  - No per-request connection-setup overhead. The dev HTTP check shows this matters on tiny, tight-deadline transfers.
- The oracle uses perfect foresight. Its savings are an upper reference, not an achievable target for causal algorithms.
- In this generator, outages are memoryless by construction, so part of the oracle gap is unreachable by any causal policy. The size of that unreachable part is not computed.
- Prices, distributions and the 2 pp equivalence margin are modelling choices.
- The hindsight portfolio selects after the fact across 64 configs, which inflates it.

## Code frozen for the final run (SHA-256)

- `__init__.py`: `865710eb92ac7a1a664c5e6a57febcc3c4f0525e7d419d8fff7beab70e1b1a33`
- `analysis.py`: `c7027d997ddfed53d91e756004409a0ec234638d82d1af85abceae12f3853276`
- `experiment.py`: `8c5b311ec06b10a8da36fb43b2513b6ef3fccffa1cb5fe7928ae5a1476036091`
- `http_replay.py`: `4b6c39e7ca4a56c8aec53c4cc2899ef2d8193b0c7039ff85fd7a98b2c3aa58ef`
- `lp.py`: `eacb1859125dfdd88f1a20aa1320921097363d8b93cb1fda1a79e102aa4eae7f`
- `oracle.py`: `66539e094f12576bda141b3b9e79c4490eeb0b938738fb5a1c2824084f2f966c`
- `policies.py`: `bdd4fabe23a2e2ed092230445a65a14c4b9e5a2861c1e850d4b30d284466d131`
- `sim.py`: `0986d61fc57c7ff94be62bb9b4bed8f2eca74f2677cc476f41f93941b51d909c`
- `test_research.py`: `bfa1e0c12f77d26001bd58d8b5d56513cfa64db40079b66286f29f1d1f3b7ca6`
- `traces.py`: `a1692d08dbc7364f407d0639042e6611e800d3ab2ef40eec826defcc4809b856`

Dev HTTP check (30 traces, 4 configs): deadline outcomes agreed with the simulator on 96.7–100% of runs; HTTP cost was ~4% higher and HTTP time ~10–15% longer.
