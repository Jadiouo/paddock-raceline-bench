# Consistent-rate retraining: results

Plan: `studies/consistent_rate/PLAN.md`, committed before any training run. Raw rows: `run/evalrounds_*.json` (per round), `run/selection_*.json`, `run/evalfull_*.json` (275 tracks), training records in `run/arm<A|B>_s<seed>/`. No test track was evaluated. The validation tracks took part in the version choice, so their numbers are optimistic; the 9 never-trained real tracks did not.

Evaluation rows in all files: 9693; error rows: 0; none dropped. Seeds found: A0, A1, A2, B0, B1, B2, C0, C1, C2.

## Tracks completed (full evaluation, network alone, the query mode of the arm)

Versions: bc = behaviour cloning only; dagger8 = last round; chosen = the version picked by the rule of the plan on the validation tracks. Intervals are Wilson 95 %. Original = the saved version of the original run, evaluated in the same two ways in `studies/hold_check` (every control step = hold 1; every 5 control steps = hold 5).

| run | version | HEAVY | POOL-UNTAUGHT | VAL | AUX-TRAINED | AUX-HELDOUT |
|---|---|---|---|---|---|---|
| original run 0 | saved version, hold 1 | 6 / 8 (40.9 to 92.9 %) | 0 / 9 (0.0 to 29.9 %) | 2 / 4 (15.0 to 85.0 %) | 103 / 234 (37.8 to 50.4 %) | 4 / 20 (8.1 to 41.6 %) |
| original run 0 | saved version, hold 5 | 5 / 8 (30.6 to 86.3 %) | 0 / 9 (0.0 to 29.9 %) | 0 / 4 (0.0 to 49.0 %) | 48 / 234 (15.8 to 26.1 %) | 2 / 20 (2.8 to 30.1 %) |
| original run 1 | saved version, hold 1 | 6 / 8 (40.9 to 92.9 %) | 0 / 9 (0.0 to 29.9 %) | 2 / 4 (15.0 to 85.0 %) | 108 / 234 (39.9 to 52.6 %) | 4 / 20 (8.1 to 41.6 %) |
| original run 1 | saved version, hold 5 | 8 / 8 (67.6 to 100.0 %) | 0 / 9 (0.0 to 29.9 %) | 1 / 4 (4.6 to 69.9 %) | 29 / 234 (8.8 to 17.2 %) | 1 / 20 (0.9 to 23.6 %) |
| original run 2 | saved version, hold 1 | 6 / 8 (40.9 to 92.9 %) | 0 / 9 (0.0 to 29.9 %) | 2 / 4 (15.0 to 85.0 %) | 75 / 234 (26.4 to 38.3 %) | 4 / 20 (8.1 to 41.6 %) |
| original run 2 | saved version, hold 5 | 6 / 8 (40.9 to 92.9 %) | 0 / 9 (0.0 to 29.9 %) | 1 / 4 (4.6 to 69.9 %) | 40 / 234 (12.8 to 22.4 %) | 1 / 20 (0.9 to 23.6 %) |
| A0 | bc (bc), hold 5 | 1 / 8 (2.2 to 47.1 %) | 0 / 9 (0.0 to 29.9 %) | 1 / 4 (4.6 to 69.9 %) | 9 / 234 (2.0 to 7.1 %) | 0 / 20 (0.0 to 16.1 %) |
| A0 | dagger8 (dagger8), hold 5 | 7 / 8 (52.9 to 97.8 %) | 0 / 9 (0.0 to 29.9 %) | 1 / 4 (4.6 to 69.9 %) | 39 / 234 (12.4 to 22.0 %) | 2 / 20 (2.8 to 30.1 %) |
| A0 | chosen (dagger2), hold 5 | 4 / 8 (21.5 to 78.5 %) | 0 / 9 (0.0 to 29.9 %) | 2 / 4 (15.0 to 85.0 %) | 48 / 234 (15.8 to 26.1 %) | 2 / 20 (2.8 to 30.1 %) |
| A1 | bc (bc), hold 5 | 1 / 8 (2.2 to 47.1 %) | 0 / 9 (0.0 to 29.9 %) | 0 / 4 (0.0 to 49.0 %) | 16 / 234 (4.3 to 10.8 %) | 1 / 20 (0.9 to 23.6 %) |
| A1 | dagger8 (dagger8), hold 5 | 8 / 8 (67.6 to 100.0 %) | 0 / 9 (0.0 to 29.9 %) | 1 / 4 (4.6 to 69.9 %) | 29 / 234 (8.8 to 17.2 %) | 1 / 20 (0.9 to 23.6 %) |
| A1 | chosen (dagger1), hold 5 | 5 / 8 (30.6 to 86.3 %) | 0 / 9 (0.0 to 29.9 %) | 1 / 4 (4.6 to 69.9 %) | 34 / 234 (10.6 to 19.6 %) | 0 / 20 (0.0 to 16.1 %) |
| A2 | bc (bc), hold 5 | 1 / 8 (2.2 to 47.1 %) | 0 / 9 (0.0 to 29.9 %) | 0 / 4 (0.0 to 49.0 %) | 12 / 234 (3.0 to 8.7 %) | 1 / 20 (0.9 to 23.6 %) |
| A2 | dagger8 (dagger8), hold 5 | 7 / 8 (52.9 to 97.8 %) | 0 / 9 (0.0 to 29.9 %) | 0 / 4 (0.0 to 49.0 %) | 40 / 234 (12.8 to 22.4 %) | 1 / 20 (0.9 to 23.6 %) |
| A2 | chosen (dagger1), hold 5 | 6 / 8 (40.9 to 92.9 %) | 0 / 9 (0.0 to 29.9 %) | 1 / 4 (4.6 to 69.9 %) | 30 / 234 (9.1 to 17.7 %) | 2 / 20 (2.8 to 30.1 %) |
| B0 | bc (bc), hold 1 | 0 / 8 (0.0 to 32.4 %) | 0 / 9 (0.0 to 29.9 %) | 0 / 4 (0.0 to 49.0 %) | 0 / 234 (0.0 to 1.6 %) | 0 / 20 (0.0 to 16.1 %) |
| B0 | dagger8 (dagger8), hold 1 | 0 / 8 (0.0 to 32.4 %) | 0 / 9 (0.0 to 29.9 %) | 0 / 4 (0.0 to 49.0 %) | 0 / 234 (0.0 to 1.6 %) | 0 / 20 (0.0 to 16.1 %) |
| B0 | chosen (dagger1), hold 1 | 0 / 8 (0.0 to 32.4 %) | 0 / 9 (0.0 to 29.9 %) | 0 / 4 (0.0 to 49.0 %) | 0 / 234 (0.0 to 1.6 %) | 0 / 20 (0.0 to 16.1 %) |
| B1 | bc (bc), hold 1 | 0 / 8 (0.0 to 32.4 %) | 0 / 9 (0.0 to 29.9 %) | 0 / 4 (0.0 to 49.0 %) | 0 / 234 (0.0 to 1.6 %) | 0 / 20 (0.0 to 16.1 %) |
| B1 | dagger8 (dagger8), hold 1 | 3 / 8 (13.7 to 69.4 %) | 0 / 9 (0.0 to 29.9 %) | 0 / 4 (0.0 to 49.0 %) | 0 / 234 (0.0 to 1.6 %) | 0 / 20 (0.0 to 16.1 %) |
| B1 | chosen (dagger1), hold 1 | 0 / 8 (0.0 to 32.4 %) | 0 / 9 (0.0 to 29.9 %) | 1 / 4 (4.6 to 69.9 %) | 0 / 234 (0.0 to 1.6 %) | 0 / 20 (0.0 to 16.1 %) |
| B2 | bc (bc), hold 1 | 0 / 8 (0.0 to 32.4 %) | 0 / 9 (0.0 to 29.9 %) | 0 / 4 (0.0 to 49.0 %) | 0 / 234 (0.0 to 1.6 %) | 0 / 20 (0.0 to 16.1 %) |
| B2 | dagger8 (dagger8), hold 1 | 1 / 8 (2.2 to 47.1 %) | 0 / 9 (0.0 to 29.9 %) | 0 / 4 (0.0 to 49.0 %) | 1 / 234 (0.1 to 2.4 %) | 0 / 20 (0.0 to 16.1 %) |
| B2 | chosen (dagger2), hold 1 | 0 / 8 (0.0 to 32.4 %) | 0 / 9 (0.0 to 29.9 %) | 1 / 4 (4.6 to 69.9 %) | 0 / 234 (0.0 to 1.6 %) | 0 / 20 (0.0 to 16.1 %) |
| C0 | bc (bc), hold 1 | 0 / 8 (0.0 to 32.4 %) | 0 / 9 (0.0 to 29.9 %) | 1 / 4 (4.6 to 69.9 %) | 2 / 234 (0.2 to 3.1 %) | 0 / 20 (0.0 to 16.1 %) |
| C0 | dagger8 (dagger8), hold 1 | 5 / 8 (30.6 to 86.3 %) | 0 / 9 (0.0 to 29.9 %) | 1 / 4 (4.6 to 69.9 %) | 103 / 234 (37.8 to 50.4 %) | 5 / 20 (11.2 to 46.9 %) |
| C0 | chosen (dagger5), hold 1 | 5 / 8 (30.6 to 86.3 %) | 0 / 9 (0.0 to 29.9 %) | 1 / 4 (4.6 to 69.9 %) | 103 / 234 (37.8 to 50.4 %) | 7 / 20 (18.1 to 56.7 %) |
| C1 | bc (bc), hold 1 | 0 / 8 (0.0 to 32.4 %) | 0 / 9 (0.0 to 29.9 %) | 1 / 4 (4.6 to 69.9 %) | 2 / 234 (0.2 to 3.1 %) | 0 / 20 (0.0 to 16.1 %) |
| C1 | dagger8 (dagger8), hold 1 | 4 / 8 (21.5 to 78.5 %) | 0 / 9 (0.0 to 29.9 %) | 1 / 4 (4.6 to 69.9 %) | 105 / 234 (38.6 to 51.3 %) | 5 / 20 (11.2 to 46.9 %) |
| C1 | chosen (dagger2), hold 1 | 5 / 8 (30.6 to 86.3 %) | 1 / 9 (2.0 to 43.5 %) | 2 / 4 (15.0 to 85.0 %) | 80 / 234 (28.4 to 40.5 %) | 5 / 20 (11.2 to 46.9 %) |
| C2 | bc (bc), hold 1 | 0 / 8 (0.0 to 32.4 %) | 0 / 9 (0.0 to 29.9 %) | 1 / 4 (4.6 to 69.9 %) | 1 / 234 (0.1 to 2.4 %) | 0 / 20 (0.0 to 16.1 %) |
| C2 | dagger8 (dagger8), hold 1 | 6 / 8 (40.9 to 92.9 %) | 0 / 9 (0.0 to 29.9 %) | 1 / 4 (4.6 to 69.9 %) | 103 / 234 (37.8 to 50.4 %) | 4 / 20 (8.1 to 41.6 %) |
| C2 | chosen (dagger3), hold 1 | 4 / 8 (21.5 to 78.5 %) | 1 / 9 (2.0 to 43.5 %) | 2 / 4 (15.0 to 85.0 %) | 90 / 234 (32.5 to 44.8 %) | 4 / 20 (8.1 to 41.6 %) |

