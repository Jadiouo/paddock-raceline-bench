"""Evaluation driver for the shield (R-G phase B): 2-lap runs in the in-process ruler Simulator with the REAL policy.py controller class
(student, student + shield, optionally the pure reference controller) on training / validation tracks.  Reports per track: valid, lap2,
override ticks / backup fraction, CPU seconds (process_time, includes numba compile when --cold).  Validation tracks are used for the
selection-style measurement only (SDD_v2 s4.1.4); test tracks are refused.

    python methods/G/eval_shield.py --weights P.npz --tracks ims norisring --modes student shield reference [--mirror] --out f.json
"""
import argparse
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import numpy as np

import obs_lib as OL
from ruler_v2 import params as prm
from ruler_v2.sim import run_policy
from ruler_v2.track import load_track, Track
from ruler_v2.controllers.reference import ReferenceController
from harness_v2 import splits


from mirror import mirror_track  # noqa: E402


class _Ctl:
    """policy.GeneralistController-like object on an in-memory Track (so mirrored tracks work); same code path as the scoring controller."""
    def __init__(self, tr, weights, shield_cfg, root):
        import policy as PO
        self.c = OL.consts_from_params(prm.load_params())
        self.feat = OL.TrackFeat.from_track(tr)
        self.net = OL.NumpyMLP(weights) if isinstance(weights, (str, Path)) else OL.NumpyMLP.from_arrays(weights)
        self.gearbox = OL.Gearbox(self.c)
        self.shield = None
        if shield_cfg:
            import bshield, vmodel
            self.shield = _InMemShield(tr, shield_cfg)

    def act(self, o):
        a = self.net(OL.build_obs(o, self.feat, self.c))
        d, F = OL.shield(a, o, self.c)
        cmd = (float(d), float(F), int(self.gearbox(o)))
        if self.shield is not None:
            cmd = self.shield.filter(o, cmd)
        return cmd


def _InMemShield(tr, cfg):
    import bshield, vmodel as VM
    from refctl import RefProfile, RefController
    from pathlib import Path as P_
    sh = bshield.Shield.__new__(bshield.Shield)
    sh.cfg = dict(bshield.DEFAULT, **cfg)
    sh.p = VM.load_params(P_(__file__).resolve().parents[2] / "params_v2" / "gt3.yaml")
    Pa = VM.params_array(sh.p)
    trk = VM.TrackArrays(tr.x, tr.y, tr.theta, tr.kappa, tr.wL, tr.wR, tr.length)
    kap = tr.kappa_clean if tr.kappa_clean is not None else tr.kappa
    sh.profs = [RefProfile(sh.p, kap, tr.length, lat_scale=sc) for sc in sh.cfg["backup_scales"]]
    sh.prof = sh.profs[0]
    sh.prof_env = RefProfile(sh.p, kap, tr.length, lat_scale=sh.cfg["env_lat_scale"])
    sh._warm_done = True
    sh.model = VM.ModelSim(Pa, sh.p["width"], trk, sub=int(sh.cfg["model_sub"]))
    sh.ref = RefController(sh.p, sh.prof)
    sh.reset()
    sh._warm()
    return sh


def run_one(name, mode, weights, mirror, shield_cfg, disturb=None, kind='std', scenario=None, seed=None):
    tr = load_track(name)
    if mirror:
        tr = mirror_track(tr)
    t0 = time.process_time()
    if mode == "reference":
        ctl = ReferenceController(name)
        if mirror:                                   # rebuild the geometry-derived arrays on the mirrored track
            from scipy.ndimage import uniform_filter1d
            ctl.track = tr
            kap = tr.kappa_clean if tr.kappa_clean is not None else tr.kappa
            ctl.kappa_s = uniform_filter1d(kap, size=max(1, int(round(10.0 / tr.ds))), mode="wrap")
            ctl.v_ref = ctl._speed_profile()
        res = run_policy(ctl.act, tr, disturb=disturb)
        stats = {}
    else:
        ctl = _Ctl(tr, weights, shield_cfg if mode == "shield" else None, None)
        res = run_policy(ctl.act, tr, disturb=disturb)
        stats = ctl.shield.stats() if ctl.shield is not None else {}
    cpu = time.process_time() - t0
    return {"kind": kind, "scenario": scenario, "seed": seed, "track": name, "mirror": mirror, "mode": mode, "valid": bool(res["valid"]), "reason": res["reason"], "lap2": res["lap2"],
            "s_end": res.get("t_end"), "min_margin": res.get("min_margin"), "cpu_s": cpu, **stats}


def job(j):
    return run_one(**j)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights", required=True)
    ap.add_argument("--tracks", nargs="+", required=True)
    ap.add_argument("--modes", nargs="+", default=["student", "shield"])
    ap.add_argument("--mirror", action="store_true")
    ap.add_argument("--horizon", type=float, default=5.0)
    ap.add_argument("--margin-min", type=float, default=0.4)
    ap.add_argument("--env-lat-scale", type=float, default=1.25)
    ap.add_argument("--env-k", type=float, default=1.05)
    ap.add_argument("--no-env", action="store_true")
    ap.add_argument("--k-seeds", type=int, default=0, help="in-model disturbance runs (K) per track/mode")
    ap.add_argument("--off-seeds", type=int, default=0, help="off-model runs per scenario (7 scenarios) per track/mode")
    ap.add_argument("--no-fast", action="store_true")
    ap.add_argument("--tick", type=int, default=10)
    ap.add_argument("--sub", type=int, default=2)
    ap.add_argument("--hold", type=float, default=1.5)
    ap.add_argument("--calm-off", action="store_true")
    ap.add_argument("--slip-brake", action="store_true")
    ap.add_argument("--backup-kind", default="ref", choices=["ref", "min"])
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    for t in a.tracks:
        if t in splits.TEST:
            raise SystemExit("refused: test-group track")
    import dagger as DG
    cfg = dict(horizon_s=a.horizon, margin_min=a.margin_min, env_lat_scale=a.env_lat_scale, env_k=a.env_k, speed_env=not a.no_env, hold_s=a.hold, calm_off=a.calm_off, slip_brake=a.slip_brake, fast_check=not a.no_fast, tick_steps=a.tick, model_sub=a.sub, backup_kind=a.backup_kind)
    jobs = [dict(name=t, mode=m, weights=a.weights, mirror=a.mirror, shield_cfg=cfg) for t in a.tracks for m in a.modes]
    if a.k_seeds or a.off_seeds:
        from ruler_v2.disturb import sample_disturbance, load_disturbance_cfg, sample_offmodel, scenario_names
        extra = []
        for t in a.tracks:
            for m in a.modes:
                for k in range(a.k_seeds):
                    extra.append(dict(name=t, mode=m, weights=a.weights, mirror=a.mirror, shield_cfg=cfg, kind="K", seed=5000 + k, disturb=sample_disturbance(5000 + k, load_disturbance_cfg())))
                for sc in (scenario_names() if a.off_seeds else []):
                    for k in range(a.off_seeds):
                        extra.append(dict(name=t, mode=m, weights=a.weights, mirror=a.mirror, shield_cfg=cfg, kind="off", scenario=sc, seed=7000 + k, disturb=sample_offmodel(7000 + k, sc)[1]))
        jobs = extra
    res = DG.pmap(job, jobs, a.workers)
    for r in res:
        print(json.dumps(r))
    Path(a.out).write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
