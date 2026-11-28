# IDAL iteration 4: continuous predictive acquisition

Session of 2026-11-28. The code is in `research/` and the results are in `research_results_v4/`. The plan was frozen in `research/PREREGISTRATION_V4.md` before any final trace was generated, and both final splits (2,040 downloads and 508 streaming sessions) were run once. Earlier results are untouched.

## Answer first

1. **Once lateness is priced and every competitor gets the same give-up rule, nothing beats `lp_mpc` by much.**
   - At the primary objective (κ = 0.5), the best method saves **11.4%** [10.2–12.6] in service-adjusted cost (J) against `hybrid_aware`. That method is the ML controller, and plain `lp_mpc` saves 10.8% [9.7–12.0].
   - The continuous non-ML controller matches `lp_mpc`: 10.7%, or −0.2% [−0.3, −0.0] against it.
   - **The 30% target is not met for downloads** in any group, at any κ.
2. **ML gives a small, real, but practically marginal gain.** At κ = 0.5 the ML controller is 0.8% [0.5–1.1] better than the non-ML controller using the same actions, with equal success (−0.0 pp [−0.7, +0.6]).
   - That passes the pre-registered "adds value" test, but the gain is under 1% of cost.
   - It reverses at κ = 0 (−2.3%), and is absent on real-trace scenarios (−0.2% [−1.2, 0.7]).
   - On held-out families it is +1.1%, but its success there is not equivalent: −1.2 pp, CI down to −2.6 pp.
3. **The iteration-3 give-up gain was mostly an artefact of not pricing lateness.**
   - The same rule saves 4.3–4.9% for *every* competitor when lateness is free.
   - With any lateness penalty it becomes harmful. At κ = 0.5, `lp_mpc` + give-up is −4.2% and `risk_switch_v3` is −5.1% against `hybrid_aware`; plain `lp_mpc` is +10.8%.
4. **The expanded action space has little headroom.**
   - With perfect foresight, re-deciding among these 9 modes reaches 16.5% J savings, only 6.4% [5.9–6.8] better than `lp_mpc`.
   - A *single* hindsight-best mode, fixed from the start, gets 16.2%. Re-deciding during the download adds almost nothing even with foresight.
   - The foresight ceilings remain large: the best known schedule saves 40.3% in cost and the fluid LP bound allows 56.1%. That room is not reachable through these modes.
5. **Streaming is where real savings appear, from buffer slack, not from ML.**
   - In the segment-based streaming benchmark (60 s videos, the same adaptive bitrate for every method), `lp_mpc` is **28.4%** [26.5–30.5] cheaper than `hybrid_aware` at equal QoE: −0.05 to +0.09 per segment, equal stalls.
   - On sessions driven by real 4G/5G traces it is **34.2%** [30.7–37.7] cheaper at equal QoE. That lower bound clears 30%.
   - The ML controller is 30.4% cheaper, but at measurably lower QoE (−0.53 [−0.71, −0.36]), so it is not equivalent service.
6. **Real cellular throughput is persistent, but drop onsets are hard to predict.**
   - A last-value forecast of the next second has a median error of about 22%, against about 130% once the same data is shuffled in time.
   - The onset of a drop below 30% of recent throughput is only weakly predictable: AUC 0.63 overall, 0.71–0.77 on Irish 5G, near chance elsewhere.
   - A ridge auto-regressive forecaster ("lightweight ML") is no better than an EWMA.

**Conclusion.** IDAL-style delivery saves substantial cost without hurting the user only where there is slack to exploit, chiefly the streaming buffer: about 28–34% there. For deadline downloads it saves about 11%. Machine learning adds under 1%, and not robustly. The planner (`lp_mpc`) and good estimates carry the result; prediction does not.

## 1. Objective and fairness changes

- **Service-adjusted cost:** J_κ = normalised cost + κ · lateness / deadline, with κ ∈ {0, 0.5, 2}.
  - Primary κ = 0.5: missing a deadline by one full deadline costs half a CDN-only download.
  - Also reported: success (Wilson CI), mean lateness on misses, wasted traffic, decision time and median completion-time ratio.
- **Give-up for every competitor:** `policies.GiveUp` wraps any policy. After the deadline it uses cheap sources only, and the backup only for chunks no cheap source holds. Each of `hybrid_aware`, `cheap_deadline`, `lp_mpc` and `idal` is run with and without it.
- **Strongest competitor per κ:** chosen on train and frozen. It is `lp_mpc+giveup` at κ = 0 and `lp_mpc` at κ = 0.5 and κ = 2.

