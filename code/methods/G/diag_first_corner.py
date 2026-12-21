"""Why does the student fail at the first corner of a VALIDATION track?  (phase B diagnosis; validation tracks only, never test.)

For each validation track the student (policy.npz) drives from the real start until it fails or `--max-s` metres.  Per decision (10 Hz):
state, student action, the reference controller's action at the same state (conservative centre-line Stanley follower), and the
OOD score of the observation: distance to the nearest of `--ref-n` observations the TEACHER produced on the training tracks
(normalised by the per-feature std), compared with the same score for held-out training-track student rollouts.
It also reports which observation features are outside the training range at the failure.  No test track is read.

    python methods/G/diag_first_corner.py --policy P.npz --plan-dir D --val ims norisring silverstone moscowraceway --out f.json
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import obs_lib as OL
import dagger as DG
from teach import to_action
from env import GenEnv, EnvCfg
from ruler_v2 import params as prm, sim as simmod, track as trk
from ruler_v2.controllers.reference import ReferenceController
from harness_v2 import splits

NAMES = (["vx", "vy", "r", "n", "dpsi", "ml", "mr", "delta", "Fx"] + [f"gear{i}" for i in range(6)]
         + [f"k{int(d)}" for d in OL.PREVIEW_M] + ["rpm", "shift", "width40", "lathint", "outlap"])


def train_obs(tracks, plan_dir, n_eps, workers):
    X, _, _, _ = DG.collect(tracks, n_eps, 777, 1.0, 0.03, None, workers, plan_dir=plan_dir)
    return X


def run_student(net, name, max_s, params, tplan=None):
    tr = trk.load_track(name)
    feat = OL.TrackFeat.from_track(tr)
    c = OL.consts_from_params(params)
    gb = OL.Gearbox(c)
    ref = ReferenceController(name, params)
    teacher = None
    if tplan and (Path(tplan) / f"{name}.npz").exists():
        from teach import Teacher
        teacher = Teacher(name, tplan, mode="RB")
    sim = simmod.Simulator(tr, params, laps=2)
    rows = []
    k = 0
    while not sim.finished and sim.S[simmod.S_SUNW] < max_s:
        o = sim.obs()
        x = OL.build_obs(o, feat, c)
        a = net(x)
        if k % 5 == 0:
            d_r, F_r, _ = ref.act(o)
            a_ref = to_action(d_r, F_r, c)
            a_t = None
            if teacher is not None:
                d_t, F_t, _ = teacher.act(dict(o))
                a_t = to_action(d_t, F_t, c).tolist()
            rows.append(dict(a_teacher=a_t, t=o["t"], s=o["s"], n=o["n"], vx=o["vx"], dpsi=o["dpsi"], kappa30=float(feat.interp(feat.kappa, o["s"] + 30)),
                             a=a.tolist(), a_ref=a_ref.tolist(), x=x))
        d, F = OL.shield(a, o, c)
        sim.step(d, F, int(gb(o)))
        k += 1
    r = sim.result()
    return rows, r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--policy", required=True)
    ap.add_argument("--plan-dir", required=True)
    ap.add_argument("--val", nargs="+", default=sorted(splits.VAL))
    ap.add_argument("--max-s", type=float, default=1500.0)
    ap.add_argument("--ref-n", type=int, default=40)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--teacher-plan-dir", default=None, help="DIAGNOSIS ONLY: a validation-track plan (silverstone, existing B solve) to label the student's states")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    for t in a.val:
        if t not in splits.VAL:
            raise SystemExit("validation tracks only")
    params = prm.load_params()
    net = OL.NumpyMLP(a.policy)
    teach_tracks = sorted(p.stem for p in Path(a.plan_dir).glob("*.npz"))
    Xt = train_obs(teach_tracks, a.plan_dir, a.ref_n, a.workers)
    mu, sd = Xt.mean(0), Xt.std(0) + 1e-3
    Z = (Xt - mu) / sd
    lo, hi = np.percentile(Xt, 0.5, axis=0), np.percentile(Xt, 99.5, axis=0)
    rng = np.random.default_rng(0)
    sub = Z[rng.choice(len(Z), min(len(Z), 60000), replace=False)]

    def ood(x):
        z = (x - mu) / sd
        return float(np.sqrt(((sub - z) ** 2).sum(1).min()))
    # held-out training-track student rollouts: reference level of the OOD score
    base = []
    for t in teach_tracks[:3]:
        rows, _ = run_student(net, t, 1500.0, params)
        base += [ood(r["x"]) for r in rows[::4]]
    out = {"train_ood_median": float(np.median(base)), "train_ood_p95": float(np.percentile(base, 95)), "tracks": {}}
    for t in a.val:
        rows, res = run_student(net, t, a.max_s, params, a.teacher_plan_dir)
        oo = [ood(r["x"]) for r in rows]
        last = rows[-1]
        fa = [i for i, v in enumerate(last["x"]) if v < lo[i] or v > hi[i]]
        diff = [float(np.abs(np.array(r["a"]) - np.array(r["a_ref"])).max()) for r in rows]
        out["tracks"][t] = {"result": {"valid": bool(res["valid"]), "reason": res["reason"]}, "s_fail": last["s"], "n_decisions": len(rows),
                            "ood_median": float(np.median(oo)), "ood_max": float(np.max(oo)), "ood_at_fail": oo[-1],
                            "features_out_of_train_range_at_fail": [NAMES[i] for i in fa],
                            "last_rows": [{k: (round(v, 3) if isinstance(v, float) else [round(q, 3) for q in v] if isinstance(v, list) else v)
                                           for k, v in r.items() if k != "x"} for r in rows[-70:]],
                            "mean_abs_action_gap_to_teacher": (float(np.mean([np.abs(np.array(r["a"]) - np.array(r["a_teacher"])).max() for r in rows])) if rows[0]["a_teacher"] else None),
                            "mean_abs_action_gap_to_reference": float(np.mean(diff)), "max_gap_last12": float(np.max(diff[-12:]))}
    Path(a.out).write_text(json.dumps(out, indent=1))
    for t, v in out["tracks"].items():
        print(t, v["result"], "s_fail=%.0f" % v["s_fail"], "ood med/max/fail=%.2f/%.2f/%.2f" % (v["ood_median"], v["ood_max"], v["ood_at_fail"]),
              "out_of_range:", v["features_out_of_train_range_at_fail"])
    print("train ood median %.2f p95 %.2f" % (out["train_ood_median"], out["train_ood_p95"]))


if __name__ == "__main__":
    main()
