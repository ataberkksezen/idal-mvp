# IDAL oracle study — train split (1000 traces)

Selections were made on `train`. Reference = pre-registered baseline `hybrid_aware` (Hybrid with the deadline-aware transfer features; the strongest Hybrid variant).
Costs are normalised (CDN-only, no waste = 1.0). Confidence intervals: 95%, Wilson for rates, paired bootstrap (2000 resamples) otherwise.

## Maximum feasible deadline reliability

| quantity | rate | 95% CI |
|---|---|---|
| upper bound: fluid LP feasible | 72.0% | 69.1%–74.7% |
| lower bound: a feasible schedule is known | 67.5% | 64.5%–70.3% |
| exact (exact-class subset, 197 traces) | 58.4% | 51.4%–65.0% |
| reference `hybrid_aware` | 62.0% | 59.0%–65.0% |
| best deployable config on this split (in-sample) `lp_mpc[s=1.3,d=0.3]` | 62.3% | |

## Theoretical maximum cost savings at the reference reliability

Reference `hybrid_aware`: success 62.0%, mean cost 0.648. The true optimum lies between the LP lower bound and the best known feasible schedule.

| oracle comparison | oracle mean cost | savings vs reference | 95% CI |
|---|---|---|---|
| same traces as reference succeeds on — LP lower bound (max possible savings) | 0.267 | 58.8% | 57.3%–60.3% |
| same traces — best known feasible (savings certainly achievable with clairvoyance) | 0.335 | 48.4% | 47.0%–49.8% |
| frontier at equal success rate — LP lower bound | 0.251 | 61.3% | |
| frontier at equal success rate — best known | 0.325 | 49.9% | |

Exact-class subset (197 traces: one connection per source, bottleneck never binding): the optimum is known exactly. On the traces the reference succeeds on, exact optimum mean cost 0.365 vs reference 0.598.

## Every deployable configuration on this split

