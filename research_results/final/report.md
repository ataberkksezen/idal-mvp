# IDAL oracle study — final split (1000 traces)

Selections were made on `train`. Reference = pre-registered baseline `hybrid_aware` (Hybrid with the deadline-aware transfer features; the strongest Hybrid variant).
Costs are normalised (CDN-only, no waste = 1.0). Confidence intervals: 95%, Wilson for rates, paired bootstrap (2000 resamples) otherwise.

## Maximum feasible deadline reliability

| quantity | rate | 95% CI |
|---|---|---|
| upper bound: fluid LP feasible | 74.7% | 71.9%–77.3% |
| lower bound: a feasible schedule is known | 69.3% | 66.4%–72.1% |
| exact (exact-class subset, 206 traces) | 75.2% | 68.9%–80.6% |
| reference `hybrid_aware` | 64.5% | 61.5%–67.4% |
| best deployable config on this split (in-sample) `lp_mpc[s=1.15,d=0.3]` | 64.8% | |

## Theoretical maximum cost savings at the reference reliability

Reference `hybrid_aware`: success 64.5%, mean cost 0.650. The true optimum lies between the LP lower bound and the best known feasible schedule.

| oracle comparison | oracle mean cost | savings vs reference | 95% CI |
|---|---|---|---|
| same traces as reference succeeds on — LP lower bound (max possible savings) | 0.278 | 57.2% | 55.6%–58.8% |
| same traces — best known feasible (savings certainly achievable with clairvoyance) | 0.340 | 47.7% | 46.3%–49.2% |
| frontier at equal success rate — LP lower bound | 0.262 | 59.7% | |
| frontier at equal success rate — best known | 0.332 | 49.0% | |
| same traces — hindsight portfolio: cheapest deployable config per trace (diagnostic) | 0.371 | 43.0% | 41.4%–44.5% |

The portfolio row needs no knowledge of the network, only of which existing config will turn out cheapest on each trace. It bounds what a perfect per-trace config selector (for example a learned one) could add on top of today's algorithms.

Exact-class subset (206 traces: one connection per source, bottleneck never binding): the optimum is known exactly. On the traces the reference succeeds on, exact optimum mean cost 0.374 vs reference 0.623.

## Every deployable configuration on this split

