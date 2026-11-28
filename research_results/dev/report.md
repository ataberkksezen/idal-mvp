# IDAL oracle study — dev split (500 traces)

Selections were made on `train`. Reference = pre-registered baseline `hybrid_aware` (Hybrid with the deadline-aware transfer features; the strongest Hybrid variant).
Costs are normalised (CDN-only, no waste = 1.0). Confidence intervals: 95%, Wilson for rates, paired bootstrap (2000 resamples) otherwise.

## Maximum feasible deadline reliability

| quantity | rate | 95% CI |
|---|---|---|
| upper bound: fluid LP feasible | 74.6% | 70.6%–78.2% |
| lower bound: a feasible schedule is known | 69.2% | 65.0%–73.1% |
| exact (exact-class subset, 102 traces) | 62.7% | 53.1%–71.5% |
| reference `hybrid_aware` | 62.0% | 57.7%–66.1% |
| best deployable config on this split (in-sample) `lp_mpc[s=1.3,d=0.1]` | 62.8% | |

## Theoretical maximum cost savings at the reference reliability

Reference `hybrid_aware`: success 62.0%, mean cost 0.650. The true optimum lies between the LP lower bound and the best known feasible schedule.

| oracle comparison | oracle mean cost | savings vs reference | 95% CI |
|---|---|---|---|
| same traces as reference succeeds on — LP lower bound (max possible savings) | 0.270 | 58.4% | 56.2%–60.7% |
| same traces — best known feasible (savings certainly achievable with clairvoyance) | 0.341 | 47.6% | 45.5%–49.6% |
| frontier at equal success rate — LP lower bound | 0.255 | 60.8% | |
| frontier at equal success rate — best known | 0.331 | 49.0% | |
| same traces — hindsight portfolio: cheapest deployable config per trace (diagnostic) | 0.376 | 42.1% | 39.9%–44.3% |

The portfolio row needs no knowledge of the network, only of which existing config will turn out cheapest on each trace. It bounds what a perfect per-trace config selector (for example a learned one) could add on top of today's algorithms.

Exact-class subset (102 traces: one connection per source, bottleneck never binding): the optimum is known exactly. On the traces the reference succeeds on, exact optimum mean cost 0.340 vs reference 0.607.

## Every deployable configuration on this split

