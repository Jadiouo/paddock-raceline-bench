"""Throughput of the simulators on the CPU (CPU time based, so a loaded host does not distort the per-core figure).
    CUDA_VISIBLE_DEVICES= python methods/G/bench.py --out results_v2/rg_smoke/bench_cpu.json
Reports control steps (20 ms) per CPU-second: numpy ruler (1 core), torch batched BatchSim/TorchEnv for N = 64, 256, 1024
(float32, float64; 1 torch thread).  --device cuda is for the user's queued GPU measurement (see report), never run by the smoke test.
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

from env import GenEnv, EnvCfg
from tenv import TorchEnv, TEnvCfg
from harness_v2 import splits


def numpy_env(track, n=6000):
    e = GenEnv(track, seed=0)
    e.reset()
    for _ in range(300):
        _, _, te, tr, _ = e.step([0.0, 0.3])
        if te or tr:
            e.reset()
    p, w = time.process_time(), time.time()
    for _ in range(n):
        _, _, te, tr, _ = e.step([0.0, 0.3])
        if te or tr:
            e.reset()
    return {"ctrl_steps_per_cpu_s": n / (time.process_time() - p), "ctrl_steps_per_wall_s": n / (time.time() - w)}


def torch_env(track, N, dtype, device, reps, graph=False):
    env = TorchEnv([track], N, TEnvCfg(), device, dtype, seed=0)
    if graph:
        env.sim.enable_cuda_graph()
    a = torch.zeros(N, 2, device=device)
    a[:, 1] = 0.3
    env.step(a)
    if device != "cpu":
        torch.cuda.synchronize()
    p, w = time.process_time(), time.time()
    for _ in range(reps):
        env.step(a)
    if device != "cpu":
        torch.cuda.synchronize()
    steps = N * reps * env.cfg.action_repeat
    return {"N": N, "ctrl_steps_per_cpu_s": steps / (time.process_time() - p), "ctrl_steps_per_wall_s": steps / (time.time() - w),
            "policy_step_wall_s": (time.time() - w) / reps}


BENCH_TRACKS = ("sakhir", "oschersleben", "brandshatch", "sepang", "spielberg", "sochi", "zandvoort", "montreal")   # training group only


def sync(dev):
    if str(dev).startswith("cuda"):
        torch.cuda.synchronize()


def ppo_bench(N, device, dtype, T, iters, graph=False, tracks=BENCH_TRACKS):
    """tdyn + tenv + PPO on `device`: control steps/s of (a) the environment alone (random actions), (b) rollout collection
    (policy forward + value + env), (c) a full PPO iteration (collect + update), and the peak VRAM (max_memory_allocated)."""
    from ppo import ActorCritic, PPOCfg, collect_t, update
    from obs_lib import OBS_DIM
    import teach
    dev = torch.device(device)
    if dev.type == "cuda":
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()
    plans = {t: teach.load_plan(t) for t in tracks if t in teach.available_plans()}
    env = TorchEnv(list(tracks), N, TEnvCfg(), device, dtype, seed=0, plans=plans)
    if graph:
        env.sim.enable_cuda_graph()
    rep = env.cfg.action_repeat
    pcfg = PPOCfg()
    ac = ActorCritic(OBS_DIM, 2, pcfg).to(dev)
    opt = torch.optim.Adam(ac.parameters(), lr=1e-4, eps=1e-5)
    gen = torch.Generator().manual_seed(0)
    a = torch.zeros(N, 2, device=dev); a[:, 1] = 0.3
    for _ in range(3):
        env.step(a)
    sync(dev)
    t0 = time.time()
    for _ in range(T):
        env.step(a)
    sync(dev)
    t_env = time.time() - t0
    obs = env.obs()
    batch, obs = collect_t(env, ac, 2, pcfg, obs)            # warm-up (allocations, cudnn)
    update(ac, opt, batch, pcfg, dev, gen)
    sync(dev)
    t_col = t_upd = 0.0
    for _ in range(iters):
        t0 = time.time()
        batch, obs = collect_t(env, ac, T, pcfg, obs)
        sync(dev)
        t1 = time.time()
        st = update(ac, opt, batch, pcfg, dev, gen)
        sync(dev)
        t2 = time.time()
        t_col += t1 - t0
        t_upd += t2 - t1
    steps = N * T * rep
    out = {"N": N, "T": T, "iters": iters, "graph": graph, "dtype": str(dtype),
           "env_only_ctrl_steps_per_s": steps / t_env,
           "collect_ctrl_steps_per_s": steps * iters / t_col,
           "ppo_iter_ctrl_steps_per_s": steps * iters / (t_col + t_upd),
           "t_collect_s_per_iter": t_col / iters, "t_update_s_per_iter": t_upd / iters,
           "finite": bool(np.isfinite(st["pg"]) and np.isfinite(st["vf"]))}
    if dev.type == "cuda":
        out["vram_peak_MiB"] = torch.cuda.max_memory_allocated() / 2 ** 20
        out["vram_reserved_peak_MiB"] = torch.cuda.max_memory_reserved() / 2 ** 20
    del env, ac, opt, batch
    return out


def check_graph(device, dtype, N=256, steps=40, tracks=BENCH_TRACKS):
    """CUDA-graph BatchSim vs eager BatchSim: same seed, same (pseudo-random but fixed) action sequence, compare observations,
    rewards and termination flags step by step (resets included).  Returns the max absolute differences."""
    out = {}
    envs = []
    for graph in (False, True):
        env = TorchEnv(list(tracks), N, TEnvCfg(), device, dtype, seed=3)
        if graph:
            env.sim.enable_cuda_graph()
        envs.append(env)
    g = torch.Generator(device=device).manual_seed(11)
    o_diff = r_diff = 0.0
    t_diff = 0
    for k in range(steps):
        a = (torch.rand(N, 2, device=device, generator=g) * 2 - 1) * 0.6
        a[:, 1] = a[:, 1].abs() * 0.8
        res = [e.step(a) for e in envs]
        o_diff = max(o_diff, float((res[0][0] - res[1][0]).abs().max()))
        r_diff = max(r_diff, float((res[0][1] - res[1][1]).abs().max()))
        t_diff += int((res[0][2] != res[1][2]).sum())
    return {"N": N, "steps": steps, "max_abs_obs_diff": o_diff, "max_abs_reward_diff": r_diff, "n_term_flag_mismatches": t_diff}


def main_ppo(a):
    dev = a.device
    res = {"mode": "ppo", "device": dev, "torch": torch.__version__, "tracks": list(BENCH_TRACKS), "rows": []}
    if dev.startswith("cuda"):
        res["gpu"] = torch.cuda.get_device_name(0)
        res["gpu_total_MiB"] = torch.cuda.get_device_properties(0).total_memory / 2 ** 20
    t_all = time.time()
    for n in a.sizes.split(","):
        row = ppo_bench(int(n), dev, getattr(torch, a.dtype), a.rollout, a.iters, a.cuda_graph)
        row["wall_s"] = time.time() - t_all
        res["rows"].append(row)
        print(json.dumps(row), flush=True)
    res["total_wall_s"] = time.time() - t_all
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(res, indent=1))
    return res


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None)
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--cuda-graph", action="store_true")
    ap.add_argument("--sizes", default="64,256,1024")
    ap.add_argument("--reps", type=int, default=2)
    ap.add_argument("--ppo", action="store_true", help="tdyn+tenv+PPO benchmark (steps/s, peak VRAM) instead of the simulator microbenchmark")
    ap.add_argument("--check-graph", action="store_true", help="CUDA-graph vs eager equivalence of TorchEnv.step")
    ap.add_argument("--dtype", default="float32")
    ap.add_argument("--rollout", type=int, default=16, help="policy steps per PPO iteration (--ppo)")
    ap.add_argument("--iters", type=int, default=2, help="timed PPO iterations (--ppo)")
    a = ap.parse_args(argv)
    if a.check_graph:
        r = check_graph(a.device, getattr(torch, a.dtype))
        print(json.dumps(r))
        if a.out:
            Path(a.out).write_text(json.dumps(r, indent=1))
        return r
    if a.ppo:
        return main_ppo(a)
    torch.set_num_threads(1)
    track = sorted(splits.TRAIN)[0]
    res = {"track": track, "device": a.device, "torch": torch.__version__, "threads": 1}
    if a.device == "cpu":
        res["numpy_ruler_1core"] = numpy_env(track)
    for dt in ("float32", "float64"):
        res[f"torch_{dt}"] = [torch_env(track, int(n), getattr(torch, dt), a.device, a.reps, a.cuda_graph) for n in a.sizes.split(",")]
    txt = json.dumps(res, indent=1)
    if a.out:
        Path(a.out).write_text(txt)
    print(txt)


if __name__ == "__main__":
    main()
