# Iteration 4, download study: final

Savings and J savings are against `hybrid_aware`; J_kappa = normalised cost + kappa x lateness/deadline. Lateness (s) is the mean on missed downloads. "dms" = decision time per download (ms).

## all (2040 traces)

| method | success [95% CI] | diff (pp) [95% CI] | cost | savings [95% CI] | J0.5 savings [95% CI] | J2 savings | late (s) | waste | dms |
|---|---|---|---|---|---|---|---|---|---|
| `cdn_only` | 51.3% [49.2%, 53.5%] | -14.6 [-16.5, -12.8] | 1.012 | -39.5% [-41.6%, -37.5%] | -62.2% [-66.4%, -58.0%] | -96.4% | 4.29 | 0.4% | 0.9 |
| `hybrid_all` | 53.9% [51.8%, 56.1%] | -12.0 [-13.5, -10.4] | 0.619 | 14.7% [13.7%, 15.8%] | -10.9% [-15.3%, -6.9%] | -49.6% | 1.95 | 2.8% | 0.9 |
| `hybrid_aware` | 65.9% [63.8%, 67.9%] | +0.0 [+0.0, +0.0] | 0.726 | 0.0% [0.0%, 0.0%] | 0.0% [0.0%, 0.0%] | 0.0% | 1.70 | 9.0% | 2.0 |
| `hybrid_aware+giveup` | 65.9% [63.8%, 67.9%] | +0.0 [+0.0, +0.0] | 0.690 | 4.9% [4.2%, 5.6%] | -18.4% [-22.1%, -15.1%] | -53.5% | 3.62 | 8.3% | 1.9 |
| `cheap_deadline` | 67.3% [65.2%, 69.3%] | +1.4 [+0.7, +2.1] | 0.666 | 8.2% [7.3%, 9.1%] | 8.7% [7.6%, 9.9%] | 9.4% | 1.74 | 7.3% | 2.9 |
| `cheap_deadline+giveup` | 67.3% [65.2%, 69.3%] | +1.4 [+0.7, +2.1] | 0.638 | 12.1% [11.1%, 13.0%] | -6.9% [-10.0%, -3.9%] | -35.4% | 3.69 | 6.9% | 2.7 |
| `lp_mpc` | 67.4% [65.3%, 69.4%] | +1.5 [+0.8, +2.3] | 0.648 | 10.8% [9.8%, 11.7%] | 10.8% [9.7%, 12.0%] | 10.9% | 1.74 | 7.0% | 14.7 |
| `lp_mpc+giveup` | 67.4% [65.3%, 69.4%] | +1.5 [+0.8, +2.3] | 0.620 | 14.6% [13.6%, 15.6%] | -4.2% [-7.4%, -1.4%] | -32.7% | 3.68 | 6.6% | 13.8 |
| `idal` | 64.5% [62.4%, 66.6%] | -1.4 [-2.1, -0.7] | 0.643 | 11.4% [10.6%, 12.3%] | 8.4% [7.6%, 9.3%] | 3.9% | 1.65 | 9.2% | 6.2 |
| `idal+giveup` | 64.5% [62.4%, 66.6%] | -1.4 [-2.1, -0.7] | 0.606 | 16.5% [15.5%, 17.5%] | -10.3% [-14.4%, -6.7%] | -50.7% | 3.54 | 8.6% | 6.3 |
| `risk_switch_v3` | 67.0% [64.9%, 69.0%] | +1.1 [+0.3, +2.0] | 0.608 | 16.3% [15.3%, 17.4%] | -5.1% [-8.5%, -2.1%] | -37.3% | 3.84 | 6.9% | 15.8 |
| `rule_plain[k=0.0]` | 66.5% [64.4%, 68.5%] | +0.6 [-0.2, +1.5] | 0.610 | 16.0% [14.9%, 17.0%] | -7.1% [-10.5%, -4.1%] | -41.8% | 4.06 | 6.6% | 14.9 |
| `rule_forecast[k=0.0]` | 66.5% [64.4%, 68.5%] | +0.6 [-0.2, +1.5] | 0.605 | 16.6% [15.6%, 17.7%] | -8.0% [-11.5%, -4.9%] | -45.1% | 4.22 | 6.7% | 15.1 |
| `rule_plain[k=0.5]` | 66.6% [64.5%, 68.6%] | +0.7 [-0.1, +1.5] | 0.648 | 10.7% [9.7%, 11.6%] | 10.7% [9.5%, 11.9%] | 10.6% | 1.70 | 7.0% | 14.0 |
| `rule_forecast[k=0.5]` | 66.9% [64.8%, 68.9%] | +1.0 [+0.1, +1.9] | 0.649 | 10.6% [9.6%, 11.5%] | 10.6% [9.4%, 11.8%] | 10.7% | 1.71 | 7.0% | 13.6 |
| `rule_plain[k=2.0]` | 66.6% [64.5%, 68.6%] | +0.7 [-0.1, +1.5] | 0.648 | 10.7% [9.7%, 11.6%] | 10.7% [9.5%, 11.9%] | 10.6% | 1.70 | 7.0% | 14.1 |
| `rule_forecast[k=2.0]` | 66.9% [64.8%, 68.9%] | +1.0 [+0.1, +1.9] | 0.649 | 10.6% [9.6%, 11.5%] | 10.6% [9.4%, 11.8%] | 10.7% | 1.71 | 7.0% | 13.5 |
| `ml[k=0.0]` | 66.6% [64.5%, 68.6%] | +0.7 [-0.2, +1.6] | 0.624 | 14.0% [13.0%, 15.0%] | 0.0% [-2.5%, 2.3%] | -21.1% | 3.29 | 6.4% | 20.7 |
| `ml[k=0.5]` | 66.5% [64.4%, 68.5%] | +0.6 [-0.2, +1.5] | 0.640 | 11.8% [10.8%, 12.8%] | 11.4% [10.2%, 12.6%] | 10.7% | 1.75 | 6.6% | 20.5 |
| `ml[k=2.0]` | 66.4% [64.3%, 68.4%] | +0.5 [-0.4, +1.4] | 0.640 | 11.9% [10.9%, 12.9%] | 11.7% [10.5%, 12.9%] | 11.4% | 1.72 | 6.6% | 20.9 |
| `hindsight_fixed` | 69.9% [67.8%, 71.8%] | +4.0 [+3.1, +4.8] | 0.602 | 17.0% [15.9%, 18.0%] | 16.2% [15.0%, 17.4%] | 15.0% | 1.88 | 4.9% | 15.3 |
| `hindsight_switching` | 69.8% [67.7%, 71.7%] | +3.9 [+3.0, +4.8] | 0.607 | 16.3% [15.3%, 17.3%] | 16.5% [15.3%, 17.7%] | 16.8% | 1.78 | 5.1% | 13.9 |