| config | success | 95% CI | mean cost | savings vs reference |
|---|---|---|---|---|
| `lp_mpc_nowcast[s=1.3,d=0.3]` (diagnostic) | 65.0% | 60.7%–69.1% | 0.626 | 3.6% |
| `lp_mpc_nowcast[s=1.6,d=0.3]` (diagnostic) | 65.0% | 60.7%–69.1% | 0.636 | 2.2% |
| `lp_mpc_nowcast[s=2.2,d=0.3]` (diagnostic) | 65.0% | 60.7%–69.1% | 0.646 | 0.6% |
| `lp_mpc_nowcast[s=2.2,d=0.1]` (diagnostic) | 65.0% | 60.7%–69.1% | 0.656 | -0.9% |
| `lp_mpc_nowcast[s=1.15,d=0.3]` (diagnostic) | 64.8% | 60.5%–68.9% | 0.617 | 5.1% |
| `lp_mpc_nowcast[s=1.6,d=0.1]` (diagnostic) | 64.8% | 60.5%–68.9% | 0.655 | -0.7% |
| `lp_mpc_nowcast[s=2.2,d=1.0]` (diagnostic) | 64.6% | 60.3%–68.7% | 0.591 | 9.1% |
| `lp_mpc_nowcast[s=1.3,d=0.1]` (diagnostic) | 64.6% | 60.3%–68.7% | 0.653 | -0.4% |
| `lp_mpc_nowcast[s=3.0,d=1.0]` (diagnostic) | 64.4% | 60.1%–68.5% | 0.609 | 6.3% |
| `lp_mpc_nowcast[s=3.0,d=0.3]` (diagnostic) | 64.4% | 60.1%–68.5% | 0.652 | -0.3% |
| `lp_mpc_nowcast[s=3.0,d=0.1]` (diagnostic) | 64.4% | 60.1%–68.5% | 0.657 | -1.1% |
| `lp_mpc_nowcast[s=1.15,d=0.1]` (diagnostic) | 64.2% | 59.9%–68.3% | 0.650 | -0.0% |
| `lp_mpc_nowcast[s=1.6,d=1.0]` (diagnostic) | 63.8% | 59.5%–67.9% | 0.572 | 12.0% |
| `lp_mpc_nowcast[s=1.0,d=0.3]` (diagnostic) | 63.8% | 59.5%–67.9% | 0.611 | 6.1% |
| `lp_mpc_nowcast[s=1.0,d=0.1]` (diagnostic) | 63.8% | 59.5%–67.9% | 0.648 | 0.3% |
| `lp_mpc[s=1.3,d=0.1]` | 62.8% | 58.5%–66.9% | 0.651 | -0.1% |
| `lp_mpc[s=1.6,d=0.3]` | 62.6% | 58.3%–66.7% | 0.640 | 1.6% |
| `lp_mpc[s=1.3,d=0.3]` | 62.4% | 58.1%–66.5% | 0.632 | 2.8% |
| `lp_mpc[s=1.6,d=0.1]` | 62.4% | 58.1%–66.5% | 0.651 | -0.2% |
| `lp_mpc[s=1.15,d=0.1]` | 62.4% | 58.1%–66.5% | 0.652 | -0.3% |
| `lp_mpc[s=1.0,d=0.1]` | 62.4% | 58.1%–66.5% | 0.653 | -0.4% |
| `cheap_deadline[s=1.6,d=0.1]` | 62.2% | 57.9%–66.3% | 0.597 | 8.2% |
| `idal[s=1.6,d=0.1]` | 62.2% | 57.9%–66.3% | 0.598 | 8.0% |
| `cheap_deadline[s=1.3,d=0.1]` | 62.0% | 57.7%–66.1% | 0.585 | 10.0% |
| `lp_mpc[s=1.0,d=0.3]` | 62.0% | 57.7%–66.1% | 0.621 | 4.5% |
| `lp_mpc[s=1.15,d=0.3]` | 62.0% | 57.7%–66.1% | 0.629 | 3.3% |
| `hybrid_aware` | 62.0% | 57.7%–66.1% | 0.650 | 0.0% |
| `idal[s=1.3,d=0.1]` | 61.6% | 57.3%–65.8% | 0.587 | 9.7% |
| `idal[s=1.6,d=0.3]` | 61.6% | 57.3%–65.8% | 0.591 | 9.1% |
| `cheap_deadline[s=1.6,d=0.3]` | 61.4% | 57.1%–65.6% | 0.587 | 9.7% |
| `lp_mpc[s=2.2,d=0.3]` | 61.4% | 57.1%–65.6% | 0.642 | 1.2% |
| `idal[s=1.15,d=0.1]` | 61.2% | 56.9%–65.4% | 0.580 | 10.8% |
| `cheap_deadline[s=2.2,d=0.3]` | 61.0% | 56.7%–65.2% | 0.603 | 7.3% |
| `idal[s=2.2,d=0.3]` | 61.0% | 56.7%–65.2% | 0.605 | 6.9% |
| `cheap_deadline[s=2.2,d=0.1]` | 61.0% | 56.7%–65.2% | 0.611 | 6.1% |
| `idal[s=2.2,d=0.1]` | 61.0% | 56.7%–65.2% | 0.611 | 6.0% |
| `lp_mpc[s=2.2,d=0.1]` | 61.0% | 56.7%–65.2% | 0.649 | 0.1% |
| `lp_mpc[s=1.3,d=1.0]` | 60.6% | 56.3%–64.8% | 0.567 | 12.8% |
| `cheap_deadline[s=1.15,d=0.1]` | 60.6% | 56.3%–64.8% | 0.576 | 11.3% |
| `lp_mpc[s=1.6,d=1.0]` | 60.6% | 56.3%–64.8% | 0.581 | 10.7% |
| `idal[s=2.2,d=1.0]` | 60.6% | 56.3%–64.8% | 0.596 | 8.3% |
| `idal[s=1.3,d=0.3]` | 60.4% | 56.0%–64.6% | 0.578 | 11.1% |
| `cheap_deadline[s=1.3,d=0.3]` | 60.2% | 55.8%–64.4% | 0.574 | 11.7% |
| `cheap_deadline[s=2.2,d=1.0]` | 60.2% | 55.8%–64.4% | 0.595 | 8.5% |
| `lp_mpc[s=2.2,d=1.0]` | 60.2% | 55.8%–64.4% | 0.596 | 8.4% |
| `idal[s=1.6,d=1.0]` | 59.8% | 55.4%–64.0% | 0.582 | 10.4% |
| `cheap_deadline[s=3.0,d=1.0]` | 59.8% | 55.4%–64.0% | 0.609 | 6.3% |
| `cheap_deadline[s=3.0,d=0.3]` | 59.8% | 55.4%–64.0% | 0.616 | 5.2% |
| `idal[s=3.0,d=0.1]` | 59.8% | 55.4%–64.0% | 0.624 | 4.1% |
| `cheap_deadline[s=3.0,d=0.1]` | 59.8% | 55.4%–64.0% | 0.624 | 4.0% |
| `lp_mpc[s=3.0,d=0.3]` | 59.8% | 55.4%–64.0% | 0.642 | 1.2% |
| `lp_mpc[s=3.0,d=0.1]` | 59.8% | 55.4%–64.0% | 0.647 | 0.4% |
| `lp_mpc_nowcast[s=1.3,d=1.0]` (diagnostic) | 59.6% | 55.2%–63.8% | 0.559 | 14.0% |
| `lp_mpc[s=3.0,d=1.0]` | 59.6% | 55.2%–63.8% | 0.609 | 6.3% |
| `idal[s=3.0,d=1.0]` | 59.6% | 55.2%–63.8% | 0.611 | 6.1% |
| `idal[s=3.0,d=0.3]` | 59.6% | 55.2%–63.8% | 0.617 | 5.1% |
| `cheap_deadline[s=1.6,d=1.0]` | 59.4% | 55.0%–63.6% | 0.578 | 11.1% |
| `lp_mpc[s=1.15,d=1.0]` | 59.2% | 54.8%–63.4% | 0.561 | 13.7% |
| `idal[s=1.3,d=1.0]` | 59.0% | 54.6%–63.2% | 0.571 | 12.1% |
| `idal[s=1.0,d=0.1]` | 59.0% | 54.6%–63.2% | 0.573 | 11.8% |
| `idal[s=1.15,d=0.3]` | 58.8% | 54.4%–63.0% | 0.571 | 12.2% |
| `cheap_deadline[s=1.15,d=0.3]` | 58.4% | 54.0%–62.6% | 0.566 | 12.9% |
| `cheap_deadline[s=1.3,d=1.0]` | 58.4% | 54.0%–62.6% | 0.568 | 12.7% |
| `cheap_deadline[s=1.0,d=0.1]` | 58.0% | 53.6%–62.2% | 0.568 | 12.6% |
| `idal[s=1.15,d=1.0]` | 57.8% | 53.4%–62.1% | 0.564 | 13.2% |
| `lp_mpc[s=1.0,d=1.0]` | 57.6% | 53.2%–61.9% | 0.556 | 14.5% |
| `idal[s=1.0,d=0.3]` | 57.4% | 53.0%–61.7% | 0.564 | 13.2% |
| `cheap_deadline[s=1.15,d=1.0]` | 57.2% | 52.8%–61.5% | 0.559 | 14.0% |
| `cheap_deadline[s=1.0,d=0.3]` | 57.0% | 52.6%–61.3% | 0.559 | 14.1% |
| `lp_mpc_nowcast[s=1.15,d=1.0]` (diagnostic) | 56.6% | 52.2%–60.9% | 0.553 | 14.9% |
| `idal[s=1.0,d=1.0]` | 56.0% | 51.6%–60.3% | 0.558 | 14.1% |
| `cheap_deadline[s=1.0,d=1.0]` | 55.8% | 51.4%–60.1% | 0.553 | 15.0% |
| `lp_mpc_nowcast[s=1.0,d=1.0]` (diagnostic) | 54.8% | 50.4%–59.1% | 0.547 | 15.9% |
| `hybrid_all` | 53.2% | 48.8%–57.5% | 0.582 | 10.5% |
| `idal_basic[s=3.0]` | 50.4% | 46.0%–54.8% | 0.524 | 19.4% |
| `idal_basic[s=2.2]` | 48.2% | 43.9%–52.6% | 0.501 | 22.9% |
| `idal_basic[s=1.6]` | 44.6% | 40.3%–49.0% | 0.480 | 26.1% |
| `idal_basic[s=1.3]` | 40.4% | 36.2%–44.8% | 0.468 | 28.0% |
| `idal_basic[s=1.15]` | 38.4% | 34.2%–42.7% | 0.462 | 28.9% |
| `cdn_only` | 36.4% | 32.3%–40.7% | 1.000 | -53.9% |
| `idal_basic[s=1.0]` | 36.0% | 31.9%–40.3% | 0.457 | 29.8% |
| `cheap_first` | 28.8% | 25.0%–32.9% | 0.310 | 52.3% |

