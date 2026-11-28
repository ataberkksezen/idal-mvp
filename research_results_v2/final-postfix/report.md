# IDAL v2 study — final-postfix split

Selections made on train. Baseline: `hybrid_aware`. Costs normalised (CDN-only with no waste = 1.0). 95% CIs: Wilson for rates, paired bootstrap (2000 resamples) otherwise.

## All traces (1640 traces)

**Maximum feasible deadline reliability**

| quantity | rate | 95% CI |
|---|---|---|
| upper bound (fluid LP feasible) | 78.2% | 76.1%–80.1% |
| lower bound (feasible schedule known) | 72.4% | 70.2%–74.5% |
| exact, exact-class subset (421 traces) | 72.4% | 68.0%–76.5% |
| baseline `hybrid_aware` | 64.8% | 62.4%–67.0% |

**Cost-savings ceiling at the baseline's reliability** (baseline success 64.8%, mean cost 0.763; the oracle meets exactly the traces the baseline meets)

| bound | savings vs baseline | 95% CI |
|---|---|---|
| LP lower bound (no schedule can save more) | 53.7% | 52.2%–55.2% |
| best known clairvoyant schedule (certainly achievable with perfect foresight) | 41.7% | 40.3%–43.2% |
| hindsight portfolio of deployable configs (diagnostic) | 37.1% | 35.6%–38.5% |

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
| oracle lower bound (no schedule is faster) | 29.5% | 49.3% |
| fastest known schedule | 10.0% | 22.4% |
| fastest deployable config `cheap_deadline[s=1.3,d=0.1,probe]` | 0.0% | 5.5% |

**Equivalent-reliability comparisons** (configs chosen on train; equivalent = success-difference CI lower bound >= -2 pp)

