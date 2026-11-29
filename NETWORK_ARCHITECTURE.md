# IDAL network-wide acquisition: architecture and experiment design

Status: design for Phases 2–9, written 2026-11-28 on branch `network-wide-v6`, before any code or data. It is up for review. The pre-registration in `research/PREREGISTRATION_V6.md` freezes the parts that affect claims.

Earlier code, reports and raw results (iterations 1–5, Phase 6) are not modified. New code goes in `research/netsim/`. It imports existing modules (`lp.py`, `traces.py`, `real_traces.py`, `population.PRICE_SOURCES`, `population.Cache`, `policies.LpMpc`) rather than editing them.

## 1. Questions the design must answer

1. Does joint, network-wide acquisition save at least 5% total cost over the strongest conventional architecture at equivalent service? (Thresholds: `research/PREREGISTRATION_V6.md` §1.)
2. Where does any saving come from: scheduling, dedup, source availability, coordination, caching, prefetching, extra infrastructure, or lower service?
3. How close do conventional systems get to the offline optimum? Is there headroom at all?
4. Which candidate gaps G1–G5 (`COMPETITIVE_CAPABILITIES.md`) show measurable value?

## 2. Multi-user network simulator (Phase 2)

### 2.1 Why a new simulation level

`research/sim.py` simulates chunks over keep-alive connections for one download. Iteration 5 (`population.py`) runs that per segment for a few hundred viewers. That costs too much at 10,000 users over hours. Users also share only caches and peer upload, not links.

The new simulator is **flow-level with a chunk-level calibration**:

- **Rates on shared links:** time is slotted (Δt = 1 s). Each slot, active transfers on each link get a rate from a capacity-constrained allocation.
  - The default is weighted max-min (TCP-like), with one weight per transfer.
  - Coordinated arms may instead apply reservations that the coordinator has set.
- **Per-transfer behaviour from the existing engine:**
  - connection setup and keep-alive costs, timeouts and losses from `sim.py`'s parameters;
  - each user's LP-MPC plans its own split across sources from its own outcomes, as now.
- **Calibration gate:**
  - Before any experiment, run 50 small instances (10 users, one household link) both ways: flow-level, and chunk-level with `sim.py` per transfer and the link shares imposed.
  - Pass if median per-transfer completion-time error is ≤ 10% and total cost error is ≤ 3%.
  - If it fails, fix the model, or limit all claims to sizes where chunk-level simulation is affordable. Either way, the outcome is reported.
- **First gate result (2026-11-29, `research_results_v6/calibration/calibration.json`): FAIL.**
  - Run: `python -m research.netsim.calibrate 50`, on 50 `v6cal` traces with LP-MPC in both simulators.
  - Fluid LP-MPC cost is 27% lower than chunk LP-MPC. Median completion-time error is 15%, against the 10% limit, and the deadline outcome agrees on 84% of traces.
  - During diagnosis, two fluid-model defects and one harness bug were fixed:
    - holder-pattern bookkeeping for partial sources;
    - a request-pipelining efficiency factor;
    - a source-name collision in the calibration harness.
  - The remaining error was separated by running identical trivial policies in both simulators:
    - single CDN source: 3.8% median time error, −0.6% cost;
    - all sources in parallel: 22% early finish (median), −1.4% cost. The fluid model has no last-chunk stragglers, which dominate these 2–32 MiB downloads.
  - The 27% cost gap is therefore mostly a planner difference: the fluid planner buys less CDN than chunk LP-MPC (185 vs 271 MiB over the 50 traces). It is not mostly a network-model error.
  - Until the gate passes, `lpmpc_indep` in this simulator must not be described as identical to iteration 4–5 LP-MPC.
  - The `v6cal` seeds have now been used for diagnosis. Any re-run of the gate uses a new seed string (`v6cal2`).
