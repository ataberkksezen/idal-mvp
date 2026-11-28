# Design-partner interview guide (draft; humans conduct the interviews)

**Targets (about 10 companies).** The desk screen (`BEACHHEAD_ANALYSIS.md`) found no segment that passes. The validation targets it names are:
1. **Live and popular video** platforms already paying for CDN at ≥ 1 PB/month.
2. **Proprietary large-object distribution** (game patches, software updates, private model weights) at ≥ 1 PB/month.

Below roughly 1 PB/month, the desk model gives no positive savings even at the scheduler's upper bound. Screen on volume first.

**Format.** 30–45 minutes. Ask for the bill and the log sample only after question 15, and only with the consent form (`CONSENT.md`). Don't pitch IDAL before question 12. The aim is to learn what they do today, not to sell.

## Questions

**Volume and spend**
1. How many GB/TB did you deliver last month, and how much does that vary across the year (peaks, launches, live events)?
2. What did delivery cost you last month, all in? Split it between CDN, cloud egress, storage and requests if you can.
3. Which providers, plans and regions do you use? Do you have committed-use or minimum contracts, and when do they renew?

**Current alternatives**
4. When did you last renegotiate, or compare budget CDNs (bunny.net and similar) or flat-rate plans (e.g. CloudFront flat-rate)? What happened?
5. Is your origin on zero-egress storage (R2, B2 with partner CDNs) or on hyperscaler storage that charges egress? What would stop you moving it?
6. Do you use, or have you tried, peer-assisted or caching delivery: Delivery Optimization, Apple content caching, BitTorrent/webseeds, a WebRTC P2P SDK, or ISP caches? What did it save, and why did you keep it or stop?

**Slack and service**
7. For your largest traffic class, how late can an object arrive without harm: seconds, minutes, hours? Who decides that?
8. Which service metrics would make you roll back a delivery change (startup, rebuffer, download time, failure rate)? What thresholds?
9. What share of your traffic is predictable ahead of time (scheduled releases, popular titles, background updates)?

**Integration and constraints**
10. Where could a delivery library run: your client app, launcher, player, SDK, or only on your servers?
11. What security, legal or brand rules apply to fetching from other users' devices (peers) or third-party caches?
12. How many engineer-weeks would you give a delivery-cost project, and what payback period would you need?

**Value and buying**
13. If a tool cut your delivery bill by X% at equal service, from what X would you act? From what absolute $/month?
14. Would you pay as a share of savings, a licence, or only buy it inside your existing CDN or player vendor?
15. Who else in your company would have to agree, and what would they need to see?

**Close.** Ask whether they would share one to three months of bills and a log sample under `CONSENT.md`, and record the answer.
