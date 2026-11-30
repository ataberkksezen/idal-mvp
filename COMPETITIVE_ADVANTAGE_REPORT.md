# IDAL network-wide program (v6): competitive advantage report

**Status:** final, 2026-11-30. Branch `network-wide-v6`.
**Governing documents:** `research/PREREGISTRATION_V6.md` (frozen §1–4 and 6; every change is in its §8 log), `research/V6_COMPLETION_PLAN.md`, `NETWORK_ARCHITECTURE.md`, `COMPETITIVE_CAPABILITIES.md`.
**Raw results:** `research_results_v6/{dev,final,oracle,studies}/`. Generated tables: `research_results_v6/final/report.md`, `research_results_v6/final/ref_arms.md`, `research_results_v6/oracle/report.txt`, `research_results_v6/studies/report.md`.

## Answer first

**No competitive advantage was found.** The pre-registered primary result is negative.

- **Primary contrast** (`v6final`, 1,000 users, 21 workloads in 7 families):
  - The selected IDAL configuration costs **23.8% more** than the strongest conventional architecture, `shared_fair`: saving −23.8%, 95% CI [−33.8%, −16.7%]. That is $951.97 against $769.15.
  - It is **not service-equivalent**. It fails two pre-registered margins: p95 urgent completion time (+8.4%, CI upper bound +28.2% against a +5% margin) and streaming startup delay (+0.59 s, CI upper bound +0.93 s against +0.25 s).
  - It meets more deadlines (+2.3 pp, CI +1.2 to +3.6 pp) and has a lower worst-decile slowdown (−30%). The extra spend buys some reliability; it is not a saving.
  - **No milestone is reached** or even consistent with the data. The 5% minimum would need the CI lower bound above +5%; it is at −33.8%.
- **The negative result is robust.**
  - IDAL is dearer than every conventional arm except `coop_cost`, and about as dear as naive `cdn_only` (saving −2.6%, CI [−17.5%, +14.9%]).
  - It loses in 7 of 8 families. Its only cheaper family, streaming_live (saving +21.0%), fails the startup margin.
  - It loses at 10 users (−46.9%) and 100 users (−21.2%), in all three expected-no-benefit families, under all 5 pricing structures at all 3 price levels (−20.1% to −45.1%), and under the alternative edge-billing model (bound: −7.3% to −19.1%).
- **Simple alternatives beat every architecture by a wide margin.**
  - Re-pricing the same `cdn_only` bytes with zero-egress storage costs $17 against $769 for `shared_fair` at 1,000 users.
  - At a budget CDN's volume price it costs $329.
  - For model_sites, public model hosting makes the model bytes free.
  - This matches the Phase 6 desk study: pricing beats scheduling.
- **The loss comes from buying CDN capacity.**
  - IDAL takes 9.4% fewer CDN bytes than `shared_fair`, but spends $276 on mid- and premium-tier capacity and $40 more on edge fills.
  - Bottleneck-aware purchasing cuts the original engine's overspend by 33–40%, but even with perfect knowledge it stays 45% above `shared_fair` on dev.
- **There is little headroom for any coordinator.** On 18 small oracle instances (10 users, 1 h, files only), a clairvoyant optimal schedule at each conventional arm's own reliability is 0–6% cheaper in most families. It is 12–14% cheaper only in game_release and household_mixed. Part of the household_mixed gap comes from an oracle simplification (unbounded pull-through cache storage).

## 1. What was compared

### Arms

| arm | what it is | equal-access notes |
|---|---|---|
| `cdn_only` | one CDN, no caches or peers | naive; excluded from the strongest-conventional candidates |
| `cdn_cache` | CDN plus pull-through ISP/site cache | |
| `p2p_assisted` | CDN plus authorized peers (BitTorrent web-seed style) | |
| `do_like` | Delivery Optimization-like: peers in group scope, pull-through cache, background HTTP delay | |
| `shared_fair` | `do_like` plus weighted fair sharing of household links (foreground/background classes) | the pre-registered reference |
| `ecdn_like` | buffer-aware HTTP+P2P per segment, subnet peer groups, HTTP rescue when P2P is late | |
| `coop_cost` | hash-partitioned cooperative caching across edges and gateways, cost-aware CDN steering | |
| `lpmpc_indep` | the per-user LP-MPC acquisition engine of iterations 1–5, no coordination | given the pull-through cache |
| `lpmpc_ba` | `lpmpc_indep` with bottleneck-aware capacity purchasing (deployable estimator) | a setting of `lpmpc_indep` |
| `idal_joint` | LP-MPC engine plus network-wide coordination: dedup, edge placement, household shaping; variants centralized, hierarchical, decentralized and rolling-horizon LP (`rh`) | |

Every arm gets the same:
- topology: ISPs, aggregation and peering links, household and site lines, LAN;
- in-path caches;
- authorized peers;
- gateways;
- information delays.

Every arm pays every cost component (`NETWORK_ARCHITECTURE.md` §2.4), including control messages and coordinator compute.

### Pre-registered selection

**Tuning** was done on `v6dev` at 100 users, on 7 families, 2 workloads each, with each arm's frozen knob grid (`research/netsim/grid.py`). The chosen setting was then confirmed at 1,000 users.

