"""Equivalence of the batched torch dynamics (tdyn.py) with the frozen numpy ruler, command-by-command.

The commands of the REFERENCE controller driving the frozen Simulator on each track are recorded (state after every 20 ms
control step), then replayed unchanged into BatchSim (one car per track, all in one batch).  Reported: the maximum / RMS
per-step state differences, the final-state difference and (when the run lasts two laps) the lap-2 time difference.
CPU only unless a device is given.  Usage:
    CUDA_VISIBLE_DEVICES= python methods/G/equiv.py --tracks a,b --dtype float64 --steps 0 --out file.json
(`--steps 0` = two full laps).
"""
import argparse
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
if str(HERE.parents[1]) not in sys.path:
    sys.path.append(str(HERE.parents[1]))

import numpy as np
import torch

from ruler_v2 import params as prm, sim as simmod, track as trk
from ruler_v2.controllers.reference import ReferenceController
from tdyn import TrackBank, BatchSim


def record(track, max_steps=0):
    tr = trk.load_track(track)
    c = ReferenceController(track)
    s = simmod.Simulator(tr)
    cmds, states = [], []
    while not s.finished and (max_steps == 0 or len(cmds) < max_steps):
        o = s.obs()
        d, F, g = c.act(o)
        s.step(d, F, g)
        cmds.append((d, F, g))
        S = s.S
        states.append([S[simmod.S_X], S[simmod.S_Y], S[simmod.S_PSI], S[simmod.S_VX], S[simmod.S_VY], S[simmod.S_R],
                       S[simmod.S_N], S[simmod.S_SUNW], float(s.I[simmod.I_K])])
    return cmds, np.array(states), s.result()


def replay(tracks, recs, dtype, device="cpu"):
    bank = TrackBank(tracks, device)
    tid = torch.arange(len(tracks), device=device)
    bs = BatchSim(bank, tid, device=device, dtype=dtype)
    p = prm.load_params()
    idx = torch.arange(len(tracks), device=device)
    z = torch.zeros(len(tracks), dtype=torch.float64, device=device)
    bs.place(idx, z, z, z, z + p["v0"], int(round(p["gear0"])), line=True)
    n = min(len(r[0]) for r in recs)
    out = np.zeros((n, len(tracks), 9))
    t0 = time.time()
    for t in range(n):
        d = torch.tensor([r[0][t][0] for r in recs], dtype=dtype, device=device)
        F = torch.tensor([r[0][t][1] for r in recs], dtype=dtype, device=device)
        g = torch.tensor([r[0][t][2] for r in recs], dtype=torch.long, device=device)
        bs.step(d, F, g)
        out[t] = torch.stack([bs.X, bs.Y, bs.psi, bs.vx.double(), bs.vy.double(), bs.r.double(), bs.n, bs.s,
                              bs.k.double()], dim=1).cpu().numpy()
    return out, bs, time.time() - t0


def compare(tracks, recs, out, bs):
    n = out.shape[0]
    res = {}
    names = ("X", "Y", "psi", "vx", "vy", "r", "n", "s", "gear")
    for i, t in enumerate(tracks):
        ref = recs[i][1][:n]
        diff = out[:, i, :] - ref
        diff[:, 2] = (diff[:, 2] + np.pi) % (2 * np.pi) - np.pi
        valid = np.ones(n, dtype=bool)
        r = {"steps": n, "max_abs": {k: float(np.max(np.abs(diff[:, j]))) for j, k in enumerate(names)},
             "rms": {k: float(np.sqrt(np.mean(diff[:, j] ** 2))) for j, k in enumerate(names)},
             "final_abs": {k: float(abs(diff[-1, j])) for j, k in enumerate(names)},
             "gear_mismatch_steps": int(np.sum(np.abs(diff[:, 8]) > 0.5)),
             "pos_err_max_m": float(np.max(np.hypot(diff[:, 0], diff[:, 1])))}
        ref_res = recs[i][2]
        tc1, tc2 = float(bs.tc1[i]), float(bs.tc2[i])
        if ref_res["lap2"] is not None and not np.isnan(tc2):
            r["lap2_ref"], r["lap2_torch"] = ref_res["lap2"], tc2 - tc1
            r["lap2_abs_err_s"] = abs(tc2 - tc1 - ref_res["lap2"])
        r["torch_code"] = int(bs.code[i])
        res[t] = r
    return res


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--tracks", required=True)
    ap.add_argument("--dtype", default="float64")
    ap.add_argument("--steps", type=int, default=0)
    ap.add_argument("--out", default=None)
    ap.add_argument("--device", default="cpu")
    a = ap.parse_args(argv)
    torch.set_num_threads(2)
    tracks = a.tracks.split(",")
    recs = [record(t, a.steps) for t in tracks]
    out, bs, wall = replay(tracks, recs, getattr(torch, a.dtype), a.device)
    res = compare(tracks, recs, out, bs)
    res["_meta"] = {"dtype": a.dtype, "device": a.device, "wall_s": wall, "control_steps": int(out.shape[0])}
    txt = json.dumps(res, indent=1)
    if a.out:
        Path(a.out).write_text(txt)
    print(txt)


if __name__ == "__main__":
    main()
