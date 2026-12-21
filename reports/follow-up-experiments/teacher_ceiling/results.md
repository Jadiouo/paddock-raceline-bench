# Teacher under the evaluation conditions: results

Plan: `studies/teacher_ceiling/PLAN.md` (the commit that holds it precedes every evaluation of this analysis; the plan was not modified). This is a post-hoc analysis; it tests no goal of the project. Raw rows: `run/eval_teacher.json`, 1859 rows, none dropped; error rows: 0.

## Setup

- Groups: HEAVY: 8 heavily trained real tracks (plans installed in methods/G/teacher/plans); POOL-NOPLAN: 7 real tracks of the never-taught pool without a teacher plan; POOL-PLAN-UNUSED: 2 real tracks of the never-taught pool (catalunya, montreal) whose plans were built but not installed; VAL: 4 validation tracks (no teacher plan); AUX-TRAINED: 234 lightly trained auxiliary tracks (plans in data_aux/teacher_plans); AUX-HELDOUT: 20 held-back auxiliary tracks (plans in data_aux/teacher_plans).
- Plan files used (first 16 hex characters of sha256 are stored per row in the raw file): HEAVY from `methods/G/teacher/plans`; AUX-TRAINED and AUX-HELDOUT from `data_aux/teacher_plans`; POOL-PLAN-UNUSED from `results_v2/rg/phaseB/teacher_plans_m2.0` (plan files seen in the rows: 264).

## What the 234 and the 20 auxiliary tracks were selected by

- `data_aux/teacher/legality_ramp.json`: 236 plans checked with the launch ramp of 150 m, 234 legal. `train_set.json` lists 234 usable tracks. The two sets are identical: True. Not usable: gen_010, osm_317474419.
- `data_aux/teacher_retry/legality_retry.json`: 44 retry plans checked with the same procedure, 20 legal. `legal_list.txt` lists 20 tracks. The two sets are identical: True.
- The check (`scripts/rg2/legality_ramp.py`, `scripts/rg2/legality_retry.py`): static plan checks, then `run_policy(teacher.act, track)`: two laps from the start line in the in-process simulator, the teacher's own command including its gear, no rate limiter, no safety layer, no disturbance, the teacher queried at every control step, launch ramp 150 m. Configuration `native` with ramp 150 m in this analysis is that procedure.

## Validity checks

Each row below compares the evaluations of this analysis with an earlier stored result of the same procedure. `match` = valid flag and reason identical and second-lap time within 0.01 s (the stored results come from other machines); `exact` = also float-equal lap time.

| comparison | tracks | match | exact |
|---|---|---|---|
| AUX-TRAINED, ramp 150 m, native vs legality_ramp.json | 234 | 234 | 234 |
| AUX-HELDOUT, ramp 150 m, native vs legality_retry.json | 20 | 20 | 16 |
| AUX-TRAINED, ramp 0, native vs legality.json | 234 | 234 | 234 |
| HEAVY + POOL-PLAN-UNUSED, ramp 0, native vs report/rg_phaseB_v2.md L34-L43 (one decimal, tolerance 0.05 s) | 10 | 10 | 0 |
| reference controller, 21 real tracks vs results_v2/final/ref25 | 21 | 21 | 21 |
| reference controller, auxiliary tracks in data_aux/ref_trials.json | 1 | 1 | 1 |

Rows compared 520, match 520, exact 506, not matching 0.

## Tracks completed by the teacher

A track is completed if the evaluation is valid (two laps, car on the track, speed at or above 5 m/s). Wilson 95 % intervals. Main configuration: launch ramp 150 m (the setting used for training) with `iface`, the command path of a network that reproduced the teacher's commands exactly (conversion to a normalised action, the student's range and rate limiter, the student's gearbox). The other configurations are reported next to it: `gearbox` keeps the teacher's (delta, Fx) and uses the student's gearbox only, `native` is the teacher's own gear and no rate limiter (the earlier legality check), ramp 0 is the teacher without the launch ramp.

| group | ramp 150 m, iface (main) | ramp 150 m, gearbox | ramp 150 m, native | ramp 0 m, iface | ramp 0 m, gearbox | ramp 0 m, native |
|---|---|---|---|---|---|---|
| HEAVY | 8 / 8 (67.6 to 100.0 %) | 8 / 8 (67.6 to 100.0 %) | 8 / 8 (67.6 to 100.0 %) | 8 / 8 (67.6 to 100.0 %) | 8 / 8 (67.6 to 100.0 %) | 8 / 8 (67.6 to 100.0 %) |
| POOL-PLAN-UNUSED | 2 / 2 (34.2 to 100.0 %) | 2 / 2 (34.2 to 100.0 %) | 2 / 2 (34.2 to 100.0 %) | 2 / 2 (34.2 to 100.0 %) | 2 / 2 (34.2 to 100.0 %) | 2 / 2 (34.2 to 100.0 %) |
| AUX-TRAINED | 233 / 234 (97.6 to 99.9 %) | 234 / 234 (98.4 to 100.0 %) | 234 / 234 (98.4 to 100.0 %) | 223 / 234 (91.8 to 97.4 %) | 210 / 234 (85.2 to 93.0 %) | 210 / 234 (85.2 to 93.0 %) |
| AUX-HELDOUT | 20 / 20 (83.9 to 100.0 %) | 20 / 20 (83.9 to 100.0 %) | 20 / 20 (83.9 to 100.0 %) | 19 / 20 (76.4 to 99.1 %) | 18 / 20 (69.9 to 97.2 %) | 18 / 20 (69.9 to 97.2 %) |

