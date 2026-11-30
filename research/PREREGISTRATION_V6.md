# IDAL network-wide program (v6): pre-registration

## Freeze status

- **Written:** 2026-11-28, before any v6 code, workload or result exists.
- **Frozen at commit:** sections 1–4 and 6 are frozen at the commit that adds this file.
- **May change after the dev run:** section 5, the numeric scenario parameters, but only before any `v6final` workload is generated. Every change is logged in section 8 with its reason.
- **Design:** `NETWORK_ARCHITECTURE.md`. **Capability audit:** `COMPETITIVE_CAPABILITIES.md`.

## 1. Success criteria (from the program brief, verbatim)

The primary comparison is against the strongest representative conventional architecture, not a naive baseline.

- Minimum interesting result: 5% additional total cost savings at equivalent service.
- Promising result: 10% additional savings.
- Strong result: 15–20% additional savings.
- Exceptional result: 30% additional savings.

These are research milestones, not assumptions. If no meaningful advantage exists, report that explicitly.

**Operational reading of a milestone:** a milestone is **reached** when the lower bound of the two-sided 95% paired CI of the saving exceeds it. A milestone is **consistent with the data** when only the point estimate exceeds it. Both are reported. Only "reached" counts as demonstrated.

## 2. Primary contrast

- **Comparison:** `idal_joint` against `strongest_conventional` (§3) on `v6final`, pooled over all scenario families of §6 except the expected-no-benefit families, which are reported separately.
- **Statistic:** saving = 1 − (total cost of `idal_joint`) / (total cost of `strongest_conventional`). Total cost is summed over all workloads, all users and all cost components listed in `NETWORK_ARCHITECTURE.md` §2.4, including coordination, compute and control bytes.
- **Service condition:** the saving counts only if `idal_joint` is service-equivalent to `strongest_conventional` (§4). If it is not, the primary result is "not service-equivalent", and the cost saving is shown for information only.
- **CI:** cluster bootstrap over workloads, paired (both arms resampled together), 2,000 resamples, seed 20261128.
- **Primary user count:** 1,000 users per workload. Results at 10 and 100 users are secondary.

## 3. Selection rules (fixed before dev results)

**Strongest conventional architecture.**

- **Candidates:** `cdn_cache`, `p2p_assisted`, `do_like`, `ecdn_like`, `lpmpc_indep`, `shared_fair`, `coop_cost`. `cdn_only` is excluded as naive.
- **Rule:** on `v6dev`, at 1,000 users, take the candidates that are service-equivalent to `shared_fair` (§4). The strongest is the one with the lowest pooled total cost. Each candidate's tunable knobs are first set to its own dev-optimal value on the grid in `research/netsim/params.py`, which is frozen in the same commit as the dev run's code.
- **Fallback:** if no candidate is service-equivalent, use the candidate with the highest deadline reliability.
- **Robustness check (secondary, favours baselines):** a per-scenario-family "best conventional", picked on final. It is reported as a secondary contrast and labelled post hoc.

**IDAL configuration.**

- **Candidates:** coordination variant (centralized, hierarchical or decentralized) and decision periods from the grid in `NETWORK_ARCHITECTURE.md` §3.
- **Rule:** on `v6dev`, pick the configuration with the lowest pooled total cost among those service-equivalent to `shared_fair`.
- **Tie-break:** within 0.5% of cost, the configuration with less control traffic.

**ML.** A demand forecaster is used only if it passes the rule in `NETWORK_ARCHITECTURE.md` §5 on dev: ≥ 10% lower weighted absolute error than both non-ML forecasts, and ≥ 1% cost saving over joint optimisation with the non-ML forecast. Otherwise the primary IDAL configuration has no ML.

## 4. Service equivalence (non-inferiority margins)

A method is service-equivalent to its reference when every applicable margin below is met. "Met" means the relevant 95% CI bound of the paired difference is on the right side of the margin.