| config | success | 95% CI | mean cost | savings vs reference |
|---|---|---|---|---|
| `lp_mpc_nowcast[s=1.6,d=0.3]` (diagnostic) | 66.4% | 63.4%–69.3% | 0.633 | 2.7% |
| `lp_mpc_nowcast[s=1.15,d=0.3]` (diagnostic) | 66.3% | 63.3%–69.2% | 0.615 | 5.5% |
| `lp_mpc_nowcast[s=1.3,d=0.3]` (diagnostic) | 66.3% | 63.3%–69.2% | 0.622 | 4.4% |
| `lp_mpc_nowcast[s=2.2,d=0.3]` (diagnostic) | 66.3% | 63.3%–69.2% | 0.643 | 1.2% |
| `lp_mpc_nowcast[s=2.2,d=0.1]` (diagnostic) | 66.3% | 63.3%–69.2% | 0.655 | -0.7% |
| `lp_mpc_nowcast[s=3.0,d=1.0]` (diagnostic) | 66.2% | 63.2%–69.1% | 0.599 | 7.9% |
| `lp_mpc_nowcast[s=1.3,d=0.1]` (diagnostic) | 66.2% | 63.2%–69.1% | 0.652 | -0.2% |
| `lp_mpc_nowcast[s=1.6,d=0.1]` (diagnostic) | 66.2% | 63.2%–69.1% | 0.654 | -0.6% |
| `lp_mpc_nowcast[s=2.2,d=1.0]` (diagnostic) | 66.1% | 63.1%–69.0% | 0.580 | 10.9% |
| `lp_mpc_nowcast[s=3.0,d=0.3]` (diagnostic) | 66.1% | 63.1%–69.0% | 0.647 | 0.5% |
| `lp_mpc_nowcast[s=3.0,d=0.1]` (diagnostic) | 66.1% | 63.1%–69.0% | 0.655 | -0.7% |
| `lp_mpc_nowcast[s=1.0,d=0.3]` (diagnostic) | 66.0% | 63.0%–68.9% | 0.605 | 7.0% |
| `lp_mpc_nowcast[s=1.15,d=0.1]` (diagnostic) | 66.0% | 63.0%–68.9% | 0.650 | 0.1% |
| `lp_mpc_nowcast[s=1.0,d=0.1]` (diagnostic) | 65.7% | 62.7%–68.6% | 0.648 | 0.4% |
| `lp_mpc[s=1.15,d=0.3]` | 64.8% | 61.8%–67.7% | 0.625 | 3.9% |
| `lp_mpc[s=1.3,d=0.3]` | 64.8% | 61.8%–67.7% | 0.631 | 3.0% |
| `lp_mpc[s=1.0,d=0.3]` | 64.5% | 61.5%–67.4% | 0.616 | 5.3% |
| `lp_mpc[s=1.6,d=0.3]` | 64.5% | 61.5%–67.4% | 0.637 | 2.1% |
| `hybrid_aware` | 64.5% | 61.5%–67.4% | 0.650 | 0.0% |
| `lp_mpc[s=1.3,d=0.1]` | 64.5% | 61.5%–67.4% | 0.652 | -0.2% |
| `lp_mpc[s=1.15,d=0.1]` | 64.4% | 61.4%–67.3% | 0.651 | -0.1% |
| `lp_mpc[s=1.0,d=0.1]` | 64.3% | 61.3%–67.2% | 0.649 | 0.2% |
| `idal[s=1.3,d=0.3]` | 64.2% | 61.2%–67.1% | 0.564 | 13.3% |
| `idal[s=1.3,d=0.1]` | 64.2% | 61.2%–67.1% | 0.572 | 12.0% |
| `lp_mpc[s=2.2,d=0.3]` | 64.2% | 61.2%–67.1% | 0.642 | 1.2% |
| `idal[s=1.6,d=0.3]` | 64.1% | 61.1%–67.0% | 0.577 | 11.3% |
| `idal[s=1.6,d=0.1]` | 64.1% | 61.1%–67.0% | 0.586 | 9.9% |
| `lp_mpc[s=2.2,d=0.1]` | 64.1% | 61.1%–67.0% | 0.650 | 0.1% |
| `lp_mpc[s=1.6,d=0.1]` | 64.1% | 61.1%–67.0% | 0.651 | -0.1% |
| `idal[s=1.15,d=0.1]` | 64.0% | 61.0%–66.9% | 0.564 | 13.4% |
| `lp_mpc[s=1.6,d=1.0]` | 64.0% | 61.0%–66.9% | 0.568 | 12.7% |
| `cheap_deadline[s=1.3,d=0.1]` | 63.9% | 60.9%–66.8% | 0.572 | 12.0% |
| `cheap_deadline[s=1.6,d=0.1]` | 63.9% | 60.9%–66.8% | 0.585 | 10.0% |
| `lp_mpc[s=2.2,d=1.0]` | 63.9% | 60.9%–66.8% | 0.587 | 9.7% |
| `idal[s=2.2,d=0.3]` | 63.9% | 60.9%–66.8% | 0.598 | 8.1% |
| `idal[s=2.2,d=0.1]` | 63.9% | 60.9%–66.8% | 0.608 | 6.5% |
| `idal[s=1.6,d=1.0]` | 63.7% | 60.7%–66.6% | 0.569 | 12.6% |
| `lp_mpc_nowcast[s=1.6,d=1.0]` (diagnostic) | 63.6% | 60.6%–66.5% | 0.559 | 14.0% |
| `cheap_deadline[s=2.2,d=0.3]` | 63.6% | 60.6%–66.5% | 0.597 | 8.2% |
| `cheap_deadline[s=2.2,d=0.1]` | 63.6% | 60.6%–66.5% | 0.609 | 6.4% |
| `lp_mpc[s=1.3,d=1.0]` | 63.5% | 60.5%–66.4% | 0.553 | 15.0% |
| `idal[s=1.15,d=0.3]` | 63.5% | 60.5%–66.4% | 0.557 | 14.4% |
| `cheap_deadline[s=1.15,d=0.1]` | 63.5% | 60.5%–66.4% | 0.563 | 13.4% |
| `cheap_deadline[s=1.6,d=0.3]` | 63.5% | 60.5%–66.4% | 0.575 | 11.6% |
| `cheap_deadline[s=1.3,d=0.3]` | 63.4% | 60.4%–66.3% | 0.563 | 13.5% |
| `cheap_deadline[s=1.6,d=1.0]` | 63.3% | 60.3%–66.2% | 0.567 | 12.8% |
| `idal[s=2.2,d=1.0]` | 63.3% | 60.3%–66.2% | 0.590 | 9.3% |
| `idal[s=1.0,d=0.1]` | 63.1% | 60.1%–66.0% | 0.556 | 14.5% |
| `idal[s=1.3,d=1.0]` | 63.0% | 60.0%–65.9% | 0.557 | 14.3% |
| `cheap_deadline[s=2.2,d=1.0]` | 62.9% | 59.9%–65.8% | 0.589 | 9.5% |
| `cheap_deadline[s=1.15,d=0.3]` | 62.8% | 59.8%–65.7% | 0.555 | 14.6% |
| `lp_mpc[s=3.0,d=1.0]` | 62.7% | 59.7%–65.6% | 0.604 | 7.1% |
| `lp_mpc[s=3.0,d=0.3]` | 62.7% | 59.7%–65.6% | 0.643 | 1.2% |
| `lp_mpc[s=3.0,d=0.1]` | 62.7% | 59.7%–65.6% | 0.647 | 0.6% |
| `idal[s=3.0,d=0.3]` | 62.6% | 59.6%–65.5% | 0.615 | 5.5% |
| `idal[s=3.0,d=0.1]` | 62.6% | 59.6%–65.5% | 0.623 | 4.2% |
| `cheap_deadline[s=3.0,d=0.1]` | 62.6% | 59.6%–65.5% | 0.624 | 4.0% |
| `lp_mpc[s=1.15,d=1.0]` | 62.5% | 59.5%–65.4% | 0.547 | 15.8% |
| `cheap_deadline[s=3.0,d=0.3]` | 62.5% | 59.5%–65.4% | 0.615 | 5.5% |
| `cheap_deadline[s=3.0,d=1.0]` | 62.4% | 59.4%–65.3% | 0.605 | 6.9% |
| `idal[s=3.0,d=1.0]` | 62.4% | 59.4%–65.3% | 0.606 | 6.9% |
| `cheap_deadline[s=1.0,d=0.1]` | 62.1% | 59.1%–65.1% | 0.555 | 14.6% |
| `cheap_deadline[s=1.3,d=1.0]` | 61.9% | 58.8%–64.9% | 0.555 | 14.7% |
| `idal[s=1.15,d=1.0]` | 61.5% | 58.4%–64.5% | 0.551 | 15.2% |
| `lp_mpc_nowcast[s=1.3,d=1.0]` (diagnostic) | 61.1% | 58.0%–64.1% | 0.546 | 16.1% |
| `idal[s=1.0,d=0.3]` | 60.9% | 57.8%–63.9% | 0.550 | 15.5% |
| `lp_mpc[s=1.0,d=1.0]` | 60.6% | 57.5%–63.6% | 0.539 | 17.2% |
| `cheap_deadline[s=1.15,d=1.0]` | 60.5% | 57.4%–63.5% | 0.549 | 15.7% |
| `cheap_deadline[s=1.0,d=0.3]` | 60.3% | 57.2%–63.3% | 0.547 | 15.9% |
| `lp_mpc_nowcast[s=1.15,d=1.0]` (diagnostic) | 59.2% | 56.1%–62.2% | 0.541 | 16.9% |
| `idal[s=1.0,d=1.0]` | 58.8% | 55.7%–61.8% | 0.543 | 16.6% |
| `cheap_deadline[s=1.0,d=1.0]` | 58.1% | 55.0%–61.1% | 0.541 | 16.8% |
| `hybrid_all` | 56.3% | 53.2%–59.3% | 0.589 | 9.5% |
| `lp_mpc_nowcast[s=1.0,d=1.0]` (diagnostic) | 56.0% | 52.9%–59.0% | 0.535 | 17.8% |
| `idal_basic[s=3.0]` | 52.9% | 49.8%–56.0% | 0.524 | 19.4% |
| `idal_basic[s=2.2]` | 50.6% | 47.5%–53.7% | 0.503 | 22.7% |
| `idal_basic[s=1.6]` | 46.8% | 43.7%–49.9% | 0.482 | 25.9% |
| `idal_basic[s=1.3]` | 43.6% | 40.6%–46.7% | 0.468 | 28.1% |
| `idal_basic[s=1.15]` | 40.7% | 37.7%–43.8% | 0.461 | 29.1% |
| `cdn_only` | 37.3% | 34.4%–40.3% | 1.001 | -53.9% |
| `idal_basic[s=1.0]` | 37.2% | 34.3%–40.2% | 0.455 | 30.1% |
| `cheap_first` | 33.3% | 30.4%–36.3% | 0.305 | 53.2% |

