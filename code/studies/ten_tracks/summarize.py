"""Tables and the reading for studies/ten_tracks/results.md.

    .venv/bin/python -B studies/ten_tracks/summarize.py [--run-dir DIR] > studies/ten_tracks/results.md
    .venv/bin/python -B studies/ten_tracks/summarize.py --selftest          tests the reading rule on invented numbers and checks the texts against PLAN.md (no files of a run are read)

Reads the three runs `run/ten_s<seed>/` and their evaluations (`evalrounds_ten_s*.json`, `selection_ten_s*.json`, `evalfull_ten_s*.json`), the stored results of the original network
(`studies/failure_location/run/eval_location.json`: the three checkpoints of the paper at every control step; `studies/consistent_rate/run/evalrounds_A_s*.json`: the original training run
again, nine versions, hold 1 and hold 5), the teacher's result (`studies/teacher_ceiling/run/eval_teacher.json`) and the benchmark laps in `data_aux/val_B`.  Nothing is dropped: every
evaluation row is counted.  The rule at the end is the one fixed in PLAN.md ("Reading rule"); the numbers 2, 1, 2 and 4 are written there and here.
"""
import argparse
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
Z = 1.959964
NEW2 = ["catalunya", "montreal"]
REST7 = ["austin", "hockenheim", "mexicocity", "nuerburgring", "shanghai", "sochi", "yasmarina"]
HEAVY8 = ["brandshatch", "melbourne", "oschersleben", "sakhir", "saopaulo", "sepang", "spielberg", "zandvoort"]
VALTR = ["ims", "norisring", "silverstone", "moscowraceway"]
GROUPS = ["HEAVY", "NEW2", "REST7", "VAL", "AUX-TRAINED", "AUX-HELDOUT"]
GROUP_NAME = {"HEAVY": "8 original heavily trained", "NEW2": "catalunya, montreal", "REST7": "other 7 unused real", "VAL": "4 validation", "AUX-TRAINED": "234 lightly trained", "AUX-HELDOUT": "20 held-back"}
TAGS = ["bc"] + [f"dagger{k}" for k in range(1, 9)]
SEEDS = (0, 1, 2)
# PLAN.md, "Reading rule": the thresholds have no derivation and are fixed before any run
EACH_MIN = 2               # outcome T: each of the two tracks completed in at least this many of the 3 seeds
TOTAL_MAX_F = 1            # outcome F: at most this many of the 6 evaluations completed
REST7_MORE = 2             # trigger D(b): this many more of the other 7 unused real tracks than the paper's network of the same seed, in at least two seeds
STORED_REST7 = 0           # the stored result of the network of the paper on the other 7 unused real tracks, per seed (both kinds of version): 0 of 7
STORED_NEW2 = 0            # the stored result of the paper's network on catalunya and montreal, per seed (chosen version and last-round version, every control step): 0 of 2
TEACHER_NEW2 = 2           # the teacher completes both