- **Fixes after the first result (tuned on `v6cal` only):**
  - **LP-MPC ports:** the fluid planner is now a port of `policies.LpMpc` (`planner='lpmpc'`) and of v5 `ReceiverAwareLpMpc` (`'lpmpc_rx'`, used by `lpmpc_indep`). The port covers:
    - the exact pattern LP (HiGHS);
    - the cheapest-holder rule;
    - a work-conserving fallback when the plan is infeasible;
    - straggler-capped planning estimates;
    - estimate updates per completed piece, with request latency counted;
    - blocked sources excluded from the plan for 0.4 s after a failure (this was the largest single cause of the cost gap).
  - **Reservation-based transfer model:**
    - pieces are reserved at request time (concurrency × piece, plus the slot's expected pieces) and credited on completion;
    - timeouts, outages and loss-burst resets waste in-flight bytes and return the pieces to the pool;
    - endgame duplicates race the straggler;
    - pieces are requested in the policy's price order.
  - **Allocation bug:** infinite-capacity links counted as saturated, which froze every flow at the smallest cap.
  - **Timeouts:** the multi-user world uses stall timeouts (no progress for the timeout period). Completion timeouts (`sim.py` semantics) livelocked large pieces on congested household links. Calibration keeps completion timeouts.
- **Gate on fresh `v6cal2` (2026-11-29, `research_results_v6/calibration/calibration_v6cal2.json`): FAIL on the pre-defined small-file gate.**

  | check (v6cal2) | median time error | total cost error | within 10% / 3%? |
  |---|---|---|---|
  | LP-MPC, 2–32 MiB (the gate) | 19.2% | −10.3% | no |
  | single CDN, 2–32 MiB | 2.5% | 0.0% | yes |
  | all sources in parallel, 2–32 MiB | 26.7% | −5.0% | no |
  | LP-MPC, 256 MiB (diagnostic) | 4.2% | −3.7% | time yes, cost no (by 0.7 pp) |
  | all sources in parallel, 256 MiB (diagnostic) | 2.0% | −1.0% | yes |

  - **Reading:** the flow-level model matches the chunk simulator closely for large transfers, which is the size range of every v6 workload except sync and small files. It does not match for 2–32 MiB downloads lasting 0.3–5 s, where single 0.25 MiB chunk events dominate.
  - **Residual bias:** at 256 MiB the fluid LP-MPC is still 3.7% cheaper than the chunk LP-MPC. Any IDAL-vs-baseline saving below about 4% is inside the simulator's own bias for LP-MPC-based arms.
  - **Status:** the gate as defined has not passed. Using the 256 MiB check as the gate instead would be a change made after seeing results, and it is the user's decision.
- **Decision (user, 2026-11-29): the 256 MiB check replaces the small-file gate.**
  - **Logged as post hoc:** the change was made after the `v6cal2` results were seen. It is recorded in `PREREGISTRATION_V6.md` §8.
  - **Outcome under the adopted gate:**
    - the network model passes (single source and all-parallel);
    - LP-MPC passes on time (4.2%) but misses on cost by 0.7 pp (−3.7% against the 3% limit).
    - After the planning LP solver was replaced by an exact greedy (equal cost per plan; ties among sources split differently), the same `v6cal2` check gives 3.9% time and −3.3% cost. This is the code the experiments run. `linprog` and greedy results are both in `research_results_v6/calibration/`.
  - **Stated bias:** the fluid LP-MPC is ~4% cheaper than the chunk LP-MPC. For every comparison between an LP-MPC-based arm (`lpmpc_indep`, `idal_joint`, ablation arms A–G) and a non-LP-MPC arm, the report states this bias next to the saving. Savings whose CI lower bound is below 4% are reported as within simulator bias.
  - **Out of scope:** results for small transfers (sync, small files) are not covered by the calibration. They are reported separately and not used for claims.

### 2.2 Topology

```
origin(s) ──transit── CDN PoPs (3 CDNs × regions) ──peering── ISP aggregation (per region)
                                                                  │  edge cache (optional, per ISP)
                                                         household / site uplink (down/up caps)
                                                                  │  gateway (router-class or device-class, optional cache)
                                                         LAN (Wi-Fi/Ethernet capacity, shared)
                                                                  │
                                                     devices (PC, console, phone, TV, laptop)
                                                     phone: independent mobile interface (metered)
```

- **Regions:** 1, 3 or 8, each with 2–3 ISPs.
- **Households:** 1–6 devices each.
- **Sites (offices):** 20–500 devices behind one uplink. Sites test DO/MCC-like scenarios.
- **Link capacities:**
  - Access links are drawn from DSL / cable / fibre / fixed-wireless classes.
  - Mobile interfaces replay real 4G/5G throughput series from `research_data/real_traces/`, using split-specific file pools.
  - ISP aggregation links are oversubscribed by 1:10 to 1:50, with evening congestion.
- **Storage:** device and gateway caches have finite capacity, from 0 to 2 TB, varied by scenario. Edge caches are finite and charged storage cost.
- **Upload:** peers serve within their upload cap. They share it with their own traffic, and the household uplink is the shared bottleneck.
- **Churn:**
  - devices go online and offline in sessions;
  - peers leave and abort the transfers they serve;
  - sources have outages (CDN regional events, as in iteration 4).
- **Authorization:** a device may serve an object only to devices within its authorization group: same account, same household or site, or a publisher-granted group. This is enforced in source discovery. Unauthorized reuse is impossible in the simulator, not just penalised.

### 2.3 Workloads

| class | size | urgency / deadline | demand pattern |
|---|---|---|---|
| Large game download / update | 20–150 GB | urgent (user waiting) or pre-load (deadline = release time) | release events: correlated, regional, synchronous |
| Software / OS update | 0.1–5 GB | background, deadline 24–72 h | broadcast to device population, patch-day bursts |
| Video streaming | segments, 6 s | hard per-segment playback deadlines (existing ABR + QoE) | Zipf titles, live events, abandonment |
| AI model download | 1–200 GB, versioned with chunk-level overlap between versions | urgent or nonurgent | team/site correlated, version bursts |
| Background sync | 1–500 MB | deadline hours | per-device, uncorrelated |
| Urgent / nonurgent file requests | 1 MB–10 GB | deadline seconds–minutes / hours | Poisson |

Demand is generated from independent (Poisson) and correlated (release event, regional popularity, temporal drift) processes. The plan is fixed per workload, independent of the delivery method: requests, times, abandonment points and version choices. Every method then delivers the same requests. All content is synthetic: objects have generated byte strings or hashes and no real titles.

### 2.4 Prices (USD per GB unless stated)

- **Base case:** CDN tiers and origin egress from `population.PRICE_SOURCES` (list prices retrieved 2026-11-28), and edge serve and storage cost.
- **Mobile data:** a scenario parameter, 0 (unlimited plan) or $2–10/GB (metered).
- **Pricing structures for the sensitivity analysis:**
  - flat per GB;
  - volume tiers;
  - time-of-day (off-peak discount);
  - 95th-percentile billing on site uplinks and transit;
  - committed CDN volume with overage.
- **Coordination costs:**
  - control bytes, at the CDN price;
  - coordinator compute, at $0.05 per vCPU-hour (assumption, varied ×0.2–×5);
  - connection setup time and energy.

### 2.5 Control plane realism

- **Control messages:** each has a one-way delay of 20–200 ms, plus a coordinator decision period.
- **Stale state:** coordinators see link and peer state at least one decision period old.
- **Lost reports:** a lost report means the coordinator plans with the last known state.
- **Control traffic:** every message is counted in bytes.
- **Data path:** data never passes through the coordinator. The coordinator only emits per-user or per-household budgets: rate reservations, source shares, start times and cache directives.

### 2.6 Device overhead model

Gateways and peers are charged for the work they do:

- **CPU time:** per byte served, hashed (SHA-256 per 1 MiB piece, as in DO) and encrypted (TLS/DTLS).
- **Energy:** a J/byte figure for Wi-Fi and cellular, taken from published measurement literature. The parameter sources go in `research/netsim/params.py`.
- **Battery rules:** phones serve only while charging, or above a battery threshold (DO has a similar setting).

## 3. Joint coordinator (Phase 3)

### 3.1 Decision layers

| layer | period | decides | method |
|---|---|---|---|
| Placement | 5–15 min | which objects to retain or replicate in which authorized cache; prefetch | rolling-horizon LP over a time-expanded network with fractional cache variables, then randomized rounding and a capacity-repair heuristic |
| Allocation | 10–60 s | per-household/site rate reservations on shared links; source shares per request group; start/postpone of nonurgent requests; backup sources | rolling-horizon min-cost flow over a time-expanded graph (nodes = sources, caches, links per slot; arcs priced; deadlines as arc horizons) |
| Execution | per chunk | which connection fetches which chunk | existing LP-MPC per user, constrained by its budget (source caps, start time) |

The allocation layer is a minimum-cost flow problem when caching decisions are fixed. That gives integrality and fast specialised solvers. Placement couples the layers. It is solved approximately, with caches fixed between placement epochs. This follows Ioannidis & Yeh's alternation of routing and caching, which is cited and not claimed as new.

### 3.2 Coordination variants (all with the same information delays)

- **Centralized:** one coordinator per deployment with the global view (stale by delay). It solves the full allocation and placement.
- **Hierarchical:**
  - Region coordinators solve aggregate flows: per household or site, per object class.
  - The household or site gateway splits its budget across its devices.
  - This mirrors C3's "global view, local decision" split.
- **Decentralized:**
  - No coordinator beyond source discovery.
  - Each household runs dual decomposition: link "prices" are updated locally from observed congestion and exchanged with neighbours or the tracker.
  - Each user's LP-MPC adds these prices to source costs.

### 3.3 Solver dependency (decision needed)

The project is standard library only. `lp.py` is a dense simplex that is fine for one download but not for time-expanded networks with 10⁴–10⁶ arcs. Two options:

1. **Stay stdlib.** Write a network-simplex or successive-shortest-path min-cost flow in pure Python. Placement uses a Lagrangian heuristic. The oracle is limited to tiny instances solved by enumeration or dense LP.
2. **Add SciPy (HiGHS LP/MILP; BSD/MIT licensed, free).** It would be used only by the coordinator, the oracle and the bounds. It would never be required by the SDK. This is the only way to get credible MILP optima for small multi-user instances and LP bounds for large ones.

**Recommendation: option 2.** It is a free open-source download that needs the user's approval. Plots would need matplotlib (also free), or hand-written SVG with no extra dependency.

### 3.4 First implementation (2026-11-29, `research/netsim/coordinator.py`)

The first coordinator implements three rule-based mechanisms on top of LP-MPC execution. It does not yet implement the rolling-horizon time-expanded min-cost flow of §3.1. That is the next step, and it is needed both as a stronger coordinator and for the Phase 8 bounds.

| mechanism | decides | rule |
|---|---|---|
| dedup (leader–follower) | which concurrent downloads of one object skip the CDN | within an authorization scope (household/site; ISP when the publisher allows peers), the most advanced download leads; another follows (no CDN or mobile sources; pulls the leader's bytes) only if it can still meet its deadline after 1.2× the leader's ETA |
| shaping | rate reservations on household/site downlinks | while urgent or streaming traffic is active, each non-urgent transfer is capped at 1.25× its deadline-meeting rate |
| placement | which objects to fill into ISP edge caches | place if (bytes still needed by active requesters + ½ object per arrival in the last 30 min) × (cheapest CDN − edge serve price) exceeds fill + 1 h storage, with ≥ 2 distinct devices |

**Variants (`VARIANTS`):**

| variant | dedup + shaping | placement | control messages |
|---|---|---|---|
| centralized | central coordinator, 30 s period, 200 ms delay | central, 300 s | every active transfer reports externally |
| hierarchical | household/site gateway, 5 s period, 20 ms delay | regional, 300 s, 200 ms | LAN for local; one aggregate report per gateway for placement |
| decentralized | each device asks the tracker for concurrent downloaders every 10 s, 1 s delay | none | one tracker query per transfer per period |

**Rules for all variants:**
- Decisions apply after the control delay and stay in force until the next decision. Transfers that start in between run uncoordinated (stale information).
- Data never passes through a coordinator. Control bytes are priced at the premium CDN price; coordinator CPU time is priced at `COMPUTE_VCPU_H`.
- **Ablation toggles:** `dedup`, `shape` and `place` can each be switched off (`make_joint(variant, dedup=False, ...)`).

**Known limitations:**
- No ISP-aggregation shaping (household and site links only).
- The placement fill does not load the simulated links.
- The demand estimate is a fixed rule, not tuned.
- Placement and dedup interact: bytes already served from a leader are excluded from the placement estimate.

The gateway can be a router-class box, a PC or a phone. It receives a manifest request from another device (for example a console) on the LAN and acquires the content itself.

- **Manifest:**
  - object ID, version, size, piece size (1 MiB), a SHA-256 hash per piece and a Merkle root;
  - the publisher signs the manifest. The simulator uses Ed25519 semantics, with signing cost modelled and real hashing in tests.
  - This mirrors DO's Pieces Hash File.
- **Authorization:**
  - the requesting device presents a publisher-issued token, and the gateway fetches only with that token;
  - the gateway serves a cached copy only to devices in the token's authorization group;
  - DRM licences and keys always go device-to-publisher directly, never through the gateway (as in eCDN).
- **Versioning:** a new version reuses pieces whose hashes match the cached version (chunk dedup). A reused piece is counted as dedup, not scheduling.
- **Cache lookup:** gateway cache, then LAN peers, then edge, then CDN/origin. Each has its own lookup latency.
- **Integrity:** a piece that fails verification is discarded and refetched from another source. The test suite injects corrupted pieces and peers that lie about what they hold.

The six compared modes run on identical requests and capacities:

| # | mode | what changes |
|---|---|---|
| 1 | direct HTTP | device fetches from CDN over the household uplink |
| 2 | ordinary forwarding | gateway routes packets; equals 1 plus a hop (no expected benefit) |
| 3 | application proxy, same source | gateway fetches from the same CDN and relays; adds latency and LAN bytes, no expected benefit unless the device's own stack is the limit |
| 4 | proxy + local cache | repeat requests in the household served from the gateway cache |
| 5 | multi-source gateway | gateway uses CDN + authorized peers + edge + its own second interface |
| 6 | coordinated gateway | 5 under the network-wide allocation (§3) |

Modes 2 and 3 are expected to show no benefit, and they are reported as such. A result where mode 3 beats mode 1 is treated as a simulator bug until it is explained. Mode 5 with a phone's metered mobile interface is charged mobile data at the scenario price.

## 5. Caching and prefetching (Phase 5)

The compared policies are all charged fill, replication, storage and unused-prefetch bytes:

- LRU, LFU, GDSF (cost-aware; existing `population.Cache`)
- popularity-based static placement from the previous day's counts
- conventional cooperative caching (hash-partitioned across authorized household and edge caches, with local LRU)
- cost-aware cooperative caching (GDSF with remote-fetch price)
- joint caching and acquisition (§3.1 placement layer)

Demand statistics may use only aggregates:

- per region and object, counts at a 15-minute granularity or coarser;
- optionally with Laplace noise (ε = 1 per day) to test privacy-preserving statistics.

Per-user request histories are never available to the coordinator.

**ML rule:** an ML demand forecaster (for example gradient-boosted counts) is added only if, on `v6dev`, its forecast beats both the previous-period count and an exponentially smoothed count by ≥ 10% in weighted absolute error. It also has to turn that into a cost saving of ≥ 1% over the joint optimizer fed the non-ML forecast. Otherwise ML is reported as not contributing and is dropped.

## 6. Baselines (Phase 6)

Every arm gets the same sources, caches, peers, interfaces and storage as joint IDAL in the scenario. The only exception is the infrastructure-only arms, which are labelled as such. Arms marked "approximation" are not the commercial implementation.

| arm | what it does | approximation of / difference |
|---|---|---|
| `cdn_only` | single cheapest-adequate CDN, HTTP only | naive reference, not primary |
| `cdn_cache` | CDN + pull-through edge and gateway caches, LRU/GDSF | ISP/site cache programme |
| `p2p_assisted` | CDN + tracker-matched authorized peers, rarest-first, HTTP fallback | Akamai NetSession / BitTorrent with web seeds |
| `do_like` | parallel HTTP + cache + group-scoped peers, 1 MiB hashed pieces, foreground/background priority, HTTP delay timers, per-device bandwidth caps | approximation of Microsoft DO + MCC; no access to Microsoft's peer-matching internals; parameters from public docs |
| `ecdn_like` | buffer-aware HTTP/P2P per segment, concurrent HTTP when P2P is late, subnet peering groups | approximation of Microsoft eCDN / peer-assisted SDKs |
| `lpmpc_indep` | per-user LP-MPC over all sources, no coordination | IDAL iteration 4–5 engine |
| `shared_fair` | `do_like` + weighted fair sharing with urgency classes at household/site link | conventional shared-bandwidth coordination (router QoS + DO background priority) |
| `coop_cost` | cooperative caching + cost-aware source routing (multi-CDN cost steering + nearest authorized cache) | C3/VDX-style steering + cooperative caches |
| `idal_joint` | §3 joint coordinator + LP-MPC execution (hierarchical variant unless dev selects otherwise; see pre-registration) | the system under test |

The **strongest conventional architecture** is chosen on dev by the pre-registered rule (`PREREGISTRATION_V6.md` §3). It can be any non-IDAL arm except `cdn_only`.

## 7. Ablation (Phase 7)

| arm | adds to independent LP-MPC |
|---|---|
| A | nothing (`lpmpc_indep` restricted to CDN + origin) |
| B | source discovery (authorized peers, edge visible as sources) |
| C | local content reuse (device/gateway retains what it fetched; household reuse) |
| D | cooperative caching (placement across authorized caches) |
| E | network-wide coordination (allocation layer only, no placement) |
| F | gateway acquisition (mode 5) |
| G | all (= `idal_joint`) |

Each arm's saving is split into accounting categories, computed per byte and per dollar from simulator logs:

- **Scheduling:** price-mix change at equal bytes per source class.
- **Dedup:** external bytes avoided because a copy already existed in an authorized cache or peer.
- **Source availability:** bytes moved to a cheaper source that the baseline could not see.
- **Coordination:** savings from postponement and shared-link reservations. Measured as the cost difference of E vs A at equal bytes per source.
- **Caching:** retention-driven hits.
- **Prefetching:** prefetch hits minus unused prefetch bytes.
- **Infrastructure:** the saving of an infrastructure-only arm, i.e. the same caches and peers with conventional LRU and fair sharing and no IDAL logic. This is credited to the infrastructure, not to IDAL.
- **Service change:** cost difference explained by lower bitrate, missed deadlines or abandonment. Arms that fail non-inferiority are reported, but their saving is not counted.

Incremental contributions are reported in two ways. One is in the A→G order. The other is Shapley values over the five capability toggles (B–F; 2⁵ = 32 runs per workload on dev, fewer on final if needed for compute). Ordering effects are then visible.

## 8. Oracle and bounds (Phase 8)

- **Small instances (≤ 10 users, ≤ 20 objects, ≤ 2 h at 10 s slots):**
  - Exact time-expanded MILP: integer cache placement, continuous flows, deadlines as hard constraints, and lateness priced as in iteration 4.
  - It gives the minimum total cost, the minimum external traffic (separate objective) and the maximum reliability (lexicographic).
  - Requires a MILP solver (§3.3).
- **Larger instances:**
  - LP relaxation (fractional caching, fluid flows) gives a lower bound on cost.
  - The rounded, simulated `idal_joint` schedule and a clairvoyant feasible schedule (plan with true future demand, executed in the simulator) give upper bounds.
  - The reported gap is (upper − lower) / lower.
- **Collective-optimization headroom:** the clairvoyant joint optimum against the sum of clairvoyant per-user optima on the same instance. If this gap is small, network-wide coordination cannot matter regardless of algorithm.
- **Reference points:** each baseline's cost is reported as a fraction of the way from the bound to `cdn_only`.

## 9. Evaluation (Phase 9)

- **Metrics:**
  - total delivery cost, broken out by CDN, origin, transit, mobile, storage, fill, compute and control;
  - traffic: CDN, external internet (bytes crossing an ISP boundary) and total network (all links, LAN included);
  - service: per-user completion time (p50 and p95), deadline reliability, streaming QoE, startup delay and rebuffer ratio;
  - caching: cache hit rate, by bytes and by requests, and storage utilization;
  - fairness: Jain's index over per-user slowdown, and the worst-decile slowdown;
  - overhead and integrity: coordinator CPU and memory, control traffic, scaling, and integrity failures (detected and missed).
- **Equivalent service:** non-inferiority margins as in V5 for streaming, plus a deadline-reliability margin of −0.5 pp for files (see pre-registration). An arm is compared to the strongest conventional arm only where both meet the margins against `shared_fair`.
- **Equivalent budget:** same storage, same peers and same interfaces for every arm. In addition, there is a cost–service Pareto frontier per arm, sweeping each arm's own knobs (urgency weights, cache size, peer share).
- **Pricing sensitivity:** the five pricing structures in §2.4 × 3 price levels.
- **Expected no-benefit workloads (pre-registered):**
  - single user per household, no repeats, flat prices;
  - fully urgent workloads on uncongested links;
  - single-vendor workloads where `do_like` already has peers and cache.
- **Scale:**
  - 10, 100 and 1,000 users on dev and final;
  - 10,000 users for scalability only (runtime, memory, control traffic, coordinator solve time), one workload per scenario family, if the 1,000-user runs finish in under 1 h each.
- **Statistics:** paired cluster bootstrap over workloads (2,000 resamples), ratio-of-sums statistics, two-sided 95% CIs. No multiple-comparison correction on the single primary contrast; Holm correction on the secondary contrasts.
- **Charts:** scalability (solve time, control bytes, saving vs users) and cost–service Pareto frontiers. SVG if no plotting library is approved.

## 10. Review decisions (user, 2026-11-28)

1. **Solver dependency: approved.** SciPy 1.18.1 (HiGHS LP/MILP) and matplotlib 3.11.2 are installed. They are used only in `research/netsim/` (coordinator, oracle, bounds, charts). The SDK stays standard library only.
2. **Flow-level simulation: approved,** subject to the §2.1 calibration gate.
3. **Compute budget: 1–3 days rejected.** The machine cannot be promised continuous connectivity or uptime for that long. The constraints that follow:
   - **No network access:** experiment runs need none.
   - **Resumable jobs:** every run is a checkpointed job (one workload × one arm × one user count), appended to a `jobs.jsonl`, as in `research/stream5_pipeline.py`.
   - **Sleep and restart:** a sleep pauses the process and a restart resumes from the last checkpoint. No result depends on wall-clock continuity: compute-time metrics are CPU time per job, not elapsed time.
   - **Budget:** dev plus final must fit in about 8 h of compute on this machine (8 cores, shared with the iteration-5 pipeline while that runs).
   - **Reductions to fit the budget,** applied in this order and before any final workload is generated:
     1. shorter workload horizon (6 h, then 3 h, then 2 h)
     2. Shapley runs on dev only (A→G ladder on final)
     3. fewer 100-user workloads
     4. final at 3 workloads per family (minimum)

     Each reduction is logged in `PREREGISTRATION_V6.md` §8.
   - **Measured, not guessed:** the per-job runtime is measured on calibration and dev jobs before the final size is fixed.
4. **Simple-alternative reference arms: approved.** The Phase 6 simple alternatives become cost-only reference arms: budget CDN at volume price, zero-egress storage served direct, and public model hosting for the AI-model family. They change prices, not architecture, so they are not candidates for "strongest conventional" (§6). They are reported next to every result, including `idal_joint` under the same prices, so a reader can see whether switching provider beats switching delivery system.