| quantity | applies to | margin |
|---|---|---|
| deadline reliability (share of requests done by deadline) | files, updates, models, sync | −0.5 pp (lower CI bound ≥ −0.5 pp) |
| p95 completion time of urgent requests | urgent files, game downloads | +5% (upper CI bound ≤ +5%) |
| mean startup delay | streaming | +0.25 s |
| rebuffer ratio | streaming | +0.10 pp |
| mean delivered bitrate | streaming | −2% |
| mean QoE per session | streaming | −0.5 |
| worst-decile slowdown (fairness) | all | +10% |

Integrity is a hard requirement, not a margin. Any arm with an undetected corrupted piece in any run is reported as failed.

## 5. Data and scenarios (numeric values may be refined after dev, before final)

**Seed strings (fresh):**

- `v6cal`: 50 calibration instances for the flow-level vs chunk-level gate.
- `v6dev`: 16 workloads per user count, 2 per scenario family.
- `v6final`: 32 workloads per user count, 4 per family. Run once.
- `v6scale`: scalability runs at 10,000 users. Timing and overhead only, no cost claims.

**Scenario families (8):**

1. household mixed (games, updates, video, sync)
2. game release event
3. patch day (OS/software update broadcast)
4. AI model versions at sites
5. streaming with live event
6. congested evening last mile
7. metered mobile gateway
8. office site (DO/MCC-like)

**Expected-no-benefit families (reported separately, not pooled):**

- N1: single device per household, no repeated content, flat pricing.
- N2: all-urgent requests on uncongested links.
- N3: single-vendor content where `do_like` already has the same peers and cache.

**Pricing sensitivity:** flat, volume tiers, time-of-day, 95th-percentile billing, committed volume; each at low, base and high price levels. The base case is the primary.

**Real traces:** mobile interfaces use real 4G/5G throughput series. No new trace data will be downloaded without the user's approval. The final pool is the iteration-4 final pool, which the researcher has seen. Results for the metered mobile gateway family carry this caveat.

## 6. Reporting commitments

- Every arm, every family, every user count and every pricing structure is reported, including those where IDAL loses.
- The ablation (A–G and Shapley values) is reported with savings split into the accounting categories of `NETWORK_ARCHITECTURE.md` §7. Infrastructure-only savings are not credited to IDAL.
- Oracle/bound gaps are reported for every instance size where they were computed.
- Incomplete experiments are listed as incomplete, with the reason.
- `COMPETITIVE_ADVANTAGE_REPORT.md` answers the seven questions of the brief. Any answer not backed by a final-split result is labelled hypothetical.

## 7. Statistics

- **Statistics:** ratio-of-sums over users within workloads.
- **CIs:** paired cluster bootstrap over workloads, 2,000 resamples, seed 20261128, two-sided 95% intervals.
- **Multiple comparisons:**
  - none on the primary contrast;
  - Holm correction across the secondary contrasts (each other baseline, each user count, each pricing structure).
- **Dev:** dev results are never pooled with final.

## 8. Change log

- **2026-11-28, review decisions** (`NETWORK_ARCHITECTURE.md` §10). Made before any v6 code or data. None of these changes alter §1–4.
  - Compute budget is about 8 h for dev plus final, in resumable checkpointed jobs. §5 sample sizes may be reduced in the listed order to fit, before final is generated.
  - Simple-alternative reference arms are added to the reporting:
    - budget CDN at volume price;
    - zero-egress storage, direct;
    - public model hosting, for the AI-model family.

    They are not candidates in §3, and they do not replace the primary contrast.
- **2026-11-29, calibration gate (post hoc, user decision).** Recorded before any v6 dev workload was run.
  - **What failed:** the design's gate compares the flow-level simulator with `sim.py` on 2–32 MiB downloads. It failed on fresh `v6cal2` seeds: LP-MPC had 19.2% median time error and −10.3% cost error.
  - **What replaces it:** the same comparison on the same traces scaled to 256 MiB, which is the size range of the v6 workloads.
  - **Result:**
    - network model: passes;
    - LP-MPC time: 4.2%, passes;
    - LP-MPC cost: −3.7% against the 3% limit, a miss of 0.7 pp. With the exact greedy solver that replaced `linprog` (same optimum cost per plan), it is −3.3% (time 3.9%).
  - **Consequences for this pre-registration** (§1–4 unchanged otherwise):
    - (a) Every saving of an LP-MPC-based arm over a non-LP-MPC arm is reported with the ~4% simulator bias stated next to it.
    - (b) A milestone is "reached" (§1) only if the CI lower bound exceeds it. In addition, a saving whose CI lower bound is below 4% is labelled "within simulator bias".
    - (c) Results for transfers under 64 MiB are reported but carry no claims.
  - **Seeds:** `v6cal` and `v6cal2` are used up.