| target | family | config | success | success on feasible traces | Δ success vs baseline [CI] | McNemar p | savings vs baseline [CI] | savings vs strongest conventional [CI] | equivalent | 30% target |
|---|---|---|---|---|---|---|---|---|---|---|
| -0 pp | _best_deployable | `lp_mpc[s=1.3,d=1.0,probe]` | 67.0% | 92.5% | +2.3 [+1.4, +3.1] | 1.2e-07 | 9.5% [8.4%, 10.6%] | 2.4% [2.0%, 2.9%] | yes | no |
| -0 pp | cheap_deadline | `cheap_deadline[s=1.3,d=0.1,probe]` | 66.0% | 91.2% | +1.3 [+0.5, +2.1] | 0.0015 | 7.2% [6.2%, 8.3%] | 0.0% [0.0%, 0.0%] | yes | no |
| -0 pp | hybrid_aware | `hybrid_aware[conn1]` | 65.1% | 89.9% | +0.4 [-0.4, +1.2] | 0.45 | 1.1% [0.7%, 1.5%] | -6.6% [-7.9%, -5.4%] | yes | no |
| -0 pp | lp_mpc | `lp_mpc[s=1.3,d=1.0,probe]` | 67.0% | 92.5% | +2.3 [+1.4, +3.1] | 1.2e-07 | 9.5% [8.4%, 10.6%] | 2.4% [2.0%, 2.9%] | yes | no |
| -0 pp | lp_mpc_nowcast (diagnostic) | `lp_mpc_nowcast[s=1.6,d=1.0]` | 66.4% | 91.7% | +1.6 [+0.6, +2.7] | 0.0024 | 9.7% [8.6%, 10.7%] | 2.6% [1.6%, 3.6%] | yes | no |
| -0 pp | robust_mpc | `robust_mpc[z=0.5,s=1.0]` | 66.3% | 91.6% | +1.6 [+0.8, +2.4] | 0.00031 | 6.7% [5.8%, 7.5%] | -0.6% [-1.7%, 0.5%] | yes | no |
| -2 pp | _best_deployable | `lp_mpc[s=1.3,d=1.0]` | 63.4% | 87.5% | -1.4 [-2.3, -0.5] | 0.0014 | 11.0% [10.0%, 11.9%] | 1.8% [1.3%, 2.4%] | no | no |
| -2 pp | chance | `chance[q=0.99,s=1.3,probe]` | 65.9% | 90.9% | +1.1 [+0.1, +2.0] | 0.03 | 10.2% [9.0%, 11.3%] | 0.9% [-0.1%, 1.9%] | yes | no |
| -2 pp | cheap_deadline | `cheap_deadline[s=1.3,d=0.3]` | 63.0% | 87.0% | -1.8 [-2.5, -1.0] | 2.4e-06 | 9.3% [8.5%, 10.2%] | 0.0% [0.0%, 0.0%] | no | no |
| -2 pp | hybrid_aware | `hybrid_aware[conn1]` | 65.1% | 89.9% | +0.4 [-0.4, +1.2] | 0.45 | 1.1% [0.7%, 1.5%] | -9.1% [-10.2%, -8.0%] | yes | no |
| -2 pp | idal | `idal[s=1.3,d=0.3]` | 62.7% | 86.6% | -2.0 [-2.8, -1.3] | 1e-07 | 10.2% [9.3%, 11.2%] | 0.9% [0.5%, 1.4%] | no | no |
| -2 pp | lp_mpc | `lp_mpc[s=1.3,d=1.0]` | 63.4% | 87.5% | -1.4 [-2.3, -0.5] | 0.0014 | 11.0% [10.0%, 11.9%] | 1.8% [1.3%, 2.4%] | no | no |
| -2 pp | lp_mpc_nowcast (diagnostic) | `lp_mpc_nowcast[s=1.3,d=1.0]` | 64.3% | 88.8% | -0.4 [-1.6, +0.7] | 0.54 | 10.8% [9.8%, 11.9%] | 1.6% [0.8%, 2.5%] | yes | no |
| -2 pp | mpc_holt | `mpc_holt[s=1.3]` | 63.0% | 87.0% | -1.8 [-2.7, -0.9] | 0.00015 | 9.2% [8.3%, 10.1%] | -0.2% [-0.7%, 0.4%] | no | no |
| -2 pp | robust_mpc | `robust_mpc[z=0.5,s=1.0]` | 66.3% | 91.6% | +1.6 [+0.8, +2.4] | 0.00031 | 6.7% [5.8%, 7.5%] | -2.9% [-3.8%, -2.1%] | yes | no |
| -5 pp | _best_deployable | `lp_mpc[s=1.3,d=1.0,conn1]` | 62.0% | 85.6% | -2.7 [-3.8, -1.7] | 2.4e-07 | 13.5% [12.5%, 14.5%] | 3.6% [2.9%, 4.5%] | no | no |
| -5 pp | chance | `chance[q=0.99]` | 61.1% | 84.3% | -3.7 [-4.7, -2.6] | 2.7e-11 | 11.6% [10.6%, 12.6%] | 1.6% [0.9%, 2.2%] | no | no |
| -5 pp | cheap_deadline | `cheap_deadline[s=1.0,d=0.3]` | 61.1% | 84.3% | -3.7 [-4.6, -2.7] | 5.9e-15 | 10.2% [9.4%, 11.1%] | 0.0% [0.0%, 0.0%] | no | no |
| -5 pp | hybrid_aware | `hybrid_aware[conn1]` | 65.1% | 89.9% | +0.4 [-0.4, +1.2] | 0.45 | 1.1% [0.7%, 1.5%] | -10.1% [-11.3%, -9.1%] | yes | no |
| -5 pp | idal | `idal[s=1.0,d=0.3]` | 60.5% | 83.5% | -4.3 [-5.3, -3.4] | 1.9e-18 | 11.3% [10.3%, 12.2%] | 1.2% [0.7%, 1.7%] | no | no |
| -5 pp | lp_mpc | `lp_mpc[s=1.3,d=1.0,conn1]` | 62.0% | 85.6% | -2.7 [-3.8, -1.7] | 2.4e-07 | 13.5% [12.5%, 14.5%] | 3.6% [2.9%, 4.5%] | no | no |
| -5 pp | lp_mpc_nowcast (diagnostic) | `lp_mpc_nowcast[s=1.0,d=1.0]` | 61.2% | 84.4% | -3.6 [-5.0, -2.3] | 1.8e-06 | 11.9% [10.8%, 13.0%] | 1.9% [1.0%, 2.7%] | no | no |
| -5 pp | mpc_holt | `mpc_holt[s=1.0]` | 60.9% | 84.0% | -3.9 [-5.1, -2.8] | 6.2e-12 | 10.2% [9.4%, 11.1%] | 0.0% [-0.6%, 0.6%] | no | no |
| -5 pp | robust_mpc | `robust_mpc[z=0.5,s=1.0]` | 66.3% | 91.6% | +1.6 [+0.8, +2.4] | 0.00031 | 6.7% [5.8%, 7.5%] | -3.9% [-4.8%, -3.2%] | yes | no |

