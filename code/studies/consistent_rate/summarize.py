"""Tables for studies/consistent_rate/results.md.

    python3 -B studies/consistent_rate/summarize.py [--run-dir DIR] > studies/consistent_rate/results.md

Reads, for arm A and arm B and every seed found in the run folder: the training folder `arm<ARM>_s<seed>/` (train_log.jsonl, summary.json,
driver_meta.json, start.txt, exit.txt, free_before.txt), `evalrounds_*.json`, `selection_*.json`, `evalfull_*.json`; the original runs
`studies/rg2_eval/run/v_w8{,_s1,_s2}/train_log.jsonl` and the original evaluations `studies/hold_check/run/eval_hold{1,5}.json`; the benchmark
laps in `data_aux/val_B`.  Nothing is dropped: every evaluation row of every file is counted.  The readings applied at the end are the ones
fixed in PLAN.md before any run.
"""
import argparse
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
Z = 1.959964
GROUPS = ["HEAVY", "POOL-UNTAUGHT", "VAL", "AUX-TRAINED", "AUX-HELDOUT"]
REAL = ["VAL", "POOL-UNTAUGHT", "HEAVY"]
VALTR = ["ims", "norisring", "silverstone", "moscowraceway"]
TAGS = ["bc"] + [f"dagger{k}" for k in range(1, 9)]
ORIG_DIR = {0: "v_w8", 1: "v_w8_s1", 2: "v_w8_s2"}
ARM_NAME = {"A": "arm A (training unchanged; choice and evaluation at hold 5)",
            "B": "arm B (network queried at every control step in training, label at the current step; choice and evaluation at hold 1)",
            "C": "arm C (network queried at every control step in the DAgger rounds, original labels; choice and evaluation at hold 1)"}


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
    bench, note = {}, {}
    for t in VALTR:
        b = jload(ROOT / f"data_aux/val_B/{t}.json")
        if b.get("lap2_s") is not None:
            bench[t], note[t] = float(b["lap2_s"]), "benchmark lap2"
        else:
            bench[t], note[t] = float(b["ocp_status"].split("T_ocp=")[1].split()[0]), "optimiser-predicted lap (no valid benchmark run recorded); a prediction, not a driven lap"
    return bench, note


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", default=str(ROOT / "studies" / "consistent_rate" / "run"))
    a = ap.parse_args()
    run = Path(a.run_dir)
    bench, bnote = benchmarks()
    h1, h5 = jload(ROOT / "studies/hold_check/run/eval_hold1.json"), jload(ROOT / "studies/hold_check/run/eval_hold5.json")
    orig_eval = {1: {(r["weights_name"], r["track"]): r for r in h1["students"]}, 5: {(r["weights_name"], r["track"]): r for r in h5["students"]}}
    orig_groups = {}
    for r in h1["students"]:
        if r["weights_name"] == "s0":
            orig_groups.setdefault(r["group"], []).append(r["track"])

    data = {}                      # (arm, seed) -> dict
    for arm in "ABC":
        for seed in (0, 1, 2):
            f = run / f"evalfull_{arm}_s{seed}.json"
            if not f.exists() and not (run / f"evalrounds_{arm}_s{seed}.json").exists():
                continue
            d = {"dir": run / f"arm{arm}_s{seed}"}
            d["rounds"] = jload(run / f"evalrounds_{arm}_s{seed}.json")
            d["sel"] = jload(run / f"selection_{arm}_s{seed}.json")
            d["full"] = jload(f) if f.exists() else None
            lg = d["dir"] / "train_log.jsonl"
            d["log"] = [json.loads(l) for l in lg.read_text().splitlines()] if lg.exists() else []
            d["summary"] = jload(d["dir"] / "summary.json") if (d["dir"] / "summary.json").exists() else {}
            d["meta"] = jload(d["dir"] / "driver_meta.json") if (d["dir"] / "driver_meta.json").exists() else {}
            data[(arm, seed)] = d
    L = []
    w = L.append
    w("# Consistent-rate retraining: results\n")
    w("Plan: `studies/consistent_rate/PLAN.md`, committed before any training run. Raw rows: `run/evalrounds_*.json` (per round), `run/selection_*.json`, "
      "`run/evalfull_*.json` (275 tracks), training records in `run/arm<A|B>_s<seed>/`. No test track was evaluated. "
      "The validation tracks took part in the version choice, so their numbers are optimistic; the 9 never-trained real tracks did not.\n")
    n_rows = sum(len(d["rounds"]["rows"]) + (len(d["full"]["rows"]) if d["full"] else 0) for d in data.values())
    n_err = sum(sum(1 for r in d["rounds"]["rows"] if r.get("error")) + (d["full"]["n_errors"] if d["full"] else 0) for d in data.values())
    w(f"Evaluation rows in all files: {n_rows}; error rows: {n_err}; none dropped. Seeds found: " + ", ".join(f"{k[0]}{k[1]}" for k in sorted(data)) + ".\n")

    w("## Run record\n")
    rows = []
    for (arm, seed), d in sorted(data.items()):
        st = txt(d["dir"] / "start.txt").splitlines()
        sm = d["summary"]
        rows.append((f"{arm}{seed}", st[0] if st else "not recorded", st[1] if len(st) > 1 else "not recorded", txt(d["dir"] / "exit.txt"),
                     f"{sm.get('wall_s', float('nan')):.0f}" if sm else "n/a", f"{sm.get('parent_hwm_mb', float('nan')):.0f}" if sm else "n/a",
                     d["meta"].get("method_sha256", "n/a")[:16], d["meta"].get("rollout_job", "n/a"), txt(d["dir"] / "free_before.txt").replace("\n", " ; ")))
    w(table(["run", "started", "ended", "exit", "wall s", "parent peak MB", "method_sha256", "rollout job", "free -h before"], rows))
    w("")

    # ------------------------------------------------------------------ completed tracks
    def counts(rows_, tag, hold, groups_):
        out = {}
        for g in groups_:
            rr = [r for r in rows_ if r["tag"] == tag and r["hold"] == hold and r["group"] == g]
            out[g] = (sum(int(r["valid"]) for r in rr), len(rr))
        return out

    w("## Tracks completed (full evaluation, network alone, the query mode of the arm)\n")
    w("Versions: bc = behaviour cloning only; dagger8 = last round; chosen = the version picked by the rule of the plan on the validation tracks. "
      "Intervals are Wilson 95 %. Original = the saved version of the original run, evaluated in the same two ways in `studies/hold_check` "
      "(every control step = hold 1; every 5 control steps = hold 5).\n")
    rows = []
    for seed in (0, 1, 2):
        wn = f"s{seed}"
        for hold in (1, 5):
            c = {g: sum(int(orig_eval[hold][(wn, t)]["valid"]) for t in orig_groups[g]) for g in GROUPS}
            rows.append((f"original run {seed}", f"saved version, hold {hold}") + tuple(ci(c[g], len(orig_groups[g])) for g in GROUPS))
    for (arm, seed), d in sorted(data.items()):
        if not d["full"]:
            continue
        for label in ("bc", "dagger8", "chosen"):
            tag = d["full"]["labels"][label]
            c = counts(d["full"]["rows"], tag, d["full"]["hold"], list(d["full"]["groups"]))
            rows.append((f"{arm}{seed}", f"{label} ({tag}), hold {d['full']['hold']}") + tuple(ci(*c[g]) if g in c else "n/a" for g in GROUPS))
    w(table(["run", "version"] + GROUPS, rows))
    w("")

    # ------------------------------------------------------------------ validation gap
    w("## Validation tracks: gap to the benchmark lap (chosen version)\n")
    w("Benchmarks (seconds), source `data_aux/val_B/<track>.json`: " + "; ".join(f"{t} {bench[t]:.3f} ({bnote[t]})" for t in VALTR) + ".")
    w("Gap = lap2 / benchmark - 1, in percent. An invalid evaluation has no lap time.\n")
    gaps = {}
    rows = []
    for (arm, seed), d in sorted(data.items()):
        if not d["full"]:
            continue
        tag = d["full"]["labels"]["chosen"]
        for t in VALTR:
            r = [x for x in d["full"]["rows"] if x["tag"] == tag and x["track"] == t]
            if not r:
                continue
            r = r[0]
            if r["valid"]:
                gaps[(arm, seed, t)] = r["lap2"] / bench[t] - 1
                rows.append((f"{arm}{seed}", tag, t, f"{bench[t]:.3f}", f"{r['lap2']:.3f} s, {100 * gaps[(arm, seed, t)]:+.2f} %"))
            else:
                rows.append((f"{arm}{seed}", tag, t, f"{bench[t]:.3f}", f"invalid ({r['reason']})"))
    w(table(["run", "version", "track", "benchmark s", "lap2, gap"], rows))
    w("")

    # ------------------------------------------------------------------ per round
    w("## Per round (network alone)\n")
    w("Completed tracks of the validation group (4), the never-trained real tracks (9) and the heavily trained real tracks (8) for each of the nine "
      "versions, at the query mode of the arm; arm A also at hold 1. Score = 100 x validation completed + 10 x mean validation fitness; "
      "the chosen version is marked with *.\n")
    for (arm, seed), d in sorted(data.items()):
        sel = d["sel"]
        hs = d["rounds"]["holds"]
        head = ["version", "score", "VAL", "POOL-UNTAUGHT", "HEAVY"] + ([f"hold {h} VAL / POOL / HEAVY" for h in hs if h != sel["hold"]])
        rows = []
        for t in [x for x in TAGS if x in sel["versions"]]:
            c = counts(d["rounds"]["rows"], t, sel["hold"], REAL)
            row = [t + (" *" if t == sel["chosen"] else ""), f"{sel['versions'][t]['score']:.2f}"] + [f"{c[g][0]} / {c[g][1]}" for g in REAL]
            for h in hs:
                if h != sel["hold"]:
                    c2 = counts(d["rounds"]["rows"], t, h, REAL)
                    row.append(" / ".join(str(c2[g][0]) for g in REAL))
            rows.append(row)
        w(f"### {arm}{seed}: {ARM_NAME[arm]}, hold {sel['hold']}\n")
        w(table(head, rows))
        w(f"\nMost validation tracks completed by any of the nine versions (an upper bound, chosen after the fact): {sel['best_possible_val_completed']} of {len(d['rounds']['groups']['VAL'])}.\n")

    # ------------------------------------------------------------------ reproduction
    w("## Arm A reproduction check\n")
    w("Passed if, for every seed of arm A and every one of the nine rounds, the four validation tracks evaluated here at hold 1 give a valid flag, "
      "failure reason, second-lap time and travelled distance identical (float equality) to the selection evaluation stored in the original "
      "`train_log.jsonl` (`sel`). Also reported: the same comparison against the new run's own `train_log.jsonl`, the sample counts and the last "
      "fit loss of every round, and the weights of the original saved version against the matching checkpoint.\n")
    rep_ok, rep_n = True, 0
    rows = []
    for seed in (0, 1, 2):
        d = data.get(("A", seed))
        if not d:
            continue
        olog = [json.loads(l) for l in (ROOT / "studies/rg2_eval/run" / ORIG_DIR[seed] / "train_log.jsonl").read_text().splitlines()]
        otag = {("bc" if r["stage"] == "bc" else f"dagger{r['round']}"): r for r in olog}
        ntag = {("bc" if r["stage"] == "bc" else f"dagger{r['round']}"): r for r in d["log"]}
        for t in [x for x in TAGS if x in d["sel"]["versions"]]:
            if t not in otag:
                continue
            mine = {r["track"]: r for r in d["rounds"]["rows"] if r["tag"] == t and r["hold"] == 1 and r["group"] == "VAL"}
            same_orig = all(mine[tr]["valid"] == otag[t]["sel"][tr]["valid"] and mine[tr]["reason"] == otag[t]["sel"][tr]["reason"] and
                            mine[tr]["lap2"] == otag[t]["sel"][tr]["lap2"] and mine[tr]["s_end"] == otag[t]["sel"][tr]["s_end"] for tr in mine)
            same_new = (t in ntag) and all(mine[tr]["valid"] == ntag[t]["sel"][tr]["valid"] and mine[tr]["lap2"] == ntag[t]["sel"][tr]["lap2"] and
                                           mine[tr]["s_end"] == ntag[t]["sel"][tr]["s_end"] for tr in mine)
            same_n = (t in ntag) and ntag[t]["samples"] == otag[t]["samples"]
            same_loss = (t in ntag) and ntag[t]["loss_last"] == otag[t]["loss_last"] and ntag[t]["loss_first"] == otag[t]["loss_first"]
            rep_ok = rep_ok and same_orig
            rep_n += 1
            rows.append((f"A{seed}", t, f"{len(mine)} tracks", "identical" if same_orig else "DIFFERENT", "identical" if same_new else "different or no log",
                         f"{ntag[t]['samples']} vs {otag[t]['samples']}" if t in ntag else "n/a", "identical" if same_loss else "different or no log"))
    w(table(["run", "version", "validation tracks", "hold-1 evaluation vs original log", "vs new log", "samples (new vs original)", "fit loss"], rows))
    w(f"\nRounds compared: {rep_n}. Result: {'passed' if rep_ok and rep_n else 'NOT passed' if rep_n else 'not evaluated'}.\n")
    try:
        import numpy as np
        wrows = []
        for seed in (0, 1, 2):
            d = data.get(("A", seed))
            if not d:
                continue
            z = np.load(ROOT / "studies/rg2_eval/run" / ORIG_DIR[seed] / "policy_alone.npz")
            tg = str(z["meta_tag"])
            p = d["dir"] / f"ckpt_{tg}.npz"
            if p.exists():
                y = np.load(p)
                same = all(np.array_equal(z[k], y[k]) for k in z.files if not k.startswith("meta_"))
                wrows.append((f"A{seed}", tg, "identical" if same else "DIFFERENT"))
        if wrows:
            w(table(["run", "original saved version", "weights vs new checkpoint of the same round"], wrows))
            w("")
    except Exception as e:                         # pragma: no cover
        w(f"(weight comparison not run: {e})\n")

    # ------------------------------------------------------------------ arm C validity
    w("## Arm C validity check\n")
    w("Arm C changes only the DAgger rounds, so its behaviour-cloning round must equal that of arm A with the same seed: the first row of "
      "`train_log.jsonl` (`samples`, `loss_first`, `loss_last`) and the weights of `ckpt_bc.npz` identical. A difference means an implementation error and "
      "the results of arm C do not count.\n")
    rows, c_ok = [], True
    try:
        import numpy as np
        for seed in (0, 1, 2):
            dc, da = data.get(("C", seed)), data.get(("A", seed))
            if not dc or not da or not dc["log"] or not da["log"]:
                continue
            r0c, r0a = dc["log"][0], da["log"][0]
            same_row = all(r0c[k] == r0a[k] for k in ("samples", "loss_first", "loss_last"))
            zc, za = np.load(dc["dir"] / "ckpt_bc.npz"), np.load(da["dir"] / "ckpt_bc.npz")
            same_w = all(np.array_equal(zc[k], za[k]) for k in za.files if not k.startswith("meta_"))
            c_ok = c_ok and same_row and same_w
            rows.append((f"C{seed} vs A{seed}", "identical" if same_row else "DIFFERENT", "identical" if same_w else "DIFFERENT"))
    except Exception as e:                         # pragma: no cover
        w(f"(not run: {e})\n")
    if rows:
        w(table(["runs", "first log row (samples, loss_first, loss_last)", "weights of ckpt_bc.npz"], rows))
        w(f"\nResult: {'passed' if c_ok else 'NOT passed (arm C does not count)'}.\n")
    else:
        w("Not evaluated (arm A and arm C of the same seed are not both present).\n")

    # ------------------------------------------------------------------ fit to the labels
    w("## Fit to the labels (descriptive, not a reading)\n")
    w("On a fixed set of teacher-driven states (8 heavily trained tracks, no noise, fixed seeds) with the label of the arm: RMSE (steering / "
      "throttle-brake, action units) of the network output against the label, and of \"copy the previous command\" against the label.\n")
    rows = []
    for (arm, seed), d in sorted(data.items()):
        f = run / f"labelfit_{arm}_s{seed}.json"
        if not f.exists():
            continue
        lf = jload(f)
        cp = lf["copy_previous_rmse"]
        for lab in ("bc", "chosen"):
            v = lf["versions"][lab]["network_rmse"]
            rows.append((f"{arm}{seed}", f"{lab} ({lf['versions'][lab]['tag']})", lf["n_states"], f"{v[0]:.4f} / {v[1]:.4f}", f"{cp[0]:.4f} / {cp[1]:.4f}"))
    w(table(["run", "version", "states", "network vs label", "copy previous command vs label"], rows) if rows else "Not run.")
    w("\nThe file `policy_alone.npz` in each training folder is the version that `train.py` itself chose (no hold, with the safety-layer term); it is not "
      "the version of this check. Only `selection_*.json` and `ckpt_*.npz` are used here.\n")

    # ------------------------------------------------------------------ readings
    w("## Readings fixed in the plan, applied literally (chosen version of each seed)\n")
    w("Strict goal: all four validation tracks valid and each within 5 % of its benchmark lap (absolute gap). Relaxed goal (reported in the table only): "
      "the mean absolute gap over the validation tracks that were completed is at most 5 % (at least one completed). Reading 2, \"the inconsistency is "
      "enough to explain the validation failures\": at least two of the three seeds of the arm complete all four validation tracks and each of those "
      "seeds completes at least 3 of the 9 never-trained real tracks (the validation tracks took part in the version choice, so their completions are an "
      "upper bound; 3 and 2 are arbitrary thresholds). Reading 3, \"the negative result still holds\": no seed completes all four validation tracks and "
      "every seed completes at most 2 of the 9 never-trained real tracks. Otherwise: mixed.\n")
    verdicts, strict_any = {}, {}
    for arm in "ABC":
        seeds = [s for s in (0, 1, 2) if (arm, s) in data and data[(arm, s)]["full"]]
        if not seeds:
            continue
        rows, good, nstand, strict_seeds = [], 0, 0, []
        for s in seeds:
            d = data[(arm, s)]
            tag = d["full"]["labels"]["chosen"]
            c = counts(d["full"]["rows"], tag, d["full"]["hold"], ["VAL", "POOL-UNTAUGHT"])
            gp = [abs(gaps[(arm, s, t)]) for t in VALTR if (arm, s, t) in gaps]
            nv, npool = c["VAL"][0], c["POOL-UNTAUGHT"][0]
            strict = nv == len(VALTR) and all(g <= 0.05 for g in gp)
            relaxed = bool(gp) and sum(gp) / len(gp) <= 0.05
            msg = f"{100 * sum(gp) / len(gp):.2f} %" if gp else "n/a"
            good += int(nv == len(VALTR) and npool >= 3)
            nstand += int(nv < len(VALTR) and npool <= 2)
            if strict:
                strict_seeds.append(s)
            rows.append((f"{arm}{s}", tag, f"{nv} / 4", f"{npool} / 9", msg, "met" if strict else "not met", "met" if relaxed else "not met"))
        w(f"### {ARM_NAME[arm]}\n")
        w(table(["run", "chosen version", "validation completed", "never-trained real completed", "mean abs gap (completed)", "strict goal", "relaxed goal"], rows))
        complete = len(seeds) == 3
        if good >= 2:
            v = "explains"
        elif nstand == len(seeds) and complete:
            v = "stands"
        else:
            v = "mixed"
        verdicts[arm] = v if complete else v + " (provisional: fewer than three seeds)"
        strict_any[arm] = strict_seeds
        text = {"explains": "the inconsistency is enough to explain the validation failures", "stands": "the negative result still holds", "mixed": "mixed (no conclusion)"}
        w(f"\nSeeds satisfying reading 2 (all four validation tracks and at least 3 never-trained real tracks): {good} of {len(seeds)}. "
          f"Reading for this arm: **{text[v]}**{'' if complete else ' (provisional: fewer than three seeds present)'}.\n")
        if strict_seeds:
            w(f"A seed reached the strict goal ({', '.join(f'{arm}{s}' for s in strict_seeds)}): by the plan the remaining trainings and evaluations are still run, "
              "and the paper is not changed until this has been decided.\n")
    w("### Summary across the arms (fixed in the plan)\n")
    base = lambda x: x.split(" ")[0]
    need = [arm for arm in verdicts if (arm in "AC" and base(verdicts[arm]) == "explains") or (arm == "B" and base(verdicts[arm]) == "explains") or strict_any.get(arm)]
    if need:
        w(f"**Needs a decision** (arm(s) {', '.join(need)}: reading 2 met, or a seed reached the strict goal). The remaining runs are finished as planned; the paper is not changed.\n")
    elif all(arm in verdicts and verdicts[arm] == "stands" for arm in "AC"):
        w("**The negative result still holds after removing the inconsistency**: arms A and C (the two single-factor arms) both satisfy reading 3. "
          "Arm B is reported next to them with the limit stated in the plan (its label is close to the previous command).\n")
    else:
        w("**Mixed**: " + "; ".join(f"arm {k}: {v}" for k, v in sorted(verdicts.items())) + ". Reported as it is; no conclusion.\n")
    w("If the reproduction check of arm A passed, the nine versions of every seed of arm A are the nine versions of the original run, so the three seeds of "
      "arm A are not new repetitions: arm A answers whether any of the nine versions does better when it is run the way it was trained.\n")

    # ------------------------------------------------------------------ descriptive comparisons
    w("## Descriptive comparisons fixed in the plan (no thresholds)\n")
    w("Behaviour cloning only (bc) against the last round (dagger8), completed tracks by group, and the most validation tracks completed by any of the nine versions.\n")
    rows = []
    for (arm, seed), d in sorted(data.items()):
        if not d["full"]:
            continue
        for lab in ("bc", "dagger8"):
            tag = d["full"]["labels"][lab]
            c = counts(d["full"]["rows"], tag, d["full"]["hold"], list(d["full"]["groups"]))
            rows.append((f"{arm}{seed}", lab) + tuple(f"{c[g][0]} / {c[g][1]}" if g in c else "n/a" for g in GROUPS) + (d["sel"]["best_possible_val_completed"],))
    w(table(["run", "version"] + GROUPS + ["best validation completed, any of 9"], rows))
    w("")
    dev = run / "deviations.md"
    w("## Deviations from the plan\n")
    w(dev.read_text().strip() if dev.exists() else "None recorded.")
    print("\n".join(L))


if __name__ == "__main__":
    main()
