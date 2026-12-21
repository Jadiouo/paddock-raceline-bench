# Control-rate check: results

Plan: `studies/hold_check/PLAN.md`, committed before any evaluation with a held action was run. This is a post-hoc check; it tests no goal of the project. The plan was not modified. Raw rows: `run/eval_hold1.json` (H = 1) and `run/eval_hold5.json` (H = 5), 825 rows each, 1,650 in all, none dropped; error rows: 0 at H = 1, 0 at H = 5.

## Setup

- Validity check (H = 1): 825 of 825 rows identical to the stored results in valid flag, reason and second-lap time (float equality); 0 mismatches; passed: True. Details below and in `run/validity_check.json`.
- Checkpoints (sha256 of the files used; the 16-character prefixes match the plan): run 0 e9d3288994777954d97472bc1fa4432ef53ca0ef9db68bc44b2260a768f42648; run 1 bc148bba7f32f72bf94fe623358a516189af2e19d16b4f6ac4c070d41283ca87; run 2 c844959d12a112ddc7fe6eef0cc5e38b20a69db8510705485d9171c61f3b6949. Run 0, 1, 2 are `v_w8`, `v_w8_s1`, `v_w8_s2` (`policy_alone.npz`).
- Method: the in-process two-lap evaluation, network alone. With hold H the network is queried at control steps 0, H, 2H, ... of each evaluation (counter reset for every evaluation) and its normalised output is kept in between; the rate limiter and the gearbox run at every control step with that step's observation. H = 1 runs the same controller class and the same simulator loop as the existing evaluation. Track folders: a folder of links to the 17 training and 4 validation tracks plus the 254 auxiliary tracks; no test track is present and the script refuses the four test-track names.

## Validity check

Criterion (from the plan): at H = 1, valid flag, failure reason and second-lap time identical to the stored results for each of the 275 tracks in each run (real tracks: `studies/rg2_eval/run/eval_w8.json` rows `w8_alone` for run 0 and `studies/rg2_eval/run/eval_r10a.json` rows `w8s1_alone` and `w8s2_alone` for runs 1 and 2; auxiliary tracks: `studies/aux_eval/run/eval_aux_alone.json`). Rows are student mode, i.e. the network alone.

| group | run | tracks | identical (valid, reason, lap2) | also identical (s_end, min_margin) |
|---|---|---|---|---|
| HEAVY | run 0 | 8 | 8 | 8 |
| HEAVY | run 1 | 8 | 8 | 8 |
| HEAVY | run 2 | 8 | 8 | 8 |
| POOL-UNTAUGHT | run 0 | 9 | 9 | 9 |
| POOL-UNTAUGHT | run 1 | 9 | 9 | 9 |
| POOL-UNTAUGHT | run 2 | 9 | 9 | 9 |
| VAL | run 0 | 4 | 4 | 4 |
| VAL | run 1 | 4 | 4 | 4 |
| VAL | run 2 | 4 | 4 | 4 |
| AUX-TRAINED | run 0 | 234 | 234 | 234 |
| AUX-TRAINED | run 1 | 234 | 234 | 234 |
| AUX-TRAINED | run 2 | 234 | 234 | 234 |
| AUX-HELDOUT | run 0 | 20 | 20 | 20 |
| AUX-HELDOUT | run 1 | 20 | 20 | 20 |
| AUX-HELDOUT | run 2 | 20 | 20 | 20 |

Mismatches: 0. Result: passed.

## Tracks completed at H = 1 and at H = 5

A track is completed if the evaluation is valid (two laps, car on the track, speed at or above 5 m/s). Intervals are Wilson 95 % (z = 1.959964), in percent of the tracks of the group. The last column is completed(H = 5) minus completed(H = 1).

