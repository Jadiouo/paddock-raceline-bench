# Ten heavily trained tracks: results

Plan: `studies/ten_tracks/PLAN.md`, committed before any run. The comparison is the stored result of the original network of the paper (the three V-w8 training runs, same seeds). Raw rows: `run/evalrounds_ten_s*.json`, `run/selection_ten_s*.json`, `run/evalfull_ten_s*.json` (275 tracks), `run/eval_repro_check.json`; training records in `run/ten_s<seed>/`. No test track was evaluated. The validation tracks took part in the choice of the chosen version, so their numbers are optimistic. In this analysis the 9 unused real tracks are shown as two groups: catalunya and montreal (taught here) and the other 7 (not taught).

Evaluation rows of the new runs: 3059; error rows: 0; none dropped. Runs found: ten0, ten1, ten2.

## Validity checks

**V**: passed

| check | result |
|---|---|
| V_s0 exit.txt | exit 0 |
| V_s0 log rows (behaviour cloning + round 1) | 2 |
| bc: log row (samples, losses, per-track rollout statistics, selection evaluation) vs armA_s0 | identical |
| bc: weights vs armA_s0 | identical |
| dagger1: log row (samples, losses, per-track rollout statistics, selection evaluation) vs armA_s0 | identical |
| dagger1: weights vs armA_s0 | identical |
| config.json (arguments, track lists, shares, plan hashes) vs armA_s0 | identical |
| method_sha256 of methods/G, V_s0 vs armA_s0 | identical |

**T/C/S**: passed

| run | check | result |
|---|---|---|
| - | plans: slimmed plans equal their sources; 8 installed plans equal the margin-2.0 folder | yes |
| ten0 | T: exit 0, 9 log rows, summary.json, 9 checkpoints, policy_alone.npz | yes |
| ten0 | T: episodes per round within 5 % of 3,000 / 2,000 (min 1990, max 3031 for the rounds) | yes |
| ten0 | T: method_sha256 equals the stored run of the same seed | yes |
| ten0 | C: config.json lists 10 real teacher tracks incl. catalunya and montreal, 234 auxiliary, original aux plan hashes | yes |
| ten0 | C: 488 teacher-track names incl. every mirrored twin; summary.json lists the same | yes |
| ten0 | C: share of the episodes of each of the 10 real tracks (with twin) over the 9 rows in [0.045, 0.055] (min 0.0499, max 0.0501); catalunya and montreal in every row | yes |
| ten0 | S: hold-1 evaluation of the four validation tracks equals the run's own selection evaluation (9 versions x 4 tracks); chosen = tag of policy_alone.npz, weights equal | yes |
| ten1 | T: exit 0, 9 log rows, summary.json, 9 checkpoints, policy_alone.npz | yes |
| ten1 | T: episodes per round within 5 % of 3,000 / 2,000 (min 1985, max 3016 for the rounds) | yes |
| ten1 | T: method_sha256 equals the stored run of the same seed | yes |
| ten1 | C: config.json lists 10 real teacher tracks incl. catalunya and montreal, 234 auxiliary, original aux plan hashes | yes |
| ten1 | C: 488 teacher-track names incl. every mirrored twin; summary.json lists the same | yes |
| ten1 | C: share of the episodes of each of the 10 real tracks (with twin) over the 9 rows in [0.045, 0.055] (min 0.0499, max 0.0501); catalunya and montreal in every row | yes |
| ten1 | S: hold-1 evaluation of the four validation tracks equals the run's own selection evaluation (9 versions x 4 tracks); chosen = tag of policy_alone.npz, weights equal | yes |
| ten2 | T: exit 0, 9 log rows, summary.json, 9 checkpoints, policy_alone.npz | yes |
| ten2 | T: episodes per round within 5 % of 3,000 / 2,000 (min 1990, max 3010 for the rounds) | yes |
| ten2 | T: method_sha256 equals the stored run of the same seed | yes |
| ten2 | C: config.json lists 10 real teacher tracks incl. catalunya and montreal, 234 auxiliary, original aux plan hashes | yes |
| ten2 | C: 488 teacher-track names incl. every mirrored twin; summary.json lists the same | yes |
| ten2 | C: share of the episodes of each of the 10 real tracks (with twin) over the 9 rows in [0.045, 0.055] (min 0.0499, max 0.0501); catalunya and montreal in every row | yes |
| ten2 | S: hold-1 evaluation of the four validation tracks equals the run's own selection evaluation (9 versions x 4 tracks); chosen = tag of policy_alone.npz, weights equal | yes |

**E**: passed

| check | result |
|---|---|
| passed | True |
| limit (smoke tests only) | None |

**R**: passed

| check | result |
|---|---|
| evaluation rows | 3059 |
| error rows | 0 |

