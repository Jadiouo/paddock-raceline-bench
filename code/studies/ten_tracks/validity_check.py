"""Validity checks of studies/ten_tracks/PLAN.md ("Validity checks").  The results of the ten-track runs count only if these pass.

    python -B studies/ten_tracks/validity_check.py --stage V          the check before any ten-track run: exit code 0 only if it passed
    python -B studies/ten_tracks/validity_check.py --stage all        every check that can be made with the files present (used by summarize.py)

V   The new driver with the ORIGINAL plan folder (`data_aux/teacher_plans`, the eight real teacher tracks; the folder `run/V_s0`, behaviour cloning and DAgger round 1 of seed 0) must
    reproduce the stored original training run of seed 0 (`studies/consistent_rate/run/armA_s0`): the weights of `ckpt_bc.npz` and `ckpt_dagger1.npz` equal element by element, the
    complete rows 0 and 1 of `train_log.jsonl` that do not depend on time (samples, losses, the per-track statistics of the rollouts, the selection evaluation) equal, the argument list, track
    lists, shares and plan hashes of `config.json` equal (except the output folder, the number of workers and the number of rounds), the `method_sha256` of `methods/G` equal.
T   Every ten-track run: exit code 0, 9 rows in `train_log.jsonl`, `summary.json`, the 9 checkpoints and `policy_alone.npz` present, the number of episodes of every round within 5 percent
    of the nominal 3,000 (behaviour cloning) or 2,000 (rounds), and the same `method_sha256` as the stored run of the same seed.
C   Every ten-track run: `config.json` and `summary.json` list 10 real teacher tracks (the 8 original ones and catalunya and montreal), 234 auxiliary tracks and the mirrored twin of each
    (488 names in all), the plan folder of the plan, the shares of the original recipe (teacher share 0.5, 244 tracks), the stored hashes of the 234 auxiliary plans; and in the log every
    one of the 10 real tracks (with its twin) gets between 4.5 and 5.5 percent of the episodes over the 9 rows, and catalunya and montreal get episodes in every row.
S   Every ten-track run: the evaluation of the saved networks at hold 1 on the four validation tracks equals, for every version, the selection evaluation stored in the run's own training log
    (valid flag, reason, second-lap time, travelled distance; float equality), and the chosen version equals the checkpoint of its tag.
E   `eval_repro_check.json` passed (today's evaluation reproduces stored rows of the original network).
R   No evaluation row is an error row.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TAGS = ["bc"] + [f"dagger{k}" for k in range(1, 9)]
REAL8 = ["brandshatch", "melbourne", "oschersleben", "sakhir", "saopaulo", "sepang", "spielberg", "zandvoort"]
NEW2 = ["catalunya", "montreal"]
REAL10 = sorted(REAL8 + NEW2)
PLAN_DIR_TEN = "studies/ten_tracks/run/plans10"
N_AUX = 234
SHARE_LO, SHARE_HI = 0.045, 0.055          # PLAN.md: the nominal share of each of the ten tracks is 0.05
EP_TOL = 0.05                              # PLAN.md: episodes per round within 5 percent of 3,000 / 2,000


def jl(p):
    return [json.loads(l) for l in Path(p).read_text().splitlines() if l.strip()]


def same_weights(p, q):
    a, b = np.load(p, allow_pickle=True), np.load(q, allow_pickle=True)
    ks = [k for k in a.files if not k.startswith("meta_")]
    return set(ks) == {k for k in b.files if not k.startswith("meta_")} and all(np.array_equal(a[k], b[k]) for k in ks)


def episodes(row):
    return sum(v["episodes"] for v in row["teacher_stats"].values())


def row_without_time(r):
    """A log row without wall-clock fields, per-process facts and the commit (everything else must be identical in the validity check V)."""
    return {k: v for k, v in r.items() if k not in ("t", "t_rollout", "t_fit", "workers", "sel_cpu_max", "commit")}


def selection_differences(lg, rows, hold=1):
    """Check S: (version, track) pairs where the evaluation rows `rows` (hold `hold`) differ from the selection evaluation stored in the training log `lg`."""
    bad = []
    for i, tag in enumerate(TAGS):
        if i >= len(lg):
            break
        for t, srow in lg[i]["sel"].items():
            mine = [r for r in rows if r["tag"] == tag and r["hold"] == hold and r["track"] == t]
            if len(mine) != 1 or any(mine[0][k] != srow[k] for k in ("valid", "reason", "lap2", "s_end")):
                bad.append(f"{tag}/{t}")
    return bad


def check_V(run, cr):
    rows, ok = [], True
    v, c = run / "V_s0", cr / "armA_s0"
    if not (v / "train_log.jsonl").exists():
        return [("V_s0 present", "NOT RUN")], None
    ex = (v / "exit.txt").read_text().strip() if (v / "exit.txt").exists() else "missing"
    rows.append(("V_s0 exit.txt", ex))
    ok &= ex == "exit 0"
    lv, lc = jl(v / "train_log.jsonl"), jl(c / "train_log.jsonl")
    rows.append(("V_s0 log rows (behaviour cloning + round 1)", str(len(lv))))
    ok &= len(lv) == 2
    for i, tag in enumerate(("bc", "dagger1")):
        same_row = i < len(lv) and row_without_time(lv[i]) == row_without_time(lc[i])
        same_w = (v / f"ckpt_{tag}.npz").exists() and same_weights(v / f"ckpt_{tag}.npz", c / f"ckpt_{tag}.npz")
        rows.append((f"{tag}: log row (samples, losses, per-track rollout statistics, selection evaluation) vs armA_s0", "identical" if same_row else "DIFFERENT"))
        rows.append((f"{tag}: weights vs armA_s0", "identical" if same_w else "DIFFERENT"))
        ok &= same_row and same_w
    cv, cc = json.loads((v / "config.json").read_text()), json.loads((c / "config.json").read_text())
    for d in (cv, cc):
        for k in ("out", "workers", "dagger_rounds"):
            d["args"].pop(k, None)
        d.pop("provenance", None)
    same_cfg = cv == cc
    rows.append(("config.json (arguments, track lists, shares, plan hashes) vs armA_s0", "identical" if same_cfg else "DIFFERENT"))
    ok &= same_cfg
    mv = json.loads((v / "driver_meta.json").read_text())["method_sha256"]
    mc = json.loads((c / "driver_meta.json").read_text())["method_sha256"]
    rows.append(("method_sha256 of methods/G, V_s0 vs armA_s0", "identical" if mv == mc else f"DIFFERENT ({mv[:16]} vs {mc[:16]})"))
    ok &= mv == mc
    return rows, bool(ok)


def check_runs(run, cr, seeds=(0, 1, 2)):
    rows, ok, present = [], True, False
    plan_manifest = run / "plans10_manifest.json"
    if plan_manifest.exists():
        pm = json.loads(plan_manifest.read_text())
        rows.append(("-", "plans: slimmed plans equal their sources; 8 installed plans equal the margin-2.0 folder", "yes" if pm["passed"] else "NO"))
        ok &= bool(pm["passed"])
    else:
        rows.append(("-", "plans: manifest", "NOT FOUND"))
        ok = False
    for s in seeds:
        d = run / f"ten_s{s}"
        if not (d / "train_log.jsonl").exists():
            continue
        present = True
        name = f"ten{s}"
        ex = (d / "exit.txt").read_text().strip() if (d / "exit.txt").exists() else "missing"
        lg = jl(d / "train_log.jsonl")
        nck = sum(1 for t in TAGS if (d / f"ckpt_{t}.npz").exists())
        t_ok = ex == "exit 0" and len(lg) == 9 and (d / "summary.json").exists() and nck == 9 and (d / "policy_alone.npz").exists()
        rows.append((name, "T: exit 0, 9 log rows, summary.json, 9 checkpoints, policy_alone.npz", "yes" if t_ok else f"NO ({ex}, {len(lg)} rows, {nck} checkpoints)"))
        nom = [3000] + [2000] * 8
        eps = [episodes(r) for r in lg]
        ep_ok = len(eps) == 9 and all(abs(e - n) <= EP_TOL * n for e, n in zip(eps, nom))
        rows.append((name, f"T: episodes per round within {int(100 * EP_TOL)} % of 3,000 / 2,000 (min {min(eps) if eps else 'n/a'}, max {max(eps) if eps else 'n/a'} for the rounds)", "yes" if ep_ok else "NO"))
        mm = json.loads((d / "driver_meta.json").read_text())["method_sha256"] if (d / "driver_meta.json").exists() else None
        mo = json.loads((cr / f"armA_s{s}" / "driver_meta.json").read_text())["method_sha256"]
        m_ok = mm == mo
        rows.append((name, "T: method_sha256 equals the stored run of the same seed", "yes" if m_ok else f"NO ({str(mm)[:16]} vs {mo[:16]})"))
        ok &= bool(t_ok and ep_ok and m_ok)
        # ---- C
        cfg = json.loads((d / "config.json").read_text())
        sm = json.loads((d / "summary.json").read_text()) if (d / "summary.json").exists() else {}
        cfg_a = json.loads((cr / f"armA_s{s}" / "config.json").read_text())
        names = cfg["teacher_tracks"]
        real = [t for t in names[:cfg["n_train_teachers"]]]
        want_all = set(REAL10) | {t + "@m" for t in REAL10}
        c1 = cfg["n_train_teachers"] == 10 and sorted(real) == REAL10 and cfg["n_aux"] == N_AUX
        c2 = len(names) == 2 * (10 + N_AUX) and want_all <= set(names) and len(set(names)) == len(names)
        c3 = cfg["args"]["plan_dir"] == PLAN_DIR_TEN and cfg["share_info"] == {"mode": "uniform", "teacher_share": 0.5, "n_tracks": 10 + N_AUX} and cfg["aux_plan_sha256"] == cfg_a["aux_plan_sha256"]
        c4 = sm.get("teacher_tracks") == names
        tot = sum(episodes(r) for r in lg)
        sh = {t: sum(r["teacher_stats"].get(t, {"episodes": 0})["episodes"] + r["teacher_stats"].get(t + "@m", {"episodes": 0})["episodes"] for r in lg) / tot for t in REAL10} if lg else {}
        c5 = bool(sh) and all(SHARE_LO <= x <= SHARE_HI for x in sh.values()) and all(all(r["teacher_stats"].get(t, {"episodes": 0})["episodes"] > 0 for t in NEW2) for r in lg)
        rows.append((name, f"C: config.json lists 10 real teacher tracks incl. catalunya and montreal, {N_AUX} auxiliary, original aux plan hashes", "yes" if c1 and c3 else "NO"))
        rows.append((name, f"C: {2 * (10 + N_AUX)} teacher-track names incl. every mirrored twin; summary.json lists the same", "yes" if c2 and c4 else "NO"))
        rows.append((name, f"C: share of the episodes of each of the 10 real tracks (with twin) over the 9 rows in [{SHARE_LO}, {SHARE_HI}] (min {min(sh.values()):.4f}, max {max(sh.values()):.4f}); catalunya and montreal in every row"
                     if sh else "C: shares", "yes" if c5 else "NO"))
        ok &= bool(c1 and c2 and c3 and c4 and c5)
        # ---- S
        ev = run / f"evalrounds_ten_s{s}.json"
        if ev.exists():
            er = json.loads(ev.read_text())
            bad = selection_differences(lg, er["rows"])
            sel = json.loads((run / f"selection_ten_s{s}.json").read_text())
            s_ok = not bad and sel["chosen"] == sel["policy_alone_meta_tag"] and sel["policy_alone_weights_equal_checkpoint"] is True
            rows.append((name, "S: hold-1 evaluation of the four validation tracks equals the run's own selection evaluation (9 versions x 4 tracks); chosen = tag of policy_alone.npz, weights equal", "yes" if s_ok else f"NO ({bad[:5]})"))
            ok &= bool(s_ok)
        else:
            rows.append((name, "S: evaluation rounds", "NOT RUN"))
    return (rows, ok) if present else ([("-", "all", "NOT RUN")], None)


def check_E(run):
    f = run / "eval_repro_check.json"
    if not f.exists():
        return [("eval_repro_check.json", "NOT RUN")], None
    e = json.loads(f.read_text())
    rows = [("passed", str(e["passed"])), ("limit (smoke tests only)", str(e.get("limit")))]
    return rows, bool(e["passed"]) and not e.get("limit")


def check_R(run):
    n_rows = n_err = 0
    for s in (0, 1, 2):
        for kind in ("evalrounds", "evalfull"):
            f = run / f"{kind}_ten_s{s}.json"
            if f.exists():
                rr = json.loads(f.read_text())["rows"]
                n_rows += len(rr)
                n_err += sum(1 for r in rr if r.get("error"))
    if n_rows == 0:
        return [("evaluation rows", "NOT RUN")], None
    return [("evaluation rows", str(n_rows)), ("error rows", str(n_err))], n_err == 0


def all_checks(run, cr):
    return {"V": check_V(run, cr), "T/C/S": check_runs(run, cr), "E": check_E(run), "R": check_R(run)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["V", "all"], required=True)
    ap.add_argument("--run-dir", default=str(HERE / "run"))
    ap.add_argument("--cr-run-dir", default=str(ROOT / "studies" / "consistent_rate" / "run"))
    a = ap.parse_args()
    run, cr = Path(a.run_dir), Path(a.cr_run_dir)
    res = all_checks(run, cr) if a.stage == "all" else {"V": check_V(run, cr)}
    bad = False
    for k, (rows, ok) in res.items():
        print(f"[{k}] {'passed' if ok else 'not run' if ok is None else 'NOT passed'}")
        for r in rows:
            print("   ", " | ".join(r))
        bad |= ok is False
    if a.stage == "V":
        return 0 if res["V"][1] is True else 1
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
