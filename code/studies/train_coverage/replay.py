"""Replay of the episode collection of one training run (studies/train_coverage/PLAN.md): where along the centre line did the training samples lie?

    CUDA_VISIBLE_DEVICES= .venv/bin/python3 -B studies/train_coverage/replay.py --seed S --out DIR [--workers N]      (run from the repository root)

Nothing is trained.  The original training (`methods/G/train.py`, with the argument list of `studies/consistent_rate/train_consistent.py`, which is that of
`studies/rg2_eval/run/cmds/run_w8.sh`) is run with three things replaced from outside; nothing under `methods/G` is edited:

  (a) `dagger.fit` loads the network that the stored run saved after that stage (`ckpt_bc.npz`, `ckpt_dagger1.npz`, ... of `studies/consistent_rate/run/armA_s<seed>`) into
      the actor instead of fitting it.  The next round is therefore driven by the same network as in the stored run, and every other call of `train.main` (the shares, the
      episode tables of `ep_rng`, the seeds of the jobs, the order of the tracks) is the original one.
  (b) `train.Run.consider` (the evaluation on the validation tracks) and `train.reference_times` are replaced by functions that do nothing.  No validation track is driven.
  (c) `dagger.shadow_label` is wrapped: it is called once for every training sample (`dagger.py`, the line before `X.append(obs)`), and the wrapper first reads the unwrapped
      centre-line position `sim.S[S_SUNW]` of the car.  `dagger.rollout_job` is wrapped to write, for every job on an auxiliary track, the 10 m bin counts of those positions
      (and, if the size allows, the positions) to a small file, which `dagger.collect` (wrapped) collects in the parent.  Neither wrapper draws a random number or changes a value.

The rollouts of the eight heavily trained tracks (and their mirrored twins) are run as in the original, because the sample counts of a round (check V2) and the random
streams are those of the whole list of tracks; their positions are not recorded.

Outputs in --out: `train_log.jsonl` (one row per stage, written by `train.py`, compared with the stored log by `validity_check.py`), `config.json`, `bin_counts.npz`
(keys "<stage>|<track>", int64), `positions.npz` (only if all of them are at most 20 MB), `meta.json`.

--only-tracks a,b and --stages bc are for the test of the code path only: every job of another track returns at once without driving, so the sample counts and the
rows of the other tracks are not those of the run.
"""
import argparse
import json
import os
import shutil
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "methods" / "G"))
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

import coverage_lib as CL

TRAIN_TRACKS = ("austin,brandshatch,catalunya,hockenheim,melbourne,mexicocity,montreal,nuerburgring,oschersleben,sakhir,"
                "saopaulo,sepang,shanghai,sochi,spielberg,yasmarina,zandvoort")
POSITIONS_MAX_BYTES = 20_000_000
MAX_WORKERS = 3


def parser():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True, choices=list(CL.SEEDS))
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--stages", default="bc,dagger")
    ap.add_argument("--only-tracks", default=None, help="test of the code path only: comma list of auxiliary track names (base names); the others are not driven")
    return ap


def argv_of(a, out):
    """The argument list of `methods/G/train.py`: that of train_consistent.py (= run_w8.sh), arm A; epochs are as there, but no fit is run."""
    return ["--tracks", TRAIN_TRACKS,
            "--aux-tracks", "data_aux/teacher/train_set.json", "--aux-dir", "data_aux/tracks", "--plan-dir", "data_aux/teacher_plans",
            "--launch-ramp-m", "150", "--weighting", "uniform", "--teacher-share", "0.5", "--mirror-tracks", "--select", "alone",
            "--seed", str(a.seed), "--workers", str(a.workers), "--stages", a.stages,
            "--bc-episodes", "3000", "--bc-epochs", "40", "--dagger-rounds", "8", "--dagger-episodes", "2000", "--dagger-epochs", "20",
            "--monitor-tracks", "3", "--out", str(out)]