| arm | selected setting | dev100 cost vs `shared_fair` (95% CI) | why it is not equivalent (point estimates) |
|---|---|---|---|
| `shared_fair` | `bg_http_delay=60, urgent_w=4` | — | CI-equivalent to itself |
| `lpmpc_indep` | cheapest CDN only, `safety=1.0` | −4.3% [−9.2%, −2.0%] | reliability, p95 urgent, startup |
| `ecdn_like` | `rescue_s=5`, one CDN | −0.7% | reliability, p95 urgent, bitrate, QoE |
| `do_like` | `bg_http_delay=300` | −0.3% | reliability, p95 urgent |
| `p2p_assisted` | cheapest CDN | −1.3% | reliability, p95 urgent |
| `cdn_cache` | cheapest CDN | +5.5% | p95 urgent |
| `coop_cost` | LRU, `safety=1.0` | +89% | reliability, p95 urgent, startup |
| `idal_joint` | `rh`, `ba='deploy'`, `shape=False`, `rh_caps=False` | +39.6% [+22.8%, +58.8%] | startup |

**Selection:**
- **Strongest conventional:** `shared_fair`, the only CI-equivalent candidate, at both 100 and 1,000 users on dev.
- **IDAL configuration:** no IDAL setting was equivalent. The logged tuning rule (§8 of the pre-registration) took the setting with the fewest point-estimate failures.
  - Its cheaper settings were not chosen. They only buy from the cheapest CDN and save about 4% (for example `joint:decentralized{cdn_set='cheapest'}`, +4.0% [+1.8%, +8.7%]). But they fail reliability, p95 urgent and startup, exactly as `lpmpc_indep` does.

## 2. Primary result (`v6final`, 1,000 users)

| quantity | IDAL − `shared_fair` (95% CI) | margin | met |
|---|---|---|---|
| **total cost (saving)** | **−23.8% [−33.8%, −16.7%]** | — | — |
| deadline reliability | +2.33 pp [+1.23, +3.60] | ≥ −0.5 pp | yes |
| p95 urgent completion | +8.4% [−1.7%, +28.2%] | ≤ +5% | **no** |
| streaming startup | +0.59 s [+0.06, +0.93] | ≤ +0.25 s | **no** |
| rebuffer ratio | +0.02 pp [+0.00, +0.04] | ≤ +0.10 pp | yes |
| bitrate | −0.8% [−1.8%, −0.1%] | ≥ −2% | yes |
| QoE per session | −0.32 [−0.45, −0.22] | ≥ −0.5 | yes |
| worst-decile slowdown | −30.2% [−51.5%, −1.4%] | ≤ +10% | yes |

Paired cluster bootstrap over workloads (2,000 resamples, seed 20261128), ratio of sums. Milestones: none reached, none consistent with the data. The result is also "within simulator bias", since the CI lower bound is below the 4% bias label.

### Where the money goes (pooled over the 21 workloads)

| | `shared_fair` | IDAL | difference |
|---|---|---|---|
| budget-CDN egress | $708.23 | $558.32 | −$149.91 |
| mid-tier CDN | $0 | $160.40 | +$160.40 |
| premium CDN | $0 | $115.80 | +$115.80 |
| edge serve | $44.28 | $59.77 | +$15.49 |
| edge fill (placement) | $11.21 | $51.41 | +$40.20 |
| storage, control, compute | $5.43 | $6.26 | +$0.83 |
| **total** | **$769.15** | **$951.97** | **+$182.82** |
| CDN bytes | 123.7 TB | 112.1 TB | −9.4% |
| edge / peer / LAN / gateway bytes | 11.9 / 15.2 / 8.2 / 2.7 TB | 18.8 / 18.9 / 6.6 / 5.5 TB | |

- **Capacity purchases are the whole loss.** IDAL takes 9.4% fewer bytes from CDNs, through more edge, peer and gateway reuse. But it buys $276 of mid- and premium-tier capacity, and its edge placement costs $40 more in fills.
- **Against `lpmpc_indep` (same engine, no coordination, cheapest CDN):**
  - IDAL takes 9.1 TB fewer CDN bytes. At that arm's average budget price this is worth about $51.
  - Its extra fills and edge serving cost about $65.
  - So the coordination layer's placement is roughly break-even, and slightly negative, at these prices. This is an accounting estimate, not an ablation.

### Every arm (1,000 users, primary families, pooled)

| arm | cost | vs `shared_fair` | reliability | p95 urgent (s) | worst-decile slowdown | equivalent to `shared_fair` |
|---|---|---|---|---|---|---|
| `lpmpc_indep` (cheapest) | $734.65 | −4.5% | 90.72% | 4,717 | 14.90 | no |
| `ecdn_like` | $761.16 | −1.0% | 90.31% | 4,571 | 12.30 | no |
| `do_like` | $767.49 | −0.2% | 90.40% | 4,639 | 17.84 | no |
| **`shared_fair`** | **$769.15** | — | 91.74% | 3,713 | 17.56 | (reference) |
| `p2p_assisted` | $780.09 | +1.4% | 90.09% | 5,032 | 13.33 | no |
| `cdn_cache` | $842.28 | +9.5% | 90.68% | 5,336 | 11.10 | no |
| `cdn_only` | $927.60 | +20.6% | 88.98% | 7,626 | 46.32 | no |
| **IDAL** | **$951.97** | **+23.8%** | **94.08%** | 4,026 | 12.25 | no |
| `coop_cost` | $1,616.43 | +110.2% | 90.30% | 4,294 | 12.50 | no |

