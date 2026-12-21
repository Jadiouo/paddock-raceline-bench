"""Validity checks of studies/prev_command/PLAN.md ("Validity checks").  The results of P1, P2 and P3 count only if these pass.

    python -B studies/prev_command/validity_check.py --stage V          the check before any P run: exit code 0 only if it passed
    python -B studies/prev_command/validity_check.py --stage all        every check that can be made with the files present (used by summarize.py)

V   The new code with nothing masked (mode OFF; the folder `run/V_s0`, behaviour cloning and correction round 1 of seed 0) must reproduce the stored arm C run of
    seed 0 (`studies/consistent_rate/run/armC_s0`): the weights of `ckpt_bc.npz` and `ckpt_dagger1.npz` equal element by element (float equality), the
    `samples`, `loss_first` and `loss_last` of the first two rows of `train_log.jsonl` equal, the argument list and track lists of `config.json` equal (except the
    output folder, the number of workers and the number of rounds), the `method_sha256` of `methods/G` equal.
P1  In every saved network of every P1 run the first-layer weights of the two previous-command inputs are exactly 0, and every fit recorded that they were.
P3  In every saved network of every P3 run the first-layer weights of input 7 are exactly 0 and those of input 8 are not all 0, and every fit recorded that.
P2  In every fit of every P2 run the share of masked samples is within 0.005 of the masking probability; the first-layer weights of the two inputs are not all 0.
T   Every P run: the training log has 9 rows (copying and 8 rounds), exit.txt says `exit 0`, summary.json exists, and the number of behaviour-cloning samples equals
    that of the arm C run of the same seed (the copying data do not depend on the fit).
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TAGS = ["bc"] + [f"dagger{k}" for k in range(1, 9)]
P_MASK = 0.5            # the masking probability of P2, fixed in PLAN.md


def jl(p):
    return [json.loads(l) for l in Path(p).read_text().splitlines() if l.strip()]


def same_weights(p, q):
    a, b = np.load(p), np.load(q)
    ks = [k for k in a.files if not k.startswith("meta_")]
    return set(ks) == {k for k in b.files if not k.startswith("meta_")} and all(np.array_equal(a[k], b[k]) for k in ks)


def check_V(run, cr):
    rows, ok = [], True
    v, c = run / "V_s0", cr / "armC_s0"
    if not (v / "train_log.jsonl").exists():
        return [("V_s0 present", "NOT RUN")], False
    ex = (v / "exit.txt").read_text().strip() if (v / "exit.txt").exists() else "missing"
    rows.append(("V_s0 exit.txt", ex))
    ok &= ex == "exit 0"
    lv, lc = jl(v / "train_log.jsonl"), jl(c / "train_log.jsonl")
    rows.append(("V_s0 log rows (copying + round 1)", str(len(lv))))
    ok &= len(lv) == 2
    for i, tag in enumerate(("bc", "dagger1")):
        same_row = i < len(lv) and all(lv[i][k] == lc[i][k] for k in ("samples", "loss_first", "loss_last"))
        same_w = (v / f"ckpt_{tag}.npz").exists() and same_weights(v / f"ckpt_{tag}.npz", c / f"ckpt_{tag}.npz")
        rows.append((f"{tag}: samples, loss_first, loss_last vs armC_s0", "identical" if same_row else "DIFFERENT"))
        rows.append((f"{tag}: weights vs armC_s0", "identical" if same_w else "DIFFERENT"))
        ok &= same_row and same_w
    cv, cc = json.loads((v / "config.json").read_text()), json.loads((c / "config.json").read_text())
    for d in (cv, cc):
        for k in ("out", "workers", "dagger_rounds"):
            d["args"].pop(k, None)
        d.pop("provenance", None)
    same_cfg = cv == cc
    rows.append(("config.json (arguments, track lists, shares, plan hashes) vs armC_s0", "identical" if same_cfg else "DIFFERENT"))
    ok &= same_cfg
    mv = json.loads((v / "driver_meta.json").read_text())["method_sha256"]
    mc = json.loads((c / "driver_meta.json").read_text())["method_sha256"]
    rows.append(("method_sha256 of methods/G, V_s0 vs armC_s0", "identical" if mv == mc else f"DIFFERENT ({mv[:16]} vs {mc[:16]})"))
    ok &= mv == mc
    ml = jl(v / "mask_log.jsonl") if (v / "mask_log.jsonl").exists() else []
    off = len(ml) == 2 and all(r["mode"] == "OFF" for r in ml)
    rows.append(("mask_log.jsonl: two fits, mode OFF", "yes" if off else "NO"))
    ok &= off
    return rows, ok


def check_P(run, cr, arm):
    rows, ok, present = [], True, False
    for s in (0, 1, 2):
        d = run / f"{arm}_s{s}"
        if not (d / "train_log.jsonl").exists():
            continue
        present = True
        ex = (d / "exit.txt").read_text().strip() if (d / "exit.txt").exists() else "missing"
        lg = jl(d / "train_log.jsonl")
        t_ok = ex == "exit 0" and len(lg) == 9 and (d / "summary.json").exists()
        lc = jl(cr / f"armC_s{s}" / "train_log.jsonl")
        bc_ok = len(lg) > 0 and lg[0]["samples"] == lc[0]["samples"]
        rows.append((f"{arm}{s}", "T: exit 0, 9 log rows, summary.json", "yes" if t_ok else f"NO ({ex}, {len(lg)} rows)"))
        rows.append((f"{arm}{s}", "T: copying samples equal arm C's", "yes" if bc_ok else "NO"))
        ok &= t_ok and bc_ok
        ml = jl(d / "mask_log.jsonl") if (d / "mask_log.jsonl").exists() else []
        if arm in ("P1", "P3"):
            c0, c1 = (7, 9) if arm == "P1" else (7, 8)
            Ws = [np.load(d / f"ckpt_{t}.npz")["W0"] for t in TAGS if (d / f"ckpt_{t}.npz").exists()]
            n_ck = len(Ws)
            zero_files = all(np.all(W[:, c0:c1] == 0.0) for W in Ws)
            live8 = True if arm == "P1" else all(np.any(W[:, 8] != 0.0) for W in Ws)
            zero_log = len(ml) == 9 and all(r["removed_inputs_first_layer_weights_all_zero"] for r in ml)
            what = "inputs 7, 8" if arm == "P1" else "input 7"
            rows.append((f"{arm}{s}", f"{arm}: weights of {what} exactly 0 in {n_ck} saved networks" + ("" if arm == "P1" else ", of input 8 not all 0"), "yes" if zero_files and live8 and n_ck == 9 else "NO"))
            rows.append((f"{arm}{s}", f"{arm}: every fit recorded them as 0 (9 fits)", "yes" if zero_log else "NO"))
            ok &= zero_files and live8 and n_ck == 9 and zero_log
        else:
            fr = [r["masked_fraction"] for r in ml if "masked_fraction" in r]
            fr_ok = len(fr) == 9 and all(abs(f - P_MASK) <= 0.005 for f in fr)
            nz = all(np.any(np.load(d / f"ckpt_{t}.npz")["W0"][:, 7:9] != 0.0) for t in TAGS if (d / f"ckpt_{t}.npz").exists())
            rows.append((f"{arm}{s}", f"P2: masked share in 9 fits within 0.005 of {P_MASK} (min {min(fr):.4f}, max {max(fr):.4f})" if fr else "P2: masked share", "yes" if fr_ok else "NO"))
            rows.append((f"{arm}{s}", "P2: weights of inputs 7, 8 not all 0", "yes" if nz else "NO"))
            ok &= fr_ok and nz
    return (rows, ok) if present else ([(arm, "all", "NOT RUN")], None)


def all_checks(run, cr):
    out = {}
    out["V"] = check_V(run, cr)
    for arm in ("P3", "P2", "P1"):
        out[arm] = check_P(run, cr, arm)
    return out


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
