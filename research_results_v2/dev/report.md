# IDAL v2 study — dev split

Selections made on train. Baseline: `hybrid_aware`. Costs normalised (CDN-only with no waste = 1.0). 95% CIs: Wilson for rates, paired bootstrap (2000 resamples) otherwise.

## All traces (760 traces)

**Maximum feasible deadline reliability**

| quantity | rate | 95% CI |
|---|---|---|
| upper bound (fluid LP feasible) | 81.1% | 78.1%–83.7% |
| lower bound (feasible schedule known) | 76.1% | 72.9%–79.0% |
| exact, exact-class subset (211 traces) | 77.7% | 71.6%–82.8% |
| baseline `hybrid_aware` | 67.6% | 64.2%–70.9% |

**Cost-savings ceiling at the baseline's reliability** (baseline success 67.6%, mean cost 0.663; the oracle meets exactly the traces the baseline meets)

| bound | savings vs baseline | 95% CI |
|---|---|---|
| LP lower bound (no schedule can save more) | 61.8% | 59.8%–63.8% |
| best known clairvoyant schedule (certainly achievable with perfect foresight) | 50.1% | 48.1%–52.1% |
| hindsight portfolio of deployable configs (diagnostic) | 44.3% | 42.3%–46.4% |

| cost reduction | with perfect foresight |
|---|---|
| 10% | certainly achievable |
| 20% | certainly achievable |
| 30% | certainly achievable |
| 40% | certainly achievable |
| 50% | possible, not established |

**Completion time vs baseline** (median per-trace reduction)

| schedule | median time reduction | share of traces >= 30% faster |
|---|---|---|
| oracle lower bound (no schedule is faster) | 29.3% | 48.7% |
| fastest known schedule | 11.0% | 21.3% |
| fastest deployable config `chance[q=0.999,s=1.6,probe]` | 0.0% | 1.7% |

**Equivalent-reliability comparisons** (configs chosen on train; equivalent = success-difference CI lower bound >= -2 pp)

