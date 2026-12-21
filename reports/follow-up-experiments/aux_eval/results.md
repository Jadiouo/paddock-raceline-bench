# Auxiliary-track closed-loop diagnostic: results

Plan: `studies/aux_eval/PREREG.md` (not modified). Raw results: `studies/aux_eval/run/eval_aux_alone.json` (762 rows, none dropped, 0 error rows).
Scripts: `eval_aux.py` (evaluation wrapper), `validity_compare.py` (validity check), `summarize.py` (tables below).

## Method and groups

- Method: `eval_aux.py` builds the same job dictionaries as `studies/rg2_eval/eval_students.py` (same shield configuration object `CFG`, `mirror=False`, same `methods/G/eval_shield.job`), but with mode `student` only. Track loading is redirected with `methods/G/aux_tracks.install_track_dir`, the mechanism used at training time (a folder of symlinks: the 17 training and 4 validation tracks from `data_v2/tracks`, plus the requested auxiliary tracks from `data_aux/tracks`; no test track; the script also refuses test names). The only behavioural addition is that a job that raises is stored as an error row instead of aborting the pool (no such row occurred).
- Track groups: AUX-TRAINED = the 234 names in `data_aux/teacher/train_set.json["usable"]` (108 `gen_`, 126 `osm_`); AUX-HELDOUT = the 20 names in `data_aux/teacher_retry/legal_list.txt` (10 `gen_`, 10 `osm_`; disjoint from AUX-TRAINED, checked).
- Termination time = `s_end` of the evaluator (simulated seconds at the end of the run; for a valid run this is the end of the second lap). Quartiles are linear-interpolation percentiles over all runs of the cell (valid and invalid).
- Teacher reference for the lap-time ratio: `lap2` per track in `data_aux/teacher/legality_ramp.json`; ratio = student lap2 / teacher lap2, valid AUX-TRAINED runs only. Not computed for AUX-HELDOUT (the plan defines the ratio for AUX-TRAINED only).

### Checkpoints (sha256, `sha256sum` of the files used)

| seed | file | sha256 |
|---|---|---|
| 0 | `studies/rg2_eval/run/v_w8/policy_alone.npz` | e9d3288994777954d97472bc1fa4432ef53ca0ef9db68bc44b2260a768f42648 |
| 1 | `studies/rg2_eval/run/v_w8_s1/policy_alone.npz` | bc148bba7f32f72bf94fe623358a516189af2e19d16b4f6ac4c070d41283ca87 |
| 2 | `studies/rg2_eval/run/v_w8_s2/policy_alone.npz` | c844959d12a112ddc7fe6eef0cc5e38b20a69db8510705485d9171c61f3b6949 |

These match the prefixes pre-registered in PREREG.md.

## Validity check

V-w8 seed 0, student alone, four validation tracks, through the same wrapper and track-folder redirection, against the rows with `kind = w8_alone`, `mode = student` of `studies/rg2_eval/run/eval_w8.json`. Criterion: valid, reason and second-lap time exactly equal. Result: PASSED. Details in `studies/aux_eval/run/validity_check.json`.

| track | existing valid / reason / lap2 | new valid / reason / lap2 | identical |
|---|---|---|---|
| ims | True / None / 58.604866932376716 | True / None / 58.604866932376716 | yes (also s_end, min_margin) |
| norisring | True / None / 58.35689557803647 | True / None / 58.35689557803647 | yes (also s_end, min_margin) |
| silverstone | False / off_track / None | False / off_track / None | yes (also s_end, min_margin) |
| moscowraceway | False / off_track / None | False / off_track / None | yes (also s_end, min_margin) |

## Results, student alone

Columns: `off_track` and `vx_below_5` are the two failure reasons that occurred (no other reason occurred; the "other failures" column is 0 throughout). Termination time columns are median / Q1 / Q3 in seconds.

### All auxiliary tracks (generated + map data)

| seed | group | valid / total | off_track | vx_below_5 | other failures | termination time s: median / Q1 / Q3 | median lap2 ratio to teacher (n valid) |
|---|---|---|---|---|---|---|---|
| V-w8 seed 0 | AUX-TRAINED | 103 / 234 | 101 | 30 | 0 | 135.2 / 54.3 / 186.2 | 1.024 (103) |
| V-w8 seed 0 | AUX-HELDOUT | 4 / 20 | 11 | 5 | 0 | 91.7 / 68.2 / 134.3 | not computed (AUX-TRAINED only) |
| V-w8 seed 1 | AUX-TRAINED | 108 / 234 | 77 | 49 | 0 | 139.9 / 71.1 / 191.3 | 1.017 (108) |
| V-w8 seed 1 | AUX-HELDOUT | 4 / 20 | 7 | 9 | 0 | 91.9 / 40.1 / 167.6 | not computed (AUX-TRAINED only) |
| V-w8 seed 2 | AUX-TRAINED | 75 / 234 | 146 | 13 | 0 | 88.1 / 36.9 / 172.1 | 1.032 (75) |
| V-w8 seed 2 | AUX-HELDOUT | 4 / 20 | 11 | 5 | 0 | 62.3 / 23.7 / 128.4 | not computed (AUX-TRAINED only) |