Stored result of the network of the paper on catalunya and montreal, chosen version (policy_alone, failure_location), every control step: [0, 0, 0] of 2 per seed; the plan fixes 0 in every seed.

Stored result of the network of the paper on catalunya and montreal, last round (armA dagger8, evalrounds_A), every control step: [0, 0, 0] of 2 per seed; the plan fixes 0 in every seed.

Teacher on catalunya and montreal (`studies/teacher_ceiling/run/eval_teacher.json`, launch ramp 150 m, command through the interface): 2 of 2 completed; the plan fixes 2.

## Primary result: last round (dagger8), every control step, unassisted

| seed | catalunya (new run, last round) | montreal (new run, last round) | original network, last round (cat / mon) | original network, chosen (cat / mon) | teacher (cat / mon) |
|---|---|---|---|---|---|
| 0 | completed (121.1 s) | vx_below_5 at 1.91 of a lap | 0 / 0 | 0 / 0 | 1 / 1 |
| 1 | completed (121.0 s) | completed (110.0 s) | 0 / 0 | 0 / 0 | 1 / 1 |
| 2 | completed (120.9 s) | vx_below_5 at 1.92 of a lap | 0 / 0 | 0 / 0 | 1 / 1 |

Completed: catalunya 3 of 3 seeds, montreal 1 of 3 seeds, 4 of 6 evaluations (the network of the paper: 0 of 6; the teacher: 2 of 2).

## Context: the eight original heavily trained tracks and the taught tracks together

| seed | 8 original heavy tracks, last round, new run | same, original network (stored) | chosen version, new run | chosen version, original network (stored) |
|---|---|---|---|---|
| 0 | 5 / 8 | 6 / 8 | 5 / 8 | 6 / 8 |
| 1 | 6 / 8 | 6 / 8 | 5 / 8 | 6 / 8 |
| 2 | 5 / 8 | 5 / 8 | 5 / 8 | 6 / 8 |

Last round, the 8 original heavily trained tracks over the three seeds: 16 of 24 (original network, stored: 17 of 24). Taught tracks in all (the 8 and catalunya, montreal), last round: 20 of 30.

## The nine versions of every seed (no selection): catalunya and montreal

Cells are `hold 1 / hold 5`; 1 = completed. Hold 1 is the evaluation of the paper (every control step); hold 5 is the way the network is trained (queried every 5 control steps, output held), shown as a description. The completions of the nine versions are counted over versions that were not chosen by any score.

| run | version | catalunya | montreal | 4 validation tracks completed |
|---|---|---|---|---|
| ten0 | bc | 0 / 1 | 0 / 0 | 1 / 1 |
| ten0 | dagger1 | 0 / 1 | 0 / 1 | 2 / 1 |
| ten0 | dagger2 | 0 / 0 | 0 / 0 | 2 / 2 |
| ten0 | dagger3 | 1 / 1 | 1 / 0 | 1 / 1 |
| ten0 | dagger4 | 1 / 1 | 0 / 1 | 2 / 1 |
| ten0 | dagger5 | 1 / 1 | 1 / 1 | 2 / 1 |
| ten0 | dagger6 | 1 / 1 | 1 / 1 | 2 / 1 |
| ten0 | dagger7 | 1 / 1 | 0 / 1 | 2 / 1 |
| ten0 | dagger8 | 1 / 1 | 0 / 1 | 2 / 0 |
| ten1 | bc | 0 / 0 | 0 / 0 | 0 / 0 |
| ten1 | dagger1 | 0 / 1 | 0 / 0 | 1 / 1 |
| ten1 | dagger2 | 1 / 1 | 0 / 0 | 0 / 0 |
| ten1 | dagger3 | 1 / 1 | 0 / 0 | 1 / 0 |
| ten1 | dagger4 | 1 / 1 | 1 / 0 | 1 / 1 |
| ten1 | dagger5 | 1 / 1 | 1 / 1 | 1 / 2 |
| ten1 | dagger6 | 1 / 1 | 1 / 1 | 3 / 0 |
| ten1 | dagger7 | 1 / 1 | 1 / 1 | 3 / 1 |
| ten1 | dagger8 | 1 / 1 | 1 / 1 | 1 / 0 |
| ten2 | bc | 0 / 0 | 0 / 0 | 0 / 0 |
| ten2 | dagger1 | 0 / 0 | 0 / 0 | 1 / 0 |
| ten2 | dagger2 | 0 / 1 | 0 / 0 | 1 / 1 |
| ten2 | dagger3 | 0 / 1 | 1 / 0 | 1 / 1 |
| ten2 | dagger4 | 1 / 1 | 0 / 0 | 0 / 0 |
| ten2 | dagger5 | 1 / 1 | 1 / 0 | 1 / 1 |
| ten2 | dagger6 | 1 / 1 | 1 / 1 | 1 / 1 |
| ten2 | dagger7 | 1 / 1 | 0 / 1 | 1 / 1 |
| ten2 | dagger8 | 1 / 1 | 0 / 1 | 2 / 1 |