| target | family | config | success | success on feasible traces | Δ success vs baseline [CI] | McNemar p | savings vs baseline [CI] | savings vs strongest conventional [CI] | equivalent | 30% target |
|---|---|---|---|---|---|---|---|---|---|---|
| -0 pp | _best_deployable | `lp_mpc[s=1.3,d=1.0,probe]` | 69.1% | 90.8% | +1.4 [+0.4, +2.6] | 0.019 | 11.1% [9.8%, 12.5%] | 2.5% [1.9%, 3.1%] | yes | no |
| -0 pp | cheap_deadline | `cheap_deadline[s=1.3,d=0.1,probe]` | 68.7% | 90.3% | +1.1 [+0.0, +2.1] | 0.077 | 8.8% [7.6%, 10.1%] | 0.0% [0.0%, 0.0%] | yes | no |
| -0 pp | hybrid_aware | `hybrid_aware[conn1]` | 66.4% | 87.4% | -1.2 [-2.8, +0.3] | 0.18 | 1.4% [0.6%, 2.1%] | -8.1% [-9.8%, -6.7%] | no | no |
| -0 pp | lp_mpc | `lp_mpc[s=1.3,d=1.0,probe]` | 69.1% | 90.8% | +1.4 [+0.4, +2.6] | 0.019 | 11.1% [9.8%, 12.5%] | 2.5% [1.9%, 3.1%] | yes | no |
| -0 pp | lp_mpc_nowcast (diagnostic) | `lp_mpc_nowcast[s=1.6,d=1.0]` | 69.5% | 91.3% | +1.8 [+0.4, +3.4] | 0.034 | 12.8% [11.2%, 14.4%] | 4.3% [3.3%, 5.4%] | yes | no |
| -0 pp | robust_mpc | `robust_mpc[z=0.5,s=1.0]` | 69.7% | 91.7% | +2.1 [+0.9, +3.4] | 0.0015 | 8.5% [7.1%, 9.9%] | -0.4% [-1.4%, 0.6%] | yes | no |
| -2 pp | _best_deployable | `lp_mpc[s=1.3,d=1.0]` | 66.6% | 87.5% | -1.1 [-2.4, +0.3] | 0.18 | 13.2% [11.7%, 14.7%] | 1.3% [0.4%, 2.1%] | no | no |
| -2 pp | chance | `chance[q=0.99,s=1.3,probe]` | 68.7% | 90.3% | +1.1 [+0.3, +2.0] | 0.039 | 11.4% [9.9%, 12.9%] | -0.8% [-1.9%, 0.3%] | yes | no |
| -2 pp | cheap_deadline | `cheap_deadline[s=1.3,d=0.3]` | 65.9% | 86.7% | -1.7 [-2.9, -0.7] | 0.0044 | 12.0% [10.7%, 13.4%] | 0.0% [0.0%, 0.0%] | no | no |
| -2 pp | hybrid_aware | `hybrid_aware[conn1]` | 66.4% | 87.4% | -1.2 [-2.8, +0.3] | 0.18 | 1.4% [0.6%, 2.1%] | -12.1% [-14.2%, -10.1%] | no | no |
| -2 pp | idal | `idal[s=1.3,d=0.3]` | 66.4% | 87.4% | -1.2 [-2.4, +0.0] | 0.078 | 12.0% [10.4%, 13.5%] | -0.1% [-0.7%, 0.5%] | no | no |
| -2 pp | lp_mpc | `lp_mpc[s=1.3,d=1.0]` | 66.6% | 87.5% | -1.1 [-2.4, +0.3] | 0.18 | 13.2% [11.7%, 14.7%] | 1.3% [0.4%, 2.1%] | no | no |
| -2 pp | lp_mpc_nowcast (diagnostic) | `lp_mpc_nowcast[s=1.3,d=1.0]` | 68.6% | 90.1% | +0.9 [-0.7, +2.5] | 0.34 | 14.4% [12.9%, 16.1%] | 2.7% [1.8%, 3.7%] | yes | no |
| -2 pp | mpc_holt | `mpc_holt[s=1.3]` | 65.7% | 86.3% | -2.0 [-3.6, -0.5] | 0.017 | 11.8% [10.3%, 13.3%] | -0.3% [-1.2%, 0.6%] | no | no |
| -2 pp | robust_mpc | `robust_mpc[z=0.5,s=1.0]` | 69.7% | 91.7% | +2.1 [+0.9, +3.4] | 0.0015 | 8.5% [7.1%, 9.9%] | -4.0% [-5.1%, -3.0%] | yes | no |
| -5 pp | _best_deployable | `lp_mpc[s=1.3,d=1.0,conn1]` | 65.3% | 85.8% | -2.4 [-4.2, -0.7] | 0.015 | 15.9% [14.2%, 17.6%] | 2.2% [1.1%, 3.3%] | no | no |
| -5 pp | chance | `chance[q=0.99]` | 65.1% | 85.6% | -2.5 [-3.8, -1.2] | 0.00055 | 14.4% [12.7%, 16.1%] | 0.5% [-0.7%, 1.7%] | no | no |
| -5 pp | cheap_deadline | `cheap_deadline[s=1.0,d=0.3]` | 63.7% | 83.7% | -3.9 [-5.5, -2.5] | 6.9e-08 | 14.0% [12.5%, 15.4%] | 0.0% [0.0%, 0.0%] | no | no |
| -5 pp | hybrid_aware | `hybrid_aware[conn1]` | 66.4% | 87.4% | -1.2 [-2.8, +0.3] | 0.18 | 1.4% [0.6%, 2.1%] | -14.6% [-16.8%, -12.5%] | no | no |
| -5 pp | idal | `idal[s=1.0,d=0.3]` | 63.8% | 83.9% | -3.8 [-5.5, -2.4] | 4.9e-06 | 13.8% [12.2%, 15.5%] | -0.2% [-0.9%, 0.5%] | no | no |
| -5 pp | lp_mpc | `lp_mpc[s=1.3,d=1.0,conn1]` | 65.3% | 85.8% | -2.4 [-4.2, -0.7] | 0.015 | 15.9% [14.2%, 17.6%] | 2.2% [1.1%, 3.3%] | no | no |
| -5 pp | lp_mpc_nowcast (diagnostic) | `lp_mpc_nowcast[s=1.0,d=1.0]` | 64.5% | 84.8% | -3.2 [-5.3, -1.2] | 0.0037 | 16.1% [14.5%, 17.7%] | 2.5% [1.5%, 3.4%] | no | no |
| -5 pp | mpc_holt | `mpc_holt[s=1.0]` | 63.6% | 83.6% | -4.1 [-5.9, -2.4] | 1.5e-05 | 13.5% [12.0%, 15.2%] | -0.5% [-1.4%, 0.4%] | no | no |
| -5 pp | robust_mpc | `robust_mpc[z=0.5,s=1.0]` | 69.7% | 91.7% | +2.1 [+0.9, +3.4] | 0.0015 | 8.5% [7.1%, 9.9%] | -6.4% [-7.5%, -5.3%] | yes | no |