## Validation tracks: gap to the benchmark lap (chosen version)

Benchmarks (seconds), source `data_aux/val_B/<track>.json`: ims 54.838 (benchmark lap2); norisring 54.641 (benchmark lap2); silverstone 127.221 (benchmark lap2); moscowraceway 110.334 (optimiser-predicted lap (no valid benchmark run recorded); a prediction, not a driven lap).
Gap = lap2 / benchmark - 1, in percent. An invalid evaluation has no lap time.

| run | version | track | benchmark s | lap2, gap |
|---|---|---|---|---|
| A0 | dagger2 | ims | 54.838 | 60.655 s, +10.61 % |
| A0 | dagger2 | norisring | 54.641 | 57.492 s, +5.22 % |
| A0 | dagger2 | silverstone | 127.221 | invalid (vx_below_5) |
| A0 | dagger2 | moscowraceway | 110.334 | invalid (vx_below_5) |
| A1 | dagger1 | ims | 54.838 | 58.333 s, +6.37 % |
| A1 | dagger1 | norisring | 54.641 | invalid (vx_below_5) |
| A1 | dagger1 | silverstone | 127.221 | invalid (off_track) |
| A1 | dagger1 | moscowraceway | 110.334 | invalid (vx_below_5) |
| A2 | dagger1 | ims | 54.838 | invalid (off_track) |
| A2 | dagger1 | norisring | 54.641 | 57.763 s, +5.71 % |
| A2 | dagger1 | silverstone | 127.221 | invalid (off_track) |
| A2 | dagger1 | moscowraceway | 110.334 | invalid (off_track) |
| B0 | dagger1 | ims | 54.838 | invalid (vx_below_5) |
| B0 | dagger1 | norisring | 54.641 | invalid (vx_below_5) |
| B0 | dagger1 | silverstone | 127.221 | invalid (vx_below_5) |
| B0 | dagger1 | moscowraceway | 110.334 | invalid (vx_below_5) |
| B1 | dagger1 | ims | 54.838 | 57.150 s, +4.22 % |
| B1 | dagger1 | norisring | 54.641 | invalid (vx_below_5) |
| B1 | dagger1 | silverstone | 127.221 | invalid (vx_below_5) |
| B1 | dagger1 | moscowraceway | 110.334 | invalid (vx_below_5) |
| B2 | dagger2 | ims | 54.838 | 60.326 s, +10.01 % |
| B2 | dagger2 | norisring | 54.641 | invalid (vx_below_5) |
| B2 | dagger2 | silverstone | 127.221 | invalid (vx_below_5) |
| B2 | dagger2 | moscowraceway | 110.334 | invalid (vx_below_5) |
| C0 | dagger5 | ims | 54.838 | 58.341 s, +6.39 % |
| C0 | dagger5 | norisring | 54.641 | invalid (vx_below_5) |
| C0 | dagger5 | silverstone | 127.221 | invalid (vx_below_5) |
| C0 | dagger5 | moscowraceway | 110.334 | invalid (off_track) |
| C1 | dagger2 | ims | 54.838 | 60.412 s, +10.16 % |
| C1 | dagger2 | norisring | 54.641 | 57.689 s, +5.58 % |
| C1 | dagger2 | silverstone | 127.221 | invalid (off_track) |
| C1 | dagger2 | moscowraceway | 110.334 | invalid (off_track) |
| C2 | dagger3 | ims | 54.838 | 57.870 s, +5.53 % |
| C2 | dagger3 | norisring | 54.641 | invalid (off_track) |
| C2 | dagger3 | silverstone | 127.221 | 135.280 s, +6.33 % |
| C2 | dagger3 | moscowraceway | 110.334 | invalid (off_track) |

