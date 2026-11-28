# IDAL research report: is there a real opportunity, and can today's algorithms reach it?

Session of 2026-11-28. Everything is in `research/`, `research_results/` (iteration 1), `research_results_v2/` (iteration 2) and `research_results_v3/` (iteration 3, per-download risk predictor). Earlier results are preserved unchanged.

## Answer first

**Iteration 4 update:** see [ITERATION_4_REPORT.md](ITERATION_4_REPORT.md). Once lateness is priced and every competitor gets the give-up rule, the best download method saves about 11% (ML adds under 1%). Buffered streaming saves 28–34% at equal QoE with `lp_mpc`, without ML.

**Iteration 3 update (per-download risk predictor).** On a new untouched final split, the best deployable method now saves **15.4%** [14.3–16.4] against `hybrid_aware`, at equivalent reliability. That method is a learned "is this download hopeless?" predictor plus a rule that stops buying insurance once the deadline has passed. Most of the gain is the rule (+4.7%, at the price of later finishes on missed downloads); the learned predictor adds 1.6%. 30% is still not reached. See the iteration 3 section below.

1. **Perfect foresight could save 30% at equal reliability; no deployable algorithm comes close.**
   - On 1,640 pre-registered, untouched final traces, a clairvoyant schedule is *certainly* able to cut delivery cost by **41.7%** [95% CI 40.3–43.2] against the strongest Hybrid baseline, while meeting the same deadlines. No schedule can save more than **53.7%** [52.2–55.2].
   - The best deployable algorithm, the new `lp_mpc` with early probing, saves **9.5%** [8.4–10.6] against the baseline, at 2.3 pp *better* reliability. Against the strongest conventional algorithm it saves only **2.5%** [2.0–2.9].
   - **The 30% target at equivalent reliability is not met by any deployable method, in any group.**
2. **The opportunity sits in knowledge of the future, not in better allocation or measurement.**
   - Giving the planner the true *current* rates of every source (a non-deployable diagnostic) adds almost nothing: 9.6% against 9.5%.
   - Knowing per trace, with hindsight, which existing configuration would turn out cheapest is worth 37.1%. The missing ingredient is the ability to anticipate whether a given download will need expensive insurance.
3. **IDAL has no advantage over a simple deadline-aware rule.** Across both iterations and every reliability target, IDAL's subset search is within ±1% of `cheap_deadline`, and usually slightly less reliable.
4. **99% reliability is out of reach in this environment, even where feasible.** Only 72.4–78.2% of final traces can meet their deadline at all. On traces with a known feasible schedule, the best deployable method succeeds 92.5% of the time.
5. **30% faster completion is not achieved.** A 30% cut in median completion time is at the edge of what is physically possible: the oracle bound allows 29.5%, and the fastest known schedule gives 10.0%. Deployable methods give a 0% median gain over Hybrid.
6. **Connection reuse is the largest single engineering effect found.** Disabling HTTP keep-alive costs every algorithm 11–12 pp of deadline reliability.

The brief I received ended mid-sentence in Phase D ("Use separate, reproduc…"). I completed Phases A–D as written, plus real-transfer validation and this report. Any later phases are not covered.

## What was built

| Component | File | Notes |
|---|---|---|
| Trace generators | `research/traces.py` (v1), `research/traces_v2.py` (v2) | Seeded and reproducible. v2 has 24 scenario families covering the 28 requested environment types, with held-out families and parameter ranges. |
| Event-driven simulator | `research/sim.py` | Fluid sharing per 50 ms slot. Handshake cost on cold connections with keep-alive reuse. Outages and loss-burst resets. Upstream-group and receiver bottlenecks. Every byte priced, including failed, cancelled and duplicate transfers. Decision-time accounting. |
| Deployable algorithms | `research/policies.py` | Ports of all earlier methods plus Phase C. Policies see only static metadata and their own request outcomes; this is tested. |
| Offline oracle | `research/oracle.py`, `research/lp.py` | Pure-Python simplex. Fluid LP lower bound, exact optimum on a subclass, simulation-verified clairvoyant schedules, and a minimum-completion-time bound. |
| Experiments and analysis | `research/experiment*.py`, `research/analysis*.py` | Multiprocess sweeps, paired bootstrap, Wilson CIs, McNemar tests, Pareto frontiers (`frontier.svg`). |
| Real-transfer validation | `research/http_replay.py` | Replays any trace over loopback HTTP, with the same policy code and `benchmark.py`'s or a keep-alive HTTP client. |
| Tests | `research/test_research.py` | 14 tests. Covered: the information boundary, determinism, byte conservation, LP-bound validity against every run, exact-solver replay, and a brute-force check of the exact solver on small instances. |
| Audit | `research/AUDIT.md` | 16 issues that could invalidate comparisons, with status. |
| Pre-registrations | `research/PREREGISTRATION.md`, `research/PREREGISTRATION_V2.md` | Frozen with code hashes before each final run. Each final split was run once. |