## Comparison at equivalent reliability (configs chosen on train)

Each family's cheapest config whose **train** success was at least the target. "Equivalent" means the success difference vs the reference has a 95% CI lower bound >= -2 pp. The 30% target counts as met only if equivalent and the savings CI lower bound >= 30%.

### Target train success >= 62.0% (reference minus 0 pp)

| family | config | success | Δ success vs ref [CI] | McNemar p | mean cost | savings vs ref [CI] | equivalent | 30% target |
|---|---|---|---|---|---|---|---|---|
| cdn_only | none reaches target on train | | | | | | | |
| cheap_deadline | `cheap_deadline[s=1.6,d=0.1]` | 62.2% | +0.2 pp [-0.6, +1.0] | 1 | 0.597 | 8.2% [7.0%, 9.4%] | yes | no |
| cheap_first | none reaches target on train | | | | | | | |
| hybrid_all | none reaches target on train | | | | | | | |
| hybrid_aware | `hybrid_aware` | 62.0% | +0.0 pp [+0.0, +0.0] | 1 | 0.650 | 0.0% [0.0%, 0.0%] | yes | no |
| idal | `idal[s=1.6,d=0.1]` | 62.2% | +0.2 pp [-0.6, +1.0] | 1 | 0.598 | 8.0% [6.7%, 9.2%] | yes | no |
| idal_basic | none reaches target on train | | | | | | | |
| lp_mpc | `lp_mpc[s=1.15,d=0.3]` | 62.0% | +0.0 pp [-0.6, +0.6] | 1 | 0.629 | 3.3% [2.5%, 4.1%] | yes | no |
| lp_mpc_nowcast (diagnostic: knows current rates, not deployable) | `lp_mpc_nowcast[s=1.6,d=1.0]` | 63.8% | +1.8 pp [-0.4, +3.8] | 0.122 | 0.572 | 12.0% [10.4%, 13.6%] | yes | no |