## Per round (network alone)

Completed tracks of the validation group (4), the never-trained real tracks (9) and the heavily trained real tracks (8) for each of the nine versions, at the query mode of the arm; arm A also at hold 1. Score = 100 x validation completed + 10 x mean validation fitness; the chosen version is marked with *.

### A0: arm A (training unchanged; choice and evaluation at hold 5), hold 5

| version | score | VAL | POOL-UNTAUGHT | HEAVY | hold 1 VAL / POOL / HEAVY |
|---|---|---|---|---|---|
| bc | 107.40 | 1 / 4 | 0 / 9 | 1 / 8 | 1 / 0 / 0 |
| dagger1 | 109.22 | 1 / 4 | 0 / 9 | 5 / 8 | 1 / 0 / 2 |
| dagger2 * | 212.92 | 2 / 4 | 0 / 9 | 4 / 8 | 2 / 0 / 4 |
| dagger3 | 107.19 | 1 / 4 | 0 / 9 | 6 / 8 | 1 / 0 / 3 |
| dagger4 | 107.67 | 1 / 4 | 0 / 9 | 5 / 8 | 1 / 1 / 5 |
| dagger5 | 2.84 | 0 / 4 | 0 / 9 | 5 / 8 | 2 / 0 / 6 |
| dagger6 | 2.95 | 0 / 4 | 0 / 9 | 5 / 8 | 2 / 0 / 6 |
| dagger7 | 107.32 | 1 / 4 | 0 / 9 | 6 / 8 | 1 / 0 / 6 |
| dagger8 | 107.29 | 1 / 4 | 0 / 9 | 7 / 8 | 2 / 0 / 6 |

