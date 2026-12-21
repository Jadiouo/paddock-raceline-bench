# Track geometry and completion: results

Analysis plan: `PLAN.md`, committed before the geometry metrics were joined with any completion outcome. This document is the result of that plan. It is a post-hoc, descriptive analysis; it tests no goal of the project and makes no causal claim. Every table in the plan (A to G) is reported below, in the plan's order. Tracks are the unit; the three training runs use the same tracks and are shown side by side, never pooled. Intervals are Wilson 95% intervals (z = 1.959964), written as percentages. A track counts as completed when the network driving alone gave a valid two-lap evaluation.

Per-track data for plotting: `tables/track_level.csv`. All other tables are in `tables/` as CSV.

## A. Geometry metrics by group

Median, minimum and maximum of each metric within each track group (unit: track; no outcome involved). The lightly trained group is also listed split by track source, because source and geometry are entangled.

| Group (n) | r_min_smooth5_m: median [min, max] | n_corners_R50: median [min, max] | w_min_m: median [min, max] | n_corners_R30: median [min, max] | n_corners_R100: median [min, max] | turn_rad_per_km: median [min, max] | length_m: median [min, max] |
|---|---|---|---|---|---|---|---|
| heavily trained real (8) | 11.32 [8.129, 20.83] | 7.5 [4, 11] | 8.686 [7.45, 13.62] | 7 [2, 9] | 10 [8, 12] | 5.222 [4.053, 6.741] | 4316 [3693, 5538] |
| never-trained pool real (9) | 9.52 [6.31, 13.53] | 9 [6, 14] | 9.742 [7.388, 11.13] | 7 [4, 12] | 10 [7, 16] | 6.087 [4.946, 6.355] | 5145 [4298, 5842] |
| validation real (4) | 10.74 [9.515, 184.5] | 5 [0, 9] | 10.79 [9.718, 15.3] | 3 [0, 9] | 8 [0, 12] | 5.112 [1.596, 7.552] | 4043 [2296, 5887] |
| lightly trained auxiliary (234) | 14.79 [9.248, 44.49] | 6 [1, 13] | 12.01 [12, 20] | 4 [0, 11] | 9 [4, 17] | 5.478 [2.761, 11.36] | 3966 [2004, 6859] |
| of which generated (108) | 12.65 [9.411, 26.45] | 7 [1, 13] | 12.04 [12, 16.54] | 5 [1, 11] | 10 [4, 17] | 4.644 [2.761, 7.91] | 4413 [2322, 6859] |
| of which map (126) | 17.89 [9.248, 44.49] | 5 [2, 12] | 12 [12, 20] | 3 [0, 8] | 8 [4, 14] | 6.216 [3.074, 11.36] | 3490 [2004, 6612] |
| held-back auxiliary (20) | 13.26 [9.85, 44.15] | 7.5 [1, 13] | 12 [12, 15.72] | 5 [0, 9] | 11 [4, 16] | 5.432 [3.784, 10.12] | 4542 [2014, 6423] |

Note: for the auxiliary tracks `w_min_m` is a design value (about 12 m) and barely varies.

## B. Thirds within the lightly trained auxiliary tracks

Unit: track. The 234 lightly trained tracks are ranked by the metric (ascending, ties broken by track name) and cut into thirds of 78 (third 1 = lowest metric values, third 3 = highest). For the two primary metrics the same split is repeated inside the 108 generated tracks (thirds of 36) and the 126 map-data tracks (thirds of 42). For `r_min_smooth5_m` a low value means a tighter corner; for the other metrics a high value means more corners or more turning. Each cell is completed/size (proportion) [Wilson 95% interval], per training run. The secondary metrics are reported for the 234 tracks only, as a check.

### B1. Thirds by `r_min_smooth5_m`