def main(argv=None):
    a = parser().parse_args(argv)
    if os.environ.get("CUDA_VISIBLE_DEVICES") != "":
        raise SystemExit("refused: CPU only; start with CUDA_VISIBLE_DEVICES= (empty)")
    if a.workers > MAX_WORKERS or a.workers < 1:
        raise SystemExit(f"refused: at most {MAX_WORKERS} workers")
    out = Path(a.out)
    if (out / "train_log.jsonl").exists():
        raise SystemExit(f"refused: {out}/train_log.jsonl exists (train.py appends to its log; use an empty folder)")
    out.mkdir(parents=True, exist_ok=True)
    ckpt_dir = ROOT / CL.CKPT_RUN[a.seed]
    ref_log = [json.loads(l) for l in (ROOT / CL.ORIGINAL_RUN[a.seed] / "train_log.jsonl").read_text().splitlines() if l.strip()]
    only = set(a.only_tracks.split(",")) if a.only_tracks else None

    import train as TR
    import dagger as DG
    import mirror as MR
    import aux_tracks as AX
    import obs_lib as OL
    import torch
    from ruler_v2.sim import S_SUNW

    state = {"call": -1, "fit": 0, "dir": None}
    results = {"counts": {}, "n": {}, "pos": {}, "len": {}, "timing": {}}
    rec, rec_ep, rec_len = [], [], [0.0]         # the positions (and episode numbers) of the job running in this process (a forked worker has its own copy)

    # ------------------------------------------------------------------ (c) the record of the positions
    orig_shadow, orig_rollout, orig_collect = DG.shadow_label, DG.rollout_job, DG.collect

    def shadow_label(env, teacher, rep):
        s_unw, length = float(env.sim.S[S_SUNW]), float(env.track.length)
        if s_unw % length != env.obs_raw["s"]:                # timing: the state read here is the state the observation (appended next) was built from
            raise RuntimeError(f"position {s_unw % length!r} differs from the position {env.obs_raw['s']!r} of the observation")
        rec.append(s_unw)
        rec_ep.append(env.n_ep)
        rec_len[0] = length
        return orig_shadow(env, teacher, rep)

    def rollout_job(job):
        base = MR.base_name(job["track"])
        if only is not None and base not in only:
            return {"X": np.zeros((0, OL.OBS_DIM), np.float32), "Y": np.zeros((0, 2), np.float32), "W": None,
                    "stats": {"track": job["track"], "episodes": 0, "terminated": 0, "ctrl_steps": 0, "progress_m": 0.0},
                    "worker": {"pid": os.getpid(), "module_ramp": DG.LAUNCH_RAMP_M, "teacher_ramp": DG.LAUNCH_RAMP_M, "x0_n_at_s0": 0.0, "rss_mb": DG._rss_mb()}}
        rec.clear()
        rec_ep.clear()
        res = orig_rollout(job)
        s, eps = np.asarray(rec, dtype=np.float64), np.asarray(rec_ep)
        n_x = len(res["X"])
        # the number of positions equals the number of samples this job added to the data set, in as many episodes as the job reports, and the distance covered
        # between the first and the last sample of an episode accounts for the job's metres driven (progress_m) up to the last policy step (at most 10 m)
        starts = np.r_[0, np.flatnonzero(np.diff(eps)) + 1] if len(eps) else np.zeros(0, dtype=np.int64)
        ends = np.r_[starts[1:], len(eps)] - 1
        gap = res["stats"]["progress_m"] - float((s[ends] - s[starts]).sum()) if len(eps) else float("nan")
        if len(s) != n_x or len(res["Y"]) != n_x or len(starts) != res["stats"]["episodes"] or not abs(gap) <= CL.GAP_M_PER_EPISODE * len(starts):
            raise RuntimeError(f"recording of {job['track']}: {len(s)} positions, {n_x} samples, {len(starts)} episodes against {res['stats']['episodes']}, progress gap {gap!r} m")
        if AX.AUX_RE.match(base):
            length = rec_len[0]
            np.savez(Path(state["dir"]) / f"{job['track']}__{job['seed']}.npz", s=np.mod(s, length).astype(np.float32),
                     counts=CL.bin_counts(s, length), L=np.float64(length), n=np.int64(len(s)), n_x=np.int64(n_x), gap=np.float64(gap), episodes=np.int64(len(starts)))
        return res

    def collect(tracks, n_episodes, seed0, beta, noise, student_arrays, workers, *args, **kw):
        state["call"] += 1
        c = state["call"]
        stage = CL.STAGES[c]
        # the wiring: the stage, the noise level, beta and the network that drives are those of the stored run
        if c < 2:
            ok = student_arrays is None and beta == 1.0 and noise == (0.02, 0.05)[c]
        else:
            tag = CL.TAGS[c - 2]
            z = np.load(ckpt_dir / f"ckpt_{tag}.npz")
            ok = (student_arrays is not None and beta == 0.3 * 0.5 ** (c - 2) and noise == 0.02 and len(student_arrays) == 3
                  and all(np.array_equal(student_arrays[i][0], z[f"W{i}"]) and np.array_equal(student_arrays[i][1], z[f"b{i}"]) for i in range(3)))
        if not ok:
            raise RuntimeError(f"replay wiring wrong at collect call {c} ({stage}): beta {beta}, noise {noise}, student {'set' if student_arrays is not None else 'None'}")
        d = out / "jobs" / f"c{c}"
        d.mkdir(parents=True, exist_ok=True)
        state["dir"] = str(d)
        res = orig_collect(tracks, n_episodes, seed0, beta, noise, student_arrays, workers, *args, **kw)
        for f in sorted(d.glob("*.npz")):
            z = np.load(f)
            name = f.stem.split("__")[0]
            key = f"{stage}|{name}"
            results["counts"][key] = results["counts"].get(key, 0) + z["counts"]
            results["pos"].setdefault(key, []).append(z["s"])
            results["n"][key] = results["n"].get(key, 0) + int(z["n"])
            tm = results["timing"].setdefault(key, [0, 0, 0.0, 0])
            tm[0] += int(z["n"]); tm[1] += int(z["n_x"]); tm[2] += float(z["gap"]); tm[3] += int(z["episodes"])
            results["len"][name] = float(z["L"])
        shutil.rmtree(d)
        return res

    DG.shadow_label, DG.rollout_job, DG.collect = shadow_label, rollout_job, collect

    # ------------------------------------------------------------------ (a) the networks of the stored run instead of a fit
    def fit(actor, X, Y, epochs, *args, **kw):
        i = state["fit"]
        state["fit"] += 1
        tag = CL.TAGS[i]
        if only is None and len(X) != ref_log[i]["samples"]:
            (out / "FAILED.txt").write_text(f"{tag}: {len(X)} samples, the stored log has {ref_log[i]['samples']}; the replay is not the stored run\n")
            raise RuntimeError(f"replay differs from the stored run at {tag}: {len(X)} samples against {ref_log[i]['samples']}")
        z = np.load(ckpt_dir / f"ckpt_{tag}.npz")
        lin = [m for m in actor if isinstance(m, torch.nn.Linear)]
        with torch.no_grad():
            for j, m in enumerate(lin):
                m.weight.copy_(torch.from_numpy(z[f"W{j}"].astype(np.float32)))
                m.bias.copy_(torch.from_numpy(z[f"b{j}"].astype(np.float32)))
        back = TR.actor_arrays(actor)
        if not all(np.array_equal(back[j][0], z[f"W{j}"]) and np.array_equal(back[j][1], z[f"b{j}"]) for j in range(3)):
            raise RuntimeError(f"the weights of {tag} were not loaded exactly")
        return [0.0]

    DG.fit = fit

    # ------------------------------------------------------------------ (b) no validation tracks are driven
    TR.Run.consider = lambda self, ac, tag, meta: None
    TR.reference_times = lambda tracks: {}

    t0 = time.time()
    rc = 1
    try:
        rc = TR.main(argv_of(a, out))
    finally:
        shutil.rmtree(out / "jobs", ignore_errors=True)
        counts = {k: np.asarray(v, dtype=np.int64) for k, v in results["counts"].items()}
        np.savez_compressed(out / "bin_counts.npz", **counts)
        pos = {k: np.concatenate(v) for k, v in results["pos"].items()}
        size = sum(v.nbytes for v in pos.values())
        if 0 < size <= POSITIONS_MAX_BYTES:
            np.savez_compressed(out / "positions.npz", **pos)
        (out / "meta.json").write_text(json.dumps({
            "seed": a.seed, "stages": CL.STAGES[:state["call"] + 1], "bin_m": CL.BIN_M, "only_tracks": sorted(only) if only else None, "wall_s": time.time() - t0,
            "positions_bytes": size, "positions_kept": bool(0 < size <= POSITIONS_MAX_BYTES), "lengths": results["len"], "n_samples": results["n"], "timing": results["timing"],
            "method_sha256": TR.PROV["method_sha256"], "commit": TR.PROV["commit"], "ckpt_dir": CL.CKPT_RUN[a.seed], "reference_log": CL.ORIGINAL_RUN[a.seed]}, indent=1))
    return rc


if __name__ == "__main__":
    sys.exit(main())
