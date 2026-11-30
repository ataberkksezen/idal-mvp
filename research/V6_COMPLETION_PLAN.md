# v6 network-wide program: completion plan

**Written:** 2026-11-29, before any `v6dev` or `v6final` workload has been run. Branch `network-wide-v6`, starting from commit `e6f3034`.
**Governing documents:** `research/PREREGISTRATION_V6.md` (frozen §1–4) and `NETWORK_ARCHITECTURE.md`.

## 0. Measured compute cost (seed `test`, 1,800 slots, CPU seconds)

| family | users | do_like | lpmpc_ba |
|---|---|---|---|
| household_mixed | 100 | 0.3 | 0.5 |
| household_mixed | 1,000 | 3.9 | 8.8 |
| game_release | 1,000 | 4.6 | 8.3 |

- **Scaling:** cost grows about linearly with the number of active transfers, so 1,000 users cost about 10× as much as 100 users.
- **Typical job:** a full 100-user job takes 10–50 s. A 1,000-user job is therefore estimated at about 2–8 min.
- **model_sites is the outlier.** One 100-device site has about 80 concurrent transfers for hours, which is about 10 min per 100-user job. At 1,000 users that would be 1–2 h per job, which does not fit.
- **Profile:** per-flow Python bookkeeping dominates (`_allowances`, `_reserve`, `_account`, `_holds`). Rate allocation is only about 7%.

## 1. Order of work, and why

The plan is ordered so that the cheapest decisive evidence comes first. The pre-registered final run still happens whatever the early results say (§6 of the pre-registration commits to reporting it).