The cheapest conventional systems are within ±5% of each other. Their differences are about the size of the simulator's stated bias. None of them is service-equivalent to `shared_fair`.

## 3. Secondary results

### Against each other baseline (Holm-adjusted one-sided p for "IDAL saves")

| reference | saving of IDAL (95% CI) | IDAL equivalent? | p (Holm) |
|---|---|---|---|
| `lpmpc_indep` (cheapest) | −29.6% [−40.2%, −23.1%] | yes | 1.000 |
| `ecdn_like` | −25.1% [−35.3%, −17.8%] | no (startup, slowdown) | 1.000 |
| `do_like` | −24.0% [−33.5%, −17.1%] | no (startup) | 1.000 |
| `p2p_assisted` | −22.0% [−34.1%, −12.8%] | no (startup, slowdown) | 1.000 |
| `cdn_cache` | −13.0% [−23.8%, −1.3%] | no (startup, slowdown) | 1.000 |
| `cdn_only` | −2.6% [−17.5%, +14.9%] | no (startup) | 1.000 |
| `coop_cost` | +41.1% [+27.1%, +49.4%] | no (p95 urgent, slowdown) | 0.003 |

IDAL beats only `coop_cost`, the arm with the most aggressive capacity buying. Even there it is not service-equivalent.

### Per family (against `shared_fair`)

| family | users | saving of IDAL (95% CI) | equivalent | failed margins |
|---|---|---|---|---|
| household_mixed | 1,000 | −24.1% [−32.8%, −21.7%] | yes | — |
| game_release | 1,000 | −23.8% [−60.1%, +1.0%] | no | p95 urgent |
| patch_day | 1,000 | −32.6% [−51.7%, −25.5%] | no | slowdown |
| streaming_live | 1,000 | **+21.0% [+16.9%, +27.4%]** | no | startup |
| congested_evening | 1,000 | −26.5% [−37.5%, −16.4%] | no | reliability, rebuffer |
| metered_mobile | 1,000 | −16.8% [−23.2%, −9.3%] | no | p95 urgent, rebuffer, bitrate, QoE |
| office_site | 1,000 | −82.6% [−103.2%, −45.0%] | no | p95 urgent |
| model_sites | 100 | −24.6% [−35.4%, −14.1%] | no | reliability, p95 urgent |
| N1 single device, flat | 100 | −24.8% [−33.5%, −15.8%] | yes | — |
| N2 all-urgent, uncongested | 100 | −31.9% [−40.4%, −20.8%] | yes | — |
| N3 single vendor | 100 | −23.4% [−37.9%, −12.3%] | no | p95 urgent, slowdown |

- **streaming_live:** IDAL takes 43% fewer CDN bytes here (2.04 against 3.55 TB), because it gets more from peers and the LAN (5.25 against 3.65 TB). But mean startup is 2.77 s against 1.51 s for `shared_fair`, over the same 1,339 sessions. This family is where the pooled startup failure comes from. It is a service trade, not a demonstrated saving.
- **Robustness check (post hoc, favours baselines):** picking a per-family "best conventional" on final selected `shared_fair` in every family, because no other arm was equivalent to it in any family. The numbers are therefore the same as the table above.

### User counts (pooled, primary families)

| users | saving of IDAL (95% CI) | equivalent |
|---|---|---|
| 1,000 (primary) | −23.8% [−33.8%, −16.7%] | no |
| 100 | −21.2% [−32.8%, −13.0%] | no (p95 urgent, startup, bitrate, QoE, slowdown) |
| 10 | −46.9% [−76.9%, −25.4%] | no (reliability, p95 urgent, startup, rebuffer, bitrate, QoE) |

There is no sign that coordination pays off with scale: the loss is about the same at 100 and 1,000 users.

### Pricing sensitivity (bytes re-priced; arms did not re-optimise for each structure)

| structure | low (×0.5) | base | high (×2) |
|---|---|---|---|
| volume tiers (primary) | −28.8% | −23.8% | −20.9% |
| flat (tier-0 list price) | −24.9% | −21.8% | −20.1% |
| time of day (×1.5 evening, ×0.7 night) | −28.1% | −23.9% | −21.7% |
| 95th-percentile billing | −35.1% | −31.2% | −29.1% |
| committed volume (80% of reference, 0.7× / 1.2× overage) | −45.1% | −40.5% | −37.8% |

IDAL's saving against `shared_fair` is negative in every cell. At high prices the loss narrows towards the ratio of CDN spend alone (−17.8%), because IDAL's extra edge fills, which do not scale with CDN prices, weigh less. It never reverses. Two structures make IDAL look worse:
- **95th-percentile billing:** its purchases come in bursts.
- **Committed volume:** the commitment follows the reference's volume per CDN, and the reference uses no mid or premium CDN. So every purchased byte is billed as overage at 1.2×.

**Edge billing model `'all'`** charges edge serve on forwarded misses too. Under this model, a conservative bound charges every CDN byte of both arms at the edge-serve price. That gives a saving of −19.1% at $0.001/GB and −7.3% at $0.006/GB. It was not re-simulated, as planned (deviation 13).