| comparison | metric | difference [95% CI] | success diff (pp) [95% CI] |
|---|---|---|---|
| CPA rule vs strongest competitor: `rule_plain[k=0.0]` vs `lp_mpc+giveup` | J0.0 savings | 1.5% [1.2%, 1.9%] | -0.9 [-1.3, -0.5] |
| statistical forecast vs plain estimates: `rule_forecast[k=0.0]` vs `rule_plain[k=0.0]` | J0.0 savings | 0.8% [0.5%, 1.0%] | +0.0 [-0.3, +0.3] |
| ML (Q-model) vs CPA rule: `ml[k=0.0]` vs `rule_plain[k=0.0]` | J0.0 savings | -2.3% [-2.8%, -1.8%] | +0.0 [-0.6, +0.7] |
| ML vs strongest competitor: `ml[k=0.0]` vs `lp_mpc+giveup` | J0.0 savings | -0.7% [-1.1%, -0.2%] | -0.8 [-1.5, -0.2] |
| iteration-3 risk_switch vs strongest competitor: `risk_switch_v3` vs `lp_mpc+giveup` | J0.0 savings | 1.9% [1.6%, 2.3%] | -0.4 [-0.7, -0.1] |
| hindsight switching (foresight) vs strongest competitor: `hindsight_switching` vs `lp_mpc+giveup` | J0.0 savings | 2.0% [1.3%, 2.7%] | +2.4 [+1.7, +3.0] |
| hindsight fixed action (foresight) vs strongest competitor: `hindsight_fixed` vs `lp_mpc+giveup` | J0.0 savings | 2.8% [2.0%, 3.5%] | +2.5 [+1.8, +3.1] |
| CPA rule vs strongest competitor: `rule_plain[k=0.5]` vs `lp_mpc` | J0.5 savings | -0.2% [-0.3%, -0.0%] | -0.8 [-1.2, -0.5] |
| statistical forecast vs plain estimates: `rule_forecast[k=0.5]` vs `rule_plain[k=0.5]` | J0.5 savings | -0.0% [-0.1%, 0.0%] | +0.3 [+0.0, +0.6] |
| ML (Q-model) vs CPA rule: `ml[k=0.5]` vs `rule_plain[k=0.5]` | J0.5 savings | 0.8% [0.5%, 1.1%] | -0.0 [-0.7, +0.6] |
| ML vs strongest competitor: `ml[k=0.5]` vs `lp_mpc` | J0.5 savings | 0.6% [0.3%, 0.9%] | -0.9 [-1.4, -0.3] |
| iteration-3 risk_switch vs strongest competitor: `risk_switch_v3` vs `lp_mpc` | J0.5 savings | -17.8% [-21.0%, -15.0%] | -0.4 [-0.7, -0.1] |
| hindsight switching (foresight) vs strongest competitor: `hindsight_switching` vs `lp_mpc` | J0.5 savings | 6.4% [5.9%, 6.8%] | +2.4 [+1.7, +3.0] |
| hindsight fixed action (foresight) vs strongest competitor: `hindsight_fixed` vs `lp_mpc` | J0.5 savings | 6.0% [5.6%, 6.5%] | +2.5 [+1.8, +3.1] |
| CPA rule vs strongest competitor: `rule_plain[k=2.0]` vs `lp_mpc` | J2.0 savings | -0.3% [-0.5%, -0.2%] | -0.8 [-1.2, -0.5] |
| statistical forecast vs plain estimates: `rule_forecast[k=2.0]` vs `rule_plain[k=2.0]` | J2.0 savings | 0.1% [-0.0%, 0.2%] | +0.3 [+0.0, +0.6] |
| ML (Q-model) vs CPA rule: `ml[k=2.0]` vs `rule_plain[k=2.0]` | J2.0 savings | 0.9% [0.4%, 1.4%] | -0.2 [-0.9, +0.5] |
| ML vs strongest competitor: `ml[k=2.0]` vs `lp_mpc` | J2.0 savings | 0.6% [0.1%, 1.1%] | -1.0 [-1.7, -0.4] |
| iteration-3 risk_switch vs strongest competitor: `risk_switch_v3` vs `lp_mpc` | J2.0 savings | -54.1% [-62.0%, -47.2%] | -0.4 [-0.7, -0.1] |
| hindsight switching (foresight) vs strongest competitor: `hindsight_switching` vs `lp_mpc` | J2.0 savings | 6.6% [5.9%, 7.2%] | +2.4 [+1.7, +3.0] |
| hindsight fixed action (foresight) vs strongest competitor: `hindsight_fixed` vs `lp_mpc` | J2.0 savings | 4.6% [3.9%, 5.4%] | +2.5 [+1.8, +3.1] |
| give-up rule on lp_mpc: `lp_mpc+giveup` vs `lp_mpc` | J0.0 savings | 4.3% [3.8%, 4.8%] | +0.0 [+0.0, +0.0] |
| give-up rule on hybrid_aware: `hybrid_aware+giveup` vs `hybrid_aware` | J0.0 savings | 4.9% [4.2%, 5.6%] | +0.0 [+0.0, +0.0] |

Cost ceiling at the baseline's per-trace outcome, fluid LP lower bound (no schedule, any chunking, saves more): 56.1% [54.8%, 57.5%]

Cost ceiling at the baseline's per-trace outcome, best known schedule (foresight): 40.3% [39.1%, 41.6%]

## final_extended_range (380 traces)