| step | work | output | decides |
|---|---|---|---|
| A | **Engine speed:** vectorize per-flow bookkeeping, reach 3–5× fewer CPU s per slot; deliver bytes inside a slot for files so dt = 2 s keeps deadline accuracy (the other session's pending fix) | engine plus tests; calibration rerun with no regression (the 256 MiB gate must stay at ≤ 10% time error and its −3.3% cost error) | whether 1,000 users fits the budget |
| B | **Remaining arms.** `ecdn_like`: buffer-aware HTTP+P2P per segment, HTTP when P2P is late, subnet peer groups. `coop_cost`: hash-partitioned cooperative caching across edge and gateway, plus cost-aware CDN steering. Three cost-only reference arms (budget CDN volume price, zero-egress storage, public model hosting), done by re-pricing. Bottleneck-aware filter for streaming plans | `arms.py` plus tests | equal access for every competitor |
| C | **Oracle headroom, small instances** (≤ 10 users, ≤ 20 objects, 2 h, 10 s slots, HiGHS MILP): clairvoyant joint optimum vs sum of clairvoyant per-user optima vs `do_like`/`lpmpc_ba` simulated cost | `research/netsim/oracle.py`; table of headroom per family | an upper bound on what coordination can ever save. If joint − per-user < 5%, no coordinator can reach the minimum milestone |
| D | **Rolling-horizon allocation coordinator** (G3, design §3.1): every 30 s, a HiGHS LP over the next H periods. Variables: rate per (transfer, source class, period) on shared links (ISP aggregation, peering, site uplink). Objective: price plus lateness penalty. Constraints: link capacities as estimated by the coordinator from reports (no ground truth), deadlines. Output: per-transfer source caps and start times for the LP-MPC executor | `coordinator.py` variant `idal_joint[rh]` | whether explicit shared-bottleneck allocation beats the local bottleneck-aware rule |
| E | **Dev runs** on `v6dev`: 2 workloads × 8 families. Each arm's knobs swept on the frozen grid (§2). Strongest conventional picked by the pre-registered rule; IDAL configuration picked the same way | `research_results_v6/dev/` | the frozen configurations |
| F | **Ablation A–G** (A→G ladder on dev and final; Shapley on dev only, a listed reduction), **gateway modes 1–6** on household_mixed and metered_mobile, **caching policies** (LRU, LFU, GDSF, static popularity, cooperative, joint), the 3 no-benefit families, and pricing sensitivity (5 structures × 3 levels on dev, base level on final) | `research_results_v6/{ablation,gateway,cache}/` | where any saving comes from, and whether it is infrastructure only |
| G | **Freeze, then `v6final`** run once: 4 workloads × 8 families at 1,000 users (3 per family if the budget requires, a listed reduction), plus 10 and 100 users secondary. Paired cluster bootstrap (2,000 resamples, seed 20261128), Holm correction on secondary contrasts | `research_results_v6/final/` | the primary result |
| H | **Write-up:** `COMPETITIVE_ADVANTAGE_REPORT.md` answers the seven questions, with service equivalence, CIs, cost breakdowns, simulator limitations, the bias label (savings with CI lower bound < 4% marked "within simulator bias") and every negative result | report | — |

## 2. Knob grids for equal-service tuning (frozen with the dev code, before dev results)

| arm | knobs |
|---|---|
| do_like, shared_fair | `bg_http_delay` ∈ {0, 60, 300} s; urgent weight ∈ {2, 4, 8} (shared_fair) |
| cdn_only, cdn_cache | CDN choice ∈ {cheapest adequate, cheapest} |
| p2p_assisted, ecdn_like | peer share cap ∈ {0.5, 1}; HTTP rescue lead ∈ {5, 10} s (ecdn_like) |
| coop_cost | cache policy ∈ {lru, gdsf} |
| lpmpc_indep, lpmpc_ba | `safety` ∈ {1.0, 1.15, 1.3}; purchases ∈ {off (cheapest CDN only), bottleneck-aware}; `ba_theta` ∈ {0.25, 0.5} |
| idal_joint | variant ∈ {centralized, hierarchical, decentralized, rh}; decision period ∈ {10, 30} s (rh: horizon ∈ {5, 15} min) |

**How tuning chooses a setting:** for each arm, keep the settings that are service-equivalent to `shared_fair` (pre-registration §4 margins), then take the cheapest. Cost savings that come from worse service are not counted. An arm with no service-equivalent setting is reported with its highest-reliability setting and is labelled not equivalent.

## 3. Compute budget (pre-registration §8: about 8 h on 8 cores, resumable jobs)

| block | jobs | est. CPU | wall at 7 workers |
|---|---|---|---|
| A, B, C, D development | small | — | about 1 h |
| E dev tuning, 1,000 users | 16 workloads × about 30 settings | about 25–40 CPU h before speed-up | **too large** → tune at 100 users, confirm the chosen setting at 1,000 users |
| F ablation, gateway, cache | about 300 jobs at 100 users | about 3 CPU h | about 0.5 h |
| G final, 1,000 users | 32 workloads × about 10 arms | about 15–30 CPU h before speed-up | 2–4 h after a 3–5× speed-up |

**Planned deviation (needs your approval, logged in pre-registration §8 before dev):** knobs are tuned on dev at 100 users, and the chosen setting per arm is confirmed at 1,000 users on dev. The primary contrast stays at 1,000 users on final.
- If step A does not reach about 3×, model_sites runs at 100 users only, and that is reported as a deviation.
- The listed reductions, in order, are already allowed: horizon 2 h (already in use), Shapley on dev only, fewer 100-user workloads, final at 3 per family.

## 4. Pre-registration changes to log before dev (§8)

1. Candidate sets get the new arms `ecdn_like` and `coop_cost` (they were already listed as candidates), plus `lpmpc_ba`. `lpmpc_ba` is a variant of the `lpmpc_indep` candidate, through its purchase knob.
2. The IDAL configuration set gets the execution-engine knob (bottleneck-aware purchasing) and the `rh` coordinator variant.
3. Tuning at 100 users with confirmation at 1,000 users (§3 above).
4. The edge billing decision (already logged).

## 5. What would end the search early (reported, not hidden)

- **Step C:** if joint-oracle headroom over per-user oracles is < 5% in every family, the final run is still executed, but steps D and F are cut to the minimum the pre-registration requires.
- **Step E:** if no IDAL configuration is service-equivalent to `shared_fair` at a lower cost than the strongest conventional arm, the primary result is negative. Final is still run to confirm it.