### Cost-only reference arms (same bytes as `cdn_only`, other prices; service = `cdn_only`'s)

| workloads | `cdn_only` | budget CDN volume price ($0.002/GB) | zero egress (R2-style storage) | public model hosting | `shared_fair` | IDAL |
|---|---|---|---|---|---|---|
| 1,000 users, primary (21) | $927.60 | $329.03 | **$17.02** | $927.60 | $769.15 | $951.97 |
| 100 users, primary (21) | $95.84 | $35.93 | $10.81 | $95.84 | $87.20 | $105.29 |
| 10 users, primary (21) | $10.64 | $3.50 | $8.29 | $10.64 | $10.38 | $15.25 |
| model_sites, 100 users (3) | $22.45 | $9.23 | $1.77 | **$0.00** | $12.40 | $15.45 |

**Caveats:**
- These arms keep `cdn_only`'s service, which is not equivalent to `shared_fair`'s: −2.8 pp reliability, p95 urgent about 2× worse.
- Zero-egress pricing has request fees and fair-use limits that this re-pricing does not charge.

Even so, the gap is one to two orders of magnitude. A content owner who can choose its storage pricing gains far more from that choice than from any delivery architecture tested here.

## 4. Oracle headroom (Phase 8, small instances)

**Method** (`research/netsim/oracle.py`): a clairvoyant time-expanded MILP solved with HiGHS. It has:
- every CDN, a pull-through edge source and authorized peers;
- shared-link capacities per slot, peer causality and component distinct-content constraints;
- 2 s fine slots, then 30 s slots.

For each simulated arm, the oracle finds the minimum cost that meets at least as many deadlines as the arm did. Headroom = 1 − oracle / arm.

**Instances:** fresh seed string `v6oracle`, 10 users, 1 h arrivals, files only, 3 per family, 30 in all.
- 18 instances are comparable.
- 6 are excluded because some arm or the oracle left a request unfinished, so the costs do not cover the same work.
- 6 have no solution within the 900 s limit: all three office_site, two model_sites and one metered_mobile. Those families have no bound.

| family (comparable instances) | `cdn_only` | `do_like` | `shared_fair` | `lpmpc_indep` cheapest | `coop_cost` | `lpmpc_ba` | `joint:hierarchical` |
|---|---|---|---|---|---|---|---|
| congested_evening (1) | 0.9% | 0.0% | 0.0% | 0.0% | 0.3% | 25.3% | 66.9% |
| game_release (1) | 24.2% | 12.1% | 11.8% | 11.9% | 56.0% | 57.0% | 76.9% |
| household_mixed (3) | 16.9% | 14.2% | 14.2% | 14.1% | 23.1% | 20.2% | 21.3% |
| metered_mobile (2) | 0.0% | 0.3% | 0.3% | 0.3% | 76.8% | 32.7% | 58.3% |
| patch_day (3) | 9.0% | 5.4% | 5.0% | 4.6% | 58.0% | 35.3% | 39.6% |
| N1 (3) | 0.5% | 0.5% | 0.5% | 0.5% | 5.0% | 9.8% | 13.7% |
| N2 (3) | 0.4% | 0.1% | 0.1% | 0.0% | 47.5% | 46.5% | 45.1% |
| N3 (2) | 8.5% | 6.6% | 6.6% | 6.9% | 8.6% | 11.4% | 12.5% |

**Reading the table:**
- **Conventional arms are close to optimal on these instances.** Their headroom is 0–6% in congested_evening, metered_mobile, patch_day and the no-benefit families.
- **Two families show more headroom: household_mixed (14%) and game_release (12%, one instance).**
  - In household_mixed nearly all of it is in one instance, `household_mixed 2`, at 17%. There the oracle prefetches into the edge and serves later requests from it.
  - The oracle's pull-through edge has no storage limit, while the simulator's caches are finite LRU. That instance also ended at a 9.3% MIP gap.
  - So this headroom is partly an oracle simplification, and partly a real placement opportunity that no simulated arm captured, IDAL included.
- **Capacity-buying arms sit 10–77% above the optimum at the same reliability** in every family (`lpmpc_ba`, `joint:hierarchical`; `coop_cost` everywhere except congested_evening). That is the same overspend the final run measured.
- **Static vs joint link sharing:** the oracle variant with fixed per-household shares of every shared link was infeasible at the reference reliability on 9 of 18 comparable instances.
  - On the other 9, joint sharing saved 0% on five, about 4–10% on two, and 33% and 45% on one N2 instance and one metered_mobile instance. On one instance it was 2% dearer (MIP gap).
  - Fixed partitioning wastes idle capacity, so it is not a meaningful "no coordination" baseline. Conventional work-conserving fair sharing is the right baseline, and the table above shows how close it gets.
- **Limits:**
  - 10 users and 1 h only.
  - Streams are excluded.
  - The IDAL column is the round-1 `joint:hierarchical`. The oracle sweep was set up before dev selection, so the selected `rh` configuration was not run on these instances.
  - At 1,000 users the sharing opportunities are larger. The oracle could not be solved at that size, so whether headroom grows with scale is untested.

## 5. Where savings or losses come from (Phases 4, 5, 7)

All tables: `research_results_v6/studies/report.md`.

### 5.1 Ablation ladder A→G (100 users)