| group | run | completed at H = 1 | completed at H = 5 | difference |
|---|---|---|---|---|
| HEAVY | run 0 | 6 / 8 (40.9 to 92.9 %) | 5 / 8 (30.6 to 86.3 %) | -1 |
| HEAVY | run 1 | 6 / 8 (40.9 to 92.9 %) | 8 / 8 (67.6 to 100.0 %) | +2 |
| HEAVY | run 2 | 6 / 8 (40.9 to 92.9 %) | 6 / 8 (40.9 to 92.9 %) | +0 |
| POOL-UNTAUGHT | run 0 | 0 / 9 (0.0 to 29.9 %) | 0 / 9 (0.0 to 29.9 %) | +0 |
| POOL-UNTAUGHT | run 1 | 0 / 9 (0.0 to 29.9 %) | 0 / 9 (0.0 to 29.9 %) | +0 |
| POOL-UNTAUGHT | run 2 | 0 / 9 (0.0 to 29.9 %) | 0 / 9 (0.0 to 29.9 %) | +0 |
| VAL | run 0 | 2 / 4 (15.0 to 85.0 %) | 0 / 4 (0.0 to 49.0 %) | -2 |
| VAL | run 1 | 2 / 4 (15.0 to 85.0 %) | 1 / 4 (4.6 to 69.9 %) | -1 |
| VAL | run 2 | 2 / 4 (15.0 to 85.0 %) | 1 / 4 (4.6 to 69.9 %) | -1 |
| AUX-TRAINED | run 0 | 103 / 234 (37.8 to 50.4 %) | 48 / 234 (15.8 to 26.1 %) | -55 |
| AUX-TRAINED | run 1 | 108 / 234 (39.9 to 52.6 %) | 29 / 234 (8.8 to 17.2 %) | -79 |
| AUX-TRAINED | run 2 | 75 / 234 (26.4 to 38.3 %) | 40 / 234 (12.8 to 22.4 %) | -35 |
| AUX-HELDOUT | run 0 | 4 / 20 (8.1 to 41.6 %) | 2 / 20 (2.8 to 30.1 %) | -2 |
| AUX-HELDOUT | run 1 | 4 / 20 (8.1 to 41.6 %) | 1 / 20 (0.9 to 23.6 %) | -3 |
| AUX-HELDOUT | run 2 | 4 / 20 (8.1 to 41.6 %) | 1 / 20 (0.9 to 23.6 %) | -3 |

## Failure reasons at H = 5

Counts of evaluations by outcome at H = 5 (a valid evaluation has no reason).

| group | run | none (valid) | off_track | vx_below_5 |
|---|---|---|---|---|
| HEAVY | run 0 | 5 | 1 | 2 |
| HEAVY | run 1 | 8 | 0 | 0 |
| HEAVY | run 2 | 6 | 2 | 0 |
| POOL-UNTAUGHT | run 0 | 0 | 3 | 6 |
| POOL-UNTAUGHT | run 1 | 0 | 2 | 7 |
| POOL-UNTAUGHT | run 2 | 0 | 4 | 5 |
| VAL | run 0 | 0 | 3 | 1 |
| VAL | run 1 | 1 | 1 | 2 |
| VAL | run 2 | 1 | 0 | 3 |
| AUX-TRAINED | run 0 | 48 | 92 | 94 |
| AUX-TRAINED | run 1 | 29 | 84 | 121 |
| AUX-TRAINED | run 2 | 40 | 113 | 81 |
| AUX-HELDOUT | run 0 | 2 | 8 | 10 |
| AUX-HELDOUT | run 1 | 1 | 9 | 10 |
| AUX-HELDOUT | run 2 | 1 | 11 | 8 |

## Track-level changes

For each group and run, the number of tracks that were completed with both hold lengths, only with H = 1, only with H = 5, or with neither.

