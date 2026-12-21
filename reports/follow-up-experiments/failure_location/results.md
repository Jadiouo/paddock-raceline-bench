# Failure location: results

Plan: `studies/failure_location/PLAN.md` (the commit that holds it precedes every evaluation of this analysis; the plan was not modified). This is a post-hoc analysis; it tests no goal of the project. Raw rows: `run/eval_location.json`, 825 rows, none dropped; error rows: 0.

## Setup

- Checkpoints (sha256): run 0 e9d3288994777954d97472bc1fa4432ef53ca0ef9db68bc44b2260a768f42648; run 1 bc148bba7f32f72bf94fe623358a516189af2e19d16b4f6ac4c070d41283ca87; run 2 c844959d12a112ddc7fe6eef0cc5e38b20a69db8510705485d9171c61f3b6949. Run 0, 1, 2 are `v_w8`, `v_w8_s1`, `v_w8_s2` (`policy_alone.npz`).
- Method: the evaluation path of `studies/hold_check/eval_hold.py` with hold length 1; the network alone; the end position is read from the simulator.

## Validity check

Criterion (from the plan): for each of the 825 rows, valid flag, failure reason and second-lap time identical (float equality) to the corresponding row of `studies/hold_check/run/eval_hold1.json`. Otherwise the results below do not count.

| group | run | rows | identical (valid, reason, lap2) |
|---|---|---|---|
| HEAVY | run 0 | 8 | 8 |
| HEAVY | run 1 | 8 | 8 |
| HEAVY | run 2 | 8 | 8 |
| POOL-UNTAUGHT | run 0 | 9 | 9 |
| POOL-UNTAUGHT | run 1 | 9 | 9 |
| POOL-UNTAUGHT | run 2 | 9 | 9 |
| VAL | run 0 | 4 | 4 |
| VAL | run 1 | 4 | 4 |
| VAL | run 2 | 4 | 4 |
| AUX-TRAINED | run 0 | 234 | 234 |
| AUX-TRAINED | run 1 | 234 | 234 |
| AUX-TRAINED | run 2 | 234 | 234 |
| AUX-HELDOUT | run 0 | 20 | 20 |
| AUX-HELDOUT | run 1 | 20 | 20 |
| AUX-HELDOUT | run 2 | 20 | 20 |

Rows 825, matching 825, mismatches 0, error rows 0. Result: passed.

## Sanity of the end position

- Valid evaluations: 322; smallest s_end / (2 L) among them 1.0000 (a valid evaluation ends at the second crossing of the start line, so values at or just above 1 are expected).
- Failed evaluations: 503; every one has s_end below 2 L: True.
- Time of the end: `steps` x 0.02 s is within one control step of `t_end` in every row: True.

## Evaluations ended before two valid laps

Number of tracks that were not completed (valid = false) out of the tracks of the group.

| group | run | failed | tracks |
|---|---|---|---|
| HEAVY | run 0 | 2 | 8 |
| HEAVY | run 1 | 2 | 8 |
| HEAVY | run 2 | 2 | 8 |
| POOL-UNTAUGHT | run 0 | 9 | 9 |
| POOL-UNTAUGHT | run 1 | 9 | 9 |
| POOL-UNTAUGHT | run 2 | 9 | 9 |
| VAL | run 0 | 2 | 4 |
| VAL | run 1 | 2 | 4 |
| VAL | run 2 | 2 | 4 |
| AUX-TRAINED | run 0 | 131 | 234 |
| AUX-TRAINED | run 1 | 126 | 234 |
| AUX-TRAINED | run 2 | 159 | 234 |
| AUX-HELDOUT | run 0 | 16 | 20 |
| AUX-HELDOUT | run 1 | 16 | 20 |
| AUX-HELDOUT | run 2 | 16 | 20 |

## Failures by position class (main threshold: 500 m)

Class of a failed evaluation by the cumulative arc length at its end: out-lap, early = s_end < 500 m; out-lap, rest = 500 m <= s_end < L; timed lap = s_end >= L (L = length of the track).