## Comparison at equivalent reliability (configs chosen on train)

Each family's cheapest config whose **train** success was at least the target. "Equivalent" means the success difference vs the reference has a 95% CI lower bound >= -2 pp. The 30% target counts as met only if equivalent and the savings CI lower bound >= 30%.

### Target train success >= 62.0% (reference minus 0 pp)

| family | config | success | Δ success vs ref [CI] | McNemar p | mean cost | savings vs ref [CI] | equivalent | 30% target |
|---|---|---|---|---|---|---|---|---|
| cdn_only | none reaches target on train | | | | | | | |
| cheap_deadline | `cheap_deadline[s=1.6,d=0.1]` | 63.9% | -0.6 pp [-1.2, +0.0] | 0.109 | 0.585 | 10.0% [9.0%, 10.9%] | yes | no |
| cheap_first | none reaches target on train | | | | | | | |
| hybrid_all | none reaches target on train | | | | | | | |
| hybrid_aware | `hybrid_aware` | 64.5% | +0.0 pp [+0.0, +0.0] | 1 | 0.650 | 0.0% [0.0%, 0.0%] | yes | no |
| idal | `idal[s=1.6,d=0.1]` | 64.1% | -0.4 pp [-1.0, +0.1] | 0.289 | 0.586 | 9.9% [9.0%, 10.9%] | yes | no |
| idal_basic | none reaches target on train | | | | | | | |
| lp_mpc | `lp_mpc[s=1.15,d=0.3]` | 64.8% | +0.3 pp [-0.2, +0.9] | 0.453 | 0.625 | 3.9% [3.4%, 4.4%] | yes | no |
| lp_mpc_nowcast (diagnostic: knows current rates, not deployable) | `lp_mpc_nowcast[s=1.6,d=1.0]` | 63.6% | -0.9 pp [-2.3, +0.5] | 0.253 | 0.559 | 14.0% [12.9%, 15.4%] | no | no |