- ramp 150 m, iface: teacher's action through the student's rate limiter and gearbox.
- ramp 150 m, gearbox: teacher's (delta, Fx), student gearbox.
- ramp 150 m, native: teacher's own command incl. gear (the earlier legality check).
- ramp 0 m, iface: teacher's action through the student's rate limiter and gearbox.
- ramp 0 m, gearbox: teacher's (delta, Fx), student gearbox.
- ramp 0 m, native: teacher's own command incl. gear (the earlier legality check).

### Teacher evaluations that did not end valid

Per configuration and group: counts by failure reason; the tracks are listed when there are at most 12.

| configuration | group | not valid | reasons | tracks |
|---|---|---|---|---|
| ramp 150 m, iface | AUX-TRAINED | 1 | off_track: 1 | gen_080 (off_track, s_end/L 1.815) |
| ramp 0 m, iface | AUX-TRAINED | 11 | off_track: 5, vx_below_5: 6 | gen_005 (off_track, s_end/L 0.017), gen_037 (off_track, s_end/L 0.008), gen_054 (vx_below_5, s_end/L 0.006), gen_058 (vx_below_5, s_end/L 0.010), gen_059 (vx_below_5, s_end/L 0.006), gen_067 (off_track, s_end/L 0.006), gen_069 (vx_below_5, s_end/L 0.008), gen_080 (off_track, s_end/L 0.008), gen_088 (off_track, s_end/L 0.005), gen_117 (vx_below_5, s_end/L 0.006), osm_196899326 (vx_below_5, s_end/L 0.009) |
| ramp 0 m, iface | AUX-HELDOUT | 1 | off_track: 1 | gen_112 (off_track, s_end/L 0.006) |
| ramp 0 m, gearbox | AUX-TRAINED | 24 | off_track: 6, vx_below_5: 18 | - |
| ramp 0 m, gearbox | AUX-HELDOUT | 2 | off_track: 1, vx_below_5: 1 | gen_041 (off_track, s_end/L 0.008), gen_112 (vx_below_5, s_end/L 0.005) |
| ramp 0 m, native | AUX-TRAINED | 24 | off_track: 5, vx_below_5: 19 | - |
| ramp 0 m, native | AUX-HELDOUT | 2 | off_track: 1, vx_below_5: 1 | gen_041 (off_track, s_end/L 0.008), gen_112 (vx_below_5, s_end/L 0.005) |

## Teacher lap times

Second-lap time of the valid teacher evaluations in the main configuration, and the ratio to the reference controller's second lap on the same track (the reference controller is the one of `train.reference_times`). Quantiles by linear interpolation.

| group | valid teacher laps | lap2 s: min / median / max | of these with a valid reference lap | lap2 / reference lap2: min / median / max |
|---|---|---|---|---|
| HEAVY | 8 | 96.1 / 108.0 / 136.3 | 8 | 0.729 / 0.755 / 0.794 |
| POOL-PLAN-UNUSED | 2 | 109.1 / 114.6 / 120.1 | 2 | 0.777 / 0.783 / 0.790 |
| AUX-TRAINED | 233 | 50.5 / 92.7 / 155.9 | 233 | 0.655 / 0.747 / 0.822 |
| AUX-HELDOUT | 20 | 59.4 / 109.9 / 156.1 | 20 | 0.696 / 0.744 / 0.783 |

### The real tracks with a teacher plan, one row per track

`main` = ramp 150 m, `iface`. `ramp 0, native` is the earlier procedure. `ref` = reference-controller second lap. `nominal` = second lap of the nominal-plan tracker (the benchmark-method lap), as listed in `report/rg_phaseB_v2.md` L34-L36 (only three tracks; this is a one-decimal value copied from the report, not a stored result file).

| group | track | main | ramp 0, native | ref | nominal | main vs nominal |
|---|---|---|---|---|---|---|
| HEAVY | brandshatch | 96.086 | 96.064 | 122.791 | 90.6 | +6.1 % |
| HEAVY | melbourne | 129.941 | 129.928 | 175.640 | - | - |
| HEAVY | oschersleben | 100.295 | 100.339 | 130.140 | 93.5 | +7.3 % |
| HEAVY | sakhir | 129.962 | 130.007 | 175.957 | 125.1 | +3.9 % |
| HEAVY | saopaulo | 103.636 | 103.613 | 142.257 | - | - |
| HEAVY | sepang | 136.269 | 136.276 | 184.542 | - | - |
| HEAVY | spielberg | 99.850 | 99.754 | 125.771 | - | - |
| HEAVY | zandvoort | 112.425 | 112.452 | 144.305 | - | - |
| POOL-PLAN-UNUSED | catalunya | 120.135 | 120.242 | 154.601 | - | - |
| POOL-PLAN-UNUSED | montreal | 109.093 | 109.100 | 138.119 | - | - |