**Give-up effect on the final split (2,040 traces), κ = 0, against the same policy without it:**

| policy | cost savings from give-up | lateness on misses, without → with |
|---|---|---|
| `hybrid_aware` | 4.9% [4.2, 5.6] | 1.70 s → 3.62 s |
| `lp_mpc` | 4.3% [3.8, 4.8] | 1.74 s → 3.68 s |

## 2. Expanded action space (`research/cpa.py`)

- **When it decides:** the controller re-decides at every 10% of the deadline, continuing up to 3× the deadline, and on every failed request.
- **The 9 modes it chooses from:** these set source allocation, backup capacity, safety margin and concurrency.
  - cheap-only
  - the cost LP at safety 1.0, 1.3, 1.6 or 2.2
  - two insured LPs, with cheap capacity derated to 30% or 10%
  - all sources
  - one connection per source
- **Kept in every mode:** timeouts, straggler detection, and endgame duplicates where the first copy wins and the rest are cancelled.
- **Chunk size is not adjustable** in this simulator. The fluid LP bound treats work as infinitely divisible, so it already bounds what flexible chunking could add.
- **Controllers, all with the same actions and observations:**
  - **rule:** thresholds on the capacity margin of cheap sources and of all sources, by Hall's condition.
  - **forecast:** the same rule on statistical forecasts (EWMA mean − 1 sd, times an availability estimate).
  - **ml:** one-step policy improvement. Per mode, logistic and ridge models predict P(meet), cost and lateness after "take this mode now, then follow the rule". They were trained on 2,400 training traces × every epoch × all 9 modes, with λ chosen by 5-fold out-of-fold simulation.
- **Rollouts are exact counterfactuals:** a forced rollout reproduces the base run exactly (tested).

## 3. Download results (untouched `v4final`, 2,040 traces)

Savings are against `hybrid_aware` (success 65.9%, cost 0.726).

| method | success | diff (pp) [95% CI] | cost savings | J0.5 savings [95% CI] | J2 savings | lateness (s) | waste | ms/download |
|---|---|---|---|---|---|---|---|---|
| `cheap_deadline` | 67.3% | +1.4 [+0.7, +2.1] | 8.2% | 8.7% [7.6, 9.9] | 9.4% | 1.74 | 7.3% | 2.9 |
| `lp_mpc` | 67.4% | +1.5 [+0.8, +2.3] | 10.8% | 10.8% [9.7, 12.0] | 10.9% | 1.74 | 7.0% | 14.7 |
| `lp_mpc+giveup` | 67.4% | +1.5 | 14.6% | −4.2% [−7.4, −1.4] | −32.7% | 3.68 | 6.6% | 13.8 |
| `idal` | 64.5% | −1.4 [−2.1, −0.7] | 11.4% | 8.4% | 3.9% | 1.65 | 9.2% | 6.2 |
| `risk_switch_v3` | 67.0% | +1.1 | 16.3% | −5.1% | −37.3% | 3.84 | 6.9% | 15.8 |
| `rule_plain[k=0.5]` | 66.6% | +0.7 [−0.1, +1.5] | 10.7% | 10.7% [9.5, 11.9] | 10.6% | 1.70 | 7.0% | 14.0 |
| `rule_forecast[k=0.5]` | 66.9% | +1.0 | 10.6% | 10.6% | 10.7% | 1.71 | 7.0% | 13.6 |
| **`ml[k=0.5]`** | 66.5% | +0.6 [−0.2, +1.5] | 11.8% | **11.4% [10.2, 12.6]** | 10.7% | 1.75 | 6.6% | 20.5 |
| `rule_plain[k=0]` | 66.5% | +0.6 | 16.0% | −7.1% | −41.8% | 4.06 | 6.6% | 14.9 |
| `ml[k=0]` | 66.6% | +0.7 | 14.0% | 0.0% | −21.1% | 3.29 | 6.4% | 20.7 |
| hindsight fixed mode (foresight) | 69.9% | +4.0 | 17.0% | 16.2% | 15.0% | 1.88 | 4.9% | — |
| hindsight switching (foresight) | 69.8% | +3.9 | 16.3% | 16.5% | 16.8% | 1.78 | 5.1% | — |

Cost ceilings at the baseline's per-trace outcome (foresight): best known schedule **40.3%**, fluid LP bound **56.1%**.

### Pre-registered increments (all traces)

