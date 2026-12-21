"""Tables for studies/failure_location/results.md (standard library only).

    python3 -I -B studies/failure_location/summarize.py > studies/failure_location/results.md

Reads run/eval_location.json, the stored H = 1 rows of studies/hold_check/run/eval_hold1.json (validity check), and the run record files written
by run.sh.  Nothing is dropped: every row of the evaluation file is counted.  If the validity check does not pass, only the run record and the
validity section are written and the exit status is 1 (the tables are not produced).
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "studies/failure_location/run"
REF = ROOT / "studies/hold_check/run/eval_hold1.json"
GROUPS = ["HEAVY", "POOL-UNTAUGHT", "VAL", "AUX-TRAINED", "AUX-HELDOUT"]
SIZES = [8, 9, 4, 234, 20]
GROUP_DESC = {"HEAVY": "8 heavily trained real tracks", "POOL-UNTAUGHT": "9 real tracks of the training pool that were never taught",
              "VAL": "4 validation tracks", "AUX-TRAINED": "234 lightly trained auxiliary tracks", "AUX-HELDOUT": "20 held-back auxiliary tracks"}
RUNS = ["s0", "s1", "s2"]
RUN_NAME = {"s0": "run 0", "s1": "run 1", "s2": "run 2"}
CLASSES = ["out-lap, early", "out-lap, rest", "timed lap"]
KEYS = ("valid", "reason", "lap2")
THRESHOLDS = [("300 m", lambda L: 300.0), ("500 m (main)", lambda L: 500.0), ("1,000 m", lambda L: 1000.0), ("0.1 L", lambda L: 0.1 * L)]
MAIN = 1


def klass(r, thr):
    """Class of a failed evaluation.  early: s_end < thr(L); rest of the out-lap: thr(L) <= s_end < L; timed lap: s_end >= L."""
    L = r["track_length"]
    s = r["s_end"]
    if s >= L:
        return 2
    return 0 if s < thr(L) else 1


def quantile(xs, q):
    """Linear interpolation between order statistics (the default method of numpy.quantile)."""
    xs = sorted(xs)
    if not xs:
        return None
    h = (len(xs) - 1) * q
    lo = int(h)
    hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (h - lo)


def table(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "|".join("---" for _ in head) + "|"]
    out += ["| " + " | ".join(str(x) for x in r) + " |" for r in rows]
    return "\n".join(out)


def rd(p):
    return (RUN / p).read_text().strip()


def main():
    d = json.loads((RUN / "eval_location.json").read_text())
    rows = d["students"]
    ref = json.loads(REF.read_text())["students"]
    refi = {(r["weights_name"], r["track"]): r for r in ref}
    idx = {(r["weights_name"], r["track"]): r for r in rows}
    err = sum(1 for r in rows if r.get("error"))
    tracks = {}
    for r in rows:
        if r["weights_name"] == "s0":
            tracks.setdefault(r["group"], []).append(r["track"])
    L = []
    w = L.append
    w("# Failure location: results\n")
    w("Plan: `studies/failure_location/PLAN.md` (the commit that holds it precedes every evaluation of this analysis; the plan was not modified). "
      f"This is a post-hoc analysis; it tests no goal of the project. Raw rows: `run/eval_location.json`, {len(rows)} rows, none dropped; error rows: {err}.\n")
    w("## Run record\n")
    st = rd("start.txt").splitlines()
    w(f"- Run: started {st[0]}, ended {st[1]}, wall time of the evaluation call {d['wall_s']:.1f} s for {d['n_jobs']} jobs, 2 workers. Exit record: `{rd('exit.txt')}`.")
    w(f"- Memory before the run (`free -h`): {rd('free_before.txt')}")
    w("- The run was executed once; it was not repeated or discarded.")
    w("- Execution: no GPU; at most 2 worker processes; a 3 GB memory cap (no swap); `python -B`; `CUDA_VISIBLE_DEVICES=` `OMP_NUM_THREADS=1` "
      "`PYTHONHASHSEED=0` `PYTHONNOUSERSITE=1`. The machine was busy with other work during the run.")
    w("- Checkpoints (sha256): " + "; ".join(f"{RUN_NAME[k]} {d['sha256'][k]}" for k in RUNS) + ". Run 0, 1, 2 are `v_w8`, `v_w8_s1`, `v_w8_s2` (`policy_alone.npz`).")
    w("- Method: the evaluation path of `studies/hold_check/eval_hold.py` with hold length 1; the network alone; the end position is read from the simulator.\n")

    w("## Validity check\n")
    w("Criterion (from the plan): for each of the 825 rows, valid flag, failure reason and second-lap time identical (float equality) to the "
      "corresponding row of `studies/hold_check/run/eval_hold1.json`. Otherwise the results below do not count.\n")
    cells, mism = {}, []
    for r in rows:
        g, run, t = r["group"], r["weights_name"], r["track"]
        c = cells.setdefault((g, run), [0, 0])
        c[0] += 1
        o = refi.get((run, t))
        if o is not None and all(r[k] == o[k] for k in KEYS):
            c[1] += 1
        else:
            mism.append((g, run, t, {k: r[k] for k in KEYS}, None if o is None else {k: o[k] for k in KEYS}))
    passed = len(rows) == 825 and len(refi) == 825 and not mism and err == 0
    vrows = [(g, RUN_NAME[run], cells[(g, run)][0], cells[(g, run)][1]) for g in GROUPS for run in RUNS if (g, run) in cells]
    w(table(["group", "run", "rows", "identical (valid, reason, lap2)"], vrows))
    w(f"\nRows {len(rows)}, matching {sum(c[1] for c in cells.values())}, mismatches {len(mism)}, error rows {err}. Result: "
      + ("passed." if passed else "NOT passed; the tables are not produced.") + "\n")
    if not passed:
        for m in mism[:50]:
            w(f"- mismatch {m[0]} {m[1]} {m[2]}: new {m[3]}, stored {m[4]}")
        print("\n".join(L))
        sys.exit(1)
    assert all(len(tracks[g]) == n for g, n in zip(GROUPS, SIZES)), {g: len(v) for g, v in tracks.items()}

    w("## Sanity of the end position\n")
    val = [r for r in rows if r["valid"]]
    inval = [r for r in rows if not r["valid"]]
    w(f"- Valid evaluations: {len(val)}; smallest s_end / (2 L) among them {min(r['s_end'] / (2 * r['track_length']) for r in val):.4f} "
      f"(a valid evaluation ends at the second crossing of the start line, so values at or just above 1 are expected).")
    w(f"- Failed evaluations: {len(inval)}; every one has s_end below 2 L: {all(r['s_end'] < 2 * r['track_length'] for r in inval)}.")
    w("- Time of the end: `steps` x 0.02 s is within one control step of `t_end` in every row: "
      f"{all(abs(r['steps'] * 0.02 - r['t_end']) <= 0.02 + 1e-9 for r in rows)}.\n")

    w("## Evaluations ended before two valid laps\n")
    w("Number of tracks that were not completed (valid = false) out of the tracks of the group.\n")
    rws = []
    for g in GROUPS:
        for run in RUNS:
            f = sum(1 for t in tracks[g] if not idx[(run, t)]["valid"])
            rws.append((g, RUN_NAME[run], f, len(tracks[g])))
    w(table(["group", "run", "failed", "tracks"], rws))
    w("")

    def failed(g, run):
        return [idx[(run, t)] for t in tracks[g] if not idx[(run, t)]["valid"]]

    w("## Failures by position class (main threshold: 500 m)\n")
    w("Class of a failed evaluation by the cumulative arc length at its end: out-lap, early = s_end < 500 m; out-lap, rest = 500 m <= s_end < L; "
      "timed lap = s_end >= L (L = length of the track).\n")
    rws = []
    for g in GROUPS:
        for run in RUNS:
            cnt = [0, 0, 0]
            for r in failed(g, run):
                cnt[klass(r, THRESHOLDS[MAIN][1])] += 1
            rws.append((g, RUN_NAME[run], sum(cnt)) + tuple(cnt))
    w(table(["group", "run", "failed"] + CLASSES, rws))
    w("")

    w("## Failure reason by position class (main threshold)\n")
    reasons = sorted({r["reason"] for r in rows if not r["valid"]})
    w("All groups together, per run.\n")
    rws = []
    for run in RUNS:
        for rs in reasons:
            cnt = [0, 0, 0]
            for g in GROUPS:
                for r in failed(g, run):
                    if r["reason"] == rs:
                        cnt[klass(r, THRESHOLDS[MAIN][1])] += 1
            if sum(cnt):
                rws.append((RUN_NAME[run], rs, sum(cnt)) + tuple(cnt))
    w(table(["run", "reason", "failed"] + CLASSES, rws))
    w("\nPer group, the three runs together.\n")
    rws = []
    for g in GROUPS:
        for rs in reasons:
            cnt = [0, 0, 0]
            for run in RUNS:
                for r in failed(g, run):
                    if r["reason"] == rs:
                        cnt[klass(r, THRESHOLDS[MAIN][1])] += 1
            if sum(cnt):
                rws.append((g, rs, sum(cnt)) + tuple(cnt))
    w(table(["group", "reason", "failed"] + CLASSES, rws))
    w("")

    w("## Place of the failure as a share of the track length\n")
    w("s_end / L for the failed evaluations (a value below 1 is on the out-lap, a value of 1 or more on the timed lap). Quantiles by linear "
      "interpolation between order statistics.\n")
    rws = []
    for g in GROUPS:
        for run in RUNS + ["all"]:
            xs = [r["s_end"] / r["track_length"] for rr in (RUNS if run == "all" else [run]) for r in failed(g, rr)]
            if xs:
                rws.append((g, RUN_NAME.get(run, "three runs together"), len(xs)) + tuple(f"{quantile(xs, q):.3f}" for q in (0, .1, .25, .5, .75, .9, 1)))
            else:
                rws.append((g, RUN_NAME.get(run, "three runs together"), 0) + ("-",) * 7)
    w(table(["group", "run", "failed", "min", "10 %", "25 %", "median", "75 %", "90 %", "max"], rws))
    w("")
    xs = [r["s_end"] / r["track_length"] for r in inval]
    w("All groups and runs together: " + ", ".join(f"{n} {quantile(xs, q):.3f}" for n, q in
                                                  (("min", 0), ("10 %", .1), ("25 %", .25), ("median", .5), ("75 %", .75), ("90 %", .9), ("max", 1))) + f" (n = {len(xs)}).\n")

    w("## Sensitivity to the threshold of the early class\n")
    w("Number of failed evaluations in the early class (out-lap, s_end below the threshold) for four thresholds; the other two classes are "
      "unchanged in their definition (timed lap: s_end >= L).\n")
    rws = []
    for g in GROUPS:
        for run in RUNS:
            fl = failed(g, run)
            rws.append((g, RUN_NAME[run], len(fl)) + tuple(sum(1 for r in fl if klass(r, th) == 0) for _, th in THRESHOLDS))
    w(table(["group", "run", "failed"] + [n for n, _ in THRESHOLDS], rws))
    w("")

    w("## Reading fixed in the plan, applied literally\n")
    w("For each group, the failures of the three runs are pooled (a failure is one track in one run). If at least half of the pooled failures of "
      "a group are in the early class of the main threshold (500 m), the paper writes that the failures of the group mostly happen at the start; "
      "otherwise it writes that the failures are not concentrated at the start. A group with no failure gets no statement. The other thresholds "
      "are reported for information and do not change the wording.\n")
    rws = []
    for g in GROUPS:
        fl = [r for run in RUNS for r in failed(g, run)]
        row = [g, len(fl)]
        for _, th in THRESHOLDS:
            row.append(sum(1 for r in fl if klass(r, th) == 0))
        n_e = row[2 + MAIN]
        if not fl:
            word = "no failure"
        else:
            word = "mostly at the start" if 2 * n_e >= len(fl) else "not concentrated at the start"
        row.append(f"{n_e} / {len(fl)}" if fl else "-")
        row.append(word)
        rws.append(row)
    w(table(["group", "pooled failures"] + [f"early at {n}" for n, _ in THRESHOLDS] + ["early at 500 m / failures", "statement"], rws))
    w("")
    w("## Deviations from the plan\n")
    w("None. The plan was executed as committed.\n")
    w("## Limits known in advance (from the plan)\n")
    w("- These are in-process evaluations, not official scoring; the simulator is deterministic, so each track is evaluated once per run.")
    w("- The position is where the simulator flagged the evaluation as invalid; it does not identify the cause of the failure.")
    w("- The classes are defined on the arc length from the start line; the early class is the first 500 m of the out-lap.")
    w("- The groups are small for the real tracks (8, 9 and 4 tracks), so their shares rest on few failures.")
    print("\n".join(L))


if __name__ == "__main__":
    main()