| method | success [95% CI] | diff (pp) [95% CI] | cost | savings [95% CI] | J0.5 savings [95% CI] | J2 savings | late (s) | waste | dms |
|---|---|---|---|---|---|---|---|---|---|
| `cdn_only` | 48.7% [43.7%, 53.7%] | +0.8 [-2.4, +3.9] | 1.057 | -3.6% [-6.9%, -0.4%] | -39.2% [-49.5%, -29.9%] | -74.1% | 12.01 | 1.0% | 2.7 |
| `hybrid_all` | 45.3% [40.3%, 50.3%] | -2.6 [-4.2, -1.3] | 0.891 | 12.6% [9.9%, 15.5%] | -13.0% [-21.3%, -5.5%] | -38.2% | 4.21 | 3.5% | 2.8 |
| `hybrid_aware` | 47.9% [42.9%, 52.9%] | +0.0 [+0.0, +0.0] | 1.020 | 0.0% [0.0%, 0.0%] | 0.0% [0.0%, 0.0%] | 0.0% | 3.88 | 12.3% | 5.0 |
| `hybrid_aware+giveup` | 47.9% [42.9%, 52.9%] | +0.0 [+0.0, +0.0] | 0.966 | 5.3% [3.3%, 7.6%] | -34.0% [-44.4%, -25.1%] | -72.6% | 8.01 | 10.5% | 4.9 |
| `cheap_deadline` | 52.4% [47.3%, 57.3%] | +4.5 [+2.4, +6.8] | 0.985 | 3.4% [1.1%, 5.8%] | 8.6% [5.6%, 11.7%] | 13.8% | 4.16 | 3.8% | 7.2 |
| `cheap_deadline+giveup` | 52.4% [47.3%, 57.3%] | +4.5 [+2.4, +6.8] | 0.964 | 5.5% [3.2%, 7.9%] | -17.0% [-26.3%, -9.6%] | -39.1% | 8.51 | 3.7% | 6.7 |
| `lp_mpc` | 52.9% [47.9%, 57.9%] | +5.0 [+2.9, +7.4] | 0.954 | 6.5% [4.1%, 9.0%] | 10.7% [7.6%, 13.7%] | 14.8% | 4.20 | 3.7% | 37.5 |
| `lp_mpc+giveup` | 52.9% [47.9%, 57.9%] | +5.0 [+2.9, +7.4] | 0.932 | 8.6% [6.2%, 11.1%] | -14.3% [-23.4%, -6.8%] | -36.8% | 8.57 | 3.5% | 33.6 |
| `idal` | 47.9% [42.9%, 52.9%] | +0.0 [-1.1, +1.1] | 0.969 | 5.0% [3.8%, 6.3%] | 2.1% [0.9%, 3.2%] | -0.8% | 3.90 | 12.5% | 16.5 |
| `idal+giveup` | 47.9% [42.9%, 52.9%] | +0.0 [-1.1, +1.1] | 0.916 | 10.2% [8.1%, 12.6%] | -31.1% [-41.5%, -22.2%] | -71.7% | 8.00 | 10.6% | 17.2 |
| `risk_switch_v3` | 52.9% [47.9%, 57.9%] | +5.0 [+2.9, +7.4] | 0.927 | 9.1% [6.7%, 11.6%] | -16.5% [-25.8%, -8.8%] | -41.6% | 9.03 | 3.8% | 40.2 |
| `rule_plain[k=0.0]` | 51.6% [46.6%, 56.6%] | +3.7 [+1.3, +6.3] | 0.934 | 8.5% [6.1%, 10.9%] | -18.5% [-27.9%, -10.8%] | -45.1% | 9.14 | 3.6% | 37.0 |
| `rule_forecast[k=0.0]` | 52.1% [47.1%, 57.1%] | +4.2 [+1.8, +6.6] | 0.934 | 8.5% [6.1%, 11.0%] | -18.7% [-28.1%, -10.9%] | -45.4% | 9.28 | 3.6% | 38.0 |
| `rule_plain[k=0.5]` | 51.6% [46.6%, 56.6%] | +3.7 [+1.3, +6.3] | 0.962 | 5.7% [3.4%, 8.3%] | 10.0% [7.0%, 13.1%] | 14.2% | 4.09 | 3.7% | 33.3 |
| `rule_forecast[k=0.5]` | 52.1% [47.1%, 57.1%] | +4.2 [+1.8, +6.6] | 0.961 | 5.8% [3.4%, 8.3%] | 10.1% [7.2%, 13.2%] | 14.4% | 4.13 | 3.7% | 33.5 |
| `rule_plain[k=2.0]` | 51.6% [46.6%, 56.6%] | +3.7 [+1.3, +6.3] | 0.962 | 5.7% [3.4%, 8.3%] | 10.0% [7.0%, 13.1%] | 14.2% | 4.09 | 3.7% | 34.8 |
| `rule_forecast[k=2.0]` | 52.1% [47.1%, 57.1%] | +4.2 [+1.8, +6.6] | 0.961 | 5.8% [3.4%, 8.3%] | 10.1% [7.2%, 13.2%] | 14.4% | 4.13 | 3.7% | 33.0 |
| `ml[k=0.0]` | 52.4% [47.3%, 57.3%] | +4.5 [+2.1, +6.8] | 0.937 | 8.2% [5.8%, 10.7%] | -6.5% [-13.6%, -0.4%] | -20.9% | 7.52 | 3.4% | 46.4 |
| `ml[k=0.5]` | 52.4% [47.3%, 57.3%] | +4.5 [+2.1, +6.8] | 0.951 | 6.8% [4.4%, 9.2%] | 10.7% [7.7%, 13.8%] | 14.6% | 4.18 | 3.5% | 45.9 |
| `ml[k=2.0]` | 52.4% [47.3%, 57.3%] | +4.5 [+2.1, +6.8] | 0.952 | 6.7% [4.3%, 9.1%] | 11.1% [8.1%, 14.1%] | 15.4% | 4.14 | 3.7% | 47.0 |
| `hindsight_fixed` | 53.7% [48.7%, 58.6%] | +5.8 [+3.7, +8.2] | 0.936 | 8.2% [5.8%, 10.7%] | 12.6% [9.7%, 15.6%] | 16.8% | 4.21 | 2.3% | 39.9 |
| `hindsight_switching` | 52.6% [47.6%, 57.6%] | +4.7 [+2.6, +7.1] | 0.941 | 7.7% [5.3%, 10.1%] | 12.8% [9.9%, 15.8%] | 17.9% | 3.99 | 2.6% | 34.8 |

| comparison | metric | difference [95% CI] | success diff (pp) [95% CI] |
|---|---|---|---|
| CPA rule vs strongest competitor: `rule_plain[k=0.0]` vs `lp_mpc+giveup` | J0.0 savings | -0.2% [-0.8%, 0.4%] | -1.3 [-2.6, -0.3] |
| statistical forecast vs plain estimates: `rule_forecast[k=0.0]` vs `rule_plain[k=0.0]` | J0.0 savings | 0.0% [-0.1%, 0.2%] | +0.5 [+0.0, +1.3] |
| ML (Q-model) vs CPA rule: `ml[k=0.0]` vs `rule_plain[k=0.0]` | J0.0 savings | -0.3% [-1.1%, 0.5%] | +0.8 [+0.0, +1.8] |
| ML vs strongest competitor: `ml[k=0.0]` vs `lp_mpc+giveup` | J0.0 savings | -0.5% [-1.0%, -0.0%] | -0.5 [-1.6, +0.5] |
| iteration-3 risk_switch vs strongest competitor: `risk_switch_v3` vs `lp_mpc+giveup` | J0.0 savings | 0.5% [0.2%, 0.9%] | +0.0 [+0.0, +0.0] |
| hindsight switching (foresight) vs strongest competitor: `hindsight_switching` vs `lp_mpc+giveup` | J0.0 savings | -1.0% [-1.7%, -0.3%] | -0.3 [-1.1, +0.5] |
| hindsight fixed action (foresight) vs strongest competitor: `hindsight_fixed` vs `lp_mpc+giveup` | J0.0 savings | -0.5% [-1.2%, 0.2%] | +0.8 [+0.0, +1.8] |
| CPA rule vs strongest competitor: `rule_plain[k=0.5]` vs `lp_mpc` | J0.5 savings | -0.7% [-1.1%, -0.4%] | -1.3 [-2.6, -0.3] |
| statistical forecast vs plain estimates: `rule_forecast[k=0.5]` vs `rule_plain[k=0.5]` | J0.5 savings | 0.1% [-0.0%, 0.3%] | +0.5 [+0.0, +1.3] |
| ML (Q-model) vs CPA rule: `ml[k=0.5]` vs `rule_plain[k=0.5]` | J0.5 savings | 0.8% [0.3%, 1.3%] | +0.8 [+0.0, +1.8] |
| ML vs strongest competitor: `ml[k=0.5]` vs `lp_mpc` | J0.5 savings | 0.1% [-0.2%, 0.4%] | -0.5 [-1.6, +0.5] |
| iteration-3 risk_switch vs strongest competitor: `risk_switch_v3` vs `lp_mpc` | J0.5 savings | -30.4% [-38.9%, -23.6%] | +0.0 [+0.0, +0.0] |
| hindsight switching (foresight) vs strongest competitor: `hindsight_switching` vs `lp_mpc` | J0.5 savings | 2.4% [1.9%, 3.0%] | -0.3 [-1.1, +0.5] |
| hindsight fixed action (foresight) vs strongest competitor: `hindsight_fixed` vs `lp_mpc` | J0.5 savings | 2.1% [1.6%, 2.7%] | +0.8 [+0.0, +1.8] |
| CPA rule vs strongest competitor: `rule_plain[k=2.0]` vs `lp_mpc` | J2.0 savings | -0.6% [-1.1%, -0.3%] | -1.3 [-2.6, -0.3] |
| statistical forecast vs plain estimates: `rule_forecast[k=2.0]` vs `rule_plain[k=2.0]` | J2.0 savings | 0.2% [0.0%, 0.4%] | +0.5 [+0.0, +1.3] |
| ML (Q-model) vs CPA rule: `ml[k=2.0]` vs `rule_plain[k=2.0]` | J2.0 savings | 1.4% [0.7%, 2.1%] | +0.8 [+0.0, +1.8] |
| ML vs strongest competitor: `ml[k=2.0]` vs `lp_mpc` | J2.0 savings | 0.8% [0.2%, 1.4%] | -0.5 [-1.6, +0.5] |
| iteration-3 risk_switch vs strongest competitor: `risk_switch_v3` vs `lp_mpc` | J2.0 savings | -66.2% [-84.0%, -52.8%] | +0.0 [+0.0, +0.0] |
| hindsight switching (foresight) vs strongest competitor: `hindsight_switching` vs `lp_mpc` | J2.0 savings | 3.6% [2.7%, 4.6%] | -0.3 [-1.1, +0.5] |
| hindsight fixed action (foresight) vs strongest competitor: `hindsight_fixed` vs `lp_mpc` | J2.0 savings | 2.4% [1.6%, 3.3%] | +0.8 [+0.0, +1.8] |
| give-up rule on lp_mpc: `lp_mpc+giveup` vs `lp_mpc` | J0.0 savings | 2.3% [1.7%, 3.0%] | +0.0 [+0.0, +0.0] |
| give-up rule on hybrid_aware: `hybrid_aware+giveup` vs `hybrid_aware` | J0.0 savings | 5.3% [3.3%, 7.6%] | +0.0 [+0.0, +0.0] |

