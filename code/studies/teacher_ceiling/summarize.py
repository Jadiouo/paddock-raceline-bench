"""Tables for studies/teacher_ceiling/results.md (standard library only).

    python3 -I -B studies/teacher_ceiling/summarize.py > studies/teacher_ceiling/results.md

Reads run/eval_teacher.json, the stored earlier results used for the validity comparisons (data_aux/teacher/legality.json,
data_aux/teacher/legality_ramp.json, data_aux/teacher_retry/legality_retry.json, data_aux/teacher/train_set.json,
data_aux/teacher_retry/legal_list.txt, data_aux/ref_trials.json, results_v2/final/ref25 for the 21 real tracks outside the test group), the
benchmark laps in data_aux/val_B, the student rows of studies/hold_check/run/eval_hold1.json and the run record files written by run.sh.
Nothing is dropped: every row of the evaluation file is counted.  No test-track file is opened.
"""
import glob
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "studies/teacher_ceiling/run"
Z = 1.959964
GROUPS = ["HEAVY", "POOL-NOPLAN", "POOL-PLAN-UNUSED", "VAL", "AUX-TRAINED", "AUX-HELDOUT"]
TEACHER_GROUPS = ["HEAVY", "POOL-PLAN-UNUSED", "AUX-TRAINED", "AUX-HELDOUT"]
GROUP_DESC = {"HEAVY": "8 heavily trained real tracks (plans installed in methods/G/teacher/plans)",
              "POOL-NOPLAN": "7 real tracks of the never-taught pool without a teacher plan",
              "POOL-PLAN-UNUSED": "2 real tracks of the never-taught pool (catalunya, montreal) whose plans were built but not installed",
              "VAL": "4 validation tracks (no teacher plan)",
              "AUX-TRAINED": "234 lightly trained auxiliary tracks (plans in data_aux/teacher_plans)",
              "AUX-HELDOUT": "20 held-back auxiliary tracks (plans in data_aux/teacher_plans)"}
SIZES = {"HEAVY": 8, "POOL-NOPLAN": 7, "POOL-PLAN-UNUSED": 2, "VAL": 4, "AUX-TRAINED": 234, "AUX-HELDOUT": 20}
CONFIGS = [(150.0, "iface"), (150.0, "gearbox"), (150.0, "native"), (0.0, "iface"), (0.0, "gearbox"), (0.0, "native")]
CMD_DESC = {"gearbox": "teacher's (delta, Fx), student gearbox", "native": "teacher's own command incl. gear (the earlier legality check)",
            "iface": "teacher's action through the student's rate limiter and gearbox"}
MAIN = (150.0, "iface")
STUDENT_RUNS = ["s0", "s1", "s2"]
STUDENT_GROUP = {"HEAVY": "HEAVY", "POOL-NOPLAN": "POOL-UNTAUGHT", "POOL-PLAN-UNUSED": "POOL-UNTAUGHT", "VAL": "VAL",
                 "AUX-TRAINED": "AUX-TRAINED", "AUX-HELDOUT": "AUX-HELDOUT"}
REAL21 = ["brandshatch", "melbourne", "oschersleben", "sakhir", "saopaulo", "sepang", "spielberg", "zandvoort",
          "austin", "catalunya", "hockenheim", "mexicocity", "montreal", "nuerburgring", "shanghai", "sochi", "yasmarina",
          "ims", "norisring", "silverstone", "moscowraceway"]
# second-lap times of the earlier teacher drive (margin 2.0 plans, in-process, 50 Hz, no disturbance, launch ramp off), one decimal:
# report/rg_phaseB_v2.md, table "old lap-time table", rows L34-L43 (column "teacher lap2" and column "nominal OCP tracking (B level)")
REPORT_TEACHER = {"sakhir": 130.0, "oschersleben": 100.3, "brandshatch": 96.1, "catalunya": 120.2, "melbourne": 129.9, "montreal": 109.1,
                  "saopaulo": 103.6, "sepang": 136.3, "spielberg": 99.8, "zandvoort": 112.5}
REPORT_NOMINAL = {"sakhir": 125.1, "oschersleben": 93.5, "brandshatch": 90.6}
TOL = 0.01          # seconds: lap2 tolerance of the validity comparison against results stored from other machines
TOL_REPORT = 0.05   # seconds: tolerance against one-decimal values in a report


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


def quantile(xs, q):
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


def jl(p):
    return json.loads((ROOT / p).read_text())


def same(new, old, tol):
    """valid and reason identical, lap2 within tol (both None counts as equal)."""
    if bool(new["valid"]) != bool(old["valid"]) or new["reason"] != old["reason"]:
        return False
    a, b = new["lap2"], old["lap2"]
    if a is None or b is None:
        return a is None and b is None
    return abs(a - b) <= tol