| config | success | 95% CI | mean cost | savings vs reference |
|---|---|---|---|---|
| `lp_mpc_nowcast[s=3.0,d=1.0]` (diagnostic) | 63.9% | 60.9%–66.8% | 0.603 | 7.1% |
| `lp_mpc_nowcast[s=2.2,d=1.0]` (diagnostic) | 63.8% | 60.8%–66.7% | 0.583 | 10.1% |
| `lp_mpc_nowcast[s=2.2,d=0.3]` (diagnostic) | 63.8% | 60.8%–66.7% | 0.641 | 1.1% |
| `lp_mpc_nowcast[s=3.0,d=0.3]` (diagnostic) | 63.8% | 60.8%–66.7% | 0.646 | 0.4% |
| `lp_mpc_nowcast[s=3.0,d=0.1]` (diagnostic) | 63.8% | 60.8%–66.7% | 0.652 | -0.6% |
| `lp_mpc_nowcast[s=2.2,d=0.1]` (diagnostic) | 63.8% | 60.8%–66.7% | 0.652 | -0.6% |
| `lp_mpc_nowcast[s=1.0,d=0.3]` (diagnostic) | 63.6% | 60.6%–66.5% | 0.607 | 6.5% |
| `lp_mpc_nowcast[s=1.6,d=0.3]` (diagnostic) | 63.6% | 60.6%–66.5% | 0.630 | 2.8% |
| `lp_mpc_nowcast[s=1.6,d=0.1]` (diagnostic) | 63.5% | 60.5%–66.4% | 0.651 | -0.4% |
| `lp_mpc_nowcast[s=1.15,d=0.3]` (diagnostic) | 63.3% | 60.3%–66.2% | 0.614 | 5.3% |
| `lp_mpc_nowcast[s=1.3,d=0.3]` (diagnostic) | 63.1% | 60.1%–66.0% | 0.621 | 4.2% |
| `lp_mpc_nowcast[s=1.6,d=1.0]` (diagnostic) | 63.0% | 60.0%–65.9% | 0.563 | 13.2% |
| `lp_mpc_nowcast[s=1.15,d=0.1]` (diagnostic) | 63.0% | 60.0%–65.9% | 0.648 | 0.1% |
| `lp_mpc_nowcast[s=1.3,d=0.1]` (diagnostic) | 63.0% | 60.0%–65.9% | 0.650 | -0.2% |
| `lp_mpc_nowcast[s=1.0,d=0.1]` (diagnostic) | 62.6% | 59.6%–65.5% | 0.646 | 0.4% |
| `lp_mpc[s=1.3,d=0.3]` | 62.3% | 59.3%–65.3% | 0.630 | 2.9% |
| `cheap_deadline[s=1.6,d=0.1]` | 62.1% | 59.1%–65.1% | 0.588 | 9.3% |
| `idal[s=1.6,d=0.1]` | 62.1% | 59.1%–65.1% | 0.589 | 9.2% |
| `lp_mpc[s=1.15,d=0.3]` | 62.1% | 59.1%–65.1% | 0.625 | 3.5% |
| `lp_mpc[s=1.6,d=0.3]` | 62.0% | 59.0%–65.0% | 0.636 | 1.9% |
| `hybrid_aware` | 62.0% | 59.0%–65.0% | 0.648 | 0.0% |
| `idal[s=1.3,d=0.1]` | 61.9% | 58.8%–64.9% | 0.576 | 11.2% |
| `lp_mpc[s=1.6,d=0.1]` | 61.9% | 58.8%–64.9% | 0.649 | -0.1% |
| `lp_mpc[s=1.15,d=0.1]` | 61.9% | 58.8%–64.9% | 0.650 | -0.2% |
| `cheap_deadline[s=1.3,d=0.1]` | 61.8% | 58.7%–64.8% | 0.574 | 11.4% |
| `cheap_deadline[s=1.6,d=0.3]` | 61.8% | 58.7%–64.8% | 0.577 | 11.0% |
| `lp_mpc[s=1.3,d=0.1]` | 61.8% | 58.7%–64.8% | 0.650 | -0.2% |
| `cheap_deadline[s=1.15,d=0.1]` | 61.7% | 58.6%–64.7% | 0.567 | 12.6% |
| `idal[s=1.6,d=0.3]` | 61.6% | 58.5%–64.6% | 0.580 | 10.5% |
| `lp_mpc[s=1.0,d=0.3]` | 61.5% | 58.4%–64.5% | 0.618 | 4.7% |
| `idal[s=1.15,d=0.1]` | 61.3% | 58.2%–64.3% | 0.568 | 12.4% |
| `lp_mpc[s=1.0,d=0.1]` | 61.3% | 58.2%–64.3% | 0.649 | -0.1% |
| `lp_mpc[s=1.6,d=1.0]` | 61.2% | 58.1%–64.2% | 0.570 | 12.1% |
| `cheap_deadline[s=1.3,d=0.3]` | 60.9% | 57.8%–63.9% | 0.565 | 12.8% |
| `cheap_deadline[s=2.2,d=0.3]` | 60.8% | 57.7%–63.8% | 0.597 | 7.9% |
| `idal[s=2.2,d=0.3]` | 60.8% | 57.7%–63.8% | 0.599 | 7.6% |
| `lp_mpc[s=2.2,d=0.3]` | 60.8% | 57.7%–63.8% | 0.641 | 1.2% |
| `lp_mpc[s=2.2,d=0.1]` | 60.8% | 57.7%–63.8% | 0.648 | 0.0% |
| `cheap_deadline[s=2.2,d=0.1]` | 60.7% | 57.6%–63.7% | 0.608 | 6.2% |
| `idal[s=2.2,d=0.1]` | 60.7% | 57.6%–63.7% | 0.609 | 6.2% |
| `idal[s=1.3,d=0.3]` | 60.6% | 57.5%–63.6% | 0.568 | 12.5% |
| `lp_mpc[s=2.2,d=1.0]` | 60.6% | 57.5%–63.6% | 0.590 | 9.1% |
| `idal[s=2.2,d=1.0]` | 60.6% | 57.5%–63.6% | 0.592 | 8.6% |
| `cheap_deadline[s=1.6,d=1.0]` | 60.5% | 57.4%–63.5% | 0.569 | 12.3% |
| `cheap_deadline[s=2.2,d=1.0]` | 60.5% | 57.4%–63.5% | 0.589 | 9.1% |
| `lp_mpc_nowcast[s=1.3,d=1.0]` (diagnostic) | 60.4% | 57.3%–63.4% | 0.550 | 15.2% |
| `idal[s=1.6,d=1.0]` | 60.4% | 57.3%–63.4% | 0.573 | 11.7% |
| `cheap_deadline[s=1.15,d=0.3]` | 59.9% | 56.8%–62.9% | 0.558 | 13.9% |
| `cheap_deadline[s=1.0,d=0.1]` | 59.5% | 56.4%–62.5% | 0.558 | 13.9% |
| `idal[s=1.15,d=0.3]` | 59.5% | 56.4%–62.5% | 0.560 | 13.6% |
| `lp_mpc[s=3.0,d=1.0]` | 59.5% | 56.4%–62.5% | 0.605 | 6.7% |
| `cheap_deadline[s=3.0,d=1.0]` | 59.4% | 56.3%–62.4% | 0.604 | 6.9% |
| `idal[s=3.0,d=1.0]` | 59.4% | 56.3%–62.4% | 0.606 | 6.5% |
| `cheap_deadline[s=3.0,d=0.3]` | 59.4% | 56.3%–62.4% | 0.612 | 5.6% |
| `idal[s=3.0,d=0.3]` | 59.4% | 56.3%–62.4% | 0.614 | 5.4% |
| `lp_mpc[s=1.3,d=1.0]` | 59.3% | 56.2%–62.3% | 0.558 | 14.0% |
| `cheap_deadline[s=1.3,d=1.0]` | 59.3% | 56.2%–62.3% | 0.558 | 13.9% |
| `idal[s=3.0,d=0.1]` | 59.3% | 56.2%–62.3% | 0.621 | 4.2% |
| `cheap_deadline[s=3.0,d=0.1]` | 59.3% | 56.2%–62.3% | 0.621 | 4.2% |
| `lp_mpc[s=3.0,d=0.3]` | 59.3% | 56.2%–62.3% | 0.640 | 1.2% |
| `lp_mpc[s=3.0,d=0.1]` | 59.3% | 56.2%–62.3% | 0.644 | 0.7% |
| `lp_mpc[s=1.15,d=1.0]` | 59.1% | 56.0%–62.1% | 0.550 | 15.2% |
| `idal[s=1.0,d=0.1]` | 59.1% | 56.0%–62.1% | 0.560 | 13.7% |
| `idal[s=1.3,d=1.0]` | 59.0% | 55.9%–62.0% | 0.561 | 13.5% |
| `lp_mpc_nowcast[s=1.15,d=1.0]` (diagnostic) | 58.3% | 55.2%–61.3% | 0.544 | 16.2% |
| `cheap_deadline[s=1.15,d=1.0]` | 58.0% | 54.9%–61.0% | 0.550 | 15.2% |
| `cheap_deadline[s=1.0,d=0.3]` | 57.6% | 54.5%–60.6% | 0.549 | 15.3% |
| `idal[s=1.15,d=1.0]` | 57.6% | 54.5%–60.6% | 0.552 | 14.9% |
| `lp_mpc[s=1.0,d=1.0]` | 56.9% | 53.8%–59.9% | 0.544 | 16.2% |
| `idal[s=1.0,d=0.3]` | 56.2% | 53.1%–59.2% | 0.552 | 14.8% |
| `cheap_deadline[s=1.0,d=1.0]` | 55.7% | 52.6%–58.8% | 0.542 | 16.5% |
| `idal[s=1.0,d=1.0]` | 55.1% | 52.0%–58.2% | 0.545 | 15.9% |
| `lp_mpc_nowcast[s=1.0,d=1.0]` (diagnostic) | 54.4% | 51.3%–57.5% | 0.537 | 17.1% |
| `hybrid_all` | 53.0% | 49.9%–56.1% | 0.586 | 9.6% |
| `idal_basic[s=3.0]` | 50.0% | 46.9%–53.1% | 0.525 | 19.0% |
| `idal_basic[s=2.2]` | 47.6% | 44.5%–50.7% | 0.504 | 22.3% |
| `idal_basic[s=1.6]` | 44.5% | 41.4%–47.6% | 0.481 | 25.9% |
| `idal_basic[s=1.3]` | 41.8% | 38.8%–44.9% | 0.469 | 27.7% |
| `idal_basic[s=1.15]` | 39.9% | 36.9%–43.0% | 0.462 | 28.8% |
| `idal_basic[s=1.0]` | 36.5% | 33.6%–39.5% | 0.455 | 29.8% |
| `cdn_only` | 35.2% | 32.3%–38.2% | 1.001 | -54.3% |
| `cheap_first` | 30.2% | 27.4%–33.1% | 0.300 | 53.8% |