Completions of the nine versions over 3 seeds (27 evaluations each): catalunya 18 at hold 1 and 23 at hold 5; montreal 11 at hold 1 and 13 at hold 5. The stored original-training runs (arm A of `studies/consistent_rate/`, same recipe without the two tracks): 0 of 27 on each track at both holds.

## Completed tracks by group (hold 1, every control step)

### last round (dagger8)

| run | version | 8 original heavily trained | catalunya, montreal | other 7 unused real | 4 validation | 234 lightly trained | 20 held-back |
|---|---|---|---|---|---|---|---|
| ten0 | dagger8 | 5 / 8 (30.6 to 86.3 %) | 1 / 2 (9.5 to 90.5 %) | 0 / 7 (0.0 to 35.4 %) | 2 / 4 (15.0 to 85.0 %) | 105 / 234 (38.6 to 51.3 %) | 8 / 20 (21.9 to 61.3 %) |
| ten1 | dagger8 | 6 / 8 (40.9 to 92.9 %) | 2 / 2 (34.2 to 100.0 %) | 1 / 7 (2.6 to 51.3 %) | 1 / 4 (4.6 to 69.9 %) | 104 / 234 (38.2 to 50.8 %) | 9 / 20 (25.8 to 65.8 %) |
| ten2 | dagger8 | 5 / 8 (30.6 to 86.3 %) | 1 / 2 (9.5 to 90.5 %) | 1 / 7 (2.6 to 51.3 %) | 2 / 4 (15.0 to 85.0 %) | 89 / 234 (32.1 to 44.4 %) | 7 / 20 (18.1 to 56.7 %) |

### chosen version (the one `train.py` kept as `policy_alone.npz`)

| run | version | 8 original heavily trained | catalunya, montreal | other 7 unused real | 4 validation | 234 lightly trained | 20 held-back |
|---|---|---|---|---|---|---|---|
| ten0 | dagger8 | 5 / 8 (30.6 to 86.3 %) | 1 / 2 (9.5 to 90.5 %) | 0 / 7 (0.0 to 35.4 %) | 2 / 4 (15.0 to 85.0 %) | 105 / 234 (38.6 to 51.3 %) | 8 / 20 (21.9 to 61.3 %) |
| ten1 | dagger6 | 5 / 8 (30.6 to 86.3 %) | 2 / 2 (34.2 to 100.0 %) | 1 / 7 (2.6 to 51.3 %) | 3 / 4 (30.1 to 95.4 %) | 112 / 234 (41.5 to 54.2 %) | 9 / 20 (25.8 to 65.8 %) |
| ten2 | dagger8 | 5 / 8 (30.6 to 86.3 %) | 1 / 2 (9.5 to 90.5 %) | 1 / 7 (2.6 to 51.3 %) | 2 / 4 (15.0 to 85.0 %) | 89 / 234 (32.1 to 44.4 %) | 7 / 20 (18.1 to 56.7 %) |
| original 0 (stored) | chosen | 6 / 8 (40.9 to 92.9 %) | 0 / 2 (0.0 to 65.8 %) | 0 / 7 (0.0 to 35.4 %) | 2 / 4 (15.0 to 85.0 %) | 103 / 234 (37.8 to 50.4 %) | 4 / 20 (8.1 to 41.6 %) |
| original 1 (stored) | chosen | 6 / 8 (40.9 to 92.9 %) | 0 / 2 (0.0 to 65.8 %) | 0 / 7 (0.0 to 35.4 %) | 2 / 4 (15.0 to 85.0 %) | 108 / 234 (39.9 to 52.6 %) | 4 / 20 (8.1 to 41.6 %) |
| original 2 (stored) | chosen | 6 / 8 (40.9 to 92.9 %) | 0 / 2 (0.0 to 65.8 %) | 0 / 7 (0.0 to 35.4 %) | 2 / 4 (15.0 to 85.0 %) | 75 / 234 (26.4 to 38.3 %) | 4 / 20 (8.1 to 41.6 %) |

### after behaviour cloning (bc)

