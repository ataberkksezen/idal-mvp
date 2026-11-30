# Bottleneck-aware purchasing: diagnostic results (seed `test`, 100 users, 2 h)

> **Invalid for peer arms (2026-11-30).** These diagnostics ran before the peer-pump bug fix (`research/PREREGISTRATION_V6.md` §8). Every arm here uses peers, so the numbers are not valid. The post-fix comparison of the estimators is in `COMPETITIVE_ADVANTAGE_REPORT.md` §6.

These are diagnostic runs only. The seed is `test`, and the worlds are game_release 0–3, household_mixed 0–1 and patch_day 0–1 (all eight shared by every arm in the table). They are not pre-registered, there are no CIs, and the simulator has a ~4% cost bias for LP-MPC arms. Raw data: `diag_test.jsonl` (game_release 0, variants) and `multi_test.jsonl`. Tools: `research/netsim/{devrun,show,compare_ba,diag_bottleneck}.py`.

## Cause of the original overspend

In game_release world 0, about 75% of `lpmpc_indep`'s premium and mid spend went to flows whose rate was bound by the saturated ISP aggregation link. When the LP becomes infeasible, LP-MPC switches every source on. On a shared bottleneck that adds no capacity: it only takes share from other transfers. Urgent game downloads have 4–14x their solo download time on their own line and still mostly miss, so the aggregation link is the binding constraint. In world 0, 4 of 6 background pre-loads are infeasible even on an empty network.

## Results, pooled (ratio of sums), cost relative to `do_like`

| family (worlds) | arm | cost vs do_like | deadline reliability | stall |
|---|---|---|---|---|
| game_release (4) | lpmpc_indep | +217% | 76.8% | 0 |
| | lpmpc_ba (deployable) | +59% | 80.4% | 0 |
| | lpmpc_indep, cheapest CDN only | −17% | 76.6% | 0 |
| | do_like | 0 | 77.1% | 0 |
| | cdn_only | +6% | 75.3% | 0 |
| household_mixed (2) | lpmpc_indep | +92% | 95.9% | 0 |
| | lpmpc_ba | +43% | 96.2% | 0 |
| | cheapest only | −21% | 94.3% | 1,100 s |
| | cdn_only | −20% | 94.0% | 1,100 s |
| patch_day (2) | lpmpc_indep | +22% | 97.1% | 0 |
| | lpmpc_ba | +17% | 96.4% | 0 |
| | lpmpc_ba_perfect | +4% | 97.3% | 0 |
| | cheapest only | −31% | 91.0% | 0 |

The `lpmpc_ba_perfect` figures for game_release and household_mixed are in `multi_test.jsonl`. They are omitted here because they are close to `lpmpc_ba`.

## Findings

1. **The fix halves LP-MPC's cost** in game_release: −50% against `lpmpc_indep`, with reliability +3.6 pp. The deployable estimator is about as good as the perfect-knowledge one. In 2 of 4 game worlds it is even cheaper, because the perfect estimator also counts genuine spare capacity and buys it.
2. **The extra cost that remains buys service, not waste:** +2–6 pp deadline reliability, and in household_mixed the streaming stalls disappear (1,100 s → 0). Whether that is worth paying for is an equal-service question that these runs do not answer.
3. **Cheapest-only LP-MPC beats `do_like` mostly through accounting.** All of `do_like`'s extra cost over cheapest-only LP-MPC is the edge charge: the pull-through model charges edge serve on every CDN miss byte, plus fill. Excluding the edge charge, CDN spend is:
   - game_release: do_like $7.19 vs LP-MPC $8.40 (do_like cheaper);
   - household_mixed: $15.48 vs $15.63 (equal);
   - patch_day: $2.24 vs $2.08 (LP-MPC 7% cheaper, because it uses more peer bytes).

   So how a pull-through cache is priced decides the ranking. The pricing must be fixed, with sensitivity tests, before equal-service tuning.
4. **Equal access is not yet satisfied.**
   - LP-MPC arms never fill the edge, because they are not pull-through.
   - `do_like` gets 650 GB from the edge in game_release, off the aggregation link.
   - Streaming plans are not covered by the purchase check.
5. **Reproducibility hazard, fixed:** the world seed string used `hours` exactly as passed, so `2` and `2.0` built different worlds. It is now normalised to float, which leaves every logged run unchanged.

## Update: equal edge access and both edge-billing models (`research_results_v6/pricing/runs.jsonl`)

**Setup:**
- LP-MPC arms now fill the same pull-through edge cache as `do_like` and `cdn_cache`.
- Edge billing: `'hits'` (primary) charges edge serve on cache hits only; `'all'` also charges it on forwarded misses.
- Worlds: seed `test`, 4 worlds per family, 100 users, 2 h. Cost is relative to `do_like` under the same billing.

| family | arm | hits | all | reliability |
|---|---|---|---|---|
| game_release | do_like | 0 | 0 | 77.1% |
| | LP-MPC cheapest CDN only | −4.5% | −5.2% | 77.3% |
| | lpmpc_ba | +75% | +65% | 80.2% |
| | lpmpc_indep | +248% | +216% | 77.8% |
| | cdn_only | +22% | +6% | 75.3% |
| household_mixed | do_like | 0 | 0 | 94.5%, 1,100 s stall |
| | LP-MPC cheapest only | −0.5% | −0.5% | 94.5%, 1,100 s stall |
| | lpmpc_ba | +73% | +58% | 96.8%, 0 stall |
| | cdn_only | −1.5% | −22% | 94.3% |
| patch_day | do_like | 0 | 0 | 89.2% |
| | LP-MPC cheapest only | −16.5% | −13.3% | 89.9% |
| | lpmpc_ba | +41% | +31% | 97.1% |
| | cdn_only | +24% | −5% | 89.3% |

**Readings:**
- **Equal access mostly closes the gap.** The game_release saving of cheapest-only LP-MPC fell from −17% to −5%. Given the ~4% simulator bias, game_release and household_mixed are inconclusive.
- **patch_day:** −13% to −17% at equal or higher reliability. The source is that the LP-MPC planner prefers free peers over the priced edge, while `do_like` pulls from every source in parallel. A conventional client could reproduce this by preferring peers over the edge.
- **Purchased capacity is an expensive service upgrade:** +2–8 pp reliability and no stalls, for +31% to +75% cost.
- **Billing changes the ranking of the cost-only arms:** under `'all'`, `cdn_only` beats `do_like` in two families. The primary billing `'hits'` is recorded in `PREREGISTRATION_V6.md` §8.