| comparison | κ = 0 | κ = 0.5 | κ = 2 |
|---|---|---|---|
| CPA rule against strongest competitor (J savings) | +1.5% [1.2, 1.9]; success −0.9 pp [−1.3, −0.5] | −0.2% [−0.3, −0.0] | −0.3% [−0.5, −0.2] |
| statistical forecast against plain rule | +0.8% [0.5, 1.0] | −0.0% [−0.1, 0.0] | +0.1% [−0.0, 0.2] |
| **ML against CPA rule** | −2.3% [−2.8, −1.8] | **+0.8% [0.5, 1.1]**, success −0.0 pp [−0.7, +0.6] | +0.9% [0.4, 1.4] |
| ML against strongest competitor | −0.7% [−1.1, −0.2] | +0.6% [0.3, 0.9], success −0.9 pp [−1.4, −0.3] | +0.6% [0.1, 1.1] |
| hindsight switching against strongest competitor | +2.0% | +6.4% [5.9, 6.8] | +6.6% |

### By group (J0.5 savings against `hybrid_aware`; success difference in brackets)

| group | `lp_mpc` | CPA rule | ML | ML against rule | hindsight switching | best known (cost) |
|---|---|---|---|---|---|---|
| final_iid (760) | 9.3% | 9.3% | 10.2% | +1.0% [0.4, 1.7] | 16.3% | 42.9% |
| final_heldout_family (500) | 10.1% | 10.2% | 11.1% (−0.8 pp) | +1.1% [0.3, 1.8], success −1.2 [−2.6, +0.2], **not equivalent** | 18.1% | 44.9% |
| final_extended_range (380) | 10.7% | 10.0% | 10.7% | +0.8% [0.3, 1.3] | 12.8% | 25.3% |
| final_real (400) | 15.7% | 15.9% | 15.8% | −0.2% [−1.2, 0.7] | 22.6% | 52.4% |

Reliability:
- **Equivalent to the baseline overall:** `lp_mpc`, the CPA rule and ML all are.
- **Extended ranges:** all three improve success by 3.7–5.0 pp, because `hybrid_aware` misses more there.
- **IDAL:** remains 1.4 pp less reliable than the baseline overall, which fails the equivalence margin in held-out families (−2.2 pp, CI to −3.8).

Overhead:
- `lp_mpc` and the CPA controllers spend about 14 ms of decision time per download, and ML about 21 ms; that is 0.1–0.3 ms per decision.
- Wasted traffic is 6–7% of the file, against 9% for the baseline.

## 4. Real network traces (`research/real_traces.py`)

**Datasets** (downloaded with permission to `research_data/real_traces/`):

| dataset | origin | what | resolution | licence |
|---|---|---|---|---|
| Ghent 4G | van der Hooft et al., IEEE Comm. Letters 2016 | 40 LTE logs, Ghent 2015–16 (foot, bicycle, bus, tram, train, car); HTTP download of a large file | ~1 s, bytes received | none stated; citation requested |
| NYU-METS samples | Mei et al., PAM 2019 | 7 LTE iPerf TCP logs (NYC subway, bus, rail) | 1 s, Mbit/s | ODbL 1.0 / DbCL 1.0 |
| Irish 5G | Raca et al., MMSys 2020 (uccmisl/5Gdataset) | 21 file-download sessions, static and driving | 1 s, kbit/s from G-NetTrack Pro | GPL-3.0 |

- **Total:** 68 series and about 21 hours, split by file 60/20/20 into train, dev and final.
- **Limitations:**
  - These are single-client cellular throughput logs, not peer or edge upload capacities.
  - They are measured by the throughput of one TCP flow, so they include TCP's own dynamics.
  - The Irish idle samples are carried forward.
  - NYU-METS has no file in the final pool.
  - The scenarios mean-match each window to v2 source rates. That keeps the real temporal *shape*, including real outages, but not the real *level*.

**Predictability** (predictors fitted on train files, tested on held-out dev+final files; median absolute log error of the next-H-second mean):

| H | last value | EWMA | harmonic mean (5) | ridge AR (ML) | global median | last value, time-shuffled |
|---|---|---|---|---|---|---|
| 1 s | **0.20** | 0.26 | 0.35 | 0.45 | 1.05 | 0.84 |
| 3 s | 0.25 | **0.25** | 0.36 | 0.32 | 1.00 | 0.67 |
| 10 s | 0.31 | **0.25** | 0.36 | 0.31 | 1.04 | 0.64 |

