# IDAL Phase 6 (commercial validation): pre-registration

Frozen on 2026-11-28, before any desk-research price was collected for the segment economics, before any partner bill, workload log or interview answer existed, and before any pilot run. The thresholds are the ones in the Phase 6 brief, confirmed unchanged by the team in chat on 2026-11-28.

Inputs available at freeze time (recorded so later readers know what was *not* seen):
- partner bills or workload logs: **none**
- interview contacts: **none**
- genuinely independent pilot hosts: **none** (the pilot can run only on loopback or emulated networks until hosts are provided)
- free-tier sign-ups approved: **none**

## 1. Unit of measurement

- All economics are **absolute USD per customer per month**.
- The comparator is always the customer's **cheapest simple alternative** (below), never `hybrid_aware`.
- Customer net savings per month:

  `S = V × (p_alt − p_idal) − C_op − C_int / 12`

  - `V`: delivered GB per month
  - `p_alt`: blended $/GB of the cheapest simple alternative
  - `p_idal`: blended $/GB with IDAL, *including* every byte IDAL sends (waste, duplicates, insurance, fill, storage)
  - `C_op`: IDAL operating cost per month (people, tracker or control plane, monitoring)
  - `C_int`: one-off integration cost, amortised over 12 months in `S`; break-even is reported separately as `C_int / (V × (p_alt − p_idal) − C_op)` months
- Savings share: `S / (V × p_current)`, where `p_current` is what the customer pays today.

## 2. Cheapest simple alternatives (the comparator set)

For each segment and customer, `p_alt` is the minimum over whichever of these apply:
1. switch to a budget CDN at public list price
2. renegotiate or move to a committed tier (use published committed prices only; if none are public, use the list price of the next tier down and say so)
3. move the origin to zero-egress object storage (and serve from it directly or through a budget CDN)
4. enable an existing P2P or caching product the customer could buy or turn on (Microsoft Delivery Optimization, Apple content caching, BitTorrent/webseed, commercial P2P-CDN, ISP cache programme)

The comparator's integration cost is also charged (a CDN switch is not free). Where it is unknown, it is set to 1 engineer-week.

## 3. Fixed cost assumptions (base case; all varied ±50%)

| item | base value | note |
|---|---|---|
| loaded engineer cost | $4,000 per engineer-week | ~$200k/year fully loaded |
| IDAL integration | 4 engineer-weeks ($16,000) | SDK in client + source adapters + rollout |
| IDAL operating cost | $1,500 per month | ~0.1 FTE on-call/monitoring + control plane on existing infrastructure |
| IDAL scheduling efficiency | IDAL captures the measured fraction of the spread that the simulator and replay show for that slack class; never more than the iteration-4/5 measured result for that workload type | no extrapolation beyond measured results |

## 4. Beachhead ranking rule (Workstream B)

A segment **passes** when, for its *typical* (median) customer at base prices, all three hold:
- price spread between the most and least expensive *usable* sources ≥ **5×**
- available slack ≥ **minutes** (≥ 60 s of deadline tolerance for the bulk of the volume)
- net savings `S` ≥ **$5,000 per month** against the cheapest simple alternative

Ranking: passing segments are ranked by `S` at the pessimistic corner of the ±50% sensitivity (IDAL-favourable prices −50%, alternative prices −50%, costs +50%). Ties go to lower integration effort. Select the top 1–2 as beachheads.

If no segment passes, the top 1–2 by the same pessimistic `S` are still chosen as the *validation targets* for the data kit, and the outcome is recorded as "no segment passes the desk screen"; this does not by itself decide proceed/stop, because the gates in section 5 require real data.

## 5. Decision gates (production prototype)

Recommend building a production prototype only if **all** hold for the chosen beachhead:
1. **Partners:** ≥ **3** design partners with real bills show projected `S` ≥ **$5,000 per month** each **and** ≥ **20%** of their delivery spend, against their cheapest simple fix.
2. **Robustness:** those savings stay > 0 across the ±50% price sensitivity, including integration and operating cost, with break-even < **12 months** at the base case.
3. **Pilot:** the independent-network pilot is service-non-inferior with **100%** chunk-hash integrity. Non-inferiority uses the iteration-5 margins (`research/PREREGISTRATION_V5.md`): startup +0.25 s, rebuffer ratio +0.10 pp, delivered bitrate −2%, QoE −0.5; for downloads, deadline success −2 pp and completion-time p95 +10%. The pilot counts only if it ran on genuinely independent internet hosts; loopback or emulated runs cannot pass this gate.
4. **Incumbents:** no documented incumbent product provides the same result at equal or lower cost.

Otherwise the memo recommends one of: **pivot** to another segment (when another segment passes the desk screen), **license** IDAL as a feature to an existing vendor (when the mechanism works but standalone savings fall below gate 1), or **stop**.

A gate with no data is **not met**. It is not "pending in favour".

## 6. Analyzer (Workstream C) statistics

- Per-partner replay: the partner's request log through `lp_mpc` with connection reuse, using the partner's real prices, sources and slack.
- Confidence intervals: bootstrap over days of the log (2,000 resamples, seed 20261128), because requests within a day share load and price tier.
- The report gives `S`, savings share, break-even, the ±50% grid and the comparison with every applicable simple alternative and existing product.

## 7. What may change after this freeze

- Code bugs may be fixed, with the change and its effect reported.
- The cost-assumption *values* in section 3 may not change after partner data is seen. If a partner gives its own integration or operating estimate, both the partner's and the base value are reported.
- The simulator may be recalibrated once, only to real per-source traces collected in the pilot.