### Generated tracks (gen_)

| seed | group | valid / total | off_track | vx_below_5 | other failures | termination time s: median / Q1 / Q3 | median lap2 ratio to teacher (n valid) |
|---|---|---|---|---|---|---|---|
| V-w8 seed 0 | AUX-TRAINED | 35 / 108 | 59 | 14 | 0 | 125.8 / 45.8 / 181.8 | 1.022 (35) |
| V-w8 seed 0 | AUX-HELDOUT | 1 / 10 | 6 | 3 | 0 | 79.8 / 42.8 / 104.6 | not computed (AUX-TRAINED only) |
| V-w8 seed 1 | AUX-TRAINED | 36 / 108 | 47 | 25 | 0 | 128.2 / 66.0 / 187.2 | 1.016 (36) |
| V-w8 seed 1 | AUX-HELDOUT | 1 / 10 | 6 | 3 | 0 | 94.0 / 47.1 / 169.0 | not computed (AUX-TRAINED only) |
| V-w8 seed 2 | AUX-TRAINED | 21 / 108 | 81 | 6 | 0 | 76.6 / 31.7 / 132.0 | 1.034 (21) |
| V-w8 seed 2 | AUX-HELDOUT | 1 / 10 | 6 | 3 | 0 | 34.8 / 22.8 / 73.4 | not computed (AUX-TRAINED only) |

### Map-data tracks (osm_)

| seed | group | valid / total | off_track | vx_below_5 | other failures | termination time s: median / Q1 / Q3 | median lap2 ratio to teacher (n valid) |
|---|---|---|---|---|---|---|---|
| V-w8 seed 0 | AUX-TRAINED | 68 / 126 | 42 | 16 | 0 | 142.8 / 61.9 / 194.6 | 1.024 (68) |
| V-w8 seed 0 | AUX-HELDOUT | 3 / 10 | 5 | 2 | 0 | 110.5 / 75.8 / 156.1 | not computed (AUX-TRAINED only) |
| V-w8 seed 1 | AUX-TRAINED | 72 / 126 | 30 | 24 | 0 | 144.8 / 78.2 / 195.9 | 1.018 (72) |
| V-w8 seed 1 | AUX-HELDOUT | 3 / 10 | 1 | 6 | 0 | 81.4 / 42.0 / 165.2 | not computed (AUX-TRAINED only) |
| V-w8 seed 2 | AUX-TRAINED | 54 / 126 | 65 | 7 | 0 | 121.6 / 43.5 / 183.9 | 1.032 (54) |
| V-w8 seed 2 | AUX-HELDOUT | 3 / 10 | 5 | 2 | 0 | 85.2 / 47.0 / 174.1 | not computed (AUX-TRAINED only) |

### Where A falls in the pre-registered reading

A = valid fraction on AUX-TRAINED, student alone: seed 0 = 103/234 (44.0%), seed 1 = 108/234 (46.2%), seed 2 = 75/234 (32.1%). The plan's bands are: at or above 60% in all three seeds; at or below 20% in all three seeds; anything else. No seed is at or above 60% and no seed is at or below 20%, so the result is in the "anything else" band (mixed).

AUX-HELDOUT (no threshold): 4/20 for each of the three seeds.

## Integrity checks after the runs

- `find ruler ruler_v2 ruler_v3 harness harness_v2 harness_v3 params params_v2 params_v3 -name '*.pyc' -o -name '__pycache__'`: empty output (run after the main run, and again after the three check scripts).
- `scripts/check_ruler.sh`: `RULER OK aa6403fe2da150c8a7aa55abe9208d5b88883159e21b662dc7da3d1cb0149f36`
- `scripts/check_ruler_v2.sh`: `RULER OK 8e99db80fce92f7a0d92d81c6217a643e33469c7f1db383d4285687b285c7440`
- `scripts/check_ruler_v3.sh`: `RULER OK a43491db5d2bc9787e7ea6765960702b27a29834d7a7de009a7593ef22bdbe9a`