The whole stack is standard-library Python 3.10+. A full v2 sweep (1,640 traces × 92 configs, plus the oracle) takes about 6 minutes on 7 cores.

## Method in brief

- **Splits:**
  - v2 train: 1,520 traces.
  - v2 dev: 760 traces.
  - v2 final: 1,640 traces, in three groups. `final_iid` is new seeds of the train families (760). `final_heldout_family` is 5 families never seen in train or dev (500). `final_extended_range` is train families with unseen sizes, chunk sizes, deadlines and pricing (380).
  - Iteration 1 used separate v1 splits (1,000 / 500 / 1,000).
  - The earlier `benchmark.py` random-trace seeds were not reused.
- **Selection:** every configuration choice was made on train only. The reference is `hybrid_aware`: Hybrid with the deadline-aware transfer features, the strongest Hybrid variant. For each family the selection is its cheapest configuration whose train reliability reaches the reference's (or the reference minus 2 or 5 pp).
- **Equivalent reliability:** the 95% CI lower bound on the paired success-rate difference is at least −2 pp.
- **The three kinds of optimum are kept separate:**
  - **Relaxed lower bound (every trace):** a fluid LP. It allows divisible chunks and ideal sharing, and adds valid per-connection completion-count cuts. No schedule can be cheaper or faster. It was checked against every stored run of both iterations' train, dev and final splits: none of the 565,640 runs cost less than the bound while meeting its deadline, and none met a deadline the LP called infeasible.
  - **Exact optimum (the 26% of traces with one connection per source and no binding bottleneck):** sources then act as independent single servers. The greedy earliest-start count is optimal for them, and the cheapest assignment is an integral transportation problem. The result is replayed in the simulator. A brute-force search over every assignment, executed in the simulator, confirms it on small instances.
  - **Approximate oracle (every trace):** a clairvoyant, simulation-verified schedule search, giving a feasible upper bound. The true optimum lies between this and the lower bound.
- **Cost:** normalised so that CDN-only delivery with no waste = 1.0.

## Results on the untouched v2 final split (1,640 traces)

### The ceiling: how much could be saved at equal reliability?

The baseline `hybrid_aware` meets 64.8% of deadlines at a mean cost of 0.763. The oracle is held to the same traces:

| | savings vs baseline | 95% CI |
|---|---|---|
| No schedule can save more than (LP bound) | 53.7% | 52.2–55.2% |
| Certainly achievable with perfect foresight (best known schedule) | 41.7% | 40.3–43.2% |
| Hindsight choice of the cheapest existing configuration per trace (diagnostic) | 37.1% | 35.6–38.5% |
| **Best deployable algorithm, `lp_mpc[s=1.3,d=1.0,probe]`** | **9.5%** | 8.4–10.6% |

| Cost reduction at equal reliability | With perfect foresight | With any deployable algorithm tested |
|---|---|---|
| 10% | certainly achievable | **not reached**: best 9.5% [8.4–10.6] |
| 20% | certainly achievable | not reached |
| 30% | certainly achievable | not reached |
| 40% | certainly achievable | not reached |
| 50% | possible, not established (bound 53.7%) | not reached |

By group:

| Group | Savings ceiling (best known – LB) | 30% with foresight | Best deployable savings | Equivalent? |
|---|---|---|---|---|
| final_iid | 47.8% – 61.2% | certainly achievable | 9.9% [8.7–11.2] | yes |
| final_heldout_family | 49.9% – 65.6% | certainly achievable | 10.9% [9.3–12.5] | yes |
| final_extended_range | 26.6% – 33.5% | possible, not established | 7.7% [5.0–10.3] | yes |

