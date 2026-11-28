# IDAL Phase 6: independent-network pilot

**Status: the genuine independent-internet pilot has NOT been run.** No independent hosts were available on 2026-11-28 (team answer in chat). Everything below is **EMULATED**: loopback (127.0.0.1) servers with software pacing. Under `research/PREREGISTRATION_PHASE6.md` section 5.3 this run **cannot pass the pilot gate**. It tests the harness only.

## What was built

| file | role |
|---|---|
| `sdk/idal_sdk/testserver.py` | Range-capable source server. Optional bearer-token authorisation, pacing, outages and corruption. Logs every response (bytes, start, duration) as the per-source upload trace. Unpaced on a real host, it is a genuine source. |
| `pilot/run_pilot.py` | Runs one workload (objects × deadlines × repeats) through `single_cheapest`, `all_sources` and `lp_mpc`. Method order rotates per cell. Every fetch starts with fresh connection pools. Records cost, completion time, deadline met, integrity, cold connections, TCP setup time and per-request goodput. |
| `pilot/emulated.py` | Loopback configuration used for the run below |

### To run the real pilot (needs ≥ 3 independent hosts the team already controls)

1. On each host, put the beachhead objects in a folder. Use real multi-GB files the team may redistribute, such as an open-licence model shard or the team's own patch file.
2. Start a source on each host:

   ```powershell
   py -3 -m idal_sdk.testserver --dir <folder> --host 0.0.0.0 --port 9001 --token <per-peer token> --log upload.jsonl
   ```

   Run it from `sdk/`. Opening ports or using a tunnel on residential connections is a host-owner decision.
3. Build the manifests on the client from the same files (`idal_sdk.build_manifest(name, path=...)`).
4. Write `pilot/config.json` with `"network_label": "independent_internet"`, one `sources` entry per host with its *real* price, and `hosts` describing each access link.
5. Run the pilot:

   ```powershell
   py -3 pilot/run_pilot.py --config pilot/config.json --out pilot/results/real1
   ```

6. Collect each host's `upload.jsonl`. Then recalibrate the simulator once from `summary.json → source_throughput` and the upload logs (Phase 6 rule: one recalibration, real data only).

## Emulated run (2026-11-28, loopback, **EMULATED**)

**Setup**
- **Workload:** 2 objects × 48 MiB ("model shards"), 4 MiB chunks, deadlines of 30 s (slack) and 6 s (tight), 2 repeats, 3 methods: 24 fetches.
- **Sources:**
  - `r2_bucket`: zero-egress bucket, $0/GB, about 5 MiB/s with a random walk
  - `budget_cdn`: $0.005/GB, 15 MiB/s
  - `peer_home`: authorised peer, $0/GB, 2 MiB/s, offline 20 s in every 90 s
- **Prices:** list-based, from `BEACHHEAD_ANALYSIS.md`.
- **Raw output:** `pilot/results/emulated/`, containing `fetches.jsonl`, `summary.json`, `upload_traces.jsonl` and `config.json`.

| method | deadlines met | integrity | $/GB | median s | p95 s | cold connections | MiB by source (30 s / 6 s deadline) |
|---|---|---|---|---|---|---|---|
| `single_cheapest` (R2 only) | 5/8 (62.5%) | 100% | $0.0000 | 6.67 | 10.95 | 32 | R2 192 / 192 |
| `all_sources` (work-conserving) | 8/8 | 100% | $0.0030 | 2.54 | 3.44 | 73 | CDN 112 / 116, R2 64 / 64, peer 16 / 12 |
| `lp_mpc` + connection reuse | 8/8 | 100% | $0.0015 | 4.56 | 6.84 | 61 | 30 s: R2 160, peer 32, CDN 0; 6 s: CDN 116, R2 64, peer 12 |

**Non-inferiority of `lp_mpc`** (download margins: deadline success −2 pp, p95 completion +10%, 100% integrity):

| against | deadline diff | p95 ratio | cost | point result |
|---|---|---|---|---|
| `single_cheapest` | +37.5 pp | 0.62 | costs $0.0015/GB more | non-inferior |
| `all_sources` | 0 pp | **1.99** | 49% cheaper | **fails the p95 margin** |

**What the emulated run shows (harness level only)**
- **Integrity:** 100% of fetches passed chunk and whole-object SHA-256 checks. A corrupting or unauthorised peer is quarantined or rejected. `sdk/tests` covers this; the pilot workload had no corrupting source.
- **Cost against service:**
  - With 30 s of slack, `lp_mpc` used only the free sources and met every deadline.
  - With a 6 s deadline, it bought the CDN capacity it needed and met every deadline.
  - It halves `all_sources`' cost by finishing later inside the slack. That makes its p95 completion time about twice as long. The pre-registered +10% p95 margin therefore fails against `all_sources`, as the margin is written.
  - Whether completion time inside the slack matters is a product question. The margin was not changed.
- **Absolute money is tiny:** $0.0015/GB saved against `all_sources` is about $1.50 per TB.
- **Per-request goodput** (`summary.json → source_throughput`) and **TCP connect time** are recorded. On loopback the connect time is about 0.6 ms. The emulated setup delay sits server-side after `accept()`, so it lands in the first request, not in `connect()`. On real hosts the client measures true TCP setup, and TLS setup lands in the first request.
- n = 8 fetches per method: a harness check, not a statistical result. No CIs are given.

## Gate 3 (pilot) status

**Not met:** no genuinely independent-network run exists. The real pilot needs at least these inputs from humans:
- 3 hosts on independent access networks, for example two residential connections and one existing VM
- permission to open a port or run a tunnel on each
- real beachhead objects that may be redistributed between those hosts
