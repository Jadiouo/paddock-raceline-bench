# harness

    python -m harness.leaderboard --track <track> [--methods A,B,...] [--K <int>]

Re-scores every method in `methods/<name>/` (must contain `policy.py`; names starting with `_` are skipped) and
writes `results/leaderboard.{md,json}` (derived, overwritten) and appends one line to `results/history.jsonl`.
`reference` is shown as `reference (baseline)`.

Flow: `scripts/check_ruler.sh` -> per method `python -B -m ruler.score --method M --track T --disturb K` in a
clean subprocess (cwd = repo root, env limited to PATH/HOME/LANG) -> `check_ruler.sh` again.
Exit codes: 0 ok, 2 bad args, 3 ruler MODIFIED/failed before scoring (nothing scored), 4 ruler changed during
scoring (leaderboard marked INVALID). If `RULER.sha256` is absent every row and the header say
`UNFROZEN — not an official leaderboard`.

Trust: all numbers come from the run JSON written by `ruler.score` (found as the new
`results/runs/<method>/<track>/*.json` that appeared during the call, matched on `summary_line`).
Per-run JSONs are append-only and never deleted. The only file read from a method is `predicted.json`.

## predicted.json schema
    {"lap_time_s": 118.4}
Also accepted: `predicted_lap_time_s`, `lap_time`, `lap2_s`, `lap2`, or a bare number. Used only for the
"predicted − ruler" column (predicted minus ruler lap2; blank if the ruler lap is invalid).

## Ranking
Valid rows by standard lap2 ascending, then invalid rows (rank `-`) with reason, t and s of first violation.

## history.jsonl line
`{timestamp, track, K, ruler_hash, unfrozen, invalid, methods: {name: {lap2, valid, run_json}}}`