Cost ceiling at the baseline's per-trace outcome, fluid LP lower bound (no schedule, any chunking, saves more): 32.4% [29.8%, 35.0%]

Cost ceiling at the baseline's per-trace outcome, best known schedule (foresight): 25.3% [22.6%, 28.1%]

## final_heldout_family (500 traces)

| method | success [95% CI] | diff (pp) [95% CI] | cost | savings [95% CI] | J0.5 savings [95% CI] | J2 savings | late (s) | waste | dms |
|---|---|---|---|---|---|---|---|---|---|
| `cdn_only` | 51.4% [47.0%, 55.8%] | -15.2 [-18.8, -11.8] | 1.005 | -46.4% [-50.2%, -42.8%] | -67.8% [-76.5%, -59.7%] | -105.1% | 2.95 | 0.5% | 0.5 |
| `hybrid_all` | 56.4% [52.0%, 60.7%] | -10.2 [-13.0, -7.4] | 0.587 | 14.4% [12.7%, 16.3%] | -1.8% [-5.4%, 1.3%] | -30.2% | 1.23 | 3.8% | 0.6 |
| `hybrid_aware` | 66.6% [62.4%, 70.6%] | +0.0 [+0.0, +0.0] | 0.686 | 0.0% [0.0%, 0.0%] | 0.0% [0.0%, 0.0%] | 0.0% | 0.95 | 9.4% | 1.5 |
| `hybrid_aware+giveup` | 66.6% [62.4%, 70.6%] | +0.0 [+0.0, +0.0] | 0.651 | 5.1% [4.0%, 6.2%] | -6.8% [-9.0%, -4.7%] | -27.4% | 1.79 | 8.6% | 1.4 |
| `cheap_deadline` | 67.8% [63.6%, 71.7%] | +1.2 [+0.0, +2.6] | 0.620 | 9.6% [8.2%, 11.2%] | 8.2% [6.6%, 9.7%] | 5.7% | 0.98 | 9.2% | 2.1 |
| `cheap_deadline+giveup` | 67.8% [63.6%, 71.7%] | +1.2 [+0.0, +2.6] | 0.589 | 14.2% [12.5%, 15.9%] | 1.5% [-1.2%, 4.3%] | -20.6% | 1.85 | 8.4% | 1.9 |
| `lp_mpc` | 67.2% [63.0%, 71.2%] | +0.6 [-1.0, +2.2] | 0.605 | 11.9% [10.2%, 13.7%] | 10.1% [8.4%, 11.8%] | 6.9% | 0.96 | 9.0% | 10.0 |
| `lp_mpc+giveup` | 67.2% [63.0%, 71.2%] | +0.6 [-1.0, +2.2] | 0.572 | 16.6% [14.8%, 18.4%] | 3.6% [0.9%, 6.6%] | -18.9% | 1.78 | 8.1% | 9.6 |
| `idal` | 64.4% [60.1%, 68.5%] | -2.2 [-3.8, -0.6] | 0.595 | 13.3% [11.5%, 15.1%] | 10.7% [8.9%, 12.6%] | 6.3% | 0.92 | 9.6% | 4.1 |
| `idal+giveup` | 64.4% [60.1%, 68.5%] | -2.2 [-3.8, -0.6] | 0.559 | 18.6% [16.5%, 20.5%] | 3.4% [0.3%, 6.5%] | -23.1% | 1.77 | 8.9% | 3.9 |
| `risk_switch_v3` | 67.0% [62.8%, 71.0%] | +0.4 [-1.2, +2.2] | 0.563 | 18.0% [16.0%, 19.8%] | 4.2% [1.0%, 7.5%] | -19.7% | 1.87 | 8.7% | 11.1 |
| `rule_plain[k=0.0]` | 67.0% [62.8%, 71.0%] | +0.4 [-1.2, +2.0] | 0.561 | 18.2% [16.3%, 20.1%] | 2.1% [-1.2%, 5.7%] | -25.9% | 2.08 | 8.1% | 10.7 |
| `rule_forecast[k=0.0]` | 66.2% [61.9%, 70.2%] | -0.4 [-2.2, +1.4] | 0.553 | 19.4% [17.4%, 21.4%] | 1.2% [-2.5%, 4.9%] | -30.5% | 2.26 | 8.2% | 11.1 |
| `rule_plain[k=0.5]` | 67.0% [62.8%, 71.0%] | +0.4 [-1.2, +2.0] | 0.604 | 12.0% [10.3%, 13.8%] | 10.2% [8.5%, 11.9%] | 6.9% | 0.95 | 8.9% | 10.3 |
| `rule_forecast[k=0.5]` | 67.0% [62.8%, 71.0%] | +0.4 [-1.2, +2.2] | 0.604 | 12.0% [10.2%, 13.8%] | 10.1% [8.5%, 11.9%] | 6.9% | 0.95 | 8.9% | 9.8 |
| `rule_plain[k=2.0]` | 67.0% [62.8%, 71.0%] | +0.4 [-1.2, +2.0] | 0.604 | 12.0% [10.3%, 13.8%] | 10.2% [8.5%, 11.9%] | 6.9% | 0.95 | 8.9% | 10.1 |
| `rule_forecast[k=2.0]` | 67.0% [62.8%, 71.0%] | +0.4 [-1.2, +2.2] | 0.604 | 12.0% [10.2%, 13.8%] | 10.1% [8.5%, 11.9%] | 6.9% | 0.95 | 8.9% | 9.7 |
| `ml[k=0.0]` | 66.2% [61.9%, 70.2%] | -0.4 [-2.2, +1.4] | 0.575 | 16.2% [14.3%, 18.1%] | 5.3% [2.9%, 7.9%] | -13.7% | 1.72 | 8.0% | 16.3 |
| `ml[k=0.5]` | 65.8% [61.5%, 69.8%] | -0.8 [-2.6, +1.0] | 0.592 | 13.7% [12.0%, 15.6%] | 11.1% [9.4%, 12.9%] | 6.6% | 1.00 | 8.4% | 16.4 |
| `ml[k=2.0]` | 66.2% [61.9%, 70.2%] | -0.4 [-2.2, +1.4] | 0.589 | 14.1% [12.4%, 16.0%] | 11.6% [9.9%, 13.5%] | 7.3% | 0.98 | 8.4% | 16.7 |
| `hindsight_fixed` | 71.2% [67.1%, 75.0%] | +4.6 [+2.8, +6.6] | 0.545 | 20.6% [18.6%, 22.8%] | 17.6% [16.0%, 19.5%] | 12.4% | 1.16 | 6.2% | 10.4 |
| `hindsight_switching` | 71.0% [66.9%, 74.8%] | +4.4 [+2.6, +6.4] | 0.551 | 19.8% [17.9%, 21.7%] | 18.1% [16.4%, 19.9%] | 15.1% | 1.03 | 6.3% | 10.8 |