### Target train success >= 60.0% (reference minus 2 pp)

| family | config | success | Δ success vs ref [CI] | McNemar p | mean cost | savings vs ref [CI] | equivalent | 30% target |
|---|---|---|---|---|---|---|---|---|
| cdn_only | none reaches target on train | | | | | | | |
| cheap_deadline | `cheap_deadline[s=1.3,d=0.3]` | 63.4% | -1.1 pp [-1.9, -0.4] | 0.00739 | 0.563 | 13.5% [12.4%, 14.6%] | yes | no |
| cheap_first | none reaches target on train | | | | | | | |
| hybrid_all | none reaches target on train | | | | | | | |
| hybrid_aware | `hybrid_aware` | 64.5% | +0.0 pp [+0.0, +0.0] | 1 | 0.650 | 0.0% [0.0%, 0.0%] | yes | no |
| idal | `idal[s=1.3,d=0.3]` | 64.2% | -0.3 pp [-1.0, +0.3] | 0.549 | 0.564 | 13.3% [12.2%, 14.6%] | yes | no |
| idal_basic | none reaches target on train | | | | | | | |
| lp_mpc | `lp_mpc[s=1.6,d=1.0]` | 64.0% | -0.5 pp [-1.2, +0.2] | 0.267 | 0.568 | 12.7% [11.7%, 13.9%] | yes | no |
| lp_mpc_nowcast (diagnostic: knows current rates, not deployable) | `lp_mpc_nowcast[s=1.3,d=1.0]` | 61.1% | -3.4 pp [-5.1, -1.8] | 5.85e-05 | 0.546 | 16.1% [14.8%, 17.5%] | no | no |

### Target train success >= 57.0% (reference minus 5 pp)

