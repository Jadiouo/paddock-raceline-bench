"""Tables for studies/hold_check/results.md (standard library only).

    python3 -I -B studies/hold_check/summarize.py > studies/hold_check/results.md

Reads run/eval_hold1.json, run/eval_hold5.json, run/validity_check.json, the run record files written by run_hold.sh and the benchmark laps in
data_aux/val_B.  Nothing is dropped: every row of both evaluation files is counted.
"""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "studies/hold_check/run"
Z = 1.959964
GROUPS = ["HEAVY", "POOL-UNTAUGHT", "VAL", "AUX-TRAINED", "AUX-HELDOUT"]
GROUP_DESC = {"HEAVY": "8 heavily trained real tracks", "POOL-UNTAUGHT": "9 real tracks of the training pool that were never taught",
              "VAL": "4 validation tracks", "AUX-TRAINED": "234 lightly trained auxiliary tracks", "AUX-HELDOUT": "20 held-back auxiliary tracks"}
RUNS = ["s0", "s1", "s2"]
RUN_NAME = {"s0": "run 0", "s1": "run 1", "s2": "run 2"}
VALTR = ["ims", "norisring", "silverstone", "moscowraceway"]


def wilson(k, n):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + Z * Z / n
    c = (p + Z * Z / (2 * n)) / d
    h = Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def ci(k, n):
    lo, hi = wilson(k, n)
    return f"{k} / {n} ({100 * lo:.1f} to {100 * hi:.1f} %)"


def load(h):
    d = json.loads((RUN / f"eval_hold{h}.json").read_text())
    idx = {}
    for r in d["students"]:
        idx[(r["weights_name"], r["track"])] = r
    return d, idx


def table(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "|".join("---" for _ in head) + "|"]
    out += ["| " + " | ".join(str(x) for x in r) + " |" for r in rows]
    return "\n".join(out)


def rd(p):
    return (RUN / p).read_text().strip()


