# Training coverage of the lightly trained tracks: results

Plan: `studies/train_coverage/PLAN.md`, committed before the replay was run. The networks are the three training runs of the paper (V-w8, seeds 0, 1, 2); the training samples are those of a deterministic replay of the episode collection (`replay.py`), counted in 10 m bins of the centre line of each of the 234 lightly trained tracks, a track and its mirrored twin together. Raw counts: `run/replay_s<seed>/bin_counts.npz`; per-track values: `run/coverage_tracks.csv`. This is a description of the training data; it is not an evaluation of any network, and no test track was touched.

## Validity checks

**V1**: passed

| check | result |
|---|---|
| seed 0: teacher_stats vs the paper's run (studies/rg2_eval/run/v_w8) | identical: 9 rows, 17424 values compared |
| seed 0: teacher_stats vs the run that saved the networks (studies/consistent_rate/run/armA_s0) | identical: 9 rows, 17424 values compared |
| seed 0: config.json vs the run that saved the networks (arguments, track lists, shares, plan hashes) | identical |
| seed 0: method_sha256 of methods/G (information only; the behaviour is what is compared) | equal to the run that saved the networks |
| seed 1: teacher_stats vs the paper's run (studies/rg2_eval/run/v_w8_s1) | identical: 9 rows, 17424 values compared |
| seed 1: teacher_stats vs the run that saved the networks (studies/consistent_rate/run/armA_s1) | identical: 9 rows, 17424 values compared |
| seed 1: config.json vs the run that saved the networks (arguments, track lists, shares, plan hashes) | identical |
| seed 1: method_sha256 of methods/G (information only; the behaviour is what is compared) | equal to the run that saved the networks |
| seed 2: teacher_stats vs the paper's run (studies/rg2_eval/run/v_w8_s2) | identical: 9 rows, 17424 values compared |
| seed 2: teacher_stats vs the run that saved the networks (studies/consistent_rate/run/armA_s2) | identical: 9 rows, 17424 values compared |
| seed 2: config.json vs the run that saved the networks (arguments, track lists, shares, plan hashes) | identical |
| seed 2: method_sha256 of methods/G (information only; the behaviour is what is compared) | equal to the run that saved the networks |

**V2**: passed

| check | result |
|---|---|
| seed 0: samples and new samples per round vs the paper's run | identical (after the last round 5799069) |
| seed 0: samples and new samples per round vs the run that saved the networks | identical (after the last round 5799069) |
| seed 0: recorded samples of every auxiliary track and stage within [ctrl_steps / 5, (ctrl_steps + 4 episodes) / 5] | yes |
| seed 1: samples and new samples per round vs the paper's run | identical (after the last round 5747035) |
| seed 1: samples and new samples per round vs the run that saved the networks | identical (after the last round 5747035) |
| seed 1: recorded samples of every auxiliary track and stage within [ctrl_steps / 5, (ctrl_steps + 4 episodes) / 5] | yes |
| seed 2: samples and new samples per round vs the paper's run | identical (after the last round 5626349) |
| seed 2: samples and new samples per round vs the run that saved the networks | identical (after the last round 5626349) |
| seed 2: recorded samples of every auxiliary track and stage within [ctrl_steps / 5, (ctrl_steps + 4 episodes) / 5] | yes |

**V3**: passed

| check | result |
|---|---|
| seed 0: aux_eval, AUX-TRAINED completed (plan: 103 of 234), error rows, names = train_set.json | 103 of 234, 0 error rows, names equal |
| seed 0: the network of aux_eval is policy_alone.npz of the paper's run, and equals dagger5 of the run that saved the networks | yes |
| seed 1: aux_eval, AUX-TRAINED completed (plan: 108 of 234), error rows, names = train_set.json | 108 of 234, 0 error rows, names equal |
| seed 1: the network of aux_eval is policy_alone.npz of the paper's run, and equals dagger8 of the run that saved the networks | yes |
| seed 2: aux_eval, AUX-TRAINED completed (plan: 75 of 234), error rows, names = train_set.json | 75 of 234, 0 error rows, names equal |
| seed 2: the network of aux_eval is policy_alone.npz of the paper's run, and equals dagger2 of the run that saved the networks | yes |
| seed 0: the 234 auxiliary tracks of the replay equal the 234 of train_set.json | yes |
| seed 1: the 234 auxiliary tracks of the replay equal the 234 of train_set.json | yes |
| seed 2: the 234 auxiliary tracks of the replay equal the 234 of train_set.json | yes |

