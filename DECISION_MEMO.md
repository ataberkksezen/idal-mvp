# IDAL Phase 6 decision memo

> **Historical record of the Phase 6 economic analysis.** The project stays a scientific experiment, so the licensing option below is not being pursued. See [README.md](README.md).

Date: 2026-11-28. The gates and thresholds were frozen before any data in `research/PREREGISTRATION_PHASE6.md`, with the brief's values, which the team confirmed in chat.

## Recommendation: do not build a production prototype. License the planner if a vendor wants it; otherwise stop.

- **Gates:** none of the four pre-registered gates is met.
- **Gates 1 and 2:** no real partner data exists yet. The public-price desk model shows these two cannot be met by any customer at list prices. Against the cheapest simple fix, the savings share is under 5% even at 20 PB/month, under an upper bound no scheduler reaches; the gate needs 20%.
- **Why that falls under "license":** the pre-registered rule picks licence when the mechanism works but standalone savings fall below gate 1. The mechanism works only in simulation and emulation so far.
- **What a licence would mean:** offer the LP-MPC planner, with connection reuse and chunk hashing, to an existing vendor that aggregates many PB/month, such as a P2P-SDK, CDN or player vendor.
- **When to stop:** if no vendor engages, stop.
- **No pivot:** no other segment passes the desk screen.

## Evidence for each gate

| gate | threshold (pre-registered) | evidence | status |
|---|---|---|---|
| 1. Partners | ≥ 3 design partners with real bills, each S ≥ $5k/month and ≥ 20% of delivery spend against their cheapest simple fix | **No partner data** (none existed at freeze; contacts: none). Desk model at list prices: S < 0 for the typical customer of every segment. In the best segment (live/popular video with peers), the upper bound reaches $5k/month only above about 5.3 PB/month, and is then 3.4% of spend. At 20 PB/month it is 4.5%. At measured IDAL capture, $5k/month needs about 154 PB/month. | **not met** (no data; the desk model says it is unreachable at list prices) |
| 2. Robustness | S > 0 across ±50% prices and costs; break-even < 12 months | Only 1 of 36 desk grid cells is positive (video, prices ×1.5, costs ×0.5: +$458/month). Break-even is never reached at base case in any segment. | **not met** |
| 3. Pilot | non-inferior on genuinely independent internet hosts, 100% integrity | No independent hosts were available. The emulated loopback run had 100% integrity and 8/8 deadlines met, at 49% lower cost than all-sources, but it **fails** the pre-registered p95 completion margin against all-sources (1.99×). Emulated runs cannot pass this gate. | **not met** (not run) |
| 4. Incumbents | no incumbent gives the same result at equal or lower cost | Documented in `BEACHHEAD_ANALYSIS.md`: zero-egress storage (R2, B2), Hugging Face Hub (free egress for public models), budget CDNs (bunny $0.002–0.01/GB), CloudFront flat-rate plans, WebRTC P2P SDKs ($0.09–0.41/TB), Microsoft Delivery Optimization and Connected Cache, Apple content caching, BitTorrent/webseeds, Netflix Open Connect. Each captures most of the price spread itself. IDAL adds only the per-deadline allocation, measured at 2–5% of bytes against a tuned conventional rule. | **not met**: incumbents deliver nearly the same result at lower cost, because they have no $1,500/month operating cost and no 4-week integration |

## The economic reason

The value is (price spread) × (slack) × (volume), and the brief anticipated this. The desk research adds one finding: the **spread that remains after the cheapest simple fix** is what IDAL can address, and it is small.
- For large objects, zero-egress storage or a free hub removes almost all of it. About $0.3k/month of byte cost remains on 200 TB.
- For video, a budget CDN with an off-the-shelf P2P SDK already reaches about $0.0036/GB.
- For premium-CDN customers, switching CDN is the whole fix.

IDAL's own cost of $2,833/month (operating cost plus amortised integration) exceeds what is left to save at every typical volume.

## What would change this conclusion

Any one of the following would justify re-opening the question:
1. A partner whose real contract leaves a large spread *after* the simple fix, for example locked into high-price egress with a migration barrier, at PB scale, with minutes of slack. The data kit and analyzer are ready for this.
2. Public or partner prices for the **constrained last-mile** segment showing a metered link at dollars per GB without existing on-site caching. That segment could not be priced here.
3. A vendor that already runs a P2P or multi-source client at large aggregate volume and values a 2–5% byte shift. That is the licence route.

## Iteration 5

Workstream A (closing iteration 5) is owned by another session ("Folder examination"), which runs a resumable pipeline: dev, pre-registered selection, freeze, v5final once, then `ITERATION_5_REPORT.md`. It was still running when this memo was written. None of the four gates depends on it.

Its streaming population results will update `MEASURED_CAPTURE` in `research/beachhead_model.py`. Even a capture of 100% (the upper bound used above) fails gates 1 and 2, so the iteration-5 result cannot reverse this recommendation.

## Inputs still missing (only humans can provide)

- partner bills and workload logs (0 of 3)
- interview contacts (target list and guide: `data_request_kit/INTERVIEW_GUIDE.md`)
- ≥ 3 independent hosts for the pilot (steps: `PILOT_REPORT.md`)
- approval for any free-tier sign-up (none requested)
- constrained last-mile prices (satellite, in-flight, maritime, mobile $/GB)

## Deliverables

- `research/PREREGISTRATION_PHASE6.md`: gates frozen before data
- `BEACHHEAD_ANALYSIS.md` and `research/beachhead_model.py`, with outputs in `research_results_phase6/`
- `data_request_kit/`: templates, anonymiser, consent text, interview guide
- `analyzer/partner_analyzer.py` and `REPORT_TEMPLATE.md`. The demo in `analyzer/demo/` is SYNTHETIC data.
- `PILOT_REPORT.md`, `pilot/`: the run in it is EMULATED; the real pilot was not run
- `SDK_SPEC.md` and `sdk/`, with 13 passing tests and two beachhead examples