| Scope, third | n | Metric range in third | Run 0 | Run 1 | Run 2 |
|---|---|---|---|---|---|
| all234, third 1 | 78 | 9.248 to 12.87 | 18/78 (23.1%) [15.1, 33.6] | 20/78 (25.6%) [17.3, 36.3] | 9/78 (11.5%) [6.2, 20.5] |
| all234, third 2 | 78 | 12.91 to 17.74 | 35/78 (44.9%) [34.3, 55.9] | 34/78 (43.6%) [33.1, 54.6] | 18/78 (23.1%) [15.1, 33.6] |
| all234, third 3 | 78 | 17.88 to 44.49 | 50/78 (64.1%) [53.0, 73.9] | 54/78 (69.2%) [58.3, 78.4] | 48/78 (61.5%) [50.4, 71.6] |
| generated108, third 1 | 36 | 9.411 to 11.86 | 7/36 (19.4%) [9.8, 35.0] | 8/36 (22.2%) [11.7, 38.1] | 5/36 (13.9%) [6.1, 28.7] |
| generated108, third 2 | 36 | 11.88 to 13.99 | 7/36 (19.4%) [9.8, 35.0] | 10/36 (27.8%) [15.8, 44.0] | 5/36 (13.9%) [6.1, 28.7] |
| generated108, third 3 | 36 | 14.15 to 26.45 | 21/36 (58.3%) [42.2, 72.9] | 18/36 (50.0%) [34.5, 65.5] | 11/36 (30.6%) [18.0, 46.9] |
| map126, third 1 | 42 | 9.248 to 15.11 | 16/42 (38.1%) [25.0, 53.2] | 17/42 (40.5%) [27.0, 55.5] | 6/42 (14.3%) [6.7, 27.8] |
| map126, third 2 | 42 | 15.21 to 21.08 | 19/42 (45.2%) [31.2, 60.1] | 23/42 (54.8%) [39.9, 68.8] | 19/42 (45.2%) [31.2, 60.1] |
| map126, third 3 | 42 | 21.26 to 44.49 | 33/42 (78.6%) [64.1, 88.3] | 32/42 (76.2%) [61.5, 86.5] | 29/42 (69.0%) [54.0, 80.9] |

### B2. Thirds by `n_corners_R50`

| Scope, third | n | Metric range in third | Run 0 | Run 1 | Run 2 |
|---|---|---|---|---|---|
| all234, third 1 | 78 | 1 to 5 | 50/78 (64.1%) [53.0, 73.9] | 47/78 (60.3%) [49.2, 70.4] | 31/78 (39.7%) [29.6, 50.8] |
| all234, third 2 | 78 | 5 to 8 | 31/78 (39.7%) [29.6, 50.8] | 36/78 (46.2%) [35.5, 57.1] | 31/78 (39.7%) [29.6, 50.8] |
| all234, third 3 | 78 | 8 to 13 | 22/78 (28.2%) [19.4, 39.0] | 25/78 (32.1%) [22.7, 43.0] | 13/78 (16.7%) [10.0, 26.5] |
| generated108, third 1 | 36 | 1 to 6 | 19/36 (52.8%) [37.0, 68.0] | 18/36 (50.0%) [34.5, 65.5] | 8/36 (22.2%) [11.7, 38.1] |
| generated108, third 2 | 36 | 6 to 9 | 10/36 (27.8%) [15.8, 44.0] | 11/36 (30.6%) [18.0, 46.9] | 11/36 (30.6%) [18.0, 46.9] |
| generated108, third 3 | 36 | 9 to 13 | 6/36 (16.7%) [7.9, 31.9] | 7/36 (19.4%) [9.8, 35.0] | 2/36 (5.6%) [1.5, 18.1] |
| map126, third 1 | 42 | 2 to 4 | 29/42 (69.0%) [54.0, 80.9] | 28/42 (66.7%) [51.6, 79.0] | 23/42 (54.8%) [39.9, 68.8] |
| map126, third 2 | 42 | 5 to 6 | 19/42 (45.2%) [31.2, 60.1] | 20/42 (47.6%) [33.4, 62.3] | 16/42 (38.1%) [25.0, 53.2] |
| map126, third 3 | 42 | 6 to 12 | 20/42 (47.6%) [33.4, 62.3] | 24/42 (57.1%) [42.2, 70.9] | 15/42 (35.7%) [23.0, 50.8] |

### B3. Thirds by `n_corners_R30` (secondary, check)

| Scope, third | n | Metric range in third | Run 0 | Run 1 | Run 2 |
|---|---|---|---|---|---|
| all234, third 1 | 78 | 0 to 3 | 54/78 (69.2%) [58.3, 78.4] | 52/78 (66.7%) [55.6, 76.1] | 41/78 (52.6%) [41.6, 63.3] |
| all234, third 2 | 78 | 3 to 5 | 30/78 (38.5%) [28.4, 49.6] | 31/78 (39.7%) [29.6, 50.8] | 23/78 (29.5%) [20.5, 40.4] |
| all234, third 3 | 78 | 5 to 11 | 19/78 (24.4%) [16.2, 34.9] | 25/78 (32.1%) [22.7, 43.0] | 11/78 (14.1%) [8.1, 23.5] |

### B4. Thirds by `n_corners_R100` (secondary, check)