## Comparison at equivalent reliability (configs chosen on train)

Each family's cheapest config whose **train** success was at least the target. "Equivalent" means the success difference vs the reference has a 95% CI lower bound >= -2 pp. The 30% target counts as met only if equivalent and the savings CI lower bound >= 30%.

### Target train success >= 62.0% (reference minus 0 pp)

| family | config | success | Δ success vs ref [CI] | McNemar p | mean cost | savings vs ref [CI] | equivalent | 30% target |
|---|---|---|---|---|---|---|---|---|
| cdn_only | none reaches target on train | | | | | | | |
| cheap_deadline | `cheap_deadline[s=1.6,d=0.1]` | 62.1% | +0.1 pp [-0.8, +0.9] | 1 | 0.588 | 9.3% [8.4%, 10.3%] | yes | no |
| cheap_first | none reaches target on train | | | | | | | |
| hybrid_all | none reaches target on train | | | | | | | |
| hybrid_aware | `hybrid_aware` | 62.0% | +0.0 pp [+0.0, +0.0] | 1 | 0.648 | 0.0% [0.0%, 0.0%] | yes | no |
| idal | `idal[s=1.6,d=0.1]` | 62.1% | +0.1 pp [-0.8, +0.9] | 1 | 0.589 | 9.2% [8.2%, 10.2%] | yes | no |
| idal_basic | none reaches target on train | | | | | | | |
| lp_mpc | `lp_mpc[s=1.15,d=0.3]` | 62.1% | +0.1 pp [-0.6, +0.8] | 1 | 0.625 | 3.5% [3.0%, 4.1%] | yes | no |
| lp_mpc_nowcast (diagnostic: knows current rates, not deployable) | `lp_mpc_nowcast[s=1.6,d=1.0]` | 63.0% | +1.0 pp [-0.2, +2.2] | 0.143 | 0.563 | 13.2% [12.0%, 14.5%] | yes | no |

