"""Generalist driver R-G, fast route: teacher -> student (BC, DAgger) then PPO fine-tuning (docs/SDD_v2_RG.md).

Started by the audited launcher (one command from scratch, fixed seeds, fixed thread count):

    python -m harness_v2.train_audited --method G --mode generalist --methods-dir methods

`--tracks` is passed by the launcher (the manifest's `train_tracks`).  Model selection tracks come from the manifest's
`selection_tracks` and are used ONLY to pick a checkpoint (an argmax over a score; the score never enters a loss, a gradient
or any fit).  Nothing here names a track; test-group tracks are refused before anything is loaded.

Stages (comma list `--stages`):
  bc       the teacher (LQR tracker of the OCP plan, teacher/) drives with action noise on the training tracks that have a
           plan; the student (local observation -> 2 actions at 10 Hz) regresses onto the teacher's command.
  dagger   rounds: the STUDENT drives, the teacher labels the visited states, data aggregated, student retrained.
  ppo      PPO fine-tuning on the batched torch simulator (tdyn.py / tenv.py), env + learner on `--device`.
Teacher plans are built offline (teacher/README.md) for training-group tracks only and shipped in teacher/plans/.

Device: `--device cpu` (default) or `--device cuda`.  CAUTION: the sandbox of train_audited allows writing only to the
method dir, TMPDIR and /dev/null, so /dev/nvidia* is probably NOT usable under the audited launcher (untested here).  GPU run
outside the audited launcher (study use; the result is `unaudited`), queued through the shared GPU queue (do not run directly):

    gpujob env OMP_NUM_THREADS=1 PYTHONHASHSEED=0 .venv/bin/python -B methods/G/train.py --device cuda \
        --tracks <comma list of training tracks> --stages ppo --ppo-envs 8192 --ppo-steps 1000000000

Outputs (under `artifacts/` next to this file): config.json, train_log.jsonl, policy.npz (the frozen weights policy.py loads:
best selection score), best.pt (actor+critic of that checkpoint), summary.json.
"""
import argparse
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
if str(HERE.parents[1]) not in sys.path:      # direct runs; train_audited already appended the repo root
    sys.path.append(str(HERE.parents[1]))

import numpy as np
import torch

from harness_v2 import splits
import dagger
import teach
import aux_tracks as AX
import mirror as MR
from env import lap_eval
from obs_lib import OBS_DIM, NumpyMLP
from ppo import PPOCfg, ActorCritic, export_npz, collect_t, update, RolloutBufs


def provenance():
    """What produced a checkpoint: git commit (env RG_COMMIT, else `git rev-parse` if the tree is a repository, else 'unknown') and
    method_sha256 = sha256 over the method directory's source / plan files (sorted relative paths + bytes; artifacts, caches, logs and
    tests excluded).  Written into config.json, every log row, policy.npz meta and best.pt.  Runs outside train_audited (Colab, the
    school machine) have no Landlock audit: they are `unaudited`."""
    import hashlib
    import os
    import subprocess
    h = hashlib.sha256()
    for f in sorted(HERE.rglob("*")):
        rel = f.relative_to(HERE)
        if not f.is_file() or any(x in ("artifacts", "__pycache__", "tests", ".pytest_cache") for x in rel.parts) or f.suffix in (".pyc", ".log") or f.name == "BUILD_COMMIT.txt":
            continue
        h.update(str(rel).encode() + b"\0" + f.read_bytes())
    commit = os.environ.get("RG_COMMIT")
    if not commit and (HERE / "BUILD_COMMIT.txt").exists():       # written by the launcher (no subprocess / .git access inside train_audited)
        commit = (HERE / "BUILD_COMMIT.txt").read_text().strip()
    if not commit:
        try:
            commit = subprocess.run(["git", "-C", str(HERE), "rev-parse", "HEAD"], capture_output=True, text=True, timeout=10).stdout.strip() or "unknown"
        except Exception:
            commit = "unknown"
    try:                                     # the launcher pops RACELINE_PHASE; the sealed guard knows the phase
        from harness_v2 import guard
        audited = guard.phase() == "train"
    except Exception:
        audited = False
    return {"commit": commit, "method_sha256": h.hexdigest(), "audited": bool(audited)}