| comparison | metric | difference [95% CI] | success diff (pp) [95% CI] |
|---|---|---|---|
| CPA rule vs strongest competitor: `rule_plain[k=0.0]` vs `lp_mpc+giveup` | J0.0 savings | 2.0% [1.3%, 2.6%] | -0.2 [-0.6, +0.0] |
| statistical forecast vs plain estimates: `rule_forecast[k=0.0]` vs `rule_plain[k=0.0]` | J0.0 savings | 1.5% [0.9%, 2.1%] | -0.8 [-1.8, +0.0] |
| ML (Q-model) vs CPA rule: `ml[k=0.0]` vs `rule_plain[k=0.0]` | J0.0 savings | -2.5% [-3.7%, -1.3%] | -0.8 [-2.4, +0.8] |
| ML vs strongest competitor: `ml[k=0.0]` vs `lp_mpc+giveup` | J0.0 savings | -0.5% [-1.6%, 0.5%] | -1.0 [-2.6, +0.6] |
| iteration-3 risk_switch vs strongest competitor: `risk_switch_v3` vs `lp_mpc+giveup` | J0.0 savings | 1.6% [0.9%, 2.4%] | -0.2 [-0.6, +0.0] |
| hindsight switching (foresight) vs strongest competitor: `hindsight_switching` vs `lp_mpc+giveup` | J0.0 savings | 3.8% [2.3%, 5.4%] | +3.8 [+2.2, +5.6] |
| hindsight fixed action (foresight) vs strongest competitor: `hindsight_fixed` vs `lp_mpc+giveup` | J0.0 savings | 4.8% [3.3%, 6.4%] | +4.0 [+2.4, +5.8] |
| CPA rule vs strongest competitor: `rule_plain[k=0.5]` vs `lp_mpc` | J0.5 savings | 0.1% [0.0%, 0.2%] | -0.2 [-0.6, +0.0] |
| statistical forecast vs plain estimates: `rule_forecast[k=0.5]` vs `rule_plain[k=0.5]` | J0.5 savings | -0.1% [-0.2%, 0.1%] | +0.0 [-0.6, +0.6] |
| ML (Q-model) vs CPA rule: `ml[k=0.5]` vs `rule_plain[k=0.5]` | J0.5 savings | 1.1% [0.3%, 1.8%] | -1.2 [-2.6, +0.2] |
| ML vs strongest competitor: `ml[k=0.5]` vs `lp_mpc` | J0.5 savings | 1.2% [0.4%, 2.0%] | -1.4 [-2.8, +0.0] |
| iteration-3 risk_switch vs strongest competitor: `risk_switch_v3` vs `lp_mpc` | J0.5 savings | -6.5% [-9.6%, -3.7%] | -0.2 [-0.6, +0.0] |
| hindsight switching (foresight) vs strongest competitor: `hindsight_switching` vs `lp_mpc` | J0.5 savings | 8.9% [7.9%, 10.0%] | +3.8 [+2.2, +5.6] |
| hindsight fixed action (foresight) vs strongest competitor: `hindsight_fixed` vs `lp_mpc` | J0.5 savings | 8.4% [7.3%, 9.7%] | +4.0 [+2.4, +5.8] |
| CPA rule vs strongest competitor: `rule_plain[k=2.0]` vs `lp_mpc` | J2.0 savings | 0.1% [0.0%, 0.1%] | -0.2 [-0.6, +0.0] |
| statistical forecast vs plain estimates: `rule_forecast[k=2.0]` vs `rule_plain[k=2.0]` | J2.0 savings | -0.0% [-0.2%, 0.2%] | +0.0 [-0.6, +0.6] |
| ML (Q-model) vs CPA rule: `ml[k=2.0]` vs `rule_plain[k=2.0]` | J2.0 savings | 0.4% [-0.8%, 1.5%] | -0.8 [-2.2, +0.6] |
| ML vs strongest competitor: `ml[k=2.0]` vs `lp_mpc` | J2.0 savings | 0.5% [-0.7%, 1.6%] | -1.0 [-2.4, +0.2] |
| iteration-3 risk_switch vs strongest competitor: `risk_switch_v3` vs `lp_mpc` | J2.0 savings | -28.5% [-37.3%, -20.0%] | -0.2 [-0.6, +0.0] |
| hindsight switching (foresight) vs strongest competitor: `hindsight_switching` vs `lp_mpc` | J2.0 savings | 8.9% [7.3%, 10.8%] | +3.8 [+2.2, +5.6] |
| hindsight fixed action (foresight) vs strongest competitor: `hindsight_fixed` vs `lp_mpc` | J2.0 savings | 6.0% [3.7%, 8.8%] | +4.0 [+2.4, +5.8] |
| give-up rule on lp_mpc: `lp_mpc+giveup` vs `lp_mpc` | J0.0 savings | 5.3% [4.2%, 6.4%] | +0.0 [+0.0, +0.0] |
| give-up rule on hybrid_aware: `hybrid_aware+giveup` vs `hybrid_aware` | J0.0 savings | 5.1% [4.0%, 6.2%] | +0.0 [+0.0, +0.0] |

Cost ceiling at the baseline's per-trace outcome, fluid LP lower bound (no schedule, any chunking, saves more): 67.0% [64.7%, 69.2%]

Cost ceiling at the baseline's per-trace outcome, best known schedule (foresight): 44.9% [42.4%, 47.4%]

## final_iid (760 traces)

