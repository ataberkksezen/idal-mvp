### Ablation ladder A→G, v6dev, 100 users

| arm | cost | saving vs base (95% CI) | reliability | p95 urgent (s) | worst-decile slowdown | external GB |
|---|---|---|---|---|---|---|
| A (LP-MPC, CDN only) | $89.72 | +0.0% [+0.0%, +0.0%] | 93.18% | 8508 | 37.69 | 12942 |
| B (+ discovery: peers, edge) | $75.28 | +16.1% [+6.1%, +28.1%] | 94.25% | 6944 | 19.16 | 10178 |
| C (+ local reuse: LAN, gateway cache) | $74.80 | +16.6% [+6.5%, +28.5%] | 94.80% | 6949 | 12.69 | 10151 |
| D (+ cooperative caching) | $73.28 | +18.3% [+8.4%, +30.3%] | 94.86% | 7032 | 12.60 | 9661 |
| E (+ network-wide coordination) | $64.95 | +27.6% [+16.6%, +37.1%] | 95.77% | 6470 | 318.91 | 10326 |
| G (+ gateway, mobile interface = all) | $3558.72 | -3866.4% [-6083.1%, -2005.4%] | 96.43% | 5240 | 290.57 | 10936 |

### Ablation ladder A→G, v6final, 100 users

| arm | cost | saving vs base (95% CI) | reliability | p95 urgent (s) | worst-decile slowdown | external GB |
|---|---|---|---|---|---|---|
| A (LP-MPC, CDN only) | $147.51 | +0.0% [+0.0%, +0.0%] | 91.36% | 7989 | 16.19 | 17969 |
| B (+ discovery: peers, edge) | $120.70 | +18.2% [+7.7%, +31.6%] | 93.66% | 4256 | 11.10 | 13658 |
| C (+ local reuse: LAN, gateway cache) | $120.16 | +18.5% [+7.6%, +32.2%] | 93.87% | 4107 | 10.03 | 13564 |
| D (+ cooperative caching) | $116.08 | +21.3% [+10.6%, +34.5%] | 93.76% | 4080 | 11.06 | 12883 |
| E (+ network-wide coordination) | $104.25 | +29.3% [+18.8%, +42.3%] | 93.71% | 3509 | 307.14 | 13171 |
| G (+ gateway, mobile interface = all) | $2733.12 | -1752.8% [-2382.0%, -1224.5%] | 95.03% | 2760 | 268.23 | 14011 |

### Shapley values over the five capability toggles (v6dev, 100 users, 3 workloads)

| toggle | Shapley contribution to cost | share of base cost |
|---|---|---|
| B_discovery | $-86.53 | -240.3% |
| C_reuse | $-43.11 | -119.7% |
| D_coop_cache | $-60.36 | -167.7% |
| E_coordination | $+130.51 | +362.5% |
| F_gateway | $+1441.91 | +4004.9% |

Base (A) cost $36.00; all toggles $1418.42 (+3839.6%).

### Shapley values over B-E, gateway off (same runs)

| toggle | Shapley contribution to cost | share of base cost |
|---|---|---|
| B_discovery | $-2.67 | -7.4% |
| C_reuse | $-2.23 | -6.2% |
| D_coop_cache | $-1.59 | -4.4% |
| E_coordination | $-4.55 | -12.6% |

Base (A) cost $36.00; all toggles $24.96 (-30.7%).

### Gateway modes (v6dev, 100 users; household_mixed, metered_mobile, congested_evening)

| arm | cost | saving vs base (95% CI) | reliability | p95 urgent (s) | worst-decile slowdown | external GB |
|---|---|---|---|---|---|---|
| 1_direct | $23.19 | +0.0% [+0.0%, +0.0%] | 95.66% | 14503 | 6.54 | 5454 |
| 2_forwarding | $23.19 | +0.0% [-0.0%, +0.0%] | 95.66% | 14505 | 6.58 | 5454 |
| 3_proxy | $23.19 | +0.0% [-0.0%, +0.0%] | 95.53% | 14510 | 6.64 | 5454 |
| 4_proxy_cache | $23.16 | +0.1% [+0.0%, +0.3%] | 95.57% | 14510 | 6.60 | 5450 |
| 5_multisource | $1426.99 | -6052.2% [-16678.1%, -1932.3%] | 96.70% | 12150 | 7.27 | 5796 |
| 6_coordinated | $1972.11 | -8402.4% [-20500.5%, -4082.3%] | 96.34% | 11591 | 199.00 | 5833 |

### Caching policies (v6dev, 100 users; patch_day, household_mixed, streaming_live, game_release)

| arm | cost | saving vs base (95% CI) | reliability | p95 urgent (s) | worst-decile slowdown | external GB |
|---|---|---|---|---|---|---|
| cdn_cache:lru | $17.44 | +0.0% [+0.0%, +0.0%] | 90.35% | 5921 | 9.19 | 4009 |
| cdn_cache:lfu | $17.44 | -0.0% [-0.0%, +0.0%] | 90.35% | 5921 | 9.19 | 4009 |
| cdn_cache:gdsf | $17.44 | -0.0% [-0.0%, +0.0%] | 90.35% | 5921 | 9.19 | 4009 |
| do_like:lru | $15.06 | +13.6% [+4.3%, +32.4%] | 90.47% | 5322 | 8.96 | 3286 |
| do_like:lfu | $15.06 | +13.6% [+4.3%, +32.4%] | 90.47% | 5322 | 8.96 | 3286 |
| do_like:gdsf | $15.06 | +13.6% [+4.3%, +32.4%] | 90.47% | 5322 | 8.96 | 3286 |
| lpmpc_ba:lru | $29.64 | -70.0% [-100.9%, +27.2%] | 94.80% | 4577 | 12.19 | 3127 |
| lpmpc_ba:lfu | $29.64 | -70.0% [-100.9%, +27.2%] | 94.80% | 4577 | 12.19 | 3127 |
| lpmpc_ba:gdsf | $29.64 | -70.0% [-100.9%, +27.2%] | 94.80% | 4577 | 12.19 | 3127 |
| coop_cost:gdsf | $22.49 | -29.0% [-71.7%, +16.6%] | 90.84% | 4578 | 8.19 | 3288 |
| joint_placement | $24.73 | -41.8% [-68.7%, +30.6%] | 94.18% | 4349 | 126.29 | 2909 |
| joint_no_placement | $26.03 | -49.3% [-84.3%, +30.7%] | 94.18% | 4109 | 144.47 | 3056 |