- **The results generalise.** By the pre-registered rule, `lp_mpc`+probe generalises to the held-out families and to the held-out ranges: it is equivalent in both, with a savings CI above 0.
- **The extended ranges have a much lower ceiling.** These are flat pricing, CDN-commit pricing where the edge costs more than the CDN, 1 and 64 MiB files, and extreme deadlines. Even with foresight, 30% is not established there.

### Reliability

| | share of traces |
|---|---|
| Deadline physically meetable: upper bound (LP feasible) | 78.2% [76.1–80.1] |
| Deadline meetable: a feasible schedule is known | 72.4% [70.2–74.5] |
| Baseline `hybrid_aware` | 64.8% |
| Best deployable (`lp_mpc[s=1.3,d=1.0,probe]`) | 67.0%; **92.5% of the traces known to be feasible** |

The 99% target, measured on feasible traces, is not met. The best deployable algorithm misses about 7.5% of deadlines that a clairvoyant schedule meets.

### Completion time

- Against `hybrid_aware`, no schedule can cut the median completion time by more than 29.5% (LP time bound). The fastest known schedule cuts it by 10.0%.
- Only 22% of traces admit a known schedule that is at least 30% faster.
- No deployable configuration beats Hybrid's median time; Hybrid already uses every source.
- The 30% faster target is therefore not reached. Even with foresight it holds only for a minority of traces.

### Algorithms compared at equivalent reliability (all final traces)

| Approach | Train-selected config | Success | Savings vs baseline | Savings vs strongest conventional |
|---|---|---|---|---|
| Conventional: Hybrid with deadline features (baseline) | `hybrid_aware` | 64.8% | — | −7.8% |
| Conventional: deadline-aware cheap-first + probe (strongest conventional) | `cheap_deadline[s=1.3,d=0.1,probe]` | 66.0% | 7.2% [6.2–8.3] | 0 |
| IDAL (best that reaches the −2 pp target) | `idal[s=1.3,d=0.3]` | 62.7% (not equivalent) | 10.2% | 0.9% |
| C1 minimum-cost LP allocation (MPC) + C5 probe | `lp_mpc[s=1.3,d=1.0,probe]` | **67.0%** | **9.5% [8.4–10.6]** | **2.5% [2.0–2.9]** |
| C2 MPC with a Holt forecaster (−2 pp target) | `mpc_holt[s=1.3]` | 63.0% (not equivalent) | 9.2% | −0.2% |
| C3 robust (lower-confidence) allocation | `robust_mpc[z=0.5,s=1.0]` | 66.4% | 6.7% [5.8–7.5] | −0.6% |
| C4 chance-constrained insurance (−2 pp target) | `chance[q=0.99,s=1.3,probe]` | 65.9% (equivalent) | 10.2% [9.0–11.3] | 1.0% [−0.0–2.0] |
| Diagnostic: lp_mpc with true current rates | `lp_mpc_nowcast[s=1.6,d=1.0]` | 66.4% | 9.6% | 2.6% |

What each Phase C idea did, kept as measured, including the negative results:

- **C1 (LP allocation):** the only consistent improvement over conventional, at +2.5% savings and +1.3 pp reliability against `cheap_deadline`+probe. It captures 17.7% of the baseline-to-optimum gap.
- **C2 (Holt forecasting):** no gain.
- **C3 (robust estimates):** higher reliability on train, no cost gain on final.
- **C4 (Monte Carlo chance constraints):**
  - Its first version under-insured: the feasibility check ignored which chunks each source held. It was fixed during development.
  - The final version matches C1's cost at equal reliability, but its internal model (independent sources, no bottleneck knowledge) keeps it from reaching higher reliability than about 67%.
- **C5 adaptive options:**
  - Early probing helps: both the best deployable config and the strongest conventional one use it.
  - Capping each source at one connection (`hybrid_aware[conn1]`) saves 1.1%.
  - **Keep-alive reuse is worth 11–12 pp of reliability.**
  - Endgame duplication and smart cancellation were already present. One harmful interaction appeared: after a deadline is missed, endgame duplication floods the CDN. In the HTTP replay this inflated cost on congestion traces.
  - **Adaptive chunk sizing was not implemented.** Chunk size is fixed per trace and only compared across traces.