### Target train success >= 60.0% (reference minus 2 pp)

| family | config | success | Δ success vs ref [CI] | McNemar p | mean cost | savings vs ref [CI] | equivalent | 30% target |
|---|---|---|---|---|---|---|---|---|
| cdn_only | none reaches target on train | | | | | | | |
| cheap_deadline | `cheap_deadline[s=1.3,d=0.3]` | 60.2% | -1.8 pp [-3.2, -0.6] | 0.0117 | 0.574 | 11.7% [10.3%, 13.2%] | no | no |
| cheap_first | none reaches target on train | | | | | | | |
| hybrid_all | none reaches target on train | | | | | | | |
| hybrid_aware | `hybrid_aware` | 62.0% | +0.0 pp [+0.0, +0.0] | 1 | 0.650 | 0.0% [0.0%, 0.0%] | yes | no |
| idal | `idal[s=1.3,d=0.3]` | 60.4% | -1.6 pp [-2.8, -0.4] | 0.0215 | 0.578 | 11.1% [9.6%, 12.6%] | no | no |
| idal_basic | none reaches target on train | | | | | | | |
| lp_mpc | `lp_mpc[s=1.6,d=1.0]` | 60.6% | -1.4 pp [-3.0, +0.2] | 0.143 | 0.581 | 10.7% [9.3%, 12.0%] | no | no |
| lp_mpc_nowcast (diagnostic: knows current rates, not deployable) | `lp_mpc_nowcast[s=1.3,d=1.0]` | 59.6% | -2.4 pp [-5.0, +0.0] | 0.0807 | 0.559 | 14.0% [12.3%, 15.7%] | no | no |

### Target train success >= 57.0% (reference minus 5 pp)

