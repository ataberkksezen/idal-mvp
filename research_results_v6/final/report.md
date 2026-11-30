## Primary contrast (v6final, 1,000 users, pooled over families except no-benefit)

- IDAL configuration: `idal_joint[rh]{ba='deploy',shape=False,rh_caps=False}`
- Strongest conventional: `shared_fair{bg_http_delay=60.0,urgent_w=4.0}` (lowest cost among service-equivalent)
- Workloads: 21

**Saving: -23.8% [-33.8%, -16.7%]** (cost $951.97 vs $769.15)

Service-equivalent: **False** (failed margins: ['p95_urgent', 'startup'])

| quantity | arm − reference (95% CI) | margin | met |
|---|---|---|---|
| reliability | +2.33 pp [+1.23 pp, +3.60 pp] | ≥ -0.5 pp | yes |
| p95_urgent | +8.4% [-1.7%, +28.2%] | ≤ +5% | **no** |
| startup | +0.590 [+0.062, +0.934] | ≤ +0.25 | **no** |
| rebuffer | +0.02 pp [+0.00 pp, +0.04 pp] | ≤ +0.1 pp | yes |
| bitrate | -0.8% [-1.8%, -0.1%] | ≥ -2% | yes |
| qoe | -0.321 [-0.447, -0.224] | ≥ -0.5 | yes |
| worst_decile_slowdown | -30.2% [-51.5%, -1.4%] | ≤ +10% | yes |

Milestones: reached: none; consistent with data only: none; within simulator bias (CI lower bound < 4%)

## Secondary contrasts (Holm-adjusted one-sided p for saving > 0)

| reference | saving of IDAL (95% CI) | service-equivalent | p (Holm) |
|---|---|---|---|
| cdn_cache `cdn_cache{cdn_set='cheapest'}` | -13.0% [-23.8%, -1.3%] | False ['startup', 'worst_decile_slowdown'] | 1.000 |
| p2p_assisted `p2p_assisted{cdn_set='cheapest'}` | -22.0% [-34.1%, -12.8%] | False ['startup', 'worst_decile_slowdown'] | 1.000 |
| do_like `do_like{bg_http_delay=300.0}` | -24.0% [-33.5%, -17.1%] | False ['startup'] | 1.000 |
| ecdn_like `ecdn_like{rescue_s=5.0,cdn_set='one'}` | -25.1% [-35.3%, -17.8%] | False ['startup', 'worst_decile_slowdown'] | 1.000 |
| lpmpc_indep `lpmpc_indep{safety=1.0,cdn_set='cheapest'}` | -29.6% [-40.2%, -23.1%] | True  | 1.000 |
| coop_cost `coop_cost{cache_policy='lru',safety=1.0}` | +41.1% [+27.1%, +49.4%] | False ['p95_urgent', 'worst_decile_slowdown'] | 0.003 |
| cdn_only `cdn_only` | -2.6% [-17.5%, +14.9%] | False ['startup'] | 1.000 |

## Per family (1,000 users; model_sites at 100 users)

| family | workloads | saving of IDAL vs strongest (95% CI) | equivalent | failed margins |
|---|---|---|---|---|
| congested_evening (1000 users) | 3 | -26.5% [-37.5%, -16.4%] | False | reliability, rebuffer |
| game_release (1000 users) | 3 | -23.8% [-60.1%, +1.0%] | False | p95_urgent |
| household_mixed (1000 users) | 3 | -24.1% [-32.8%, -21.7%] | True |  |
| metered_mobile (1000 users) | 3 | -16.8% [-23.2%, -9.3%] | False | p95_urgent, rebuffer, bitrate, qoe |
| model_sites (100 users) | 3 | -24.6% [-35.4%, -14.1%] | False | reliability, p95_urgent |
| n1_single_flat (100 users) | 3 | -24.8% [-33.5%, -15.8%] | True |  |
| n2_urgent_uncongested (100 users) | 3 | -31.9% [-40.4%, -20.8%] | True |  |
| n3_single_vendor (100 users) | 3 | -23.4% [-37.9%, -12.3%] | False | p95_urgent, worst_decile_slowdown |
| office_site (1000 users) | 3 | -82.6% [-103.2%, -45.0%] | False | p95_urgent |
| patch_day (1000 users) | 3 | -32.6% [-51.7%, -25.5%] | False | worst_decile_slowdown |
| streaming_live (1000 users) | 3 | +21.0% [+16.9%, +27.4%] | False | startup |

