"""Tables and the reading for studies/prev_command/results.md.

    .venv/bin/python -B studies/prev_command/summarize.py [--run-dir DIR] [--cr-run-dir DIR] > studies/prev_command/results.md
    .venv/bin/python -B studies/prev_command/summarize.py --selftest          tests the reading rule on invented numbers (no files are read)

Reads the runs P3, P2 and P1 in `run/` (training folders `P1_s<seed>/`, `P2_s<seed>/`, `evalrounds_*`, `selection_*`, `evalfull_*`, `d4_P2_s*.json`, `eval_repro_check.json`, `diag_prev_command.json`), the stored
arm C runs in `studies/consistent_rate/run/` (the comparison), the teacher's completion in `studies/teacher_ceiling/run/eval_teacher.json`, and the
benchmark laps in `data_aux/val_B`.  Nothing is dropped: every evaluation row is counted.  The rule at the end is the one fixed in PLAN.md
("Reading rule"); the numbers 223, 12 and one half are written there and here.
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
TEACHER_MAX = 223          # PLAN.md: tracks of the 234 lightly trained ones that the teacher completes in the evaluation's starting condition (no launch ramp)
MARGIN = 12                # PLAN.md: "no gain" = at most this many tracks more than the same seed of arm C (5 percent of 234, rounded up)
HALF = (1, 2)              # PLAN.md: "gain" = at least this fraction of the gap between arm C and the teacher is closed
GROUPS = ["HEAVY", "POOL-UNTAUGHT", "VAL", "AUX-TRAINED", "AUX-HELDOUT"]
VALTR = ["ims", "norisring", "silverstone", "moscowraceway"]
TAGS = ["bc"] + [f"dagger{k}" for k in range(1, 9)]
SEEDS = (0, 1, 2)
ARMS = ("P3", "P2", "P1")              # the order of the runs
NAME = {"C": "arm C (stored)", "P3": "P3 previous steering command removed", "P2": "P2 previous commands masked at random in training",
        "P1": "P1 both previous commands removed"}
UNSEEN = ("POOL-UNTAUGHT", "VAL", "AUX-HELDOUT")      # the 33 tracks never trained on: 9 unused real, 4 validation, 20 held-back
UNSEEN_MORE = 5            # PLAN.md, trigger D(c): this many more than arm C on the 33 never-trained tracks, in at least two seeds
POOL_MIN = 3               # PLAN.md, trigger D(b): this many of the 9 unused real tracks completed by one run

# The sentences below are copied verbatim into PLAN.md ("What the paper may say"); selftest.py checks that every one of them is there.
TEXTS = {
    "common": "In every outcome the paper may report the completed tracks of every arm next to arm C. It may not say anything about the test tracks (not evaluated), may not say that the goal is reached (the strict goal is read separately), and may not generalise beyond three seeds, the V-w8 recipe and these tracks.",
    "S": "Outcome S. For each arm with status gain, and only for that arm, the paper may say: removing the input (P3: the previous steering command; P1: both previous commands), or for P2 hiding the inputs at random in training, raised the completed lightly trained tracks by at least half of the gap to the teacher in at least two seeds. Taken together, the paper may say that using the previous commands as inputs, in the way this network is trained, is one of the reasons for its failures on the trained tracks. The paper may not say that the network copies its previous command, that causal confusion is shown, that anything is proved, or that this is the main or only reason; it may not describe an arm without status gain as supporting this.",
    "N": "Outcome N. For every arm that is not degraded, the paper may say: it did not raise the completed lightly trained tracks by more than 12 in at least two seeds, and no seed of any arm closed half of the gap; no support was found, in this setting, for the previous commands as one of the reasons for failures on trained tracks. Degraded arms are reported with their numbers and are not evidence. The paper may not say that copycat behaviour is absent or ruled out, and a result of P2 says nothing about what the network does when driving (limit 2).",
    "M": "Outcome M. The counts of all three arms are reported next to arm C and no conclusion is drawn about the reason. The paper may say that the seeds disagree only where at least one seed of an arm is at most 12 above arm C and at least one is more than 12 above it.",
    "X": "No statement: every arm is degraded. The counts are reported as in outcome M, the degraded status of all three arms is stated, and no conclusion is drawn.",
    "D": "Outcome D. Nothing is written in the paper until the author has decided; the remaining runs are finished and the rule draws no conclusion.",
    "DEG": "Flag DEGRADED: {arm} is at least 12 tracks below arm C in at least two seeds. It is not evidence for or against the explanation, and the paper reports it as a worse result. P1 and P3 also take away the car's own steering state (and, for P1, force state).",
    "CONSIST": "Flag CONSISTENT BUT SMALL: all three seeds of {arm} are above arm C by more than 12 tracks and none closes half of the gap. The paper says that the effect is consistent but smaller than half of the gap, with no conclusion on the reason.",
}


# ---------------------------------------------------------------------------------------------- the rule
def classify(c, p, teacher=TEACHER_MAX, margin=MARGIN):
    """c, p: seed -> completed tracks (last round, 234 lightly trained tracks) of arm C and of one new arm.  Integer arithmetic only.
    Returns per seed d = p - c and whether half of the gap teacher - c is closed (2 d >= teacher - c), and the arm status."""
    per = {}
    for s in sorted(c):
        d = p[s] - c[s]
        per[s] = {"c": c[s], "p": p[s], "d": d, "gap": teacher - c[s], "gain": 2 * d >= (teacher - c[s]) and teacher - c[s] > 0,
                  "small": d <= margin, "degraded": d <= -margin}
    n_gain = sum(v["gain"] for v in per.values())
    n_small = sum(v["small"] for v in per.values())
    n_deg = sum(v["degraded"] for v in per.values())
    status = "gain" if n_gain >= 2 else "no gain" if n_small >= 2 else "in between"
    consistent_small = all(v["d"] > margin and not v["gain"] for v in per.values())
    return {"per_seed": per, "n_gain": n_gain, "n_small": n_small, "n_degraded": n_deg, "status": status, "degraded": n_deg >= 2, "consistent_small": consistent_small}


def unseen_trigger(c33, x33, more=UNSEEN_MORE):
    """c33, x33: seed -> completed tracks of the 33 never-trained tracks (last round) of arm C and of one new arm.  True if at least two seeds have x - c >= more."""
    return sum(1 for s in c33 if x33[s] - c33[s] >= more) >= 2


def reading(cls, decision):
    """cls: arm -> classify result (all three arms).  decision: list of strings (decision triggers), empty if none.  Order: D, S, N, X, M."""
    if decision:
        return "D", TEXTS["D"]
    if any(v["status"] == "gain" for v in cls.values()):
        return "S", TEXTS["S"]
    live = [a for a, v in cls.items() if not v["degraded"]]
    if live and all(cls[a]["status"] == "no gain" for a in live) and not any(v["n_gain"] for v in cls.values()):
        return "N", TEXTS["N"]
    if not live:
        return "X", TEXTS["X"]
    return "M", TEXTS["M"]


def selftest():
    C = {0: 103, 1: 105, 2: 103}
    base = {0: 104, 1: 105, 2: 103}
    cases = [("three seeds close more than half the gap (P3)", {"P3": {0: 170, 1: 172, 2: 168}}, "S"),
             ("two seeds close half the gap, boundary values (163 and 164)", {"P2": {0: 163, 1: 164, 2: 110}}, "S"),
             ("gain only in P1", {"P1": {0: 170, 1: 172, 2: 168}}, "S"),
             ("one track below the boundary in two seeds", {"P2": {0: 162, 1: 163, 2: 110}}, "M"),
             ("gain in one seed only, no gain in the others", {"P3": {0: 170, 1: 110, 2: 110}}, "M"),
             ("all arms at the baseline", {}, "N"),
             ("margin boundary: +12 is small", {"P3": {0: 115, 1: 117, 2: 116}}, "N"),
             ("margin boundary: +13 in two seeds", {"P3": {0: 116, 1: 118, 2: 103}}, "M"),
             ("P1 much worse, the others at the baseline", {"P1": {0: 30, 1: 40, 2: 20}}, "N"),
             ("P1 degraded, P3 and P2 in between", {"P1": {0: 30, 1: 40, 2: 20}, "P3": {0: 130, 1: 128, 2: 126}, "P2": {0: 140, 1: 135, 2: 133}}, "M"),
             ("all three seeds +40 in every arm (consistent, below half the gap)", {"P3": {0: 143, 1: 145, 2: 143}, "P2": {0: 143, 1: 145, 2: 143}, "P1": {0: 143, 1: 145, 2: 143}}, "M"),
             ("every arm degraded", {"P3": {0: 50, 1: 50, 2: 50}, "P2": {0: 60, 1: 60, 2: 60}, "P1": {0: 20, 1: 20, 2: 20}}, "X"),
             ("two arms degraded, one at the baseline", {"P3": {0: 50, 1: 50, 2: 50}, "P2": {0: 60, 1: 60, 2: 60}}, "N"),
             ("two arms degraded, one in between", {"P3": {0: 50, 1: 50, 2: 50}, "P2": {0: 60, 1: 60, 2: 60}, "P1": {0: 130, 1: 128, 2: 126}}, "M"),
             ("every arm degraded, one seed of one of them gains (still no statement)", {"P3": {0: 50, 1: 50, 2: 50}, "P2": {0: 60, 1: 60, 2: 60}, "P1": {0: 20, 1: 20, 2: 170}}, "X")]
    ok = True
    for name, over, want in cases:
        cls = {a: classify(C, over.get(a, base)) for a in ARMS}
        got, _ = reading(cls, [])
        ok &= got == want
        print(f"{'ok ' if got == want else 'FAIL'} {name}: expected {want}, got {got}")
    cls = {a: classify(C, base) for a in ARMS}
    got, _ = reading(cls, ["P1 seed 0: strict goal"])
    ok &= got == "D"
    print(f"{'ok ' if got == 'D' else 'FAIL'} a decision trigger overrides everything: expected D, got {got}")
    cls = {a: classify(C, {0: 143, 1: 145, 2: 143}) for a in ARMS}
    print(f"{'ok ' if cls['P3']['consistent_small'] else 'FAIL'} consistent-but-small flag")
    ok &= cls["P3"]["consistent_small"] and not classify(C, {0: 143, 1: 105, 2: 143})["consistent_small"]
    d = classify(C, {0: 30, 1: 40, 2: 20})
    ok &= d["degraded"] and not classify(C, {0: 110, 1: 112, 2: 108})["degraded"] and classify(C, {0: 91, 1: 93, 2: 100})["degraded"] and not classify(C, {0: 92, 1: 94, 2: 100})["degraded"]
    print(f"{'ok ' if d['degraded'] else 'FAIL'} degraded flag (boundary: 12 tracks below)")
    c33 = {0: 6, 1: 6, 2: 5}
    t = [unseen_trigger(c33, {0: 11, 1: 11, 2: 5}), unseen_trigger(c33, {0: 11, 1: 10, 2: 5}), unseen_trigger(c33, {0: 11, 1: 6, 2: 10}), unseen_trigger(c33, {0: 30, 1: 6, 2: 5})]
    ok &= t == [True, False, True, False]
    print(f"{'ok ' if t == [True, False, True, False] else 'FAIL'} trigger D(c): at least two seeds with 5 or more tracks more on the 33 never-trained tracks")
    plan = (HERE / "PLAN.md").read_text()
    flat = " ".join(plan.split())
    for k, v in TEXTS.items():
        here = " ".join(v.replace("{arm}", "<arm>").split())
        found = here in flat
        ok &= found
        print(f"{'ok ' if found else 'FAIL'} text '{k}' is in PLAN.md verbatim")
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


def benchmarks():
    bench = {}
    for t in VALTR:
        b = jload(ROOT / f"data_aux/val_B/{t}.json")
        bench[t] = float(b["lap2_s"]) if b.get("lap2_s") is not None else float(b["ocp_status"].split("T_ocp=")[1].split()[0])
    return bench


def counts(full, label):
    tag = full["labels"][label]
    out = {}
    for g in full["groups"]:
        rr = [r for r in full["rows"] if r["tag"] == tag and r["hold"] == full["hold"] and r["group"] == g]
        out[g] = (sum(int(r["valid"]) for r in rr), len(rr))
    return tag, out


def gaps(full, label, bench):
    tag = full["labels"][label]
    res = {}
    for t in VALTR:
        r = [x for x in full["rows"] if x["tag"] == tag and x["track"] == t]
        if r and r[0]["valid"]:
            res[t] = r[0]["lap2"] / bench[t] - 1
    return res


def teacher_ceiling():
    d = jload(ROOT / "studies/teacher_ceiling/run/eval_teacher.json")
    rr = [r for r in d["rows"] if r.get("group") == "AUX-TRAINED" and r.get("ramp") == 0.0 and r.get("command") == "iface"]
    return sum(int(r["valid"]) for r in rr), len(rr)


def fmt_range(vals):
    return f"{sum(vals) / len(vals):.4f} ({min(vals):.4f} to {max(vals):.4f})"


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
    w("# Previous-command retraining: results\n")
    w("Plan: `studies/prev_command/PLAN.md`, committed before any run. The comparison is the stored arm C of `studies/consistent_rate/` with the same seed. "
      "Raw rows: `run/evalrounds_*.json`, `run/selection_*.json`, `run/evalfull_*.json` (275 tracks), `run/d4_P2_s*.json`, `run/diag_prev_command.json`; training records in `run/<P3|P2|P1|V>_s<seed>/`. "
      "No test track was evaluated. The validation tracks took part in the choice of the chosen version, so their numbers are optimistic.\n")

    # ---- load
    D = {}                                           # (arm, seed) -> dict
    for arm, base, pre in (("C", cr, "arm"),) + tuple((x, run, "") for x in ARMS):
        for s in SEEDS:
            f = base / f"evalfull_{arm}_s{s}.json"
            if not f.exists():
                continue
            d = {"dir": base / f"{pre}{arm}_s{s}", "full": jload(f), "rounds": jload(base / f"evalrounds_{arm}_s{s}.json"), "sel": jload(base / f"selection_{arm}_s{s}.json")}
            d["summary"] = jload(d["dir"] / "summary.json") if (d["dir"] / "summary.json").exists() else {}
            D[(arm, s)] = d
    n_rows = sum(len(d["rounds"]["rows"]) + len(d["full"]["rows"]) for (arm, s), d in D.items() if arm != "C")
    n_err = sum(sum(1 for r in d["rounds"]["rows"] if r.get("error")) + d["full"]["n_errors"] for (arm, s), d in D.items() if arm != "C")
    d4 = {s: jload(run / f"d4_P2_s{s}.json") for s in SEEDS if (run / f"d4_P2_s{s}.json").exists()}
    n_err += sum(x["n_errors"] for x in d4.values())
    n_rows += sum(len(x["rows"]) for x in d4.values())
    w(f"Evaluation rows of the new runs (including D4): {n_rows}; error rows: {n_err}; none dropped. Runs found: " + ", ".join(f"{k[0]}{k[1]}" for k in sorted(D) if k[0] != "C") + ".\n")

    # ---- run record
    w("## Run record\n")
    rows = []
    for d_ in ["V"] + list(ARMS):
        for s in SEEDS:
            dd = run / f"{d_}_s{s}"
            if not dd.exists():
                continue
            st = txt(dd / "start.txt").splitlines()
            sm = jload(dd / "summary.json") if (dd / "summary.json").exists() else {}
            meta = jload(dd / "driver_meta.json") if (dd / "driver_meta.json").exists() else {}
            rows.append((f"{d_}{s}", st[0] if st else "n/a", st[1] if len(st) > 1 else "n/a", txt(dd / "exit.txt"), f"{sm.get('wall_s', float('nan')):.0f}" if sm else "n/a",
                         f"{sm.get('parent_hwm_mb', float('nan')):.0f}" if sm else "n/a", meta.get("method_sha256", "n/a")[:16], meta.get("mode", "n/a"), meta.get("mask_prob")))
    w(table(["run", "started", "ended", "exit", "wall s", "parent peak MB", "method_sha256", "mode", "masking probability"], rows) if rows else "No run found.")
    w("")
    cwall = [f"C{s}: {jload(cr / f'armC_s{s}' / 'summary.json')['wall_s']:.0f} s" for s in SEEDS if (cr / f"armC_s{s}" / "summary.json").exists()]
    w("Wall time of the stored arm C runs, for comparison: " + "; ".join(cwall) + ".\n")

    # ---- validity
    w("## Validity checks\n")
    res = VC.all_checks(run, cr)
    gate_reasons = []
    for k, (rows, ok) in res.items():
        w(f"**{k}**: " + ("passed" if ok else "not run" if ok is None else "NOT passed") + "\n")
        w(table(["check", "result"] if k == "V" else ["run", "check", "result"], rows) + "\n")
        if ok is not True:
            gate_reasons.append(f"validity check {k} {'not run' if ok is None else 'not passed'}")
    ep = run / "eval_repro_check.json"
    if ep.exists():
        e = jload(ep)
        w("**E** (today's evaluation of the stored arm C last-round networks on the 234 lightly trained tracks against the stored rows): " + ("passed" if e["passed"] else "NOT passed") + "\n")
        w(table(["seed", "rows", "differences", "error rows", "completed now", "completed stored"], [(s, v["rows"], v["differences"], v["errors"], v["completed_now"], v["completed_stored"]) for s, v in e["seeds"].items()]) + "\n")
        if not e["passed"] or e.get("limit"):
            gate_reasons.append("check E not passed")
    else:
        gate_reasons.append("check E not run")
    tc, tn = teacher_ceiling()
    w(f"Teacher's completion used as the ceiling: {tc} of {tn} lightly trained tracks (`studies/teacher_ceiling/run/eval_teacher.json`, ramp 0 m, command through the interface); the plan fixes {TEACHER_MAX}.\n")
    if tc != TEACHER_MAX:
        gate_reasons.append(f"teacher ceiling is {tc}, not {TEACHER_MAX}")
    if n_err:
        gate_reasons.append(f"{n_err} error rows in the evaluations")
    for arm in ARMS:
        miss = [s for s in SEEDS if (arm, s) not in D]
        if miss:
            gate_reasons.append(f"{arm}: seeds {miss} not evaluated")
    for s in SEEDS:
        if ("C", s) not in D:
            gate_reasons.append(f"stored arm C seed {s} not found")

    # ---- primary
    w("## Primary result: last round (dagger8), completed tracks of the 234 lightly trained tracks\n")
    cls, cvals, c33 = {}, {}, {}
    if all(("C", s) in D for s in SEEDS):
        cvals = {s: counts(D[("C", s)]["full"], "dagger8")[1]["AUX-TRAINED"][0] for s in SEEDS}
        c33 = {s: sum(counts(D[("C", s)]["full"], "dagger8")[1][g][0] for g in UNSEEN) for s in SEEDS}
    pvals = {}
    for arm in ARMS:
        if cvals and all((arm, s) in D for s in SEEDS):
            pvals[arm] = {s: counts(D[(arm, s)]["full"], "dagger8")[1]["AUX-TRAINED"][0] for s in SEEDS}
            cls[arm] = classify(cvals, pvals[arm])
    head = ["seed", "arm C", "teacher", "half the gap needs"]
    for arm in ARMS:
        head += [arm, f"{arm} minus C", f"{arm} share of gap closed"]
    rows = []
    for s in SEEDS:
        if not cvals:
            break
        row = [s, cvals[s], TEACHER_MAX, f"{cvals[s] + (TEACHER_MAX - cvals[s] + 1) // 2} or more"]
        for arm in ARMS:
            if arm in cls:
                v = cls[arm]["per_seed"][s]
                row += [v["p"], f"{v['d']:+d}", f"{100 * v['d'] / v['gap']:.0f} %"]
            else:
                row += ["n/a"] * 3
        rows.append(row)
    w(table(head, rows) if rows else "Not available (arm C results or new runs missing).")
    w("")
    for arm in ARMS:
        if arm in cls:
            v = cls[arm]
            w(f"- {NAME[arm]}: seeds with at least half of the gap closed: {v['n_gain']} of 3; seeds at most {MARGIN} tracks above arm C: {v['n_small']} of 3; "
              f"seeds {MARGIN} or more tracks below arm C: {v['n_degraded']} of 3. Status: **{v['status']}**" + (", **DEGRADED**" if v["degraded"] else "") + ".")
    w("")

    # ---- secondary
    w("## Secondary results\n")
    for label, title in (("dagger8", "last round (dagger8)"), ("chosen", "chosen version (rule of the plan, on the four validation tracks)"), ("bc", "after copying only (bc)")):
        w(f"### {title}: completed tracks by group\n")
        rows = []
        for arm in ("C",) + ARMS:
            for s in SEEDS:
                if (arm, s) not in D:
                    continue
                tag, c = counts(D[(arm, s)]["full"], label)
                rows.append((f"{arm}{s}", tag) + tuple(ci(*c[g]) for g in GROUPS))
        w(table(["run", "version"] + GROUPS, rows) if rows else "Not available.")
        w("")
    w("### Most tracks completed by any of the nine versions (an after-the-fact upper bound, chosen on the result itself)\n")
    rows = []
    for arm in ("C",) + ARMS:
        for s in SEEDS:
            if (arm, s) not in D:
                continue
            rr = D[(arm, s)]["rounds"]["rows"]
            best_pool = max(sum(int(r["valid"]) for r in rr if r["tag"] == t and r["group"] == "POOL-UNTAUGHT") for t in TAGS)
            rows.append((f"{arm}{s}", f"{best_pool} / 9", f"{D[(arm, s)]['sel']['best_possible_val_completed']} / 4"))
    w(table(["run", "9 never-trained real tracks", "4 validation tracks"], rows) if rows else "Not available.")
    w("")

    # ---- decision triggers
    w("## Decision triggers (strict goal, validation tracks, never-trained tracks)\n")
    w("Strict goal: all four validation tracks valid and each within 5 % of its benchmark lap (absolute gap), as in `studies/consistent_rate/PLAN.md`. "
      f"Trigger D(b): a run completes at least {POOL_MIN} of the 9 never-trained real tracks with its chosen or its last-round version. "
      f"Trigger D(c): at least two seeds of an arm complete at least {UNSEEN_MORE} more than arm C (same seed, last round) of the 33 tracks never trained on (9 unused real, 4 validation, 20 held-back).\n")
    rows, decision = [], []
    for arm in ARMS:
        for s in SEEDS:
            if (arm, s) not in D:
                continue
            for label in ("chosen", "dagger8"):
                tag, c = counts(D[(arm, s)]["full"], label)
                g = gaps(D[(arm, s)]["full"], label, bench)
                nv = c["VAL"][0]
                strict = nv == 4 and all(abs(x) <= 0.05 for x in g.values())
                if nv == 4:
                    decision.append(f"{arm} seed {s} {label} ({tag}) completes all four validation tracks")
                if strict:
                    decision.append(f"{arm} seed {s} {label} ({tag}) reaches the strict goal")
                if c["POOL-UNTAUGHT"][0] >= POOL_MIN:
                    decision.append(f"{arm} seed {s} {label} ({tag}) completes {c['POOL-UNTAUGHT'][0]} of the 9 never-trained real tracks")
                rows.append((f"{arm}{s}", f"{label} ({tag})", f"{nv} / 4", ", ".join(f"{t} {100 * g[t]:+.2f} %" for t in VALTR if t in g) or "none completed", "met" if strict else "not met",
                             f"{c['POOL-UNTAUGHT'][0]} / 9"))
    w(table(["run", "version", "validation completed", "gap of the completed tracks", "strict goal", "never-trained real"], rows) if rows else "Not available.")
    w("")
    rows = []
    for arm in ARMS:
        if c33 and all((arm, s) in D for s in SEEDS):
            x33 = {s: sum(counts(D[(arm, s)]["full"], "dagger8")[1][g][0] for g in UNSEEN) for s in SEEDS}
            trig = unseen_trigger(c33, x33)
            if trig:
                decision.append(f"{arm}: at least two seeds complete {UNSEEN_MORE} or more tracks more than arm C of the 33 never-trained tracks")
            rows.append((arm,) + tuple(f"{c33[s]} -> {x33[s]} ({x33[s] - c33[s]:+d})" for s in SEEDS) + ("yes" if trig else "no",))
    w("Last round, completed of the 33 tracks never trained on, arm C -> arm:\n")
    w(table(["arm", "seed 0", "seed 1", "seed 2", "trigger D(c)"], rows) if rows else "Not available.")
    w("")

    # ---- reading
    w("## Reading (rule of PLAN.md, applied literally)\n")
    if gate_reasons:
        w("**No reading: " + "; ".join(gate_reasons) + ".** Nothing is concluded from this output.\n")
    else:
        code, text = reading(cls, decision)
        w(f"Outcome letter: **{code}**\n\n{text}\n")
        if decision:
            w("Triggers: " + "; ".join(decision) + ".\n")
        for arm in ARMS:
            if cls[arm]["degraded"]:
                w("**" + TEXTS["DEG"].replace("{arm}", arm) + "**\n")
            if cls[arm]["consistent_small"]:
                w("**" + TEXTS["CONSIST"].replace("{arm}", arm) + "**\n")
        gains = [arm for arm in ARMS if cls[arm]["status"] == "gain"]
        if gains:
            w("Arms with status gain: " + ", ".join(gains) + ".\n")
        w(TEXTS["common"] + "\n")

    # ---- D4
    w("## D4: the last-round network of P2 driving without its previous-command inputs (descriptive; no threshold; enters no reading)\n")
    if d4:
        rows = []
        for s in SEEDS:
            if s not in d4:
                continue
            if ("P2", s) in D:
                tag, c = counts(D[("P2", s)]["full"], "dagger8")
                rows.append((f"P2 seed {s}", "as trained (inputs given)") + tuple(f"{c[g][0]} / {c[g][1]}" for g in GROUPS))
            for name, desc in (("zero78", "inputs 7 and 8 set to 0 when driving"), ("zero7", "input 7 set to 0 when driving")):
                rr = [r for r in d4[s]["rows"] if r["tag"] == name]
                rows.append((f"P2 seed {s}", desc) + tuple(f"{sum(int(r['valid']) for r in rr if r['group'] == g)} / {sum(1 for r in rr if r['group'] == g)}" for g in GROUPS))
        w(table(["run", "driving"] + GROUPS, rows))
        w("")
    else:
        w("Not run.\n")

    # ---- diagnostics
    w("## Descriptive diagnostics D1 to D3 (no thresholds; they enter no reading)\n")
    dj = run / "diag_prev_command.json"
    if dj.exists():
        d = jload(dj)
        d12, d3 = d["d1_d2"], d.get("d3")
        w(f"Fixed states: {d12['n_states']} teacher-driven states of the 8 heavily trained tracks. D1: root mean square change of the network output (steering / throttle-brake, action units) when a group of inputs "
          f"takes the values of other states (mean over {len(d12['perm_seeds'])} permutations; for each group, mean over the seeds present, with the smallest and largest seed in brackets).\n")
        for ver in ("dagger8", "bc"):
            gnames = list(d12["groups"])
            rows = []
            for arm in ("A", "C") + ARMS:
                nets = [r for r in d12["networks"] if r["arm"] == arm and r["version"] == ver]
                if not nets:
                    continue
                row = [arm, len(nets)]
                for g in gnames:
                    row.append(" / ".join(fmt_range([r["sensitivity"][g]["mean"][ch] for r in nets]) for ch in (0, 1)))
                rows.append(row)
            if rows:
                w(f"**D1, version {ver}**\n")
                w(table(["arm", "networks"] + [f"{g} ({len(d12['groups'][g])} inputs)" for g in gnames], rows))
                w("")
        w("**D2, fit to the labels** (RMSE steering / throttle-brake; \"copy the previous command\": " + " / ".join(f"{x:.4f}" for x in d12["copy_previous_command_rmse"]) + ")\n")
        w(table(["run", "version", "network vs label"], [(r["run"], r["version"], f"{r['label_rmse'][0]:.4f} / {r['label_rmse'][1]:.4f}") for r in d12["networks"]]))
        w("")
        if d3:
            w(f"**D3, can the previous commands be read off the other 31 inputs?** Test tracks: sepang, zandvoort ({d3['test_samples']} samples; training {d3['train_samples']}). Targets in {d3['target_units']}.\n")
            w(table(["", "steering", "throttle/brake"], [
                ("standard deviation of the target", f"{d3['test_std'][0]:.4f}", f"{d3['test_std'][1]:.4f}"),
                ("RMSE of predicting the training mean", f"{d3['mean_predictor_rmse'][0]:.4f}", f"{d3['mean_predictor_rmse'][1]:.4f}"),
                ("linear fit: RMSE, R^2", f"{d3['linear']['rmse'][0]:.4f}, {d3['linear']['r2'][0]:.3f}", f"{d3['linear']['rmse'][1]:.4f}, {d3['linear']['r2'][1]:.3f}"),
                (f"256 x 256 network ({d3['network']['epochs']} epochs): RMSE, R^2", f"{d3['network']['rmse'][0]:.4f}, {d3['network']['r2'][0]:.3f}", f"{d3['network']['rmse'][1]:.4f}, {d3['network']['r2'][1]:.3f}")]))
            w("")
    else:
        w("Not run.\n")

    dev = run / "deviations.md"
    w("## Deviations from the plan\n")
    w(dev.read_text().strip() if dev.exists() else "None recorded.")
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    sys.exit(main())