| family | config | success | Δ success vs ref [CI] | McNemar p | mean cost | savings vs ref [CI] | equivalent | 30% target |
|---|---|---|---|---|---|---|---|---|
| cdn_only | none reaches target on train | | | | | | | |
| cheap_deadline | `cheap_deadline[s=1.0,d=0.3]` | 60.3% | -4.2 pp [-5.5, -3.0] | 3.08e-11 | 0.547 | 15.9% [14.7%, 17.1%] | no | no |
| cheap_first | none reaches target on train | | | | | | | |
| hybrid_all | none reaches target on train | | | | | | | |
| hybrid_aware | `hybrid_aware` | 64.5% | +0.0 pp [+0.0, +0.0] | 1 | 0.650 | 0.0% [0.0%, 0.0%] | yes | no |
| idal | `idal[s=1.15,d=1.0]` | 61.5% | -3.0 pp [-4.2, -1.9] | 2.27e-07 | 0.551 | 15.2% [14.0%, 16.6%] | no | no |
| idal_basic | none reaches target on train | | | | | | | |
| lp_mpc | `lp_mpc[s=1.15,d=1.0]` | 62.5% | -2.0 pp [-3.1, -0.9] | 0.000535 | 0.547 | 15.8% [14.6%, 17.2%] | no | no |
| lp_mpc_nowcast (diagnostic: knows current rates, not deployable) | `lp_mpc_nowcast[s=1.15,d=1.0]` | 59.2% | -5.3 pp [-7.1, -3.6] | 5.24e-09 | 0.541 | 16.9% [15.6%, 18.3%] | no | no |

### Target train success >= 52.0% (reference minus 10 pp)

| family | config | success | Δ success vs ref [CI] | McNemar p | mean cost | savings vs ref [CI] | equivalent | 30% target |
|---|---|---|---|---|---|---|---|---|
| cdn_only | none reaches target on train | | | | | | | |
| cheap_deadline | `cheap_deadline[s=1.0,d=1.0]` | 58.1% | -6.4 pp [-8.0, -4.9] | 1.59e-17 | 0.541 | 16.8% [15.6%, 18.0%] | no | no |
| cheap_first | none reaches target on train | | | | | | | |
| hybrid_all | `hybrid_all` | 56.3% | -8.2 pp [-10.1, -6.4] | 3.32e-18 | 0.589 | 9.5% [8.6%, 10.3%] | no | no |
| hybrid_aware | `hybrid_aware` | 64.5% | +0.0 pp [+0.0, +0.0] | 1 | 0.650 | 0.0% [0.0%, 0.0%] | yes | no |
| idal | `idal[s=1.0,d=1.0]` | 58.8% | -5.7 pp [-7.3, -4.2] | 3.92e-14 | 0.543 | 16.6% [15.3%, 18.0%] | no | no |
| idal_basic | none reaches target on train | | | | | | | |
| lp_mpc | `lp_mpc[s=1.0,d=1.0]` | 60.6% | -3.9 pp [-5.4, -2.5] | 1.83e-08 | 0.539 | 17.2% [15.9%, 18.5%] | no | no |
| lp_mpc_nowcast (diagnostic: knows current rates, not deployable) | `lp_mpc_nowcast[s=1.0,d=1.0]` | 56.0% | -8.5 pp [-10.6, -6.7] | 4.3e-18 | 0.535 | 17.8% [16.5%, 19.2%] | no | no |

## IDAL and lp_mpc against the strongest existing competitor at the same target

Strongest existing competitor = cheapest config on train, among cdn_only / hybrid_all / hybrid_aware / cheap_first / cheap_deadline, that reaches the target.

