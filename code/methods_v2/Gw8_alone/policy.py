"""Scoring-time controller of R-G: frozen weights, deterministic, takes only `--track`.

Protocol of SDD_v2 s4.3.1 (JSON lines on stdin / stdout).  Runs inside the scoring sandbox where ruler_v2 / harness_v2
cannot be imported: it reads the track geometry files and params_v2/gt3.yaml from RACELINE_ROOT (the only data the
controller may read), the frozen weights `artifacts/policy.npz` next to this file, and uses numpy only (no torch).

No dynamics rollout, no search, no state across runs: every command is one forward pass of the actor MLP on the local
observation of obs_lib.build_obs (own state, curvature preview, edge distances, previous command, gear state).
"""
import argparse
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import numpy as np

from obs_lib import TrackFeat, NumpyMLP, Gearbox, build_obs, shield, load_consts_file

WEIGHTS = HERE / "artifacts" / "policy.npz"


class GeneralistController:
    def __init__(self, track_name, root=None):
        root = Path(root or os.environ.get("RACELINE_ROOT") or HERE.parents[1])
        self.c = load_consts_file(root / "params_v2" / "gt3.yaml")
        self.feat = TrackFeat.from_dir(root / "data_v2" / "tracks" / track_name)
        self.net = NumpyMLP(WEIGHTS)
        self.gearbox = Gearbox(self.c)
        self.shield = None
        cf = HERE / "shield_config.json"
        if cf.exists():
            cfg = json.loads(cf.read_text())
            if cfg.get("enabled", False):
                from bshield import Shield          # receding-horizon backup shield (SDD_v2_RG s15); needs numba, no ruler_v2
                self.shield = Shield(root, track_name, cfg)

    def act(self, o):
        a = self.net(build_obs(o, self.feat, self.c))
        d, F = shield(a, o, self.c)
        cmd = (float(d), float(F), int(self.gearbox(o)))
        if self.shield is not None:
            cmd = self.shield.filter(o, cmd)
            cmd = (float(cmd[0]), float(cmd[1]), int(cmd[2]))
        return cmd


def serve(make):
    ctrl = None
    for line in sys.stdin:
        msg = json.loads(line)
        typ = msg.get("type")
        if typ == "init":
            ctrl = make(msg.get("track"))
        elif typ == "obs":
            d, F, g = ctrl.act(msg)
            sys.stdout.write(json.dumps({"delta": d, "Fx": F, "gear": g}) + "\n")
            sys.stdout.flush()
        elif typ == "end":
            break


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--track", required=True)
    a = ap.parse_args(argv)
    serve(lambda t: GeneralistController(t or a.track))


if __name__ == "__main__":
    main()