| method | success [95% CI] | diff (pp) [95% CI] | cost | savings [95% CI] | J0.5 savings [95% CI] | J2 savings | late (s) | waste | dms |
|---|---|---|---|---|---|---|---|---|---|
| `cdn_only` | 50.3% [46.7%, 53.8%] | -18.3 [-21.4, -15.4] | 1.002 | -50.6% [-53.9%, -47.6%] | -71.5% [-77.5%, -65.8%] | -108.2% | 2.38 | 0.2% | 0.5 |
| `hybrid_all` | 54.6% [51.1%, 58.1%] | -13.9 [-16.7, -11.3] | 0.565 | 15.1% [13.6%, 16.6%] | -14.7% [-26.2%, -7.0%] | -67.3% | 1.45 | 2.9% | 0.5 |
| `hybrid_aware` | 68.6% [65.2%, 71.8%] | +0.0 [+0.0, +0.0] | 0.665 | 0.0% [0.0%, 0.0%] | 0.0% [0.0%, 0.0%] | 0.0% | 0.89 | 8.1% | 1.3 |
| `hybrid_aware+giveup` | 68.6% [65.2%, 71.8%] | +0.0 [+0.0, +0.0] | 0.630 | 5.3% [4.4%, 6.2%] | -16.0% [-20.0%, -12.5%] | -53.5% | 2.18 | 7.8% | 1.3 |
| `cheap_deadline` | 68.9% [65.6%, 72.1%] | +0.4 [-0.7, +1.6] | 0.608 | 8.6% [7.4%, 9.8%] | 7.4% [6.3%, 8.6%] | 5.3% | 0.89 | 8.1% | 1.8 |
| `cheap_deadline+giveup` | 68.9% [65.6%, 72.1%] | +0.4 [-0.7, +1.6] | 0.575 | 13.6% [12.3%, 14.9%] | -8.5% [-12.9%, -4.5%] | -47.4% | 2.17 | 7.8% | 1.7 |
| `lp_mpc` | 69.3% [66.0%, 72.5%] | +0.8 [-0.5, +2.0] | 0.595 | 10.6% [9.2%, 12.0%] | 9.3% [8.1%, 10.7%] | 7.1% | 0.89 | 7.7% | 9.2 |
| `lp_mpc+giveup` | 69.3% [66.0%, 72.5%] | +0.8 [-0.5, +2.0] | 0.562 | 15.5% [14.0%, 17.0%] | -5.6% [-9.8%, -1.8%] | -42.9% | 2.17 | 7.5% | 9.0 |
| `idal` | 67.0% [63.6%, 70.2%] | -1.6 [-2.8, -0.4] | 0.589 | 11.5% [10.0%, 13.0%] | 9.2% [7.8%, 10.5%] | 5.0% | 0.86 | 8.5% | 3.6 |
| `idal+giveup` | 67.0% [63.6%, 70.2%] | -1.6 [-2.8, -0.4] | 0.551 | 17.1% [15.6%, 18.6%] | -8.4% [-13.0%, -4.0%] | -53.3% | 2.18 | 8.2% | 3.6 |
| `risk_switch_v3` | 68.7% [65.3%, 71.9%] | +0.1 [-1.2, +1.4] | 0.548 | 17.6% [15.9%, 19.3%] | -6.5% [-11.0%, -2.3%] | -49.1% | 2.22 | 7.7% | 10.0 |
| `rule_plain[k=0.0]` | 68.0% [64.6%, 71.2%] | -0.5 [-2.0, +0.9] | 0.550 | 17.3% [15.7%, 18.8%] | -8.2% [-12.8%, -4.1%] | -53.2% | 2.42 | 7.4% | 9.5 |
| `rule_forecast[k=0.0]` | 68.2% [64.8%, 71.4%] | -0.4 [-1.7, +0.9] | 0.546 | 17.9% [16.3%, 19.6%] | -10.2% [-14.9%, -5.7%] | -59.7% | 2.64 | 7.5% | 9.3 |
| `rule_plain[k=0.5]` | 68.2% [64.8%, 71.4%] | -0.4 [-1.8, +1.1] | 0.594 | 10.7% [9.3%, 12.1%] | 9.3% [8.1%, 10.6%] | 6.9% | 0.86 | 7.7% | 9.1 |
| `rule_forecast[k=0.5]` | 68.6% [65.2%, 71.8%] | +0.0 [-1.3, +1.3] | 0.595 | 10.5% [9.1%, 12.0%] | 9.2% [7.9%, 10.5%] | 6.9% | 0.87 | 7.7% | 8.6 |
| `rule_plain[k=2.0]` | 68.2% [64.8%, 71.4%] | -0.4 [-1.8, +1.1] | 0.594 | 10.7% [9.3%, 12.1%] | 9.3% [8.1%, 10.6%] | 6.9% | 0.86 | 7.7% | 9.0 |
| `rule_forecast[k=2.0]` | 68.6% [65.2%, 71.8%] | +0.0 [-1.3, +1.3] | 0.595 | 10.5% [9.1%, 12.0%] | 9.2% [7.9%, 10.5%] | 6.9% | 0.87 | 7.7% | 8.6 |
| `ml[k=0.0]` | 68.6% [65.2%, 71.8%] | +0.0 [-1.4, +1.3] | 0.566 | 14.9% [13.4%, 16.4%] | -0.7% [-3.6%, 2.2%] | -28.2% | 1.97 | 7.0% | 14.5 |
| `ml[k=0.5]` | 68.7% [65.3%, 71.9%] | +0.1 [-1.2, +1.4] | 0.586 | 11.9% [10.4%, 13.3%] | 10.2% [8.8%, 11.6%] | 7.3% | 0.94 | 7.1% | 14.2 |
| `ml[k=2.0]` | 68.2% [64.8%, 71.4%] | -0.4 [-1.8, +0.9] | 0.585 | 12.0% [10.5%, 13.5%] | 10.6% [9.2%, 12.0%] | 8.1% | 0.91 | 7.1% | 14.2 |
| `hindsight_fixed` | 72.1% [68.8%, 75.2%] | +3.6 [+2.2, +4.9] | 0.545 | 18.1% [16.5%, 19.7%] | 16.3% [14.8%, 17.9%] | 13.2% | 0.95 | 5.4% | 9.4 |
| `hindsight_switching` | 72.4% [69.1%, 75.4%] | +3.8 [+2.5, +5.3] | 0.551 | 17.1% [15.6%, 18.7%] | 16.3% [14.9%, 17.8%] | 15.0% | 0.90 | 5.5% | 8.6 |

| comparison | metric | difference [95% CI] | success diff (pp) [95% CI] |
|---|---|---|---|
| CPA rule vs strongest competitor: `rule_plain[k=0.0]` vs `lp_mpc+giveup` | J0.0 savings | 2.0% [1.6%, 2.5%] | -1.3 [-2.2, -0.5] |
| statistical forecast vs plain estimates: `rule_forecast[k=0.0]` vs `rule_plain[k=0.0]` | J0.0 savings | 0.8% [0.4%, 1.2%] | +0.1 [-0.4, +0.7] |
| ML (Q-model) vs CPA rule: `ml[k=0.0]` vs `rule_plain[k=0.0]` | J0.0 savings | -2.9% [-3.9%, -2.0%] | +0.5 [-0.7, +1.7] |
| ML vs strongest competitor: `ml[k=0.0]` vs `lp_mpc+giveup` | J0.0 savings | -0.8% [-1.7%, 0.0%] | -0.8 [-1.7, +0.1] |
| iteration-3 risk_switch vs strongest competitor: `risk_switch_v3` vs `lp_mpc+giveup` | J0.0 savings | 2.4% [1.8%, 3.1%] | -0.7 [-1.3, -0.1] |
| hindsight switching (foresight) vs strongest competitor: `hindsight_switching` vs `lp_mpc+giveup` | J0.0 savings | 1.9% [0.5%, 3.3%] | +3.0 [+1.8, +4.2] |
| hindsight fixed action (foresight) vs strongest competitor: `hindsight_fixed` vs `lp_mpc+giveup` | J0.0 savings | 3.0% [1.5%, 4.5%] | +2.8 [+1.7, +4.1] |
| CPA rule vs strongest competitor: `rule_plain[k=0.5]` vs `lp_mpc` | J0.5 savings | -0.0% [-0.2%, 0.1%] | -1.2 [-2.0, -0.5] |
| statistical forecast vs plain estimates: `rule_forecast[k=0.5]` vs `rule_plain[k=0.5]` | J0.5 savings | -0.1% [-0.3%, 0.0%] | +0.4 [+0.0, +0.9] |
| ML (Q-model) vs CPA rule: `ml[k=0.5]` vs `rule_plain[k=0.5]` | J0.5 savings | 1.0% [0.4%, 1.7%] | +0.5 [-0.7, +1.7] |
| ML vs strongest competitor: `ml[k=0.5]` vs `lp_mpc` | J0.5 savings | 1.0% [0.3%, 1.6%] | -0.7 [-1.6, +0.3] |
| iteration-3 risk_switch vs strongest competitor: `risk_switch_v3` vs `lp_mpc` | J0.5 savings | -17.5% [-22.1%, -13.3%] | -0.7 [-1.3, -0.1] |
| hindsight switching (foresight) vs strongest competitor: `hindsight_switching` vs `lp_mpc` | J0.5 savings | 7.7% [7.0%, 8.6%] | +3.0 [+1.8, +4.2] |
| hindsight fixed action (foresight) vs strongest competitor: `hindsight_fixed` vs `lp_mpc` | J0.5 savings | 7.7% [6.8%, 8.6%] | +2.8 [+1.7, +4.1] |
| CPA rule vs strongest competitor: `rule_plain[k=2.0]` vs `lp_mpc` | J2.0 savings | -0.3% [-0.5%, -0.1%] | -1.2 [-2.0, -0.5] |
| statistical forecast vs plain estimates: `rule_forecast[k=2.0]` vs `rule_plain[k=2.0]` | J2.0 savings | 0.0% [-0.1%, 0.2%] | +0.4 [+0.0, +0.9] |
| ML (Q-model) vs CPA rule: `ml[k=2.0]` vs `rule_plain[k=2.0]` | J2.0 savings | 1.3% [0.3%, 2.3%] | +0.0 [-1.3, +1.3] |
| ML vs strongest competitor: `ml[k=2.0]` vs `lp_mpc` | J2.0 savings | 1.0% [0.1%, 2.0%] | -1.2 [-2.4, -0.1] |
| iteration-3 risk_switch vs strongest competitor: `risk_switch_v3` vs `lp_mpc` | J2.0 savings | -60.5% [-73.2%, -49.1%] | -0.7 [-1.3, -0.1] |
| hindsight switching (foresight) vs strongest competitor: `hindsight_switching` vs `lp_mpc` | J2.0 savings | 8.4% [7.3%, 9.6%] | +3.0 [+1.8, +4.2] |
| hindsight fixed action (foresight) vs strongest competitor: `hindsight_fixed` vs `lp_mpc` | J2.0 savings | 6.5% [5.3%, 7.9%] | +2.8 [+1.7, +4.1] |
| give-up rule on lp_mpc: `lp_mpc+giveup` vs `lp_mpc` | J0.0 savings | 5.6% [4.6%, 6.5%] | +0.0 [+0.0, +0.0] |
| give-up rule on hybrid_aware: `hybrid_aware+giveup` vs `hybrid_aware` | J0.0 savings | 5.3% [4.4%, 6.2%] | +0.0 [+0.0, +0.0] |