- 100 users: saving -21.2% [-32.8%, -13.0%], equivalent False ['p95_urgent', 'startup', 'bitrate', 'qoe', 'worst_decile_slowdown']
- 10 users: saving -46.9% [-76.9%, -25.4%], equivalent False ['reliability', 'p95_urgent', 'startup', 'rebuffer', 'bitrate', 'qoe']

## Every arm, pooled (1,000 users, primary families)

| arm | cost | vs strongest | reliability | p95 urgent (s) | worst-decile slowdown | rebuffer | equivalent to shared_fair |
|---|---|---|---|---|---|---|---|
| `cdn_cache{cdn_set='cheapest'}` | $842.28 | +9.5% | 90.68% | 5336 | 11.10 | 0.000% | False |
| `cdn_only` | $927.60 | +20.6% | 88.98% | 7626 | 46.32 | 0.000% | False |
| `coop_cost{cache_policy='lru',safety=1.0}` | $1616.43 | +110.2% | 90.30% | 4294 | 12.50 | 0.000% | False |
| `do_like{bg_http_delay=300.0}` | $767.49 | -0.2% | 90.40% | 4639 | 17.84 | 0.009% | False |
| `ecdn_like{rescue_s=5.0,cdn_set='one'}` | $761.16 | -1.0% | 90.31% | 4571 | 12.30 | 0.011% | False |
| `idal_joint[rh]{ba='deploy',shape=False,rh_caps=False}` | $951.97 | +23.8% | 94.08% | 4026 | 12.25 | 0.017% | False |
| `lpmpc_indep{safety=1.0,cdn_set='cheapest'}` | $734.65 | -4.5% | 90.72% | 4717 | 14.90 | 0.004% | False |
| `p2p_assisted{cdn_set='cheapest'}` | $780.09 | +1.4% | 90.09% | 5032 | 13.33 | 0.007% | False |
| `shared_fair{bg_http_delay=60.0,urgent_w=4.0}` | $769.15 | -0.0% | 91.74% | 3713 | 17.56 | 0.001% | True |

## Cost and byte breakdown (1,000 users, primary families, pooled)

| arm | cdn_budget | cdn_mid | cdn_premium | edge | fill | storage | peer | control | compute | cdn TB | edge TB | peer TB | lanpeer TB | gw TB |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `cdn_cache{cdn_set='cheapest'}` | 746.23 | 0.00 | 0.00 | 81.44 | 9.19 | 5.42 | 0.00 | 0.00 | 0.00 | 130.4 | 22.7 | 0.0 | 0.0 | 7.7 |
| `cdn_only` | 927.60 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 160.7 | 0.0 | 0.0 | 0.0 | 0.0 |
| `coop_cost{cache_policy='lru',safety=1.0}` | 511.66 | 248.66 | 762.94 | 75.92 | 9.53 | 7.72 | 0.00 | 0.00 | 0.00 | 115.5 | 20.7 | 14.8 | 8.5 | 2.5 |
| `do_like{bg_http_delay=300.0}` | 705.97 | 0.00 | 0.00 | 45.46 | 10.67 | 5.39 | 0.00 | 0.00 | 0.00 | 123.5 | 12.2 | 15.3 | 8.0 | 2.6 |
| `ecdn_like{rescue_s=5.0,cdn_set='one'}` | 698.34 | 0.00 | 0.00 | 43.43 | 10.63 | 5.38 | 3.37 | 0.00 | 0.00 | 122.0 | 11.6 | 15.7 | 8.2 | 2.4 |
| `idal_joint[rh]{ba='deploy',shape=False,rh_caps=False}` | 558.32 | 160.40 | 115.80 | 59.77 | 51.41 | 6.21 | 0.00 | 0.04 | 0.01 | 112.1 | 18.8 | 18.9 | 6.6 | 5.5 |
| `lpmpc_indep{safety=1.0,cdn_set='cheapest'}` | 682.72 | 0.00 | 0.00 | 35.94 | 10.53 | 5.45 | 0.00 | 0.00 | 0.00 | 121.2 | 10.2 | 18.2 | 6.7 | 5.3 |
| `p2p_assisted{cdn_set='cheapest'}` | 776.70 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 3.38 | 0.00 | 0.00 | 135.7 | 0.0 | 15.8 | 9.9 | 0.0 |
| `shared_fair{bg_http_delay=60.0,urgent_w=4.0}` | 708.23 | 0.00 | 0.00 | 44.28 | 11.21 | 5.43 | 0.00 | 0.00 | 0.00 | 123.7 | 11.9 | 15.2 | 8.2 | 2.7 |