Most validation tracks completed by any of the nine versions (an upper bound, chosen after the fact): 2 of 4.

### A1: arm A (training unchanged; choice and evaluation at hold 5), hold 5

| version | score | VAL | POOL-UNTAUGHT | HEAVY | hold 1 VAL / POOL / HEAVY |
|---|---|---|---|---|---|
| bc | 1.77 | 0 / 4 | 0 / 9 | 1 / 8 | 1 / 0 / 0 |
| dagger1 * | 108.79 | 1 / 4 | 0 / 9 | 5 / 8 | 1 / 0 / 1 |
| dagger2 | 106.54 | 1 / 4 | 1 / 9 | 5 / 8 | 1 / 0 / 4 |
| dagger3 | 106.97 | 1 / 4 | 0 / 9 | 7 / 8 | 0 / 0 / 4 |
| dagger4 | 106.32 | 1 / 4 | 0 / 9 | 6 / 8 | 1 / 0 / 5 |
| dagger5 | 1.57 | 0 / 4 | 0 / 9 | 5 / 8 | 0 / 0 / 4 |
| dagger6 | 1.71 | 0 / 4 | 0 / 9 | 4 / 8 | 2 / 0 / 5 |
| dagger7 | 1.57 | 0 / 4 | 0 / 9 | 5 / 8 | 2 / 0 / 5 |
| dagger8 | 106.50 | 1 / 4 | 0 / 9 | 8 / 8 | 2 / 0 / 6 |

Most validation tracks completed by any of the nine versions (an upper bound, chosen after the fact): 1 of 4.

### A2: arm A (training unchanged; choice and evaluation at hold 5), hold 5

| version | score | VAL | POOL-UNTAUGHT | HEAVY | hold 1 VAL / POOL / HEAVY |
|---|---|---|---|---|---|
| bc | 2.40 | 0 / 4 | 0 / 9 | 1 / 8 | 1 / 0 / 0 |
| dagger1 * | 108.37 | 1 / 4 | 0 / 9 | 6 / 8 | 1 / 0 / 2 |
| dagger2 | 106.82 | 1 / 4 | 0 / 9 | 6 / 8 | 2 / 0 / 6 |
| dagger3 | 106.57 | 1 / 4 | 0 / 9 | 5 / 8 | 1 / 1 / 4 |
| dagger4 | 107.35 | 1 / 4 | 0 / 9 | 7 / 8 | 1 / 1 / 6 |
| dagger5 | 2.98 | 0 / 4 | 0 / 9 | 5 / 8 | 1 / 0 / 4 |
| dagger6 | 1.70 | 0 / 4 | 0 / 9 | 5 / 8 | 0 / 0 / 5 |
| dagger7 | 1.34 | 0 / 4 | 0 / 9 | 8 / 8 | 1 / 0 / 6 |
| dagger8 | 1.35 | 0 / 4 | 0 / 9 | 7 / 8 | 2 / 0 / 5 |

Most validation tracks completed by any of the nine versions (an upper bound, chosen after the fact): 1 of 4.

### B0: arm B (network queried at every control step in training, label at the current step; choice and evaluation at hold 1), hold 1

