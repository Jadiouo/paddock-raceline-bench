# Previous-command retraining: results

Plan: `studies/prev_command/PLAN.md`, committed before any run. The comparison is the stored arm C of `studies/consistent_rate/` with the same seed. Raw rows: `run/evalrounds_*.json`, `run/selection_*.json`, `run/evalfull_*.json` (275 tracks), `run/d4_P2_s*.json`, `run/diag_prev_command.json`; training records in `run/<P3|P2|P1|V>_s<seed>/`. No test track was evaluated. The validation tracks took part in the choice of the chosen version, so their numbers are optimistic.

Evaluation rows of the new runs (including D4): 10776; error rows: 0; none dropped. Runs found: P10, P11, P12, P20, P21, P22, P30, P31, P32.

## Validity checks

**V**: passed

| check | result |
|---|---|
| V_s0 exit.txt | exit 0 |
| V_s0 log rows (copying + round 1) | 2 |
| bc: samples, loss_first, loss_last vs armC_s0 | identical |
| bc: weights vs armC_s0 | identical |
| dagger1: samples, loss_first, loss_last vs armC_s0 | identical |
| dagger1: weights vs armC_s0 | identical |
| config.json (arguments, track lists, shares, plan hashes) vs armC_s0 | identical |
| method_sha256 of methods/G, V_s0 vs armC_s0 | identical |
| mask_log.jsonl: two fits, mode OFF | yes |

**P3**: passed

| run | check | result |
|---|---|---|
| P30 | T: exit 0, 9 log rows, summary.json | yes |
| P30 | T: copying samples equal arm C's | yes |
| P30 | P3: weights of input 7 exactly 0 in 9 saved networks, of input 8 not all 0 | yes |
| P30 | P3: every fit recorded them as 0 (9 fits) | yes |
| P31 | T: exit 0, 9 log rows, summary.json | yes |
| P31 | T: copying samples equal arm C's | yes |
| P31 | P3: weights of input 7 exactly 0 in 9 saved networks, of input 8 not all 0 | yes |
| P31 | P3: every fit recorded them as 0 (9 fits) | yes |
| P32 | T: exit 0, 9 log rows, summary.json | yes |
| P32 | T: copying samples equal arm C's | yes |
| P32 | P3: weights of input 7 exactly 0 in 9 saved networks, of input 8 not all 0 | yes |
| P32 | P3: every fit recorded them as 0 (9 fits) | yes |

**P2**: passed

| run | check | result |
|---|---|---|
| P20 | T: exit 0, 9 log rows, summary.json | yes |
| P20 | T: copying samples equal arm C's | yes |
| P20 | P2: masked share in 9 fits within 0.005 of 0.5 (min 0.4999, max 0.5001) | yes |
| P20 | P2: weights of inputs 7, 8 not all 0 | yes |
| P21 | T: exit 0, 9 log rows, summary.json | yes |
| P21 | T: copying samples equal arm C's | yes |
| P21 | P2: masked share in 9 fits within 0.005 of 0.5 (min 0.4999, max 0.5001) | yes |
| P21 | P2: weights of inputs 7, 8 not all 0 | yes |
| P22 | T: exit 0, 9 log rows, summary.json | yes |
| P22 | T: copying samples equal arm C's | yes |
| P22 | P2: masked share in 9 fits within 0.005 of 0.5 (min 0.4999, max 0.5001) | yes |
| P22 | P2: weights of inputs 7, 8 not all 0 | yes |

**P1**: passed

| run | check | result |
|---|---|---|
| P10 | T: exit 0, 9 log rows, summary.json | yes |
| P10 | T: copying samples equal arm C's | yes |
| P10 | P1: weights of inputs 7, 8 exactly 0 in 9 saved networks | yes |
| P10 | P1: every fit recorded them as 0 (9 fits) | yes |
| P11 | T: exit 0, 9 log rows, summary.json | yes |
| P11 | T: copying samples equal arm C's | yes |
| P11 | P1: weights of inputs 7, 8 exactly 0 in 9 saved networks | yes |
| P11 | P1: every fit recorded them as 0 (9 fits) | yes |
| P12 | T: exit 0, 9 log rows, summary.json | yes |
| P12 | T: copying samples equal arm C's | yes |
| P12 | P1: weights of inputs 7, 8 exactly 0 in 9 saved networks | yes |
| P12 | P1: every fit recorded them as 0 (9 fits) | yes |