### Where the opportunity is

Per family on final, as mean best-known headroom on traces the baseline meets:

- **High (≥ 40%):**
  - stable
  - cheap_reliable
  - receiver and upstream bottlenecks
  - CDN sudden and gradual congestion
  - high_latency
  - independent and correlated congestion
  - limited_upload
  - expensive_reliable
  - multi_failure
  - predictable_congestion
  - unpredictable_failures

  In these families, most traces can be served largely by cheap sources if one knew in advance that they would hold up.
- **Moderate (20–40%):** cdn_optimal, cheap_sudden_congestion, cheap_unreliable, packet_loss, peer_disconnections, unavailable_cache, rapid_flapping, mixed.
- **Low (< 20%):** partial_availability (19–20%), where cheap sources simply don't hold enough of the file.
- **None:** impossible_deadline. Only 10% of these traces are feasible at all.
- **Little opportunity across the extended ranges as a whole** (26.6–33.5%), especially under flat pricing, where cheap sources cost 60–95% of the CDN.

### Overhead and traffic

| | decision time per download (mean / p95) | per decision | wasted traffic (% of file) |
|---|---|---|---|
| `hybrid_aware` | 1.4 / 8.1 ms | 15 µs | 9.4% |
| `lp_mpc`+probe | 10.5 / 43.5 ms | 96 µs | 6.9% |
| `robust_mpc` | 11.5 / 46.3 ms | 107 µs | 9.8% |

The LP planner's computation is negligible against transfer times of seconds. It also wastes less traffic than Hybrid.

### Real-transfer validation (HTTP replay on loopback)

The pre-registered replay used 40 final traces (≤ 8 MiB, spread across all groups) and 5 configs, run with the same policy code and a keep-alive HTTP/1.1 client. Raw results are in `research_results_v2/http_final/`.

| config | HTTP success | simulated success | outcome agreement | HTTP mean cost | simulated mean cost |
|---|---|---|---|---|---|
| `hybrid_aware` | 70.0% | 85.0% | 85.0% | 0.706 | 0.667 |
| `cheap_deadline[s=1.3,d=0.1,probe]` | 70.0% | 85.0% | 85.0% | 0.685 | 0.621 |
| `lp_mpc[s=1.3,d=1.0,probe]` | 70.0% | 90.0% | 80.0% | **0.627** | 0.602 |
| `robust_mpc[z=0.5,s=1.0]` | **75.0%** | 82.5% | 87.5% | 0.680 | 0.624 |
| `chance[q=0.999,s=1.6,probe]` | 67.5% | 85.0% | 77.5% | 0.691 | 0.612 |

- **The cost ordering survives real transfers.** Over HTTP, `lp_mpc`+probe is 11.2% cheaper than `hybrid_aware` at the same 70% success; in simulation it is 9.7% cheaper.
- **Absolute reliability does not survive.** HTTP runs are a median 5–6% slower, so 8–18 pp fewer deadlines are met than simulated. Outcomes agree on 77.5–87.5% of runs.
- **The simulator is optimistic on traces near the deadline.** The gap comes mostly from per-request thread and HTTP overhead on this Windows machine, and from endgame duplication once a deadline is missed.
- **With n = 40 per config these are fidelity checks, not significance tests.**

## Iteration 1 (v1 generator, 1,000 untouched final traces), consistent with iteration 2

- **Clairvoyant savings at Hybrid reliability:** at least 47.7% [46.3–49.2], at most 57.2%.
- **Best deployable at equivalent reliability:** `cheap_deadline` and `idal`, about 10%.
- **IDAL against `cheap_deadline`:** −0.1% [−0.4, +0.3].
- **The first `lp_mpc`** (without probing) was 6.8% *more* expensive than `cheap_deadline`.
- **HTTP replay (30 traces):** deadline outcomes agreed with the simulator on 87–93% of runs. Over HTTP, `cheap_deadline` and `idal` were 10.6% cheaper than `hybrid_aware`.

Reports: `research_results/final/report.md`, `research_results/http_final/`.

## Iteration 3: per-download risk predictor (untouched `final3` split, 1,640 traces)

Code: `research/risk.py`, `research/risk_experiment.py`. Plan frozen in `research/PREREGISTRATION_V3.md` before `final3` was generated. Results: `research_results_v3/final3/evaluation.md`.