| version | score | VAL | POOL-UNTAUGHT | HEAVY |
|---|---|---|---|---|
| bc | 0.83 | 0 / 4 | 0 / 9 | 0 / 8 |
| dagger1 * | 2.87 | 0 / 4 | 0 / 9 | 0 / 8 |
| dagger2 | 1.24 | 0 / 4 | 0 / 9 | 0 / 8 |
| dagger3 | 1.17 | 0 / 4 | 0 / 9 | 0 / 8 |
| dagger4 | 1.32 | 0 / 4 | 0 / 9 | 1 / 8 |
| dagger5 | 1.73 | 0 / 4 | 0 / 9 | 0 / 8 |
| dagger6 | 1.00 | 0 / 4 | 0 / 9 | 0 / 8 |
| dagger7 | 1.01 | 0 / 4 | 0 / 9 | 0 / 8 |
| dagger8 | 0.96 | 0 / 4 | 0 / 9 | 0 / 8 |

Most validation tracks completed by any of the nine versions (an upper bound, chosen after the fact): 0 of 4.

### B1: arm B (network queried at every control step in training, label at the current step; choice and evaluation at hold 1), hold 1

| version | score | VAL | POOL-UNTAUGHT | HEAVY |
|---|---|---|---|---|
| bc | 0.83 | 0 / 4 | 0 / 9 | 0 / 8 |
| dagger1 * | 106.52 | 1 / 4 | 0 / 9 | 0 / 8 |
| dagger2 | 106.35 | 1 / 4 | 0 / 9 | 0 / 8 |
| dagger3 | 106.14 | 1 / 4 | 0 / 9 | 0 / 8 |
| dagger4 | 106.20 | 1 / 4 | 0 / 9 | 0 / 8 |
| dagger5 | 106.25 | 1 / 4 | 0 / 9 | 0 / 8 |
| dagger6 | 1.55 | 0 / 4 | 0 / 9 | 0 / 8 |
| dagger7 | 1.07 | 0 / 4 | 0 / 9 | 1 / 8 |
| dagger8 | 1.01 | 0 / 4 | 0 / 9 | 3 / 8 |

Most validation tracks completed by any of the nine versions (an upper bound, chosen after the fact): 1 of 4.

### B2: arm B (network queried at every control step in training, label at the current step; choice and evaluation at hold 1), hold 1

| version | score | VAL | POOL-UNTAUGHT | HEAVY |
|---|---|---|---|---|
| bc | 0.69 | 0 / 4 | 0 / 9 | 0 / 8 |
| dagger1 | 106.14 | 1 / 4 | 0 / 9 | 0 / 8 |
| dagger2 * | 106.74 | 1 / 4 | 0 / 9 | 0 / 8 |
| dagger3 | 0.98 | 0 / 4 | 0 / 9 | 0 / 8 |
| dagger4 | 1.63 | 0 / 4 | 0 / 9 | 0 / 8 |
| dagger5 | 1.36 | 0 / 4 | 0 / 9 | 0 / 8 |
| dagger6 | 106.08 | 1 / 4 | 0 / 9 | 0 / 8 |
| dagger7 | 106.58 | 1 / 4 | 0 / 9 | 1 / 8 |
| dagger8 | 2.10 | 0 / 4 | 0 / 9 | 1 / 8 |

Most validation tracks completed by any of the nine versions (an upper bound, chosen after the fact): 1 of 4.

### C0: arm C (network queried at every control step in the DAgger rounds, original labels; choice and evaluation at hold 1), hold 1

| version | score | VAL | POOL-UNTAUGHT | HEAVY |
|---|---|---|---|---|
| bc | 106.15 | 1 / 4 | 0 / 9 | 0 / 8 |
| dagger1 | 106.46 | 1 / 4 | 0 / 9 | 0 / 8 |
| dagger2 | 107.37 | 1 / 4 | 1 / 9 | 4 / 8 |
| dagger3 | 108.93 | 1 / 4 | 1 / 9 | 4 / 8 |
| dagger4 | 108.70 | 1 / 4 | 1 / 9 | 4 / 8 |
| dagger5 * | 109.09 | 1 / 4 | 0 / 9 | 5 / 8 |
| dagger6 | 107.66 | 1 / 4 | 1 / 9 | 5 / 8 |
| dagger7 | 106.72 | 1 / 4 | 0 / 9 | 5 / 8 |
| dagger8 | 106.42 | 1 / 4 | 0 / 9 | 5 / 8 |

Most validation tracks completed by any of the nine versions (an upper bound, chosen after the fact): 1 of 4.

### C1: arm C (network queried at every control step in the DAgger rounds, original labels; choice and evaluation at hold 1), hold 1