| family | config | success | Δ success vs ref [CI] | McNemar p | mean cost | savings vs ref [CI] | equivalent | 30% target |
|---|---|---|---|---|---|---|---|---|
| cdn_only | none reaches target on train | | | | | | | |
| cheap_deadline | `cheap_deadline[s=1.0,d=0.3]` | 57.0% | -5.0 pp [-7.0, -3.2] | 4.17e-07 | 0.559 | 14.1% [12.5%, 15.7%] | no | no |
| cheap_first | none reaches target on train | | | | | | | |
| hybrid_all | none reaches target on train | | | | | | | |
| hybrid_aware | `hybrid_aware` | 62.0% | +0.0 pp [+0.0, +0.0] | 1 | 0.650 | 0.0% [0.0%, 0.0%] | yes | no |
| idal | `idal[s=1.15,d=1.0]` | 57.8% | -4.2 pp [-6.0, -2.6] | 9.54e-07 | 0.564 | 13.2% [11.6%, 14.8%] | no | no |
| idal_basic | none reaches target on train | | | | | | | |
| lp_mpc | `lp_mpc[s=1.15,d=1.0]` | 59.2% | -2.8 pp [-4.6, -1.2] | 0.00434 | 0.561 | 13.7% [12.2%, 15.3%] | no | no |
| lp_mpc_nowcast (diagnostic: knows current rates, not deployable) | `lp_mpc_nowcast[s=1.15,d=1.0]` | 56.6% | -5.4 pp [-8.6, -2.6] | 0.00046 | 0.553 | 14.9% [13.2%, 16.6%] | no | no |

### Target train success >= 52.0% (reference minus 10 pp)

| family | config | success | Δ success vs ref [CI] | McNemar p | mean cost | savings vs ref [CI] | equivalent | 30% target |
|---|---|---|---|---|---|---|---|---|
| cdn_only | none reaches target on train | | | | | | | |
| cheap_deadline | `cheap_deadline[s=1.0,d=1.0]` | 55.8% | -6.2 pp [-8.4, -4.2] | 7.92e-09 | 0.553 | 15.0% [13.4%, 16.6%] | no | no |
| cheap_first | none reaches target on train | | | | | | | |
| hybrid_all | `hybrid_all` | 53.2% | -8.8 pp [-11.6, -6.0] | 1.31e-10 | 0.582 | 10.5% [9.3%, 11.9%] | no | no |
| hybrid_aware | `hybrid_aware` | 62.0% | +0.0 pp [+0.0, +0.0] | 1 | 0.650 | 0.0% [0.0%, 0.0%] | yes | no |
| idal | `idal[s=1.0,d=1.0]` | 56.0% | -6.0 pp [-8.2, -4.0] | 1.54e-08 | 0.558 | 14.1% [12.5%, 15.8%] | no | no |
| idal_basic | none reaches target on train | | | | | | | |
| lp_mpc | `lp_mpc[s=1.0,d=1.0]` | 57.6% | -4.4 pp [-6.6, -2.2] | 0.000313 | 0.556 | 14.5% [12.8%, 16.1%] | no | no |
| lp_mpc_nowcast (diagnostic: knows current rates, not deployable) | `lp_mpc_nowcast[s=1.0,d=1.0]` | 54.8% | -7.2 pp [-10.4, -4.2] | 4.82e-06 | 0.547 | 15.9% [14.1%, 17.6%] | no | no |

## IDAL and lp_mpc against the strongest existing competitor at the same target

Strongest existing competitor = cheapest config on train, among cdn_only / hybrid_all / hybrid_aware / cheap_first / cheap_deadline, that reaches the target.