def main():
    d1, I1 = load(1)
    d5, I5 = load(5)
    vc = json.loads((RUN / "validity_check.json").read_text())
    tracks = {}                                   # group -> ordered track list
    for r in d1["students"]:
        if r["weights_name"] == "s0":
            tracks.setdefault(r["group"], []).append(r["track"])
    assert all(len(tracks[g]) == n for g, n in zip(GROUPS, [8, 9, 4, 234, 20])), {g: len(v) for g, v in tracks.items()}
    assert set(I1) == set(I5) and len(I1) == 825 and len(I5) == 825
    err1 = sum(1 for r in d1["students"] if r.get("error"))
    err5 = sum(1 for r in d5["students"] if r.get("error"))

    def ok(I, run, t):
        return bool(I[(run, t)]["valid"])

    L = []
    w = L.append
    w("# Control-rate check: results\n")
    w("Plan: `studies/hold_check/PLAN.md`, committed as 4e1e9e56 on 2026-11-30 at 23:03:53 (+08:00), before any evaluation with a held action was run. "
      "This is a post-hoc check; it tests no goal of the project. The plan was not modified. Raw rows: `run/eval_hold1.json` (H = 1) and "
      "`run/eval_hold5.json` (H = 5), 825 rows each, 1,650 in all, none dropped; error rows: "
      f"{err1} at H = 1, {err5} at H = 5.\n")
    w("## Run record\n")
    s1, s5 = rd("start_hold1.txt").splitlines(), rd("start_hold5.txt").splitlines()
    w(f"- Validity check (H = 1): {vc['n_match']} of {vc['n_rows_new']} rows identical to the stored results in valid flag, reason and second-lap time "
      f"(float equality); {vc['n_mismatch']} mismatches; passed: {vc['passed']}. Details below and in `run/validity_check.json`.")
    w(f"- H = 1 run: started {s1[0]}, ended {s1[1]}, wall time of the evaluation call {d1['wall_s']:.1f} s for {d1['n_jobs']} jobs, 2 workers.")
    w(f"- H = 5 run: started {s5[0]}, ended {s5[1]}, wall time of the evaluation call {d5['wall_s']:.1f} s for {d5['n_jobs']} jobs, 2 workers.")
    w(f"- Memory before the H = 1 run (`free -h`): {rd('free_before_hold1.txt')}")
    w(f"- Memory before the H = 5 run (`free -h`): {rd('free_before_hold5.txt')}")
    w("- Each of the two evaluation runs was executed once; none was repeated or discarded. The validity comparison was computed once, after the H = 1 run and before the H = 5 run was started.")
    w("- Execution: no GPU; at most 2 worker processes; each run inside a 3 GB memory cap (no swap); `python -B`; `CUDA_VISIBLE_DEVICES=` "
      "`OMP_NUM_THREADS=1` `PYTHONHASHSEED=0` `PYTHONNOUSERSITE=1`. The machine was busy with other work during both runs.")
    w("- Checkpoints (sha256 of the files used; the 16-character prefixes match the plan): "
      + "; ".join(f"{RUN_NAME[k]} {d1['sha256'][k]}" for k in RUNS) + ". Run 0, 1, 2 are `v_w8`, `v_w8_s1`, `v_w8_s2` (`policy_alone.npz`).")
    w("- Method: the in-process two-lap evaluation, network alone. With hold H the network is queried at control steps 0, H, 2H, ... of each "
      "evaluation (counter reset for every evaluation) and its normalised output is kept in between; the rate limiter and the gearbox run at "
      "every control step with that step's observation. H = 1 runs the same controller class and the same simulator loop as the existing "
      "evaluation. Track folders: a folder of links to the 17 training and 4 validation tracks plus the 254 auxiliary tracks; no test track "
      "is present and the script refuses the four test-track names.\n")

    w("## Validity check\n")
    w("Criterion (from the plan): at H = 1, valid flag, failure reason and second-lap time identical to the stored results for each of the 275 tracks "
      "in each run (real tracks: `studies/rg2_eval/run/eval_w8.json` rows `w8_alone` for run 0 and `studies/rg2_eval/run/eval_r10a.json` rows "
      "`w8s1_alone` and `w8s2_alone` for runs 1 and 2; auxiliary tracks: `studies/aux_eval/run/eval_aux_alone.json`). Rows are student mode, "
      "i.e. the network alone.\n")
    rows = [(c["group"], RUN_NAME[c["run"]], c["n"], c["n_match"], c["n_match_extra"]) for c in vc["per_group_run"]]
    rows.sort(key=lambda r: (GROUPS.index(r[0]), r[1]))
    w(table(["group", "run", "tracks", "identical (valid, reason, lap2)", "also identical (s_end, min_margin)"], rows))
    w(f"\nMismatches: {vc['n_mismatch']}. Result: {'passed' if vc['passed'] else 'NOT passed'}.\n")

    w("## Tracks completed at H = 1 and at H = 5\n")
    w("A track is completed if the evaluation is valid (two laps, car on the track, speed at or above 5 m/s). Intervals are Wilson 95 % "
      "(z = 1.959964), in percent of the tracks of the group. The last column is completed(H = 5) minus completed(H = 1).\n")
    rows = []
    for g in GROUPS:
        for run in RUNS:
            n = len(tracks[g])
            k1 = sum(ok(I1, run, t) for t in tracks[g])
            k5 = sum(ok(I5, run, t) for t in tracks[g])
            rows.append((g, RUN_NAME[run], ci(k1, n), ci(k5, n), f"{k5 - k1:+d}"))
    w(table(["group", "run", "completed at H = 1", "completed at H = 5", "difference"], rows))
    w("")

    w("## Failure reasons at H = 5\n")
    w("Counts of evaluations by outcome at H = 5 (a valid evaluation has no reason).\n")
    reasons = sorted({I5[(run, t)]["reason"] or "none (valid)" for run in RUNS for g in GROUPS for t in tracks[g]})
    rows = []
    for g in GROUPS:
        for run in RUNS:
            cnt = {}
            for t in tracks[g]:
                key = I5[(run, t)]["reason"] or "none (valid)"
                cnt[key] = cnt.get(key, 0) + 1
            rows.append([g, RUN_NAME[run]] + [cnt.get(x, 0) for x in reasons])
    w(table(["group", "run"] + reasons, rows))
    w("")

    w("## Track-level changes\n")
    w("For each group and run, the number of tracks that were completed with both hold lengths, only with H = 1, only with H = 5, or with neither.\n")
    rows = []
    cat = {}
    for g in GROUPS:
        for run in RUNS:
            c = {"both": [], "only H=1": [], "only H=5": [], "neither": []}
            for t in tracks[g]:
                a, b = ok(I1, run, t), ok(I5, run, t)
                c["both" if a and b else "only H=1" if a else "only H=5" if b else "neither"].append(t)
            cat[(g, run)] = c
            rows.append((g, RUN_NAME[run], len(c["both"]), len(c["only H=1"]), len(c["only H=5"]), len(c["neither"])))
    w(table(["group", "run", "both", "only H = 1", "only H = 5", "neither"], rows))
    w("")
    w("### The 21 real tracks, one row per track\n")
    w("Each cell is the outcome at H = 1 / at H = 5: `ok <lap2 in s>` for a valid evaluation, otherwise the failure reason.\n")

    def cell(r):
        return f"ok {r['lap2']:.3f}" if r["valid"] else str(r["reason"])

    rows = []
    for g in ["HEAVY", "POOL-UNTAUGHT", "VAL"]:
        for t in tracks[g]:
            rows.append([g, t] + [f"{cell(I1[(run, t)])} / {cell(I5[(run, t)])}" for run in RUNS])
    w(table(["group", "track", "run 0 (H=1 / H=5)", "run 1 (H=1 / H=5)", "run 2 (H=1 / H=5)"], rows))
    w("")
    w("### Auxiliary tracks whose outcome differs between H = 1 and H = 5\n")
    for g in ["AUX-TRAINED", "AUX-HELDOUT"]:
        for run in RUNS:
            c = cat[(g, run)]
            w(f"- {g}, {RUN_NAME[run]}: only H = 1 ({len(c['only H=1'])}): {', '.join(c['only H=1']) or 'none'}; "
              f"only H = 5 ({len(c['only H=5'])}): {', '.join(c['only H=5']) or 'none'}.")
    w("")

    w("## Validation tracks: gap to the benchmark lap\n")
    bench, note = {}, {}
    for t in VALTR:
        b = json.loads((ROOT / f"data_aux/val_B/{t}.json").read_text())
        if b.get("lap2_s") is not None:
            bench[t], note[t] = float(b["lap2_s"]), "benchmark lap2"
        else:
            tocp = float(b["ocp_status"].split("T_ocp=")[1].split()[0])
            bench[t], note[t] = tocp, "optimiser-predicted lap (no valid benchmark run recorded); a prediction, not a driven lap"
    w("Benchmarks (seconds): " + "; ".join(f"{t} {bench[t]:.3f} ({note[t]})" for t in VALTR) + ".")
    w("Gap = lap2 / benchmark - 1, in percent. H = 1 is listed as the comparison. An invalid evaluation has no lap time.\n")
    rows = []
    gaps5 = {}
    for run in RUNS:
        for t in VALTR:
            r1, r5 = I1[(run, t)], I5[(run, t)]
            g1 = f"{r1['lap2']:.3f} s, {100 * (r1['lap2'] / bench[t] - 1):+.2f} %" if r1["valid"] else f"invalid ({r1['reason']})"
            if r5["valid"]:
                gaps5[(run, t)] = r5["lap2"] / bench[t] - 1
                g5 = f"{r5['lap2']:.3f} s, {100 * gaps5[(run, t)]:+.2f} %"
            else:
                g5 = f"invalid ({r5['reason']})"
            rows.append((RUN_NAME[run], t, f"{bench[t]:.3f}", g5, g1))
    w(table(["run", "track", "benchmark s", "H = 5: lap2, gap", "H = 1: lap2, gap"], rows))
    w("")

    w("## Readings fixed in the plan, applied literally\n")
    w("**Reading 1 (goal as first written).** The goal is met at H = 5 in a run if all four validation tracks are valid and every one is within 5 percent "
      "of its benchmark lap (read here as an absolute gap of at most 5 %).\n")
    for run in RUNS:
        allv = all(I5[(run, t)]["valid"] for t in VALTR)
        nv = sum(I5[(run, t)]["valid"] for t in VALTR)
        if allv:
            within = all(abs(gaps5[(run, t)]) <= 0.05 for t in VALTR)
            worst = max(VALTR, key=lambda t: abs(gaps5[(run, t)]))
            w(f"- {RUN_NAME[run]}: {nv} of 4 validation tracks valid at H = 5; largest absolute gap {100 * abs(gaps5[(run, worst)]):.2f} % ({worst}); goal "
              f"{'met' if within else 'not met'}.")
        else:
            bad = [t for t in VALTR if not I5[(run, t)]["valid"]]
            w(f"- {RUN_NAME[run]}: {nv} of 4 validation tracks valid at H = 5 (invalid: {', '.join(bad)}); goal not met.")
    w("")
    w("**Reading 2 (size of the effect).** The control rate matters if, in at least two of the three runs, the number of completed tracks at H = 5 "
      "differs from the number at H = 1 by at least 3 on the 9 never-trained pool tracks, or by at least 24 on the 234 lightly trained tracks. "
      "Difference is read as the absolute value. Both columns are reported.\n")
    rows, hit = [], 0
    for run in RUNS:
        dp = sum(ok(I5, run, t) for t in tracks["POOL-UNTAUGHT"]) - sum(ok(I1, run, t) for t in tracks["POOL-UNTAUGHT"])
        da = sum(ok(I5, run, t) for t in tracks["AUX-TRAINED"]) - sum(ok(I1, run, t) for t in tracks["AUX-TRAINED"])
        a, b = abs(dp) >= 3, abs(da) >= 24
        hit += int(a or b)
        rows.append((RUN_NAME[run], f"{dp:+d}", "yes" if a else "no", f"{da:+d}", "yes" if b else "no", "yes" if a or b else "no"))
    w(table(["run", "pool 9: H=5 minus H=1", "at least 3", "light 234: H=5 minus H=1", "at least 24", "either"], rows))
    w(f"\nRuns that reach at least one cut-off: {hit} of 3. Cut-off condition (at least two runs): {'met' if hit >= 2 else 'not met'}. "
      + ("Conclusion by the plan's wording: the control rate matters." if hit >= 2 else "Conclusion by the plan's wording: the check found no large effect.") + "\n")
    w("The three differences in the light-234 column are all negative (fewer tracks completed at H = 5).\n" if all(
        sum(ok(I5, run, t) for t in tracks["AUX-TRAINED"]) < sum(ok(I1, run, t) for t in tracks["AUX-TRAINED"]) for run in RUNS) else "")
    w("**Reading 3 (official scoring).** As written in the plan: the official test scoring stands as measured, without hold. The paper must say that it "
      "was measured with the network queried at every control step, whatever this check shows.\n")

    w("## Limits known in advance (from the plan)\n")
    w("- These are in-process evaluations, not official scoring.")
    w("- The simulator is deterministic, so each track is evaluated once per run and hold length.")
    w("- H = 5 matches training in the hold length only. Training rollouts also add action noise and model perturbations, start mostly in the middle "
      "of a lap and are short.")
    w("- The saved version of each run was chosen by evaluations made without hold, so the comparison is between two ways of running checkpoints that "
      "were selected under one of them.")
    print("\n".join(L))


if __name__ == "__main__":
    main()