### Benchmark laps with a stored source file

The four validation tracks have benchmark laps in `data_aux/val_B/*.json`. They have no teacher plan, so the reference controller is shown instead (gap = reference lap2 / benchmark - 1).

| track | benchmark s | source `data_aux/val_B/<track>.json` | reference | gap |
|---|---|---|---|---|
| ims | 54.838 | benchmark lap2 | 73.136 | +33.4 % |
| norisring | 54.641 | benchmark lap2 | 80.120 | +46.6 % |
| silverstone | 127.221 | benchmark lap2 | 184.486 | +45.0 % |
| moscowraceway | 110.334 | optimiser-predicted lap (a prediction, not a driven lap) | 162.677 | +47.4 % |

## Reference controller

The reference controller drives the same two laps on every track of the analysis. For the groups without a teacher plan this is the only controller shown; a valid evaluation means that the track can be driven from this starting condition.

| group | completed | reasons of the others |
|---|---|---|
| HEAVY | 8 / 8 (67.6 to 100.0 %) | - |
| POOL-NOPLAN | 7 / 7 (64.6 to 100.0 %) | - |
| POOL-PLAN-UNUSED | 2 / 2 (34.2 to 100.0 %) | - |
| VAL | 4 / 4 (51.0 to 100.0 %) | - |
| AUX-TRAINED | 234 / 234 (98.4 to 100.0 %) | - |
| AUX-HELDOUT | 20 / 20 (83.9 to 100.0 %) | - |

### Groups without a teacher plan, one row per track

| group | track | L m | reference lap2 s | s_end / L at the end | min margin m |
|---|---|---|---|---|---|
| POOL-NOPLAN | austin | 5509 | 194.405 | 2.000 | 3.71 |
| POOL-NOPLAN | hockenheim | 4570 | 150.659 | 2.000 | 2.29 |
| POOL-NOPLAN | mexicocity | 4298 | 155.782 | 2.000 | 2.83 |
| POOL-NOPLAN | nuerburgring | 5145 | 167.377 | 2.000 | 2.63 |
| POOL-NOPLAN | shanghai | 5446 | 181.539 | 2.000 | 2.67 |
| POOL-NOPLAN | sochi | 5842 | 206.202 | 2.000 | 3.26 |
| POOL-NOPLAN | yasmarina | 5548 | 204.819 | 2.000 | 2.64 |
| VAL | ims | 4022 | 73.136 | 2.000 | 4.90 |
| VAL | norisring | 2296 | 80.120 | 2.000 | 3.42 |
| VAL | silverstone | 5887 | 184.486 | 2.000 | 4.49 |
| VAL | moscowraceway | 4064 | 162.677 | 2.000 | 2.98 |

## The networks on the same tracks (context only)

Completed tracks of the three networks driving alone, from the H = 1 rows of `studies/hold_check/run/eval_hold1.json` (identical to the stored results), next to the teacher's main configuration and the reference controller.

| group | tracks | networks (run 0 / 1 / 2) | teacher, main | reference |
|---|---|---|---|---|
| HEAVY | 8 | 6 / 6 / 6 | 8 | 8 |
| POOL-NOPLAN | 7 | 0 / 0 / 0 | no plan | 7 |
| POOL-PLAN-UNUSED | 2 | 0 / 0 / 0 | 2 | 2 |
| VAL | 4 | 2 / 2 / 2 | no plan | 4 |
| AUX-TRAINED | 234 | 103 / 108 / 75 | 233 | 234 |
| AUX-HELDOUT | 20 | 4 / 4 / 4 | 20 | 20 |

AUX-TRAINED tracks completed by at least one network: 156 of 234; by the teacher in the main configuration: 233 of 234.

## Reading fixed in the plan, applied literally

The auxiliary tracks were chosen as those on which this teacher, with a 150 m launch ramp, completes the two laps in the procedure of the earlier legality check (shown above: the usable list and the legal list are the same sets). The teacher's completion of these tracks under that procedure is therefore a result of the selection: AUX-TRAINED 234 of 234, AUX-HELDOUT 20 of 20 in configuration `native`, ramp 150 m. The paper states that the completion of these two groups is a consequence of the selection and not a measurement of the teacher on unselected tracks. The main configuration differs from the selection check in the gear rule and in the rate limiting, and its numbers are reported as measured.

Everything else (the other groups, other configurations, lap times) is described only; no threshold is set.

## Deviations from the plan

None. The plan was executed as committed.

## Limits known in advance (from the plan)

- These are in-process evaluations, not official scoring; the simulator is deterministic, so each track is evaluated once per configuration.
- The teacher is evaluated from the start line with no disturbance and no action noise. During training its labels were made on perturbed states and are the command it would give at the fifth step of the five-step hold (80 ms after the decision).
- The teacher plans of the 8 real tracks use a margin of 2.0 m, those of the auxiliary tracks a margin of 1.0 m.
- Only tracks with a plan file can be driven by the teacher.
