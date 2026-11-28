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