**R**: passed

| check | result |
|---|---|
| seed 0: exit 0, 9 log rows, no FAILED.txt, bin counts and meta.json | yes |
| seed 0: recorded positions = samples added to the data set, job by job (all 4680 stage-track keys), and the metres between first and last sample of an episode account for progress_m (at most 10 m per episode) | yes |
| seed 0: count arrays (4680): n_bins = floor(L / 10 m), L = length_m of meta.json, sum = recorded samples; all 10 stages, 468 names | yes |
| seed 1: exit 0, 9 log rows, no FAILED.txt, bin counts and meta.json | yes |
| seed 1: recorded positions = samples added to the data set, job by job (all 4680 stage-track keys), and the metres between first and last sample of an episode account for progress_m (at most 10 m per episode) | yes |
| seed 1: count arrays (4680): n_bins = floor(L / 10 m), L = length_m of meta.json, sum = recorded samples; all 10 stages, 468 names | yes |
| seed 2: exit 0, 9 log rows, no FAILED.txt, bin counts and meta.json | yes |
| seed 2: recorded positions = samples added to the data set, job by job (all 4680 stage-track keys), and the metres between first and last sample of an episode account for progress_m (at most 10 m per episode) | yes |
| seed 2: count arrays (4680): n_bins = floor(L / 10 m), L = length_m of meta.json, sum = recorded samples; all 10 stages, 468 names | yes |

## Reading (rule of PLAN.md, applied literally)

Outcome letter: **C**

Outcome C. The training data of the chosen versions are not sparse along the lightly trained tracks at the level of one sample per 10 m bin: in the data that the chosen version of each run was fitted on (behaviour cloning and the DAgger rounds 1 to 5, 1 to 8 and 1 to 2 in runs 0, 1 and 2), with a track and its mirrored twin together and one sample enough for a bin to count, the median over the 234 tracks of the share of 10 m bins with at least one training sample is 1.000000, 1.000000 and 1.000000 in runs 0, 1 and 2 (at least 0.95 in all three), and the tenth percentile is 1.000000, 1.000000 and 0.978414 (at least 0.80 in all three). The paper may say: for the median lightly trained track at least 95 percent of the 10 m bins hold a training sample, and the tenth percentile of the tracks reaches at least 80 percent. It may add the share of bins with at least five samples (median 1.000000, 1.000000 and 0.968803). The paper may not say that every track or all tracks are covered (the rule lets a tenth of the tracks fall below 0.80), that coverage explains the failures of the network on these tracks or that it does not, or that the training data hold the situations (speed, lateral position, heading, previous commands) that the network meets when it drives alone, and may not say more than this statement about positions along the centre line.

In outcomes C and P the paper may report, for each run, the share of 10 m bins of the centre line with at least one and with at least five training samples (a track and its mirrored twin together; median and tenth percentile over the 234 lightly trained tracks), the same for behaviour cloning and for the DAgger rounds separately, the number of tracks completed by the chosen version in each third of the tracks ordered by the share of bins with at least five samples (with Wilson 95 percent intervals), and the Spearman correlation between that share and the minimum corner radius. It may also give the median share of bins with at least one sample in the data of the whole run (behaviour cloning and all eight rounds): 1.000000, 1.000000 and 1.000000; the chosen versions were fitted on part of these data only. These numbers are descriptions, with no threshold and no part in the reading. The paper may not say that coverage is a reason for the failures of the network, or that it is not (the thirds also differ in geometry, length and origin of the track, and the replay says nothing about the states the network reaches when it drives alone); may not say that the samples in a bin hold the situations in which the network meets that stretch at evaluation; may not say anything about the eight heavily trained tracks, the unused real tracks, the validation tracks or the test tracks (not replayed); and may not generalise beyond three runs of this recipe.

## Primary quantity: Coverage_1 of the 234 tracks, data the chosen version was fitted on

