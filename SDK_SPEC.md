# IDAL cost-aware delivery SDK: specification (v0.1)

> **Research prototype.** This library was built during the Phase 6 economic analysis, to run the pilot and to estimate the integration effort. The project stays a scientific experiment: the library is not a product and is not maintained. See [README.md](README.md).

The package is `sdk/idal_sdk/`. It has no dependencies (Python 3.10+ standard library). Tests are in `sdk/tests/` (13, loopback) and examples in `sdk/examples/`.

**What it is.** A client-side library that fetches an object from several authorised sources before a deadline at the lowest cost, verifying every chunk.

**What it is not.**
- It has no ML and does no prediction. Iterations 3–4 measured under 1% from either.
- It does not discover sources. The caller passes them in.
- It has no peer-to-peer transport (WebRTC/NAT traversal). Peers are HTTP range servers reachable by the client.

## 1. API

```python
from idal_sdk import fetch, build_manifest, HttpRangeSource, S3CompatibleSource, PeerSource

result = fetch(manifest, deadline=30.0, sources=[...], budget=None, policy='lp_mpc',
               estimates=None, max_seconds=None)
```

| argument | meaning |
|---|---|
| `manifest` | `Manifest(name, size, chunk, chunks: per-chunk SHA-256, sha256)` from the content owner. It is the integrity root, so deliver it over an authenticated channel. `build_manifest(name, data=… or path=…, chunk=…)` creates one. |
| `deadline` | seconds from the call by which the object should be complete; for streaming, the buffer slack |
| `sources` | list of adapters (section 2), each with `price_per_gb` (USD per 10⁹ bytes sent) and `concurrency` |
| `budget` | optional USD ceiling. Raises `BudgetExceeded` before starting if even the cheapest source exceeds it, or as soon as spending passes it. |
| `policy` | `'lp_mpc'` (default), `'single'` (one source, the cheapest unless `single=` is given) or `'all'` (work-conserving across all sources) |
| `estimates` | dict of MiB/s per source, read and updated in place. Pass the same dict across calls to carry estimates between segments or objects. |

`FetchResult` carries:
- `data`, `seconds`, `deadline`, `met`
- `cost_usd`, `bytes_by_source`, `statuses`
- `quarantined`, `cold_connections`
- `requests`: per-request telemetry tuples `(source, chunk, status, bytes, start_s, seconds)`

## 2. Source adapters

| adapter | use | notes |
|---|---|---|
| `HttpRangeSource(name, price_per_gb, base_url=…)` | any CDN or HTTP server that supports `Range` | falls back to skipping bytes if the server returns 200 |
| `S3CompatibleSource(name, price, signer=fn)` | S3, R2, B2, MinIO | `signer(object) → URL` (public or presigned). Credentials never enter the SDK. |
| zero-egress storage | R2, B2 with partner CDNs | an `S3CompatibleSource` with `price_per_gb=0` (request fees are not modelled per request) |
| `PeerSource(name, price, base_url=…, token=…)` | **authorised** peers only | the bearer token comes from the content owner's tracker. A peer is never trusted for integrity. |

Every adapter keeps a keep-alive connection pool per host. Connection reuse was the largest engineering effect measured: 11–12 pp of deadline reliability in iteration 2.

## 3. Scheduling policy

`policy.py` is a verbatim extraction of `research/policies.py` (`Context`, `Req`, `Policy`, `LpMpc`), so it is the code evaluated in iterations 2–5.

- **At every decision (≈ 50 ms or on a request completion):** solve the fluid min-cost LP over the remaining chunks and time. Each source's capacity is its estimated goodput × remaining time / safety, with safety 1.3.
- **Dispatch:** sources fetch the chunks the plan assigns them, and the cheapest holder may always fetch.
- **Plan infeasible:** use every source (work-conserving).
- **Kept from earlier iterations:**
  - adaptive timeouts
  - straggler-aware estimates
  - endgame duplication (first copy wins, the rest are cancelled)
  - 0.4 s back-off after a failure
- **Not included:** give-up after the deadline. It was harmful once lateness is priced (iteration 4).

## 4. Integrity

- **Per chunk:** SHA-256 against the manifest. A mismatch counts as a failed request, and the source is **quarantined** for the rest of the fetch.
- **Whole object:** SHA-256 checked before returning. A mismatch raises `FetchError`.
- **All sources quarantined:** raises `FetchError`.
- **Tests:** a corrupting peer is quarantined and the object still matches; an unauthorised peer (wrong token, 401) is never used.

## 5. Failure modes

| failure | behaviour |
|---|---|
| source down / connection refused | request fails; the source backs off 0.4 s and its estimate halves; other sources continue |
| outage mid-transfer (connection dropped) | partial bytes counted and priced; the chunk is re-queued |
| slow source / straggler | estimate capped from the overdue request; endgame duplicate on a faster source if the deadline is threatened |
| deadline missed | the fetch continues; `met=False`; it stops with `FetchError` at `max_seconds` (default 3 × deadline + 30 s) |
| every source unusable | `FetchError` |
| budget exceeded | `BudgetExceeded`, with in-flight requests cancelled |

## 6. Authorisation

The SDK fetches only from sources the caller configures. Peers need a per-peer token issued by the content owner. The test server returns 401 without it. The SDK itself has no tracker, no discovery and no NAT traversal. A production deployment needs:
- a tracker that issues short-lived tokens bound to (peer, object)
- user consent for upload
- per-user upload caps (Microsoft Delivery Optimization's default is 20 GB/month to internet peers)

## 7. Telemetry

`FetchResult.requests` gives per-request source, bytes and duration. `cold_connections` and `Source.setup_seconds` give connection setup. The pilot turns these into per-source throughput traces (`pilot/run_pilot.py`). No telemetry leaves the process; exporting it is the integrator's choice.

## 8. Integration effort (estimate)

| piece | engineer-weeks |
|---|---|
| embed `fetch()` in the launcher, updater or player loader (one platform) | 1 |
| manifest generation and signing in the publishing pipeline | 0.5 |
| source configuration and price table | 0.5 |
| peer authorisation (tracker, tokens), if peers are used | 1–2 |
| rollout, A/B comparison against the current path, monitoring | 1 |
| **total, one platform** | **≈ 4** (the Phase 6 base case; sensitivity 2–6) |

Each extra client platform (iOS, Android, TV, web) needs a port. This reference is Python only.

## 9. Pricing-model hypotheses (not validated)

| model | condition for it to work | what Phase 6 evidence says |
|---|---|---|
| share of savings (e.g. 20–30% of measured monthly savings) | the customer's savings against its cheapest simple fix must be well above the SDK's operating cost | savings against the simple fix were negative at typical volumes in every segment (`BEACHHEAD_ANALYSIS.md`), so there is nothing to share |
| per-seat or per-app licence | the customer values the deadline-aware scheduler for its own sake | the measured increment over a good conventional rule is 2–5% of bytes |
| OEM licence to an existing vendor (CDN, P2P-SDK or player vendor) | the vendor aggregates many PB/month, so 2–5% of bytes across its customers is material to the vendor | the only plausible route; untested |

## 10. Known limits

- Python reference only; not tuned for multi-Gbit/s throughput.
- Whole objects are held in memory. Streaming to disk is needed for multi-GB files at scale.
- Every source is assumed to hold the whole object. Partial holdings, such as peers with subsets, are supported by the policy but not yet exposed in `fetch()`.
- Prices are per byte sent. Request fees and commitments are not modelled per fetch.