- **2026-11-29, engine and pricing corrections after interim smoke runs** (seed `test` only; recorded before any `v6dev` workload was run). None of these change §1–4.
  - **Bottleneck-aware capacity purchasing:** added as `lpmpc_ba` (deployable estimate) and `lpmpc_ba_perfect` (diagnostic, not deployable). The original `lpmpc_indep` is kept unchanged as an arm. Reason: about 75% of `lpmpc_indep`'s premium and mid spend in game_release went to flows bound by a saturated ISP aggregation link.
  - **Equal infrastructure access:** LP-MPC-based arms (`lpmpc_indep`, `lpmpc_ba*`, `idal_joint`) now use the same in-path (pull-through) ISP/site cache as `cdn_cache` and `do_like`. Before this they could read the edge cache but never filled it.
  - **Edge billing** (`params.EDGE_BILL`):
    - primary `'hits'`: the edge-serve price is charged only on bytes served from cache;
    - sensitivity `'all'`: it is also charged on forwarded misses. This is the model of the interim report, where `do_like`'s edge charges exceeded its CDN spend.
    - Both are reported for every arm.
  - **World seed:** `hours` is normalised to float, so `hours=2` and `hours=2.0` give the same world. Every logged run used the float form, so no result changes.
- **2026-11-29, completion plan approved by the user** (`research/V6_COMPLETION_PLAN.md`). Recorded before any `v6dev` workload was run.
  - **Tuning at 100 users:** each arm's knob grid (plan §2, frozen together with the dev code) is tuned on `v6dev` at 100 users. The chosen setting per arm is then confirmed at 1,000 users on `v6dev`, and the selection rules of §3 are applied at 1,000 users. The primary contrast stays at 1,000 users on `v6final`.
    - Reason: the measured cost of tuning at 1,000 users is 25–40 CPU h, against the ~8 h budget.
  - **model_sites:** if the engine speed-up does not make 1,000-user model_sites jobs fit, that family runs at 100 users only, and this is reported as a deviation.
  - **Candidate sets** (§3): `lpmpc_ba` is a setting of the `lpmpc_indep` candidate (its purchase knob), not a separate candidate. The IDAL configurations gain the execution-engine knob (bottleneck-aware purchasing) and a rolling-horizon allocation variant (`rh`).
- **2026-11-29, dev design frozen** (`research/netsim/grid.py`, before any `v6dev` workload was run).
  - **Knob grids:** 48 settings over 9 arms, as in `V6_COMPLETION_PLAN.md` §2.
  - **Reference:** `shared_fair` at its default setting.
  - **Horizon:** 2 h of arrivals (reduction 1, as listed).
  - **model_sites is not tuned:** one 100-user job takes about 10 CPU min, so its grid alone would need about 16 CPU h. Each arm keeps the setting chosen on the other seven families. model_sites runs at 100 users only, on dev and final, and is reported as a deviation.
  - **Oracle instances:** the fresh seed string `v6oracle` gives 3 instances per file family, at 10 users and 1 h of arrivals.
    - Slots are 2 s, or 5–10 s when the horizon exceeds 2.5 h. The design's 10 s slots rounded short urgent deadlines away.
    - Streams are excluded from these instances.
