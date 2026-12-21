# Follow-up experiments

Experiments and diagnostics run after the main result: why does the student fail, and can it be improved? Two groups.

Some reports say "the paper" or "the appendix". That is an earlier, longer write-up that is not in this repository; [`docs/case_study.md`](../../docs/case_study.md) and [`docs/evidence.md`](../../docs/evidence.md) replace it. Paths such as `studies/<name>/run/...` and `data_aux/...` are development paths; the programs are in [`code/studies/<name>/`](../../code/studies/), and the raw output folders, most trained weights, the extra-track data, the launch scripts and the pre-registered plans are not included.

## Why does it fail on tracks it practised on? (analyses of the three training runs)

Each folder has a `results.md` (conclusion-level) and, where a small file supports the numbers, a `results.json` or `.csv`.

- [`aux_eval/results.md`](aux_eval/results.md): How often does the network finish the 234 extra tracks it practised on? 103, 108 and 75 of 234 in the three runs (32 to 46 percent), 4 of 20 on the held-back extra tracks.
- [`teacher_ceiling/results.md`](teacher_ceiling/results.md): How many of those tracks can the expert itself finish under the same conditions? 223 of 234 from a standing start (233 with the launch ramp used in training). The tracks were chosen because the expert could finish them, so this is a ceiling set by selection.
- [`difficulty/results.md`](difficulty/results.md): Is finishing a track related to its geometry? Descriptive only. The tighter the tightest corner, the fewer finishes: 11.5 to 25.6 percent in the tightest third of the extra tracks, 61.5 to 69.2 percent in the widest third.
- [`failure_location/results.md`](failure_location/results.md): Where along the track do failed runs end? Not concentrated at the start: in no group do half of the failures end in the first 500 m (13 of 416 on the extra tracks).
- [`hold_check/results.md`](hold_check/results.md): Does it matter that training holds a command for 5 control steps but scoring issues a new one every step? Yes for the counts: scoring at the training rate cuts the extra tracks finished from 103, 108, 75 to 48, 29, 40. The goal is missed at both rates.
- [`consistent_rate/results.md`](consistent_rate/results.md): Does retraining with matched query rates fix it? No. In all three arms no run finished all four validation tracks, and none finished more than 1 of the 9 never-trained tracks.
- [`prev_command/results.md`](prev_command/results.md): Does the network lean on its own previous command? No gain from removing it: 100, 111 and 102 extra tracks against 103, 105 and 103; no run closed half of the gap to the expert.
- [`ten_tracks/results.md`](ten_tracks/results.md): Is it enough to teach two more of the never-trained tracks? Catalunya was finished in 3 of 3 runs and Montreal in 1 of 3, against 0 of 6 before. Below the bar set in advance.
- [`train_coverage/results.md`](train_coverage/results.md): Is the training data sparse along the extra tracks? No: for the median track every 10 m stretch holds at least one training sample. This describes the data and does not explain the failures.
- [`failure_traces/README.md`](failure_traces/README.md): What does a failure look like in the recording? (figures in `docs/figures/`) Two failures, Melbourne and Sepang, replayed next to the expert driving the same corner. The network lets go of the brake three times where the expert keeps braking.

## Earlier diagnostics and ablations (compute checks)

- [`compute_e_cheap_criteria.md`](compute_e_cheap_criteria.md): What counts as a result for the three cheap diagnostics E0 to E2? Criteria written before they ran.
- [`compute_e0_saturation.md`](compute_e0_saturation.md): Does the student leave the track on slow corners because its steering or throttle hits the limit? (E0)
- [`compute_e1_overfit.md`](compute_e1_overfit.md): Is the network too small or undertrained? Training on the 8 taught tracks only. (E1)
- [`compute_e2_slowweight.md`](compute_e2_slowweight.md): Does giving slow corners more weight in training help? (E2)
- [`compute_r10a.md`](compute_r10a.md): How much do results move just from changing the random seed? (R10a)
- [`compute_r10b.md`](compute_r10b.md): Does three times the training budget help? (R10b)
- [`compute_r10c.md`](compute_r10c.md): Does a bigger network (3 layers of 512 units) help? (R10c)
- [`compute_r2.md`](compute_r2.md): Can a network's first guess make the optimal-control expert faster to solve (warm start)? (R2)
- [`compute_d1_shield.md`](compute_d1_shield.md): When and why does the safety layer take over from the student? (D1)
- [`compute_d1_reanalysis.md`](compute_d1_reanalysis.md): Are the student's failures sudden or gradual? D1 re-analysed after review.
- [`compute_d2_tracks.md`](compute_d2_tracks.md): Does the number of extra practice tracks (60, 120 or 234) matter? (D2)