| group | run | both | only H = 1 | only H = 5 | neither |
|---|---|---|---|---|---|
| HEAVY | run 0 | 5 | 1 | 0 | 2 |
| HEAVY | run 1 | 6 | 0 | 2 | 0 |
| HEAVY | run 2 | 6 | 0 | 0 | 2 |
| POOL-UNTAUGHT | run 0 | 0 | 0 | 0 | 9 |
| POOL-UNTAUGHT | run 1 | 0 | 0 | 0 | 9 |
| POOL-UNTAUGHT | run 2 | 0 | 0 | 0 | 9 |
| VAL | run 0 | 0 | 2 | 0 | 2 |
| VAL | run 1 | 1 | 1 | 0 | 2 |
| VAL | run 2 | 1 | 1 | 0 | 2 |
| AUX-TRAINED | run 0 | 35 | 68 | 13 | 118 |
| AUX-TRAINED | run 1 | 27 | 81 | 2 | 124 |
| AUX-TRAINED | run 2 | 27 | 48 | 13 | 146 |
| AUX-HELDOUT | run 0 | 1 | 3 | 1 | 15 |
| AUX-HELDOUT | run 1 | 1 | 3 | 0 | 16 |
| AUX-HELDOUT | run 2 | 1 | 3 | 0 | 16 |

### The 21 real tracks, one row per track

Each cell is the outcome at H = 1 / at H = 5: `ok <lap2 in s>` for a valid evaluation, otherwise the failure reason.

| group | track | run 0 (H=1 / H=5) | run 1 (H=1 / H=5) | run 2 (H=1 / H=5) |
|---|---|---|---|---|
| HEAVY | brandshatch | ok 96.851 / ok 96.770 | ok 96.415 / ok 96.652 | ok 98.163 / ok 96.892 |
| HEAVY | melbourne | off_track / off_track | off_track / ok 130.099 | off_track / off_track |
| HEAVY | oschersleben | ok 101.290 / ok 100.865 | ok 100.651 / ok 100.768 | ok 102.323 / ok 100.948 |
| HEAVY | sakhir | off_track / vx_below_5 | ok 131.063 / ok 130.186 | ok 131.644 / ok 130.077 |
| HEAVY | saopaulo | ok 104.637 / vx_below_5 | ok 104.411 / ok 104.215 | ok 105.449 / ok 103.813 |
| HEAVY | sepang | ok 137.948 / ok 137.192 | vx_below_5 / ok 137.540 | vx_below_5 / off_track |
| HEAVY | spielberg | ok 100.595 / ok 100.305 | ok 100.061 / ok 100.151 | ok 101.379 / ok 99.879 |
| HEAVY | zandvoort | ok 113.223 / ok 113.193 | ok 113.075 / ok 113.160 | ok 114.607 / ok 113.570 |
| POOL-UNTAUGHT | austin | vx_below_5 / vx_below_5 | off_track / vx_below_5 | off_track / off_track |
| POOL-UNTAUGHT | catalunya | off_track / vx_below_5 | off_track / vx_below_5 | off_track / vx_below_5 |
| POOL-UNTAUGHT | hockenheim | off_track / vx_below_5 | off_track / off_track | off_track / off_track |
| POOL-UNTAUGHT | mexicocity | vx_below_5 / vx_below_5 | vx_below_5 / vx_below_5 | vx_below_5 / vx_below_5 |
| POOL-UNTAUGHT | montreal | off_track / off_track | off_track / vx_below_5 | off_track / off_track |
| POOL-UNTAUGHT | nuerburgring | off_track / vx_below_5 | off_track / off_track | off_track / vx_below_5 |
| POOL-UNTAUGHT | shanghai | off_track / off_track | off_track / vx_below_5 | off_track / vx_below_5 |
| POOL-UNTAUGHT | sochi | vx_below_5 / vx_below_5 | off_track / vx_below_5 | off_track / vx_below_5 |
| POOL-UNTAUGHT | yasmarina | off_track / off_track | off_track / vx_below_5 | off_track / off_track |
| VAL | ims | ok 58.605 / off_track | ok 58.171 / ok 58.063 | ok 57.188 / ok 57.095 |
| VAL | norisring | ok 58.357 / vx_below_5 | vx_below_5 / vx_below_5 | ok 57.832 / vx_below_5 |
| VAL | silverstone | off_track / off_track | ok 135.572 / off_track | vx_below_5 / vx_below_5 |
| VAL | moscowraceway | off_track / off_track | off_track / vx_below_5 | off_track / vx_below_5 |

### Auxiliary tracks whose outcome differs between H = 1 and H = 5