| group | run | failed | out-lap, early | out-lap, rest | timed lap |
|---|---|---|---|---|---|
| HEAVY | run 0 | 2 | 0 | 1 | 1 |
| HEAVY | run 1 | 2 | 0 | 1 | 1 |
| HEAVY | run 2 | 2 | 0 | 1 | 1 |
| POOL-UNTAUGHT | run 0 | 9 | 1 | 6 | 2 |
| POOL-UNTAUGHT | run 1 | 9 | 2 | 7 | 0 |
| POOL-UNTAUGHT | run 2 | 9 | 1 | 8 | 0 |
| VAL | run 0 | 2 | 1 | 1 | 0 |
| VAL | run 1 | 2 | 1 | 1 | 0 |
| VAL | run 2 | 2 | 0 | 2 | 0 |
| AUX-TRAINED | run 0 | 131 | 4 | 88 | 39 |
| AUX-TRAINED | run 1 | 126 | 3 | 79 | 44 |
| AUX-TRAINED | run 2 | 159 | 6 | 121 | 32 |
| AUX-HELDOUT | run 0 | 16 | 1 | 12 | 3 |
| AUX-HELDOUT | run 1 | 16 | 1 | 11 | 4 |
| AUX-HELDOUT | run 2 | 16 | 1 | 14 | 1 |

## Failure reason by position class (main threshold)

All groups together, per run.

| run | reason | failed | out-lap, early | out-lap, rest | timed lap |
|---|---|---|---|---|---|
| run 0 | off_track | 122 | 6 | 81 | 35 |
| run 0 | vx_below_5 | 38 | 1 | 27 | 10 |
| run 1 | off_track | 94 | 4 | 56 | 34 |
| run 1 | vx_below_5 | 61 | 3 | 43 | 15 |
| run 2 | off_track | 167 | 8 | 132 | 27 |
| run 2 | vx_below_5 | 21 | 0 | 14 | 7 |

Per group, the three runs together.

| group | reason | failed | out-lap, early | out-lap, rest | timed lap |
|---|---|---|---|---|---|
| HEAVY | off_track | 4 | 0 | 3 | 1 |
| HEAVY | vx_below_5 | 2 | 0 | 0 | 2 |
| POOL-UNTAUGHT | off_track | 22 | 4 | 16 | 2 |
| POOL-UNTAUGHT | vx_below_5 | 5 | 0 | 5 | 0 |
| VAL | off_track | 4 | 2 | 2 | 0 |
| VAL | vx_below_5 | 2 | 0 | 2 | 0 |
| AUX-TRAINED | off_track | 324 | 10 | 225 | 89 |
| AUX-TRAINED | vx_below_5 | 92 | 3 | 63 | 26 |
| AUX-HELDOUT | off_track | 29 | 2 | 23 | 4 |
| AUX-HELDOUT | vx_below_5 | 19 | 1 | 14 | 4 |

## Place of the failure as a share of the track length

s_end / L for the failed evaluations (a value below 1 is on the out-lap, a value of 1 or more on the timed lap). Quantiles by linear interpolation between order statistics.

| group | run | failed | min | 10 % | 25 % | median | 75 % | 90 % | max |
|---|---|---|---|---|---|---|---|---|---|
| HEAVY | run 0 | 2 | 0.790 | 0.848 | 0.935 | 1.080 | 1.224 | 1.311 | 1.369 |
| HEAVY | run 1 | 2 | 0.790 | 0.841 | 0.917 | 1.044 | 1.171 | 1.247 | 1.298 |
| HEAVY | run 2 | 2 | 0.789 | 0.826 | 0.882 | 0.974 | 1.066 | 1.121 | 1.158 |
| HEAVY | three runs together | 6 | 0.789 | 0.790 | 0.790 | 0.974 | 1.263 | 1.333 | 1.369 |
| POOL-UNTAUGHT | run 0 | 9 | 0.070 | 0.198 | 0.243 | 0.739 | 0.953 | 1.199 | 1.625 |
| POOL-UNTAUGHT | run 1 | 9 | 0.058 | 0.068 | 0.119 | 0.193 | 0.358 | 0.813 | 0.953 |
| POOL-UNTAUGHT | run 2 | 9 | 0.070 | 0.115 | 0.195 | 0.245 | 0.641 | 0.784 | 0.883 |
| POOL-UNTAUGHT | three runs together | 27 | 0.058 | 0.070 | 0.161 | 0.245 | 0.769 | 0.953 | 1.625 |
| VAL | run 0 | 2 | 0.096 | 0.102 | 0.112 | 0.128 | 0.144 | 0.153 | 0.160 |
| VAL | run 1 | 2 | 0.100 | 0.163 | 0.257 | 0.414 | 0.571 | 0.665 | 0.728 |
| VAL | run 2 | 2 | 0.186 | 0.234 | 0.305 | 0.424 | 0.542 | 0.614 | 0.661 |
| VAL | three runs together | 6 | 0.096 | 0.098 | 0.115 | 0.173 | 0.542 | 0.694 | 0.728 |
| AUX-TRAINED | run 0 | 131 | 0.055 | 0.188 | 0.289 | 0.654 | 1.198 | 1.678 | 1.967 |
| AUX-TRAINED | run 1 | 126 | 0.092 | 0.196 | 0.424 | 0.738 | 1.229 | 1.721 | 1.958 |
| AUX-TRAINED | run 2 | 159 | 0.075 | 0.186 | 0.286 | 0.526 | 0.903 | 1.445 | 1.974 |
| AUX-TRAINED | three runs together | 416 | 0.055 | 0.187 | 0.302 | 0.619 | 1.151 | 1.607 | 1.974 |
| AUX-HELDOUT | run 0 | 16 | 0.216 | 0.251 | 0.489 | 0.731 | 0.876 | 1.252 | 1.875 |
| AUX-HELDOUT | run 1 | 16 | 0.156 | 0.224 | 0.262 | 0.593 | 0.949 | 1.517 | 1.835 |
| AUX-HELDOUT | run 2 | 16 | 0.126 | 0.190 | 0.224 | 0.343 | 0.629 | 0.749 | 1.291 |
| AUX-HELDOUT | three runs together | 48 | 0.126 | 0.215 | 0.263 | 0.579 | 0.842 | 1.321 | 1.875 |