### What was built

- **Opening:** every download starts as the v2 winner, `lp_mpc[s=1.3,d=1.0,probe]`.
- **Switch:** at 10% of the deadline, the policy computes 23 features from its own observations and the advertised context. It then picks one of 10 insurance arms for the rest of the download:
  - `lp_mpc` at various safety and degrade levels
  - all sources
  - cheap-only
- **Exact counterfactuals:** the simulator is deterministic and every arm shares the same opening, so the outcome of every arm on every training trace is an exact counterfactual. This is tested.
- **Give-up rule (deterministic):** once the deadline has passed, stop paying for the backup source. Every arm uses it.
- **Frozen selector:** a logistic model of P(no arm can meet the deadline). If it exceeds 0.9, go cheap-only; otherwise continue `lp_mpc`.
- **Tuning:** the rule and its threshold were chosen by 5-fold out-of-fold evaluation on 5,320 training traces.
- **Discarded alternatives:**
  - a cost–risk trade-off over all arms (per-arm success and cost models)
  - a direct "needs insurance" classifier
  - boosted trees
  - an earlier give-up trigger

### Results (all `final3` traces; savings against `hybrid_aware`, success difference against `hybrid_aware`)

| method | success | mean cost | savings [95% CI] | success diff (pp) [95% CI] | lateness on misses |
|---|---|---|---|---|---|
| `hybrid_aware` (baseline) | 64.2% | 0.766 | — | — | 1.98 s |
| `cheap_deadline[s=1.3,d=0.1,probe]` | 65.3% | 0.711 | 7.2% [6.2, 8.1] | +1.1 [+0.2, +2.0] | 2.01 s |
| `lp_mpc[s=1.3,d=1.0,probe]` (v2 best) | 65.2% | 0.692 | 9.7% [8.7, 10.7] | +1.0 [+0.1, +2.0] | 2.00 s |
| `lp_mpc` + give-up rule | 65.2% | 0.659 | 13.9% [13.0, 15.0] | +1.0 [+0.1, +2.0] | 4.07 s |
| **`risk_switch` (predictor + rule)** | **64.9%** | **0.649** | **15.4% [14.3, 16.4]** | **+0.7 [−0.2, +1.7]** | 4.44 s |
| hindsight-best arm (same 10 arms, not deployable) | 67.1% | 0.602 | 21.5% [20.4, 22.7] | +2.9 | — |
| ceiling: best known schedule (foresight) | | | 38.4% | | |
| ceiling: fluid LP bound | | | 52.9% | | |

The two pre-registered increments:

| increment | savings [95% CI] | success diff (pp) [95% CI] |
|---|---|---|
| learned predictor (`risk_switch` against `lp_mpc` + give-up) | 1.6% [1.3, 2.0] | −0.3 [−0.6, −0.1] |
| give-up rule (`lp_mpc` + give-up against `lp_mpc`) | 4.7% [4.1, 5.2] | 0.0 |

By group:

| group | `lp_mpc` | `lp_mpc` + give-up | `risk_switch` | success diff (pp) | hindsight arm | best known |
|---|---|---|---|---|---|---|
| final_iid (760) | 9.8% | 15.4% | 17.2% [15.6, 18.8] | −0.1 [−1.4, +1.1] | 26.1% | 44.1% |
| final_heldout_family (500) | 11.8% | 17.1% | 18.8% [16.8, 20.9] | −1.4 [−3.0, +0.4] (not equivalent) | 26.6% | 44.4% |
| final_extended_range (380) | 7.8% | 9.3% | 9.8% [7.4, 12.1] | +5.3 [+3.2, +7.6] | 10.8% | 25.2% |

### What it means

- **The predictor works as a classifier but has little to act on.**
  - P(hopeless) reaches AUC 0.957 on `final3`: 0.949 i.i.d., 0.933 on held-out families, 0.990 on extended ranges. It is well calibrated: mean prediction 0.314 against 0.335 observed.
  - Its decisions add only **1.6%** savings, at −0.3 pp success. This passes the pre-registered "adds value" test, but it is small.