The ladder adds one capability at a time to the LP-MPC engine with bottleneck-aware purchasing (`lpmpc_ba`).
- Step E switches to the coordinator (`idal_joint[rh]`, with dedup, shaping and, together with D, edge placement).
- Step G gives every phone's mobile interface to the gateway.

| step | dev cost (14 workloads) | saving vs A (95% CI) | final cost (21 workloads) | saving vs A (95% CI) | final reliability | final worst-decile slowdown |
|---|---|---|---|---|---|---|
| A: LP-MPC, CDN only | $89.72 | — | $147.51 | — | 91.36% | 16.19 |
| B: + peers and edge cache visible | $75.28 | +16.1% [+6.1, +28.1] | $120.70 | +18.2% [+7.7, +31.6] | 93.66% | 11.10 |
| C: + LAN and gateway reuse | $74.80 | +16.6% | $120.16 | +18.5% | 93.87% | 10.03 |
| D: + cooperative caching | $73.28 | +18.3% | $116.08 | +21.3% | 93.76% | 11.06 |
| E: + network-wide coordination | $64.95 | +27.6% [+16.6, +37.1] | $104.25 | +29.3% [+18.8, +42.3] | 93.71% | **307.14** |
| G: + mobile interfaces | $3,558.72 | −3,866% | $2,733.12 | −1,753% | 95.03% | 268.23 |
| *`shared_fair` on the same workloads* | *$44.90* | | *$87.20* | | | |

- **B is infrastructure.** Seeing peers and the edge cache gives most of the saving (16–18%). Every conventional arm except `cdn_only` already has the same peers and caches. Under the pre-registered accounting this saving is credited to the infrastructure, not to IDAL.
- **C and D add 0.3–2.8%.** Local reuse and cooperative caching add little.
- **E's further 10–11% is not a counted saving.**
  - At this step the coordinator shapes household downlinks. That multiplies the worst-decile slowdown by about 28 (11.06 → 307.14), which fails the +10% fairness margin many times over.
  - The rest of E's saving comes from the rolling-horizon coordinator limiting the LP-MPC engine's own capacity purchases. In dev tuning, `lpmpc_ba` cost $73.07 and `idal_joint[rh]` with the same purchase setting $62.66–63.30, with or without shaping. That repairs an overspend no conventional arm has.
- **Even with every capability, the ladder costs more than `shared_fair`.** Step E is still 45% (dev) and 20% (final) dearer.
- **G is ruinous at metered mobile prices.** Mobile data is assumed at $2–10/GB, against $0.002–0.01/GB for CDN egress. It buys +1.3 pp reliability and about −20% p95 urgent time.

### 5.2 Shapley values (dev, 100 users, 3 workloads: game_release, household_mixed and patch_day, index 0)

| toggle | all five toggles | gateway (F) off |
|---|---|---|
| B: discovery (peers, edge) | −$86.53 | −$2.67 (−7.4% of A) |
| C: local reuse | −$43.11 | −$2.23 (−6.2%) |
| D: cooperative caching | −$60.36 | −$1.59 (−4.4%) |
| E: network-wide coordination | +$130.51 | −$4.55 (−12.6%) |
| F: gateway with mobile interfaces | +$1,441.91 | — |
| A cost → all toggles | $36.00 → $1,418.42 | $36.00 → $24.96 |

**Reading the table:**
- **The five-toggle values are dominated by mobile data cost.** E's value there is positive because, when the gateway is on, coordination sends more bytes over the phones. For example, the gateway alone sends 491 GB of mobile data, and gateway plus coordination 583 GB.
- **With the gateway off, coordination has the largest share** (−12.6% of A). But that includes downlink shaping, which fails the fairness margin. And on these three workloads `shared_fair` costs $13.77, against $24.96 for all four toggles together.
- **The order of adding them matters.** In the ladder, B (peers and edge) is the largest step. In the Shapley values, E is, because coordination saves the most when it is added before peers and caches.

### 5.3 Gateway modes 1–6 (G4; dev, 100 users; household_mixed, metered_mobile, congested_evening; 2 workloads each)

| mode | cost | vs direct | reliability | p95 urgent (s) | worst-decile slowdown |
|---|---|---|---|---|---|
| 1 direct | $23.19 | — | 95.66% | 14,503 | 6.54 |
| 2 forwarding | $23.19 | 0.0% | 95.66% | 14,505 | 6.58 |
| 3 proxy | $23.19 | 0.0% | 95.53% | 14,510 | 6.64 |
| 4 proxy plus cache | $23.16 | +0.1% [+0.0, +0.3] | 95.57% | 14,510 | 6.60 |
| 5 multi-source (phone interfaces) | $1,426.99 | −6,052% | 96.70% | 12,150 | 7.27 |
| 6 coordinated gateway | $1,972.11 | −8,402% | 96.34% | 11,591 | 199.00 |

- **Modes 2–4 change nothing.** Forwarding and proxying only add a hop. A household cache saves 0.1%, which fits workloads in which little content is requested twice in one household.
- **Modes 5–6 buy about +1 pp reliability and −16 to −20% p95 urgent time, at 60–85× the cost.**
- **The gateway could only pay where mobile data is free** (unlimited plans) **and the home line is the bottleneck.** Under the assumed prices, that case does not outweigh the metered households.