### Target train success >= 60.0% (reference minus 2 pp)

| family | config | success | Δ success vs ref [CI] | McNemar p | mean cost | savings vs ref [CI] | equivalent | 30% target |
|---|---|---|---|---|---|---|---|---|
| cdn_only | none reaches target on train | | | | | | | |
| cheap_deadline | `cheap_deadline[s=1.3,d=0.3]` | 60.9% | -1.1 pp [-1.9, -0.4] | 0.00739 | 0.565 | 12.8% [11.7%, 13.9%] | yes | no |
| cheap_first | none reaches target on train | | | | | | | |
| hybrid_all | none reaches target on train | | | | | | | |
| hybrid_aware | `hybrid_aware` | 62.0% | +0.0 pp [+0.0, +0.0] | 1 | 0.648 | 0.0% [0.0%, 0.0%] | yes | no |
| idal | `idal[s=1.3,d=0.3]` | 60.6% | -1.4 pp [-2.2, -0.6] | 0.00131 | 0.568 | 12.5% [11.3%, 13.6%] | no | no |
| idal_basic | none reaches target on train | | | | | | | |
| lp_mpc | `lp_mpc[s=1.6,d=1.0]` | 61.2% | -0.8 pp [-1.9, +0.2] | 0.2 | 0.570 | 12.1% [11.1%, 13.3%] | yes | no |
| lp_mpc_nowcast (diagnostic: knows current rates, not deployable) | `lp_mpc_nowcast[s=1.3,d=1.0]` | 60.4% | -1.6 pp [-3.1, +0.0] | 0.0519 | 0.550 | 15.2% [13.9%, 16.5%] | no | no |

### Target train success >= 57.0% (reference minus 5 pp)