- **Most of the iteration-3 gain is the give-up rule, not learning.**
  - The rule adds 4.7%. Insurance bought after the deadline has passed is worthless, so stopping it costs no deadlines.
  - It is not free, though: missed downloads finish about twice as late, mean lateness 2.0 s → 4.1–4.4 s. In the extended ranges the figures are 4.7 s → 10.0 s.
  - Whether that is acceptable is a product decision. The pre-registered metric doesn't price lateness.
- **The best deployable result is now 15.4% at equivalent reliability, up from 9.5–9.7%.**
  - **30% is still not reached**, in any group.
  - On the held-out families the success difference against the baseline is not equivalent (−1.4 pp, CI to −3.0). The same is true of plain `lp_mpc` there (−1.2 pp).
- **Even perfect choice among these arms would give only 21.5%.**
  - A single decision at 10% of the deadline, choosing among planner settings, is a narrow lever.
  - The rest of the 38–53% foresight gap needs future knowledge that the opening observations don't contain in these traces.
- **Real-transfer check:** the pre-registered HTTP replay used 40 `final3` traces with the keep-alive client (`research_results_v3/http_final3/`).
  - Over HTTP the selector chose the same arm as in simulation on 40/40 traces. Deadline outcomes agreed on 97.5% of runs.
  - `risk_switch` was **14.8%** cheaper than `hybrid_aware` over HTTP (mean cost 0.587 against 0.688), against 14.9% simulated. HTTP success was the same as the baseline's, 60.0%.
  - `lp_mpc` was 8.4% cheaper over HTTP, with 57.5% success.
- **Reproducibility bug, found and fixed:**
  - Policies and the oracle broke exact ties, such as two free peers at price 0, in Python set order. That order depends on the per-process string-hash seed, so results varied slightly between runs.
  - Ties are now broken by source order (audit item 17), with a regression test.
  - Re-run with the fix, the v3 `final3` results are identical to those reported above (`research_results_v3/final3-postfix/`).
  - Re-run with the fix, the v2 final split changes 24 of 150,880 deadline outcomes and leaves every headline figure unchanged at the reported precision (`research_results_v2/final-postfix/`).
  - The code hashes in the pre-registration files describe the pre-fix code that produced the pre-registered runs.

## Limitations

- **It is a model.** It has fluid sharing in 50 ms slots, no TCP congestion dynamics, synthetic prices normalised to CDN = 1, and synthetic scenario families. Real network traces were not available.
- **Real transfers run slower than simulated ones.** HTTP transfers on this Windows machine take 5–15% longer than simulated, mostly from per-request thread and HTTP overhead. Near-deadline downloads therefore miss more often over HTTP than in simulation.
- **The oracle uses perfect foresight.** In this generator outages and loss bursts are memoryless by construction, so part of the foresight gap is unreachable by any causal algorithm. How much is not computed. The true causal optimum is a stochastic control problem that was not solved.
- **The hindsight portfolio overstates any real selector**, because it picks the minimum after the fact over 82 configurations.
- **Pre-registration erratum:** `PREREGISTRATION_V2.md` states 2,340 final traces. The split as defined in code (and in the same document's group sizes, 760 + 500 + 380) has 1,640. This was an arithmetic error in the document, and the split was not changed.

## Recommendation

- **Don't expect 30% from further hand-designed scheduling rules.** Two iterations, seven algorithm families and about 90 configurations top out around 10% against Hybrid, and 2–3% against the best conventional rule, at equal reliability.
- **Iteration 3 tested the predictor suggested below.** Against `lp_mpc` with the same give-up rule it adds only 1.6%; perfect choice among its arms would add about 8%. Richer actions (re-deciding during the download, choosing chunk sizes) and real traces are the remaining levers.
- **The measured opportunity is in prediction.** Perfect per-trace choice among existing configurations is worth about 37%, and perfect foresight about 42–54%. That makes the next step a learned or statistical *per-download risk predictor*: from the advertised context and the first fraction of a second of measurements, predict whether cheap sources will hold up, and choose how much insurance to buy.
- **That needs real traces with real temporal structure.** In this synthetic environment many failures are memoryless, so whether the risk is predictable can't be judged here.
- **Ship connection reuse and `lp_mpc`-style planning regardless.** They are cheap, safe and measurably better: keep-alive is worth about 11 pp of reliability, and `lp_mpc` about 2.5% in cost plus 1–2 pp in reliability against the best conventional rule.