### 5.4 Caching policies (G5; dev, 100 users; patch_day, household_mixed, streaming_live, game_release)

| arm | LRU | LFU | GDSF | reliability | worst-decile slowdown |
|---|---|---|---|---|---|
| `cdn_cache` | $17.44 | $17.44 | $17.44 | 90.35% | 9.19 |
| `do_like` | $15.06 | $15.06 | $15.06 | 90.47% | 8.96 |
| `lpmpc_ba` | $29.64 | $29.64 | $29.64 | 94.80% | 12.19 |
| `coop_cost` (cooperative, GDSF) | | | $22.49 | 90.84% | 8.19 |
| IDAL with joint placement | | | $24.73 | 94.18% | 126.29 |
| IDAL without placement | | | $26.03 | 94.18% | 144.47 |

- **The replacement policy makes no difference at all.** The costs are identical to the cent, so the caches never evicted anything that was requested again. At these cache sizes and workloads, the choice between LRU, LFU and GDSF does not matter.
- **Joint placement saves 5% inside IDAL** ($24.73 against $26.03). That is too little to close a 64% gap to `do_like`.
- **Cooperative caching (`coop_cost`) costs 49% more than `do_like`.** This comes from its cost-aware CDN steering buying faster tiers, not from the caching itself. In the final breakdown at 1,000 users, `coop_cost` spends $1,012 on mid and premium CDN.

## 6. Bottleneck-aware capacity purchasing (brief item 1)

**Diagnosis (seed `test`).** About 75% of the original LP-MPC engine's mid- and premium-CDN spend went to flows whose rate was bound by a saturated ISP aggregation link. Buying a faster CDN adds no capacity on a shared bottleneck; it only takes share from other transfers.

**Two estimators** of the marginal capacity a purchase buys (`research/netsim/engine.py`):
- **Perfect** (diagnostic, not deployable): a counterfactual rate allocation. A purchase counts only if it raises the total rate.
- **Deployable:** a held-back test against per-CDN telemetry throughput, capped by line rate. It probes every 60 s, with `ba_alpha` 0.4 and `ba_theta` 0.25.

**Results.** `v6dev`, 100 users, the same 14 workloads for every arm. This is a post-fix rerun: the earlier diagnostics in `research_results_v6/ba/` are invalid because of the peer-pump bug. Perfect-estimator runs: `research_results_v6/dev/ba_perfect100.jsonl`.

| arm | cost | vs original LP-MPC (95% CI) | reliability | p95 urgent (s) | vs `shared_fair` (95% CI) | failed margins vs `shared_fair` |
|---|---|---|---|---|---|---|
| original LP-MPC (`lpmpc_indep`, all CDNs) | $108.97 | — | 94.30% | 6,887 | +142.7% [+58.3, +228.0] | reliability, p95 urgent, startup, slowdown |
| bottleneck-aware, deployable (`lpmpc_ba`) | $73.07 | **−32.9% [−49.1, −5.5]** | 94.60% | 6,910 | +62.7% [+36.0, +90.4] | reliability, p95 urgent, startup, rebuffer, QoE, slowdown |
| bottleneck-aware, perfect (`lpmpc_ba_perfect`) | $64.93 | **−40.4% [−57.4, −18.2]** | 95.08% | 6,622 | +44.6% [+16.4, +84.8] | p95 urgent, startup, slowdown |
| cheapest adequate (`lpmpc_indep`, cheapest CDN) | $42.98 | −60.6% | 93.46% | 7,072 | −4.3% [−9.2, −2.0] | reliability, p95 urgent, startup, bitrate, slowdown |
| `shared_fair` | $44.90 | −58.8% | 94.25% | 6,489 | — | — |

**Findings:**
1. **The repair works.** Bottleneck-aware purchasing cuts the original engine's cost by a third (deployable) to 40% (perfect), and reliability rises slightly (+0.3 to +0.8 pp).
2. **The deployable estimator leaves about 11% on the table.** Perfect is 11.1% cheaper than deployable (CI 1.1–19.3%) and service-equivalent to it.
3. **Purchasing is still not worth it against conventional delivery.** Even the perfect estimator costs 45% more than `shared_fair` and buys only +0.8 pp reliability. `shared_fair` matches the original engine's reliability (94.25% against 94.30%) at 41% of its cost.
4. **The cheapest-adequate rule is the only LP-MPC setting cheaper than `shared_fair`.** It fails reliability by −0.8 pp.

Capacity purchasing is the largest single cost driver in the final IDAL configuration: $276 of $952.

## 7. The seven questions of the brief

### 1. What does IDAL do that existing systems do not?

The audit (`COMPETITIVE_CAPABILITIES.md`) found five candidate gaps. Each was tested against the strongest conventional arm with equal access to infrastructure.

