# IDAL iteration 4 (continuous predictive acquisition): pre-registration

Frozen on 2026-11-28, before any trace or session of the `v4final` / `v4sfinal` splits was generated. Everything below was decided on v4 train (2,400 traces) and v4 dev (770 traces, 194 streaming sessions).

## Questions

1. With lateness priced and give-up available to every competitor, does a continuously re-deciding controller beat the strongest conventional policy?
2. Does machine learning (a rollout-trained Q-model) add to a non-ML controller that uses the same actions and observations?
3. Does statistical forecasting add to plain estimates?
4. What is the ceiling of the expanded action space?
5. How predictable is real cellular throughput, and do the conclusions hold on real-trace-driven scenarios and in streaming?

## Objective

- **Service-adjusted cost:** J_κ = normalised cost + κ · lateness / deadline, with κ ∈ {0, 0.5, 2}.
- **Primary: κ = 0.5.** Missing a deadline by one full deadline costs half a CDN-only download.
- **Reported throughout:** deadline success, mean lateness on misses, wasted traffic, decision time and completion time.

## Methods (`research/cpa.py`, `research/policies.py`)

- **Competitors:**
  - `hybrid_aware`, the baseline
  - `cheap_deadline[s=1.3,d=0.1,probe]`
  - `lp_mpc[s=1.3,d=1.0,probe]`
  - `idal[s=1.3,d=0.3]`
  - each of the four above with and without the same give-up wrapper (`policies.GiveUp`)
  - `cdn_only` and `hybrid_all`
  - `risk_switch_v3`, the frozen iteration-3 model
- **Strongest competitor per κ** (lowest train J with train success ≥ baseline − 0.5 pp): `lp_mpc+giveup` at κ = 0; `lp_mpc` at κ = 0.5 and κ = 2.
- **The continuous controller (CPA):**
  - **When it re-decides:** at every 10% of the deadline, continuing to 3× the deadline, and on every failed request.
  - **The 9 modes it chooses from:** cheap-only, LP at safety 1.0, 1.3, 1.6 or 2.2, two insured LPs (cheap capacity derated to 30% or 10%), all sources, and one connection per source.
  - **Not in the action space:** chunk size is fixed per trace; its value is bounded by the fluid LP.
- **CPA controllers frozen on train:**
  - `rule_plain[k=0]`: `rule[c=4.0,t=1.15,h=0.5,post=cheap]`.
  - `rule_plain[k=0.5]` and `rule_plain[k=2]`: `rule[c=4.0,t=1.15,h=0.0,post=lp1.3]`.
  - `rule_forecast[k]`: the same, with forecast z = 1.
  - `ml[k]`: per-action logistic (P(meet)) and ridge (cost, lateness) models on 29 deployable features. Trained on rollouts under `rule_plain[k=0.5]`: at each decision epoch, every action is tried and then the rule continues; 2,400 train traces.
  - The ML's λ was chosen by 5-fold out-of-fold simulation on train: 16 at κ = 0, 4 at κ = 0.5, 4 at κ = 2. At κ = 0 and κ = 0.5 no λ met the success constraint, so the most reliable λ was taken.

## Data

- **Synthetic:** generator v2 with new seed strings `v4train`, `v4dev` and `v4final`.
- **Real-trace scenarios:** edge and peer goodput follow windows of real throughput series, mean-matched to v2 rates. Series come from the Ghent 4G (2016), NYU-METS (2019) and Irish 5G (2020) datasets, split by file 60/20/20.
- **`v4final` (2,040 traces):**
  - `final_iid`: 19 families × 40
  - `final_heldout_family`: 5 × 100
  - `final_extended_range`: 19 × 20
  - `final_real`: 400, from the final file pool (5 Ghent and 5 Irish 5G files; NYU-METS has no file in the final pool)
- **Streaming `v4sfinal` (440 sessions):**
  - 19 families × 12
  - 160 real-trace sessions
  - 5 held-out families × 24
- **Caveat:** held-out families and extended ranges were seen by the researcher in earlier iterations. They remain absent from v4 training data.

## Primary analyses (`cpa_analysis.py`, `stream_experiment.py`)

Each analysis is reported for all traces and per group.

1. **CPA against the strongest competitor:** paired J_κ savings with bootstrap CI (2,000 resamples, seed 20261128), and the success difference.
2. **ML increment:** `ml[k]` against `rule_plain[k]`, with the same statistics. ML "adds value" only if the J savings CI lower bound is > 0 and the success difference CI lower bound is ≥ −2 pp.
3. **Forecast increment:** `rule_forecast[k]` against `rule_plain[k]`.
4. **Savings against `hybrid_aware`, for every method:** cost and J at all κ, success equivalence (−2 pp), lateness, waste and decision time.
5. **Ceilings** (foresight, primary κ):
   - hindsight-best fixed action from t = 0
   - greedy hindsight switching over the decision epochs (a lower bound on the best switching sequence)
   - fluid LP lower bound
   - best known schedule
6. **Streaming:** cost savings against `hybrid_aware`, rebuffer seconds and their difference CI, startup delay, stall share, mean bitrate, QoE difference CI, waste, and decision time.
   - The same ABR and the same buffer-target deadline rule apply to every method.
   - No streaming-specific tuning.