**Gap to the optimum** (on each config's own success set)

| config | mean cost | optimum (LB – best known) | share of baseline→LB opportunity captured |
|---|---|---|---|
| `lp_mpc[s=1.3,d=1.0,probe]` | 0.590 | 0.255 – 0.334 | 18.0% |
| `robust_mpc[z=0.5,s=1.0]` | 0.607 | 0.260 – 0.339 | 13.7% |
| `cheap_deadline[s=1.3,d=0.1,probe]` | 0.605 | 0.255 – 0.333 | 14.3% |

## Per scenario family

Baseline `hybrid_aware` vs the train-selected best deployable config `lp_mpc[s=1.3,d=1.0,probe]`, and the oracle headroom on traces the baseline meets. Opportunity class: high if mean best-known headroom >= 40%, moderate 20–40%, low < 20%.

| family | traces | baseline success | best-deployable success | best-deployable savings | known-feasible | headroom (best known – LB) | opportunity |
|---|---|---|---|---|---|---|---|
| cdn_optimal | 40 | 65.0% | 67.5% | 1.8% | 72.5% | 22.5% – 28.6% | moderate |
| cdn_sudden_congestion | 40 | 65.0% | 67.5% | 14.6% | 80.0% | 60.2% – 63.4% | high |
| cheap_reliable | 40 | 77.5% | 80.0% | 24.6% | 87.5% | 59.5% – 64.8% | high |
| cheap_sudden_congestion | 40 | 62.5% | 65.0% | 16.0% | 75.0% | 52.8% – 58.6% | high |
| cheap_unreliable | 40 | 77.5% | 80.0% | 4.7% | 80.0% | 36.4% – 54.4% | moderate |
| correlated_congestion | 40 | 65.0% | 65.0% | 11.9% | 72.5% | 46.8% – 56.3% | high |
| expensive_reliable | 40 | 77.5% | 77.5% | 13.1% | 85.0% | 52.0% – 60.0% | high |
| high_latency | 40 | 87.5% | 85.0% | 24.7% | 90.0% | 67.1% – 73.6% | high |
| impossible_deadline | 40 | 0.0% | 0.0% | 1.6% | 0.0% | — – — | — |
| independent_congestion | 40 | 60.0% | 72.5% | 11.8% | 82.5% | 55.9% – 61.4% | high |
| limited_upload | 40 | 80.0% | 77.5% | 16.9% | 85.0% | 47.1% – 49.7% | high |
| mixed | 40 | 47.5% | 47.5% | 4.4% | 65.0% | 39.9% – 55.0% | moderate |
| packet_loss | 40 | 65.0% | 65.0% | 4.6% | 77.5% | 53.6% – 67.8% | high |
| partial_availability | 40 | 77.5% | 77.5% | 4.5% | 77.5% | 21.7% – 24.1% | moderate |
| peer_disconnections | 40 | 77.5% | 80.0% | 14.1% | 85.0% | 47.8% – 55.6% | high |
| receiver_bottleneck | 40 | 67.5% | 67.5% | 16.4% | 72.5% | 66.9% – 71.1% | high |
| stable | 40 | 82.5% | 85.0% | 21.5% | 90.0% | 58.3% – 63.8% | high |
| unavailable_cache | 40 | 75.0% | 80.0% | 10.7% | 85.0% | 45.3% – 52.1% | high |
| unpredictable_failures | 40 | 75.0% | 72.5% | 8.7% | 82.5% | 46.8% – 57.1% | high |

## Overhead, wasted traffic and connection reuse

| config | decision time per download (mean / p95 ms) | per decision (µs) | wasted traffic (% of file) | cold connections per download |
|---|---|---|---|---|
| `hybrid_aware` | 0.84 / 2.25 | 14 | 8.0% | 9.4 |
| `lp_mpc[s=1.3,d=1.0,probe]` | 6.09 / 21.93 | 90 | 7.4% | 9.5 |
| `robust_mpc[z=0.5,s=1.0]` | 6.35 / 22.62 | 99 | 8.6% | 9.6 |

| ablation: keep-alive reuse disabled | Δ success | Δ mean cost |
|---|---|---|
| `cheap_deadline[s=1.6,d=0.1]` | -15.1 pp | -0.011 |
| `hybrid_aware` | -14.5 pp | -0.030 |
| `idal[s=1.6,d=0.1]` | -15.0 pp | -0.011 |
| `lp_mpc[s=1.3,d=1.0]` | -15.0 pp | -0.006 |

![frontier](frontier.svg)