| version | score | VAL | POOL-UNTAUGHT | HEAVY |
|---|---|---|---|---|
| bc | 107.58 | 1 / 4 | 0 / 9 | 0 / 8 |
| dagger1 | 211.86 | 2 / 4 | 0 / 9 | 1 / 8 |
| dagger2 * | 213.95 | 2 / 4 | 1 / 9 | 5 / 8 |
| dagger3 | 3.46 | 0 / 4 | 0 / 9 | 5 / 8 |
| dagger4 | 4.18 | 0 / 4 | 1 / 9 | 5 / 8 |
| dagger5 | 107.66 | 1 / 4 | 0 / 9 | 4 / 8 |
| dagger6 | 106.47 | 1 / 4 | 0 / 9 | 4 / 8 |
| dagger7 | 106.44 | 1 / 4 | 0 / 9 | 4 / 8 |
| dagger8 | 106.47 | 1 / 4 | 0 / 9 | 4 / 8 |

Most validation tracks completed by any of the nine versions (an upper bound, chosen after the fact): 2 of 4.

### C2: arm C (network queried at every control step in the DAgger rounds, original labels; choice and evaluation at hold 1), hold 1

| version | score | VAL | POOL-UNTAUGHT | HEAVY |
|---|---|---|---|---|
| bc | 106.58 | 1 / 4 | 0 / 9 | 0 / 8 |
| dagger1 | 106.26 | 1 / 4 | 0 / 9 | 1 / 8 |
| dagger2 | 106.31 | 1 / 4 | 0 / 9 | 4 / 8 |
| dagger3 * | 213.48 | 2 / 4 | 1 / 9 | 4 / 8 |
| dagger4 | 107.77 | 1 / 4 | 1 / 9 | 4 / 8 |
| dagger5 | 107.74 | 1 / 4 | 0 / 9 | 5 / 8 |
| dagger6 | 108.74 | 1 / 4 | 1 / 9 | 5 / 8 |
| dagger7 | 106.32 | 1 / 4 | 1 / 9 | 6 / 8 |
| dagger8 | 107.75 | 1 / 4 | 0 / 9 | 6 / 8 |

Most validation tracks completed by any of the nine versions (an upper bound, chosen after the fact): 2 of 4.

## Arm A reproduction check

Passed if, for every seed of arm A and every one of the nine rounds, the four validation tracks evaluated here at hold 1 give a valid flag, failure reason, second-lap time and travelled distance identical (float equality) to the selection evaluation stored in the original `train_log.jsonl` (`sel`). Also reported: the same comparison against the new run's own `train_log.jsonl`, the sample counts and the last fit loss of every round, and the weights of the original saved version against the matching checkpoint.

| run | version | validation tracks | hold-1 evaluation vs original log | vs new log | samples (new vs original) | fit loss |
|---|---|---|---|---|---|---|
| A0 | bc | 4 tracks | identical | identical | 1095274 vs 1095274 | identical |
| A0 | dagger1 | 4 tracks | identical | identical | 1746020 vs 1746020 | identical |
| A0 | dagger2 | 4 tracks | identical | identical | 2274266 vs 2274266 | identical |
| A0 | dagger3 | 4 tracks | identical | identical | 2833668 vs 2833668 | identical |
| A0 | dagger4 | 4 tracks | identical | identical | 3404011 vs 3404011 | identical |
| A0 | dagger5 | 4 tracks | identical | identical | 3977823 vs 3977823 | identical |
| A0 | dagger6 | 4 tracks | identical | identical | 4576719 vs 4576719 | identical |
| A0 | dagger7 | 4 tracks | identical | identical | 5179747 vs 5179747 | identical |
| A0 | dagger8 | 4 tracks | identical | identical | 5799069 vs 5799069 | identical |
| A1 | bc | 4 tracks | identical | identical | 1095205 vs 1095205 | identical |
| A1 | dagger1 | 4 tracks | identical | identical | 1729358 vs 1729358 | identical |
| A1 | dagger2 | 4 tracks | identical | identical | 2246803 vs 2246803 | identical |
| A1 | dagger3 | 4 tracks | identical | identical | 2797896 vs 2797896 | identical |
| A1 | dagger4 | 4 tracks | identical | identical | 3384337 vs 3384337 | identical |
| A1 | dagger5 | 4 tracks | identical | identical | 3976793 vs 3976793 | identical |
| A1 | dagger6 | 4 tracks | identical | identical | 4549831 vs 4549831 | identical |
| A1 | dagger7 | 4 tracks | identical | identical | 5136313 vs 5136313 | identical |
| A1 | dagger8 | 4 tracks | identical | identical | 5747035 vs 5747035 | identical |
| A2 | bc | 4 tracks | identical | identical | 1076669 vs 1076669 | identical |
| A2 | dagger1 | 4 tracks | identical | identical | 1736050 vs 1736050 | identical |
| A2 | dagger2 | 4 tracks | identical | identical | 2237005 vs 2237005 | identical |
| A2 | dagger3 | 4 tracks | identical | identical | 2775711 vs 2775711 | identical |
| A2 | dagger4 | 4 tracks | identical | identical | 3322499 vs 3322499 | identical |
| A2 | dagger5 | 4 tracks | identical | identical | 3895673 vs 3895673 | identical |
| A2 | dagger6 | 4 tracks | identical | identical | 4470179 vs 4470179 | identical |
| A2 | dagger7 | 4 tracks | identical | identical | 5037060 vs 5037060 | identical |
| A2 | dagger8 | 4 tracks | identical | identical | 5626349 vs 5626349 | identical |