**Drop-onset AUC** (the source is healthy now; does it fall below 30% of its EWMA within 3 s?):
- **Real:** 0.628 overall. By transport mode: Irish 5G driving 0.77 and static 0.71; Ghent and NYU modes are near or below chance, with onsets rare (0.4–3.7%).
- **Synthetic (v2 generator):**
  - near chance for the random-failure families: unpredictable_failures 0.58, cheap_sudden_congestion 0.56, packet_loss 0.33
  - higher for gradual processes: cdn_gradual_congestion 0.86, receiver_bottleneck 0.85
  - 0.42 for predictable_congestion: its periodicity isn't visible to these features
- **Interpretation:**
  - Real throughput is far more *persistent* than shuffled data, and estimation already exploits that persistence.
  - Genuine advance warning of drops exists only weakly, and only in the 5G data.
  - That fits the download result: the ML controller gains nothing on real-trace scenarios (−0.2%).

## 5. Streaming benchmark (`research/streaming.py`; untouched `v4sfinal`, 508 sessions)

**Model:**
- A 60 s video in 2 s segments, with a buffer of at most 20 s.
- Playback starts after the first segment. A stall lasts until the late segment arrives.
- Bitrate follows the same buffer-based ABR for every method (BBA-0, ladder of 4.2–33.6 Mbit/s).
- QoE follows the linear form of Yin et al. 2015 (per segment, Mbit/s; stall and startup penalties at the top bitrate).
- Each segment is one download whose deadline steers the buffer toward 10 s. This rule is the same for every method; it was fixed on dev because a "deadline = whole buffer" rule let cost-minimising methods drain the buffer and lose quality.

**Results against `hybrid_aware` (cost 0.607, QoE 25.57):**

| method | cost savings [95% CI] | stall s/session | sessions with a stall | startup (s) | Mbit/s | QoE diff [95% CI] | waste | ms/session |
|---|---|---|---|---|---|---|---|---|
| `cheap_deadline` | 26.1% [24.4, 28.0] | 0.002 | 0.4% | 0.47 | 27.4 | −0.08 [−0.17, +0.00] | 4.1% | 33 |
| **`lp_mpc`** | **28.4% [26.5, 30.5]** | 0.002 | 0.4% | 0.48 | 27.4 | **+0.02 [−0.05, +0.09]** | 3.6% | 151 |
| `lp_mpc+giveup` | 28.8% [26.8, 30.9] | 0.046 | 3.1% | 0.48 | 27.2 | −0.21 [−0.30, −0.12] | 3.5% | 150 |
| `idal` | 27.2% | 0.001 | 0.2% | 0.75 | 27.4 | −0.33 [−0.40, −0.26] | 4.1% | 82 |
| `rule_plain[k=0.5]` | 28.3% | 0.002 | 0.4% | 0.48 | 27.4 | −0.04 [−0.11, +0.02] | 3.6% | 165 |
| `ml[k=0.5]` | 30.4% [28.5, 32.5] | 0.002 | 0.4% | 0.48 | 27.0 | **−0.53 [−0.71, −0.36]** | 4.0% | 230 |

**By group, `lp_mpc` at equal QoE:**

| group | savings [95% CI] |
|---|---|
| stream_iid | 26.0% [22.9, 29.2] |
| stream_heldout_family | 25.7% [21.9, 30.2] |
| stream_real | **34.2% [30.7, 37.7]** |

**What it means:**
- **Buffer slack is what makes cheap sources usable.** A segment needed 10 s from now can come from a slow peer. Every deadline-aware method exploits this, the simple `cheap_deadline` included (26–33%).
- **Give-up adds stalls** (3.1% of sessions), for 0.4 pp more savings.
- **ML buys about 2 pp more savings with lower quality:** fewer top-bitrate segments and more switches. That is not equal service.

## 6. Real-transfer validation (HTTP replay)

The pre-registered check replayed 40 final traces (stride sample, ≤ 8 MiB) over loopback HTTP with the keep-alive client (`research_results_v4/http_final/`). The simulated column is for the same 40 traces.

| method | HTTP success | simulated success | outcome agreement | HTTP cost | HTTP J0.5 | J0.5 savings against hybrid, HTTP / simulated |
|---|---|---|---|---|---|---|
| `hybrid_aware` | 67.5% | 77.5% | 90.0% | 0.679 | 0.808 | — |
| `lp_mpc` | 77.5% | 77.5% | 95.0% | 0.596 | 0.710 | 12.1% / 9.3% |
| `lp_mpc+giveup` | 70.0% | 77.5% | 92.5% | 0.550 | 0.726 | 10.1% / 5.2% |
| `rule_plain[k=0.5]` | 70.0% | 75.0% | 95.0% | 0.598 | 0.716 | 11.4% / 9.8% |
| `ml[k=0.5]` | 75.0% | 77.5% | 92.5% | 0.586 | 0.704 | 12.9% / 11.9% |