Edge billing `'all'` (bound: every CDN byte of both arms also billed at the edge-serve price): saving -19.1% at $0.001/GB, -7.3% at $0.006/GB

## Robustness: per-family best conventional, picked on final (post hoc, favours baselines)

| family | best conventional (cheapest equivalent to shared_fair on final) | saving of IDAL (95% CI) | equivalent |
|---|---|---|---|
| congested_evening | `shared_fair{bg_http_delay=60.0,urgent_w=4.0}` | -26.5% [-37.5%, -16.4%] | False ['reliability', 'rebuffer'] |
| game_release | `shared_fair{bg_http_delay=60.0,urgent_w=4.0}` | -23.8% [-60.1%, +1.0%] | False ['p95_urgent'] |
| household_mixed | `shared_fair{bg_http_delay=60.0,urgent_w=4.0}` | -24.1% [-32.8%, -21.7%] | True  |
| metered_mobile | `shared_fair{bg_http_delay=60.0,urgent_w=4.0}` | -16.8% [-23.2%, -9.3%] | False ['p95_urgent', 'rebuffer', 'bitrate', 'qoe'] |
| model_sites | `shared_fair{bg_http_delay=60.0,urgent_w=4.0}` | -24.6% [-35.4%, -14.1%] | False ['reliability', 'p95_urgent'] |
| office_site | `shared_fair{bg_http_delay=60.0,urgent_w=4.0}` | -82.6% [-103.2%, -45.0%] | False ['p95_urgent'] |
| patch_day | `shared_fair{bg_http_delay=60.0,urgent_w=4.0}` | -32.6% [-51.7%, -25.5%] | False ['worst_decile_slowdown'] |
| streaming_live | `shared_fair{bg_http_delay=60.0,urgent_w=4.0}` | +21.0% [+16.9%, +27.4%] | False ['startup'] |

## Pricing sensitivity (re-priced; decisions made under volume tiers)

| structure | level | IDAL cost | strongest cost | saving |
|---|---|---|---|---|
| tiers | low | $534.71 | $415.04 | -28.8% |
| tiers | base | $951.97 | $769.15 | -23.8% |
| tiers | high | $1786.49 | $1477.37 | -20.9% |
| flat | low | $867.16 | $694.31 | -24.9% |
| flat | base | $1616.88 | $1327.70 | -21.8% |
| flat | high | $3116.32 | $2594.47 | -20.1% |
| tod | low | $646.25 | $504.49 | -28.1% |
| tod | base | $1175.05 | $948.06 | -23.9% |
| tod | high | $2232.66 | $1835.20 | -21.7% |
| p95 | low | $652.04 | $482.65 | -35.1% |
| p95 | base | $1186.63 | $904.37 | -31.2% |
| p95 | high | $2255.81 | $1747.81 | -29.1% |
| committed | low | $499.59 | $344.21 | -45.1% |
| committed | base | $881.73 | $627.50 | -40.5% |
| committed | high | $1646.02 | $1194.08 | -37.8% |