- AUX-TRAINED, run 0: only H = 1 (68): gen_000, gen_011, gen_018, gen_024, gen_039, gen_043, gen_062, gen_067, gen_070, gen_078, gen_081, gen_082, gen_091, gen_093, gen_099, gen_100, gen_104, gen_111, gen_113, gen_114, gen_118, gen_127, gen_130, gen_131, osm_1017340351, osm_103598914, osm_104661118, osm_1092277633, osm_111368196, osm_115069063, osm_1169782635, osm_118820675, osm_1264998312, osm_1265898391, osm_1285316409, osm_1315971778, osm_1368371116, osm_137243010, osm_143776624, osm_1494157810, osm_1530369521, osm_171558336, osm_191641339, osm_196899326, osm_218188079, osm_23840098, osm_245390562, osm_25507796, osm_25671471, osm_27782784, osm_31321783, osm_32346628, osm_34405294, osm_404430658, osm_41748838, osm_424067102, osm_426154259, osm_42871788, osm_43598473, osm_45482078, osm_506575340, osm_51765219, osm_60905520, osm_612265029, osm_803500133, osm_89176333, osm_95222745, osm_97404285; only H = 5 (13): gen_048, gen_074, gen_080, gen_115, gen_134, gen_137, gen_146, osm_205747014, osm_42783924, osm_486846335, osm_630395828, osm_660550893, osm_841515314.
- AUX-TRAINED, run 1: only H = 1 (81): gen_032, gen_037, gen_040, gen_049, gen_059, gen_061, gen_062, gen_065, gen_066, gen_067, gen_070, gen_072, gen_074, gen_077, gen_079, gen_082, gen_098, gen_099, gen_104, gen_110, gen_114, gen_125, gen_128, gen_130, gen_137, gen_145, gen_147, osm_103598914, osm_1092277633, osm_110390474, osm_111368196, osm_1126505364, osm_113311135, osm_115069063, osm_1169782635, osm_118820675, osm_119769710, osm_122524476, osm_1315971778, osm_1359379875, osm_1494157810, osm_152598338, osm_1530369521, osm_159636488, osm_164152811, osm_166852440, osm_172310552, osm_177330893, osm_179048507, osm_194441549, osm_205747014, osm_218188079, osm_23840098, osm_25507796, osm_25671471, osm_27782784, osm_28825115, osm_311644846, osm_32346628, osm_352414652, osm_406120334, osm_409834185, osm_424067102, osm_47657776, osm_488429454, osm_506575340, osm_53930351, osm_583743501, osm_60009149, osm_60905520, osm_612265029, osm_630395828, osm_660550893, osm_770953497, osm_803500133, osm_820427206, osm_841515314, osm_86413456, osm_89176333, osm_95222745, osm_97404285; only H = 5 (2): gen_115, osm_104661118.
- AUX-TRAINED, run 2: only H = 1 (48): gen_000, gen_024, gen_037, gen_040, gen_070, gen_082, gen_093, gen_094, gen_097, gen_104, gen_105, gen_110, gen_129, gen_132, osm_1007989410, osm_107581031, osm_115069063, osm_118729437, osm_1213613922, osm_122090243, osm_1315971778, osm_1368371116, osm_137243010, osm_14047742, osm_1494157810, osm_158221493, osm_170936090, osm_191641339, osm_19215302, osm_231524301, osm_25507796, osm_31321783, osm_32346628, osm_409834185, osm_42990647, osm_43598473, osm_45482078, osm_53930351, osm_572443699, osm_60905520, osm_612265029, osm_803500133, osm_820427206, osm_83179212, osm_87277405, osm_89176333, osm_95222745, osm_97404293; only H = 5 (13): gen_018, gen_055, gen_062, gen_074, gen_131, osm_101182095, osm_1092277633, osm_110390474, osm_113311135, osm_352414652, osm_42783924, osm_488429454, osm_51765219.
- AUX-HELDOUT, run 0: only H = 1 (3): gen_068, osm_279357480, osm_8585805; only H = 5 (1): osm_542888895.
- AUX-HELDOUT, run 1: only H = 1 (3): gen_112, osm_30174683, osm_8585805; only H = 5 (0): none.
- AUX-HELDOUT, run 2: only H = 1 (3): gen_112, osm_118131873, osm_95802415; only H = 5 (0): none.

