# IDAL: a scientific experiment on multi-source content delivery

This repository records a scientific experiment. It asks one question: can a delivery system that buys each piece of a file or video from the cheapest adequate source save money, at the same service quality, compared with how content is delivered today? The candidate sources are several CDN price tiers, edge caches and authorised peers.

The idea was given the best chance we could give it, over seven stages of work, from a first benchmark to a simulation of 1,000 users sharing one network. Each final evaluation followed a plan that was frozen before its data existed. The answer is **no genuine competitive advantage was found**. The savings that exist are real but small, a simple rule captures most of them, and changing the price paid for delivery (zero-egress storage, a budget CDN, free public hosting) beats every scheduling algorithm by a wide margin.

The result is published as it came out, together with the code, the frozen analysis plans and every deviation from them, so that anyone can check, reproduce or extend it.

## Contents

- [Status](#status)
- [The idea in one paragraph](#the-idea-in-one-paragraph)
- [What we found](#what-we-found)
- [How the experiment was run](#how-the-experiment-was-run)
- [The research path](#the-research-path)
- [Where to start reading](#where-to-start-reading)
- [Repository layout](#repository-layout)
- [Running the code](#running-the-code)
- [Limitations](#limitations)
- [Glossary](#glossary)
- [Licence](#licence)

## Status

**This is a concluded scientific experiment, and the repository stays one.**

- The research question has been answered for the settings tested. The reports state those settings and their limits.
- The code is research code. It exists so that the results can be checked, reproduced and extended. It is not a product, it is not maintained for production use, and it comes with no support.
- The economic analysis (Phase 6) was part of the experiment. It asked whether the measured savings would matter at real market prices. It is not a business plan.
- Negative results, deviations from the pre-registered plans and known bugs are reported, not removed.
- The repository is archived on GitHub, so it is read-only: it accepts no new issues, pull requests or commits. You are welcome to fork it, re-run it and build on it under the [licences](#licence).

## The idea in one paragraph

A file, a model shard or a video segment usually comes from a single CDN. Often other sources could serve the same bytes: a cheaper CDN tier, an edge cache at the ISP, or a peer on the same network that already holds the content. These are cheaper but slower or less reliable. **IDAL** splits each object into hashed chunks and, while the download runs, decides which source to buy each chunk from. The goal is the lowest total cost that still meets a deadline, or that still keeps a video buffer from running dry. Its main planner, `lp_mpc`, re-solves a small linear program at every decision point, using the latest measured source speeds (model-predictive control). The last stage extends this from one user to a whole network of users who share links, caches and peers.

## What we found

| question | answer | evidence |
|---|---|---|
| How much could perfect foresight save on a deadline download? | About **42%** at equal reliability (95% CI 40.3–43.2%), against a strong conventional baseline | [RESEARCH_REPORT.md](RESEARCH_REPORT.md) |
| How much does the best deployable planner save? | About **10–11%** (`lp_mpc`). Against the strongest conventional rule, only about 2.5% | [RESEARCH_REPORT.md](RESEARCH_REPORT.md), [ITERATION_4_REPORT.md](ITERATION_4_REPORT.md) |
| Does IDAL's source-subset search beat a simple deadline rule? | **No.** In iterations 1–2 it stays within ±1% of `cheap_deadline` at every reliability target | [RESEARCH_REPORT.md](RESEARCH_REPORT.md) |
| Does machine learning help? | **Marginally.** Under 1% of cost, and the gain reverses in some settings. The onset of a real 4G/5G throughput drop is hard to predict (AUC 0.63) | [ITERATION_4_REPORT.md](ITERATION_4_REPORT.md) |
| Is there a case where savings are large? | **Buffered video streaming**: 28–34% cheaper than the baseline at equal viewing quality, in simulation. The saving comes from buffer slack, not from ML | [ITERATION_4_REPORT.md](ITERATION_4_REPORT.md) |
| Would the savings matter at real market prices? | **No.** Against the cheapest simple alternative, the savings stay under 5% of delivery spend even at 20 PB/month, under an upper bound no scheduler reaches. The pre-registered threshold was 20% | [DECISION_MEMO.md](DECISION_MEMO.md), [BEACHHEAD_ANALYSIS.md](BEACHHEAD_ANALYSIS.md) |
| Does coordinating a whole network of users change this? | **No, it makes it worse.** At 1,000 users the best IDAL configuration costs **23.8% more** than the strongest conventional design (95% CI +16.7% to +33.8%), and it misses two service margins | [COMPETITIVE_ADVANTAGE_REPORT.md](COMPETITIVE_ADVANTAGE_REPORT.md) |
| What beats everything? | **Pricing.** At 1,000 users the same bytes cost $17 from zero-egress storage and $329 from a budget CDN, against $769 for the best conventional design and $952 for IDAL | [COMPETITIVE_ADVANTAGE_REPORT.md](COMPETITIVE_ADVANTAGE_REPORT.md) |

Two findings may be useful beyond this project:

1. **The opportunity lies in knowing the future, not in better allocation.** Giving the planner the true current speed of every source adds almost nothing (9.6% against 9.5%). Knowing in hindsight which strategy would be cheapest for each download is worth 37%. Real network drops are only weakly predictable, so that gain stays out of reach.
2. **Connection reuse matters more than any algorithm.** Turning off HTTP keep-alive costs every method 11–12 percentage points of deadline reliability.

## How the experiment was run

The experiment was designed to make a false positive hard:

- **Pre-registration.** Before each final evaluation, the hypotheses, metrics, margins, competitors and selection rules were written down and frozen in `research/PREREGISTRATION*.md`. Every later change is logged in the same file, with its date and reason.
- **Separate data splits.** Seeded workloads are split into train, dev and final. Every method is tuned on train or dev only. Each final split that was used was run exactly once.
- **Strong, fairly treated competitors.** Each baseline is tuned on the same data as IDAL. In the network-wide stage every competitor gets the same infrastructure and network information, and pays every cost, including control messages and coordinator compute.
- **Equal service before cost.** A cost saving counts only if service is non-inferior within fixed margins: deadline reliability, p95 completion time, video startup, rebuffering, bitrate and quality of experience. A cheaper method that serves users worse is not counted as saving money.
- **Uncertainty.** Paired cluster bootstrap with 95% confidence intervals, and Holm correction for multiple comparisons. A milestone counts as reached only if the lower bound of the confidence interval clears it. In the network-wide stage, gains smaller than the simulator's stated error (4%) are labelled inconclusive.
- **Upper bounds.** Clairvoyant oracles (linear and mixed-integer programs that know the future) show how much any algorithm could save at most.
- **Audits.** [research/AUDIT.md](research/AUDIT.md) lists the comparison bugs found and fixed. Citations and product claims were re-checked against their sources.

## The research path

Each stage started from what the previous one left open.

| stage | question | result | main documents |
|---|---|---|---|
| v0.1–v0.3 feasibility benchmark | Does a cost-aware multi-source downloader work on real HTTP transfers? | It works, but it is no better than a simple threshold rule | [BENCHMARK_V0.md](BENCHMARK_V0.md), `benchmark.py` |
| Iterations 1–2 | How much could be saved at all (oracle), and how close do real algorithms get? | Oracle about 42%; best deployable `lp_mpc` about 9.5% | [RESEARCH_REPORT.md](RESEARCH_REPORT.md) |
| Iteration 3 | Can a learned risk predictor close the gap? | 15.4%, but mostly from a "give up after the deadline" rule rather than from learning | [RESEARCH_REPORT.md](RESEARCH_REPORT.md) |
| Iteration 4 | Price lateness properly, use real 4G/5G traces, test streaming | Downloads about 11%; streaming 28–34% at equal quality; ML adds under 1% | [ITERATION_4_REPORT.md](ITERATION_4_REPORT.md) |
| Iteration 5 | A source-agnostic architecture for streaming at population scale | Pre-registered and partly run on dev; the final split was never run. Includes an HLS proof of concept on loopback | [research/PREREGISTRATION_V5.md](research/PREREGISTRATION_V5.md), `poc/` |
| Phase 6: economic analysis | Would the savings matter at real market prices, for any kind of customer? | No pre-registered gate met | [DECISION_MEMO.md](DECISION_MEMO.md), [BEACHHEAD_ANALYSIS.md](BEACHHEAD_ANALYSIS.md), [PILOT_REPORT.md](PILOT_REPORT.md), [SDK_SPEC.md](SDK_SPEC.md) |
| v6: network-wide program | Does coordinating many users, caches, peers and gateways create an advantage that conventional systems cannot copy? | No: 23.8% more expensive than the best conventional design | [COMPETITIVE_ADVANTAGE_REPORT.md](COMPETITIVE_ADVANTAGE_REPORT.md), [NETWORK_ARCHITECTURE.md](NETWORK_ARCHITECTURE.md), [COMPETITIVE_CAPABILITIES.md](COMPETITIVE_CAPABILITIES.md) |

[MULTI_USER_REPORT.md](MULTI_USER_REPORT.md) is an interim v6 report. It is superseded, and its numbers for arms that use peers are invalid because of a simulator bug that was fixed before the final runs. The file explains this at the top.

## Where to start reading

- **Five minutes:** the "Answer first" section of [COMPETITIVE_ADVANTAGE_REPORT.md](COMPETITIVE_ADVANTAGE_REPORT.md), then [DECISION_MEMO.md](DECISION_MEMO.md).
- **The single-user algorithms:** [RESEARCH_REPORT.md](RESEARCH_REPORT.md), then [ITERATION_4_REPORT.md](ITERATION_4_REPORT.md).
- **How a network-wide system was modelled:** [NETWORK_ARCHITECTURE.md](NETWORK_ARCHITECTURE.md).
- **What existing products already do:** [COMPETITIVE_CAPABILITIES.md](COMPETITIVE_CAPABILITIES.md) and [BEACHHEAD_ANALYSIS.md](BEACHHEAD_ANALYSIS.md). They cover CDNs, zero-egress storage, peer-assisted delivery SDKs, Microsoft Delivery Optimization and similar systems.
- **Checking the method:** the `research/PREREGISTRATION*.md` files and [research/AUDIT.md](research/AUDIT.md).

## Repository layout

| path | contents |
|---|---|
| `benchmark.py` | v0.1–v0.3 feasibility benchmark: real HTTP transfers over loopback |
| `research/` | iterations 1–5: trace generators, chunk-level simulator, oracles, planners (`lp_mpc` and others), risk and ML controllers, streaming benchmark, real-trace loaders, analysis scripts and pre-registrations |
| `research/netsim/` | v6: flow-level multi-user network simulator, competitor architectures, network-wide coordinator, MILP oracle, statistics and report generators |
| `research_results*/` | results of each stage (`research_results` is iteration 1, `_v2` to `_v6` the later ones, `_phase6` the economic desk model) |
| `results*/` | v0.1–v0.3 benchmark results |
| `sdk/` | a research prototype of a client library (`idal_sdk`), built in Phase 6 to run the pilot and to estimate the integration effort. It fetches an object from several authorised sources by a deadline, verifying every chunk |
| `poc/` | iteration 5 proof of concept: a multi-source HLS video player on loopback with emulated networks |
| `pilot/` | harness for a pilot on real independent hosts. Only an emulated run exists |
| `analyzer/`, `data_request_kit/` | tools to analyse delivery bills and logs, and to request and anonymise such data. No outside data was ever received |

## Running the code

Requirements:

- Python 3.10 or later.
- The benchmark, iterations 1–5, the SDK and the proof of concept use only the standard library.
- The v6 network simulator (`research/netsim/`) also needs NumPy and SciPy 1.9 or later.

Commands are shown for Windows (`py -3`); on Linux or macOS use `python3`.

```powershell
py -3 benchmark.py
```

Runs the original feasibility benchmark on loopback, with no external network traffic.

```powershell
py -3 -m unittest research.test_research
```

Runs the tests for iterations 1–4.

```powershell
py -3 -m unittest research.netsim.test_netsim
```

Runs the tests for the v6 network simulator.

```powershell
py -3 -m unittest discover -s sdk/tests -t sdk
```

Runs the SDK tests.

```powershell
py -3 research/netsim/smoke.py household_mixed,game_release 100 2
```

Runs a quick comparison of the v6 architectures that is not part of any pre-registered analysis: 2 workload families, 100 users, 2 simulated hours.

```powershell
py -3 poc/system.py --method lp_mpc --port 8800
```

Starts the streaming proof of concept. Open http://127.0.0.1:8800 in a browser.

Each report ends with, or links to, the exact commands that produced it. Every workload is seeded, so re-running a final split reproduces the same numbers. The v6 final runs (`research_results_v6/final/run_final.sh`) are long; they were run in parallel worker processes.

## Limitations

- **Simulation and emulation only.** Every result comes from simulators, or from loopback servers that emulate network speeds in software. The pilot on independent internet hosts was never run, because no such hosts were available.
- **No real customer data.** The economic analysis uses public list prices from November 2026, not real bills.
- **Simulator accuracy.** The v6 flow-level simulator was checked against the chunk-level simulator of earlier iterations. The pre-registered check failed on small downloads, and it was replaced, before any v6 dev workload was run, by the same check at the 256 MiB size of the v6 workloads. That decision is documented in `research/PREREGISTRATION_V6.md` §8. Differences smaller than about 4% are inside the simulator's error.
- **Some data is not in the repository.** Raw v6 result files larger than 1 MB (up to 78 MB) are not committed; the scripts regenerate them. The real 4G/5G traces belong to third parties and must be downloaded separately; [ITERATION_4_REPORT.md](ITERATION_4_REPORT.md) lists the sources and their licences.
- **Not run:** the 10,000-user v6 scale run and the iteration 5 final split.
- **No ML forecaster was built for v6**, so v6 does not answer whether ML would help there.

## Glossary

| term | meaning |
|---|---|
| CDN | content delivery network; paid per GB delivered, at different price tiers |
| edge cache | a cache inside an ISP or site network that keeps popular content close to users |
| peer | another authorised user's device that already holds the content and can serve it |
| deadline download | a download that must finish by a given time, such as a game patch before launch |
| `lp_mpc` | the main IDAL planner: a linear program re-solved at every decision as source speeds change |
| `cheap_deadline` | a simple rule: use cheap sources while they can still meet the deadline, otherwise add the CDN |
| `hybrid_aware` | the baseline of iterations 1–4: all sources at once, with the same deadline-aware transfer features as IDAL |
| `shared_fair` | the strongest conventional design in v6: peers, caches and fair sharing of household links, similar to Microsoft Delivery Optimization |
| oracle | a planner that knows the future; it gives an upper bound on possible savings |
| non-inferiority margin | how much worse a method may be on a service measure and still count as equal service |
| pre-registration | a plan frozen before the final data exists, so the analysis cannot be fitted to the result |

## Licence

- **Code:** MIT, see [LICENSE](LICENSE).
- **Documentation and results:** CC BY 4.0. That covers the Markdown documents, the result and data files, and the data-request templates. [LICENSE-DOCS.md](LICENSE-DOCS.md) lists exactly what is covered, how to credit the work, and what neither licence covers.
