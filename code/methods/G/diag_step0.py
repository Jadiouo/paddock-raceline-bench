"""Step-0 diagnosis (phase B): on the validation tracks where the student fails, look at the 400 m before the failure.
Per 10 m: e_v = vx - v_qs(s) (v_qs = geometry-only quasi-steady speed profile with NOMINAL parameters: lateral limit a_lat = 0.85 mu0 g,
braking 0.7 mu0 g, acceleration 0.35 g, forward/backward passes on the cleaned curvature), |n| / w_free (offset over the free half-width on
the side the car is on), and the recoverable boundary: the simulator state is handed to the reference controller; s* = the first
snapshot (going forward in s) from which EVERY later hand-over fails ("point of no return"), plus the first single failing hand-over.
Validation tracks only.

    python methods/G/diag_step0.py --policy P.npz --val norisring silverstone moscowraceway --out f.json
"""
import argparse
import json
import math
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


def v_qs_profile(tr, p):
    mu, g = p["mu0_f"], p["g"]
    a_lat, a_dec, a_acc = 0.85 * mu * g, 0.7 * mu * g, 0.35 * g
    kap = tr.kappa_clean if tr.kappa_clean is not None else tr.kappa
    from scipy.ndimage import uniform_filter1d, maximum_filter1d
    ks = uniform_filter1d(kap, size=max(1, int(round(10.0 / tr.ds))), mode="wrap")
    env = maximum_filter1d(np.abs(ks), size=max(1, int(round(20.0 / tr.ds))), mode="wrap")
    v = np.minimum(np.sqrt(a_lat / np.maximum(env, 1e-4)), 85.0)
    N, ds = tr.N, tr.ds
    for _ in range(2):
        for k in range(N - 1, -N, -1):
            i, j = k % N, (k + 1) % N
            v[i] = min(v[i], math.sqrt(v[j] ** 2 + 2 * a_dec * ds))
    for _ in range(2):
        for k in range(0, 2 * N):
            i, j = k % N, (k + 1) % N
            v[j] = min(v[j], math.sqrt(v[i] ** 2 + 2 * a_acc * ds))
    return v


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--policy", required=True)
    ap.add_argument("--val", nargs="+", default=["norisring", "silverstone", "moscowraceway"])
    ap.add_argument("--back", type=float, default=400.0)
    ap.add_argument("--ahead", type=float, default=300.0)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    params = prm.load_params()
    c = OL.consts_from_params(params)
    net = OL.NumpyMLP(a.policy)
    hw = 0.5 * params["width"]
    out = {}
    for name in a.val:
        if name not in splits.VAL:
            raise SystemExit("validation tracks only")
        tr = trk.load_track(name)
        feat = OL.TrackFeat.from_track(tr)
        vqs = v_qs_profile(tr, params)
        gb = OL.Gearbox(c)
        sim = simmod.Simulator(tr, params, laps=2)
        snaps, nxt = [], 0.0
        while not sim.finished:
            o = sim.obs()
            s_unw = float(sim.S[simmod.S_SUNW])
            if s_unw >= nxt:
                snaps.append((s_unw, DG.clone_sim(sim)))
                nxt = s_unw + 10.0
            d, F = OL.shield(net(OL.build_obs(o, feat, c)), o, c)
            sim.step(d, F, int(gb(o)))
        s_fail = float(sim.S[simmod.S_SUNW])
        rows = []
        for s0, sm in snaps:
            if s0 < s_fail - a.back:
                continue
            o = sm.obs()
            n = o["n"]
            wfree = (sm.S[simmod.S_WL] if n >= 0 else sm.S[simmod.S_WR]) - hw
            ref = ReferenceController(name, params)
            m = DG.clone_sim(sm)
            ok = True
            while not m.finished and m.S[simmod.S_SUNW] < s0 + a.ahead:
                d, F, g = ref.act(m.obs())
                m.step(d, F, int(g))
            ok = not (m.finished and not m.result()["valid"])
            rows.append(dict(s=s0, to_fail=s_fail - s0, e_v=o["vx"] - float(tr.interp(vqs, s0)), vx=o["vx"], vqs=float(tr.interp(vqs, s0)),
                             n_over_wfree=abs(n) / max(wfree, 0.1), n=n, recoverable=bool(ok)))
        # point of no return: first row from which every later hand-over fails
        pnr = None
        for i in range(len(rows)):
            if all(not r["recoverable"] for r in rows[i:]):
                pnr = rows[i]["s"]
                break
        first_fail = next((r["s"] for r in rows if not r["recoverable"]), None)
        pre = [r for r in rows if pnr is not None and pnr - 100.0 <= r["s"] <= pnr]
        out[name] = {"s_fail": s_fail, "point_of_no_return": pnr, "first_failed_handover": first_fail, "rows": rows,
                     "first_ev_gt_2_before_pnr": next((r["s"] for r in pre if r["e_v"] > 2.0), None),
                     "first_nw_gt_0p7_before_pnr": next((r["s"] for r in pre if r["n_over_wfree"] > 0.7), None)}
        print(name, "s_fail=%.0f pnr=%s first_fail=%s ev>2 at %s |n|/w>0.7 at %s" % (s_fail, pnr, first_fail, out[name]["first_ev_gt_2_before_pnr"],
                                                                                    out[name]["first_nw_gt_0p7_before_pnr"]))
    Path(a.out).write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
