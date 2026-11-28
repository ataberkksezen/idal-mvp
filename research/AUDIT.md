# Phase A audit: issues that could invalidate comparisons

Audited on 2026-11-28. Covers `benchmark.py` (v0.2, HTTP), `research/` (simulator v1, policies, oracle, analysis) and every results folder. Earlier results are kept unchanged:

- `results/`, `results-repeat/`, `results-v2/`, `results-v3/`, `results-random/`
- `benchmark.v0.1.py.bak`

The test suite (`py -3 -m unittest research.test_research`, 12 tests) passed before any change below.

The status column uses these labels:
- **fixed vN:** corrected in that version.
- **mitigated:** reduced, not removed.
- **open:** still present and documented.
- **not an issue:** checked and found sound.

| # | Area | Finding | Effect on comparisons | Status |
|---|---|---|---|---|
| 1 | Future-information leakage | Deployable policies get a `Context` with only static metadata: sources, prices, connection limits, advertised chunk availability, chunk size and deadline. They also see their own request outcomes. The simulator never passes the trace. Tests check both the interface and the policy module's imports. | None found. | not an issue |
| 2 | Oracle diagnostics | `lp_mpc_nowcast` reads true *current* goodput. It is labelled diagnostic and excluded from the reference choice, the deployable envelope and all "deployable" claims. | None, while labelled. | not an issue |
| 3 | Concurrency fairness | All methods share the same per-source connection limits within a trace. `benchmark.py` allows 1 request per source for every method. | Fair, but `benchmark.py` underrepresents latency hiding. | not an issue (sim) / open (benchmark.py) |
| 4 | Connection setup overhead | `benchmark.py`'s `fetch()` opens a new TCP connection per chunk, with no keep-alive. Simulator v1 models neither setup cost nor reuse. The HTTP replay check showed this makes real transfers slower than simulated ones on tiny, tight-deadline traces, which triggers extra endgame duplicates. | v1 understates per-request overhead and favours strategies that issue many requests. | **fixed v2**: per-source handshake cost on cold connections, keep-alive reuse, and connections reset by outages and loss events. A no-reuse ablation is included. |
| 5 | Shared bottlenecks | v1 has a receiver (last-mile) cap, but no shared upstream links between sources. | v1 treats peers as having independent upstreams. | **fixed v2**: upstream groups with their own caps, and an oracle capacity function that is valid for this laminar (nested) cap structure. |
| 6 | Wasted transfers | The simulator charges every byte sent, including failed, timed-out, cancelled and duplicate transfers. The HTTP replay counts bytes the server wrote. With large loopback socket buffers this overstated the cost of cancelled transfers. | Inflated HTTP cost for cancel-heavy strategies. | fixed in `http_replay.py` (`SO_SNDBUF` = 64 KiB); open in `benchmark.py` |
| 7 | Cost calculation | Normalised cost = total price × MiB sent / (file MiB × CDN price). Headers and handshakes are not priced. | Small: about 1 KiB per request against chunks of 128 KiB–1 MiB. | open (documented) |
| 8 | Timing on Windows | `benchmark.py` sleeps once per 64 KiB block with no correction, so sleep overshoot accumulates. The earlier runs show this: cdn_only took 2.35 s here against 2.07 s on Linux. | Makes HTTP results slower on Windows, roughly uniformly across methods. | mitigated v2: the replay server paces against an absolute schedule; the simulator is unaffected (deterministic) |
| 9 | Scenario-specific hardcoding | `benchmark.py`'s four scenarios hardcode rates, and the policies' prior estimate of 4 MiB/s sits inside those scenarios' rate range. Simulator policies use the same 4 MiB/s prior on every trace, even though per-trace rates span 0.3–15 MiB/s. The gate and IDAL decisions depend strongly on this prior before observations arrive. | A prior that happens to suit some traces biases early decisions. It doesn't favour any family by design, but it is untuned. | **addressed v2**: added an early-probe variant that measures every source before planning |
| 10 | IDAL bound | IDAL's exclusive-chunk check counts only missing chunks, not in-flight ones, so it is optimistic near the end. Kept as-is to compare the algorithm as defined. | Slightly favours fewer sources. | open (by design) |
| 11 | Cache bias | HTTP chunks are generated in memory on both sides, and no disk cache affects either method. The simulator has no caching. | None. | not an issue |
| 12 | Oracle validity | The LP lower bound is checked against every run that met its deadline (zero violations on 2,500 traces × 82 configs). The exact solver replays in the simulator at the predicted cost. Missing: an independent brute-force check on small instances. | — | **fixed v2**: a brute-force validation test was added |
| 13 | Independent connections | In v1, congestion is correlated across cheap sources, but noise and outages are independent per source. | Fine, but no "multiple simultaneous failures" family. | **fixed v2** (scenario families) |
| 14 | Packet loss | v1 has no loss model apart from reduced goodput. | Missing failure mode. | **fixed v2**: loss bursts reset in-flight transfers and connections on a source |
| 15 | Train/test separation | v1 splits differ only by seed, from one distribution. | Tests generalisation within the distribution only. | **fixed v2**: whole scenario families and parameter ranges are held out of train/dev |
| 16 | Prior held-out data | Seeds 1000–1023 of `benchmark.py --scenarios random` were inspected earlier. They use a different generator and are never used as final data. | — | not an issue |
| 17 | Hash-order tie-breaks (found in iteration 3) | Policies and the oracle iterated over Python sets, whose order depends on the per-process string-hash seed. This affected: `lp_mpc`'s cheapest-holder test among equally priced sources, such as two free peers; the approx oracle's candidate lists; and float sums in the capacity function and the chance policy's feasibility check. Results therefore varied between runs and between worker processes. | Small: re-running the v2 final split with the fix changes 24 of 150,880 deadline outcomes and 1,250 run costs (53 of 92 configs). No headline figure changes at the reported precision; `lp_mpc[s=1.3,d=1.0,probe]` mean cost goes from 0.6901 to 0.6903. | **fixed**: ties broken by source order; sums taken in source order. A test runs every v2 config and the LP bound under two hash seeds and requires identical output. It fails on the old code. |