# The sentences below are copied verbatim into PLAN.md ("What the paper may say"); `--selftest` checks that every one of them is there.  {name} are filled in from the runs.
TEXTS = {
    "common": "In outcomes T, F and M the paper may report, for catalunya and montreal separately and for each seed, whether the last-round version completes the track, next to the stored result of the network of the paper (0 of 2 in each of the three runs, 0 of 6 in all) and the teacher (2 of 2). The conclusion reaches these two tracks only. They are two of the nine unused real tracks and the only two for which the teacher's solver found a usable plan, so they may be among the easier of the nine (limit 2); the other seven are not taught here. The paper may not say anything about the other seven, may not say that the unused real tracks as a group would be completed if taught, may not say anything about the test tracks (not evaluated), may not say that the goal is reached (the strict goal is read separately), and may not generalise beyond three seeds, the V-w8 recipe and these tracks.",
    "T": "Outcome T. The two tracks were completed once they were taught in this recipe: the last-round version completes catalunya in {n_cat} of 3 seeds and montreal in {n_mon} of 3 seeds, {N} of 6 evaluations against 0 of 6 for the network of the paper (the chosen version completes {n_chosen} of 6; this count is listed only and enters no reading). The paper may say: when these two tracks are among the heavily trained tracks, the last-round version completes them (in at least two of three seeds each); the failure of the original network on these two tracks did not persist once they were taught in this recipe, which is consistent with the tracks not having been taught as the reason for that failure. It may add that the eight original heavily trained tracks were completed in {heavy} of 24 evaluations by the same versions. The paper may not say that the failures on the other seven unused real tracks have the same cause, that these two tracks were as hard as the other seven, that the network generalises or does not generalise, or that being taught is the only thing that matters.",
    "F": "Outcome F. Teaching the two tracks did not make the last-round version complete them in this recipe: it completes catalunya in {n_cat} of 3 seeds and montreal in {n_mon} of 3 seeds, {N} of 6 evaluations (at most 1; the chosen version completes {n_chosen} of 6, listed only, entering no reading). The paper may say: these two tracks are still not completed by the last-round version when they are taught in this recipe. It may add that the eight original heavily trained tracks were completed in {heavy} of 24 evaluations by the same versions. The paper may not say that generalisation is not a problem, that the failure on the other seven unused real tracks has another cause, or why the taught tracks fail (the share of each heavily trained track fell from 6.25 to 5 percent, and the labels are the original ones; limits 1 and 3); it may not say anything about the other seven.",
    "M": "Outcome M. The seeds or the two tracks disagree: the last-round version completes catalunya in {n_cat} of 3 seeds and montreal in {n_mon} of 3 seeds, {N} of 6 evaluations (the chosen version completes {n_chosen} of 6, listed only, entering no reading). The paper reports the counts next to the 0 of 6 of the network of the paper and draws no conclusion on whether teaching the tracks is enough. It may say that the count rose from 0 of 6 to {N} of 6 and that this is below what the plan fixed for the statement that taught tracks are completed (at least two seeds on each track).",
    "D": "Outcome D. Nothing is written in the paper until the author has decided; the rule draws no conclusion. The triggers are listed in the results.",
    "none": "No reading. A validity check failed, a seed is missing, an evaluation row is an error row, or a stored number the rule relies on is not the one the plan fixed, so the rule is not applied. The results of these runs are not reported in the paper as a result; the failed check and its output are reported in the results file, and nothing is concluded.",
}


# ---------------------------------------------------------------------------------------------- the rule
def classify(cat, mon):
    """cat, mon: seed -> 1 if the last-round version completes the track, else 0 (three seeds each).  Returns the counts and the outcome letter T, F or M.  Integer arithmetic only."""
    n_cat, n_mon = sum(int(v) for v in cat.values()), sum(int(v) for v in mon.values())
    total = n_cat + n_mon
    if n_cat >= EACH_MIN and n_mon >= EACH_MIN:
        out = "T"
    elif total <= TOTAL_MAX_F:
        out = "F"
    else:
        out = "M"
    return {"n_cat": n_cat, "n_mon": n_mon, "N": total, "outcome": out}


def rest7_trigger(new, stored, more=REST7_MORE):
    """new, stored: seed -> number of the other 7 unused real tracks completed (one version type, e.g. the last round) by the new run and by the network of the paper.
    True if at least two seeds have new - stored >= more."""
    return sum(1 for s in new if new[s] - stored[s] >= more) >= 2


def reading(res, decision, gate=()):
    """res: classify result (or None).  decision: list of strings (decision triggers).  gate: reasons for "No reading".  Order: No reading, then D, then the outcome letter.
    Returns (letter, text, with_common): the text "common" belongs to T, F and M only."""
    if gate or res is None:
        return "none", TEXTS["none"], False
    if decision:
        return "D", TEXTS["D"], False
    return res["outcome"], TEXTS[res["outcome"]], True