| Scope, third | n | Metric range in third | Run 0 | Run 1 | Run 2 |
|---|---|---|---|---|---|
| all234, third 1 | 78 | 4 to 7 | 45/78 (57.7%) [46.6, 68.0] | 39/78 (50.0%) [39.2, 60.8] | 29/78 (37.2%) [27.3, 48.3] |
| all234, third 2 | 78 | 7 to 10 | 33/78 (42.3%) [32.0, 53.4] | 40/78 (51.3%) [40.4, 62.1] | 28/78 (35.9%) [26.1, 47.0] |
| all234, third 3 | 78 | 11 to 17 | 25/78 (32.1%) [22.7, 43.0] | 29/78 (37.2%) [27.3, 48.3] | 18/78 (23.1%) [15.1, 33.6] |

### B5. Thirds by `turn_rad_per_km` (secondary, check)

| Scope, third | n | Metric range in third | Run 0 | Run 1 | Run 2 |
|---|---|---|---|---|---|
| all234, third 1 | 78 | 2.761 to 4.749 | 35/78 (44.9%) [34.3, 55.9] | 40/78 (51.3%) [40.4, 62.1] | 28/78 (35.9%) [26.1, 47.0] |
| all234, third 2 | 78 | 4.776 to 6.186 | 38/78 (48.7%) [37.9, 59.6] | 36/78 (46.2%) [35.5, 57.1] | 29/78 (37.2%) [27.3, 48.3] |
| all234, third 3 | 78 | 6.205 to 11.36 | 30/78 (38.5%) [28.4, 49.6] | 32/78 (41.0%) [30.8, 52.1] | 18/78 (23.1%) [15.1, 33.6] |

### B6. Thirds by `length_m` (secondary, check)

| Scope, third | n | Metric range in third | Run 0 | Run 1 | Run 2 |
|---|---|---|---|---|---|
| all234, third 1 | 78 | 2004 to 3502 | 37/78 (47.4%) [36.7, 58.4] | 38/78 (48.7%) [37.9, 59.6] | 25/78 (32.1%) [22.7, 43.0] |
| all234, third 2 | 78 | 3505 to 4411 | 37/78 (47.4%) [36.7, 58.4] | 38/78 (48.7%) [37.9, 59.6] | 25/78 (32.1%) [22.7, 43.0] |
| all234, third 3 | 78 | 4416 to 6859 | 29/78 (37.2%) [27.3, 48.3] | 32/78 (41.0%) [30.8, 52.1] | 25/78 (32.1%) [22.7, 43.0] |

Ties: `n_corners_R50`, `n_corners_R30` and `n_corners_R100` are small integers, so many tracks share a value; the ranking by track name therefore separates tracks with identical metric values into different thirds. The metric range columns show where the cuts fall.

## C. Geometry-matched auxiliary subsets

Unit: track. Subset of the 234 lightly trained tracks whose `r_min_smooth5_m` and `n_corners_R50` both lie inside (inclusive of the end points) the range spanned by (i) the 8 heavily trained real tracks and (ii) the 9 never-trained pool real tracks. Width cannot be matched: every auxiliary track is at least 12 m wide and most real tracks are narrower.

- (i) range of the 8 heavily trained real tracks: `r_min_smooth5_m` in [8.129, 20.83], `n_corners_R50` in [4, 11]
- (ii) range of the 9 never-trained pool real tracks: `r_min_smooth5_m` in [6.31, 13.53], `n_corners_R50` in [6, 14]

| Subset | Size | Run 0 | Run 1 | Run 2 | Composition |
|---|---|---|---|---|---|
| (i) range of the 8 heavily trained real tracks | 165 | 59/165 (35.8%) [28.8, 43.3] | 64/165 (38.8%) [31.7, 46.4] | 39/165 (23.6%) [17.8, 30.7] | 91 generated, 74 map |
| (ii) range of the 9 never-trained pool real tracks | 71 | 13/71 (18.3%) [11.0, 28.8] | 17/71 (23.9%) [15.5, 35.0] | 8/71 (11.3%) [5.8, 20.7] | 56 generated, 15 map |

## D. Real tracks

Unit: track (21 real tracks). Columns: group; the three primary metrics; the reference controller's smallest distance to the track edge in a valid evaluation (a difficulty proxy that does not come from the network); the teacher's status for the track; completion by the network alone in runs 0, 1, 2 (1 = completed).

