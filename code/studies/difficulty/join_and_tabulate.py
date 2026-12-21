#!/usr/bin/env python3
"""Join geometry metrics with completion outcomes and tabulate, following PLAN.md (A to G).

Standard library only. Reads: geometry_metrics.csv, three evaluation result files,
the reference-controller summary (edge distances), and three training logs.
Writes: results.md and tables/*.csv in this folder.

Run: python3 -B studies/difficulty/join_and_tabulate.py
The correctness check runs first; if it fails nothing is written.
"""
import csv
import json
import math
import os
import re
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
TABLES = os.path.join(HERE, "tables")
Z = 1.959964

PRIMARY = ["r_min_smooth5_m", "n_corners_R50", "w_min_m"]
SECONDARY = ["n_corners_R30", "n_corners_R100", "turn_rad_per_km", "length_m"]
RUNS = [0, 1, 2]
GROUP_ORDER = ["heavy8", "unused9", "val4", "aux_train234", "aux_heldout20"]
GROUP_LABEL = {
    "heavy8": "heavily trained real (8)",
    "unused9": "never-trained pool real (9)",
    "val4": "validation real (4)",
    "aux_train234": "lightly trained auxiliary (234)",
    "aux_heldout20": "held-back auxiliary (20)",
}
EXPECTED = {  # group -> completions in runs 0, 1, 2
    "heavy8": (6, 6, 6),
    "unused9": (0, 0, 0),
    "val4": (2, 2, 2),
    "aux_train234": (103, 108, 75),
    "aux_heldout20": (4, 4, 4),
}

TEACHER_STATUS = {
    "catalunya": "plan solved, not used in training",
    "montreal": "plan solved, not used in training",
    "hockenheim": "solver did not converge",
    "mexicocity": "solver did not converge",
    "austin": "solver did not converge",
    "nuerburgring": "solver did not converge",
    "sochi": "plan unusable (out-lap invalid)",
    "shanghai": "no record",
    "yasmarina": "no record",
}


def wilson(x, n):
    if n == 0:
        return (float("nan"), float("nan"))
    p = x / n
    z2 = Z * Z
    denom = 1 + z2 / n
    centre = (p + z2 / (2 * n)) / denom
    half = Z * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def pct(v):
    return "n/a" if v != v else "%.1f" % (100 * v)


def cell(x, n):
    """Markdown cell: x/n (p%) [lo, hi]."""
    if n == 0:
        return "0/0"
    lo, hi = wilson(x, n)
    return "%d/%d (%s%%) [%s, %s]" % (x, n, pct(x / n), pct(lo), pct(hi))


def g4(v):
    return "%.4g" % v


def read_csv(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def write_csv(name, header, rows):
    os.makedirs(TABLES, exist_ok=True)
    with open(os.path.join(TABLES, name), "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def md_table(header, rows):
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(c) for c in r) + " |")
    return "\n".join(out)


# ---------------------------------------------------------------- load
def load_geometry():
    rows = read_csv(os.path.join(HERE, "geometry_metrics.csv"))
    geo = {}
    for r in rows:
        for k in PRIMARY + SECONDARY:
            r[k] = float(r[k])
        assert r["track"] not in geo
        geo[r["track"]] = r
    return geo


def load_outcomes(geo):
    """outcome[track][run] = 1/0. Exactly one row per track and run is required."""
    out = {t: {} for t in geo}
    dup = []

    def put(track, run, valid):
        if track not in geo:
            return
        if run in out[track]:
            dup.append((track, run))
        out[track][run] = 1 if valid else 0

    def real(path, kinds):
        d = json.load(open(os.path.join(ROOT, path)))
        for r in d["students"]:
            if r["kind"] in kinds and r["mode"] == "student":
                put(r["track"], kinds[r["kind"]], r["valid"])

    real("studies/rg2_eval/run/eval_w8.json", {"w8_alone": 0})
    real("studies/rg2_eval/run/eval_r10a.json", {"w8s1_alone": 1, "w8s2_alone": 2})
    d = json.load(open(os.path.join(ROOT, "studies/aux_eval/run/eval_aux_alone.json")))
    wmap = {"s0": 0, "s1": 1, "s2": 2}
    for r in d["students"]:
        put(r["track"], wmap[r["weights_name"]], r["valid"])
    return out, dup