| target | competitor | challenger | Δ success [CI] | McNemar p | savings vs competitor [CI] |
|---|---|---|---|---|---|
| 62.0% | `cheap_deadline[s=1.6,d=0.1]` | `idal[s=1.6,d=0.1]` | +0.2 pp [+0.0, +0.5] | 0.5 | -0.1% [-0.4%, 0.3%] |
| 62.0% | `cheap_deadline[s=1.6,d=0.1]` | `lp_mpc[s=1.15,d=0.3]` | +0.9 pp [+0.1, +1.7] | 0.049 | -6.8% [-7.7%, -6.0%] |
| 62.0% | `cheap_deadline[s=1.6,d=0.1]` | `lp_mpc_nowcast[s=1.6,d=1.0]` (diagnostic) | -0.3 pp [-1.8, +1.1] | 0.788 | 4.5% [3.7%, 5.4%] |
| 60.0% | `cheap_deadline[s=1.3,d=0.3]` | `idal[s=1.3,d=0.3]` | +0.8 pp [+0.1, +1.5] | 0.0386 | -0.2% [-0.6%, 0.2%] |
| 60.0% | `cheap_deadline[s=1.3,d=0.3]` | `lp_mpc[s=1.6,d=1.0]` | +0.6 pp [-0.3, +1.4] | 0.263 | -0.9% [-1.5%, -0.2%] |
| 60.0% | `cheap_deadline[s=1.3,d=0.3]` | `lp_mpc_nowcast[s=1.3,d=1.0]` (diagnostic) | -2.3 pp [-4.1, -0.6] | 0.014 | 2.9% [2.2%, 3.7%] |
| 57.0% | `cheap_deadline[s=1.0,d=0.3]` | `idal[s=1.15,d=1.0]` | +1.2 pp [-0.1, +2.4] | 0.0884 | -0.7% [-1.3%, -0.2%] |
| 57.0% | `cheap_deadline[s=1.0,d=0.3]` | `lp_mpc[s=1.15,d=1.0]` | +2.2 pp [+0.8, +3.6] | 0.00384 | -0.0% [-0.6%, 0.7%] |
| 57.0% | `cheap_deadline[s=1.0,d=0.3]` | `lp_mpc_nowcast[s=1.15,d=1.0]` (diagnostic) | -1.1 pp [-3.1, +0.8] | 0.31 | 1.2% [0.5%, 2.0%] |
| 52.0% | `cheap_deadline[s=1.0,d=1.0]` | `idal[s=1.0,d=1.0]` | +0.7 pp [-0.5, +1.9] | 0.324 | -0.3% [-0.8%, 0.3%] |
| 52.0% | `cheap_deadline[s=1.0,d=1.0]` | `lp_mpc[s=1.0,d=1.0]` | +2.5 pp [+1.2, +4.0] | 0.00047 | 0.4% [-0.2%, 1.1%] |
| 52.0% | `cheap_deadline[s=1.0,d=1.0]` | `lp_mpc_nowcast[s=1.0,d=1.0]` (diagnostic) | -2.1 pp [-4.2, -0.1] | 0.0572 | 1.2% [0.5%, 1.9%] |

## Gap between the algorithms and the optimum

On each config's own success set, the optimum (same traces met, others merely completed) costs between the LP lower bound and the best known schedule.

| target | config | mean cost | optimum on same success set (LB – best known) | excess over optimum | share of baseline→LB opportunity captured |
|---|---|---|---|---|---|
| 62.0% | `idal[s=1.6,d=0.1]` | 0.586 | 0.276 – 0.339 | 72.8% – 111.9% | 17.3% |
| 62.0% | `lp_mpc[s=1.15,d=0.3]` | 0.625 | 0.278 – 0.340 | 83.7% – 124.6% | 6.8% |
| 62.0% | `cheap_deadline[s=1.6,d=0.1]` | 0.585 | 0.276 – 0.339 | 72.8% – 112.1% | 17.4% |
| 62.0% | `lp_mpc_nowcast[s=1.6,d=1.0]` (diagnostic) | 0.559 | 0.275 – 0.340 | 64.6% – 103.1% | 24.5% |
| 60.0% | `idal[s=1.3,d=0.3]` | 0.564 | 0.276 – 0.338 | 66.6% – 104.5% | 23.3% |
| 60.0% | `lp_mpc[s=1.6,d=1.0]` | 0.568 | 0.276 – 0.338 | 67.7% – 105.9% | 22.3% |
| 60.0% | `cheap_deadline[s=1.3,d=0.3]` | 0.563 | 0.274 – 0.337 | 66.9% – 105.4% | 23.6% |
| 60.0% | `lp_mpc_nowcast[s=1.3,d=1.0]` (diagnostic) | 0.546 | 0.269 – 0.336 | 62.7% – 102.8% | 28.0% |
| 57.0% | `idal[s=1.15,d=1.0]` | 0.551 | 0.268 – 0.333 | 65.7% – 105.8% | 26.6% |
| 57.0% | `lp_mpc[s=1.15,d=1.0]` | 0.547 | 0.270 – 0.335 | 63.4% – 102.5% | 27.7% |
| 57.0% | `cheap_deadline[s=1.0,d=0.3]` | 0.547 | 0.265 – 0.330 | 65.7% – 106.8% | 27.7% |
| 57.0% | `lp_mpc_nowcast[s=1.15,d=1.0]` (diagnostic) | 0.541 | 0.265 – 0.334 | 62.0% – 103.8% | 29.5% |
| 52.0% | `idal[s=1.0,d=1.0]` | 0.543 | 0.260 – 0.327 | 66.2% – 108.9% | 29.0% |
| 52.0% | `lp_mpc[s=1.0,d=1.0]` | 0.539 | 0.264 – 0.330 | 63.3% – 104.3% | 30.0% |
| 52.0% | `cheap_deadline[s=1.0,d=1.0]` | 0.541 | 0.258 – 0.326 | 66.1% – 109.5% | 29.4% |
| 52.0% | `lp_mpc_nowcast[s=1.0,d=1.0]` (diagnostic) | 0.535 | 0.257 – 0.327 | 63.4% – 107.8% | 31.1% |