**E** (today's evaluation of the stored arm C last-round networks on the 234 lightly trained tracks against the stored rows): passed

| seed | rows | differences | error rows | completed now | completed stored |
|---|---|---|---|---|---|
| 0 | 234 | 0 | 0 | 103 | 103 |
| 1 | 234 | 0 | 0 | 105 | 105 |
| 2 | 234 | 0 | 0 | 103 | 103 |

Teacher's completion used as the ceiling: 223 of 234 lightly trained tracks (`studies/teacher_ceiling/run/eval_teacher.json`, ramp 0 m, command through the interface); the plan fixes 223.

## Primary result: last round (dagger8), completed tracks of the 234 lightly trained tracks

| seed | arm C | teacher | half the gap needs | P3 | P3 minus C | P3 share of gap closed | P2 | P2 minus C | P2 share of gap closed | P1 | P1 minus C | P1 share of gap closed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 103 | 223 | 163 or more | 100 | -3 | -2 % | 95 | -8 | -7 % | 93 | -10 | -8 % |
| 1 | 105 | 223 | 164 or more | 111 | +6 | 5 % | 109 | +4 | 3 % | 81 | -24 | -20 % |
| 2 | 103 | 223 | 163 or more | 102 | -1 | -1 % | 89 | -14 | -12 % | 89 | -14 | -12 % |

- P3 previous steering command removed: seeds with at least half of the gap closed: 0 of 3; seeds at most 12 tracks above arm C: 3 of 3; seeds 12 or more tracks below arm C: 0 of 3. Status: **no gain**.
- P2 previous commands masked at random in training: seeds with at least half of the gap closed: 0 of 3; seeds at most 12 tracks above arm C: 3 of 3; seeds 12 or more tracks below arm C: 1 of 3. Status: **no gain**.
- P1 both previous commands removed: seeds with at least half of the gap closed: 0 of 3; seeds at most 12 tracks above arm C: 3 of 3; seeds 12 or more tracks below arm C: 2 of 3. Status: **no gain**, **DEGRADED**.

## Secondary results

### last round (dagger8): completed tracks by group

| run | version | HEAVY | POOL-UNTAUGHT | VAL | AUX-TRAINED | AUX-HELDOUT |
|---|---|---|---|---|---|---|
| C0 | dagger8 | 5 / 8 (30.6 to 86.3 %) | 0 / 9 (0.0 to 29.9 %) | 1 / 4 (4.6 to 69.9 %) | 103 / 234 (37.8 to 50.4 %) | 5 / 20 (11.2 to 46.9 %) |
| C1 | dagger8 | 4 / 8 (21.5 to 78.5 %) | 0 / 9 (0.0 to 29.9 %) | 1 / 4 (4.6 to 69.9 %) | 105 / 234 (38.6 to 51.3 %) | 5 / 20 (11.2 to 46.9 %) |
| C2 | dagger8 | 6 / 8 (40.9 to 92.9 %) | 0 / 9 (0.0 to 29.9 %) | 1 / 4 (4.6 to 69.9 %) | 103 / 234 (37.8 to 50.4 %) | 4 / 20 (8.1 to 41.6 %) |
| P30 | dagger8 | 5 / 8 (30.6 to 86.3 %) | 0 / 9 (0.0 to 29.9 %) | 1 / 4 (4.6 to 69.9 %) | 100 / 234 (36.6 to 49.1 %) | 4 / 20 (8.1 to 41.6 %) |
| P31 | dagger8 | 4 / 8 (21.5 to 78.5 %) | 0 / 9 (0.0 to 29.9 %) | 1 / 4 (4.6 to 69.9 %) | 111 / 234 (41.1 to 53.8 %) | 6 / 20 (14.5 to 51.9 %) |
| P32 | dagger8 | 5 / 8 (30.6 to 86.3 %) | 0 / 9 (0.0 to 29.9 %) | 1 / 4 (4.6 to 69.9 %) | 102 / 234 (37.4 to 50.0 %) | 7 / 20 (18.1 to 56.7 %) |
| P20 | dagger8 | 5 / 8 (30.6 to 86.3 %) | 0 / 9 (0.0 to 29.9 %) | 1 / 4 (4.6 to 69.9 %) | 95 / 234 (34.5 to 47.0 %) | 4 / 20 (8.1 to 41.6 %) |
| P21 | dagger8 | 6 / 8 (40.9 to 92.9 %) | 0 / 9 (0.0 to 29.9 %) | 1 / 4 (4.6 to 69.9 %) | 109 / 234 (40.3 to 53.0 %) | 5 / 20 (11.2 to 46.9 %) |
| P22 | dagger8 | 6 / 8 (40.9 to 92.9 %) | 1 / 9 (2.0 to 43.5 %) | 0 / 4 (0.0 to 49.0 %) | 89 / 234 (32.1 to 44.4 %) | 5 / 20 (11.2 to 46.9 %) |
| P10 | dagger8 | 6 / 8 (40.9 to 92.9 %) | 0 / 9 (0.0 to 29.9 %) | 1 / 4 (4.6 to 69.9 %) | 93 / 234 (33.7 to 46.1 %) | 3 / 20 (5.2 to 36.0 %) |
| P11 | dagger8 | 5 / 8 (30.6 to 86.3 %) | 0 / 9 (0.0 to 29.9 %) | 2 / 4 (15.0 to 85.0 %) | 81 / 234 (28.8 to 40.9 %) | 7 / 20 (18.1 to 56.7 %) |
| P12 | dagger8 | 4 / 8 (21.5 to 78.5 %) | 0 / 9 (0.0 to 29.9 %) | 1 / 4 (4.6 to 69.9 %) | 89 / 234 (32.1 to 44.4 %) | 2 / 20 (2.8 to 30.1 %) |

### chosen version (rule of the plan, on the four validation tracks): completed tracks by group

| run | version | HEAVY | POOL-UNTAUGHT | VAL | AUX-TRAINED | AUX-HELDOUT |
|---|---|---|---|---|---|---|
| C0 | dagger5 | 5 / 8 (30.6 to 86.3 %) | 0 / 9 (0.0 to 29.9 %) | 1 / 4 (4.6 to 69.9 %) | 103 / 234 (37.8 to 50.4 %) | 7 / 20 (18.1 to 56.7 %) |
| C1 | dagger2 | 5 / 8 (30.6 to 86.3 %) | 1 / 9 (2.0 to 43.5 %) | 2 / 4 (15.0 to 85.0 %) | 80 / 234 (28.4 to 40.5 %) | 5 / 20 (11.2 to 46.9 %) |
| C2 | dagger3 | 4 / 8 (21.5 to 78.5 %) | 1 / 9 (2.0 to 43.5 %) | 2 / 4 (15.0 to 85.0 %) | 90 / 234 (32.5 to 44.8 %) | 4 / 20 (8.1 to 41.6 %) |
| P30 | dagger5 | 4 / 8 (21.5 to 78.5 %) | 0 / 9 (0.0 to 29.9 %) | 1 / 4 (4.6 to 69.9 %) | 82 / 234 (29.2 to 41.4 %) | 6 / 20 (14.5 to 51.9 %) |
| P31 | dagger4 | 5 / 8 (30.6 to 86.3 %) | 0 / 9 (0.0 to 29.9 %) | 1 / 4 (4.6 to 69.9 %) | 99 / 234 (36.2 to 48.7 %) | 4 / 20 (8.1 to 41.6 %) |
| P32 | dagger2 | 4 / 8 (21.5 to 78.5 %) | 0 / 9 (0.0 to 29.9 %) | 1 / 4 (4.6 to 69.9 %) | 75 / 234 (26.4 to 38.3 %) | 4 / 20 (8.1 to 41.6 %) |
| P20 | dagger2 | 3 / 8 (13.7 to 69.4 %) | 0 / 9 (0.0 to 29.9 %) | 1 / 4 (4.6 to 69.9 %) | 55 / 234 (18.5 to 29.3 %) | 2 / 20 (2.8 to 30.1 %) |
| P21 | dagger5 | 6 / 8 (40.9 to 92.9 %) | 0 / 9 (0.0 to 29.9 %) | 2 / 4 (15.0 to 85.0 %) | 90 / 234 (32.5 to 44.8 %) | 3 / 20 (5.2 to 36.0 %) |
| P22 | dagger6 | 5 / 8 (30.6 to 86.3 %) | 0 / 9 (0.0 to 29.9 %) | 2 / 4 (15.0 to 85.0 %) | 86 / 234 (30.8 to 43.1 %) | 5 / 20 (11.2 to 46.9 %) |
| P10 | dagger6 | 5 / 8 (30.6 to 86.3 %) | 0 / 9 (0.0 to 29.9 %) | 1 / 4 (4.6 to 69.9 %) | 75 / 234 (26.4 to 38.3 %) | 3 / 20 (5.2 to 36.0 %) |
| P11 | dagger7 | 4 / 8 (21.5 to 78.5 %) | 0 / 9 (0.0 to 29.9 %) | 2 / 4 (15.0 to 85.0 %) | 79 / 234 (28.0 to 40.0 %) | 6 / 20 (14.5 to 51.9 %) |
| P12 | dagger4 | 5 / 8 (30.6 to 86.3 %) | 0 / 9 (0.0 to 29.9 %) | 1 / 4 (4.6 to 69.9 %) | 63 / 234 (21.6 to 32.9 %) | 2 / 20 (2.8 to 30.1 %) |

### after copying only (bc): completed tracks by group

| run | version | HEAVY | POOL-UNTAUGHT | VAL | AUX-TRAINED | AUX-HELDOUT |
|---|---|---|---|---|---|---|
| C0 | bc | 0 / 8 (0.0 to 32.4 %) | 0 / 9 (0.0 to 29.9 %) | 1 / 4 (4.6 to 69.9 %) | 2 / 234 (0.2 to 3.1 %) | 0 / 20 (0.0 to 16.1 %) |
| C1 | bc | 0 / 8 (0.0 to 32.4 %) | 0 / 9 (0.0 to 29.9 %) | 1 / 4 (4.6 to 69.9 %) | 2 / 234 (0.2 to 3.1 %) | 0 / 20 (0.0 to 16.1 %) |
| C2 | bc | 0 / 8 (0.0 to 32.4 %) | 0 / 9 (0.0 to 29.9 %) | 1 / 4 (4.6 to 69.9 %) | 1 / 234 (0.1 to 2.4 %) | 0 / 20 (0.0 to 16.1 %) |
| P30 | bc | 0 / 8 (0.0 to 32.4 %) | 0 / 9 (0.0 to 29.9 %) | 1 / 4 (4.6 to 69.9 %) | 4 / 234 (0.7 to 4.3 %) | 0 / 20 (0.0 to 16.1 %) |
| P31 | bc | 0 / 8 (0.0 to 32.4 %) | 0 / 9 (0.0 to 29.9 %) | 0 / 4 (0.0 to 49.0 %) | 2 / 234 (0.2 to 3.1 %) | 0 / 20 (0.0 to 16.1 %) |
| P32 | bc | 0 / 8 (0.0 to 32.4 %) | 0 / 9 (0.0 to 29.9 %) | 1 / 4 (4.6 to 69.9 %) | 4 / 234 (0.7 to 4.3 %) | 0 / 20 (0.0 to 16.1 %) |
| P20 | bc | 0 / 8 (0.0 to 32.4 %) | 0 / 9 (0.0 to 29.9 %) | 0 / 4 (0.0 to 49.0 %) | 1 / 234 (0.1 to 2.4 %) | 0 / 20 (0.0 to 16.1 %) |
| P21 | bc | 1 / 8 (2.2 to 47.1 %) | 0 / 9 (0.0 to 29.9 %) | 0 / 4 (0.0 to 49.0 %) | 0 / 234 (0.0 to 1.6 %) | 0 / 20 (0.0 to 16.1 %) |
| P22 | bc | 2 / 8 (7.1 to 59.1 %) | 0 / 9 (0.0 to 29.9 %) | 0 / 4 (0.0 to 49.0 %) | 0 / 234 (0.0 to 1.6 %) | 0 / 20 (0.0 to 16.1 %) |
| P10 | bc | 0 / 8 (0.0 to 32.4 %) | 0 / 9 (0.0 to 29.9 %) | 0 / 4 (0.0 to 49.0 %) | 2 / 234 (0.2 to 3.1 %) | 0 / 20 (0.0 to 16.1 %) |
| P11 | bc | 0 / 8 (0.0 to 32.4 %) | 0 / 9 (0.0 to 29.9 %) | 0 / 4 (0.0 to 49.0 %) | 0 / 234 (0.0 to 1.6 %) | 0 / 20 (0.0 to 16.1 %) |
| P12 | bc | 0 / 8 (0.0 to 32.4 %) | 0 / 9 (0.0 to 29.9 %) | 0 / 4 (0.0 to 49.0 %) | 0 / 234 (0.0 to 1.6 %) | 0 / 20 (0.0 to 16.1 %) |

### Most tracks completed by any of the nine versions (an after-the-fact upper bound, chosen on the result itself)

| run | 9 never-trained real tracks | 4 validation tracks |
|---|---|---|
| C0 | 1 / 9 | 1 / 4 |
| C1 | 1 / 9 | 2 / 4 |
| C2 | 1 / 9 | 2 / 4 |
| P30 | 1 / 9 | 1 / 4 |
| P31 | 0 / 9 | 1 / 4 |
| P32 | 1 / 9 | 1 / 4 |
| P20 | 1 / 9 | 1 / 4 |
| P21 | 1 / 9 | 2 / 4 |
| P22 | 1 / 9 | 2 / 4 |
| P10 | 0 / 9 | 1 / 4 |
| P11 | 0 / 9 | 2 / 4 |
| P12 | 0 / 9 | 1 / 4 |

## Decision triggers (strict goal, validation tracks, never-trained tracks)

Strict goal: all four validation tracks valid and each within 5 % of its benchmark lap (absolute gap), as in `studies/consistent_rate/PLAN.md`. Trigger D(b): a run completes at least 3 of the 9 never-trained real tracks with its chosen or its last-round version. Trigger D(c): at least two seeds of an arm complete at least 5 more than arm C (same seed, last round) of the 33 tracks never trained on (9 unused real, 4 validation, 20 held-back).

| run | version | validation completed | gap of the completed tracks | strict goal | never-trained real |
|---|---|---|---|---|---|
| P30 | chosen (dagger5) | 1 / 4 | ims +7.52 % | not met | 0 / 9 |
| P30 | dagger8 (dagger8) | 1 / 4 | ims +7.26 % | not met | 0 / 9 |
| P31 | chosen (dagger4) | 1 / 4 | ims +4.33 % | not met | 0 / 9 |
| P31 | dagger8 (dagger8) | 1 / 4 | ims +4.21 % | not met | 0 / 9 |
| P32 | chosen (dagger2) | 1 / 4 | ims +3.26 % | not met | 0 / 9 |
| P32 | dagger8 (dagger8) | 1 / 4 | ims +8.59 % | not met | 0 / 9 |
| P20 | chosen (dagger2) | 1 / 4 | ims +4.81 % | not met | 0 / 9 |
| P20 | dagger8 (dagger8) | 1 / 4 | ims +4.90 % | not met | 0 / 9 |
| P21 | chosen (dagger5) | 2 / 4 | ims +9.20 %, norisring +8.60 % | not met | 0 / 9 |
| P21 | dagger8 (dagger8) | 1 / 4 | ims +4.60 % | not met | 0 / 9 |
| P22 | chosen (dagger6) | 2 / 4 | ims +5.13 %, silverstone +6.23 % | not met | 0 / 9 |
| P22 | dagger8 (dagger8) | 0 / 4 | none completed | not met | 1 / 9 |
| P10 | chosen (dagger6) | 1 / 4 | ims +5.49 % | not met | 0 / 9 |
| P10 | dagger8 (dagger8) | 1 / 4 | ims +7.10 % | not met | 0 / 9 |
| P11 | chosen (dagger7) | 2 / 4 | ims +3.61 %, silverstone +5.67 % | not met | 0 / 9 |
| P11 | dagger8 (dagger8) | 2 / 4 | ims +3.71 %, silverstone +5.87 % | not met | 0 / 9 |
| P12 | chosen (dagger4) | 1 / 4 | ims +4.91 % | not met | 0 / 9 |
| P12 | dagger8 (dagger8) | 1 / 4 | ims +5.28 % | not met | 0 / 9 |

Last round, completed of the 33 tracks never trained on, arm C -> arm:

| arm | seed 0 | seed 1 | seed 2 | trigger D(c) |
|---|---|---|---|---|
| P3 | 6 -> 5 (-1) | 6 -> 7 (+1) | 5 -> 8 (+3) | no |
| P2 | 6 -> 5 (-1) | 6 -> 6 (+0) | 5 -> 6 (+1) | no |
| P1 | 6 -> 4 (-2) | 6 -> 9 (+3) | 5 -> 3 (-2) | no |

## Reading (rule of PLAN.md, applied literally)

Outcome letter: **N**

Outcome N. For every arm that is not degraded, the paper may say: it did not raise the completed lightly trained tracks by more than 12 in at least two seeds, and no seed of any arm closed half of the gap; no support was found, in this setting, for the previous commands as one of the reasons for failures on trained tracks. Degraded arms are reported with their numbers and are not evidence. The paper may not say that copycat behaviour is absent or ruled out, and a result of P2 says nothing about what the network does when driving (limit 2).

**Flag DEGRADED: P1 is at least 12 tracks below arm C in at least two seeds. It is not evidence for or against the explanation, and the paper reports it as a worse result. P1 and P3 also take away the car's own steering state (and, for P1, force state).**

In every outcome the paper may report the completed tracks of every arm next to arm C. It may not say anything about the test tracks (not evaluated), may not say that the goal is reached (the strict goal is read separately), and may not generalise beyond three seeds, the V-w8 recipe and these tracks.

## D4: the last-round network of P2 driving without its previous-command inputs (descriptive; no threshold; enters no reading)

| run | driving | HEAVY | POOL-UNTAUGHT | VAL | AUX-TRAINED | AUX-HELDOUT |
|---|---|---|---|---|---|---|
| P2 seed 0 | as trained (inputs given) | 5 / 8 | 0 / 9 | 1 / 4 | 95 / 234 | 4 / 20 |
| P2 seed 0 | inputs 7 and 8 set to 0 when driving | 4 / 8 | 0 / 9 | 1 / 4 | 89 / 234 | 4 / 20 |
| P2 seed 0 | input 7 set to 0 when driving | 5 / 8 | 0 / 9 | 1 / 4 | 100 / 234 | 4 / 20 |
| P2 seed 1 | as trained (inputs given) | 6 / 8 | 0 / 9 | 1 / 4 | 109 / 234 | 5 / 20 |
| P2 seed 1 | inputs 7 and 8 set to 0 when driving | 6 / 8 | 0 / 9 | 1 / 4 | 96 / 234 | 6 / 20 |
| P2 seed 1 | input 7 set to 0 when driving | 6 / 8 | 0 / 9 | 1 / 4 | 107 / 234 | 5 / 20 |
| P2 seed 2 | as trained (inputs given) | 6 / 8 | 1 / 9 | 0 / 4 | 89 / 234 | 5 / 20 |
| P2 seed 2 | inputs 7 and 8 set to 0 when driving | 4 / 8 | 1 / 9 | 0 / 4 | 85 / 234 | 5 / 20 |
| P2 seed 2 | input 7 set to 0 when driving | 6 / 8 | 1 / 9 | 0 / 4 | 95 / 234 | 7 / 20 |

## Descriptive diagnostics D1 to D3 (no thresholds; they enter no reading)

Fixed states: 11808 teacher-driven states of the 8 heavily trained tracks. D1: root mean square change of the network output (steering / throttle-brake, action units) when a group of inputs takes the values of other states (mean over 5 permutations; for each group, mean over the seeds present, with the smallest and largest seed in brackets).

**D1, version dagger8**

| arm | networks | previous steering command (1 inputs) | previous throttle/brake command (1 inputs) | curvature preview (13 inputs) | motion (4 inputs) | position (3 inputs) | gearbox (8 inputs) | other (3 inputs) |
|---|---|---|---|---|---|---|---|---|
| A | 3 | 0.0961 (0.0951 to 0.0977) / 0.0211 (0.0192 to 0.0234) | 0.0534 (0.0521 to 0.0541) / 0.3455 (0.3431 to 0.3499) | 0.3038 (0.3010 to 0.3063) / 0.3655 (0.3604 to 0.3743) | 0.1959 (0.1885 to 0.2002) / 0.1417 (0.1361 to 0.1511) | 0.1364 (0.1293 to 0.1446) / 0.0482 (0.0469 to 0.0494) | 0.1059 (0.0999 to 0.1108) / 0.1719 (0.1716 to 0.1724) | 0.0689 (0.0669 to 0.0724) / 0.0692 (0.0668 to 0.0718) |
| C | 3 | 0.0905 (0.0869 to 0.0927) / 0.0275 (0.0272 to 0.0278) | 0.0479 (0.0469 to 0.0496) / 0.2562 (0.2489 to 0.2648) | 0.3240 (0.3132 to 0.3369) / 0.4250 (0.4150 to 0.4330) | 0.2066 (0.1945 to 0.2225) / 0.1974 (0.1915 to 0.2094) | 0.1412 (0.1358 to 0.1481) / 0.0687 (0.0680 to 0.0700) | 0.0897 (0.0826 to 0.0998) / 0.2214 (0.2137 to 0.2328) | 0.0736 (0.0689 to 0.0797) / 0.1040 (0.0989 to 0.1091) |
| P3 | 3 | 0.0000 (0.0000 to 0.0000) / 0.0000 (0.0000 to 0.0000) | 0.0510 (0.0496 to 0.0530) / 0.2480 (0.2455 to 0.2520) | 0.3465 (0.3430 to 0.3530) / 0.4291 (0.4238 to 0.4376) | 0.2203 (0.2122 to 0.2269) / 0.2082 (0.2050 to 0.2112) | 0.1596 (0.1586 to 0.1602) / 0.0694 (0.0664 to 0.0714) | 0.0871 (0.0843 to 0.0895) / 0.2176 (0.2140 to 0.2195) | 0.0805 (0.0802 to 0.0809) / 0.1063 (0.1024 to 0.1096) |
| P2 | 3 | 0.0513 (0.0490 to 0.0537) / 0.0194 (0.0191 to 0.0200) | 0.0265 (0.0254 to 0.0274) / 0.1823 (0.1658 to 0.1965) | 0.3373 (0.3226 to 0.3548) / 0.4767 (0.4716 to 0.4838) | 0.2223 (0.2208 to 0.2245) / 0.2142 (0.2064 to 0.2289) | 0.1662 (0.1630 to 0.1694) / 0.0830 (0.0825 to 0.0839) | 0.0954 (0.0901 to 0.0993) / 0.2369 (0.2350 to 0.2396) | 0.0764 (0.0724 to 0.0831) / 0.1139 (0.1086 to 0.1180) |
| P1 | 3 | 0.0000 (0.0000 to 0.0000) / 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) / 0.0000 (0.0000 to 0.0000) | 0.3319 (0.3284 to 0.3372) / 0.5960 (0.5868 to 0.6071) | 0.2171 (0.2135 to 0.2233) / 0.2723 (0.2619 to 0.2789) | 0.1514 (0.1468 to 0.1555) / 0.1057 (0.1050 to 0.1063) | 0.0792 (0.0776 to 0.0805) / 0.2925 (0.2899 to 0.2944) | 0.0706 (0.0684 to 0.0746) / 0.1363 (0.1344 to 0.1392) |

