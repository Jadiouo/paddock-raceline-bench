"""Evaluation of one saved network on one track with a hold length H: the in-process two-lap run of studies/hold_check/eval_hold.py
(same controller class `_HoldCtl`, same simulator loop as `ruler_v2.sim.run_policy`), plus the distance driven at the end of the run, which the
selection score needs.  The network alone; the safety layer is not run.  Test tracks are refused by name and by group.

With hold H the network is queried at control steps 0, H, 2H, ... of the evaluation and its output is kept for the steps in between; the
rate limiter and the gearbox run at every control step.  H = 1 is the existing evaluation.  `s_end` is the unwrapped travelled distance
`Simulator.S[S_SUNW]` at the end of the run, the same quantity as `lap_eval` returns in `methods/G/env.py`.
"""
import json
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "methods" / "G"), str(ROOT / "studies" / "rg2_eval"), str(ROOT / "studies" / "hold_check"), str(ROOT)]

import eval_hold as EH                         # _HoldCtl, TEST_NAMES (the verified hold evaluation)
import aux_tracks as AT
from ruler_v2.sim import Simulator, S_SUNW
from ruler_v2.track import load_track
from harness_v2 import splits

HEAVY = ["brandshatch", "melbourne", "oschersleben", "sakhir", "saopaulo", "sepang", "spielberg", "zandvoort"]
POOL = ["austin", "catalunya", "hockenheim", "mexicocity", "montreal", "nuerburgring", "shanghai", "sochi", "yasmarina"]
VAL = ["ims", "norisring", "silverstone", "moscowraceway"]
GROUP_DESC = {"VAL": "4 validation tracks", "POOL-UNTAUGHT": "9 real tracks of the training pool that were never taught",
              "HEAVY": "8 heavily trained real tracks", "AUX-TRAINED": "234 lightly trained auxiliary tracks",
              "AUX-HELDOUT": "20 held-back auxiliary tracks"}
TAGS = ["bc"] + [f"dagger{k}" for k in range(1, 9)]


def aux_lists():
    trained = json.loads((ROOT / "data_aux" / "teacher" / "train_set.json").read_text())["usable"]
    held = [l.strip() for l in (ROOT / "data_aux" / "teacher_retry" / "legal_list.txt").read_text().splitlines()
            if l.strip() and not l.strip().startswith("#")]
    return trained, held


def groups(full):
    """group name -> track list.  full=False: the 21 real tracks only (selection and per-round tables); full=True: all 275."""
    g = {"VAL": VAL, "POOL-UNTAUGHT": POOL, "HEAVY": HEAVY}
    if full:
        g["AUX-TRAINED"], g["AUX-HELDOUT"] = aux_lists()
    names = [t for v in g.values() for t in v]
    if any(t.strip().lower() in EH.TEST_NAMES or t in splits.TEST for t in names):
        raise SystemExit("refused: test-group track")
    if len(set(names)) != len(names):
        raise SystemExit("duplicate track names")
    return g


def install(track_dir):
    trained, held = aux_lists()
    AT.install_track_dir(track_dir, ROOT / "data_aux" / "tracks", sorted(set(trained) | set(held)))


def run_one(name, weights, hold):
    if name.strip().lower() in EH.TEST_NAMES or name in splits.TEST:
        raise SystemExit("refused: test-group track")
    tr = load_track(name)
    ctl = EH._HoldCtl(tr, weights, hold)
    sim = Simulator(tr, None, None, False)
    while not sim.finished:
        delta, Fx, gear = ctl.act(sim.obs())
        sim.step(delta, Fx, gear)
    res = sim.result()
    return {"valid": bool(res["valid"]), "reason": res["reason"], "lap2": res["lap2"], "s_end": float(sim.S[S_SUNW]),
            "track_length": float(res["track_length"]), "steps": int(ctl.k), "t_end": float(res["t_end"]),
            "min_margin": res["min_margin"]}


def job(j):
    """j: dict(tag, weights, hold, track, group).  A failing job becomes an error row (valid = False)."""
    base = {"tag": j["tag"], "hold": int(j["hold"]), "group": j["group"], "track": j["track"]}
    try:
        r = run_one(j["track"], j["weights"], j["hold"])
        return {**base, **r, "error": None}
    except SystemExit:
        raise
    except Exception:
        return {**base, "valid": False, "reason": "ERROR", "lap2": None, "s_end": None, "track_length": None, "steps": None,
                "t_end": None, "min_margin": None, "error": traceback.format_exc()[-600:]}