- **Agreement with the simulator:** deadline outcomes agree on 90–95% of runs.
- **Real transfers are slower:** HTTP costs are 2–6% higher, and successes 0–10 pp lower, because transfers near the deadline run late.
- **The ordering holds over HTTP:** `lp_mpc`, the CPA rule and ML are all about 11–13% better than `hybrid_aware` in J0.5. With 40 traces, the 0.8-point ML-over-`lp_mpc` difference cannot be resolved over HTTP.

## 7. Negative results

- The ML controller does not improve on the non-ML rule when lateness is free (κ = 0): −2.3%.
- It does not improve on real-trace scenarios: −0.2% [−1.2, 0.7].
- On held-out families it is not reliability-equivalent: −1.2 pp, CI to −2.6.
- Statistical forecasting (EWMA mean and spread) adds 0.0–0.8%.
- A ridge AR forecaster does not beat an EWMA on real throughput.
- Continuous re-deciding adds nothing over `lp_mpc` at κ ≥ 0.5, and even with foresight, switching beats the best single mode by only 0.3 pp.
- The iteration-3 `risk_switch` is 5% *worse* than `hybrid_aware` once lateness is priced at κ = 0.5.
- IDAL's subset search remains less reliable than `cheap_deadline` and `lp_mpc`, in downloads and in streaming (startup 0.75 s against 0.48 s, QoE −0.33).

## 8. Limitations

- **Still a simulator.** The streaming model has no TCP dynamics inside segments, a fixed ABR and one QoE model.
- **Real traces drive only the shape of cheap-source goodput.** Levels are mean-matched to the synthetic ranges, and the CDN remains synthetic.
- **The ML is deliberately lightweight:** linear and logistic models with one-step policy improvement. A richer learner would need more optimisation headroom than the hindsight ceilings of this action space show (6–9% over `lp_mpc`).
- **κ is a modelling choice.** Results are shown for 0, 0.5 and 2; the ranking of the give-up variants flips between κ = 0 and κ > 0.
- **Researcher blindness:** the held-out families and extended ranges were seen in earlier iterations. They are absent from v4 training data, not unknown to the researcher.
- **Pre-registration erratum:** `PREREGISTRATION_V4.md` says 440 streaming sessions. The split as defined in code (19 × 12 + 160 + 5 × 24) has 508. It was an arithmetic error, and the split was not changed.

## 9. Recommendations

1. **Deploy `lp_mpc`-style planning with keep-alive reuse, no ML.** It is the robust core: about 11% at equal service for downloads, and 26–34% for buffered streaming.
2. **Don't ship give-up as a default.** Use it only where finishing late has no value; it doubles lateness on missed downloads and adds stalls in streaming.
3. **Target buffered and prefetchable workloads** (streaming, background sync, prefetching). That is where slack exists and where cost savings above 30% at equal QoE were measured on real-trace sessions.
4. **Stop investing in prediction for this decision problem** unless new real data shows predictable drop onsets: per-source, per-path history of real peers and edges, not cellular downlinks. The data here shows persistence, which estimation already exploits, and weak onset signal.
5. **The remaining 25–45% foresight gap for downloads needs different actions, not better prediction.** It needs actions that change what is possible: richer path or peer selection, true range-request chunk flexibility, or erasure coding.

## Files

- **Code:**
  - `research/cpa.py`, `research/cpa_experiment.py`, `research/cpa_analysis.py`
  - `research/streaming.py`, `research/stream_experiment.py`, `research/real_traces.py`
  - give-up: `research/policies.py`
  - offset start and warm pools: `research/sim.py`
  - long sessions: the `span` option in `research/traces_v2.py`
- **Tests:** `research/test_research.py`, 23 tests. They cover the offset start, give-up equivalence, rollout counterfactuals, the import boundaries, the real-trace split and a streaming smoke test.
- **Results** (`research_results_v4/`):
  - `final/report.md` and `summary.json`
  - `stream_final/report.md`
  - `real_predictability.json` and `predictability_by_group.json`
  - `selection.json` and `qmodel.json`
  - `http_final/`
  - `train/` and `dev/`