**D1, version bc**

| arm | networks | previous steering command (1 inputs) | previous throttle/brake command (1 inputs) | curvature preview (13 inputs) | motion (4 inputs) | position (3 inputs) | gearbox (8 inputs) | other (3 inputs) |
|---|---|---|---|---|---|---|---|---|
| A | 3 | 0.1105 (0.1072 to 0.1156) / 0.0197 (0.0185 to 0.0207) | 0.0427 (0.0417 to 0.0434) / 0.4267 (0.4252 to 0.4281) | 0.1929 (0.1905 to 0.1962) / 0.2120 (0.2061 to 0.2160) | 0.1119 (0.1108 to 0.1129) / 0.0791 (0.0705 to 0.0858) | 0.0312 (0.0299 to 0.0321) / 0.0182 (0.0176 to 0.0190) | 0.0231 (0.0227 to 0.0240) / 0.0971 (0.0883 to 0.1079) | 0.0169 (0.0167 to 0.0173) / 0.0347 (0.0332 to 0.0365) |
| C | 3 | 0.1105 (0.1072 to 0.1156) / 0.0197 (0.0185 to 0.0207) | 0.0427 (0.0417 to 0.0434) / 0.4267 (0.4252 to 0.4281) | 0.1929 (0.1905 to 0.1962) / 0.2120 (0.2061 to 0.2160) | 0.1119 (0.1108 to 0.1129) / 0.0791 (0.0705 to 0.0858) | 0.0312 (0.0299 to 0.0321) / 0.0182 (0.0176 to 0.0190) | 0.0231 (0.0227 to 0.0240) / 0.0971 (0.0883 to 0.1079) | 0.0169 (0.0167 to 0.0173) / 0.0347 (0.0332 to 0.0365) |
| P3 | 3 | 0.0000 (0.0000 to 0.0000) / 0.0000 (0.0000 to 0.0000) | 0.0468 (0.0458 to 0.0483) / 0.4293 (0.4285 to 0.4299) | 0.2217 (0.2152 to 0.2336) / 0.2058 (0.1990 to 0.2113) | 0.1285 (0.1257 to 0.1326) / 0.0830 (0.0811 to 0.0857) | 0.0390 (0.0380 to 0.0406) / 0.0184 (0.0182 to 0.0185) | 0.0247 (0.0237 to 0.0253) / 0.0942 (0.0868 to 0.0987) | 0.0199 (0.0185 to 0.0219) / 0.0341 (0.0338 to 0.0347) |
| P2 | 3 | 0.0646 (0.0618 to 0.0669) / 0.0428 (0.0414 to 0.0438) | 0.0315 (0.0300 to 0.0340) / 0.3462 (0.3392 to 0.3510) | 0.2007 (0.1958 to 0.2102) / 0.3788 (0.3616 to 0.3889) | 0.1086 (0.1057 to 0.1133) / 0.1429 (0.1399 to 0.1475) | 0.0351 (0.0339 to 0.0372) / 0.0393 (0.0383 to 0.0403) | 0.0258 (0.0250 to 0.0264) / 0.1402 (0.1358 to 0.1487) | 0.0168 (0.0159 to 0.0173) / 0.0608 (0.0593 to 0.0620) |
| P1 | 3 | 0.0000 (0.0000 to 0.0000) / 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) / 0.0000 (0.0000 to 0.0000) | 0.2151 (0.2073 to 0.2275) / 0.5932 (0.5835 to 0.6061) | 0.1260 (0.1215 to 0.1300) / 0.2565 (0.2460 to 0.2638) | 0.0399 (0.0390 to 0.0408) / 0.0841 (0.0815 to 0.0878) | 0.0324 (0.0307 to 0.0347) / 0.2882 (0.2865 to 0.2894) | 0.0206 (0.0194 to 0.0217) / 0.1175 (0.1124 to 0.1207) |

