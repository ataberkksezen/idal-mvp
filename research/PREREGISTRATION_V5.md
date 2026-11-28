# IDAL iteration 5 (source-agnostic acquisition architecture): pre-registration

The selection rule below was written before the v5 dev results were inspected. The rest was frozen after the dev run and before any `v5final` workload was generated.

## Primary IDAL configuration: selection rule, fixed before the dev results

The candidates are `idal` (LP-MPC over all three CDNs, the edge cache and peers) and `idal_lean` (LP-MPC over the cheapest CDN, the edge cache and peers). Both use cache-aware edge prices and connection reuse.

- **Rule:** on dev, the primary is the candidate with the lower cost per delivered GB among those that are service-equivalent to `hybrid_aware`, meaning all four non-inferiority margins are met.
- **Fallback:** if neither candidate qualifies, the one with the lower dev rebuffer ratio.
- **Component ladder:** built on `idal_lean` whichever is primary, because the lean architecture is the economically relevant one. `idal` is reported alongside.

## Non-inferiority margins (service quality)

The reference is the comparator in each row.

| quantity | margin | met when |
|---|---|---|
| mean startup delay | +0.25 s | the upper 95% CI bound of the difference is ≤ +0.25 s |
| rebuffer ratio (stalled seconds / played seconds) | +0.10 percentage points | the upper CI bound is ≤ +0.10 pp |
| mean delivered bitrate | −2% | the lower CI bound of the relative difference is ≥ −2% |
| mean QoE per session (per-segment linear QoE, Mbit/s units) | −0.5 | the lower CI bound is ≥ −0.5 |

A method is **service-equivalent** to its reference when all four margins are met. Matched-content claims use the fixed-rendition runs, where every method delivers the same rung.

**Statistics:**
- Each statistic is a ratio of sums over viewer sessions.
- 95% CIs come from a cluster bootstrap over workloads (2,000 resamples, seed 20261128), because sessions in one workload share caches, peers and network traces.
- Mobile access links in a workload draw from the same pool of real trace files, which is a further source of dependence. Workload-level resampling treats each workload as one cluster.

## Data

- **Fresh seed strings:** `v5dev` (development, 16 workloads) and `v5final` (32 workloads, run once).
- **Workloads:** each is one region over 90 minutes. Workload *i* uses scenario `SCEN[i mod 8]`, so final has 4 workloads per scenario:
  - broadband, mixed, mobile, low_bandwidth, severe_congestion
  - sparse_peers, popular_event, live_event
- **Mobile access links** use real 4G/5G throughput series from the real-trace file pool of the split. Caveat: the final pool is the same 10 files used as the final pool in iteration 4. They are new to v5 training (there is none), but were seen by the researcher.
- **Prices** are public list prices retrieved 2026-11-28 (`population.PRICE_SOURCES`):
  - CDN: 4 volume tiers (CloudFront and bunny.net)
  - origin egress: 0, $0.02 or $0.09/GB
  - edge serve cost: $0.001–0.006/GB (assumption)
  - P2P fee: $0.09–0.41/TB
  - storage: $0.015/GB-month

## Methods (36, `research/stream5_experiment.methods()`)

- **Conventional:**
  - `cdn_single` (cheapest CDN)
  - `multicdn_perf`, `multicdn_cost`
  - `hybrid_aware`
  - `p2p_hybrid` (peers + one CDN, P2P-SDK style)
  - `p2p_edge_hybrid`
  - `edge_first` (operator cache tier), with LRU, LFU and GDSF variants
  - `cheap_deadline`
- **IDAL:** `idal` and `idal_lean` (LP-MPC core, connection reuse, cache-aware edge price).
- **Availability against scheduling:** `hybrid_cdn_only`, `lp_cdn_only`.
- **Components on `idal_lean`:**
  - without edge; without peers
  - naive edge price; random peer selection
  - LFU, GDSF; prefetch
  - adaptive chunk size; erasure coding (k of 1.25k, selective redundancy 1)
  - second interface (cellular)
  - receiver-aware planning (already known to fail on dev; reported as such)
- **Matched content** (fixed rung 2): `cdn_single`, `edge_first`, `p2p_hybrid`, `hybrid_aware`, `idal_lean`.
- **ABR robustness:** throughput, BOLA and RobustMPC, each with `cdn_single` and `idal_lean`. The default ABR everywhere else is BBA-0.
- **Same transfer layer for every method:** conservative timeouts, duplicates only to rescue late peer transfers, deadline-feasible dispatch. All of it was decided on dev after it fixed stalls for every method.

## Primary analyses (`research/stream5_analysis.py`, final split)

1. The primary IDAL against `hybrid_aware`: savings with CI, CDN-traffic reduction, and the four non-inferiority margins. This answers success criterion 1 (about 30% against hybrid at equivalent service).
2. The primary IDAL against each strong conventional method, with the same statistics. Success criterion 2.
3. Matched-content (fixed-rendition) comparisons.
4. Component increments on `idal_lean`. Success criterion 4.
5. Availability against scheduling.
6. ABR robustness.
7. Subgroups: by scenario, CDN volume tier and origin egress price, against the cheapest conventional method in each subgroup. This shows where IDAL does not save money.
8. Economics: savings per delivered GB (USD, CI) and the annual volume needed to recover $50k, $250k or $1M per year of integration and operating cost. Success criteria 3 and 5.
9. Overhead: decision ms per segment, CDN share, signalling.

**Success criterion 5 (commercial differentiation)** is judged "differentiated" only if the primary IDAL is service-equivalent to, and significantly cheaper than (savings CI lower bound > 0), *every* strong conventional method (`cdn_single`, `edge_first`, `p2p_hybrid`) overall. Otherwise the judgement is "reproduces or trails established techniques", stated per subgroup.

**The proof of concept** (`poc/`, loopback with emulated networks; already run during development) is reported descriptively. It is not used for any success criterion.

## Pipeline

`research/stream5_pipeline.py` runs dev, then applies the primary-selection rule above mechanically, then appends the dev summary and frozen code hashes to this file, then runs `v5final` once and writes the reports. Every job is checkpointed, so an interruption resumes and does not restart.