## Where the opportunity is

Per trace where the reference met the deadline: headroom = reference cost - optimum (bracketed by the LB and best known). "Meaningful" = best-known headroom >= 10% of the reference cost on that trace.

**deadline slack**

| bin | traces | headroom vs optimum (LB–best known) | meaningful | IDAL capture* |
|---|---|---|---|---|
| 1.5-3 | 259 | 33.8%–38.2% | 84% | 7% |
| <1.5 | 26 | 15.0%–19.5% | 50% | 5% |
| >=3 | 360 | 55.6%–58.8% | 98% | 43% |

**shared bottleneck**

| bin | traces | headroom vs optimum (LB–best known) | meaningful | IDAL capture* |
|---|---|---|---|---|
| loose (>=0.7) | 137 | 47.6%–50.6% | 93% | 33% |
| none | 372 | 42.9%–46.3% | 88% | 25% |
| tight (<0.7) | 136 | 49.1%–54.5% | 93% | 27% |

**congestion (share of time)**

| bin | traces | headroom vs optimum (LB–best known) | meaningful | IDAL capture* |
|---|---|---|---|---|
| <=30% | 91 | 47.2%–52.2% | 92% | 32% |
| >30% | 69 | 41.7%–46.2% | 90% | 28% |
| none | 485 | 45.3%–48.8% | 90% | 26% |

**cheap-source outage time**

| bin | traces | headroom vs optimum (LB–best known) | meaningful | IDAL capture* |
|---|---|---|---|---|
| 5-20% | 193 | 49.3%–53.4% | 92% | 31% |
| <5% | 297 | 48.3%–51.1% | 93% | 26% |
| >=20% | 155 | 34.1%–39.3% | 83% | 24% |

**edge price**

| bin | traces | headroom vs optimum (LB–best known) | meaningful | IDAL capture* |
|---|---|---|---|---|
| 0.25-0.45 | 260 | 45.3%–49.0% | 92% | 25% |
| <0.25 | 189 | 52.6%–56.5% | 93% | 29% |
| >=0.45 | 196 | 37.9%–41.7% | 85% | 28% |

**peer content coverage**

| bin | traces | headroom vs optimum (LB–best known) | meaningful | IDAL capture* |
|---|---|---|---|---|
| 50-80% | 177 | 40.6%–43.6% | 87% | 22% |
| <50% | 32 | 32.5%–33.9% | 84% | 32% |
| >=80% | 436 | 48.0%–52.3% | 92% | 29% |

**cheap capacity share**

| bin | traces | headroom vs optimum (LB–best known) | meaningful | IDAL capture* |
|---|---|---|---|---|
| 50-70% | 258 | 48.6%–51.9% | 93% | 30% |
| <50% | 314 | 42.2%–46.4% | 88% | 24% |
| >=70% | 73 | 46.3%–49.5% | 90% | 30% |

**file size**

| bin | traces | headroom vs optimum (LB–best known) | meaningful | IDAL capture* |
|---|---|---|---|---|
| 16-32 MiB | 266 | 42.9%–47.5% | 89% | 31% |
| 2-4 MiB | 232 | 46.9%–49.9% | 90% | 20% |
| 8 MiB | 147 | 46.5%–50.1% | 92% | 31% |

**connections**

| bin | traces | headroom vs optimum (LB–best known) | meaningful | IDAL capture* |
|---|---|---|---|---|
| multiple | 374 | 47.1%–52.8% | 91% | 22% |
| single | 271 | 42.6%–43.7% | 89% | 34% |

**peer departure**

| bin | traces | headroom vs optimum (LB–best known) | meaningful | IDAL capture* |
|---|---|---|---|---|
| >=1 peer | 241 | 42.7%–46.6% | 89% | 28% |
| none | 404 | 46.7%–50.4% | 91% | 27% |

*IDAL capture: mean per-trace share of (reference − LB) that `idal[s=1.6,d=0.1]` saved, on traces both met.

![frontier](frontier.svg)