def _hwm_mb():
    try:
        with open("/proc/self/status") as f:
            for ln in f:
                if ln.startswith("VmHWM"):
                    return int(ln.split()[1]) / 1024.0
    except OSError:
        pass
    return -1.0


def plan_hashes(names, plan_dir):
    """sha256 of every auxiliary plan file used (the plans live outside the method directory, so method_sha256 does not cover them)."""
    import hashlib
    return {t: hashlib.sha256(teach.plan_path(t, plan_dir).read_bytes()).hexdigest()[:16] for t in names}


def check_tracks(names, allow=None, allow_aux=False):
    """Refuse unknown names and every test-group track; returns the cleaned list.  (The launcher and the API guard
    refuse them too -- this is the method's own check, before any file is touched.)
    R-G2: with allow_aux, names of the auxiliary training tracks (osm_<id>, gen_<nnn>; data_aux/tracks) are accepted too; the test-group
    and validation-group names are still refused (the test group first, before anything else)."""
    out = []
    for t in names:
        t = t.strip().lower()
        if not t:
            continue
        if t in splits.TEST:
            raise SystemExit(f"refused: test-group track in the request ({len(out)} accepted so far)")
        if allow_aux and t not in splits.ALL and AX.AUX_RE.match(t):
            out.append(t)
            continue
        if t not in splits.ALL:
            raise SystemExit("refused: unknown track name")
        if allow is not None and t not in allow:
            raise SystemExit("refused: track not allowed here")
        out.append(t)
    if not out:
        raise SystemExit("no tracks")
    return out


def reference_times(tracks):
    """T_ref (lap 2 of the reference controller) for the selection tracks, to normalise the selection score."""
    from ruler_v2.sim import run_policy
    from ruler_v2.track import load_track
    from ruler_v2.controllers.reference import ReferenceController
    out = {}
    for t in tracks:
        c = ReferenceController(t)
        r = run_policy(c.act, load_track(t))
        out[t] = r["lap2"] if r["valid"] else None
    return out


def fitness(res, tref):
    """Selection score of one 2-lap run: validity first (1 + T_ref/lap2 when valid), else the fraction of the two
    laps completed (< 1).  Used in an argmax only."""
    if res["valid"] and tref:
        return 1.0 + tref / res["lap2"]
    if res["valid"]:
        return 1.0
    return min(1.0, res["s_end"] / (2.0 * res["track_length"]))


def actor_arrays(actor):
    lin = [m for m in actor if isinstance(m, torch.nn.Linear)]
    return [(m.weight.detach().cpu().numpy().astype(np.float64), m.bias.detach().cpu().numpy().astype(np.float64)) for m in lin]


def evaluate(actor, tracks, tref, workers):
    """Deterministic 2-lap runs on the selection tracks, in parallel processes (numpy MLP = what policy.py loads)."""
    arrs = actor_arrays(actor)

    def one(t):
        r = lap_eval(t, NumpyMLP.from_arrays(arrs))
        return {"valid": bool(r["valid"]), "lap2": r["lap2"], "reason": r["reason"], "fit": fitness(r, tref.get(t)),
                "s_end": r["s_end"]}
    res = dagger.pmap(one, list(tracks), workers)
    rows = dict(zip(tracks, res))
    return float(np.mean([v["fit"] for v in rows.values()])), rows


PROV = provenance()