| target | competitor | challenger | Δ success [CI] | McNemar p | savings vs competitor [CI] |
|---|---|---|---|---|---|
| 62.0% | `cheap_deadline[s=1.6,d=0.1]` | `idal[s=1.6,d=0.1]` | +0.0 pp [+0.0, +0.0] | 1 | -0.2% [-0.7%, 0.2%] |
| 62.0% | `cheap_deadline[s=1.6,d=0.1]` | `lp_mpc[s=1.15,d=0.3]` | -0.2 pp [-1.2, +0.8] | 1 | -5.3% [-6.4%, -4.2%] |
| 62.0% | `cheap_deadline[s=1.6,d=0.1]` | `lp_mpc_nowcast[s=1.6,d=1.0]` (diagnostic) | +1.6 pp [-0.4, +3.6] | 0.169 | 4.2% [3.0%, 5.3%] |
| 60.0% | `cheap_deadline[s=1.3,d=0.3]` | `idal[s=1.3,d=0.3]` | +0.2 pp [-0.8, +1.2] | 1 | -0.7% [-1.3%, -0.1%] |
| 60.0% | `cheap_deadline[s=1.3,d=0.3]` | `lp_mpc[s=1.6,d=1.0]` | +0.4 pp [-1.4, +2.2] | 0.824 | -1.2% [-2.1%, -0.3%] |
| 60.0% | `cheap_deadline[s=1.3,d=0.3]` | `lp_mpc_nowcast[s=1.3,d=1.0]` (diagnostic) | -0.6 pp [-3.2, +1.8] | 0.755 | 2.6% [1.6%, 3.6%] |
| 57.0% | `cheap_deadline[s=1.0,d=0.3]` | `idal[s=1.15,d=1.0]` | +0.8 pp [-1.0, +2.6] | 0.503 | -1.0% [-1.9%, -0.3%] |
| 57.0% | `cheap_deadline[s=1.0,d=0.3]` | `lp_mpc[s=1.15,d=1.0]` | +2.2 pp [+0.2, +4.4] | 0.0522 | -0.4% [-1.3%, 0.5%] |
| 57.0% | `cheap_deadline[s=1.0,d=0.3]` | `lp_mpc_nowcast[s=1.15,d=1.0]` (diagnostic) | -0.4 pp [-3.4, +2.8] | 0.901 | 0.9% [-0.1%, 1.9%] |
| 52.0% | `cheap_deadline[s=1.0,d=1.0]` | `idal[s=1.0,d=1.0]` | +0.2 pp [-1.4, +2.0] | 1 | -1.0% [-1.9%, -0.3%] |
| 52.0% | `cheap_deadline[s=1.0,d=1.0]` | `lp_mpc[s=1.0,d=1.0]` | +1.8 pp [+0.0, +3.8] | 0.108 | -0.6% [-1.6%, 0.4%] |
| 52.0% | `cheap_deadline[s=1.0,d=1.0]` | `lp_mpc_nowcast[s=1.0,d=1.0]` (diagnostic) | -1.0 pp [-4.2, +2.2] | 0.62 | 1.0% [-0.0%, 2.0%] |

## Gap between the algorithms and the optimum

On each config's own success set, the optimum (same traces met, others merely completed) costs between the LP lower bound and the best known schedule.

| target | config | mean cost | optimum on same success set (LB – best known) | excess over optimum | share of baseline→LB opportunity captured |
|---|---|---|---|---|---|
| 62.0% | `idal[s=1.6,d=0.1]` | 0.598 | 0.271 – 0.341 | 75.6% – 121.0% | 13.6% |
| 62.0% | `lp_mpc[s=1.15,d=0.3]` | 0.629 | 0.269 – 0.340 | 84.8% – 133.3% | 5.7% |
| 62.0% | `cheap_deadline[s=1.6,d=0.1]` | 0.597 | 0.271 – 0.341 | 75.2% – 120.5% | 13.9% |
| 62.0% | `lp_mpc_nowcast[s=1.6,d=1.0]` (diagnostic) | 0.572 | 0.279 – 0.347 | 64.7% – 105.3% | 20.5% |
| 60.0% | `idal[s=1.3,d=0.3]` | 0.578 | 0.265 – 0.338 | 70.8% – 117.8% | 19.0% |
| 60.0% | `lp_mpc[s=1.6,d=1.0]` | 0.581 | 0.268 – 0.340 | 71.0% – 116.8% | 18.2% |
| 60.0% | `cheap_deadline[s=1.3,d=0.3]` | 0.574 | 0.265 – 0.338 | 69.8% – 116.6% | 20.0% |
| 60.0% | `lp_mpc_nowcast[s=1.3,d=1.0]` (diagnostic) | 0.559 | 0.265 – 0.338 | 65.5% – 110.8% | 23.9% |
| 57.0% | `idal[s=1.15,d=1.0]` | 0.564 | 0.258 – 0.332 | 70.1% – 119.0% | 22.6% |
| 57.0% | `lp_mpc[s=1.15,d=1.0]` | 0.561 | 0.262 – 0.333 | 68.2% – 114.2% | 23.5% |
| 57.0% | `cheap_deadline[s=1.0,d=0.3]` | 0.559 | 0.256 – 0.331 | 68.8% – 118.5% | 24.1% |
| 57.0% | `lp_mpc_nowcast[s=1.15,d=1.0]` (diagnostic) | 0.553 | 0.261 – 0.336 | 64.8% – 111.8% | 25.5% |
| 52.0% | `idal[s=1.0,d=1.0]` | 0.558 | 0.253 – 0.328 | 70.0% – 120.7% | 24.2% |
| 52.0% | `lp_mpc[s=1.0,d=1.0]` | 0.556 | 0.258 – 0.333 | 67.1% – 115.8% | 24.8% |
| 52.0% | `cheap_deadline[s=1.0,d=1.0]` | 0.553 | 0.254 – 0.329 | 68.0% – 117.7% | 25.7% |
| 52.0% | `lp_mpc_nowcast[s=1.0,d=1.0]` (diagnostic) | 0.547 | 0.257 – 0.332 | 64.6% – 112.4% | 27.1% |