| family | config | success | Δ success vs ref [CI] | McNemar p | mean cost | savings vs ref [CI] | equivalent | 30% target |
|---|---|---|---|---|---|---|---|---|
| cdn_only | none reaches target on train | | | | | | | |
| cheap_deadline | `cheap_deadline[s=1.0,d=0.3]` | 57.6% | -4.4 pp [-5.7, -3.2] | 8.36e-12 | 0.549 | 15.3% [14.1%, 16.5%] | no | no |
| cheap_first | none reaches target on train | | | | | | | |
| hybrid_all | none reaches target on train | | | | | | | |
| hybrid_aware | `hybrid_aware` | 62.0% | +0.0 pp [+0.0, +0.0] | 1 | 0.648 | 0.0% [0.0%, 0.0%] | yes | no |
| idal | `idal[s=1.15,d=1.0]` | 57.6% | -4.4 pp [-5.8, -3.1] | 3.71e-11 | 0.552 | 14.9% [13.6%, 16.1%] | no | no |
| idal_basic | none reaches target on train | | | | | | | |
| lp_mpc | `lp_mpc[s=1.15,d=1.0]` | 59.1% | -2.9 pp [-4.3, -1.5] | 2.49e-05 | 0.550 | 15.2% [14.0%, 16.4%] | no | no |
| lp_mpc_nowcast (diagnostic: knows current rates, not deployable) | `lp_mpc_nowcast[s=1.15,d=1.0]` | 58.3% | -3.7 pp [-5.4, -2.0] | 2.93e-05 | 0.544 | 16.2% [14.9%, 17.5%] | no | no |

### Target train success >= 52.0% (reference minus 10 pp)

| family | config | success | Δ success vs ref [CI] | McNemar p | mean cost | savings vs ref [CI] | equivalent | 30% target |
|---|---|---|---|---|---|---|---|---|
| cdn_only | none reaches target on train | | | | | | | |
| cheap_deadline | `cheap_deadline[s=1.0,d=1.0]` | 55.7% | -6.3 pp [-7.9, -4.9] | 3.09e-17 | 0.542 | 16.5% [15.3%, 17.7%] | no | no |
| cheap_first | none reaches target on train | | | | | | | |
| hybrid_all | `hybrid_all` | 53.0% | -9.0 pp [-11.0, -7.0] | 8.08e-21 | 0.586 | 9.6% [8.8%, 10.5%] | no | no |
| hybrid_aware | `hybrid_aware` | 62.0% | +0.0 pp [+0.0, +0.0] | 1 | 0.648 | 0.0% [0.0%, 0.0%] | yes | no |
| idal | `idal[s=1.0,d=1.0]` | 55.1% | -6.9 pp [-8.6, -5.4] | 3.73e-18 | 0.545 | 15.9% [14.7%, 17.2%] | no | no |
| idal_basic | none reaches target on train | | | | | | | |
| lp_mpc | `lp_mpc[s=1.0,d=1.0]` | 56.9% | -5.1 pp [-6.6, -3.5] | 4.27e-11 | 0.544 | 16.2% [14.9%, 17.4%] | no | no |
| lp_mpc_nowcast (diagnostic: knows current rates, not deployable) | `lp_mpc_nowcast[s=1.0,d=1.0]` | 54.4% | -7.6 pp [-9.6, -5.5] | 1.34e-13 | 0.537 | 17.1% [15.8%, 18.5%] | no | no |

## IDAL and lp_mpc against the strongest existing competitor at the same target

Strongest existing competitor = cheapest config on train, among cdn_only / hybrid_all / hybrid_aware / cheap_first / cheap_deadline, that reaches the target.