**Gap to the optimum** (on each config's own success set)

| config | mean cost | optimum (LB – best known) | share of baseline→LB opportunity captured |
|---|---|---|---|
| `lp_mpc[s=1.3,d=1.0,probe]` | 0.690 | 0.360 – 0.450 | 17.7% |
| `robust_mpc[z=0.5,s=1.0]` | 0.712 | 0.357 – 0.448 | 12.4% |
| `cheap_deadline[s=1.3,d=0.1,probe]` | 0.707 | 0.358 – 0.448 | 13.5% |

## Group `final_extended_range` (380 traces)

**Maximum feasible deadline reliability**

| quantity | rate | 95% CI |
|---|---|---|
| upper bound (fluid LP feasible) | 67.1% | 62.2%–71.6% |
| lower bound (feasible schedule known) | 61.6% | 56.6%–66.3% |
| exact, exact-class subset (101 traces) | 60.4% | 50.6%–69.4% |
| baseline `hybrid_aware` | 52.4% | 47.3%–57.3% |

**Cost-savings ceiling at the baseline's reliability** (baseline success 52.4%, mean cost 1.036; the oracle meets exactly the traces the baseline meets)

| bound | savings vs baseline | 95% CI |
|---|---|---|
| LP lower bound (no schedule can save more) | 33.5% | 30.8%–36.1% |
| best known clairvoyant schedule (certainly achievable with perfect foresight) | 26.6% | 23.9%–29.2% |
| hindsight portfolio of deployable configs (diagnostic) | 24.8% | 22.0%–27.4% |

| cost reduction | with perfect foresight |
|---|---|
| 10% | certainly achievable |
| 20% | certainly achievable |
| 30% | possible, not established |
| 40% | ruled out |
| 50% | ruled out |

**Completion time vs baseline** (median per-trace reduction)

| schedule | median time reduction | share of traces >= 30% faster |
|---|---|---|
| oracle lower bound (no schedule is faster) | 29.2% | 48.9% |
| fastest known schedule | 6.2% | 25.5% |
| fastest deployable config `chance[q=0.8,probe]` | 0.0% | 18.2% |

**Equivalent-reliability comparisons** (configs chosen on train; equivalent = success-difference CI lower bound >= -2 pp)

| target | family | config | success | success on feasible traces | Δ success vs baseline [CI] | McNemar p | savings vs baseline [CI] | savings vs strongest conventional [CI] | equivalent | 30% target |
|---|---|---|---|---|---|---|---|---|---|---|
| -0 pp | _best_deployable | `lp_mpc[s=1.3,d=1.0,probe]` | 58.2% | 94.4% | +5.8 [+3.4, +8.4] | 1e-05 | 7.7% [5.0%, 10.3%] | 2.9% [2.1%, 3.7%] | yes | no |
| -0 pp | cheap_deadline | `cheap_deadline[s=1.3,d=0.1,probe]` | 57.1% | 92.7% | +4.7 [+2.4, +7.1] | 0.00012 | 5.0% [2.2%, 7.5%] | 0.0% [0.0%, 0.0%] | yes | no |
| -0 pp | lp_mpc | `lp_mpc[s=1.3,d=1.0,probe]` | 58.2% | 94.4% | +5.8 [+3.4, +8.4] | 1e-05 | 7.7% [5.0%, 10.3%] | 2.9% [2.1%, 3.7%] | yes | no |
| -0 pp | lp_mpc_nowcast (diagnostic) | `lp_mpc_nowcast[s=1.6,d=1.0]` | 55.8% | 90.6% | +3.4 [+0.8, +6.3] | 0.019 | 5.1% [2.8%, 7.1%] | 0.1% [-2.6%, 2.8%] | yes | no |
| -0 pp | robust_mpc | `robust_mpc[z=0.5,s=1.0]` | 54.7% | 88.9% | +2.4 [+0.8, +4.2] | 0.012 | 3.7% [2.2%, 5.1%] | -1.4% [-4.4%, 1.5%] | yes | no |
| -2 pp | _best_deployable | `lp_mpc[s=1.3,d=1.0]` | 52.6% | 85.5% | +0.3 [-0.8, +1.3] | 1 | 6.5% [5.1%, 8.1%] | 3.3% [2.4%, 4.2%] | yes | no |
| -2 pp | chance | `chance[q=0.99,s=1.3,probe]` | 57.4% | 93.2% | +5.0 [+2.4, +7.6] | 0.00031 | 6.8% [4.1%, 9.4%] | 3.6% [1.1%, 6.0%] | yes | no |
| -2 pp | cheap_deadline | `cheap_deadline[s=1.3,d=0.3]` | 51.3% | 83.3% | -1.1 [-2.4, +0.0] | 0.22 | 3.4% [2.2%, 4.6%] | 0.0% [0.0%, 0.0%] | no | no |
| -2 pp | idal | `idal[s=1.3,d=0.3]` | 52.1% | 84.6% | -0.3 [-1.3, +0.5] | 1 | 6.3% [4.9%, 7.8%] | 3.1% [2.2%, 3.9%] | yes | no |
| -2 pp | lp_mpc | `lp_mpc[s=1.3,d=1.0]` | 52.6% | 85.5% | +0.3 [-0.8, +1.3] | 1 | 6.5% [5.1%, 8.1%] | 3.3% [2.4%, 4.2%] | yes | no |
| -2 pp | lp_mpc_nowcast (diagnostic) | `lp_mpc_nowcast[s=1.3,d=1.0]` | 55.0% | 89.3% | +2.6 [+0.0, +5.3] | 0.076 | 5.2% [3.0%, 7.3%] | 1.9% [-0.3%, 3.9%] | yes | no |
| -2 pp | robust_mpc | `robust_mpc[z=0.5,s=1.0]` | 54.7% | 88.9% | +2.4 [+0.8, +4.2] | 0.012 | 3.7% [2.2%, 5.1%] | 0.3% [-1.6%, 2.2%] | yes | no |
| -5 pp | _best_deployable | `lp_mpc[s=1.3,d=1.0,conn1]` | 52.6% | 85.5% | +0.3 [-1.1, +1.6] | 1 | 8.0% [6.5%, 9.4%] | 6.1% [4.6%, 7.8%] | yes | no |
| -5 pp | chance | `chance[q=0.99]` | 51.6% | 83.8% | -0.8 [-2.6, +0.8] | 0.55 | 3.7% [2.5%, 4.9%] | 1.8% [0.9%, 2.7%] | no | no |
| -5 pp | cheap_deadline | `cheap_deadline[s=1.0,d=0.3]` | 51.1% | 82.9% | -1.3 [-2.6, -0.3] | 0.062 | 1.9% [1.2%, 2.7%] | 0.0% [0.0%, 0.0%] | no | no |
| -5 pp | idal | `idal[s=1.0,d=0.3]` | 51.6% | 83.8% | -0.8 [-2.1, +0.3] | 0.38 | 5.1% [3.9%, 6.2%] | 3.2% [2.3%, 4.1%] | no | no |
| -5 pp | lp_mpc | `lp_mpc[s=1.3,d=1.0,conn1]` | 52.6% | 85.5% | +0.3 [-1.1, +1.6] | 1 | 8.0% [6.5%, 9.4%] | 6.1% [4.6%, 7.8%] | yes | no |
| -5 pp | lp_mpc_nowcast (diagnostic) | `lp_mpc_nowcast[s=1.0,d=1.0]` | 53.9% | 87.6% | +1.6 [-1.1, +4.5] | 0.34 | 4.9% [2.7%, 7.0%] | 3.1% [0.9%, 5.0%] | yes | no |
| -5 pp | robust_mpc | `robust_mpc[z=0.5,s=1.0]` | 54.7% | 88.9% | +2.4 [+0.8, +4.2] | 0.012 | 3.7% [2.2%, 5.1%] | 1.8% [0.4%, 3.2%] | yes | no |

**Gap to the optimum** (on each config's own success set)

| config | mean cost | optimum (LB – best known) | share of baseline→LB opportunity captured |
|---|---|---|---|
| `lp_mpc[s=1.3,d=1.0,probe]` | 0.956 | 0.706 – 0.773 | 23.1% |
| `robust_mpc[z=0.5,s=1.0]` | 0.997 | 0.691 – 0.761 | 11.1% |
| `cheap_deadline[s=1.3,d=0.1,probe]` | 0.984 | 0.706 – 0.773 | 14.9% |

## Group `final_heldout_family` (500 traces)

**Maximum feasible deadline reliability**

| quantity | rate | 95% CI |
|---|---|---|
| upper bound (fluid LP feasible) | 81.2% | 77.5%–84.4% |
| lower bound (feasible schedule known) | 74.6% | 70.6%–78.2% |
| exact, exact-class subset (121 traces) | 75.2% | 66.8%–82.0% |
| baseline `hybrid_aware` | 69.2% | 65.0%–73.1% |

**Cost-savings ceiling at the baseline's reliability** (baseline success 69.2%, mean cost 0.694; the oracle meets exactly the traces the baseline meets)

| bound | savings vs baseline | 95% CI |
|---|---|---|
| LP lower bound (no schedule can save more) | 65.6% | 63.3%–67.8% |
| best known clairvoyant schedule (certainly achievable with perfect foresight) | 49.9% | 47.4%–52.4% |
| hindsight portfolio of deployable configs (diagnostic) | 43.0% | 40.6%–45.6% |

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
| oracle lower bound (no schedule is faster) | 28.1% | 47.2% |
| fastest known schedule | 9.7% | 18.6% |
| fastest deployable config `cheap_deadline[s=1.3,d=0.1,probe]` | 0.0% | 0.8% |

**Equivalent-reliability comparisons** (configs chosen on train; equivalent = success-difference CI lower bound >= -2 pp)

| target | family | config | success | success on feasible traces | Δ success vs baseline [CI] | McNemar p | savings vs baseline [CI] | savings vs strongest conventional [CI] | equivalent | 30% target |
|---|---|---|---|---|---|---|---|---|---|---|
| -0 pp | _best_deployable | `lp_mpc[s=1.3,d=1.0,probe]` | 70.6% | 94.6% | +1.4 [+0.2, +2.6] | 0.065 | 10.9% [9.2%, 12.5%] | 2.0% [1.2%, 2.8%] | yes | no |
| -0 pp | cheap_deadline | `cheap_deadline[s=1.3,d=0.1,probe]` | 69.8% | 93.6% | +0.6 [-0.2, +1.6] | 0.38 | 9.0% [7.6%, 10.5%] | 0.0% [0.0%, 0.0%] | yes | no |
| -0 pp | lp_mpc | `lp_mpc[s=1.3,d=1.0,probe]` | 70.6% | 94.6% | +1.4 [+0.2, +2.6] | 0.065 | 10.9% [9.2%, 12.5%] | 2.0% [1.2%, 2.8%] | yes | no |
| -0 pp | lp_mpc_nowcast (diagnostic) | `lp_mpc_nowcast[s=1.6,d=1.0]` | 69.4% | 93.0% | +0.2 [-1.4, +2.0] | 1 | 12.5% [10.8%, 14.4%] | 3.9% [2.8%, 5.0%] | yes | no |
| -0 pp | robust_mpc | `robust_mpc[z=0.5,s=1.0]` | 70.2% | 94.1% | +1.0 [-0.4, +2.6] | 0.3 | 8.9% [7.3%, 10.6%] | -0.1% [-1.2%, 1.1%] | yes | no |
| -2 pp | _best_deployable | `lp_mpc[s=1.3,d=1.0]` | 67.2% | 90.1% | -2.0 [-3.8, -0.2] | 0.052 | 13.6% [11.9%, 15.5%] | 1.3% [0.3%, 2.4%] | no | no |
| -2 pp | chance | `chance[q=0.99,s=1.3,probe]` | 68.6% | 92.0% | -0.6 [-2.2, +1.0] | 0.63 | 12.1% [10.3%, 14.0%] | -0.4% [-1.6%, 0.8%] | no | no |
| -2 pp | cheap_deadline | `cheap_deadline[s=1.3,d=0.3]` | 67.8% | 90.9% | -1.4 [-2.8, -0.2] | 0.065 | 12.4% [10.8%, 14.1%] | 0.0% [0.0%, 0.0%] | no | no |
| -2 pp | idal | `idal[s=1.3,d=0.3]` | 65.6% | 87.9% | -3.6 [-5.4, -2.0] | 4e-05 | 12.9% [11.1%, 14.7%] | 0.5% [-0.2%, 1.3%] | no | no |
| -2 pp | lp_mpc | `lp_mpc[s=1.3,d=1.0]` | 67.2% | 90.1% | -2.0 [-3.8, -0.2] | 0.052 | 13.6% [11.9%, 15.5%] | 1.3% [0.3%, 2.4%] | no | no |
| -2 pp | lp_mpc_nowcast (diagnostic) | `lp_mpc_nowcast[s=1.3,d=1.0]` | 68.0% | 91.2% | -1.2 [-3.0, +0.8] | 0.31 | 13.8% [12.0%, 15.7%] | 1.6% [0.6%, 2.6%] | no | no |
| -2 pp | robust_mpc | `robust_mpc[z=0.5,s=1.0]` | 70.2% | 94.1% | +1.0 [-0.4, +2.6] | 0.3 | 8.9% [7.3%, 10.6%] | -4.0% [-5.1%, -2.8%] | yes | no |
| -5 pp | _best_deployable | `lp_mpc[s=1.3,d=1.0,conn1]` | 64.4% | 86.3% | -4.8 [-7.0, -2.8] | 1.9e-05 | 17.2% [15.2%, 19.2%] | 3.3% [2.0%, 4.8%] | no | no |
| -5 pp | chance | `chance[q=0.99]` | 64.0% | 85.8% | -5.2 [-7.4, -3.0] | 6.2e-06 | 16.3% [14.2%, 18.6%] | 2.4% [1.0%, 3.7%] | no | no |
| -5 pp | cheap_deadline | `cheap_deadline[s=1.0,d=0.3]` | 66.0% | 88.5% | -3.2 [-5.0, -1.6] | 0.0004 | 14.3% [12.5%, 16.1%] | 0.0% [0.0%, 0.0%] | no | no |
| -5 pp | idal | `idal[s=1.0,d=0.3]` | 63.2% | 84.7% | -6.0 [-8.2, -4.0] | 1.5e-08 | 14.8% [12.9%, 16.8%] | 0.6% [-0.3%, 1.5%] | no | no |
| -5 pp | lp_mpc | `lp_mpc[s=1.3,d=1.0,conn1]` | 64.4% | 86.3% | -4.8 [-7.0, -2.8] | 1.9e-05 | 17.2% [15.2%, 19.2%] | 3.3% [2.0%, 4.8%] | no | no |
| -5 pp | lp_mpc_nowcast (diagnostic) | `lp_mpc_nowcast[s=1.0,d=1.0]` | 63.8% | 85.5% | -5.4 [-8.0, -3.0] | 6.6e-05 | 15.6% [13.7%, 17.7%] | 1.6% [0.5%, 2.6%] | no | no |
| -5 pp | robust_mpc | `robust_mpc[z=0.5,s=1.0]` | 70.2% | 94.1% | +1.0 [-0.4, +2.6] | 0.3 | 8.9% [7.3%, 10.6%] | -6.3% [-7.6%, -4.9%] | yes | no |

**Gap to the optimum** (on each config's own success set)

| config | mean cost | optimum (LB – best known) | share of baseline→LB opportunity captured |
|---|---|---|---|
| `lp_mpc[s=1.3,d=1.0,probe]` | 0.619 | 0.243 – 0.352 | 16.6% |
| `robust_mpc[z=0.5,s=1.0]` | 0.632 | 0.244 – 0.353 | 13.6% |
| `cheap_deadline[s=1.3,d=0.1,probe]` | 0.631 | 0.241 – 0.351 | 13.8% |

## Group `final_iid` (760 traces)

**Maximum feasible deadline reliability**

| quantity | rate | 95% CI |
|---|---|---|
| upper bound (fluid LP feasible) | 81.7% | 78.8%–84.3% |
| lower bound (feasible schedule known) | 76.4% | 73.3%–79.3% |
| exact, exact-class subset (199 traces) | 76.9% | 70.6%–82.2% |
| baseline `hybrid_aware` | 68.0% | 64.6%–71.2% |

**Cost-savings ceiling at the baseline's reliability** (baseline success 68.0%, mean cost 0.671; the oracle meets exactly the traces the baseline meets)

| bound | savings vs baseline | 95% CI |
|---|---|---|
| LP lower bound (no schedule can save more) | 61.2% | 59.0%–63.2% |
| best known clairvoyant schedule (certainly achievable with perfect foresight) | 47.8% | 45.5%–49.9% |
| hindsight portfolio of deployable configs (diagnostic) | 42.5% | 40.2%–44.6% |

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
| oracle lower bound (no schedule is faster) | 30.4% | 50.9% |
| fastest known schedule | 11.4% | 23.3% |
| fastest deployable config `chance[q=0.999,s=1.6,probe]` | 0.0% | 2.5% |

**Equivalent-reliability comparisons** (configs chosen on train; equivalent = success-difference CI lower bound >= -2 pp)

| target | family | config | success | success on feasible traces | Δ success vs baseline [CI] | McNemar p | savings vs baseline [CI] | savings vs strongest conventional [CI] | equivalent | 30% target |
|---|---|---|---|---|---|---|---|---|---|---|
| -0 pp | _best_deployable | `lp_mpc[s=1.3,d=1.0,probe]` | 69.1% | 90.4% | +1.1 [+0.1, +2.1] | 0.057 | 9.9% [8.6%, 11.2%] | 2.3% [1.6%, 3.1%] | yes | no |
| -0 pp | cheap_deadline | `cheap_deadline[s=1.3,d=0.1,probe]` | 68.0% | 89.0% | +0.0 [-0.9, +0.9] | 1 | 7.7% [6.6%, 8.9%] | 0.0% [0.0%, 0.0%] | yes | no |
| -0 pp | lp_mpc | `lp_mpc[s=1.3,d=1.0,probe]` | 69.1% | 90.4% | +1.1 [+0.1, +2.1] | 0.057 | 9.9% [8.6%, 11.2%] | 2.3% [1.6%, 3.1%] | yes | no |
| -0 pp | lp_mpc_nowcast (diagnostic) | `lp_mpc_nowcast[s=1.6,d=1.0]` | 69.7% | 91.2% | +1.7 [+0.4, +3.2] | 0.029 | 11.2% [9.7%, 12.8%] | 3.8% [2.7%, 4.8%] | yes | no |
| -0 pp | robust_mpc | `robust_mpc[z=0.5,s=1.0]` | 69.6% | 91.0% | +1.6 [+0.3, +2.9] | 0.023 | 7.4% [6.1%, 8.8%] | -0.3% [-1.3%, 0.8%] | yes | no |
| -2 pp | _best_deployable | `lp_mpc[s=1.3,d=1.0]` | 66.2% | 86.6% | -1.8 [-3.2, -0.8] | 0.0043 | 12.6% [11.1%, 14.2%] | 0.9% [-0.0%, 1.8%] | no | no |
| -2 pp | chance | `chance[q=0.99,s=1.3,probe]` | 68.3% | 89.3% | +0.3 [-0.8, +1.4] | 0.81 | 11.5% [10.1%, 13.0%] | -0.4% [-1.6%, 0.7%] | yes | no |
| -2 pp | cheap_deadline | `cheap_deadline[s=1.3,d=0.3]` | 65.7% | 85.9% | -2.4 [-3.7, -1.3] | 0.00012 | 11.8% [10.5%, 13.2%] | 0.0% [0.0%, 0.0%] | no | no |
| -2 pp | idal | `idal[s=1.3,d=0.3]` | 66.2% | 86.6% | -1.8 [-3.0, -0.8] | 0.0013 | 11.3% [9.9%, 12.8%] | -0.5% [-1.3%, 0.2%] | no | no |
| -2 pp | lp_mpc | `lp_mpc[s=1.3,d=1.0]` | 66.2% | 86.6% | -1.8 [-3.2, -0.8] | 0.0043 | 12.6% [11.1%, 14.2%] | 0.9% [-0.0%, 1.8%] | no | no |
| -2 pp | lp_mpc_nowcast (diagnostic) | `lp_mpc_nowcast[s=1.3,d=1.0]` | 66.6% | 87.1% | -1.4 [-3.3, +0.3] | 0.14 | 13.1% [11.5%, 14.7%] | 1.5% [0.4%, 2.5%] | no | no |
| -2 pp | robust_mpc | `robust_mpc[z=0.5,s=1.0]` | 69.6% | 91.0% | +1.6 [+0.3, +2.9] | 0.023 | 7.4% [6.1%, 8.8%] | -4.9% [-6.2%, -3.7%] | yes | no |
| -5 pp | _best_deployable | `lp_mpc[s=1.3,d=1.0,conn1]` | 65.1% | 85.2% | -2.9 [-4.5, -1.4] | 0.00047 | 15.2% [13.7%, 16.8%] | 1.6% [0.6%, 2.7%] | no | no |
| -5 pp | chance | `chance[q=0.99]` | 63.9% | 83.6% | -4.1 [-5.8, -2.5] | 7.8e-07 | 14.5% [12.9%, 16.3%] | 0.8% [-0.5%, 2.0%] | no | no |
| -5 pp | cheap_deadline | `cheap_deadline[s=1.0,d=0.3]` | 62.9% | 82.3% | -5.1 [-6.8, -3.6] | 2.2e-10 | 13.8% [12.4%, 15.3%] | 0.0% [0.0%, 0.0%] | no | no |
| -5 pp | idal | `idal[s=1.0,d=0.3]` | 63.2% | 82.6% | -4.9 [-6.4, -3.4] | 1.5e-10 | 13.7% [12.1%, 15.3%] | -0.2% [-0.9%, 0.5%] | no | no |
| -5 pp | lp_mpc | `lp_mpc[s=1.3,d=1.0,conn1]` | 65.1% | 85.2% | -2.9 [-4.5, -1.4] | 0.00047 | 15.2% [13.7%, 16.8%] | 1.6% [0.6%, 2.7%] | no | no |
| -5 pp | lp_mpc_nowcast (diagnostic) | `lp_mpc_nowcast[s=1.0,d=1.0]` | 63.0% | 82.4% | -5.0 [-7.2, -2.8] | 2e-05 | 14.8% [13.2%, 16.5%] | 1.1% [0.1%, 2.2%] | no | no |
| -5 pp | robust_mpc | `robust_mpc[z=0.5,s=1.0]` | 69.6% | 91.0% | +1.6 [+0.3, +2.9] | 0.023 | 7.4% [6.1%, 8.8%] | -7.4% [-8.8%, -6.0%] | yes | no |

**Gap to the optimum** (on each config's own success set)

| config | mean cost | optimum (LB – best known) | share of baseline→LB opportunity captured |
|---|---|---|---|
| `lp_mpc[s=1.3,d=1.0,probe]` | 0.605 | 0.264 – 0.352 | 16.2% |
| `robust_mpc[z=0.5,s=1.0]` | 0.621 | 0.265 – 0.354 | 12.2% |
| `cheap_deadline[s=1.3,d=0.1,probe]` | 0.619 | 0.261 – 0.350 | 12.7% |

## Per scenario family

Baseline `hybrid_aware` vs the train-selected best deployable config `lp_mpc[s=1.3,d=1.0,probe]`, and the oracle headroom on traces the baseline meets. Opportunity class: high if mean best-known headroom >= 40%, moderate 20–40%, low < 20%.

| family | traces | baseline success | best-deployable success | best-deployable savings | known-feasible | headroom (best known – LB) | opportunity |
|---|---|---|---|---|---|---|---|
| cdn_gradual_congestion | 100 | 78.0% | 79.0% | 16.5% | 86.0% | 57.4% – 62.1% | high |
| cdn_optimal | 60 | 61.7% | 66.7% | 5.5% | 68.3% | 28.3% – 34.7% | moderate |
| cdn_sudden_congestion | 60 | 63.3% | 66.7% | 13.2% | 75.0% | 48.7% – 51.1% | high |
| cheap_reliable | 60 | 80.0% | 81.7% | 15.3% | 81.7% | 49.7% – 52.4% | high |
| cheap_sudden_congestion | 60 | 48.3% | 53.3% | 7.9% | 56.7% | 35.6% – 42.7% | moderate |
| cheap_unreliable | 60 | 68.3% | 70.0% | 6.8% | 73.3% | 30.5% – 44.2% | moderate |
| correlated_congestion | 60 | 71.7% | 76.7% | 5.8% | 85.0% | 43.2% – 45.3% | high |
| expensive_reliable | 60 | 71.7% | 71.7% | 6.9% | 80.0% | 40.5% – 49.9% | high |
| high_latency | 60 | 68.3% | 71.7% | 12.8% | 80.0% | 53.9% – 57.7% | high |
| impossible_deadline | 60 | 0.0% | 3.3% | 9.3% | 10.0% | — – — | — |
| independent_congestion | 60 | 65.0% | 66.7% | 11.4% | 73.3% | 50.3% – 54.6% | high |
| limited_upload | 60 | 65.0% | 66.7% | 11.0% | 75.0% | 47.0% – 50.8% | high |
| mixed | 60 | 56.7% | 60.0% | 9.5% | 66.7% | 34.4% – 44.3% | moderate |
| multi_failure | 100 | 56.0% | 55.0% | 10.4% | 61.0% | 52.7% – 60.7% | high |
| packet_loss | 60 | 58.3% | 65.0% | 7.2% | 73.3% | 35.1% – 50.5% | moderate |
| partial_availability | 60 | 66.7% | 66.7% | 3.4% | 70.0% | 19.0% – 20.0% | low |
| peer_disconnections | 60 | 83.3% | 83.3% | 7.7% | 86.7% | 36.6% – 41.5% | moderate |
| predictable_congestion | 100 | 72.0% | 74.0% | 8.9% | 77.0% | 48.4% – 53.9% | high |
| rapid_flapping | 100 | 68.0% | 70.0% | 5.5% | 74.0% | 39.7% – 57.2% | moderate |
| receiver_bottleneck | 60 | 66.7% | 70.0% | 11.6% | 78.3% | 56.9% – 61.1% | high |
| stable | 60 | 76.7% | 76.7% | 21.5% | 80.0% | 51.9% – 54.8% | high |
| unavailable_cache | 60 | 61.7% | 65.0% | 5.6% | 70.0% | 32.8% – 39.2% | moderate |
| unpredictable_failures | 60 | 60.0% | 61.7% | 1.9% | 75.0% | 43.7% – 53.2% | high |
| upstream_bottleneck | 100 | 72.0% | 75.0% | 14.9% | 75.0% | 57.0% – 64.3% | high |

## Overhead, wasted traffic and connection reuse

| config | decision time per download (mean / p95 ms) | per decision (µs) | wasted traffic (% of file) | cold connections per download |
|---|---|---|---|---|
| `hybrid_aware` | 1.33 / 7.45 | 15 | 9.4% | 11.7 |
| `lp_mpc[s=1.3,d=1.0,probe]` | 10.38 / 43.12 | 95 | 6.9% | 11.7 |
| `robust_mpc[z=0.5,s=1.0]` | 11.31 / 45.93 | 106 | 9.8% | 11.8 |

| ablation: keep-alive reuse disabled | Δ success | Δ mean cost |
|---|---|---|
| `cheap_deadline[s=1.6,d=0.1]` | -11.6 pp | -0.007 |
| `hybrid_aware` | -11.4 pp | -0.023 |
| `idal[s=1.6,d=0.1]` | -11.8 pp | -0.007 |
| `lp_mpc[s=1.3,d=1.0]` | -12.0 pp | -0.005 |

![frontier](frontier.svg)

