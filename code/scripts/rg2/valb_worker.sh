#!/usr/bin/env bash
# usage: valb_worker.sh TRACK  (nice 10) -- runs valb_one.sh for one validation track under ~/rg2-teacher/valB
R=$HOME/rg2-teacher/valB
APP_ROOT=$HOME/rg2-teacher OUT_ROOT=$R/out TRACK_DATA_DIR=$R/data/tracks PYBIN=$HOME/paddock-rg/.venv/bin/python nice -n 10 bash $HOME/rg2-teacher/scripts/rg2/valb_one.sh $1