| target | competitor | challenger | Δ success [CI] | McNemar p | savings vs competitor [CI] |
|---|---|---|---|---|---|
| 62.0% | `cheap_deadline[s=1.6,d=0.1]` | `idal[s=1.6,d=0.1]` | +0.0 pp [+0.0, +0.0] | 1 | -0.1% [-0.4%, 0.2%] |
| 62.0% | `cheap_deadline[s=1.6,d=0.1]` | `lp_mpc[s=1.15,d=0.3]` | +0.0 pp [-0.9, +1.0] | 1 | -6.3% [-7.1%, -5.6%] |
| 62.0% | `cheap_deadline[s=1.6,d=0.1]` | `lp_mpc_nowcast[s=1.6,d=1.0]` (diagnostic) | +0.9 pp [-0.2, +2.1] | 0.188 | 4.3% [3.6%, 5.1%] |
| 60.0% | `cheap_deadline[s=1.3,d=0.3]` | `idal[s=1.3,d=0.3]` | -0.3 pp [-1.0, +0.3] | 0.549 | -0.4% [-0.9%, 0.1%] |
| 60.0% | `cheap_deadline[s=1.3,d=0.3]` | `lp_mpc[s=1.6,d=1.0]` | +0.3 pp [-0.7, +1.3] | 0.711 | -0.8% [-1.4%, -0.2%] |
| 60.0% | `cheap_deadline[s=1.3,d=0.3]` | `lp_mpc_nowcast[s=1.3,d=1.0]` (diagnostic) | -0.5 pp [-2.2, +1.2] | 0.64 | 2.7% [2.0%, 3.4%] |
| 57.0% | `cheap_deadline[s=1.0,d=0.3]` | `idal[s=1.15,d=1.0]` | +0.0 pp [-1.2, +1.1] | 1 | -0.5% [-1.1%, 0.0%] |
| 57.0% | `cheap_deadline[s=1.0,d=0.3]` | `lp_mpc[s=1.15,d=1.0]` | +1.5 pp [+0.2, +2.8] | 0.0315 | -0.2% [-0.8%, 0.4%] |
| 57.0% | `cheap_deadline[s=1.0,d=0.3]` | `lp_mpc_nowcast[s=1.15,d=1.0]` (diagnostic) | +0.7 pp [-1.1, +2.6] | 0.534 | 1.0% [0.3%, 1.6%] |
| 52.0% | `cheap_deadline[s=1.0,d=1.0]` | `idal[s=1.0,d=1.0]` | -0.6 pp [-1.6, +0.4] | 0.327 | -0.7% [-1.2%, -0.2%] |
| 52.0% | `cheap_deadline[s=1.0,d=1.0]` | `lp_mpc[s=1.0,d=1.0]` | +1.2 pp [-0.1, +2.5] | 0.0961 | -0.4% [-1.0%, 0.2%] |
| 52.0% | `cheap_deadline[s=1.0,d=1.0]` | `lp_mpc_nowcast[s=1.0,d=1.0]` (diagnostic) | -1.3 pp [-3.4, +0.8] | 0.271 | 0.8% [0.1%, 1.5%] |

## Gap between the algorithms and the optimum

On each config's own success set, the optimum (same traces met, others merely completed) costs between the LP lower bound and the best known schedule.

| target | config | mean cost | optimum on same success set (LB – best known) | excess over optimum | share of baseline→LB opportunity captured |
|---|---|---|---|---|---|
| 62.0% | `idal[s=1.6,d=0.1]` | 0.589 | 0.266 – 0.334 | 76.3% – 121.2% | 15.7% |
| 62.0% | `lp_mpc[s=1.15,d=0.3]` | 0.625 | 0.268 – 0.335 | 86.8% – 133.3% | 6.0% |
| 62.0% | `cheap_deadline[s=1.6,d=0.1]` | 0.588 | 0.266 – 0.334 | 76.2% – 120.9% | 15.8% |
| 62.0% | `lp_mpc_nowcast[s=1.6,d=1.0]` (diagnostic) | 0.563 | 0.271 – 0.338 | 66.7% – 107.8% | 22.5% |
| 60.0% | `idal[s=1.3,d=0.3]` | 0.568 | 0.262 – 0.330 | 71.9% – 116.4% | 21.2% |
| 60.0% | `lp_mpc[s=1.6,d=1.0]` | 0.570 | 0.263 – 0.331 | 72.3% – 117.0% | 20.6% |
| 60.0% | `cheap_deadline[s=1.3,d=0.3]` | 0.565 | 0.263 – 0.331 | 70.7% – 114.7% | 21.8% |
| 60.0% | `lp_mpc_nowcast[s=1.3,d=1.0]` (diagnostic) | 0.550 | 0.265 – 0.333 | 64.9% – 107.9% | 25.9% |
| 57.0% | `idal[s=1.15,d=1.0]` | 0.552 | 0.251 – 0.322 | 71.3% – 120.0% | 25.3% |
| 57.0% | `lp_mpc[s=1.15,d=1.0]` | 0.550 | 0.255 – 0.326 | 68.7% – 115.4% | 25.9% |
| 57.0% | `cheap_deadline[s=1.0,d=0.3]` | 0.549 | 0.251 – 0.322 | 70.3% – 118.9% | 26.1% |
| 57.0% | `lp_mpc_nowcast[s=1.15,d=1.0]` (diagnostic) | 0.544 | 0.259 – 0.329 | 65.0% – 109.7% | 27.5% |
| 52.0% | `idal[s=1.0,d=1.0]` | 0.545 | 0.243 – 0.317 | 72.0% – 124.2% | 27.1% |
| 52.0% | `lp_mpc[s=1.0,d=1.0]` | 0.544 | 0.249 – 0.321 | 69.6% – 118.7% | 27.5% |
| 52.0% | `cheap_deadline[s=1.0,d=1.0]` | 0.542 | 0.245 – 0.318 | 70.2% – 121.1% | 28.0% |
| 52.0% | `lp_mpc_nowcast[s=1.0,d=1.0]` (diagnostic) | 0.537 | 0.249 – 0.323 | 66.5% – 115.6% | 29.1% |

