# IDAL Phase 6: beachhead analysis

Desk research and cost model of 2026-11-28. The model is `research/beachhead_model.py`; its outputs are `research_results_phase6/beachhead.{json,md}`. The ranking rule and cost assumptions were frozen in `research/PREREGISTRATION_PHASE6.md` before any price was collected.

## Answer first

1. **No segment passes the pre-registered desk screen.** All four segments evaluated give negative net customer savings against the cheapest simple fix, at their typical volume.
2. **That holds even under an upper bound that no scheduler can reach.** The bound assumes IDAL moves *every* byte to the cheapest usable source at no service cost.
3. **The simple fix captures nearly all the spread.**
   - Zero-egress storage takes a large-object publisher from about $13.7k/month to about $0.3k/month in byte costs, before IDAL does anything.
   - A budget CDN with a commercial P2P SDK takes a 500 TB/month video service from about $24k/month to about $1.8k/month.
   - That leaves IDAL $300–$1,800 per month of addressable cost. Its own operating and amortised integration cost is $2,833 per month.
4. **The 20% savings-share gate cannot be met at any volume under public prices.**
   - For live/popular video, the best segment, the upper bound becomes positive only above about 1.3 PB/month. It reaches $5k/month at about 5.3 PB/month.
   - Even at 20 PB/month that bound is only 4.5% of the customer's current spend. Using the measured IDAL capture instead, $5k/month would need about 154 PB/month.
5. **Validation targets (the pre-registered fallback):**
   - **1. Live and popular video with peer assistance.** Best pessimistic-corner result, and the only segment with a positive cell in the ±50% grid ($458/month at 1.5× prices, 0.5× costs).
   - **2. Proprietary large-object distribution:** game patches, software updates, private weights.

   They are the targets for the data kit. Neither is a recommended beachhead.

## Pre-registered rule (summary)

A segment passes only if its typical customer meets all of these at base prices:
- source price spread ≥ 5×
- slack ≥ 60 s
- net savings S ≥ $5,000/month against the cheapest simple alternative

Here S = V·(p_alt − p_idal) − $1,500 operating − $16,000 integration / 12. Passing segments are ranked by S at the pessimistic corner of ±50% (prices −50%, costs +50%).

## Public prices used (retrieved 2026-11-28)

| source | price | URL | note |
|---|---|---|---|
| AWS CloudFront pay-as-you-go | first 1 TB free; $0.085 → $0.080 → $0.060 → $0.040 → $0.030 → $0.025 → $0.020/GB (>5 PB) | https://aws.amazon.com/cloudfront/pricing/pay-as-you-go/ | US/EU |
| AWS CloudFront flat-rate | Free $0 / 100 GB; Pro $15 / 50 TB; Business $200 / 50 TB; Premium $1,000 / 50 TB, up to $10,000 / 600 TB | https://aws.amazon.com/cloudfront/pricing/ and the developer guide page | "Usage allowances are not hard limits"; sustained excess means service from fewer edges. The "Unsupported features" section was not read, so eligibility for bulk downloads or video is **unverified**. |
| AWS free egress | 100 GB/month across services | https://aws.amazon.com/ec2/pricing/on-demand/ | EC2 per-GB tiers not retrievable (rendered by JavaScript) |
| Azure internet egress (proxy for hyperscaler egress) | 100 GB free; $0.087 → $0.083 → $0.07 → $0.05/GB | https://azure.microsoft.com/en-us/pricing/details/bandwidth/ | NA/EU; >500 TB "contact us" |
| Google Cloud egress | not retrieved | https://cloud.google.com/vpc/network-pricing | page rendered by JavaScript |
| Fastly | $0.12/GB (to 10 TB), then $0.08/GB NA/EU | https://www.fastly.com/pricing | >20 TB contact sales |
| bunny.net standard | $0.01/GB NA/EU, $0.03 Asia, $0.045 South America, $0.06 Middle East/Africa | https://bunny.net/pricing/cdn/ | >100 TB contact sales |
| bunny.net volume | $0.005 (to 500 TB) → $0.004 (to 1 PB) → $0.002/GB (1–2 PB) | https://bunny.net/pricing/cdn/ | 10 PoPs |
| Cloudflare R2 | storage $0.015/GB-month; Class A $4.50/M; Class B $0.36/M; egress free | https://developers.cloudflare.com/r2/pricing/ | page dated 2026-10-30 |
| Backblaze B2 | $6.95/TB-month; free egress up to 3× storage, unlimited through partner CDNs | https://www.backblaze.com/cloud-storage/pricing | |
| Hugging Face Hub | public storage $12/TB-month (falls to $8); "Egress and CDN included at no extra cost" | https://huggingface.co/pricing | public models and datasets |
| SwarmCloud P2P SDK | $25/60 TB, $108/300 TB, $700/3 PB, $2,900/30 PB ($0.41–0.09/TB) | https://www.swarmcloud.net/pricing | the table says "Total Traffic"; whether it counts P2P bytes only is unconfirmed |
| Satellite, maritime, in-flight, mobile $/GB | **not retrieved** | starlink.com (JavaScript only); cable.co.uk (redirected off-site, not followed) | |

