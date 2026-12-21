#!/usr/bin/env bash
# run on school: bash school_run.sh  (6 workers, longest tracks first, nice 10)
R=$HOME/rg2-teacher; cd $R
cat $R/tracks_school.txt | xargs -P 6 -I{} bash $R/scripts/rg2/school_worker.sh {}
echo ALLDONE $(date) >> $R/run.done
