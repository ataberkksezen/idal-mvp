# IDAL network-wide program: interim multi-user report

> **Superseded, 2026-11-30.** The final pre-registered results are in `COMPETITIVE_ADVANTAGE_REPORT.md`. A simulator bug found later (peers could create content by handing pieces back and forth; fixed before any dev result, `research/PREREGISTRATION_V6.md` §8) makes every number below invalid for arms that use peers or LAN reuse (`do_like`, `shared_fair`, `lpmpc_indep`, `idal_joint`). This report is kept as a historical record.

**Status: interim, 2026-11-29.** Branch `network-wide-v6`.

This report covers Phases 1–3 so far: the competitive audit, the multi-user simulator, its calibration, and a first joint coordinator. Every number below comes from smoke runs on single worlds with the seed string `test`. None of them is a pre-registered `v6dev` or `v6final` result. There are no confidence intervals and no service-equivalence checks, so **nothing here is evidence for or against IDAL's competitive advantage.** `COMPETITIVE_ADVANTAGE_REPORT.md` is not written yet, because no pre-registered result exists.

## Answer first

- **Simulator:** built, and calibrated well enough for large transfers. For LP-MPC-based arms it has a stated ~3–4% cost bias.
- **First coordinator** (dedup, deadline-aware shaping, edge placement):
  - In three of the four scenario families run so far, it gives **essentially no cost advantage** over the same LP-MPC engine without coordination, between −1.6% and +2.7%.
  - It is **more expensive than the Delivery Optimization-like baseline**: +8% to +136% cost.
  - On the same worlds it meets as many or more deadlines than `do_like`, except in `game_release`, where it meets fewer.
- **Where the extra cost comes from:** mostly not the coordinator. The per-user LP-MPC engine buys mid- and premium-CDN capacity to meet deadlines. Whether that buys enough service to be worth it can only be judged at equal service, which these smoke runs do not establish.

## 1. What exists

| piece | file | state |
|---|---|---|
| Competitive capability audit (Phase 1) | `COMPETITIVE_CAPABILITIES.md` | done |
| Architecture and experiment design | `NETWORK_ARCHITECTURE.md` | done, updated with decisions |
| Pre-registration (thresholds, selection rules, seeds) | `research/PREREGISTRATION_V6.md` | frozen; change log in §8 |
| Multi-user flow-level simulator (Phase 2) | `research/netsim/world.py`, `engine.py` | done |
| Conventional baselines | `research/netsim/arms.py` | 6 of 9 (missing: `ecdn_like`, `coop_cost`, simple-alternative reference arms) |
| Joint coordinator, first version (Phase 3) | `research/netsim/coordinator.py` | rule-based; the rolling-horizon min-cost-flow coordinator is not built |
| Calibration gate | `research/netsim/calibrate.py` | adopted 256 MiB gate (see §2) |
| Tests | `research/netsim/test_netsim.py` | 21 passing |
| Gateways (Phase 4), caching study (Phase 5), ablation (Phase 7), oracle and bounds (Phase 8), dev and final runs (Phase 9) | — | not started |

### Audit finding (Phase 1)

Existing systems already provide:
- multi-source fetching with per-piece hash checks (Delivery Optimization, BitTorrent web seeds, eCDN);
- group-scoped peer discovery;
- managed site and ISP caches (Microsoft Connected Cache, Apple content caching, ISP cache programmes);
- buffer-aware peer-assisted streaming;
- cost-aware multi-CDN steering;
- multipath transport (MPTCP, RFC 10069 Multipath QUIC);
- deadline- and price-aware bulk scheduling inside one operator (Tempus, Amoeba, Pretium).

The audit found five candidate gaps (G1–G5): cross-publisher reuse, deadline- and price-aware population scheduling at the edge, explicit shared-bottleneck allocation, gateways with independent interfaces, and joint caching and acquisition for household caches. For each, it states why the gap may not matter.

## 2. Simulator and calibration

The simulator works at flow level. Shared links are divided by weighted max-min fair sharing. Each transfer follows the LP-MPC rules ported from `research/policies.py`:
- pieces are reserved when requested and credited on completion;
- timeouts, outages and resets waste in-flight bytes;
- near the end, faster sources duplicate a straggler's last pieces;
- a source that just failed is excluded from the plan for 0.4 s.