Where a figure could not be retrieved, it was not invented. The model uses the Azure egress table as the public hyperscaler-egress proxy.

## Results (base case, typical customer)

| segment | volume (assumed typical) | current $/month | cheapest simple fix | fix $/month* | S upper bound | S measured capture | S pessimistic corner | volume for S = $5k (upper bound / measured) | passes |
|---|---|---|---|---|---|---|---|---|---|
| Live and popular video with peers | 500 TB | $23,965 (CloudFront PAYG) | budget CDN + P2P SDK, 50% offload | $1,784 | −$1,583 | −$2,771 | −$3,625 | 5.3 PB / 154 PB | no |
| Large objects, proprietary | 200 TB, 20 TB stored | $13,685 (hyperscaler egress) | zero-egress storage (R2), direct | $634 | −$2,532 | −$2,824 | −$4,099 | never** | no |
| Large objects, public models and datasets | 200 TB | $13,685 | Hugging Face public hosting | $573 | −$2,593 | −$2,826 | −$4,130 | never | no |
| Premium-CDN-locked customers | 100 TB | $8,392 (Fastly list) | budget CDN (bunny volume) | $833 | −$2,833 | −$2,833 | −$4,250 | never | no |
| Constrained last mile | — | not computed | — | — | — | — | — | — | no (no public prices retrieved) |

\* Each fix includes 1/12 of one engineer-week of switching effort ($333/month).
\** With zero-egress storage the remaining byte cost hardly grows with volume (only request fees). IDAL then has almost nothing to move, at any scale.

**Measured capture** is the extra share of bytes that IDAL-style planning moved to cheaper sources beyond the best conventional rule, as measured in iterations 2–4: 3% for downloads and 5% for streaming, both rounded *up* in IDAL's favour (`lp_mpc` against `cheap_deadline`: 2.5% and 2.3 pp). Iteration-5 population results were still running when this was written. `ITERATION_5_REPORT.md` will hold them, and the model can be re-run with `MEASURED_CAPTURE` updated.

### Price spread and slack per segment

| segment | spread, current → floor | spread, simple fix → floor | slack |
|---|---|---|---|
| Live and popular video | about 120× (CloudFront PAYG $0.048 blended to peers $0.0004) | about 7× (budget CDN + P2P at $0.0036 to $0.0004) | seconds: 2–30 s live buffer, 10–60 s VoD. **Fails the ≥ 60 s slack rule for live.** |
| Large objects | effectively unbounded (egress to free peers or zero-egress storage) | the fix is already about $0.0015/GB all-in; nothing cheaper remains to move to except $0 peers | hours to days for background updates; minutes for interactive pulls |
| Premium-CDN-locked | about 17× (Fastly $0.084 to bunny volume $0.005) | 1×: the fix *is* the cheapest source | whatever the workload has |
| Constrained last mile | potentially very large (metered satellite or mobile link against an on-site cache) | not computed | hours for updates and prefetch |

### ±50% sensitivity (upper bound, S in $/month)

Prices, the operating cost and the integration cost are each scaled ×0.5, ×1 or ×1.5.