| Track | Group | r_min_smooth5_m | n_corners_R50 | w_min_m | Ref. min edge dist. (m) | Teacher status | Run 0 | Run 1 | Run 2 |
|---|---|---|---|---|---|---|---|---|---|
| brandshatch | heavy8 | 20.83 | 7 | 7.45 | 2.05 | taught: teacher plan, used in training | 1 | 1 | 1 |
| melbourne | heavy8 | 8.129 | 11 | 8.05 | 2.24 | taught: teacher plan, used in training | 0 | 0 | 0 |
| oschersleben | heavy8 | 19.62 | 8 | 8.434 | 2.83 | taught: teacher plan, used in training | 1 | 1 | 1 |
| sakhir | heavy8 | 9.602 | 10 | 10.78 | 3.87 | taught: teacher plan, used in training | 0 | 1 | 1 |
| saopaulo | heavy8 | 14.29 | 7 | 8.937 | 3.18 | taught: teacher plan, used in training | 1 | 1 | 1 |
| sepang | heavy8 | 10.74 | 9 | 13.62 | 4.55 | taught: teacher plan, used in training | 1 | 0 | 0 |
| spielberg | heavy8 | 8.18 | 4 | 10.18 | 3.01 | taught: teacher plan, used in training | 1 | 1 | 1 |
| zandvoort | heavy8 | 11.89 | 6 | 7.984 | 1.98 | taught: teacher plan, used in training | 1 | 1 | 1 |
| austin | unused9 | 9.52 | 9 | 11.08 | 3.71 | solver did not converge | 0 | 0 | 0 |
| catalunya | unused9 | 10.51 | 8 | 8.569 | 3.04 | plan solved, not used in training | 0 | 0 | 0 |
| hockenheim | unused9 | 10.82 | 9 | 7.388 | 2.29 | solver did not converge | 0 | 0 | 0 |
| mexicocity | unused9 | 8.393 | 10 | 9.742 | 2.83 | solver did not converge | 0 | 0 | 0 |
| montreal | unused9 | 11.13 | 6 | 8.164 | 2.23 | plan solved, not used in training | 0 | 0 | 0 |
| nuerburgring | unused9 | 13.53 | 9 | 7.622 | 2.63 | solver did not converge | 0 | 0 | 0 |
| shanghai | unused9 | 6.31 | 6 | 10.1 | 2.67 | no record | 0 | 0 | 0 |
| sochi | unused9 | 7.825 | 11 | 11.13 | 3.26 | plan unusable (out-lap invalid) | 0 | 0 | 0 |
| yasmarina | unused9 | 7.459 | 14 | 10 | 2.64 | no record | 0 | 0 | 0 |
| ims | val4 | 184.5 | 0 | 15.3 | 4.90 | no teacher plan | 1 | 1 | 1 |
| moscowraceway | val4 | 9.69 | 9 | 9.718 | 2.98 | no teacher plan | 0 | 0 | 0 |
| norisring | val4 | 9.515 | 3 | 10.3 | 3.42 | no teacher plan | 1 | 0 | 1 |
| silverstone | val4 | 11.8 | 7 | 11.27 | 4.49 | no teacher plan | 0 | 1 | 0 |

Range of the 8 heavily trained tracks (inclusive): `r_min_smooth5_m` in [8.129, 20.83]; `n_corners_R50` in [4, 11]; `w_min_m` in [7.45, 13.62].

Never-trained pool tracks against that range, one row per track:

| Track | Inside on r_min_smooth5_m | Inside on n_corners_R50 | Inside on w_min_m | Inside on all three | Completed in any run (1/0) |
|---|---|---|---|---|---|
| austin | yes | yes | yes | yes | 0 |
| catalunya | yes | yes | yes | yes | 0 |
| hockenheim | yes | yes | no | no | 0 |
| mexicocity | yes | yes | yes | yes | 0 |
| montreal | yes | yes | yes | yes | 0 |
| nuerburgring | yes | yes | yes | yes | 0 |
| shanghai | no | yes | yes | no | 0 |
| sochi | no | yes | yes | no | 0 |
| yasmarina | no | no | yes | no | 0 |

The two derived counts (the intervals apply to the tracks inside the range):

| Subset | Tracks | Inside the heavy group's range on all three metrics | Of those, completed in any run | Run 0 | Run 1 | Run 2 |
|---|---|---|---|---|---|---|
| never-trained pool tracks (9) | 9 | 5 of 9 | 0 of 5 | 0/5 (0.0%) [0.0, 43.4] | 0/5 (0.0%) [0.0, 43.4] | 0/5 (0.0%) [0.0, 43.4] |
| pool tracks the teacher solved (catalunya, montreal) | 2 | 2 of 2 | 0 of 2 | 0/2 (0.0%) [0.0, 65.8] | 0/2 (0.0%) [0.0, 65.8] | 0/2 (0.0%) [0.0, 65.8] |