| gap | what was tested | result |
|---|---|---|
| G1 cross-publisher reuse | dedup and coordination on mixed workloads (household_mixed, ladder step E) | **No value shown.** In household_mixed, the only equivalent family, IDAL costs 24.1% more. Dedup saving is within noise after the peer-pump fix (+0.3% external bytes in its unit test world). |
| G2 deadline- and price-aware scheduling | household shaping (round-1 grid); pricing sensitivity with time-of-day and 95th-percentile billing | **Negative as tested.** Shaping saves money only by postponing background transfers: worst-decile slowdown +440% to +2,600% on dev, about 28× in the ladder. Under time-of-day and 95th-percentile prices IDAL still loses (−23.9%, −31.2%). **Untested in its favourable form:** no arm re-optimises for those price structures. |
| G3 explicit shared-bottleneck allocation | rolling-horizon LP coordinator (`rh`), with and without link caps; oracle static vs joint sharing | **No value against conventional fair sharing.** `shared_fair` is within 0–6% of the clairvoyant optimum in most oracle families. The coordinator's measurable effect is to limit the LP-MPC engine's own capacity purchases. The selected configuration switches its link caps off. |
| G4 gateways with independent interfaces | gateway modes 1–6; ladder step G | **Negative at metered prices.** +1 pp reliability and −16 to −20% p95 urgent time, at 60–85× the cost. Forwarding, proxy and household cache change cost by ≤ 0.1%. |
| G5 joint caching and acquisition | LRU, LFU and GDSF, cooperative caching, joint placement | **No value.** Replacement policies are identical. Joint placement saves 5% inside IDAL but stays 64% above `do_like`. In the final, IDAL's placement fills (+$40) roughly cancel its CDN byte reduction. |

So IDAL can do things the surveyed systems cannot: coordinate across publishers, plan to deadlines across users, and acquire through a phone. None of them saved money at equivalent service in these experiments.

### 2. Which advantages are experimentally demonstrated?

**None as cost savings.** The primary contrast is negative and not service-equivalent. No secondary contrast shows an equivalent saving against any conventional arm except `coop_cost`, and that comparison is not service-equivalent either.

Demonstrated, but not counted as advantages:
- **Reliability and fairness:** IDAL meets more deadlines (+2.3 pp) and has a 30% lower worst-decile slowdown, at +23.8% cost.
- **Bottleneck-aware purchasing works as an engine repair.** It cuts LP-MPC's cost by 33% (deployable) to 40% (perfect estimator) at the same or better reliability (§6). That repairs IDAL's own engine; it is not an edge over conventional systems.
- **Fewer CDN bytes:** IDAL takes 9.4% fewer CDN bytes than `shared_fair`. Its purchases and fills cost more than that saves.

### 3. Which remain hypothetical?

- **Time-varying prices:** savings under time-of-day or 95th-percentile prices, if the scheduler optimised for them. This was not tested, because arms were only re-billed.
- **Cross-publisher reuse at much higher rates of repeated content** than these workloads have.
- **Unmetered phones:** gateway acquisition where mobile data is free and the home line is the bottleneck.
- **Scale:** any headroom at 1,000+ users that the 10-user oracle could not see.
- **Site families:** office_site and model_sites, whose oracle instances were unsolved.
- **ML forecasting:** not built (deviation 12).

None of these is backed by a final-split result.

### 4. Which components are responsible for improvement?

Inside IDAL's own ladder, which starts from a capacity-buying LP-MPC engine:
- **Peers and edge visibility (B):** 16–18%. This is infrastructure, which conventional arms already have.
- **Coordination (E):** 10–11%, but only by shaping, which fails the fairness margin, and by restraining the engine's own capacity purchases.
- **Local reuse and cooperative caching (C, D):** 0.3–2.8%.
- **Gateway with mobile interfaces (F/G):** multiplies the cost of step E by 26 (final) to 55 (dev).

Against conventional systems nothing improves cost. The full ladder is still 20–45% dearer than `shared_fair`.

### 5. Does ML contribute?

**Not tested.** No demand forecaster was built in v6, so the pre-registered rule never admitted one. The primary configuration has no ML. This answer is "unknown", not "no". The oracle suggests that even perfect foresight is worth only 0–14% on these workloads, which bounds what any forecaster could add.

### 6. Can competitors reproduce the benefits?

**Yes, for the benefits that exist:**
- The cheapest conventional systems (`lpmpc_indep` with the cheapest CDN only, `ecdn_like`, `do_like`, `shared_fair`) are within ±5% of each other, below IDAL's cost.
- IDAL's reliability gain comes from buying faster CDN tiers. Any multi-CDN client can do that, as `coop_cost` shows at a higher price.
- Moving to zero-egress storage or a budget CDN removes one to two orders of magnitude more cost than any scheduler. No IDAL component is needed for that.

### 7. Does it justify commercial development?

**No, not on this evidence.**
- The pre-registered primary result is a loss of 23.8% (CI 16.7–33.8%) at non-equivalent service.
- No milestone is reached.
- The oracle bounds the remaining headroom at 0–14% on small instances.
- Simple pricing alternatives dominate.

This agrees with the Phase 6 desk study. Further work would only be justified by a scenario outside this study in which one of the hypotheses in question 3 holds and can be measured. The most concrete one is time-varying prices with an optimising scheduler.

## 8. Deviations from the pre-registration and the plan

All of them are logged in `research/PREREGISTRATION_V6.md` §8, with dates, before the result they could affect. The exceptions are items 12, 13 and 15, which are reported here.

1. **Calibration gate (post hoc, user decision).** The 256 MiB gate replaced the failed 2–32 MiB gate. LP-MPC cost error is −3.3% against the 3% limit. This leads to:
   - the ~4% bias label;
   - no claims for transfers under 64 MiB.
