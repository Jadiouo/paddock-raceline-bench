"""Timing helper of V2-S5 (not a test module).  Run by test_s_runtime.py as a fresh interpreter,
`NUMBA_NUM_THREADS=1 python -I -B bench_s5.py <inproc|closed|cold> <tmpdir> <scope-copy>`, and prints ONE JSON object.

inproc  one lap of control replay: the lap-1 controls of the v1 reference controller (recorded on the v1
        Simulator) are replayed on the frozen-v1 Simulator and on the v2 Simulator in the degenerate
        configuration D0 (same controls, gear 1); additionally the v2 reference controller's own lap-1 controls on
        the v2 Simulator with the default parameters.  Each timing = median of 5 wall-clock runs of
        Simulator.step only.
closed  wall clock of a full closed-loop standard scoring (reference policy as a subprocess, two laps, k = 0),
        v2 (integrity checked against the temporary scope copy, immune to concurrent edits of the working tree)
        and v1, median of 3 after one untimed warm-up each.
cold    first Simulator + first step in a fresh process with an empty numba cache.
"""
import json
import os
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT))
TRACK = "suzuka"
REPS = 5


def median_time(fn, reps):
    ts = []
    for _ in range(reps):
        t0 = time.perf_counter()
        fn()
        ts.append(time.perf_counter() - t0)
    return statistics.median(ts), ts


def inproc():
    import ruler.sim as s1
    import ruler.track as t1
    from ruler.controllers.reference import ReferenceController as Ref1
    import ruler_v3.sim as s2
    import ruler_v3.track as t2
    from ruler_v3.controllers.reference import ReferenceController as Ref2
    from ruler_v3.tests import oracle
    tr1, tr2 = t1.load_track(TRACK), t2.load_track(TRACK)
    s1.warmup(tr1)
    # v1 lap-1 controls on the v1 simulator
    c1 = Ref1(TRACK)
    sim = s1.Simulator(tr1)
    ctrl1 = []
    while not sim.finished and sim.obs()["lap"] == 0:
        d, F = c1.act(sim.obs())
        ctrl1.append((d, F))
        sim.step(d, F)
    # D0 parameters were derived on the flat ruler; under the v3 range rule a tier-A/B track runs 3D and the v1 controls
    # would leave the track.  S5 measures compute time, not lap time, so replay with flat=True.
    d0 = oracle.d0_params({"flat": True})
    s2.warmup(tr2, d0)
    s2.warmup(tr2)
    # v2 reference lap-1 controls on the v2 simulator (default parameters)
    c2 = Ref2(TRACK)
    sim = s2.Simulator(tr2)
    ctrl2 = []
    while not sim.finished and sim.obs()["lap"] == 0:
        d, F, g = c2.act(sim.obs())
        ctrl2.append((d, F, g))
        sim.step(d, F, g)
    out = {"n_steps_v1": len(ctrl1), "n_steps_v2": len(ctrl2)}
    state = {}

    def rep_v1():
        s = s1.Simulator(tr1)
        for d, F in ctrl1:
            s.step(d, F)
        state["v1"] = (s.finished, s.valid)

    def rep_v2_d0():
        s = s2.Simulator(tr2, d0)
        for d, F in ctrl1:
            s.step(d, F, 1)
        state["v2_d0"] = (s.finished, s.valid)

    def rep_v2():
        s = s2.Simulator(tr2)
        for d, F, g in ctrl2:
            s.step(d, F, g)
        state["v2"] = (s.finished, s.valid)

    for name, fn in (("v1", rep_v1), ("v2_d0", rep_v2_d0), ("v2", rep_v2)):
        fn()                                              # untimed pass
    for name, fn in (("v1", rep_v1), ("v2_d0", rep_v2_d0), ("v2", rep_v2)):
        out["t_" + name], out["ts_" + name] = median_time(fn, REPS)
    out["state"] = state
    return out


def closed(tmp, scope_copy):
    from ruler import score as sc1
    from ruler_v3 import score as sc2
    ref1 = ROOT / "ruler" / "controllers" / "reference_policy.py"
    ref2 = ROOT / "ruler_v3" / "controllers" / "reference_policy.py"
    tmp = Path(tmp)

    def run1():
        return sc1.score_policy(ref1, TRACK, "reference", k=0, results_dir=tmp / "r1")["record"]["standard"]["valid"]

    def run2():
        return sc2.score_policy(ref2, TRACK, "reference", k=0, results_dir=tmp / "r2", integrity_root=scope_copy)["record"]["standard"]["valid"]

    assert run1() and run2()
    out = {}
    for name, fn in (("v1", run1), ("v2", run2)):
        out["W_" + name], out["Ws_" + name] = median_time(fn, 3)
    return out


def cold():
    t0 = time.perf_counter()
    import ruler_v3.sim as s2
    import ruler_v3.track as t2
    t_import = time.perf_counter() - t0
    t0 = time.perf_counter()
    tr = t2.load_track(TRACK)
    s = s2.Simulator(tr)
    s.step(0.0, 0.0, s.gear0)
    return {"cold_s": time.perf_counter() - t0, "import_s": t_import, "numba_cache": os.environ.get("NUMBA_CACHE_DIR")}


if __name__ == "__main__":
    mode = sys.argv[1]
    res = inproc() if mode == "inproc" else closed(sys.argv[2], sys.argv[3]) if mode == "closed" else cold()
    import numba
    res["numba_threads"] = numba.config.NUMBA_NUM_THREADS
    print(json.dumps(res))