def exact(new, old):
    return same(new, old, 0.0) and new["lap2"] == old["lap2"]


def main():
    d = json.loads((RUN / "eval_teacher.json").read_text())
    rows = d["rows"]
    err = sum(1 for r in rows if r.get("error"))
    T = {}                      # (group, track, ramp, command) -> row
    R = {}                      # track -> reference row
    grp_tracks = {g: v["tracks"] for g, v in d["groups"].items()}
    for r in rows:
        if r["kind"] == "teacher":
            T[(r["track"], r["ramp"], r["command"])] = r
        else:
            R[r["track"]] = r
    assert all(len(grp_tracks[g]) == SIZES[g] for g in GROUPS), {g: len(v) for g, v in grp_tracks.items()}
    L = []
    w = L.append
    w("# Teacher under the evaluation conditions: results\n")
    w("Plan: `studies/teacher_ceiling/PLAN.md` (the commit that holds it precedes every evaluation of this analysis; the plan was not modified). "
      f"This is a post-hoc analysis; it tests no goal of the project. Raw rows: `run/eval_teacher.json`, {len(rows)} rows, none dropped; error rows: {err}.\n")
    w("## Run record\n")
    st = rd("start.txt").splitlines()
    w(f"- Run: started {st[0]}, ended {st[1]}, wall time of the evaluation call {d['wall_s']:.1f} s for {d['n_jobs']} jobs, 2 workers. Exit record: `{rd('exit.txt')}`.")
    w(f"- Memory before the run (`free -h`): {rd('free_before.txt')}")
    w("- The run was executed once; it was not repeated or discarded.")
    w("- Execution: no GPU; at most 2 worker processes; a 3 GB memory cap (no swap); `python -B`; `CUDA_VISIBLE_DEVICES=` `OMP_NUM_THREADS=1` "
      "`PYTHONHASHSEED=0` `PYTHONNOUSERSITE=1`. The machine was busy with other work during the run.")
    w("- Groups: " + "; ".join(f"{g}: {GROUP_DESC[g]}" for g in GROUPS) + ".")
    w("- Plan files used (first 16 hex characters of sha256 are stored per row in the raw file): HEAVY from `methods/G/teacher/plans`; AUX-TRAINED and "
      "AUX-HELDOUT from `data_aux/teacher_plans`; POOL-PLAN-UNUSED from `results_v2/rg/phaseB/teacher_plans_m2.0` "
      f"(plan files seen in the rows: {len({r['plan_file'] for r in rows if r['kind'] == 'teacher'})}).\n")

    w("## What the 234 and the 20 auxiliary tracks were selected by\n")
    ts = jl("data_aux/teacher/train_set.json")
    lr = jl("data_aux/teacher/legality_ramp.json")
    lt = jl("data_aux/teacher_retry/legality_retry.json")
    legal_ramp = {t for t, v in lr.items() if v["legal"]}
    usable = set(ts["usable"])
    lines = [l.strip() for l in (ROOT / "data_aux/teacher_retry/legal_list.txt").read_text().splitlines() if l.strip() and not l.startswith("#")]
    legal_retry = {t for t, v in lt.items() if v["legal"]}
    w(f"- `data_aux/teacher/legality_ramp.json`: {len(lr)} plans checked with the launch ramp of 150 m, {len(legal_ramp)} legal. "
      f"`train_set.json` lists {len(usable)} usable tracks. The two sets are identical: {usable == legal_ramp}. "
      f"Not usable: {', '.join(sorted(set(lr) - usable))}.")
    w(f"- `data_aux/teacher_retry/legality_retry.json`: {len(lt)} retry plans checked with the same procedure, {len(legal_retry)} legal. "
      f"`legal_list.txt` lists {len(lines)} tracks. The two sets are identical: {set(lines) == legal_retry}.")
    w("- The check (`scripts/rg2/legality_ramp.py`, `scripts/rg2/legality_retry.py`): static plan checks, then `run_policy(teacher.act, track)`: two laps from "
      "the start line in the in-process simulator, the teacher's own command including its gear, no rate limiter, no safety layer, no "
      "disturbance, the teacher queried at every control step, launch ramp 150 m. Configuration `native` with ramp 150 m in this analysis is that "
      "procedure.\n")

    w("## Validity checks\n")
    w("Each row below compares the evaluations of this analysis with an earlier stored result of the same procedure. `match` = valid flag and reason "
      f"identical and second-lap time within {TOL} s (the stored results come from other machines); `exact` = also float-equal lap time.\n")
    vr = []
    mism = []

    def cmp_group(label, track_list, new_of, old_of, tol=TOL):
        n = m = e = 0
        for t in track_list:
            a, b = new_of(t), old_of(t)
            if a is None or b is None:
                mism.append((label, t, "missing row"))
                n += 1
                continue
            n += 1
            ok = same(a, b, tol)
            m += int(ok)
            e += int(exact(a, b))
            if not ok:
                mism.append((label, t, f"new valid={a['valid']} reason={a['reason']} lap2={a['lap2']}; stored valid={b['valid']} reason={b['reason']} lap2={b['lap2']}"))
        vr.append((label, n, m, e))

    A = grp_tracks["AUX-TRAINED"]
    H = grp_tracks["AUX-HELDOUT"]
    cmp_group("AUX-TRAINED, ramp 150 m, native vs legality_ramp.json", A, lambda t: T.get((t, 150.0, "native")), lambda t: lr.get(t))
    cmp_group("AUX-HELDOUT, ramp 150 m, native vs legality_retry.json", H, lambda t: T.get((t, 150.0, "native")), lambda t: lt.get(t))
    LEG0 = jl("data_aux/teacher/legality.json")
    cmp_group("AUX-TRAINED, ramp 0, native vs legality.json", A, lambda t: T.get((t, 0.0, "native")), lambda t: LEG0.get(t))
    # real tracks with a plan: one-decimal lap times of the report (ramp 0, native)
    rep = {t: {"valid": True, "reason": None, "lap2": v} for t, v in REPORT_TEACHER.items()}
    cmp_group("HEAVY + POOL-PLAN-UNUSED, ramp 0, native vs report/rg_phaseB_v2.md L34-L43 (one decimal, tolerance 0.05 s)",
              grp_tracks["HEAVY"] + grp_tracks["POOL-PLAN-UNUSED"], lambda t: T.get((t, 0.0, "native")), lambda t: rep.get(t), TOL_REPORT)
    # reference controller
    ref25 = {}
    for t in REAL21:
        f = glob.glob(str(ROOT / f"results_v2/final/ref25/runs/reference/{t}/*.standard.json"))
        if len(f) == 1:
            s = json.loads(Path(f[0]).read_text())["standard"]
            ref25[t] = {"valid": s["valid"], "reason": s["reason"], "lap2": s["lap2"]}
    real_tracks = [t for g in ("HEAVY", "POOL-NOPLAN", "POOL-PLAN-UNUSED", "VAL") for t in grp_tracks[g]]
    cmp_group("reference controller, 21 real tracks vs results_v2/final/ref25", real_tracks, lambda t: R.get(t), lambda t: ref25.get(t))
    rt = {x["track"]: {"valid": x["valid"], "reason": x["reason"], "lap2": x["lap2_s"]} for x in jl("data_aux/ref_trials.json") if x["kind"] == "aux"}
    cmp_group("reference controller, auxiliary tracks in data_aux/ref_trials.json", [t for t in A + H if t in rt], lambda t: R.get(t), lambda t: rt.get(t))
    w(table(["comparison", "tracks", "match", "exact"], vr))
    w(f"\nRows compared {sum(x[1] for x in vr)}, match {sum(x[2] for x in vr)}, exact {sum(x[3] for x in vr)}, not matching {len(mism)}.\n")
    for m_ in mism[:60]:
        w(f"- not matching: {m_[0]}: {m_[1]}: {m_[2]}")
    if mism:
        w("")

    def valid(t, cfg):
        return bool(T[(t, cfg[0], cfg[1])]["valid"])

    w("## Tracks completed by the teacher\n")
    w("A track is completed if the evaluation is valid (two laps, car on the track, speed at or above 5 m/s). Wilson 95 % intervals. Main configuration: "
      "launch ramp 150 m (the setting used for training) with `iface`, the command path of a network that reproduced the teacher's commands exactly "
      "(conversion to a normalised action, the student's range and rate limiter, the student's gearbox). The other configurations are reported next to "
      "it: `gearbox` keeps the teacher's (delta, Fx) and uses the student's gearbox only, `native` is the teacher's own gear and no rate limiter "
      "(the earlier legality check), ramp 0 is the teacher without the launch ramp.\n")
    rws = []
    for g in TEACHER_GROUPS:
        row = [g]
        for cfg in CONFIGS:
            n = len(grp_tracks[g])
            row.append(ci(sum(valid(t, cfg) for t in grp_tracks[g]), n))
        rws.append(row)
    w(table(["group"] + [f"ramp {int(c[0])} m, {c[1]}" + (" (main)" if c == MAIN else "") for c in CONFIGS], rws))
    w("")
    for cfg in CONFIGS:
        w(f"- {'ramp ' + str(int(cfg[0])) + ' m, ' + cfg[1]}: {CMD_DESC[cfg[1]]}.")
    w("")
    w("### Teacher evaluations that did not end valid\n")
    w("Per configuration and group: counts by failure reason; the tracks are listed when there are at most 12.\n")
    rws = []
    for cfg in CONFIGS:
        for g in TEACHER_GROUPS:
            bad = [T[(t, cfg[0], cfg[1])] for t in grp_tracks[g] if not valid(t, cfg)]
            if bad:
                cnt = {}
                for r in bad:
                    cnt[r["reason"]] = cnt.get(r["reason"], 0) + 1
                names = ", ".join(f"{r['track']} ({r['reason']}, s_end/L {r['s_end'] / r['track_length']:.3f})" for r in bad) if len(bad) <= 12 else "-"
                rws.append((f"ramp {int(cfg[0])} m, {cfg[1]}", g, len(bad), ", ".join(f"{k}: {v}" for k, v in sorted(cnt.items())), names))
    w(table(["configuration", "group", "not valid", "reasons", "tracks"], rws) if rws else "No teacher evaluation ended invalid in any configuration.")
    w("")

    w("## Teacher lap times\n")
    w("Second-lap time of the valid teacher evaluations in the main configuration, and the ratio to the reference controller's second lap on the same "
      "track (the reference controller is the one of `train.reference_times`). Quantiles by linear interpolation.\n")
    rws = []
    for g in TEACHER_GROUPS:
        xs = [T[(t, *MAIN)]["lap2"] for t in grp_tracks[g] if valid(t, MAIN)]
        rs = [T[(t, *MAIN)]["lap2"] / R[t]["lap2"] for t in grp_tracks[g] if valid(t, MAIN) and R[t]["valid"]]
        rws.append((g, len(xs), "-" if not xs else f"{min(xs):.1f} / {quantile(xs, .5):.1f} / {max(xs):.1f}",
                    len(rs), "-" if not rs else f"{min(rs):.3f} / {quantile(rs, .5):.3f} / {max(rs):.3f}"))
    w(table(["group", "valid teacher laps", "lap2 s: min / median / max", "of these with a valid reference lap", "lap2 / reference lap2: min / median / max"], rws))
    w("")
    w("### The real tracks with a teacher plan, one row per track\n")
    w("`main` = ramp 150 m, `iface`. `ramp 0, native` is the earlier procedure. `ref` = reference-controller second lap. "
      "`nominal` = second lap of the nominal-plan tracker (the benchmark-method lap), as listed in `report/rg_phaseB_v2.md` L34-L36 "
      "(only three tracks; this is a one-decimal value copied from the report, not a stored result file).\n")
    rws = []

    def cell(r):
        return f"{r['lap2']:.3f}" if r["valid"] else f"invalid ({r['reason']})"

    for g in ("HEAVY", "POOL-PLAN-UNUSED"):
        for t in grp_tracks[g]:
            a, b = T[(t, *MAIN)], T[(t, 0.0, "native")]
            nom = REPORT_NOMINAL.get(t)
            gap = f"{100 * (a['lap2'] / nom - 1):+.1f} %" if (nom and a["valid"]) else "-"
            rws.append((g, t, cell(a), cell(b), cell(R[t]), "-" if nom is None else f"{nom:.1f}", gap))
    w(table(["group", "track", "main", "ramp 0, native", "ref", "nominal", "main vs nominal"], rws))
    w("")
    w("### Benchmark laps with a stored source file\n")
    w("The four validation tracks have benchmark laps in `data_aux/val_B/*.json`. They have no teacher plan, so the reference controller is "
      "shown instead (gap = reference lap2 / benchmark - 1).\n")
    rws = []
    for t in grp_tracks["VAL"]:
        b = jl(f"data_aux/val_B/{t}.json")
        if b.get("lap2_s") is not None:
            bench, note = float(b["lap2_s"]), "benchmark lap2"
        else:
            bench, note = float(b["ocp_status"].split("T_ocp=")[1].split()[0]), "optimiser-predicted lap (a prediction, not a driven lap)"
        r = R[t]
        rws.append((t, f"{bench:.3f}", note, cell(r), f"{100 * (r['lap2'] / bench - 1):+.1f} %" if r["valid"] else "-"))
    w(table(["track", "benchmark s", "source `data_aux/val_B/<track>.json`", "reference", "gap"], rws))
    w("")

    w("## Reference controller\n")
    w("The reference controller drives the same two laps on every track of the analysis. For the groups without a teacher plan this is the only "
      "controller shown; a valid evaluation means that the track can be driven from this starting condition.\n")
    rws = []
    for g in GROUPS:
        tl = grp_tracks[g]
        k = sum(1 for t in tl if R[t]["valid"])
        cnt = {}
        for t in tl:
            if not R[t]["valid"]:
                cnt[R[t]["reason"]] = cnt.get(R[t]["reason"], 0) + 1
        rws.append((g, ci(k, len(tl)), ", ".join(f"{a}: {b}" for a, b in sorted(cnt.items())) or "-"))
    w(table(["group", "completed", "reasons of the others"], rws))
    w("")
    w("### Groups without a teacher plan, one row per track\n")
    rws = []
    for g in ("POOL-NOPLAN", "VAL"):
        for t in grp_tracks[g]:
            r = R[t]
            rws.append((g, t, f"{r['track_length']:.0f}", cell(r), f"{r['s_end'] / r['track_length']:.3f}", "-" if r["min_margin"] is None else f"{r['min_margin']:.2f}"))
    w(table(["group", "track", "L m", "reference lap2 s", "s_end / L at the end", "min margin m"], rws))
    w("")

    w("## The networks on the same tracks (context only)\n")
    w("Completed tracks of the three networks driving alone, from the H = 1 rows of `studies/hold_check/run/eval_hold1.json` (identical to the stored "
      "results), next to the teacher's main configuration and the reference controller.\n")
    sd = jl("studies/hold_check/run/eval_hold1.json")["students"]
    sidx = {(r["weights_name"], r["track"]): r for r in sd}
    rws = []
    for g in GROUPS:
        tl = grp_tracks[g]
        n = len(tl)
        net = [sum(1 for t in tl if sidx[(run, t)]["valid"]) for run in STUDENT_RUNS]
        tk = str(sum(valid(t, MAIN) for t in tl)) if g in TEACHER_GROUPS else "no plan"
        rws.append((g, n, " / ".join(str(x) for x in net), tk, sum(1 for t in tl if R[t]["valid"])))
    w(table(["group", "tracks", "networks (run 0 / 1 / 2)", "teacher, main", "reference"], rws))
    w("")
    both = [t for t in A if valid(t, MAIN) and any(sidx[(run, t)]["valid"] for run in STUDENT_RUNS)]
    w(f"AUX-TRAINED tracks completed by at least one network: {len(both)} of {len(A)}; by the teacher in the main configuration: "
      f"{sum(valid(t, MAIN) for t in A)} of {len(A)}.\n")

    w("## Reading fixed in the plan, applied literally\n")
    sel = (usable == legal_ramp and set(lines) == legal_retry)
    nat150 = {g: sum(valid(t, (150.0, 'native')) for t in grp_tracks[g]) for g in ("AUX-TRAINED", "AUX-HELDOUT")}
    if sel:
        w("The auxiliary tracks were chosen as those on which this teacher, with a 150 m launch ramp, completes the two laps in the procedure of the "
          "earlier legality check (shown above: the usable list and the legal list are the same sets). The teacher's completion of these tracks under "
          "that procedure is therefore a result of the selection: " + f"AUX-TRAINED {nat150['AUX-TRAINED']} of {len(A)}, AUX-HELDOUT "
          f"{nat150['AUX-HELDOUT']} of {len(H)} in configuration `native`, ramp 150 m. The paper states that the completion of these two groups is a "
          "consequence of the selection and not a measurement of the teacher on unselected tracks. The main configuration differs from the "
          "selection check in the gear rule and in the rate limiting, and its numbers are reported as measured.")
    else:
        w("The sets of selected and legal tracks are NOT identical in the files above; the sentence about a selection effect is not written until the "
          "difference is explained.")
    w("\nEverything else (the other groups, other configurations, lap times) is described only; no threshold is set.\n")
    w("## Deviations from the plan\n")
    w("None. The plan was executed as committed.\n")
    w("## Limits known in advance (from the plan)\n")
    w("- These are in-process evaluations, not official scoring; the simulator is deterministic, so each track is evaluated once per configuration.")
    w("- The teacher is evaluated from the start line with no disturbance and no action noise. During training its labels were made on perturbed states and are "
      "the command it would give at the fifth step of the five-step hold (80 ms after the decision).")
    w("- The teacher plans of the 8 real tracks use a margin of 2.0 m, those of the auxiliary tracks a margin of 1.0 m.")
    w("- Only tracks with a plan file can be driven by the teacher.")
    print("\n".join(L))


if __name__ == "__main__":
    main()