2. **Tuning at 100 users,** confirmed at 1,000 users on dev index 0 only.
3. **model_sites:** not tuned, and run at 100 users only on dev and final, because of compute (about 10 CPU min per 100-user job). It is therefore not in the pooled primary contrast: 21 workloads, not 24.
4. **Tuning rule** when no setting is CI-equivalent: cheapest point-equivalent setting, else fewest point failures. Decided on partial dev data and applied identically to every arm.
5. **Round-2 IDAL grid (post hoc, favours IDAL):** 8 settings with `shape=False`, added after every shaping setting failed the fairness margin. Conventional arms got no second round. The selected IDAL configuration comes from this round.
6. **Final at 3 workloads per family** (listed reduction 4).
7. **Reference arms by re-pricing** `cdn_only` bytes, not separate simulations.
8. **Oracle:**
   - 2 s slots instead of 10 s;
   - fractional deadline slot;
   - pull-through edge source;
   - unfinished bytes charged at the budget price;
   - a first version (`oracle_v1_invalid_bound.jsonl`) and a horizon-capped version (`oracle_capped_horizon_BUG.jsonl`) were discarded as invalid bounds.
9. **Simulator bug fixed before any valid dev result:** peers could create content by passing pieces back and forth. The first dev run was discarded (`dev100_PEER_PUMP_BUG.jsonl`). All earlier diagnostic results for arms with peers or LAN reuse are invalid. That covers the interim `MULTI_USER_REPORT.md`, `research_results_v6/{smoke,ba,pricing}`.
10. **Shapley values on dev only,** on one workload in each of three families. The ablation ladder ran on dev (7 families × 2) and final (7 families × 3).
11. **The ladder and the oracle use round-1 configurations,** frozen before dev selection: ladder base `lpmpc_ba`, IDAL step with shaping on. They measure the components, not the selected configuration.
12. **No ML forecaster was built.** The pre-registered rule adds one only if it beats non-ML forecasts on dev, and none was tested. Question 5 is therefore unanswered, not answered "no".
13. **Edge billing `'all'`** is reported as an analytic bound, not re-simulated for every arm as the change log said.
14. **Holm correction** was applied across the baseline contrasts only. User-count and pricing contrasts are reported without p-values. Every one of them is negative, so no adjustment could change a conclusion.
15. **Not run:** `v6scale` (10,000 users, timing only), for compute. Integrity was not exercised: no run injected corrupted pieces, so every arm's integrity counters are empty.
16. **Added after `v6final`, reporting only, no effect on the primary contrast:**
    - the perfect-estimator rerun on dev (§6), because the earlier comparison was invalidated by the peer bug;
    - Shapley values with the gateway off (§5.2), from the same runs;
    - the cost-breakdown, edge-billing-bound and per-family-best tables in `final_report.py`.

    The studies' worker count was raised from 2 to 8 once final finished. Jobs are deterministic, so no result changes.

## 9. Simulator limitations

- **Flow-level model.**
  - Rates follow weighted max-min fair sharing per 1 s slot. There are no packet-level effects, TCP dynamics or loss.
  - Against the chunk-level simulator, LP-MPC cost error is −3.3% and median time error 3.9% on 256 MiB transfers. Smaller transfers are worse calibrated.
- **Distinct-content cap.** Peer, LAN and gateway supply is capped at group level by the content that entered the group. This is an approximation of piece-level availability, and it was added after the peer-pump bug.
- **Prices are assumptions.**
  - Edge serve is assumed at $0.001–0.006/GB (amortised hardware). CDN tiers and mobile data use list prices.
  - No arm re-optimises for the alternative pricing structures. Only the bill changes, which understates G2 (time-varying prices).
- **Workloads are synthetic,** with a 2 h arrival window, and there are only 3 final workloads per family. Per-family CIs are therefore wide: p95 urgent intervals span ±20–50%.
- **Real traces.** Mobile throughput traces come from the iteration-4 final pool, which the researcher had seen.
- **Streaming model.** A simple segment model; its startup and QoE numbers are indicative.
- **Oracle.** It covers small instances only, leaves out streams and allows unbounded pull-through storage. Site families are unsolved.

## Reproduce

```
python -m unittest research.netsim.test_netsim
bash research_results_v6/final/run_final.sh
bash research_results_v6/studies/run_studies.sh
python -m research.netsim.oracle_run research_results_v6/oracle/oracle.jsonl 2
PYTHONIOENCODING=utf-8 python -m research.netsim.final_report research_results_v6/dev/selected.json research_results_v6/final/final1000.jsonl research_results_v6/final/final100.jsonl research_results_v6/final/final10.jsonl
python -m research.netsim.ref_arms research_results_v6/dev/selected.json research_results_v6/final/final1000.jsonl research_results_v6/final/final100.jsonl research_results_v6/final/final10.jsonl
python -m research.netsim.oracle_report research_results_v6/oracle/oracle.jsonl
python -m research.netsim.studies_report research_results_v6/studies
python -m research.netsim.devrun research_results_v6/dev/ba_perfect100.jsonl v6dev household_mixed,game_release,patch_day,streaming_live,congested_evening,metered_mobile,office_site 0,1 100 2 "lpmpc_ba_perfect{safety=1.0,ba_theta=0.25}" 8
```