**D2, fit to the labels** (RMSE steering / throttle-brake; "copy the previous command": 0.0187 / 0.0582)

| run | version | network vs label |
|---|---|---|
| A0 | bc | 0.0183 / 0.0390 |
| A0 | dagger8 | 0.0239 / 0.0361 |
| A0 | chosen (dagger2) | 0.0188 / 0.0387 |
| A1 | bc | 0.0183 / 0.0399 |
| A1 | dagger8 | 0.0231 / 0.0361 |
| A1 | chosen (dagger1) | 0.0180 / 0.0390 |
| A2 | bc | 0.0187 / 0.0396 |
| A2 | dagger8 | 0.0242 / 0.0370 |
| A2 | chosen (dagger1) | 0.0178 / 0.0392 |
| C0 | bc | 0.0183 / 0.0390 |
| C0 | dagger8 | 0.0276 / 0.0445 |
| C0 | chosen (dagger5) | 0.0260 / 0.0472 |
| C1 | bc | 0.0183 / 0.0399 |
| C1 | dagger8 | 0.0272 / 0.0450 |
| C1 | chosen (dagger2) | 0.0211 / 0.0504 |
| C2 | bc | 0.0187 / 0.0396 |
| C2 | dagger8 | 0.0280 / 0.0445 |
| C2 | chosen (dagger3) | 0.0235 / 0.0512 |
| P30 | bc | 0.0333 / 0.0391 |
| P30 | dagger8 | 0.0362 / 0.0456 |
| P30 | chosen (dagger5) | 0.0358 / 0.0490 |
| P31 | bc | 0.0340 / 0.0391 |
| P31 | dagger8 | 0.0362 / 0.0445 |
| P31 | chosen (dagger4) | 0.0357 / 0.0486 |
| P32 | bc | 0.0321 / 0.0399 |
| P32 | dagger8 | 0.0348 / 0.0458 |
| P32 | chosen (dagger2) | 0.0339 / 0.0513 |
| P20 | bc | 0.0216 / 0.0518 |
| P20 | dagger8 | 0.0297 / 0.0481 |
| P20 | chosen (dagger2) | 0.0247 / 0.0536 |
| P21 | bc | 0.0216 / 0.0510 |
| P21 | dagger8 | 0.0287 / 0.0467 |
| P21 | chosen (dagger5) | 0.0288 / 0.0504 |
| P22 | bc | 0.0227 / 0.0522 |
| P22 | dagger8 | 0.0296 / 0.0485 |
| P22 | chosen (dagger6) | 0.0287 / 0.0499 |
| P10 | bc | 0.0349 / 0.0799 |
| P10 | dagger8 | 0.0364 / 0.0554 |
| P10 | chosen (dagger6) | 0.0356 / 0.0596 |
| P11 | bc | 0.0354 / 0.0805 |
| P11 | dagger8 | 0.0357 / 0.0543 |
| P11 | chosen (dagger7) | 0.0360 / 0.0560 |
| P12 | bc | 0.0347 / 0.0819 |
| P12 | dagger8 | 0.0357 / 0.0562 |
| P12 | chosen (dagger4) | 0.0358 / 0.0668 |

**D3, can the previous commands be read off the other 31 inputs?** Test tracks: sepang, zandvoort (52159 samples; training 125757). Targets in obs units: delta_prev / delta_max, Fx_prev / 20000.

|  | steering | throttle/brake |
|---|---|---|
| standard deviation of the target | 0.1489 | 0.3679 |
| RMSE of predicting the training mean | 0.1489 | 0.3680 |
| linear fit: RMSE, R^2 | 0.0481, 0.896 | 0.2550, 0.520 |
| 256 x 256 network (40 epochs): RMSE, R^2 | 0.0387, 0.933 | 0.1752, 0.773 |

## Deviations from the plan

None recorded.
