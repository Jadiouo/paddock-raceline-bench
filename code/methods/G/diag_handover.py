"""Handover test (phase B diagnosis, validation tracks only): drive the student until it fails, then restart from the saved
simulator state `back` metres before the failure with (a) the reference controller (and (b) for silverstone the teacher plan, a
validation-track plan used for DIAGNOSIS ONLY).  If the expert survives from there, the student made an error between that point and
the failure; if the expert also fails, the state was already lost and the cause is upstream (how the student arrived there).

    python methods/G/diag_handover.py --policy P.npz --val silverstone norisring --back 400 250 150 80 --out f.json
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
from ruler_v2 import params as prm, sim as simmod, track as trk
from ruler_v2.controllers.reference import ReferenceController
from harness_v2 import splits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--policy", required=True)
    ap.add_argument("--val", nargs="+", default=["silverstone", "norisring"])
    ap.add_argument("--back", nargs="+", type=float, default=[400, 250, 150, 80])
    ap.add_argument("--teacher-plan-dir", default=None)
    ap.add_argument("--ahead", type=float, default=500.0)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    params = prm.load_params()
    net = OL.NumpyMLP(a.policy)
    c = OL.consts_from_params(params)
    out = {}
    for name in a.val:
        if name not in splits.VAL:
            raise SystemExit("validation tracks only")
        tr = trk.load_track(name)
        feat = OL.TrackFeat.from_track(tr)
        gb = OL.Gearbox(c)
        sim = simmod.Simulator(tr, params, laps=2)
        snaps = []
        k = 0
        while not sim.finished:
            o = sim.obs()
            if k % 25 == 0:
                snaps.append((float(sim.S[simmod.S_SUNW]), DG.clone_sim(sim), OL.Gearbox(c)))
                snaps[-1][2].t_last = gb.t_last
            a_ = net(OL.build_obs(o, feat, c))
            d, F = OL.shield(a_, o, c)
            sim.step(d, F, int(gb(o)))
            k += 1
        s_fail = float(sim.S[simmod.S_SUNW])
        res = {"s_fail": s_fail, "reason": sim.result()["reason"], "handover": {}}
        experts = {"reference": lambda: ReferenceController(name, params)}
        if a.teacher_plan_dir and (Path(a.teacher_plan_dir) / f"{name}.npz").exists():
            from teach import Teacher
            experts["teacher"] = lambda: Teacher(name, a.teacher_plan_dir, mode="RB")
        for back in a.back:
            cand = [s for s in snaps if s[0] <= s_fail - back]
            if not cand:
                continue
            s0, sim0, _ = cand[-1]
            for en, mk in experts.items():
                ex = mk()
                sm = DG.clone_sim(sim0)
                gb2 = OL.Gearbox(c)
                n = 0
                while not sm.finished and sm.S[simmod.S_SUNW] < s_fail + a.ahead:
                    o = sm.obs()
                    d, F, g = ex.act(dict(o)) if en == "teacher" else ex.act(o)
                    sm.step(d, F, int(g))
                    n += 1
                    if n > 60000:
                        break
                res["handover"][f"{en}_back{int(back)}"] = {"start_s": s0, "survived_to_s": float(sm.S[simmod.S_SUNW]), "failed": bool(sm.finished and not sm.result()["valid"]),
                                                            "reason": sm.result()["reason"] if sm.finished else None}
        out[name] = res
        print(name, json.dumps(res))
    Path(a.out).write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
