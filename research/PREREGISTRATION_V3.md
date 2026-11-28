# IDAL iteration 3 (per-download risk predictor): pre-registration

Frozen on 2026-11-28, before any trace of the `final3` split was generated. Everything below was decided on the training data (5,320 traces) and the dev split (760 traces).

## Question

Can a deployable per-download risk predictor decide how much insurance to buy, and so close part of the gap between `lp_mpc[s=1.3,d=1.0,probe]` (best deployable in v2, 9.5% savings on the v2 final split) and the hindsight portfolio (37%)?

## Design (`research/risk.py`)

- **Opening:** every download starts as `lp_mpc[s=1.3,d=1.0,probe]`.
- **Switch:** at 10% of the deadline the policy computes 23 features from the Context and its own request outcomes. Examples:
  - estimated cheap-source capacity margin against remaining work (Hall's condition)
  - failure rate
  - throughput spread
  - coverage, prices and connection counts
- **Arms:** it then picks one of 10 insurance arms for the rest of the download:
  - `lp_mpc` with safety 1.0–2.2 and degrade 1/.3/.1
  - all sources
  - cheap-only
- **Give-up rule (deterministic, no learning):** once the deadline has passed, every arm stops using the backup source, except for chunks no eligible cheap source holds.
- **Frozen selector (`rule=hopeless`):** a logistic model estimates h(x) = P(no arm meets the deadline). Arm `cheap_only` is chosen if h(x) > 0.9; otherwise arm `s1.3`, which continues the opening policy.
- **Model file:** `research_results_v3/model.json`, standard library only.

## How the selector was chosen

- 5-fold out-of-fold predictions on train.
- Two rules were tried, each at switch fractions 0.1 and 0.2:
  - `lagrange`: argmin over arms of predicted cost + λ(1 − P(meet)), with 14 values of λ.
  - `hopeless`: a threshold τ on h(x), with 12 values of τ.
- Constraint: out-of-fold success ≥ the `hybrid_aware` train success minus 0.5 pp. The cheapest rule meeting it was picked.
- Result: hopeless rule, τ = 0.9, fraction 0.1. Out-of-fold success 66.6% against 67.1% for the baseline; cost 0.545 against 0.559 for `lp_mpc` + give-up.
- Development history (findings, not tuning on final):
  - The first arm set had no cheap-only arm. Its hindsight ceiling was only 14% on dev, so `cheap_only` was added.
  - The `lagrange` rule did not beat `lp_mpc` + give-up out of fold.
  - The give-up rule was added after a dev decomposition showed that about two thirds of the portfolio gap sits on downloads the baseline misses anyway.
  - An "infeasible" give-up trigger lost 5.7 pp on dev and was rejected.
  - Boosted trees were tried and dropped: hopeless AUC 0.954 against 0.952 for logistic.

## Data

All traces come from generator v2 (`traces_v2.make_trace_v2`). The seed string includes the split name.

- **train:** v2 `train` (1,520) plus `risk_train` (19 train families × 200 = 3,800).
- **dev:** v2 `dev` (760). It was also used in the v2 study.
- **final3:** new, never generated before this freeze. Same composition as the v2 final split:
  - `final_iid`: 19 train families × 40.
  - `final_heldout_family`: 5 held-out families × 100.
  - `final_extended_range`: 19 families × 20, extended ranges.
  - 1,640 traces in total.
- **Caveat:** the held-out families and the extended ranges were seen by the researcher in the v2 final results. They are still absent from all training data for the model, so they test model extrapolation, not researcher blindness.
- **Determinism:**
  - v3 runs pin `PYTHONHASHSEED=0`. Policies break exact price ties by set order, which depends on string hashing.
  - This was found during this iteration: v2 results vary slightly with the hash seed, e.g. 5 of 5,320 `lp_mpc` outcomes on train.

## Primary analyses on final3 (`--evaluate final3`)

Each analysis is reported for all traces and for each group. Statistics:
- paired bootstrap with 2,000 resamples, seed 20261128
- Wilson CIs and exact McNemar
- equivalence: the CI lower bound of the success difference is ≥ −2 pp

1. `risk_switch` against `hybrid_aware`: savings, success difference, equivalence.
2. **Predictor increment:** `risk_switch` against `arm:s1.3` (`lp_mpc` + give-up). The predictor adds value if the savings CI lower bound is > 0 and the success difference is equivalent.
3. **Rule increment:** `arm:s1.3` against `lp_mpc[s=1.3,d=1.0,probe]`, savings and lateness on misses.
4. **30% target:** `risk_switch` is equivalent to the baseline and its savings CI lower bound is ≥ 30%.
5. **Ceilings:**
   - hindsight-best arm per trace (same action space)
   - fluid LP lower bound
   - best known schedule (foresight), at the baseline's per-trace outcome
6. **Predictor quality:** AUC, Brier score and calibration of h(x) and of the per-arm success models.
7. **Lateness:** mean seconds past the deadline on missed downloads. This is the price of the give-up rule.
8. **HTTP validation** (`--http final3 --final --n 40`): a stride sample of 40 traces of ≤ 8 MiB. Configs: `hybrid_aware`, `lp_mpc[s=1.3,d=1.0,probe]` and `risk_switch`, with the keep-alive client. Reported: outcome agreement, arm agreement, and HTTP cost and success.

The strongest conventional reference stays `cheap_deadline[s=1.3,d=0.1,probe]`, frozen in v2.

## Known limitations, stated before the final results

- **Synthetic traces:** the predictor is trained on them and cannot show that real network risk is predictable.
- **The give-up rule trades lateness for cost:** misses finish later, about 1.1 s later on dev. The metric does not value finishing soon after a miss, so savings partly reflect that choice.
- **One decision point only,** at 10% of the deadline; no re-decisions.

## Frozen files (SHA-256)

- `research/__init__.py`: `865710eb92ac7a1a664c5e6a57febcc3c4f0525e7d419d8fff7beab70e1b1a33`
- `research/analysis.py`: `c7027d997ddfed53d91e756004409a0ec234638d82d1af85abceae12f3853276`
- `research/analysis_v2.py`: `a68b4d84e4166f2b7124286c79897092fe0fce16066ebd2788fe73043fa6d6c3`
- `research/experiment.py`: `8c5b311ec06b10a8da36fb43b2513b6ef3fccffa1cb5fe7928ae5a1476036091`
- `research/experiment_v2.py`: `cddf10c50319aa58ab8b4960de5049ba3a2c0ef9804b75e7a722bd9528438775`
- `research/http_replay.py`: `e1268ff93e2fb92b066a84fafe56f56e63ebbeace2b5ab76529049e12c00feaf`
- `research/lp.py`: `eacb1859125dfdd88f1a20aa1320921097363d8b93cb1fda1a79e102aa4eae7f`
- `research/oracle.py`: `8f1ff4c0672e0d46fba7bf7e2161168322d1b1150d1bb54467c7b2bae194c1d2`
- `research/policies.py`: `8393a3ed13a9bb34966e85bb32dba4c70406b96f866d4a4a7922f87715c7264d`
- `research/risk.py`: `ee47a14975da71d45aa911068f3ae5b2b28c26f6e2a8dd3543f6f7d06d61aaa1`
- `research/risk_experiment.py`: `072ea85be1f927cb2eaa677f8ddd880510794d49ee0a414aa962832c7a522f3c`
- `research/sim.py`: `1f0580ee52c537ecedfbbc657f250b332021fe0ca08cbc572ffe3e0658a193b8`
- `research/test_research.py`: `1807d95f9c665ac05b38574079de69cd1aa9bd49ff148841e0b813cae06a27ad`
- `research/traces.py`: `f3abe32057e58e214973e08b8f7469375fa84ac69c4b9915c874357fefd1a3db`
- `research/traces_v2.py`: `5b48304cd9270bc96231f4392f4b45167a19b2be519edb21f671e16040253f52`
- `research_results_v3/model.json`: `fa1f1331b3fc0d24f440f09fa23888fc7d66e9c402bb6e3498e8ab8f551a2af6`

Dev HTTP check (20 traces, keep-alive): the selector chose the same arm over HTTP as in simulation on 20/20 traces; deadline outcomes agreed on 90% (risk_switch) and 95% (lp_mpc).