## Where the opportunity is

Per trace where the reference met the deadline: headroom = reference cost - optimum (bracketed by the LB and best known). "Meaningful" = best-known headroom >= 10% of the reference cost on that trace.

**deadline slack**

| bin | traces | headroom vs optimum (LB–best known) | meaningful | IDAL capture* |
|---|---|---|---|---|
| 1.5-3 | 124 | 33.8%–41.0% | 88% | 9% |
| <1.5 | 17 | 16.6%–19.5% | 59% | -11% |
| >=3 | 169 | 56.6%–59.4% | 98% | 35% |

**shared bottleneck**

| bin | traces | headroom vs optimum (LB–best known) | meaningful | IDAL capture* |
|---|---|---|---|---|
| loose (>=0.7) | 73 | 47.0%–50.1% | 92% | 32% |
| none | 183 | 43.4%–48.1% | 92% | 20% |
| tight (<0.7) | 54 | 49.5%–55.4% | 91% | 15% |

**congestion (share of time)**

| bin | traces | headroom vs optimum (LB–best known) | meaningful | IDAL capture* |
|---|---|---|---|---|
| <=30% | 55 | 48.6%–52.6% | 93% | 29% |
| >30% | 44 | 39.3%–43.7% | 91% | 20% |
| none | 211 | 45.7%–50.4% | 91% | 21% |

**cheap-source outage time**

| bin | traces | headroom vs optimum (LB–best known) | meaningful | IDAL capture* |
|---|---|---|---|---|
| 5-20% | 105 | 47.2%–52.0% | 94% | 22% |
| <5% | 138 | 48.4%–52.8% | 94% | 21% |
| >=20% | 67 | 36.0%–40.5% | 82% | 25% |

**edge price**

| bin | traces | headroom vs optimum (LB–best known) | meaningful | IDAL capture* |
|---|---|---|---|---|
| 0.25-0.45 | 105 | 43.7%–48.6% | 90% | 23% |
| <0.25 | 100 | 53.6%–56.6% | 95% | 28% |
| >=0.45 | 105 | 39.1%–44.7% | 90% | 16% |

**peer content coverage**

| bin | traces | headroom vs optimum (LB–best known) | meaningful | IDAL capture* |
|---|---|---|---|---|
| 50-80% | 98 | 42.6%–46.3% | 94% | 22% |
| <50% | 15 | 26.4%–29.7% | 73% | -11% |
| >=80% | 197 | 48.1%–53.1% | 92% | 25% |

**cheap capacity share**

| bin | traces | headroom vs optimum (LB–best known) | meaningful | IDAL capture* |
|---|---|---|---|---|
| 50-70% | 143 | 47.6%–52.0% | 92% | 24% |
| <50% | 134 | 43.0%–48.0% | 91% | 20% |
| >=70% | 33 | 44.6%–48.1% | 91% | 21% |

**file size**

| bin | traces | headroom vs optimum (LB–best known) | meaningful | IDAL capture* |
|---|---|---|---|---|
| 16-32 MiB | 126 | 42.2%–46.8% | 91% | 28% |
| 2-4 MiB | 130 | 47.9%–51.3% | 90% | 17% |
| 8 MiB | 54 | 46.4%–53.3% | 96% | 22% |

**connections**

| bin | traces | headroom vs optimum (LB–best known) | meaningful | IDAL capture* |
|---|---|---|---|---|
| multiple | 198 | 46.0%–52.5% | 91% | 15% |
| single | 112 | 44.1%–45.2% | 92% | 36% |

**peer departure**

| bin | traces | headroom vs optimum (LB–best known) | meaningful | IDAL capture* |
|---|---|---|---|---|
| >=1 peer | 119 | 44.6%–48.4% | 87% | 27% |
| none | 191 | 45.8%–50.8% | 94% | 19% |

*IDAL capture: mean per-trace share of (reference − LB) that `idal[s=1.6,d=0.1]` saved, on traces both met.

![frontier](frontier.svg)