def load_edge_margins(geo):
    """Reference controller min_margin for the real tracks in the geometry file only."""
    text = open(os.path.join(ROOT, "report/g1_summary_v2.md"), encoding="utf-8").read()
    res = {}
    for m in re.finditer(r"track=(\w+) \| method=reference \| valid=(\w+) \|.*?min_margin=([\d.]+) m", text):
        t = m.group(1)
        if t in geo and geo[t]["source"] == "real":
            assert m.group(2) == "True"
            res[t] = float(m.group(3))
    return res


def load_train_logs():
    res = []
    for d in ["v_w8", "v_w8_s1", "v_w8_s2"]:
        rows = [json.loads(l) for l in open(os.path.join(ROOT, "studies/rg2_eval/run/%s/train_log.jsonl" % d)) if l.strip()]
        res.append([(r["stage"], r["sel_student_valid"]) for r in rows])
    return res


# ---------------------------------------------------------------- analysis helpers
def thirds(tracks, metric, geo):
    """Rank ascending by metric, ties by track name; split into 3 equal parts."""
    order = sorted(tracks, key=lambda t: (geo[t][metric], t))
    k = len(order) // 3
    assert k * 3 == len(order)
    return [order[:k], order[k:2 * k], order[2 * k:]]


def count(tracks, run, outc):
    return sum(outc[t][run] for t in tracks)


