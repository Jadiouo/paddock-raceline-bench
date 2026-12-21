"""Fine-tune curve: how much of the gap to a track-specific controller do a few practice laps close?

Starts from a trained checkpoint (`artifacts/best.pt` by default), continues PPO on ONE track only (episodes from the
real start line plus random starts, in-model disturbance as in training), and after each lap budget in `--laps`
evaluates the deterministic policy for the real two-lap scoring start (in-process Simulator).  The official number for
any point of the curve comes from harness_v2 with policy.py and the exported `<out>/policy_L<k>.npz`.

A "lap" of practice is `track length` metres of progress summed over all parallel envs (counted from the simulator's
progress, not from episodes), so budgets are comparable across tracks.

POLICY: this is a study run, NOT part of the audited generalist training.  Run it on a held-out track only AFTER the
final zero-shot evaluation of that track (SDD_v2 s7.2 B6: a used set is burned); the outcome is reported next to,
never merged into, the zero-shot rank (docs/SDD_v2_RG.md, D-7).  The smoke test uses training / validation tracks only.

    python methods/G/finetune.py --track <name> --ckpt methods/G/artifacts/best.pt --laps 0,1,3,10,30 --out <dir>
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
if str(HERE.parents[1]) not in sys.path:
    sys.path.append(str(HERE.parents[1]))

import torch

from harness_v2 import splits
from env import EnvCfg, lap_eval
from obs_lib import OBS_DIM, NumpyMLP
from ppo import PPOCfg, ActorCritic, collect, update, export_npz
from vec import ProcVecEnv
from train import reference_times, fitness


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--track", required=True)
    ap.add_argument("--ckpt", default=str(HERE / "artifacts" / "best.pt"))
    ap.add_argument("--laps", default="0,1,3,10,30")
    ap.add_argument("--out", required=True)
    ap.add_argument("--n-envs", type=int, default=24)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--rollout", type=int, default=128)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    t = a.track.strip().lower()
    if t not in splits.ALL:
        raise SystemExit("unknown track")
    budgets = sorted(float(x) for x in a.laps.split(","))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    torch.set_num_threads(1)
    torch.manual_seed(a.seed)
    pcfg, ecfg = PPOCfg(), EnvCfg()
    pcfg.lr = a.lr
    ac = ActorCritic(OBS_DIM, 2, pcfg)
    ck = torch.load(a.ckpt, map_location="cpu")
    ac.load_state_dict(ck["model"])
    opt = torch.optim.Adam(ac.parameters(), lr=pcfg.lr, eps=1e-5)
    gen = torch.Generator().manual_seed(a.seed)
    tref = reference_times([t])
    venv = ProcVecEnv([t], a.n_envs, a.workers, ecfg, seed=a.seed + 1)
    from ruler_v2.track import load_track
    L = float(load_track(t).length)
    rows, state = [], {"laps": 0.0, "steps": 0}

    def evaluate(tag):
        export_npz(ac, out / f"policy_{tag}.npz", {"laps": state["laps"]})
        r = lap_eval(t, NumpyMLP(out / f"policy_{tag}.npz"))
        row = {"laps": round(state["laps"], 3), "steps": state["steps"], "valid": bool(r["valid"]),
               "lap2": r["lap2"], "reason": r["reason"], "fit": fitness(r, tref.get(t)), "t_ref": tref.get(t)}
        rows.append(row)
        print(json.dumps(row), flush=True)

    try:
        evaluate("L0")
        for b in budgets:
            if b <= 0:
                continue
            while state["laps"] < b:
                batch = collect(venv, ac, a.rollout, pcfg, gen)
                update(ac, opt, batch, pcfg, torch.device("cpu"), gen)
                state["steps"] += batch["n_steps"]
                state["laps"] += batch["progress"] / L
            evaluate(f"L{int(b)}")
    finally:
        venv.close()
    (out / "curve.json").write_text(json.dumps({"track": t, "rows": rows}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
