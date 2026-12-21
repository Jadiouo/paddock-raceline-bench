"""Colab smoke test (UNAUDITED, provisional, not ranked).  Prints Python / torch versions and the GPU model, advances the
methods/G batched torch dynamics (TorchEnv) for --steps policy steps with N cars and writes a json result.

Run after `colab` login, through scripts/colab_job.py (preset `smoke`).  Also runs on CPU (use a small --n):
    CUDA_VISIBLE_DEVICES= .venv/bin/python -B scripts/colab_smoke.py --n 64 --steps 20 --out .scratch/smoke.json
"""
import argparse
import json
import platform
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "methods" / "G"))
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

import torch  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=4096)
    ap.add_argument("--steps", type=int, default=1000)
    ap.add_argument("--device", default="auto")
    ap.add_argument("--track", default=None, help="a training-group track (default: first of the sorted training set)")
    ap.add_argument("--out", default="colab_smoke.json")
    a = ap.parse_args(argv)

    from harness_v2 import splits
    from tenv import TorchEnv, TEnvCfg

    dev = ("cuda" if torch.cuda.is_available() else "cpu") if a.device == "auto" else a.device
    track = a.track or sorted(splits.TRAIN)[0]
    if track not in splits.TRAIN | splits.VAL:
        raise SystemExit(f"track {track!r} is not in the train/val group")
    gpu = torch.cuda.get_device_name(0) if dev.startswith("cuda") and torch.cuda.is_available() else None
    print(f"python {platform.python_version()}  torch {torch.__version__}  cuda_available={torch.cuda.is_available()}  "
          f"device={dev}  gpu={gpu}", flush=True)

    env = TorchEnv([track], a.n, TEnvCfg(), dev, torch.float32, seed=0)
    act = torch.zeros(a.n, 2, device=dev)
    act[:, 1] = 0.3
    env.step(act)                                   # warm-up (kernels / allocator)
    if dev.startswith("cuda"):
        torch.cuda.synchronize()
    t0 = time.time()
    for _ in range(a.steps):
        env.step(act)
    if dev.startswith("cuda"):
        torch.cuda.synchronize()
    dt = time.time() - t0
    rep = env.cfg.action_repeat
    res = {
        "status": "unaudited", "ranking": "none (provisional, not ranked)",
        "python": platform.python_version(), "torch": torch.__version__, "cuda_available": torch.cuda.is_available(),
        "device": dev, "gpu": gpu, "track": track, "N": a.n, "steps": a.steps, "action_repeat": rep, "dtype": "float32",
        "wall_s": dt, "steps_per_s": a.steps / dt, "car_ctrl_steps_per_s": a.n * a.steps * rep / dt,
    }
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1), flush=True)


if __name__ == "__main__":
    main()