| segment | worst cell | best cell |
|---|---|---|
| Live and popular video | −$3,625 | +$458 (prices ×1.5, costs ×0.5) |
| Large objects, proprietary | −$4,099 | −$965 |
| Large objects, public | −$4,130 | −$1,057 |
| Premium-CDN-locked | −$4,250 | −$1,417 |

## Incumbents and what they already do

| segment | incumbent | what it does | cost to customer |
|---|---|---|---|
| Large objects | Microsoft Delivery Optimization | P2P for Windows Update, Store, Intune, M365 and Edge content. Modes: LAN (default), Group (AD site or domain), Internet. Falls back to HTTP. Microsoft IT saw >76% of content from peers. | built into Windows |
| | Microsoft Connected Cache | software cache for Microsoft content. Enterprise/Education version GA; ISP version in preview. | not stated |
| | Apple content caching | caches Apple software and content on a Mac on the LAN | not retrieved (page truncated) |
| | BitTorrent / webseeds | peer distribution with an HTTP seed fallback | free |
| | Hugging Face Hub | free egress and CDN for public models and datasets | storage only |
| | Zero-egress storage (R2, B2 with partner CDNs) | removes the egress line from the bill | storage and request fees |
| | Game stores (Steam and others) | distribute patches to players | no developer bandwidth fee found on a public page; **not verified** |
| Live and popular video | WebRTC P2P-CDN SDKs (e.g. SwarmCloud) | peer-assisted HLS/DASH on top of the existing CDN, with hls.js, Shaka, dash.js and mobile SDKs | $0.09–0.41/TB |
| | Netflix Open Connect | free appliances for qualifying ISPs, Netflix traffic only | free to the ISP; needs "substantial Netflix traffic" |
| | Lumen Mesh Delivery (formerly Streamroot) | product page returns 404; status unknown | — |
| | multi-CDN brokers | performance- or cost-based CDN switching | not retrieved |
| Premium-CDN-locked | budget CDNs, CloudFront flat-rate, renegotiation | direct price cut | see the price table |
| Constrained last mile | on-site caching appliances, Connected Cache, Apple content caching, SD-WAN path selection | deduplicate over the metered link; route by cost or policy | not retrieved |

**What is left for IDAL.** Against these products, IDAL's distinct contribution is the LP-MPC planner. It decides, per object and deadline, how much to take from each source, with connection reuse. The simulator measured that gain at about 2–5% of bytes against a well-tuned deadline-aware rule. Every incumbent already does the hard part, which is getting the bytes onto a cheap source. None of them was shown to do the per-deadline optimisation, but that optimisation is worth too little to change a customer's bill materially.

## Integration effort and switching costs

| segment | IDAL integration | the simple fix's integration |
|---|---|---|
| Live and popular video | client SDK in every player (web, iOS, Android, TV), peer tracker and authorisation, rollout and A/B testing. Base case: 4 engineer-weeks (sensitivity 2–6). | a CDN switch is a DNS and origin change, about 1 engineer-week; a P2P SDK is a player plug-in, about 2 engineer-weeks |
| Large objects | SDK in the launcher or updater, manifest signing, peer authorisation | moving the origin to R2 or B2 is a storage migration plus a URL change |
| Premium-CDN-locked | the same SDK | a contract and DNS change; committed contracts may impose a switching delay |

## Volume distribution

No public source gave per-customer volume distributions. The typical volumes in the table are **assumptions** (stated in `research/beachhead_model.py`). The "volume for $5k" column shows where the conclusion would change. Even the most favourable segment needs about 5 PB/month, and at that volume the savings are 3.4% of spend, against the 20% gate. Customers at that scale buy on committed contracts below list price, which shrinks the spread further.

## Limits of this analysis

- Desk prices are list prices. Committed contracts are lower, which hurts IDAL's case: the spread shrinks.
- The CloudFront flat-rate plans look like a very cheap fix for ≤ 50 TB customers. Their eligibility for bulk downloads and video was not verified, so they were never the binding comparator in the table.
- The constrained-last-mile segment could not be priced from public pages. It is the one segment where the metered link, not the source, is expensive. A human should collect its prices (Starlink maritime and aviation plans, in-flight Wi-Fi wholesale rates, emerging-market mobile $/GB) before it is dismissed. The incumbents there (on-site caches) already provide deduplication, so IDAL's increment would again be the planner alone.