class Run:
    def __init__(self, a, tracks, sel, out):
        self.a, self.tracks, self.sel, self.out = a, tracks, sel, out
        self.best = -1.0
        self.best_alone = self.best_shield = -1e9      # R-G2: both selections are always tracked and saved (policy_alone / policy_shield)
        self.val_runs = 0                               # validation-track 2-lap runs spent on selection (SDD D-9: self-imposed cap 200 selection evaluations)
        self.val_evals = 0
        self.logf = open(out / "train_log.jsonl", "a")
        self.t0 = time.time()
        self.tref = reference_times(sel) if sel else {}
        self.monitor = []

    def log(self, **row):
        row.update(commit=PROV["commit"], method_sha256=PROV["method_sha256"][:16])
        row["t"] = round(time.time() - self.t0, 1)
        self.logf.write(json.dumps(row) + "\n")
        self.logf.flush()
        print(json.dumps({k: v for k, v in row.items() if k != "sel"}), flush=True)

    def consider(self, ac, tag, meta):
        """Evaluate on the selection tracks; keep the checkpoint with the best score (argmax only).
        select = fitness | shield | alone.  For shield / alone BOTH scores are computed in the same pass and BOTH best checkpoints are kept
        (policy_shield.npz / best_shield.pt, policy_alone.npz / best_alone.pt); policy.npz / best.pt follow --select."""
        if not self.sel:
            export_npz(ac, self.out / "policy.npz", meta)
            return None
        score, rows = evaluate(ac.actor, self.sel, self.tref, self.a.workers)
        self.val_evals += 1
        self.val_runs += len(self.sel)
        extra = {}
        s_alone = s_shield = None
        if self.a.select in ("shield", "alone"):
            # continuous selection metrics.  Both are 2-lap in-process runs on the selection tracks; argmax only, never a loss / gradient.
            #   shield (phase B): validity with the backup shield first, then validity of the student alone, then a LOW shield trigger rate.
            #   alone  (R-G2, written before any run): validity of the student ALONE first (100 per valid track), then the mean 2-lap fitness
            #          of the student alone (10 x: 1 + T_ref/lap2 when valid, else the completed fraction), then validity with the shield (1 per track).
            import eval_shield as ES
            arrs = actor_arrays(ac.actor)
            cfg = dict(horizon_s=5.0, margin_min=0.4, env_lat_scale=1.25, env_k=1.05, speed_env=True, hold_s=1.5, fast_check=True, tick_steps=10, model_sub=2)
            jobs = [dict(name=t, mode=m, weights=arrs, mirror=False, shield_cfg=cfg) for t in self.sel for m in ("student", "shield")]
            res = dagger.pmap(ES.job, jobs, self.a.workers)
            self.val_runs += len(jobs)
            sh = [r for r in res if r["mode"] == "shield"]
            st = [r for r in res if r["mode"] == "student"]
            bk = float(np.mean([r["backup_frac"] for r in sh]))
            s_shield = 100.0 * sum(r["valid"] for r in sh) + 10.0 * sum(r["valid"] for r in st) - 10.0 * bk + 0.01 * score
            s_alone = 100.0 * sum(r["valid"] for r in st) + 10.0 * score + 1.0 * sum(r["valid"] for r in sh)
            score = s_shield if self.a.select == "shield" else s_alone
            extra = {"sel_shield_valid": int(sum(r["valid"] for r in sh)), "sel_student_valid": int(sum(r["valid"] for r in st)),
                     "sel_backup_frac": bk, "sel_env_frac": float(np.mean([r["env_frac"] for r in sh])),
                     "sel_shield_lap2": {r["track"]: r["lap2"] for r in sh}, "sel_student_lap2": {r["track"]: r["lap2"] for r in st},
                     "sel_cpu_max": float(max(r["cpu_s"] for r in sh)), "sel_score_alone": s_alone, "sel_score_shield": s_shield}
            for nm, sc, attr in (("alone", s_alone, "best_alone"), ("shield", s_shield, "best_shield")):
                if sc > getattr(self, attr):
                    setattr(self, attr, sc)
                    export_npz(ac, self.out / f"policy_{nm}.npz", {**meta, "sel_score": sc, "tag": tag, "select": nm})
                    torch.save({"model": ac.state_dict(), "tag": tag, "sel_score": sc, "select": nm, **PROV}, self.out / f"best_{nm}.pt")
                    extra[f"best_{nm}"] = True
        better = score > self.best
        if better:
            self.best = score
            export_npz(ac, self.out / "policy.npz", {**meta, "sel_score": score, "tag": tag})
            torch.save({"model": ac.state_dict(), "tag": tag, "sel_score": score, **PROV}, self.out / "best.pt")
        out = {"sel_score": score, "sel": rows, "best": better, "val_runs": self.val_runs, "val_evals": self.val_evals, **extra}
        if self.monitor:                    # logged only: never enters a selection, a loss or a gradient
            _, mrows = evaluate(ac.actor, self.monitor, {}, self.a.workers)
            out["mon"] = {t: {"valid": r["valid"], "lap2": r["lap2"], "reason": r["reason"], "s_end": r["s_end"]} for t, r in mrows.items()}
        return out