## Validation tracks: gap to the benchmark lap

Benchmarks (seconds): ims 54.838 (benchmark lap2); norisring 54.641 (benchmark lap2); silverstone 127.221 (benchmark lap2); moscowraceway 110.334 (optimiser-predicted lap (no valid benchmark run recorded); a prediction, not a driven lap).
Gap = lap2 / benchmark - 1, in percent. H = 1 is listed as the comparison. An invalid evaluation has no lap time.

| run | track | benchmark s | H = 5: lap2, gap | H = 1: lap2, gap |
|---|---|---|---|---|
| run 0 | ims | 54.838 | invalid (off_track) | 58.605 s, +6.87 % |
| run 0 | norisring | 54.641 | invalid (vx_below_5) | 58.357 s, +6.80 % |
| run 0 | silverstone | 127.221 | invalid (off_track) | invalid (off_track) |
| run 0 | moscowraceway | 110.334 | invalid (off_track) | invalid (off_track) |
| run 1 | ims | 54.838 | 58.063 s, +5.88 % | 58.171 s, +6.08 % |
| run 1 | norisring | 54.641 | invalid (vx_below_5) | invalid (vx_below_5) |
| run 1 | silverstone | 127.221 | invalid (off_track) | 135.572 s, +6.56 % |
| run 1 | moscowraceway | 110.334 | invalid (vx_below_5) | invalid (off_track) |
| run 2 | ims | 54.838 | 57.095 s, +4.12 % | 57.188 s, +4.29 % |
| run 2 | norisring | 54.641 | invalid (vx_below_5) | 57.832 s, +5.84 % |
| run 2 | silverstone | 127.221 | invalid (vx_below_5) | invalid (vx_below_5) |
| run 2 | moscowraceway | 110.334 | invalid (vx_below_5) | invalid (off_track) |

## Readings fixed in the plan, applied literally

**Reading 1 (goal as first written).** The goal is met at H = 5 in a run if all four validation tracks are valid and every one is within 5 percent of its benchmark lap (read here as an absolute gap of at most 5 %).

- run 0: 0 of 4 validation tracks valid at H = 5 (invalid: ims, norisring, silverstone, moscowraceway); goal not met.
- run 1: 1 of 4 validation tracks valid at H = 5 (invalid: norisring, silverstone, moscowraceway); goal not met.
- run 2: 1 of 4 validation tracks valid at H = 5 (invalid: norisring, silverstone, moscowraceway); goal not met.

**Reading 2 (size of the effect).** The control rate matters if, in at least two of the three runs, the number of completed tracks at H = 5 differs from the number at H = 1 by at least 3 on the 9 never-trained pool tracks, or by at least 24 on the 234 lightly trained tracks. Difference is read as the absolute value. Both columns are reported.

| run | pool 9: H=5 minus H=1 | at least 3 | light 234: H=5 minus H=1 | at least 24 | either |
|---|---|---|---|---|---|
| run 0 | +0 | no | -55 | yes | yes |
| run 1 | +0 | no | -79 | yes | yes |
| run 2 | +0 | no | -35 | yes | yes |

Runs that reach at least one cut-off: 3 of 3. Cut-off condition (at least two runs): met. Conclusion by the plan's wording: the control rate matters.

The three differences in the light-234 column are all negative (fewer tracks completed at H = 5).

**Reading 3 (official scoring).** As written in the plan: the official test scoring stands as measured, without hold. The paper must say that it was measured with the network queried at every control step, whatever this check shows.

## Limits known in advance (from the plan)

- These are in-process evaluations, not official scoring.
- The simulator is deterministic, so each track is evaluated once per run and hold length.
- H = 5 matches training in the hold length only. Training rollouts also add action noise and model perturbations, start mostly in the middle of a lap and are short.
- The saved version of each run was chosen by evaluations made without hold, so the comparison is between two ways of running checkpoints that were selected under one of them.