def rest7_baseline_ok(old):
    """old: seed -> number of the other 7 unused real tracks completed by the stored network of the paper (one kind of version).  The plan fixes 0 in every seed."""
    return all(v == STORED_REST7 for v in old.values())


def render(text, **kw):
    for k, v in kw.items():
        text = text.replace("{" + k + "}", str(v))
    return text


def selftest():
    ok = True

    def chk(name, got, want):
        nonlocal ok
        ok &= got == want
        print(f"{'ok  ' if got == want else 'FAIL'} {name}: expected {want}, got {got}")

    def seeds(a, b, c):
        return {0: a, 1: b, 2: c}
    cases = [("both tracks in all three seeds", seeds(1, 1, 1), seeds(1, 1, 1), "T"),
             ("both tracks in exactly two seeds (boundary of T)", seeds(1, 1, 0), seeds(0, 1, 1), "T"),
             ("one track in only one seed, the other in three (4 of 6)", seeds(1, 1, 1), seeds(0, 0, 1), "M"),
             ("catalunya 3, montreal 0 (3 of 6)", seeds(1, 1, 1), seeds(0, 0, 0), "M"),
             ("two of 6, one on each track", seeds(1, 0, 0), seeds(0, 1, 0), "M"),
             ("two of 6, both on one track", seeds(1, 1, 0), seeds(0, 0, 0), "M"),
             ("one of 6 (boundary of F)", seeds(0, 0, 0), seeds(0, 1, 0), "F"),
             ("none of 6", seeds(0, 0, 0), seeds(0, 0, 0), "F"),
             ("five of 6", seeds(1, 1, 1), seeds(1, 1, 0), "T"),
             ("montreal in two seeds, catalunya in one", seeds(1, 0, 0), seeds(1, 1, 0), "M")]
    for name, c, m, want in cases:
        chk(name, classify(c, m)["outcome"], want)
    chk("a decision trigger overrides the outcome", reading(classify(seeds(1, 1, 1), seeds(1, 1, 1)), ["x"])[0], "D")
    chk("no trigger: the outcome letter is used", reading(classify(seeds(0, 0, 0), seeds(0, 0, 0)), [])[0], "F")
    chk("a failed gate gives No reading, also when a trigger fired", reading(classify(seeds(1, 1, 1), seeds(1, 1, 1)), ["x"], ["check V not run"])[0], "none")
    chk("the text common is printed for T, F, M only", [reading(classify(seeds(1, 1, 1), seeds(1, 1, 1)), [])[2], reading(classify(seeds(0, 0, 0), seeds(0, 0, 0)), [])[2], reading(classify(seeds(1, 0, 0), seeds(0, 1, 0)), [])[2],
                                                      reading(classify(seeds(1, 1, 1), seeds(1, 1, 1)), ["x"])[2], reading(classify(seeds(1, 1, 1), seeds(1, 1, 1)), [], ["g"])[2]], [True, True, True, False, False])
    chk("baseline of the other 7: 0, 0, 0 passes; 0, 1, 0 and 1, 1, 1 do not", [rest7_baseline_ok({0: 0, 1: 0, 2: 0}), rest7_baseline_ok({0: 0, 1: 1, 2: 0}), rest7_baseline_ok({0: 1, 1: 1, 2: 1})], [True, False, False])
    base = {0: 0, 1: 0, 2: 0}
    t = [rest7_trigger({0: 2, 1: 2, 2: 0}, base), rest7_trigger({0: 2, 1: 1, 2: 1}, base), rest7_trigger({0: 5, 1: 0, 2: 1}, base), rest7_trigger({0: 3, 1: 1, 2: 2}, base),
         rest7_trigger({0: 3, 1: 3, 2: 3}, {0: 1, 1: 1, 2: 1})]
    chk("trigger D(b): at least two seeds with 2 or more tracks more than the paper's network", t, [True, False, False, True, True])
    plan = (HERE / "PLAN.md").read_text()
    flat = " ".join(plan.split())
    for k, v in TEXTS.items():
        here = " ".join(render(v, n_cat="<n_cat>", n_mon="<n_mon>", N="<N>", heavy="<heavy>", n_chosen="<n_chosen>").split())
        chk(f"text '{k}' is in PLAN.md verbatim", here in flat, True)
    return 0 if ok else 1