Rounds compared: 27. Result: passed.

| run | original saved version | weights vs new checkpoint of the same round |
|---|---|---|
| A0 | dagger5 | identical |
| A1 | dagger8 | identical |
| A2 | dagger2 | identical |

## Arm C validity check

Arm C changes only the DAgger rounds, so its behaviour-cloning round must equal that of arm A with the same seed: the first row of `train_log.jsonl` (`samples`, `loss_first`, `loss_last`) and the weights of `ckpt_bc.npz` identical. A difference means an implementation error and the results of arm C do not count.

| runs | first log row (samples, loss_first, loss_last) | weights of ckpt_bc.npz |
|---|---|---|
| C0 vs A0 | identical | identical |
| C1 vs A1 | identical | identical |
| C2 vs A2 | identical | identical |

Result: passed.

## Fit to the labels (descriptive, not a reading)

On a fixed set of teacher-driven states (8 heavily trained tracks, no noise, fixed seeds) with the label of the arm: RMSE (steering / throttle-brake, action units) of the network output against the label, and of "copy the previous command" against the label.

| run | version | states | network vs label | copy previous command vs label |
|---|---|---|---|---|
| A0 | bc (bc) | 11808 | 0.0183 / 0.0390 | 0.0187 / 0.0582 |
| A0 | chosen (dagger2) | 11808 | 0.0188 / 0.0387 | 0.0187 / 0.0582 |
| A1 | bc (bc) | 11808 | 0.0183 / 0.0399 | 0.0187 / 0.0582 |
| A1 | chosen (dagger1) | 11808 | 0.0180 / 0.0390 | 0.0187 / 0.0582 |
| A2 | bc (bc) | 11808 | 0.0187 / 0.0396 | 0.0187 / 0.0582 |
| A2 | chosen (dagger1) | 11808 | 0.0178 / 0.0392 | 0.0187 / 0.0582 |
| B0 | bc (bc) | 11807 | 0.0070 / 0.0221 | 0.0033 / 0.0204 |
| B0 | chosen (dagger1) | 11807 | 0.0067 / 0.0236 | 0.0033 / 0.0204 |
| B1 | bc (bc) | 11807 | 0.0069 / 0.0223 | 0.0033 / 0.0204 |
| B1 | chosen (dagger1) | 11807 | 0.0067 / 0.0234 | 0.0033 / 0.0204 |
| B2 | bc (bc) | 11807 | 0.0070 / 0.0220 | 0.0033 / 0.0204 |
| B2 | chosen (dagger2) | 11807 | 0.0072 / 0.0247 | 0.0033 / 0.0204 |
| C0 | bc (bc) | 11808 | 0.0183 / 0.0390 | 0.0187 / 0.0582 |
| C0 | chosen (dagger5) | 11808 | 0.0260 / 0.0472 | 0.0187 / 0.0582 |
| C1 | bc (bc) | 11808 | 0.0183 / 0.0399 | 0.0187 / 0.0582 |
| C1 | chosen (dagger2) | 11808 | 0.0211 / 0.0504 | 0.0187 / 0.0582 |
| C2 | bc (bc) | 11808 | 0.0187 / 0.0396 | 0.0187 / 0.0582 |
| C2 | chosen (dagger3) | 11808 | 0.0235 / 0.0512 | 0.0187 / 0.0582 |

The file `policy_alone.npz` in each training folder is the version that `train.py` itself chose (no hold, with the safety-layer term); it is not the version of this check. Only `selection_*.json` and `ckpt_*.npz` are used here.

## Readings fixed in the plan, applied literally (chosen version of each seed)

Strict goal: all four validation tracks valid and each within 5 % of its benchmark lap (absolute gap). Relaxed goal (reported in the table only): the mean absolute gap over the validation tracks that were completed is at most 5 % (at least one completed). Reading 2, "the inconsistency is enough to explain the validation failures": at least two of the three seeds of the arm complete all four validation tracks and each of those seeds completes at least 3 of the 9 never-trained real tracks (the validation tracks took part in the version choice, so their completions are an upper bound; 3 and 2 are arbitrary thresholds). Reading 3, "the negative result still holds": no seed completes all four validation tracks and every seed completes at most 2 of the 9 never-trained real tracks. Otherwise: mixed.

### arm A (training unchanged; choice and evaluation at hold 5)

| run | chosen version | validation completed | never-trained real completed | mean abs gap (completed) | strict goal | relaxed goal |
|---|---|---|---|---|---|---|
| A0 | dagger2 | 2 / 4 | 0 / 9 | 7.91 % | not met | not met |
| A1 | dagger1 | 1 / 4 | 0 / 9 | 6.37 % | not met | not met |
| A2 | dagger1 | 1 / 4 | 0 / 9 | 5.71 % | not met | not met |