## Where the opportunity is

Per trace where the reference met the deadline: headroom = reference cost - optimum (bracketed by the LB and best known). "Meaningful" = best-known headroom >= 10% of the reference cost on that trace.

**deadline slack**

| bin | traces | headroom vs optimum (LB–best known) | meaningful | IDAL capture* |
|---|---|---|---|---|
| 1.5-3 | 257 | 33.9%–39.7% | 91% | 9% |
| <1.5 | 42 | 17.9%–23.8% | 62% | -1% |
| >=3 | 321 | 58.1%–61.4% | 100% | 42% |

**shared bottleneck**

| bin | traces | headroom vs optimum (LB–best known) | meaningful | IDAL capture* |
|---|---|---|---|---|
| loose (>=0.7) | 148 | 45.1%–49.0% | 95% | 26% |
| none | 334 | 43.5%–47.6% | 92% | 27% |
| tight (<0.7) | 138 | 50.0%–56.1% | 96% | 23% |

**congestion (share of time)**

| bin | traces | headroom vs optimum (LB–best known) | meaningful | IDAL capture* |
|---|---|---|---|---|
| <=30% | 99 | 48.4%–52.2% | 98% | 30% |
| >30% | 65 | 37.5%–42.4% | 91% | 22% |
| none | 456 | 45.8%–50.4% | 93% | 25% |

**cheap-source outage time**

| bin | traces | headroom vs optimum (LB–best known) | meaningful | IDAL capture* |
|---|---|---|---|---|
| 5-20% | 183 | 45.5%–51.2% | 95% | 24% |
| <5% | 307 | 48.9%–52.9% | 94% | 26% |
| >=20% | 130 | 36.8%–40.8% | 92% | 27% |

**edge price**

| bin | traces | headroom vs optimum (LB–best known) | meaningful | IDAL capture* |
|---|---|---|---|---|
| 0.25-0.45 | 246 | 45.9%–50.5% | 93% | 28% |
| <0.25 | 188 | 51.7%–56.0% | 95% | 25% |
| >=0.45 | 186 | 38.2%–42.8% | 94% | 24% |

**peer content coverage**

| bin | traces | headroom vs optimum (LB–best known) | meaningful | IDAL capture* |
|---|---|---|---|---|
| 50-80% | 183 | 40.9%–45.3% | 92% | 28% |
| <50% | 39 | 34.5%–36.0% | 95% | 29% |
| >=80% | 398 | 48.5%–53.3% | 94% | 25% |

**cheap capacity share**

| bin | traces | headroom vs optimum (LB–best known) | meaningful | IDAL capture* |
|---|---|---|---|---|
| 50-70% | 258 | 48.8%–52.6% | 95% | 26% |
| <50% | 289 | 42.9%–48.2% | 92% | 26% |
| >=70% | 73 | 42.8%–46.6% | 95% | 23% |

**file size**

| bin | traces | headroom vs optimum (LB–best known) | meaningful | IDAL capture* |
|---|---|---|---|---|
| 16-32 MiB | 226 | 43.8%–48.9% | 96% | 28% |
| 2-4 MiB | 256 | 46.9%–50.6% | 93% | 24% |
| 8 MiB | 138 | 45.1%–50.1% | 91% | 24% |

**connections**

| bin | traces | headroom vs optimum (LB–best known) | meaningful | IDAL capture* |
|---|---|---|---|---|
| multiple | 396 | 47.0%–53.1% | 96% | 21% |
| single | 224 | 42.4%–44.2% | 89% | 34% |

**peer departure**

| bin | traces | headroom vs optimum (LB–best known) | meaningful | IDAL capture* |
|---|---|---|---|---|
| >=1 peer | 230 | 42.5%–47.1% | 95% | 29% |
| none | 390 | 47.0%–51.5% | 93% | 24% |

*IDAL capture: mean per-trace share of (reference − LB) that `idal[s=1.6,d=0.1]` saved, on traces both met.

![frontier](frontier.svg)

