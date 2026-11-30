#!/bin/bash
# Phase 4/5/7 studies on v6dev at 100 users (Shapley on dev only, 1 workload per family: reduction logged).
# (Oracle wait removed and workers raised to 8 after v6final finished, 2026-11-30; resumable, no result changes.)
cd "$(dirname "$0")/../.."
R=research_results_v6/studies; F7=household_mixed,game_release,patch_day,streaming_live,congested_evening,metered_mobile,office_site
python -m research.netsim.devrun $R/ladder_dev.jsonl v6dev $F7 0,1 100 2 "$(cat $R/ladder_specs.txt)" 8 >> $R/studies.log 2>&1
python -m research.netsim.devrun $R/gateway_dev.jsonl v6dev household_mixed,metered_mobile,congested_evening 0,1 100 2 "$(cat $R/gateway_specs.txt)" 8 >> $R/studies.log 2>&1
python -m research.netsim.devrun $R/caching_dev.jsonl v6dev patch_day,household_mixed,streaming_live,game_release 0 100 2 "$(cat $R/caching_specs.txt)" 8 >> $R/studies.log 2>&1
python -m research.netsim.devrun $R/shapley_dev.jsonl v6dev household_mixed,game_release,patch_day 0 100 2 "$(cat $R/shapley_specs.txt)" 8 >> $R/studies.log 2>&1
python -m research.netsim.devrun $R/ladder_final.jsonl v6final $F7 0,1,2 100 2 "$(cat $R/ladder_specs.txt)" 8 >> $R/studies.log 2>&1
echo STUDIES_DONE >> $R/studies.log