def read_aux_list(path):
    """Auxiliary track names from a text file: one per line, blank lines and '#' comments ignored, duplicates refused."""
    names = [l.split("#")[0].strip() for l in Path(path).read_text().splitlines()]
    names = [n for n in names if n]
    if len(set(names)) != len(names):
        raise SystemExit("--aux-list: duplicate track names")
    return names


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--tracks", required=True)
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--stages", default="bc,dagger,ppo")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--workers", type=int, default=6, help="CPU processes for teacher rollouts / evaluation (max 6)")
    ap.add_argument("--manifest", default=str(HERE / "MANIFEST.json"))
    ap.add_argument("--out", default=str(HERE / "artifacts"))
    ap.add_argument("--hidden", type=int, default=256)
    ap.add_argument("--n-layers", type=int, default=2, help="R10c: number of hidden layers of actor and critic (default 2 = unchanged behaviour)")
    # BC / DAgger
    ap.add_argument("--bc-episodes", type=int, default=40, help="teacher episodes per teacher track")
    ap.add_argument("--bc-noise", default="0.02,0.05", help="DART action-noise std levels (comma list); the BC episodes are split evenly")
    ap.add_argument("--dagger-noise", type=float, default=0.02)
    ap.add_argument("--select", default="fitness", choices=["fitness", "shield", "alone"], help="checkpoint selection: old 2-lap fitness, shield-aware (valid with shield, valid alone, low trigger rate), or student-alone first (R-G2)")
    ap.add_argument("--mirror", action="store_true", help="left-right mirror augmentation of the BC / DAgger regression data")
    ap.add_argument("--mirror-tracks", action="store_true", help="every teacher track also as its left-right mirrored twin (<name>@m): the student drives it and the mirrored teacher labels it")
    ap.add_argument("--init", default=None, help="best.pt of an earlier BC/DAgger run: actor + critic weights to start from (PPO-only runs)")
    ap.add_argument("--plan-dir", default=None, help="teacher plans directory (default methods/G/teacher/plans)")
    ap.add_argument("--launch-ramp-m", type=float, default=0.0, help="R-G2: ramp the teacher's launch-lap lateral reference over this many m (0 = R-G behaviour)")
    ap.add_argument("--aux-tracks", default=None, help="R-G2: auxiliary training tracks: comma list, or a JSON file with a 'usable' list (data_aux/teacher/train_set.json)")
    ap.add_argument("--aux-list", default=None, help="R-G2 GO: text file, one auxiliary track name per line ('#' comments); replaces the list from --aux-tracks (default None = unchanged)")
    ap.add_argument("--aux-dir", default=None, help="R-G2: directory of the auxiliary tracks (data_aux/tracks); needs --aux-tracks")
    ap.add_argument("--merged-dir", default=None, help="R-G2: where the merged track directory (symlinks) is built; default <out>/merged_tracks")
    ap.add_argument("--weighting", default="none", choices=["none", "uniform", "hp"], help="R-G2: none = --bc-/--dagger-episodes per teacher track (R-G); uniform / hp = TOTAL episodes per round shared by the teacher tracks equally / sharp-corner weighted")
    ap.add_argument("--f-train", type=float, default=0.3, help="hp: share of the episodes on the (R-G) training-group teacher tracks")
    ap.add_argument("--teacher-share", type=float, default=None, help="R-G2 V-w8: with --weighting uniform, the (R-G) training-group teacher tracks get this total share, the auxiliary tracks split the rest equally (default: all teacher tracks equal)")
    ap.add_argument("--share-cap", type=float, default=0.05, help="hp: maximum share of one auxiliary track")
    ap.add_argument("--monitor-tracks", type=int, default=2, help="number of TEACHER training tracks whose 2-lap student run is logged (monitor only)")
    ap.add_argument("--slow-weight", type=float, default=1.0, help="E2: loss weight of samples in / within 60 m of a slow corner (R < 50 m); 1.0 = unchanged behaviour")
    ap.add_argument("--bc-epochs", type=int, default=30)
    ap.add_argument("--dagger-rounds", type=int, default=3)
    ap.add_argument("--dagger-episodes", type=int, default=30)
    ap.add_argument("--dagger-epochs", type=int, default=15)
    ap.add_argument("--beta0", type=float, default=0.3, help="teacher mixing probability in DAgger round 1 (halves each round)")
    ap.add_argument("--fit-lr", type=float, default=1e-3)
    ap.add_argument("--fit-device", default=None, help="device of the supervised fits (default: --device)")
    # PPO
    ap.add_argument("--ppo-steps", type=int, default=2_000_000, help="policy steps x envs (each = 5 control steps)")
    ap.add_argument("--ppo-envs", type=int, default=1024)
    ap.add_argument("--ppo-rollout", type=int, default=64)
    ap.add_argument("--ppo-dtype", default="float32")
    ap.add_argument("--ppo-lr", type=float, default=1e-4)
    ap.add_argument("--ppo-log-std", type=float, default=-1.8)
    ap.add_argument("--critic-warmup", type=int, default=10, help="iterations that train only the critic")
    # T4 speed options (each can be switched off separately; defaults = the original behaviour)
    ap.add_argument("--amp", action="store_true", help="fp16 autocast + GradScaler for the networks (implies --fast-ppo)")
    ap.add_argument("--fast-ppo", action="store_true", help="sync-free PPO update / rollout (no Distribution objects, device randperm)")
    ap.add_argument("--compile-net", action="store_true", help="torch.compile the PPO loss (implies --fast-ppo)")
    ap.add_argument("--n-minibatch", type=int, default=8)
    ap.add_argument("--prealloc", action="store_true", help="reuse the rollout buffers")
    ap.add_argument("--sim-graph", action="store_true", help="CUDA graph of the simulator step only (tdyn.enable_cuda_graph)")
    ap.add_argument("--env-graph", action="store_true", help="CUDA graph of the whole env step (masked reset); implies sync-free env")
    ap.add_argument("--compile-sim", action="store_true", help="torch.compile the simulator sub-step")
    ap.add_argument("--proj-trig", action="store_true", help="projection without float64 sin / cos (tabulated cos / sin of the track heading + series)")
    ap.add_argument("--proj-rel", action="store_true", help="projection window search in float32 from tabulated offsets (fastest; implies the proj32 idea)")
    ap.add_argument("--proj32", action="store_true", help="float32 candidate search in the track projection")
    ap.add_argument("--eval-every", type=int, default=10)
    ap.add_argument("--max-minutes", type=float, default=0.0)
    cfgf = HERE / "train_config.json"          # optional per-directory defaults (part of the method hash)
    if cfgf.exists():
        ap.set_defaults(**{k.replace("-", "_"): v for k, v in json.loads(cfgf.read_text()).items()})
    a = ap.parse_args(argv)
    a.workers = max(1, min(a.workers, 6))
    dagger.LAUNCH_RAMP_M = a.launch_ramp_m
    dagger.SLOW_W = a.slow_weight

    tracks = check_tracks(a.tracks.split(","))
    aux = []
    if a.aux_tracks or a.aux_list:
        if a.aux_list:
            aux = read_aux_list(a.aux_list)
        elif a.aux_tracks.endswith(".json"):
            aux = json.loads(Path(a.aux_tracks).read_text())["usable"]
        else:
            aux = a.aux_tracks.split(",")
        aux = check_tracks(aux, allow_aux=True)
        if not a.aux_dir:
            raise SystemExit("--aux-tracks needs --aux-dir")
        if any(t in splits.ALL for t in aux):
            raise SystemExit("refused: group track among the auxiliary tracks")
        AX.install_track_dir(a.merged_dir or (Path(a.out) / "merged_tracks"), a.aux_dir, aux)
    man = json.loads(Path(a.manifest).read_text())
    sel = check_tracks(man["selection_tracks"]) if man.get("selection_tracks") else []
    if set(sel) & set(tracks):
        raise SystemExit("selection tracks must be disjoint from training tracks")
    if a.device.startswith("cuda") and not torch.cuda.is_available():
        raise SystemExit("--device cuda requested but CUDA is not available")
    fit_dev = a.fit_device or a.device
    torch.set_num_threads(1)
    torch.manual_seed(a.seed)
    np.random.seed(a.seed)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    stages = [s for s in a.stages.split(",") if s]
    avail = set(teach.available_plans(a.plan_dir))
    teach_tracks = [t for t in tracks if t in avail]
    n_train_teachers = len(teach_tracks)
    if aux:
        missing = [t for t in aux if t not in avail]
        if missing:
            raise SystemExit(f"no teacher plan for {len(missing)} auxiliary tracks, e.g. {missing[:3]}")
        teach_tracks = teach_tracks + aux
    share = share_info = None
    if a.weighting != "none":
        import ruler_v2.track as _T
        share, share_info = AX.shares(teach_tracks[:n_train_teachers], teach_tracks[n_train_teachers:], a.weighting,
                                      Path(_T._DATA_DIR), a.aux_dir or Path(_T._DATA_DIR), f_train=a.f_train, cap=a.share_cap, teacher_share=a.teacher_share)
        print("shares", json.dumps(share_info), flush=True)
    base_teach = list(teach_tracks)
    if a.mirror_tracks:
        teach_tracks = teach_tracks + [t + "@m" for t in teach_tracks]
    pcfg = PPOCfg(hidden=a.hidden, n_layers=a.n_layers, lr=a.ppo_lr, init_log_std=a.ppo_log_std, n_minibatch=a.n_minibatch, amp=a.amp,
                  fast=a.fast_ppo or a.amp or a.compile_net, compile_net=a.compile_net)
    (out / "config.json").write_text(json.dumps({"args": vars(a), "ppo": pcfg.to_dict(), "train_tracks": tracks,
                                                  "selection_tracks": sel, "teacher_tracks": teach_tracks, "provenance": PROV,
                                                  "n_train_teachers": n_train_teachers, "n_aux": len(aux), "share_info": share_info,
                                                  "aux_plan_sha256": plan_hashes(aux, a.plan_dir)}, indent=1))
    run = Run(a, tracks, sel, out)
    run.monitor = teach_tracks[:a.monitor_tracks]
    ac = ActorCritic(OBS_DIM, 2, pcfg)
    if a.init:
        sd = torch.load(a.init, map_location="cpu")
        ac.load_state_dict(sd["model"])
        print("init from", a.init, {k: sd.get(k) for k in ("tag", "sel_score", "commit")}, flush=True)
    ac.amp = ac.fast = False                       # T4 options are switched on only for the PPO stage (BC / DAgger run on the original path)
    meta = {"obs_dim": OBS_DIM, "seed": a.seed, "commit": PROV["commit"], "method_sha256": PROV["method_sha256"]}
    X = np.zeros((0, OBS_DIM), np.float32)
    Y = np.zeros((0, 2), np.float32)
    Wsm = np.zeros((0,), np.float32)               # E2 per-sample weights (stay empty when --slow-weight == 1)
    summary = {"stages": stages, "teacher_tracks": teach_tracks}
    if ("bc" in stages or "dagger" in stages) and not teach_tracks:
        raise SystemExit("no teacher plan for any of the requested training tracks")

    if a.mirror_tracks:        # write every mirrored plan once in the parent (the forked rollout workers would each write their own temp copy)
        for t in teach_tracks:
            if MR.is_mirror(t):
                teach.plan_path(t, a.plan_dir)
    ep_rng = np.random.default_rng(10_000 + a.seed)

    def episodes(total_or_per_track):
        """per-track episode counts of one collect(): the R-G number per track, or a weighted table of TOTAL episodes."""
        if share is None:
            return total_or_per_track
        return AX.episode_table(share, total_or_per_track, a.mirror_tracks, ep_rng)

    def worker_facts():
        w = dagger.LAST_WORKERS
        return {"n_workers_seen": len({x["pid"] for x in w}), "module_ramp": sorted({x["module_ramp"] for x in w}),
                "teacher_ramp": sorted({x["teacher_ramp"] for x in w}), "x0_n_at_s0_absmax": max(abs(x["x0_n_at_s0"]) for x in w) if w else None,
                "worker_rss_mb_max": max(x["rss_mb"] for x in w) if w else None, "parent_rss_mb": dagger._rss_mb(), "parent_hwm_mb": _hwm_mb()}

    # ---------------------------------------------------------------- BC
    if "bc" in stages:
        t = time.time()
        levels = [float(x) for x in str(a.bc_noise).split(",") if x != ""]
        st = {}
        for li, nz in enumerate(levels):
            ne = a.bc_episodes // len(levels) + (1 if li < a.bc_episodes % len(levels) else 0)
            Xn, Yn, st_l, tw = dagger.collect(teach_tracks, episodes(ne), 1000 * a.seed + 1 + 37 * li, 1.0, nz, None, a.workers, plan_dir=a.plan_dir)
            X, Y = np.concatenate([X, Xn]), np.concatenate([Y, Yn])
            if dagger.LAST_WEIGHTS is not None:
                Wsm = np.concatenate([Wsm, dagger.LAST_WEIGHTS])
            for k_, v_ in st_l.items():
                d_ = st.setdefault(k_, {"episodes": 0, "terminated": 0, "ctrl_steps": 0, "progress_m": 0.0})
                for kk in d_:
                    d_[kk] += v_[kk]
        t_roll = time.time() - t
        t = time.time()
        loss = dagger.fit(ac.actor, X, Y, a.bc_epochs, a.fit_lr, device=fit_dev, seed=a.seed, mirror=a.mirror, weights=Wsm if len(Wsm) else None)
        ac.actor.to("cpu")
        row = {"stage": "bc", "samples": int(len(X)), "loss_first": loss[0], "loss_last": loss[-1], "teacher_stats": st,
               "t_rollout": t_roll, "t_fit": time.time() - t, "workers": worker_facts()}
        row.update(run.consider(ac, "bc", meta) or {})
        run.log(**row)
        summary["bc"] = {"samples": int(len(X)), "loss_first": loss[0], "loss_last": loss[-1], "t_rollout_s": t_roll}

    # ---------------------------------------------------------------- DAgger
    if "dagger" in stages:
        for k in range(1, a.dagger_rounds + 1):
            t = time.time()
            beta = a.beta0 * (0.5 ** (k - 1))
            Xn, Yn, st, tw = dagger.collect(teach_tracks, episodes(a.dagger_episodes), 1000 * a.seed + 100 * k + 1, beta, a.dagger_noise,
                                            actor_arrays(ac.actor), a.workers, plan_dir=a.plan_dir)
            X, Y = np.concatenate([X, Xn]), np.concatenate([Y, Yn])
            if dagger.LAST_WEIGHTS is not None:
                Wsm = np.concatenate([Wsm, dagger.LAST_WEIGHTS])
            t_roll = time.time() - t
            t = time.time()
            loss = dagger.fit(ac.actor, X, Y, a.dagger_epochs, a.fit_lr * 0.5, device=fit_dev, seed=a.seed + k, mirror=a.mirror, weights=Wsm if len(Wsm) else None)
            ac.actor.to("cpu")
            term = sum(v["terminated"] for v in st.values()) / max(1, sum(v["episodes"] for v in st.values()))
            row = {"stage": "dagger", "round": k, "beta": beta, "samples": int(len(X)), "new": int(len(Xn)),
                   "loss_first": loss[0], "loss_last": loss[-1], "student_term_frac": term, "teacher_stats": st,
                   "t_rollout": t_roll, "t_fit": time.time() - t, "workers": worker_facts()}
            row.update(run.consider(ac, f"dagger{k}", meta) or {})
            run.log(**row)
            summary.setdefault("dagger", []).append({"round": k, "samples": int(len(X)), "loss_last": loss[-1],
                                                     "term_frac": term, "t_rollout_s": t_roll})

    # ---------------------------------------------------------------- PPO fine-tune (batched torch simulator)
    if "ppo" in stages:
        from tenv import TorchEnv, TEnvCfg
        dev = torch.device(a.device)
        plans = {t: teach.load_plan(t, a.plan_dir) for t in teach_tracks}
        env = TorchEnv(tracks, a.ppo_envs, TEnvCfg(), a.device, getattr(torch, a.ppo_dtype), seed=a.seed, plans=plans)
        if a.env_graph or a.compile_sim or a.proj32 or a.proj_trig or a.proj_rel:
            env.enable_syncfree(compile_sim=a.compile_sim, proj32=a.proj32, fastrig=a.proj_trig, projrel=a.proj_rel)
            if a.env_graph:
                env.enable_graph()
        elif a.sim_graph:
            env.sim.enable_cuda_graph()
        ac = ac.to(dev)
        ac.amp, ac.fast = pcfg.amp, pcfg.fast
        bufs = RolloutBufs(dev) if a.prealloc else None
        with torch.no_grad():
            ac.log_std.fill_(a.ppo_log_std)
        opt = torch.optim.Adam(ac.parameters(), lr=pcfg.lr, eps=1e-5)
        gen = torch.Generator().manual_seed(a.seed)
        per_iter = a.ppo_envs * a.ppo_rollout
        n_iter = max(1, a.ppo_steps // per_iter)
        obs = env.obs()
        if a.init:                                 # score of the starting point, so the curve has an iteration 0
            ac_cpu = ActorCritic(OBS_DIM, 2, pcfg)
            ac_cpu.amp = ac_cpu.fast = False
            ac_cpu.load_state_dict({k: v.detach().cpu() for k, v in ac.state_dict().items()})
            row0 = {"stage": "ppo", "it": 0, "policy_steps": 0, "control_steps": 0}
            row0.update(run.consider(ac_cpu, "ppo0_init", {**meta, "ppo_it": 0}) or {})
            run.log(**row0)
        t_ppo = time.time()
        for it in range(n_iter):
            t0 = time.time()
            batch, obs = collect_t(env, ac, a.ppo_rollout, pcfg, obs, bufs)
            if dev.type == "cuda":
                torch.cuda.synchronize()
            t1 = time.time()
            st = update(ac, opt, batch, pcfg, dev, gen, train_actor=it >= a.critic_warmup)
            if dev.type == "cuda":
                torch.cuda.synchronize()
            t2 = time.time()
            rep = env.cfg.action_repeat
            row = {"stage": "ppo", "it": it + 1, "policy_steps": (it + 1) * per_iter, "control_steps": (it + 1) * per_iter * rep,
                   "rew_step": float(batch["rew"].mean()), "term_frac": float(batch["n_term"] / batch["n_done"].clamp(min=1)),
                   "speed_mps": float(batch["progress"]) / (batch["n_steps"] * rep * 0.02),
                   "sps_collect": batch["n_steps"] * rep / (t1 - t0), "t_collect": t1 - t0, "t_update": t2 - t1, **st}
            if not all(np.isfinite(v) for v in row.values() if isinstance(v, float)):
                raise FloatingPointError(f"non-finite statistic at PPO iteration {it + 1}: {row}")
            if (it + 1) % a.eval_every == 0 or it + 1 == n_iter:
                ac_cpu = ActorCritic(OBS_DIM, 2, pcfg)
                ac_cpu.amp = ac_cpu.fast = False
                ac_cpu.load_state_dict({k: v.detach().cpu() for k, v in ac.state_dict().items()})
                row.update(run.consider(ac_cpu, f"ppo{it + 1}", {**meta, "ppo_it": it + 1}) or {})
            run.log(**row)
            if a.max_minutes and (time.time() - run.t0) / 60.0 > a.max_minutes:
                print("time budget reached", flush=True)
                break
        summary["ppo"] = {"iterations": it + 1, "control_steps": (it + 1) * per_iter * env.cfg.action_repeat,
                          "wall_s": time.time() - t_ppo}
    if not (out / "policy.npz").exists():
        export_npz(ac.cpu(), out / "policy.npz", meta)
    summary.update(best_sel_score=run.best, wall_s=time.time() - run.t0, val_runs=run.val_runs, val_evals=run.val_evals,
                   best_alone=run.best_alone, best_shield=run.best_shield, parent_hwm_mb=_hwm_mb())
    (out / "summary.json").write_text(json.dumps(summary, indent=1))
    run.logf.close()
    print("TRAIN DONE", json.dumps(summary), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