## E. Completion by group, with intervals

Unit: track. Completion of the network alone, per group and run, with Wilson 95% intervals (the group totals of the paper's Table 1). The test group is included as 0 of 4 in each run; its data files were not used in this analysis. The three runs share the same tracks and are not independent samples of tracks.

| Group | n | Run 0 | Run 1 | Run 2 |
|---|---|---|---|---|
| heavily trained real (8) | 8 | 6/8 (75.0%) [40.9, 92.9] | 6/8 (75.0%) [40.9, 92.9] | 6/8 (75.0%) [40.9, 92.9] |
| never-trained pool real (9) | 9 | 0/9 (0.0%) [0.0, 29.9] | 0/9 (0.0%) [0.0, 29.9] | 0/9 (0.0%) [0.0, 29.9] |
| validation real (4) | 4 | 2/4 (50.0%) [15.0, 85.0] | 2/4 (50.0%) [15.0, 85.0] | 2/4 (50.0%) [15.0, 85.0] |
| lightly trained auxiliary (234) | 234 | 103/234 (44.0%) [37.8, 50.4] | 108/234 (46.2%) [39.9, 52.6] | 75/234 (32.1%) [26.4, 38.3] |
| held-back auxiliary (20) | 20 | 4/20 (20.0%) [8.1, 41.6] | 4/20 (20.0%) [8.1, 41.6] | 4/20 (20.0%) [8.1, 41.6] |
| test real (4) | 4 | 0/4 (0.0%) [0.0, 49.0] | 0/4 (0.0%) [0.0, 49.0] | 0/4 (0.0%) [0.0, 49.0] |

## F. Threshold sensitivity of the earlier auxiliary diagnostic

The diagnostic's rule (`studies/aux_eval/PREREG.md`): with A the completed fraction on the lightly trained auxiliary tracks, A at or above the upper threshold in all three runs reads as reading 1; A at or below the lower threshold in all three runs reads as reading 2; anything else is 'mixed'. Original thresholds: 60% and 20%. Unit: the 234 tracks; fractions per run below.

| Run | Completed / 234 | Fraction (%) |
|---|---|---|
| 0 | 103/234 | 44.0 |
| 1 | 108/234 | 46.2 |
| 2 | 75/234 | 32.1 |

The verdict is 'mixed' if and only if both conditions hold, and the two conditions do not depend on each other:

- upper threshold strictly greater than the smallest of the three fractions: greater than 75/234 = 32.1% (so any upper threshold from just above 32.1% up to 100%; the original 60% is 27.9 percentage points above it);
- lower threshold strictly smaller than the largest of the three fractions: less than 108/234 = 46.2% (so any lower threshold from 0% up to just below 46.2%; the original 20% is 26.2 percentage points below it).

The three fractions lie between the original thresholds (all above 20% and all below 60%). If the upper threshold were at or below 32.1%, or the lower threshold at or above 46.2%, the rule would return a non-mixed verdict. These ranges are exact for the counts; they do not account for sampling uncertainty (see E).

## G. Valid validation tracks during training

Unit: the 4 validation tracks, evaluated after the copying round (round 0, imitation only) and after each of the 8 correction rounds, taken from the existing training logs (`sel_student_valid`; network alone). Counts out of 4; no new run.

| Round | Stage | Run 0 | Run 1 | Run 2 |
|---|---|---|---|---|
| 0 | copying only | 1 | 1 | 1 |
| 1 | correction round 1 | 1 | 1 | 1 |
| 2 | correction round 2 | 2 | 1 | 2 |
| 3 | correction round 3 | 1 | 0 | 1 |
| 4 | correction round 4 | 1 | 1 | 1 |
| 5 | correction round 5 | 2 | 0 | 1 |
| 6 | correction round 6 | 2 | 2 | 0 |
| 7 | correction round 7 | 1 | 2 | 1 |
| 8 | correction round 8 | 2 | 2 | 2 |

## Limits known in advance (from the plan)

- Geometry is not difficulty. The metrics ignore speed, elevation and the car model.
- Auxiliary tracks are smoother by construction (map-data centre lines were smoothed; generated tracks are built from straights, transition curves and arcs) and at least 12 m wide, so their metrics are not on the same footing as those of real tracks.
- The auxiliary lists contain only tracks the teacher could solve.
- The real groups hold 8, 9 and 4 tracks. Nothing about them can be more than a count.
- The plan was written knowing the outcomes in aggregate and per track.
- The three training runs share the same tracks; the three columns are three runs on one set of tracks, not three independent samples.