Cost ceiling at the baseline's per-trace outcome, fluid LP lower bound (no schedule, any chunking, saves more): 62.2% [60.1%, 64.2%]

Cost ceiling at the baseline's per-trace outcome, best known schedule (foresight): 42.9% [40.9%, 44.9%]

## final_real (400 traces)

| method | success [95% CI] | diff (pp) [95% CI] | cost | savings [95% CI] | J0.5 savings [95% CI] | J2 savings | late (s) | waste | dms |
|---|---|---|---|---|---|---|---|---|---|
| `cdn_only` | 55.8% [50.9%, 60.5%] | -21.3 [-25.7, -17.0] | 1.000 | -63.7% [-68.8%, -59.2%] | -83.9% [-91.8%, -76.1%] | -131.6% | 1.70 | 0.0% | 0.5 |
| `hybrid_all` | 57.8% [52.9%, 62.5%] | -19.2 [-23.3, -15.3] | 0.503 | 17.6% [15.5%, 19.7%] | -11.8% [-18.6%, -5.0%] | -81.0% | 1.12 | 0.7% | 0.4 |
| `hybrid_aware` | 77.0% [72.6%, 80.9%] | +0.0 [+0.0, +0.0] | 0.611 | 0.0% [0.0%, 0.0%] | 0.0% [0.0%, 0.0%] | 0.0% | 0.47 | 7.2% | 1.1 |
| `hybrid_aware+giveup` | 77.0% [72.6%, 80.9%] | +0.0 [+0.0, +0.0] | 0.592 | 3.2% [2.3%, 4.1%] | -6.7% [-8.9%, -4.5%] | -30.0% | 1.28 | 6.9% | 1.2 |
| `cheap_deadline` | 77.5% [73.2%, 81.3%] | +0.5 [-0.8, +2.0] | 0.531 | 13.1% [11.1%, 15.2%] | 12.7% [10.7%, 14.8%] | 11.6% | 0.46 | 6.8% | 1.8 |
| `cheap_deadline+giveup` | 77.5% [73.2%, 81.3%] | +0.5 [-0.8, +2.0] | 0.512 | 16.2% [14.1%, 18.3%] | 6.6% [3.3%, 9.9%] | -16.1% | 1.27 | 6.6% | 1.7 |
| `lp_mpc` | 77.8% [73.4%, 81.6%] | +0.7 [-0.7, +2.3] | 0.511 | 16.4% [14.2%, 18.6%] | 15.7% [13.4%, 18.0%] | 14.1% | 0.47 | 6.4% | 9.3 |
| `lp_mpc+giveup` | 77.8% [73.4%, 81.6%] | +0.7 [-0.7, +2.3] | 0.492 | 19.5% [17.3%, 21.7%] | 9.2% [5.7%, 12.7%] | -15.0% | 1.30 | 6.2% | 9.2 |
| `idal` | 75.8% [71.3%, 79.7%] | -1.3 [-2.7, +0.0] | 0.496 | 18.8% [16.5%, 21.2%] | 17.6% [15.3%, 20.0%] | 14.7% | 0.45 | 7.1% | 4.0 |
| `idal+giveup` | 75.8% [71.3%, 79.7%] | -1.3 [-2.7, +0.0] | 0.476 | 22.2% [19.8%, 24.5%] | 10.7% [7.3%, 14.3%] | -16.2% | 1.23 | 7.0% | 3.8 |
| `risk_switch_v3` | 77.2% [72.9%, 81.1%] | +0.2 [-1.2, +1.8] | 0.472 | 22.7% [20.3%, 25.1%] | 9.3% [5.9%, 12.8%] | -22.2% | 1.46 | 6.3% | 9.7 |
| `rule_plain[k=0.0]` | 77.2% [72.9%, 81.1%] | +0.2 [-1.2, +1.8] | 0.477 | 21.9% [19.6%, 24.3%] | 6.9% [2.6%, 11.2%] | -28.5% | 1.74 | 6.0% | 9.2 |
| `rule_forecast[k=0.0]` | 77.5% [73.2%, 81.3%] | +0.5 [-1.0, +2.0] | 0.471 | 22.8% [20.5%, 25.3%] | 6.6% [2.7%, 10.7%] | -31.6% | 1.96 | 6.1% | 9.2 |
| `rule_plain[k=0.5]` | 77.2% [72.9%, 81.1%] | +0.2 [-1.2, +1.8] | 0.509 | 16.7% [14.5%, 19.0%] | 15.9% [13.7%, 18.2%] | 14.0% | 0.46 | 6.3% | 9.4 |
| `rule_forecast[k=0.5]` | 77.5% [73.2%, 81.3%] | +0.5 [-1.0, +2.0] | 0.510 | 16.5% [14.2%, 18.8%] | 15.8% [13.5%, 18.0%] | 14.1% | 0.46 | 6.3% | 8.7 |
| `rule_plain[k=2.0]` | 77.2% [72.9%, 81.1%] | +0.2 [-1.2, +1.8] | 0.509 | 16.7% [14.5%, 19.0%] | 15.9% [13.7%, 18.2%] | 14.0% | 0.46 | 6.3% | 9.1 |
| `rule_forecast[k=2.0]` | 77.5% [73.2%, 81.3%] | +0.5 [-1.0, +2.0] | 0.510 | 16.5% [14.2%, 18.8%] | 15.8% [13.5%, 18.0%] | 14.1% | 0.46 | 6.3% | 9.1 |
| `ml[k=0.0]` | 76.8% [72.4%, 80.6%] | -0.3 [-2.0, +1.5] | 0.497 | 18.6% [16.3%, 21.0%] | 8.3% [4.9%, 11.8%] | -16.1% | 1.31 | 6.0% | 13.5 |
| `ml[k=0.5]` | 76.8% [72.4%, 80.6%] | -0.3 [-2.0, +1.5] | 0.508 | 16.9% [14.5%, 19.2%] | 15.8% [13.4%, 18.2%] | 13.1% | 0.49 | 6.2% | 13.3 |
| `ml[k=2.0]` | 76.5% [72.1%, 80.4%] | -0.5 [-2.2, +1.2] | 0.509 | 16.7% [14.4%, 19.1%] | 15.7% [13.3%, 18.0%] | 13.1% | 0.49 | 6.2% | 14.0 |
| `hindsight_fixed` | 79.2% [75.0%, 82.9%] | +2.2 [+0.5, +4.2] | 0.467 | 23.6% [21.2%, 26.0%] | 21.9% [19.6%, 24.4%] | 18.1% | 0.57 | 5.0% | 9.0 |
| `hindsight_switching` | 79.5% [75.3%, 83.2%] | +2.5 [+0.8, +4.5] | 0.468 | 23.4% [21.1%, 25.7%] | 22.6% [20.3%, 25.0%] | 20.6% | 0.49 | 5.1% | 8.2 |

