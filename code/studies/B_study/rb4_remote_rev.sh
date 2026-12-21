#!/usr/bin/env bash
cd ~/paddock-rb4
PY=$HOME/paddock-rb4/.venv/bin/python; D=results_v2/studies/B_study/r_b4/dev
for T in silverstone sakhir; do
 for M in B4 E2; do
  CUDA_VISIBLE_DEVICES= $PY -B -m studies.B_study.rb4_dev mm --track $T --mode $M --cases M00,X04,X05 --seed0 7400 --n 10 --procs 2 --tag "[delay-oos]" --out $D/oos_delay_${T}_$M.json 2>&1 | grep -v "^EST" >> $D/oos_delay_${T}_$M.txt
 done
done
for T in silverstone; do
 CUDA_VISIBLE_DEVICES= $PY -B -m studies.B_study.rb4_dev pub --track $T --mode B4 --seed0 8000 --n 40 --procs 2 --tag "[B4-remote]" 2>&1 | grep -v "^EST" >> $D/remote_base_pub.txt
done
for T in silverstone sakhir; do
 CUDA_VISIBLE_DEVICES= $PY -B -m studies.B_study.rb4_dev oor --track $T --mode B4 --seed0 9000 --n 20 --procs 2 --tag "[B4-remote]" 2>&1 | grep -v "^EST" >> $D/remote_base_oor.txt
done
echo ALLDONE >> $D/rev_done.txt