Coverage_1 of a track = the share of its 10 m bins with at least one training sample, in the data that the chosen version of the run was fitted on (behaviour cloning and the rounds 1 to 5, 1 to 8 and 1 to 2 in runs 0, 1, 2; a track and its mirrored twin together). Rule: C if in all three seeds the median is at least 0.95 and the 10th percentile at least 0.80; S if in at least two seeds the median is below 0.50; P otherwise.

| seed | tracks | min | 10th percentile | 25th | median | 75th | 90th | max | tracks with Coverage_1 = 1 | median >= 0.95 and 10th >= 0.80 | median < 0.50 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 234 | 0.934947 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 225 | yes | no |
| 1 | 234 | 0.983359 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 231 | yes | no |
| 2 | 234 | 0.645070 | 0.978414 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 204 | yes | no |

### Coverage_5 (at least five samples per bin; description)

| seed | min | 10th percentile | 25th | median | 75th | 90th | max |
|---|---|---|---|---|---|---|---|
| 0 | 0.747841 | 0.919958 | 0.991236 | 1.000000 | 1.000000 | 1.000000 | 1.000000 |
| 1 | 0.847826 | 0.979350 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 |
| 2 | 0.271429 | 0.644501 | 0.828773 | 0.968803 | 1.000000 | 1.000000 | 1.000000 |

### Behaviour cloning and DAgger rounds separately, original and twin separately (Coverage_1, data the chosen version was fitted on; description)

Behaviour cloning is the teacher driving with action noise; the DAgger rounds are the network driving, with the teacher's action in place of the network's with probability beta (0.3 in round 1, halved every round). The last two columns count each track without its mirrored twin and the twin alone (the twin is the same road driven as its mirror image, with mirrored observations, so it is a different input to the network).

| seed | behaviour cloning: median / 10th percentile | DAgger rounds up to the chosen one: median / 10th percentile | original track alone: median / 10th | mirrored twin alone: median / 10th |
|---|---|---|---|---|
| 0 | 1.000000 / 0.637451 | 1.000000 / 0.967329 | 1.000000 / 0.904661 | 1.000000 / 0.901357 |
| 1 | 1.000000 / 0.634314 | 1.000000 / 1.000000 | 1.000000 / 0.973364 | 1.000000 / 0.972972 |
| 2 | 1.000000 / 0.645272 | 1.000000 / 0.700541 | 1.000000 / 0.639600 | 1.000000 / 0.637494 |

### The data of the whole run (description)

The version saved as `policy_alone.npz` is dagger5, dagger8 and dagger2 in runs 0, 1 and 2 (appendix, Table G7). A network of round k was fitted on behaviour cloning and the rounds 1 to k only; the data of the whole run (behaviour cloning and all eight rounds) hold more than that network saw. The same quantities for the whole run:

| seed | chosen version | Coverage_1: median / 10th percentile | Coverage_5: median / 10th percentile |
|---|---|---|---|
| 0 | dagger5 | 1.000000 / 1.000000 | 1.000000 / 0.991378 |
| 1 | dagger8 | 1.000000 / 1.000000 | 1.000000 / 0.979350 |
| 2 | dagger2 | 1.000000 / 1.000000 | 1.000000 / 0.993808 |

## Coverage and completion (description; no threshold, not part of the reading)