All groups and runs together: min 0.055, 10 % 0.184, 25 % 0.289, median 0.598, 75 % 1.080, 90 % 1.573, max 1.974 (n = 503).

## Sensitivity to the threshold of the early class

Number of failed evaluations in the early class (out-lap, s_end below the threshold) for four thresholds; the other two classes are unchanged in their definition (timed lap: s_end >= L).

| group | run | failed | 300 m | 500 m (main) | 1,000 m | 0.1 L |
|---|---|---|---|---|---|---|
| HEAVY | run 0 | 2 | 0 | 0 | 0 | 0 |
| HEAVY | run 1 | 2 | 0 | 0 | 0 | 0 |
| HEAVY | run 2 | 2 | 0 | 0 | 0 | 0 |
| POOL-UNTAUGHT | run 0 | 9 | 0 | 1 | 2 | 1 |
| POOL-UNTAUGHT | run 1 | 9 | 1 | 2 | 5 | 2 |
| POOL-UNTAUGHT | run 2 | 9 | 0 | 1 | 2 | 1 |
| VAL | run 0 | 2 | 0 | 1 | 2 | 1 |
| VAL | run 1 | 2 | 0 | 1 | 1 | 1 |
| VAL | run 2 | 2 | 0 | 0 | 0 | 0 |
| AUX-TRAINED | run 0 | 131 | 0 | 4 | 26 | 1 |
| AUX-TRAINED | run 1 | 126 | 1 | 3 | 17 | 2 |
| AUX-TRAINED | run 2 | 159 | 0 | 6 | 36 | 3 |
| AUX-HELDOUT | run 0 | 16 | 0 | 1 | 1 | 0 |
| AUX-HELDOUT | run 1 | 16 | 0 | 1 | 2 | 0 |
| AUX-HELDOUT | run 2 | 16 | 0 | 1 | 4 | 0 |

## Reading fixed in the plan, applied literally

For each group, the failures of the three runs are pooled (a failure is one track in one run). If at least half of the pooled failures of a group are in the early class of the main threshold (500 m), the paper writes that the failures of the group mostly happen at the start; otherwise it writes that the failures are not concentrated at the start. A group with no failure gets no statement. The other thresholds are reported for information and do not change the wording.

| group | pooled failures | early at 300 m | early at 500 m (main) | early at 1,000 m | early at 0.1 L | early at 500 m / failures | statement |
|---|---|---|---|---|---|---|---|
| HEAVY | 6 | 0 | 0 | 0 | 0 | 0 / 6 | not concentrated at the start |
| POOL-UNTAUGHT | 27 | 1 | 4 | 9 | 4 | 4 / 27 | not concentrated at the start |
| VAL | 6 | 0 | 2 | 3 | 2 | 2 / 6 | not concentrated at the start |
| AUX-TRAINED | 416 | 1 | 13 | 79 | 6 | 13 / 416 | not concentrated at the start |
| AUX-HELDOUT | 48 | 0 | 3 | 7 | 0 | 3 / 48 | not concentrated at the start |

## Deviations from the plan

None. The plan was executed as committed.

## Limits known in advance (from the plan)

- These are in-process evaluations, not official scoring; the simulator is deterministic, so each track is evaluated once per run.
- The position is where the simulator flagged the evaluation as invalid; it does not identify the cause of the failure.
- The classes are defined on the arc length from the start line; the early class is the first 500 m of the out-lap.
- The groups are small for the real tracks (8, 9 and 4 tracks), so their shares rest on few failures.