- **2026-11-29, simulator bug fixed before any valid dev result** (a first dev run was stopped and discarded: `research_results_v6/dev/dev100_PEER_PUMP_BUG.jsonl`).
  - **The bug:** the oracle could not reproduce a simulated `do_like` schedule. In that schedule, two households in different ISPs each completed a 116 GB game with 133 GB of CDN bytes in total, which is physically impossible. The engine's independent-piece-set approximation let devices hand each other back pieces they had received from each other, creating content.
  - **The fix:** peer, LAN and gateway supply is capped by the distinct content that entered the sharing group (household, or ISP/any for peer-sharing scopes) from CDN, edge or mobile sources. Chunk-dedup overlap from the previous version is credited. A new test checks that every household completing an object took in at least its size from outside.
  - **Results that are invalid for arms using peers or LAN reuse:** the earlier diagnostic results in `research_results_v6/{smoke,ba,pricing}` and the interim report. Nothing pre-registered had been run.
  - **Test changed:** `test_dedup_reduces_external_bytes` became `test_dedup_does_not_add_external_bytes`. After the fix, dedup is within noise on its world (+0.3% external bytes).
- **2026-11-29, tuning rule when no setting is CI-equivalent** (decided on partial dev data covering 3 of 7 families; before final).
  - **Problem:** with 14 dev workloads, the 95% CIs on p95 urgent completion time are about ±20–50%. In the first dev results, no setting of any arm passed the §4 CI test except the reference itself. §3 does not say how to tune in that case.
  - **Rule, identical for every arm:**
    1. Take the cheapest CI-equivalent setting. Within 0.5% of cost, prefer less control traffic.
    2. If there is none, take the cheapest setting whose point estimates meet every margin.
    3. If there is none, take the setting with the fewest point-estimate margin failures, then the cheapest.
  - **Unchanged:**
    - the strongest-conventional rule of §3;
    - `shared_fair` remains a candidate and is equivalent to itself;
    - the final test, which uses the full CI margins of §4.
- **2026-11-29, post-hoc addition to the IDAL grid after the dev100 results (favours IDAL).**
  - **Why:** every round-1 IDAL setting shaped household downlinks. Shaping postpones background transfers, and every such setting failed the worst-decile-slowdown margin by +440% to +2,600%.
  - **What was added:** 8 settings with `shape=False` (`grid.GRID_ROUND2_IDAL`), tuned at 100 users with the same rule as round 1.
  - **Fairness to the baselines:** conventional arms get no second round. This is a researcher degree of freedom used in IDAL's favour, and the report states it.
- **2026-11-29, compute reductions (measured: a 1,000-user job takes about 500 CPU s, twice the estimate).**
  - **Dev confirmation at 1,000 users:** one workload per family (index 0) instead of two.
  - **Final:** 3 workloads per family (listed reduction 4).
  - **Reference arms** (budget CDN volume price, zero egress, public model hosting): computed by re-pricing the bytes of the `cdn_only` runs, not as separate simulations. They are price changes of the same delivery method, so the bytes are identical by construction.
  - **Oracle:** the deadline slot counts in proportion to the time before the deadline. Without this, the oracle was up to 20% dearer than the simulated `cdn_only` on DSL households, which is not a valid bound. The oracle also gains a pull-through edge source: free fill, limited to content that has already crossed the ISP from a CDN, which matches the simulator's in-path caches.
- **2026-11-30, after `v6final` (reporting only; none of these changes the primary contrast, the selection or any final run).**
  - **Added analyses:**
    - cost and byte breakdown per arm;
    - an analytic bound for edge billing `'all'` (not re-simulated);
    - per-family best conventional (post hoc, favours baselines);
    - cost-only reference arms by re-pricing (`research/netsim/ref_arms.py`);
    - Shapley values with the gateway toggle off;
    - a perfect-estimator rerun on `v6dev` at 100 users (`research_results_v6/dev/ba_perfect100.jsonl`), because the earlier estimator comparison was invalid after the peer-pump fix.
  - **Not done:** `v6scale` (10,000 users); an ML forecaster (none was built, so §3's ML rule never applied); Holm correction across user-count and pricing contrasts (all negative, no p-values reported).
  - **Oracle:** office_site, two model_sites and one metered_mobile instance had no solution within 900 s. Six instances with unfinished requests are excluded. 18 of 30 are comparable.
  - **Compute:** the studies' worker count was raised from 2 to 8 after final finished. Jobs are deterministic and resumable, so no result changes.
  - **Report:** `COMPETITIVE_ADVANTAGE_REPORT.md`.