| run | version | 8 original heavily trained | catalunya, montreal | other 7 unused real | 4 validation | 234 lightly trained | 20 held-back |
|---|---|---|---|---|---|---|---|
| ten0 | bc | 0 / 8 (0.0 to 32.4 %) | 0 / 2 (0.0 to 65.8 %) | 0 / 7 (0.0 to 35.4 %) | 1 / 4 (4.6 to 69.9 %) | 7 / 234 (1.5 to 6.0 %) | 0 / 20 (0.0 to 16.1 %) |
| ten1 | bc | 0 / 8 (0.0 to 32.4 %) | 0 / 2 (0.0 to 65.8 %) | 0 / 7 (0.0 to 35.4 %) | 0 / 4 (0.0 to 49.0 %) | 8 / 234 (1.7 to 6.6 %) | 1 / 20 (0.9 to 23.6 %) |
| ten2 | bc | 0 / 8 (0.0 to 32.4 %) | 0 / 2 (0.0 to 65.8 %) | 0 / 7 (0.0 to 35.4 %) | 0 / 4 (0.0 to 49.0 %) | 3 / 234 (0.4 to 3.7 %) | 0 / 20 (0.0 to 16.1 %) |

The groups `catalunya, montreal` and `other 7 unused real` are the 9 unused real tracks of the paper split in two; in the new runs the first is taught, in the original runs neither is.

## Decision triggers (strict goal, validation tracks, the other seven unused real tracks)

Strict goal: all four validation tracks valid and each within 5 % of its benchmark lap (absolute gap), as in `studies/consistent_rate/PLAN.md`. Trigger D(a): a run completes all four validation tracks or reaches the strict goal with its chosen or its last-round version. Trigger D(b): at least two seeds complete at least 2 more of the other 7 unused real tracks (austin, hockenheim, mexicocity, nuerburgring, shanghai, sochi, yasmarina) than the network of the paper of the same seed, version for version (chosen against the stored `policy_alone`, last round against the stored original training run at hold 1).

| run | version | validation completed | gap of the completed tracks | strict goal |
|---|---|---|---|---|
| ten0 | chosen (dagger8) | 2 / 4 | ims +4.30 %, norisring +7.04 % | not met |
| ten0 | dagger8 (dagger8) | 2 / 4 | ims +4.30 %, norisring +7.04 % | not met |
| ten1 | chosen (dagger6) | 3 / 4 | ims +4.88 %, norisring +9.60 %, silverstone +7.24 % | not met |
| ten1 | dagger8 (dagger8) | 1 / 4 | ims +6.18 % | not met |
| ten2 | chosen (dagger8) | 2 / 4 | ims +4.95 %, norisring +13.43 % | not met |
| ten2 | dagger8 (dagger8) | 2 / 4 | ims +4.95 %, norisring +13.43 % | not met |

Completed of the other 7 unused real tracks, original network (stored) -> new run:

| version | seed 0 | seed 1 | seed 2 | trigger D(b) |
|---|---|---|---|---|
| chosen | 0 -> 0 (+0) | 0 -> 1 (+1) | 0 -> 1 (+1) | no |
| dagger8 | 0 -> 0 (+0) | 0 -> 1 (+1) | 0 -> 1 (+1) | no |

## Reading (rule of PLAN.md, applied literally)

Outcome letter: **M**

Outcome M. The seeds or the two tracks disagree: the last-round version completes catalunya in 3 of 3 seeds and montreal in 1 of 3 seeds, 4 of 6 evaluations (the chosen version completes 4 of 6, listed only, entering no reading). The paper reports the counts next to the 0 of 6 of the network of the paper and draws no conclusion on whether teaching the tracks is enough. It may say that the count rose from 0 of 6 to 4 of 6 and that this is below what the plan fixed for the statement that taught tracks are completed (at least two seeds on each track).

In outcomes T, F and M the paper may report, for catalunya and montreal separately and for each seed, whether the last-round version completes the track, next to the stored result of the network of the paper (0 of 2 in each of the three runs, 0 of 6 in all) and the teacher (2 of 2). The conclusion reaches these two tracks only. They are two of the nine unused real tracks and the only two for which the teacher's solver found a usable plan, so they may be among the easier of the nine (limit 2); the other seven are not taught here. The paper may not say anything about the other seven, may not say that the unused real tracks as a group would be completed if taught, may not say anything about the test tracks (not evaluated), may not say that the goal is reached (the strict goal is read separately), and may not generalise beyond three seeds, the V-w8 recipe and these tracks.

## Episode shares in the training logs (description)

| run | episodes in the 9 rows | share of each original heavy track (with its twin) | share of each of catalunya, montreal | share of the 234 auxiliary tracks together |
|---|---|---|---|---|
| ten0 | 19017 | 5.00 % | 5.00 % | 50.03 % |
| ten1 | 18993 | 5.00 % | 5.00 % | 49.97 % |
| ten2 | 19008 | 4.99 % | 5.00 % | 50.05 % |
| original 0 (stored) | 19018 | 6.25 % | - | 50.01 % |
| original 1 (stored) | 18991 | 6.25 % | - | 49.99 % |
| original 2 (stored) | 19017 | 6.25 % | - | 50.02 % |

## Deviations from the plan (`run/deviations.md`)

None recorded.