def main():
    geo = load_geometry()
    outc, dup = load_outcomes(geo)

    # ------------------------------------------------ correctness check
    problems = []
    if len(geo) != 275:
        problems.append("geometry rows: %d" % len(geo))
    if dup:
        problems.append("duplicate outcome rows: %s" % dup[:5])
    missing = [(t, r) for t in geo for r in RUNS if r not in outc[t]]
    if missing:
        problems.append("missing outcome rows: %d, e.g. %s" % (len(missing), missing[:5]))
    members = {g: sorted(t for t in geo if geo[t]["group"] == g) for g in GROUP_ORDER}
    if sum(len(v) for v in members.values()) != 275:
        problems.append("group sizes do not sum to 275")
    if not missing:
        for g in GROUP_ORDER:
            got = tuple(count(members[g], r, outc) for r in RUNS)
            print("check %-14s n=%3d  completions %s  expected %s" % (g, len(members[g]), got, EXPECTED[g]))
            if got != EXPECTED[g]:
                problems.append("%s completions %s != %s" % (g, got, EXPECTED[g]))
    if problems:
        print("CORRECTNESS CHECK FAILED; nothing written:")
        for p in problems:
            print("  -", p)
        sys.exit(1)
    print("correctness check passed")

    edge = load_edge_margins(geo)
    assert len(edge) == 21, len(edge)
    logs = load_train_logs()

    md = []
    emit = md.append

    # ------------------------------------------------ track_level.csv
    tl = []
    for t in sorted(geo):
        g = geo[t]
        tl.append([t, g["group"], g["source"], g["r_min_smooth5_m"], g["n_corners_R50"], g["w_min_m"]]
                  + [outc[t][r] for r in RUNS])
    write_csv("track_level.csv",
              ["track", "group", "source"] + PRIMARY + ["run0_complete", "run1_complete", "run2_complete"], tl)

    # ------------------------------------------------ A
    emit("# Track geometry and completion: results\n")
    emit("Analysis plan: `PLAN.md`, commit 0001ec34 (2026-11-30 22:57:08), committed before the geometry metrics were joined with any completion outcome. "
         "This document is the result of that plan. It is a post-hoc, descriptive analysis; it tests no goal of the project and makes no causal claim. "
         "Every table in the plan (A to G) is reported below, in the plan's order. Tracks are the unit; the three training runs use the same tracks and are shown side by side, never pooled. "
         "Intervals are Wilson 95% intervals (z = 1.959964), written as percentages. "
         "A track counts as completed when the network driving alone gave a valid two-lap evaluation.\n")
    emit("Per-track data for plotting: `tables/track_level.csv`. All other tables are in `tables/` as CSV.\n")

    emit("## A. Geometry metrics by group\n")
    emit("Median, minimum and maximum of each metric within each track group (unit: track; no outcome involved). "
         "The lightly trained group is also listed split by track source, because source and geometry are entangled.\n")
    a_groups = [(g, GROUP_LABEL[g], members[g]) for g in GROUP_ORDER]
    for src in ("generated", "map"):
        a_groups.insert(4 if src == "generated" else 5,
                        ("aux_train234:" + src, "  of which %s (%d)" % (src, sum(1 for t in members["aux_train234"] if geo[t]["source"] == src)),
                         [t for t in members["aux_train234"] if geo[t]["source"] == src]))
    a_rows_csv, a_rows_md = [], []
    for key, label, tr in a_groups:
        for m in PRIMARY + SECONDARY:
            vals = [geo[t][m] for t in tr]
            a_rows_csv.append([key, len(tr), m, statistics.median(vals), min(vals), max(vals)])
    write_csv("A_group_metrics.csv", ["group", "n_tracks", "metric", "median", "min", "max"], a_rows_csv)
    hdr = ["Group (n)"] + ["%s: median [min, max]" % m for m in PRIMARY + SECONDARY]
    for key, label, tr in a_groups:
        row = [label.strip() if not label.startswith("  ") else label.strip()]
        for m in PRIMARY + SECONDARY:
            vals = [geo[t][m] for t in tr]
            row.append("%s [%s, %s]" % (g4(statistics.median(vals)), g4(min(vals)), g4(max(vals))))
        a_rows_md.append(row)
    emit(md_table(hdr, a_rows_md))
    emit("")
    emit("Note: for the auxiliary tracks `w_min_m` is a design value (about 12 m) and barely varies.\n")

    # ------------------------------------------------ B
    emit("## B. Thirds within the lightly trained auxiliary tracks\n")
    emit("Unit: track. The 234 lightly trained tracks are ranked by the metric (ascending, ties broken by track name) and cut into thirds of 78 "
         "(third 1 = lowest metric values, third 3 = highest). For the two primary metrics the same split is repeated inside the 108 generated tracks "
         "(thirds of 36) and the 126 map-data tracks (thirds of 42). For `r_min_smooth5_m` a low value means a tighter corner; for the other metrics a high value means more corners or more turning. "
         "Each cell is completed/size (proportion) [Wilson 95% interval], per training run. The secondary metrics are reported for the 234 tracks only, as a check.\n")
    train234 = members["aux_train234"]
    scopes = [("all234", train234),
              ("generated108", [t for t in train234 if geo[t]["source"] == "generated"]),
              ("map126", [t for t in train234 if geo[t]["source"] == "map"])]
    assert len(scopes[1][1]) == 108 and len(scopes[2][1]) == 126
    for mi, m in enumerate(PRIMARY[:2] + SECONDARY):
        is_primary = m in PRIMARY
        use_scopes = scopes if is_primary else scopes[:1]
        csv_rows, md_rows = [], []
        for sname, tr in use_scopes:
            parts = thirds(tr, m, geo)
            for i, part in enumerate(parts):
                vals = [geo[t][m] for t in part]
                mdrow = ["%s, third %d" % (sname, i + 1), len(part), "%s to %s" % (g4(min(vals)), g4(max(vals)))]
                for r in RUNS:
                    x = count(part, r, outc)
                    lo, hi = wilson(x, len(part))
                    csv_rows.append([sname, i + 1, len(part), min(vals), max(vals), r, x, x / len(part), lo, hi])
                    mdrow.append(cell(x, len(part)))
                md_rows.append(mdrow)
        write_csv("B_thirds_%s.csv" % m,
                  ["scope", "third", "n", "metric_min", "metric_max", "run", "completed", "proportion", "wilson_lo", "wilson_hi"], csv_rows)
        emit("### B%d. Thirds by `%s`%s\n" % (mi + 1, m, "" if is_primary else " (secondary, check)"))
        emit(md_table(["Scope, third", "n", "Metric range in third", "Run 0", "Run 1", "Run 2"], md_rows))
        emit("")
    emit("Ties: `n_corners_R50`, `n_corners_R30` and `n_corners_R100` are small integers, so many tracks share a value; the ranking by track name "
         "therefore separates tracks with identical metric values into different thirds. The metric range columns show where the cuts fall.\n")

    # ------------------------------------------------ C
    emit("## C. Geometry-matched auxiliary subsets\n")
    emit("Unit: track. Subset of the 234 lightly trained tracks whose `r_min_smooth5_m` and `n_corners_R50` both lie inside (inclusive of the end points) "
         "the range spanned by (i) the 8 heavily trained real tracks and (ii) the 9 never-trained pool real tracks. Width cannot be matched: every auxiliary track "
         "is at least 12 m wide and most real tracks are narrower.\n")
    c_rows_csv, c_rows_md, c_members = [], [], []
    ranges_md = []
    for label, grp in (("(i) range of the 8 heavily trained real tracks", "heavy8"),
                       ("(ii) range of the 9 never-trained pool real tracks", "unused9")):
        rng = {m: (min(geo[t][m] for t in members[grp]), max(geo[t][m] for t in members[grp])) for m in PRIMARY[:2]}
        sub = [t for t in train234 if all(rng[m][0] <= geo[t][m] <= rng[m][1] for m in PRIMARY[:2])]
        ranges_md.append("%s: `r_min_smooth5_m` in [%s, %s], `n_corners_R50` in [%d, %d]" % (
            label, g4(rng["r_min_smooth5_m"][0]), g4(rng["r_min_smooth5_m"][1]), rng["n_corners_R50"][0], rng["n_corners_R50"][1]))
        mdrow = [label, len(sub)]
        for r in RUNS:
            x = count(sub, r, outc)
            lo, hi = wilson(x, len(sub))
            c_rows_csv.append([grp, len(sub), r, x, (x / len(sub)) if sub else float("nan"), lo, hi])
            mdrow.append(cell(x, len(sub)))
        for t in sub:
            c_members.append([grp, t, geo[t]["source"]] + [outc[t][r] for r in RUNS])
        nsrc = {s: sum(1 for t in sub if geo[t]["source"] == s) for s in ("generated", "map")}
        mdrow.append("%d generated, %d map" % (nsrc["generated"], nsrc["map"]))
        c_rows_md.append(mdrow)
    write_csv("C_matched_subsets.csv", ["range_from", "subset_size", "run", "completed", "proportion", "wilson_lo", "wilson_hi"], c_rows_csv)
    write_csv("C_subset_members.csv", ["range_from", "track", "source", "run0_complete", "run1_complete", "run2_complete"], c_members)
    for s in ranges_md:
        emit("- " + s)
    emit("")
    emit(md_table(["Subset", "Size", "Run 0", "Run 1", "Run 2", "Composition"], c_rows_md))
    emit("")

    # ------------------------------------------------ D
    emit("## D. Real tracks\n")
    emit("Unit: track (21 real tracks). Columns: group; the three primary metrics; the reference controller's smallest distance to the track edge in a valid evaluation "
         "(a difficulty proxy that does not come from the network); the teacher's status for the track; completion by the network alone in runs 0, 1, 2 (1 = completed).\n")
    real_order = [t for g in ("heavy8", "unused9", "val4") for t in members[g]]
    d_csv, d_md = [], []
    for t in real_order:
        g = geo[t]
        if g["group"] == "heavy8":
            ts = "taught: teacher plan, used in training"
        elif g["group"] == "val4":
            ts = "no teacher plan"
        else:
            ts = TEACHER_STATUS[t]
        row = [t, g["group"], g["r_min_smooth5_m"], g["n_corners_R50"], g["w_min_m"], edge[t], ts] + [outc[t][r] for r in RUNS]
        d_csv.append(row)
        d_md.append([t, g["group"], g4(g["r_min_smooth5_m"]), int(g["n_corners_R50"]), g4(g["w_min_m"]), "%.2f" % edge[t], ts] + [outc[t][r] for r in RUNS])
    write_csv("D_real_tracks.csv",
              ["track", "group"] + PRIMARY + ["ref_min_edge_distance_m", "teacher_status", "run0_complete", "run1_complete", "run2_complete"], d_csv)
    emit(md_table(["Track", "Group", "r_min_smooth5_m", "n_corners_R50", "w_min_m", "Ref. min edge dist. (m)", "Teacher status", "Run 0", "Run 1", "Run 2"], d_md))
    emit("")

    hr = {m: (min(geo[t][m] for t in members["heavy8"]), max(geo[t][m] for t in members["heavy8"])) for m in PRIMARY}
    emit("Range of the 8 heavily trained tracks (inclusive): " + "; ".join(
        "`%s` in [%s, %s]" % (m, g4(hr[m][0]), g4(hr[m][1])) for m in PRIMARY) + ".\n")
    inside = {}
    flag_rows_csv, flag_rows_md = [], []
    for t in members["unused9"]:
        flags = [hr[m][0] <= geo[t][m] <= hr[m][1] for m in PRIMARY]
        inside[t] = all(flags)
        anyc = int(any(outc[t][r] for r in RUNS))
        flag_rows_csv.append([t] + [int(f) for f in flags] + [int(inside[t]), anyc])
        flag_rows_md.append([t] + ["yes" if f else "no" for f in flags] + ["yes" if inside[t] else "no", anyc])
    write_csv("D_pool_inside_range_flags.csv",
              ["track"] + ["inside_" + m for m in PRIMARY] + ["inside_all_three", "completed_any_run"], flag_rows_csv)
    emit("Never-trained pool tracks against that range, one row per track:\n")
    emit(md_table(["Track"] + ["Inside on %s" % m for m in PRIMARY] + ["Inside on all three", "Completed in any run (1/0)"], flag_rows_md))
    emit("")

    count_csv, count_md = [], []
    subsets = [("never-trained pool tracks (9)", members["unused9"]),
               ("pool tracks the teacher solved (catalunya, montreal)", ["catalunya", "montreal"])]
    for label, tr in subsets:
        ins = [t for t in tr if inside[t]]
        anyx = sum(1 for t in ins if any(outc[t][r] for r in RUNS))
        per = [count(ins, r, outc) for r in RUNS]
        count_csv.append([label, len(tr), len(ins), anyx] + per)
        count_md.append([label, len(tr), "%d of %d" % (len(ins), len(tr)), "%d of %d" % (anyx, len(ins))]
                        + [cell(p, len(ins)) for p in per])
    write_csv("D_counts.csv", ["subset", "n_tracks", "n_inside_range_all_three", "n_inside_completed_any_run",
                              "inside_completed_run0", "inside_completed_run1", "inside_completed_run2"], count_csv)
    emit("The two derived counts (the intervals apply to the tracks inside the range):\n")
    emit(md_table(["Subset", "Tracks", "Inside the heavy group's range on all three metrics", "Of those, completed in any run",
                   "Run 0", "Run 1", "Run 2"], count_md))
    emit("")

    # ------------------------------------------------ E
    emit("## E. Completion by group, with intervals\n")
    emit("Unit: track. Completion of the network alone, per group and run, with Wilson 95% intervals (the group totals of the paper's Table 1). "
         "The test group is included as 0 of 4 in each run; its data files were not used in this analysis. "
         "The three runs share the same tracks and are not independent samples of tracks.\n")
    e_csv, e_md = [], []
    for g in GROUP_ORDER:
        mdrow = [GROUP_LABEL[g], len(members[g])]
        for r in RUNS:
            x = count(members[g], r, outc)
            lo, hi = wilson(x, len(members[g]))
            e_csv.append([g, len(members[g]), r, x, x / len(members[g]), lo, hi])
            mdrow.append(cell(x, len(members[g])))
        e_md.append(mdrow)
    mdrow = ["test real (4)", 4]
    for r in RUNS:
        lo, hi = wilson(0, 4)
        e_csv.append(["test4", 4, r, 0, 0.0, lo, hi])
        mdrow.append(cell(0, 4))
    e_md.append(mdrow)
    write_csv("E_group_totals.csv", ["group", "n", "run", "completed", "proportion", "wilson_lo", "wilson_hi"], e_csv)
    emit(md_table(["Group", "n", "Run 0", "Run 1", "Run 2"], e_md))
    emit("")

    # ------------------------------------------------ F
    emit("## F. Threshold sensitivity of the earlier auxiliary diagnostic\n")
    emit("The diagnostic's rule (`studies/aux_eval/PREREG.md`): with A the completed fraction on the lightly trained auxiliary tracks, "
         "A at or above the upper threshold in all three runs reads as reading 1; A at or below the lower threshold in all three runs reads as reading 2; anything else is 'mixed'. "
         "Original thresholds: 60% and 20%. Unit: the 234 tracks; fractions per run below.\n")
    fr = [count(train234, r, outc) / len(train234) for r in RUNS]
    fmin, fmax = min(fr), max(fr)
    x_min = min(count(train234, r, outc) for r in RUNS)
    x_max = max(count(train234, r, outc) for r in RUNS)
    emit(md_table(["Run", "Completed / 234", "Fraction (%)"],
                  [[r, "%d/234" % count(train234, r, outc), pct(fr[r])] for r in RUNS]))
    emit("")
    emit("The verdict is 'mixed' if and only if both conditions hold, and the two conditions do not depend on each other:\n")
    emit("- upper threshold strictly greater than the smallest of the three fractions: greater than %d/234 = %s%% (so any upper threshold from just above %s%% up to 100%%; the original 60%% is %s percentage points above it);" % (
        x_min, pct(fmin), pct(fmin), "%.1f" % (60 - 100 * fmin)))
    emit("- lower threshold strictly smaller than the largest of the three fractions: less than %d/234 = %s%% (so any lower threshold from 0%% up to just below %s%%; the original 20%% is %s percentage points below it)." % (
        x_max, pct(fmax), pct(fmax), "%.1f" % (100 * fmax - 20)))
    emit("")
    emit("The three fractions lie between the original thresholds (all above 20%% and all below 60%%). If the upper threshold were at or below %s%%, "
         "or the lower threshold at or above %s%%, the rule would return a non-mixed verdict. These ranges are exact for the counts; they do not account for sampling uncertainty (see E).\n" % (pct(fmin), pct(fmax)))
    write_csv("F_threshold_sensitivity.csv",
              ["quantity", "value"],
              [["completed_run0", count(train234, 0, outc)], ["completed_run1", count(train234, 1, outc)],
               ["completed_run2", count(train234, 2, outc)], ["n", len(train234)],
               ["fraction_min", fmin], ["fraction_max", fmax],
               ["original_upper", 0.6], ["original_lower", 0.2],
               ["mixed_if_upper_strictly_greater_than", fmin], ["mixed_if_lower_strictly_less_than", fmax],
               ["upper_margin_pct_points", 60 - 100 * fmin], ["lower_margin_pct_points", 100 * fmax - 20]])

    # ------------------------------------------------ G
    emit("## G. Valid validation tracks during training\n")
    emit("Unit: the 4 validation tracks, evaluated after the copying round (round 0, imitation only) and after each of the 8 correction rounds, "
         "taken from the existing training logs (`sel_student_valid`; network alone). Counts out of 4; no new run.\n")
    g_csv, g_md = [], []
    for i in range(9):
        stage = logs[0][i][0]
        for l in logs:
            assert l[i][0] == stage
        row = [i, "copying only" if stage == "bc" else "correction round %d" % i] + [logs[k][i][1] for k in range(3)]
        g_csv.append([i, stage] + [logs[k][i][1] for k in range(3)])
        g_md.append(row)
    write_csv("G_validation_valid_by_round.csv", ["round", "stage", "run0_valid_of_4", "run1_valid_of_4", "run2_valid_of_4"], g_csv)
    emit(md_table(["Round", "Stage", "Run 0", "Run 1", "Run 2"], g_md))
    emit("")

    # ------------------------------------------------ limits
    emit("## Limits known in advance (from the plan)\n")
    emit("- Geometry is not difficulty. The metrics ignore speed, elevation and the car model.")
    emit("- Auxiliary tracks are smoother by construction (map-data centre lines were smoothed; generated tracks are built from straights, transition curves and arcs) "
         "and at least 12 m wide, so their metrics are not on the same footing as those of real tracks.")
    emit("- The auxiliary lists contain only tracks the teacher could solve.")
    emit("- The real groups hold 8, 9 and 4 tracks. Nothing about them can be more than a count.")
    emit("- The plan was written knowing the outcomes in aggregate and per track.")
    emit("- The three training runs share the same tracks; the three columns are three runs on one set of tracks, not three independent samples.")
    emit("")

    with open(os.path.join(HERE, "results.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    print("wrote results.md and tables/")


if __name__ == "__main__":
    main()