Seeds satisfying reading 2 (all four validation tracks and at least 3 never-trained real tracks): 0 of 3. Reading for this arm: **the negative result still holds**.

### arm B (network queried at every control step in training, label at the current step; choice and evaluation at hold 1)

| run | chosen version | validation completed | never-trained real completed | mean abs gap (completed) | strict goal | relaxed goal |
|---|---|---|---|---|---|---|
| B0 | dagger1 | 0 / 4 | 0 / 9 | n/a | not met | not met |
| B1 | dagger1 | 1 / 4 | 0 / 9 | 4.22 % | not met | met |
| B2 | dagger2 | 1 / 4 | 0 / 9 | 10.01 % | not met | not met |

Seeds satisfying reading 2 (all four validation tracks and at least 3 never-trained real tracks): 0 of 3. Reading for this arm: **the negative result still holds**.

### arm C (network queried at every control step in the DAgger rounds, original labels; choice and evaluation at hold 1)

| run | chosen version | validation completed | never-trained real completed | mean abs gap (completed) | strict goal | relaxed goal |
|---|---|---|---|---|---|---|
| C0 | dagger5 | 1 / 4 | 0 / 9 | 6.39 % | not met | not met |
| C1 | dagger2 | 2 / 4 | 1 / 9 | 7.87 % | not met | not met |
| C2 | dagger3 | 2 / 4 | 1 / 9 | 5.93 % | not met | not met |

Seeds satisfying reading 2 (all four validation tracks and at least 3 never-trained real tracks): 0 of 3. Reading for this arm: **the negative result still holds**.

### Summary across the arms (fixed in the plan)

**The negative result still holds after removing the inconsistency**: arms A and C (the two single-factor arms) both satisfy reading 3. Arm B is reported next to them with the limit stated in the plan (its label is close to the previous command).

If the reproduction check of arm A passed, the nine versions of every seed of arm A are the nine versions of the original run, so the three seeds of arm A are not new repetitions: arm A answers whether any of the nine versions does better when it is run the way it was trained.

## Descriptive comparisons fixed in the plan (no thresholds)

Behaviour cloning only (bc) against the last round (dagger8), completed tracks by group, and the most validation tracks completed by any of the nine versions.

| run | version | HEAVY | POOL-UNTAUGHT | VAL | AUX-TRAINED | AUX-HELDOUT | best validation completed, any of 9 |
|---|---|---|---|---|---|---|---|
| A0 | bc | 1 / 8 | 0 / 9 | 1 / 4 | 9 / 234 | 0 / 20 | 2 |
| A0 | dagger8 | 7 / 8 | 0 / 9 | 1 / 4 | 39 / 234 | 2 / 20 | 2 |
| A1 | bc | 1 / 8 | 0 / 9 | 0 / 4 | 16 / 234 | 1 / 20 | 1 |
| A1 | dagger8 | 8 / 8 | 0 / 9 | 1 / 4 | 29 / 234 | 1 / 20 | 1 |
| A2 | bc | 1 / 8 | 0 / 9 | 0 / 4 | 12 / 234 | 1 / 20 | 1 |
| A2 | dagger8 | 7 / 8 | 0 / 9 | 0 / 4 | 40 / 234 | 1 / 20 | 1 |
| B0 | bc | 0 / 8 | 0 / 9 | 0 / 4 | 0 / 234 | 0 / 20 | 0 |
| B0 | dagger8 | 0 / 8 | 0 / 9 | 0 / 4 | 0 / 234 | 0 / 20 | 0 |
| B1 | bc | 0 / 8 | 0 / 9 | 0 / 4 | 0 / 234 | 0 / 20 | 1 |
| B1 | dagger8 | 3 / 8 | 0 / 9 | 0 / 4 | 0 / 234 | 0 / 20 | 1 |
| B2 | bc | 0 / 8 | 0 / 9 | 0 / 4 | 0 / 234 | 0 / 20 | 1 |
| B2 | dagger8 | 1 / 8 | 0 / 9 | 0 / 4 | 1 / 234 | 0 / 20 | 1 |
| C0 | bc | 0 / 8 | 0 / 9 | 1 / 4 | 2 / 234 | 0 / 20 | 1 |
| C0 | dagger8 | 5 / 8 | 0 / 9 | 1 / 4 | 103 / 234 | 5 / 20 | 1 |
| C1 | bc | 0 / 8 | 0 / 9 | 1 / 4 | 2 / 234 | 0 / 20 | 2 |
| C1 | dagger8 | 4 / 8 | 0 / 9 | 1 / 4 | 105 / 234 | 5 / 20 | 2 |
| C2 | bc | 0 / 8 | 0 / 9 | 1 / 4 | 1 / 234 | 0 / 20 | 2 |
| C2 | dagger8 | 6 / 8 | 0 / 9 | 1 / 4 | 103 / 234 | 4 / 20 | 2 |

## Deviations from the plan

None recorded.