# ---------------------------------------------------------------------------------------------- helpers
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


def table(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "|".join("---" for _ in head) + "|"]
    out += ["| " + " | ".join(str(x) for x in r) + " |" for r in rows]
    return "\n".join(out)


def jload(p):
    return json.loads(Path(p).read_text())


def txt(p):
    p = Path(p)
    return p.read_text().strip() if p.exists() else "not recorded"


def grp(r):
    """The group of an evaluation row in this analysis: the 9 unused real tracks are split into the two taught ones and the other seven."""
    if r["track"] in NEW2:
        return "NEW2"
    return "REST7" if r["group"] == "POOL-UNTAUGHT" else r["group"]


def benchmarks():
    bench = {}
    for t in VALTR:
        b = jload(ROOT / f"data_aux/val_B/{t}.json")
        bench[t] = float(b["lap2_s"]) if b.get("lap2_s") is not None else float(b["ocp_status"].split("T_ocp=")[1].split()[0])
    return bench


def count(rows, tag, group, hold=1):
    rr = [r for r in rows if (tag is None or r["tag"] == tag) and r["hold"] == hold and grp(r) == group]
    return sum(int(r["valid"]) for r in rr), len(rr)


def outcome_cell(r):
    if r["valid"]:
        return f"completed ({r['lap2']:.1f} s)"
    frac = r["s_end"] / r["track_length"] if r.get("s_end") and r.get("track_length") else float("nan")
    return f"{r['reason']} at {frac:.2f} of a lap"


def cell01(r):
    return "1" if r["valid"] else "0"


