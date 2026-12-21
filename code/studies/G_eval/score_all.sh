#!/usr/bin/env bash
cd "$(dirname "$0")/../.."
for t in suzuka monza spa budapest; do bash studies/G_eval/score_test.sh $t || exit 1; done
echo ALLSCORED > results_v2/rg/scores/ALLSCORED