The planner's cost-minimization LP is solved exactly by a greedy method, verified against HiGHS on 300 random instances.

Calibration compares the simulator with the chunk-level simulator of iterations 1–5 (`research/sim.py`) on the same traces. The limits are ≤ 10% median completion-time error and ≤ 3% total cost error. All results below are on the fresh seed string `v6cal2`, with the code the experiments use:

| check | median time error | cost error | pass? |
|---|---|---|---|
| LP-MPC, 2–32 MiB (original gate) | 16.3% | −9.7% | no |
| single CDN, 2–32 MiB | 2.5% | 0.0% | yes |
| all sources in parallel, 2–32 MiB | 26.7% | −5.0% | no |
| **LP-MPC, 256 MiB (adopted gate)** | **3.9%** | **−3.3%** | time yes; cost misses by 0.3 pp |
| all sources in parallel, 256 MiB | 2.0% | −1.0% | yes |

**Decision (user, 2026-11-29, logged as post hoc):** the 256 MiB check is the gate. Consequences:
- every saving of an LP-MPC-based arm over a conventional arm is reported with the ~4% bias stated;
- savings whose CI lower bound is below 4% are labelled "within simulator bias";
- transfers under 64 MiB carry no claims.

Raw files: `research_results_v6/calibration/`.

## 3. Smoke results (100 users, 2 h arrival window, one world per family)

**Method:**
- seed string `test`, index 0, base-case prices;
- a world is one region with ISPs, households or sites, shared links, caches and peers;
- cost is the total of every component: CDN, edge serve, fill, storage, control messages and coordinator compute;
- "met" counts file requests finished by their deadline.

**What these numbers are not:**
- not pre-registered;
- one world per family, with no confidence intervals;
- not compared at equal service;
- `household_mixed` and `game_release` ran before the 4-partial-source cap was added (`MAX_PARTIAL`). The cap may shift those LP-MPC numbers slightly.

### household_mixed (401 requests: sync, files, updates, games, 17 streams)

| arm | cost | external traffic | deadlines met | stream stall | control msgs |
|---|---|---|---|---|---|
| `do_like` | $6.89 | 1,011 GB | 375/384 | 1,100 s | 0 |
| `shared_fair` | $6.89 | 1,011 GB | 377/384 | 1,100 s | 0 |
| `lpmpc_indep` | $9.57 | 980 GB | 378/384 | 0 s | 0 |
| `idal_joint` centralized | $9.57 | 961 GB | 378/384 | 0 s | 10,403 |
| `idal_joint` hierarchical | $9.83 | 961 GB | 378/384 | 0 s | 452 |
| `idal_joint` decentralized | $10.06 | 980 GB | 378/384 | 0 s | 32,106 |

### game_release (137 requests; one 40–150 GB game, pre-load and release-time downloads)

| arm | cost | external traffic | deadlines met | control msgs |
|---|---|---|---|---|
| `do_like` | $6.10 | 1,294 GB | 100/137 | 0 |
| `shared_fair` | $6.08 | 1,300 GB | 103/137 | 0 |
| `lpmpc_indep` | $14.38 | 1,626 GB | 93/137 | 0 |
| `idal_joint` (all variants) | $14.37–14.38 | 1,626 GB | 93/137 | 1,075–57,369 |

### patch_day (258 requests: OS and app updates, files)

| arm | cost | external traffic | deadlines met | control msgs |
|---|---|---|---|---|
| `do_like` | $1.73 | 194 GB | 230/258 | 0 |
| `shared_fair` | $1.73 | 194 GB | 232/258 | 0 |
| `lpmpc_indep` | $1.90 | 194 GB | 254/258 | 0 |
| `idal_joint` (all variants) | $1.87 | 191 GB | 255/258 | 405–33,573 |

### model_sites

**Incomplete.** After more than 20 minutes, not even the first arm (`do_like`) had finished. The other families take 4–38 s per arm.

- **World size:** 271 requests, about 7 TB of model versions, at two office sites of 20–200 devices.
- **Likely cause:** hundreds of concurrent transfers share one site uplink for many simulated hours, so every 1 s slot runs a large rate allocation.