Completion is that of the chosen version, driving alone, two laps from the start line, queried at every control step (`studies/aux_eval/run/eval_aux_alone.json`; 103, 108 and 75 of 234 in the paper's Table 2). The 234 tracks of each run are ordered by Coverage_5 (ascending, ties by track name) of the data the chosen version was fitted on, and cut into three parts of 78; the same with the Coverage_5 of the whole run is shown next to it. Intervals are Wilson 95 percent.

### Thirds by Coverage_5 of the data the chosen version was fitted on

| seed | lowest third | middle third | highest third | all 234 |
|---|---|---|---|---|
| 0 | 27 / 78 (25.0 to 45.7 %); Coverage_5 0.747841 to 1.000000 | 31 / 78 (29.6 to 50.8 %); Coverage_5 1.000000 to 1.000000 | 45 / 78 (46.6 to 68.0 %); Coverage_5 1.000000 to 1.000000 | 103 / 234 (37.8 to 50.4 %) |
| 1 | 25 / 78 (22.7 to 43.0 %); Coverage_5 0.847826 to 1.000000 | 37 / 78 (36.7 to 58.4 %); Coverage_5 1.000000 to 1.000000 | 46 / 78 (47.9 to 69.2 %); Coverage_5 1.000000 to 1.000000 | 108 / 234 (39.9 to 52.6 %) |
| 2 | 24 / 78 (21.6 to 41.7 %); Coverage_5 0.271429 to 0.898361 | 28 / 78 (26.1 to 47.0 %); Coverage_5 0.898396 to 0.997717 | 23 / 78 (20.5 to 40.4 %); Coverage_5 0.998217 to 1.000000 | 75 / 234 (26.4 to 38.3 %) |

### Thirds by Coverage_5 of the data of the whole run

| seed | lowest third | middle third | highest third | all 234 |
|---|---|---|---|---|
| 0 | 22 / 78 (19.4 to 39.0 %); Coverage_5 0.885922 to 1.000000 | 39 / 78 (39.2 to 60.8 %); Coverage_5 1.000000 to 1.000000 | 42 / 78 (42.9 to 64.5 %); Coverage_5 1.000000 to 1.000000 | 103 / 234 (37.8 to 50.4 %) |
| 1 | 25 / 78 (22.7 to 43.0 %); Coverage_5 0.847826 to 1.000000 | 37 / 78 (36.7 to 58.4 %); Coverage_5 1.000000 to 1.000000 | 46 / 78 (47.9 to 69.2 %); Coverage_5 1.000000 to 1.000000 | 108 / 234 (39.9 to 52.6 %) |
| 2 | 14 / 78 (11.0 to 27.9 %); Coverage_5 0.752914 to 1.000000 | 25 / 78 (22.7 to 43.0 %); Coverage_5 1.000000 to 1.000000 | 36 / 78 (35.5 to 57.1 %); Coverage_5 1.000000 to 1.000000 | 75 / 234 (26.4 to 38.3 %) |

### Spearman correlation of Coverage_5 with the minimum corner radius (`r_min_smooth5_m`, `studies/difficulty/tables/track_level.csv`)

| seed | tracks | rho, data the chosen version was fitted on | rho, data of the whole run |
|---|---|---|---|
| 0 | 234 | +0.275 | +0.300 |
| 1 | 234 | +0.228 | +0.228 |
| 2 | 234 | +0.067 | +0.133 |

Geometry and coverage can be entangled (a tight corner is slow, so it holds more samples per metre, but also makes the network leave the track); the correlation is shown so that the thirds can be read with it.

## Deviations from the plan (`run/deviations.md`)

None recorded.

## Notes added after the run (not part of the reading)

These notes were written after the numbers above were seen. They change no number and no letter.

**The thirds are mostly cut through ties.** The plan orders the tracks by Coverage_5 and breaks ties by track name. Many tracks have Coverage_5 = 1 in the data the chosen version was fitted on: 161 of 234 in run 0, 196 in run 1, 77 in run 2. In runs 0 and 1 the middle and the highest third (and in run 1 part of the lowest) are therefore ordered by name, not by coverage, and the highest third holds only tracks from map data (their names sort after those of the generated tracks): 78 of 78 in both runs, against 126 of 234 overall. Tracks from map data are completed more often than generated tracks: 68, 72 and 54 of 126 against 35, 36 and 21 of 108 in runs 0, 1, 2 (from `run/coverage_tracks.csv`, names beginning `osm_` and `gen_`; appendix H splits the same tracks by origin). In these two runs the higher completion of the highest third can therefore not be read as a relation with coverage, not even as a description. In run 2, where fewer tracks tie, the thirds complete 24, 28 and 23 of 78. Counted without thirds, the tracks with Coverage_5 = 1 were completed 79 of 161, 100 of 196 and 23 of 77 times in runs 0, 1, 2, and the others 24 of 73, 8 of 38 and 52 of 157 times (from `run/coverage_tracks.csv`; a description, with the same entanglement of geometry, length and origin as the thirds).