7. **Real-network predictability** (already computed, no final data involved; `research_results_v4/real_predictability.json`, `predictability_by_group.json`):
   - forecast error against time-shuffled series
   - drop-onset AUC, real against synthetic
8. **HTTP:** 40 final traces of ≤ 8 MiB, keep-alive client. Configs: `hybrid_aware`, `lp_mpc`, `lp_mpc+giveup`, `rule_plain[k=0.5]` and `ml[k=0.5]`.

## Development history (decided on train and dev, not on final)

- **Give-up:** applied to all competitors. It helps at κ = 0 and hurts at κ > 0.
- **Streaming deadline rule:** a segment's deadline was first set to the whole buffer. Cost-minimising delivery then drained the buffer, and the ABR collapsed quality for those methods. The rule was changed to steer the buffer toward 10 s (SEG + 0.5 · (buffer − 10), capped by the buffer) before any final run.
- **Drop-event definition:** changed to *onset* (the source is healthy now). The first definition rewarded the persistence of outages already under way.
- **Comparator:** CPA increments are compared against the strongest competitor per κ, not against `lp_mpc+giveup` at every κ. At κ > 0 that would flatter CPA.

## Dev results known before freezing (not final)

- At κ = 0.5, J savings against `hybrid_aware`: `lp_mpc` 11.7%, `rule_plain` 11.8%, `ml` 11.8%.
- ML against the rule: 0.0% [−0.6, 0.7] at κ = 0.5, and −4.1% at κ = 0.
- Streaming: `lp_mpc` is 28.7% cheaper than hybrid at equal QoE. `ml` is 30.7% cheaper, with QoE −0.59 [−0.90, −0.31].

## Frozen files (SHA-256)
- `research/__init__.py`: `865710eb92ac7a1a664c5e6a57febcc3c4f0525e7d419d8fff7beab70e1b1a33`
- `research/analysis.py`: `c7027d997ddfed53d91e756004409a0ec234638d82d1af85abceae12f3853276`
- `research/analysis_v2.py`: `a68b4d84e4166f2b7124286c79897092fe0fce16066ebd2788fe73043fa6d6c3`
- `research/cpa.py`: `7ba5e9c0780b1187f878bfa6b6e24999cd60703d81d59f7643c9c4d581a6de44`
- `research/cpa_analysis.py`: `c8891315f01faeaf71ce15c9953aa4bbd4d46f760a1f18826f14f0a29ae6a7ad`
- `research/cpa_experiment.py`: `b185cd2b4fa138789475eb99b7087a8e6c4363301e62430ef9fd960e9a3d7765`
- `research/experiment.py`: `8c5b311ec06b10a8da36fb43b2513b6ef3fccffa1cb5fe7928ae5a1476036091`
- `research/experiment_v2.py`: `408d3c3d1b0c35280d49975a7383cb8211d1c91f5088188debb133c4655d8557`
- `research/http_replay.py`: `e1268ff93e2fb92b066a84fafe56f56e63ebbeace2b5ab76529049e12c00feaf`
- `research/lp.py`: `eacb1859125dfdd88f1a20aa1320921097363d8b93cb1fda1a79e102aa4eae7f`
- `research/oracle.py`: `9fc8c1372d3f32d62d62474f8400be901b8b89a75724885f7467987e21ef72a4`
- `research/policies.py`: `f1c19a5f5815d1ddfb6432aeed3eb21a5d3b06c07369ef0cbfc6a60a01c8922b`
- `research/real_traces.py`: `b1936bd8f6f956d05ad3de395584aa0c532fdaf7d12eb8a454ba8cc68dd13aca`
- `research/risk.py`: `3436d33c55a393a87f87103e5fedad40ce83b20e2ff580ce5222a02db0d2679c`
- `research/risk_experiment.py`: `93e137c9c89e4ed804ad263b515a1b0a9cf4a6266f8b4cba941bf8341bb6a3e3`
- `research/sim.py`: `727f6678ad5fc9ce682f7118be45014fbe70ff85d68605ccf4686537ca8dc7b0`
- `research/stream_experiment.py`: `0167b7b036db5399a8c6580c1e3549f79d8d6e639a3bf33ab51f1906d6a132ae`
- `research/streaming.py`: `94ccbe10478bed0d15e2e367707ca044f0053b830d7dbf0a7e59c84f17bc592e`
- `research/test_research.py`: `bdbba1fc564711196e6429eb836da9ae1cced445770732d4a33d44164bbd2f4a`
- `research/traces.py`: `f3abe32057e58e214973e08b8f7469375fa84ac69c4b9915c874357fefd1a3db`
- `research/traces_v2.py`: `d2a84e3490a82145ddc33e368163bceac8079917021bf9be8e602a98f330a7f2`
- `research_results_v4/selection.json`: `ff36ef71415e390b9d47f96785c18ba2a069b9c301e8cbe48309e1215715520b`
- `research_results_v4/qmodel.json`: `83865db05ed2936d3ba3ce33d38a14bcceee7413d3d6b29e01a4dee8b51a2288`
- `research_results_v3/model.json`: `fa1f1331b3fc0d24f440f09fa23888fc7d66e9c402bb6e3498e8ab8f551a2af6`