This is a simulator performance problem. It has to be solved before dev runs, because `model_sites` is one of the eight pre-registered families.

### Relative numbers (`idal_joint` hierarchical)

| family | vs `do_like` | vs `lpmpc_indep` | deadlines vs `do_like` |
|---|---|---|---|
| household_mixed | cost +43% | cost +2.7%, external −1.9% | +3 |
| game_release | cost +136% | cost 0% | −7 |
| patch_day | cost +8% | cost −1.6%, external −1.5% | +25 |

## 4. Observations

1. **The coordinator barely moves cost.**
   - Dedup followers did form (up to 19,424 follow decisions in `patch_day`), but external traffic fell only 1.5–2%. In these worlds few devices behind the same household or site download the same object at the same time. The peers and caches that LP-MPC already uses take most of the reuse.
   - In `household_mixed`, edge placement filled 83 GB and cost more than it saved.
2. **The cost gap to `do_like` comes from the execution engine, not from coordination.**
   - `lpmpc_indep` plans over all three CDNs and buys mid and premium capacity whenever the deadline looks unreachable on the cheapest one. `do_like` stays on one cheapest-adequate CDN.
   - In `game_release` this costs 2.4× and still meets fewer deadlines (93 vs 100). The receiver-aware rules evidently misjudge when buying capacity helps on congested aggregation links.
   - This is a weakness to fix in the engine. It is not a coordination result.
3. **Service differs, so cost alone is not a comparison.**
   - LP-MPC arms remove streaming stalls in `household_mixed` (0 s vs 1,100 s) and meet many more deadlines in `patch_day` (255 vs 230).
   - The pre-registered comparison only counts savings at equal service, and it tunes each arm's knobs on dev. Neither has been done yet.
4. **Coordination variants differ only in control traffic.** Cost and service are almost identical across the three. Hierarchical sends 20–50× fewer external messages than centralized or decentralized.
5. **Caches lose money at low CDN prices.** At the volume tier drawn for these worlds, edge serving ($0.001–0.006/GB) is not much cheaper than budget CDN egress ($0.002–0.010/GB). So caching and placement mostly add cost. This will be shown in the pricing sensitivity analysis, not tuned away.

## 5. The brief's seven questions: current evidence

| question | status |
|---|---|
| 1. What does IDAL do that existing systems do not? | Candidates G1–G5 from the audit. None shown to matter yet. |
| 2. Which advantages are experimentally demonstrated? | None. No pre-registered result exists. |
| 3. Which remain hypothetical? | All of G1–G5. |
| 4. Which components are responsible for improvement? | Not measured (ablation not run). Smoke runs suggest coordination contributes ≈ 0–2% of cost. |
| 5. Does ML contribute? | No ML is used. The pre-registered rule adds a demand forecaster only if it beats non-ML forecasts on dev. |
| 6. Can competitors reproduce the benefits? | Dedup and shaping as implemented are reproducible by a Delivery Optimization-style client (longer HTTP delay, background priority). |
| 7. Does it justify commercial development? | Not answerable yet. Phase 6 (desk study) and these smoke runs both point the same way: no advantage so far. |

## 6. Next steps

1. **Fix the LP-MPC engine's capacity buying** (observation 2), and tune every arm's knobs on dev as pre-registered, so that comparisons are at equal service.
2. **Build the remaining baselines:** `ecdn_like`, `coop_cost`, and the cost-only reference arms (budget CDN, zero-egress storage, public model hosting).
3. **Build the rolling-horizon min-cost-flow coordinator** (`NETWORK_ARCHITECTURE.md` §3.1). It is the stronger coordinator, and Phase 8 needs it for the bounds.
4. **Phases 4–8:** gateway modes, caching policies, ablation A–G, oracle and LP bounds.
5. **Pre-registered `v6dev` runs, then `v6final`.** Estimated ~3 h on 8 cores, run in checkpointed jobs that survive sleep.

## Reproduce

```
python -m research.netsim.calibrate 50 v6cal2
python -m unittest research.netsim.test_netsim
python research/netsim/smoke.py household_mixed,game_release,patch_day,model_sites 100 2
```

Raw smoke output: `research_results_v6/smoke/`.
