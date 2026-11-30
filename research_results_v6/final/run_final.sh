#!/bin/bash
# v6final, run once (PREREGISTRATION_V6 sec. 5, 8). Resumable: devrun skips finished jobs.
cd "$(dirname "$0")/../.."
P=$(cat research_results_v6/final/primary_specs.txt); O=$(cat research_results_v6/final/other_specs.txt)
F7=household_mixed,game_release,patch_day,streaming_live,congested_evening,metered_mobile,office_site
NB=n1_single_flat,n2_urgent_uncongested,n3_single_vendor
R=research_results_v6/final
python -m research.netsim.devrun $R/final1000.jsonl v6final $F7 0,1,2 1000 2 "$P" 6 >> $R/final.log 2>&1
python -m research.netsim.devrun $R/final100.jsonl v6final model_sites 0,1,2 100 2 "$P;cdn_only;do_like{bg_http_delay=300.0};lpmpc_indep{safety=1.0,cdn_set='cheapest'}" 6 >> $R/final.log 2>&1
python -m research.netsim.devrun $R/final1000.jsonl v6final $F7 0,1,2 1000 2 "$O" 6 >> $R/final.log 2>&1
python -m research.netsim.devrun $R/final100.jsonl v6final $F7,$NB 0,1,2 100 2 "$P;$O" 6 >> $R/final.log 2>&1
python -m research.netsim.devrun $R/final10.jsonl v6final $F7,$NB 0,1,2 10 2 "$P;$O" 6 >> $R/final.log 2>&1
echo FINAL_DONE >> $R/final.log