# ---------------------------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", default=str(HERE / "run"))
    ap.add_argument("--cr-run-dir", default=str(ROOT / "studies" / "consistent_rate" / "run"))
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    run, cr = Path(a.run_dir), Path(a.cr_run_dir)
    import validity_check as VC
    bench = benchmarks()
    L = []
    w = L.append
    w("# Ten heavily trained tracks: results\n")
    w("Plan: `studies/ten_tracks/PLAN.md`, committed before any run. The comparison is the stored result of the original network of the paper (the three V-w8 training runs, same seeds). "
      "Raw rows: `run/evalrounds_ten_s*.json`, `run/selection_ten_s*.json`, `run/evalfull_ten_s*.json` (275 tracks), `run/eval_repro_check.json`; training records in `run/ten_s<seed>/`. "
      "No test track was evaluated. The validation tracks took part in the choice of the chosen version, so their numbers are optimistic. "
      "In this analysis the 9 unused real tracks are shown as two groups: catalunya and montreal (taught here) and the other 7 (not taught).\n")

    # ---- load
    D = {}
    for s in SEEDS:
        f = run / f"evalfull_ten_s{s}.json"
        if f.exists() and (run / f"evalrounds_ten_s{s}.json").exists():
            D[s] = {"dir": run / f"ten_s{s}", "full": jload(f), "rounds": jload(run / f"evalrounds_ten_s{s}.json"), "sel": jload(run / f"selection_ten_s{s}.json"),
                    "log": VC.jl(run / f"ten_s{s}" / "train_log.jsonl")}
    loc = jload(ROOT / "studies/failure_location/run/eval_location.json")
    for r in loc["students"]:                                   # the file has no 'hold' field in its rows; its top-level hold is 1
        r.setdefault("hold", loc["hold"])
        r.setdefault("tag", "chosen")
    stored_rounds = {s: jload(cr / f"evalrounds_A_s{s}.json") for s in SEEDS}
    n_rows = sum(len(d["rounds"]["rows"]) + len(d["full"]["rows"]) for d in D.values())
    n_err = sum(sum(1 for r in d["rounds"]["rows"] if r.get("error")) + d["full"]["n_errors"] for d in D.values())
    w(f"Evaluation rows of the new runs: {n_rows}; error rows: {n_err}; none dropped. Runs found: " + ", ".join(f"ten{s}" for s in sorted(D)) + ".\n")

    # ---- run record
    w("## Run record\n")
    rows = []
    for d_ in ["V"] + [f"ten"]:
        for s in SEEDS:
            dd = run / f"{d_}_s{s}"
            if not dd.exists():
                continue
            st = txt(dd / "start.txt").splitlines()
            sm = jload(dd / "summary.json") if (dd / "summary.json").exists() else {}
            meta = jload(dd / "driver_meta.json") if (dd / "driver_meta.json").exists() else {}
            rows.append((f"{d_}{s}", st[0] if st else "n/a", st[1] if len(st) > 1 else "n/a", txt(dd / "exit.txt"), f"{sm.get('wall_s', float('nan')):.0f}" if sm else "n/a",
                         f"{sm.get('parent_hwm_mb', float('nan')):.0f}" if sm else "n/a", meta.get("method_sha256", "n/a")[:16], meta.get("args", {}).get("plan_dir", "n/a")))
    w(table(["run", "started", "ended", "exit", "wall s", "parent peak MB", "method_sha256", "plan folder"], rows) if rows else "No run found.")
    w("")
    cwall = [f"A{s}: {jload(cr / f'armA_s{s}' / 'summary.json')['wall_s']:.0f} s" for s in SEEDS if (cr / f"armA_s{s}" / "summary.json").exists()]
    w("Wall time of the stored original-training runs, for comparison: " + "; ".join(cwall) + ".\n")

    # ---- validity
    w("## Validity checks\n")
    res = VC.all_checks(run, cr)
    gate_reasons = []
    for k, (rows, ok) in res.items():
        w(f"**{k}**: " + ("passed" if ok else "not run" if ok is None else "NOT passed") + "\n")
        w(table(["check", "result"] if k in ("V", "E", "R") else ["run", "check", "result"], rows) + "\n")
        if ok is not True:
            gate_reasons.append(f"validity check {k} {'not run' if ok is None else 'not passed'}")
    # stored numbers the plan relies on
    st_chosen = {s: {r["track"]: r for r in loc["students"] if r["kind"] == f"s{s}"} for s in SEEDS}
    st_last = {s: {r["track"]: r for r in stored_rounds[s]["rows"] if r["tag"] == "dagger8" and r["hold"] == 1} for s in SEEDS}
    for name, src in (("chosen version (policy_alone, failure_location)", st_chosen), ("last round (armA dagger8, evalrounds_A)", st_last)):
        vals = [sum(int(src[s][t]["valid"]) for t in NEW2) for s in SEEDS]
        w(f"Stored result of the network of the paper on catalunya and montreal, {name}, every control step: {vals} of 2 per seed; the plan fixes {STORED_NEW2} in every seed.\n")
        if any(v != STORED_NEW2 for v in vals):
            gate_reasons.append(f"stored baseline ({name}) is not {STORED_NEW2}")
    teacher = [r for r in jload(ROOT / "studies/teacher_ceiling/run/eval_teacher.json")["rows"] if r["track"] in NEW2 and r["ramp"] == 150.0 and r["command"] == "iface"]
    tcount = sum(int(r["valid"]) for r in teacher)
    w(f"Teacher on catalunya and montreal (`studies/teacher_ceiling/run/eval_teacher.json`, launch ramp 150 m, command through the interface): {tcount} of {len(teacher)} completed; the plan fixes {TEACHER_NEW2}.\n")
    if tcount != TEACHER_NEW2 or len(teacher) != 2:
        gate_reasons.append(f"teacher result is {tcount} of {len(teacher)}, not {TEACHER_NEW2} of 2")
    if n_err:
        gate_reasons.append(f"{n_err} error rows in the evaluations")
    miss = [s for s in SEEDS if s not in D]
    if miss:
        gate_reasons.append(f"seeds {miss} not evaluated")

    # ---- primary
    w("## Primary result: last round (dagger8), every control step, unassisted\n")
    cat, mon, cls = {}, {}, None
    if not miss:
        rows = []
        for s in SEEDS:
            fr = {r["track"]: r for r in D[s]["full"]["rows"] if r["tag"] == D[s]["full"]["labels"]["dagger8"] and r["hold"] == 1}
            cat[s], mon[s] = int(fr["catalunya"]["valid"]), int(fr["montreal"]["valid"])
            rows.append((s, outcome_cell(fr["catalunya"]), outcome_cell(fr["montreal"]),
                         f"{cell01(st_last[s]['catalunya'])} / {cell01(st_last[s]['montreal'])}", f"{cell01(st_chosen[s]['catalunya'])} / {cell01(st_chosen[s]['montreal'])}", "1 / 1"))
        w(table(["seed", "catalunya (new run, last round)", "montreal (new run, last round)", "original network, last round (cat / mon)", "original network, chosen (cat / mon)", "teacher (cat / mon)"], rows))
        w("")
        cls = classify(cat, mon)
        w(f"Completed: catalunya {cls['n_cat']} of 3 seeds, montreal {cls['n_mon']} of 3 seeds, {cls['N']} of 6 evaluations (the network of the paper: 0 of 6; the teacher: 2 of 2).\n")
    else:
        w("Not available (a seed is missing).\n")

    # ---- context: the 8 original heavily trained tracks
    heavy_n = None
    w("## Context: the eight original heavily trained tracks and the taught tracks together\n")
    if not miss:
        rows = []
        heavy_n = 0
        for s in SEEDS:
            k, n = count(D[s]["full"]["rows"], D[s]["full"]["labels"]["dagger8"], "HEAVY")
            heavy_n += k
            ks, ns = count(stored_rounds[s]["rows"], "dagger8", "HEAVY")
            kc, nc = count(D[s]["full"]["rows"], D[s]["full"]["labels"]["chosen"], "HEAVY")
            kcs = sum(int(st_chosen[s][t]["valid"]) for t in HEAVY8)
            rows.append((s, f"{k} / {n}", f"{ks} / {ns}", f"{kc} / {nc}", f"{kcs} / 8"))
        w(table(["seed", "8 original heavy tracks, last round, new run", "same, original network (stored)", "chosen version, new run", "chosen version, original network (stored)"], rows))
        w("")
        w(f"Last round, the 8 original heavily trained tracks over the three seeds: {heavy_n} of 24 (original network, stored: " + str(sum(count(stored_rounds[s]['rows'], 'dagger8', 'HEAVY')[0] for s in SEEDS)) + " of 24). "
          f"Taught tracks in all (the 8 and catalunya, montreal), last round: {heavy_n + cls['N']} of 30.\n")
    else:
        w("Not available.\n")

    # ---- nine versions, not chosen
    w("## The nine versions of every seed (no selection): catalunya and montreal\n")
    w("Cells are `hold 1 / hold 5`; 1 = completed. Hold 1 is the evaluation of the paper (every control step); hold 5 is the way the network is trained (queried every 5 control steps, output held), shown as a description. "
      "The completions of the nine versions are counted over versions that were not chosen by any score.\n")
    if D:
        rows, tot = [], {("catalunya", 1): 0, ("montreal", 1): 0, ("catalunya", 5): 0, ("montreal", 5): 0}
        for s in sorted(D):
            rr = D[s]["rounds"]["rows"]
            for t in TAGS:
                cells = []
                for tr in NEW2:
                    c = {h: [r for r in rr if r["tag"] == t and r["hold"] == h and r["track"] == tr] for h in (1, 5)}
                    cells.append(" / ".join(cell01(c[h][0]) if c[h] else "n/a" for h in (1, 5)))
                    for h in (1, 5):
                        tot[(tr, h)] += int(bool(c[h]) and c[h][0]["valid"])
                rows.append((f"ten{s}", t) + tuple(cells) + (" / ".join(str(sum(int(r["valid"]) for r in rr if r["tag"] == t and r["hold"] == h and r["group"] == "VAL")) for h in (1, 5)),))
        w(table(["run", "version", "catalunya", "montreal", "4 validation tracks completed"], rows))
        w("")
        n_v = 9 * len(D)
        w(f"Completions of the nine versions over {len(D)} seeds ({n_v} evaluations each): catalunya {tot[('catalunya', 1)]} at hold 1 and {tot[('catalunya', 5)]} at hold 5; montreal {tot[('montreal', 1)]} at hold 1 and {tot[('montreal', 5)]} at hold 5. "
          "The stored original-training runs (arm A of `studies/consistent_rate/`, same recipe without the two tracks): 0 of 27 on each track at both holds.\n")
    else:
        w("Not available.\n")

    # ---- groups
    w("## Completed tracks by group (hold 1, every control step)\n")
    for label, title in (("dagger8", "last round (dagger8)"), ("chosen", "chosen version (the one `train.py` kept as `policy_alone.npz`)"), ("bc", "after behaviour cloning (bc)")):
        w(f"### {title}\n")
        rows = []
        for s in sorted(D):
            tag = D[s]["full"]["labels"][label]
            rows.append((f"ten{s}", tag) + tuple(ci(*count(D[s]["full"]["rows"], tag, g)) for g in GROUPS))
        if label == "chosen":
            for s in SEEDS:
                rr = [{**r, "group": r["group"]} for r in loc["students"] if r["kind"] == f"s{s}"]
                rows.append((f"original {s} (stored)", "chosen") + tuple(ci(*count(rr, None, g)) for g in GROUPS))
        w(table(["run", "version"] + [f"{GROUP_NAME[g]}" for g in GROUPS], rows) if rows else "Not available.")
        w("")
    w("The groups `catalunya, montreal` and `other 7 unused real` are the 9 unused real tracks of the paper split in two; in the new runs the first is taught, in the original runs neither is.\n")

    # ---- decision triggers
    w("## Decision triggers (strict goal, validation tracks, the other seven unused real tracks)\n")
    w("Strict goal: all four validation tracks valid and each within 5 % of its benchmark lap (absolute gap), as in `studies/consistent_rate/PLAN.md`. "
      f"Trigger D(a): a run completes all four validation tracks or reaches the strict goal with its chosen or its last-round version. "
      f"Trigger D(b): at least two seeds complete at least {REST7_MORE} more of the other 7 unused real tracks (austin, hockenheim, mexicocity, nuerburgring, shanghai, sochi, yasmarina) than the network of the paper of the same seed, version for version "
      "(chosen against the stored `policy_alone`, last round against the stored original training run at hold 1).\n")
    decision, rows = [], []
    for s in sorted(D):
        for label in ("chosen", "dagger8"):
            tag = D[s]["full"]["labels"][label]
            fr = [r for r in D[s]["full"]["rows"] if r["tag"] == tag and r["hold"] == 1]
            nv = sum(int(r["valid"]) for r in fr if r["group"] == "VAL")
            gaps = {r["track"]: r["lap2"] / bench[r["track"]] - 1 for r in fr if r["group"] == "VAL" and r["valid"]}
            strict = nv == 4 and all(abs(x) <= 0.05 for x in gaps.values())
            if nv == 4:
                decision.append(f"ten{s} {label} ({tag}) completes all four validation tracks")
            if strict:
                decision.append(f"ten{s} {label} ({tag}) reaches the strict goal")
            rows.append((f"ten{s}", f"{label} ({tag})", f"{nv} / 4", ", ".join(f"{t} {100 * gaps[t]:+.2f} %" for t in VALTR if t in gaps) or "none completed", "met" if strict else "not met"))
    w(table(["run", "version", "validation completed", "gap of the completed tracks", "strict goal"], rows) if rows else "Not available.")
    w("")
    rows = []
    if not miss:
        for label in ("chosen", "dagger8"):
            new = {s: count(D[s]["full"]["rows"], D[s]["full"]["labels"][label], "REST7")[0] for s in SEEDS}
            old = {s: (sum(int(st_chosen[s][t]["valid"]) for t in REST7) if label == "chosen" else sum(int(st_last[s][t]["valid"]) for t in REST7)) for s in SEEDS}
            if not rest7_baseline_ok(old):
                gate_reasons.append(f"stored baseline of the other 7 unused real tracks ({label}) is not {STORED_REST7} in every seed")
            trig = rest7_trigger(new, old)
            if trig:
                decision.append(f"{label}: at least two seeds complete {REST7_MORE} or more of the other 7 unused real tracks more than the network of the paper")
            rows.append((label,) + tuple(f"{old[s]} -> {new[s]} ({new[s] - old[s]:+d})" for s in SEEDS) + ("yes" if trig else "no",))
    w("Completed of the other 7 unused real tracks, original network (stored) -> new run:\n")
    w(table(["version", "seed 0", "seed 1", "seed 2", "trigger D(b)"], rows) if rows else "Not available.")
    w("")

    # ---- reading
    w("## Reading (rule of PLAN.md, applied literally)\n")
    code, text, with_common = reading(cls, decision, gate_reasons)
    n_chosen = sum(count([r for r in D[s]["full"]["rows"] if r["track"] in NEW2], D[s]["full"]["labels"]["chosen"], "NEW2")[0] for s in SEEDS) if not miss else None
    if code == "none":
        w("**No reading: " + "; ".join(gate_reasons or ["a seed is missing"]) + ".**\n")
        w(text + "\n")
    else:
        w(f"Outcome letter: **{code}**\n\n" + render(text, n_cat=cls["n_cat"], n_mon=cls["n_mon"], N=cls["N"], heavy=heavy_n, n_chosen=n_chosen) + "\n")
        if decision:
            w("Triggers: " + "; ".join(decision) + ".\n")
            w(f"Rule without the triggers: outcome {cls['outcome']} (not a reading).\n")
        if with_common:
            w(TEXTS["common"] + "\n")

    # ---- shares
    w("## Episode shares in the training logs (description)\n")
    if D:
        rows = []
        for s in sorted(D):
            lg = D[s]["log"]
            tot = sum(sum(v["episodes"] for v in r["teacher_stats"].values()) for r in lg)
            def share(names):
                return sum(r["teacher_stats"].get(t, {"episodes": 0})["episodes"] + r["teacher_stats"].get(t + "@m", {"episodes": 0})["episodes"] for r in lg for t in names) / tot
            rows.append((f"ten{s}", tot, f"{100 * share(HEAVY8) / 8:.2f} %", f"{100 * share(NEW2) / 2:.2f} %", f"{100 * (1 - share(HEAVY8) - share(NEW2)):.2f} %"))
        for s in SEEDS:
            lg = [json.loads(l) for l in (cr / f"armA_s{s}" / "train_log.jsonl").read_text().splitlines() if l.strip()]
            tot = sum(sum(v["episodes"] for v in r["teacher_stats"].values()) for r in lg)
            sh = sum(r["teacher_stats"].get(t, {"episodes": 0})["episodes"] + r["teacher_stats"].get(t + "@m", {"episodes": 0})["episodes"] for r in lg for t in HEAVY8) / tot
            rows.append((f"original {s} (stored)", tot, f"{100 * sh / 8:.2f} %", "-", f"{100 * (1 - sh):.2f} %"))
        w(table(["run", "episodes in the 9 rows", "share of each original heavy track (with its twin)", "share of each of catalunya, montreal", "share of the 234 auxiliary tracks together"], rows))
        w("")

    dev = run / "deviations.md"
    w("## Deviations from the plan (`run/deviations.md`)\n")
    w(dev.read_text().strip() if dev.exists() else "None recorded.")
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    sys.exit(main())