| comparison | metric | difference [95% CI] | success diff (pp) [95% CI] |
|---|---|---|---|
| CPA rule vs strongest competitor: `rule_plain[k=0.0]` vs `lp_mpc+giveup` | J0.0 savings | 3.0% [2.2%, 3.9%] | -0.5 [-1.3, +0.0] |
| statistical forecast vs plain estimates: `rule_forecast[k=0.0]` vs `rule_plain[k=0.0]` | J0.0 savings | 1.2% [0.4%, 1.9%] | +0.3 [+0.0, +0.8] |
| ML (Q-model) vs CPA rule: `ml[k=0.0]` vs `rule_plain[k=0.0]` | J0.0 savings | -4.2% [-5.7%, -2.8%] | -0.5 [-2.0, +0.8] |
| ML vs strongest competitor: `ml[k=0.0]` vs `lp_mpc+giveup` | J0.0 savings | -1.0% [-2.4%, 0.2%] | -1.0 [-2.2, +0.0] |
| iteration-3 risk_switch vs strongest competitor: `risk_switch_v3` vs `lp_mpc+giveup` | J0.0 savings | 4.0% [2.6%, 5.5%] | -0.5 [-1.2, +0.0] |
| hindsight switching (foresight) vs strongest competitor: `hindsight_switching` vs `lp_mpc+giveup` | J0.0 savings | 4.9% [3.1%, 6.6%] | +1.8 [+0.5, +3.2] |
| hindsight fixed action (foresight) vs strongest competitor: `hindsight_fixed` vs `lp_mpc+giveup` | J0.0 savings | 5.1% [3.0%, 7.1%] | +1.5 [+0.5, +2.8] |
| CPA rule vs strongest competitor: `rule_plain[k=0.5]` vs `lp_mpc` | J0.5 savings | 0.3% [-0.0%, 0.6%] | -0.5 [-1.3, +0.0] |
| statistical forecast vs plain estimates: `rule_forecast[k=0.5]` vs `rule_plain[k=0.5]` | J0.5 savings | -0.2% [-0.5%, 0.1%] | +0.3 [+0.0, +0.8] |
| ML (Q-model) vs CPA rule: `ml[k=0.5]` vs `rule_plain[k=0.5]` | J0.5 savings | -0.2% [-1.2%, 0.7%] | -0.5 [-2.0, +0.8] |
| ML vs strongest competitor: `ml[k=0.5]` vs `lp_mpc` | J0.5 savings | 0.1% [-0.9%, 1.0%] | -1.0 [-2.3, +0.0] |
| iteration-3 risk_switch vs strongest competitor: `risk_switch_v3` vs `lp_mpc` | J0.5 savings | -7.5% [-10.1%, -5.1%] | -0.5 [-1.2, +0.0] |
| hindsight switching (foresight) vs strongest competitor: `hindsight_switching` vs `lp_mpc` | J0.5 savings | 8.2% [7.2%, 9.3%] | +1.8 [+0.5, +3.2] |
| hindsight fixed action (foresight) vs strongest competitor: `hindsight_fixed` vs `lp_mpc` | J0.5 savings | 7.4% [6.3%, 8.5%] | +1.5 [+0.5, +2.8] |
| CPA rule vs strongest competitor: `rule_plain[k=2.0]` vs `lp_mpc` | J2.0 savings | -0.1% [-0.8%, 0.4%] | -0.5 [-1.3, +0.0] |
| statistical forecast vs plain estimates: `rule_forecast[k=2.0]` vs `rule_plain[k=2.0]` | J2.0 savings | 0.1% [-0.3%, 0.7%] | +0.3 [+0.0, +0.8] |
| ML (Q-model) vs CPA rule: `ml[k=2.0]` vs `rule_plain[k=2.0]` | J2.0 savings | -1.0% [-2.3%, 0.2%] | -0.7 [-2.2, +0.5] |
| ML vs strongest competitor: `ml[k=2.0]` vs `lp_mpc` | J2.0 savings | -1.2% [-2.4%, -0.0%] | -1.2 [-2.5, -0.3] |
| iteration-3 risk_switch vs strongest competitor: `risk_switch_v3` vs `lp_mpc` | J2.0 savings | -42.3% [-52.7%, -31.6%] | -0.5 [-1.2, +0.0] |
| hindsight switching (foresight) vs strongest competitor: `hindsight_switching` vs `lp_mpc` | J2.0 savings | 7.6% [6.2%, 9.0%] | +1.8 [+0.5, +3.2] |
| hindsight fixed action (foresight) vs strongest competitor: `hindsight_fixed` vs `lp_mpc` | J2.0 savings | 4.6% [2.2%, 6.7%] | +1.5 [+0.5, +2.8] |
| give-up rule on lp_mpc: `lp_mpc+giveup` vs `lp_mpc` | J0.0 savings | 3.7% [2.7%, 4.7%] | +0.0 [+0.0, +0.0] |
| give-up rule on hybrid_aware: `hybrid_aware+giveup` vs `hybrid_aware` | J0.0 savings | 3.2% [2.3%, 4.1%] | +0.0 [+0.0, +0.0] |

Cost ceiling at the baseline's per-trace outcome, fluid LP lower bound (no schedule, any chunking, saves more): 65.8% [63.3%, 68.5%]

Cost ceiling at the baseline's per-trace outcome, best known schedule (foresight): 52.4% [49.7%, 54.9%]

## ML action usage (decisions, all traces)

- kappa=0.0: cheap 5138, lp1.3c1 3998, lp1.6 3305, lp1.0 2592, lp1.3 1782, ins.1 1509, all 1246, lp2.2 595, ins.3 532
- kappa=0.5: lp1.3c1 4917, lp1.0 3525, cheap 3366, lp1.6 2444, lp1.3 2031, ins.1 1999, all 1294, ins.3 589, lp2.2 449
- kappa=2.0: lp1.3c1 5716, lp1.0 4050, cheap 3288, lp1.6 2253, lp1.3 1693, ins.1 1614, all 848, lp2.2 633, ins.3 419

