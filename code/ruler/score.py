"""Scoring (SDD §4.6):

    python -m ruler.score --method <name> --track <track> [--disturb [K]]
                             [--policy <path>] [--results-dir <dir>]

(started without -I the scorer first re-execs itself as `python -I -B ruler/entry.py ruler.score ...`,
before importing numpy or anything else from the repo, so user site / cwd / PYTHON* cannot influence
the trusted process; the run JSON records `isolated` and `env_fingerprint`.  A __pycache__ under the
frozen tree makes the integrity check fail and scoring is refused.)  --disturb without a value (or absent) uses K
from params/disturbance.yaml; an explicit integer overrides it, 0 = no disturbed runs.

The controller is methods/<name>/policy.py (or --policy), run as a subprocess
through ruler.loop.  One summary line is printed to stdout, e.g.

RULER sha256=<12> | track=suzuka | method=A | valid=True | lap2=118.734 s | disturb 10/10 mean=118.91 worst=119.40 | min_margin=0.21 m

stdout: line 1 = the RULER summary line, line 2 = `JSON <path of the written run json>`.
Exit code 0 whenever a scoring completed (even if the lap is invalid); 2 = bad arguments;
3 = integrity check failed BEFORE scoring (`RULER MODIFIED <files>` printed, nothing scored).
The tree hash is computed (ruler/integrity.py, same code as scripts/check_ruler.sh) before
and after the runs; a change in between marks every run invalid (reason ruler_modified).
The summary shows the first 12 chars of the COMPUTED overall hash, or UNFROZEN if
RULER.sha256 does not exist.

Outputs (append-only, never overwritten; SDD §7 A7), under
<results-dir>/runs/<method>/<track>/ :
    <run-id>.json           full record (incl. disturbance seeds, written only
                            AFTER all scoring finished)
    <run-id>.standard.json  deterministic payload of the standard run
                            (no timestamps / run-id / seeds): bitwise identical
                            for repeated runs of a deterministic controller.
stderr of the controller goes to <results-dir>/logs/<method>/<track>/.

min_margin = minimum over the whole standard run (both laps) of
w_side(s) - width/2 - |n|; min_margin_lap2 is stored in the JSON as well.
Disturbance seeds are drawn with `secrets` at scoring time.
"""
import os
import sys

if __name__ == "__main__" and not sys.flags.isolated:
    # Re-exec into isolated mode BEFORE any other import (numpy etc. could be shadowed via cwd / user site).
    from . import _drop_numba_tmp
    _drop_numba_tmp()
    _entry = os.path.join(os.path.dirname(os.path.abspath(__file__)), "entry.py")
    os.execv(sys.executable, [sys.executable, "-I", "-B", _entry, "ruler.score", *sys.argv[1:]])

import argparse
import datetime
import json
import math
import re
import secrets
import shutil
import tempfile
from pathlib import Path

import numpy as np

from . import ROOT, RESULTS_DIR, PARAMS_DIR
from . import integrity, loop, params as prm, track as trk

SCHEMA = 1


NAME_RE = re.compile(r"^[A-Za-z0-9_-]+$")


class IntegrityError(RuntimeError):
    def __init__(self, files):
        super().__init__("RULER MODIFIED " + " ".join(files))
        self.files = files


def policy_cmd(policy_path, track_name, extra_args=()):
    return [sys.executable, "-s", "-B", str(policy_path), "--track", track_name, *map(str, extra_args)]


def resample_lap2(log, L):
    """Lap-2 channels every 1 m of s (s = 0..floor(L)), linear interpolation of the
    20 ms control-step log against unwrapped progress."""
    sunw = np.maximum.accumulate(log[:, 1])
    grid = np.arange(0, int(math.floor(L)) + 1, dtype=np.float64)
    q = L + grid
    cols = {"X": 2, "Y": 3, "vx": 5, "n": 8, "a_x": 9, "a_y": 10, "use_f": 11, "use_r": 12}
    out = {"ds_m": 1.0, "s": grid.tolist()}
    for k, c in cols.items():
        out[k] = np.interp(q, sunw, log[:, c]).tolist()
    vy = np.interp(q, sunw, log[:, 6])
    out["v"] = np.hypot(np.array(out["vx"]), vy).tolist()
    out["t"] = (np.interp(q, sunw, log[:, 0]) - np.interp([L], sunw, log[:, 0])[0]).tolist()
    return out


def run_payload(res, L):
    keys = ["valid", "reason", "t_violation", "s_violation", "lap2", "t_cross", "t_end",
            "min_margin", "min_margin_lap2", "steps", "track_length"]
    p = {k: res[k] for k in keys}
    p["resampled"] = resample_lap2(res["log"], L) if res["valid"] and res["log"] is not None else None
    return p


def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"


def summary_line(sha, track, method, std, runs):
    parts = [f"RULER sha256={sha}", f"track={track}", f"method={method}", f"valid={std['valid']}"]
    if std["valid"]:
        parts.append(f"lap2={std['lap2']:.3f} s")
    else:
        tv, sv = std["t_violation"], std["s_violation"]
        parts.append(f"reason={std['reason']} t={'n/a' if tv is None else format(tv, '.3f')} s "
                     f"s={'n/a' if sv is None else format(sv, '.1f')} m")
    if runs is None:
        parts.append("disturb none")
    else:
        ok = [r for r in runs if r["valid"]]
        if ok:
            laps = [r["lap2"] for r in ok]
            parts.append(f"disturb {len(ok)}/{len(runs)} mean={sum(laps) / len(laps):.2f} worst={max(laps):.2f}")
        else:
            parts.append(f"disturb 0/{len(runs)} mean=n/a worst=n/a")
    mm = std["min_margin"]
    parts.append(f"min_margin={mm:.2f} m" if mm is not None else "min_margin=n/a")
    return " | ".join(parts)


def _invalid_payload(reason, L):
    return {"valid": False, "reason": reason, "t_violation": None, "s_violation": None, "lap2": None,
            "t_cross": [None, None], "t_end": None, "min_margin": None, "min_margin_lap2": None,
            "steps": 0, "track_length": L, "resampled": None}


def score_policy(policy_path, track_name, method, k=10, results_dir=None, seeds=None, params=None,
                 write=True, extra_args=(), integrity_root=None, manifest=None):
    """Full scoring.  `seeds`, `extra_args`, `integrity_root`, `manifest` are TEST HOOKS
    (production draws the seeds with `secrets`, passes only `--track`, checks ROOT)."""
    if not NAME_RE.match(str(method)) or not NAME_RE.match(str(track_name)):
        raise ValueError("method and track must match [A-Za-z0-9_-]+")
    results_dir = Path(RESULTS_DIR if results_dir is None else results_dir).resolve()
    iroot = ROOT if integrity_root is None else Path(integrity_root)
    pre = integrity.check(iroot, manifest)
    if pre["status"] == "MODIFIED":
        raise IntegrityError(pre["bad"])
    params = prm.load_params() if params is None else params
    cfg = prm.load_disturbance_cfg()
    track = trk.load_track(track_name)
    cmd = policy_cmd(policy_path, track_name, extra_args)
    now = datetime.datetime.now(datetime.timezone.utc)
    run_id = secrets.token_hex(8)                       # random; never visible to the controller
    # stderr logs go to a private temp dir (outside results/, run_id not in any path the
    # controller sees) and are moved into results/ after scoring.
    tmplogs = Path(tempfile.mkdtemp(prefix="rl-logs-"))
    warnings = []

    res = loop.run_closed_loop(cmd, track, params, None, stderr_path=tmplogs / "std.stderr.log",
                               record=True)
    warnings += res.get("warnings", [])
    payload = run_payload(res, track.length)
    runs = None
    if k and k > 0:
        if seeds is None:
            seeds = [secrets.randbits(63) for _ in range(k)]
        runs = []
        for i, seed in enumerate(seeds):
            d = prm.sample_disturbance(seed, cfg)
            r = loop.run_closed_loop(cmd, track, params, d, stderr_path=tmplogs / f"d{i:02d}.stderr.log")
            warnings += r.get("warnings", [])
            runs.append({"index": i, "seed": int(seed), "disturbance": d, "valid": r["valid"],
                         "reason": r["reason"], "t_violation": r["t_violation"],
                         "s_violation": r["s_violation"], "lap2": r["lap2"], "min_margin": r["min_margin"]})
    post = integrity.check(iroot, manifest)
    tampered = post["status"] == "MODIFIED" or post["overall"] != pre["overall"]
    if tampered:
        payload = _invalid_payload("ruler_modified", track.length)
        if runs is not None:
            for r in runs:
                r.update(valid=False, reason="ruler_modified", lap2=None)
    sha = "UNFROZEN" if (pre["status"] == "UNFROZEN" and not tampered) else post["overall"][:12]
    std_doc = {"schema": SCHEMA, "method": method, "track": track_name, "standard": payload}
    line = summary_line(sha, track_name, method, payload, runs)
    record = {
        "schema": SCHEMA, "run_id": run_id, "created_utc": now.isoformat(),
        "ruler_sha256": sha, "ruler_sha256_full": post["overall"], "method": method, "track": track_name,
        "policy": str(policy_path), "params_sha256": prm.file_sha256(PARAMS_DIR / "gt3.yaml"),
        "integrity": {"pre": pre["status"], "post": post["status"], "pre_overall": pre["overall"],
                      "post_overall": post["overall"], "tampered": tampered, "bad": post["bad"]},
        "isolated": bool(sys.flags.isolated), "env_fingerprint": integrity.env_fingerprint(),
        "warnings": sorted(set(warnings)), "sandbox": {"bwrap": bool(res.get("bwrap"))},
        "summary_line": line, "standard": payload,
        "disturbance": None if runs is None else {
            "k": len(runs), "success": sum(1 for r in runs if r["valid"]), "runs": runs},
    }
    paths = {}
    if write:
        d = (results_dir / "runs" / method / track_name)
        if not str(d.resolve()).startswith(str(results_dir) + os.sep):
            raise ValueError("results path escapes results dir")
        d.mkdir(parents=True, exist_ok=True)
        ld = results_dir / "logs" / method / track_name
        ld.mkdir(parents=True, exist_ok=True)
        with open(d / f"{run_id}.standard.json", "x") as f:   # 'x': never overwrite
            f.write(canon(std_doc))
        with open(d / f"{run_id}.json", "x") as f:
            f.write(json.dumps(record, sort_keys=True, indent=1, allow_nan=False) + "\n")
        for lf in sorted(tmplogs.iterdir()):
            shutil.move(str(lf), str(ld / f"{run_id}.{lf.name}"))
        paths = {"json": d / f"{run_id}.json", "standard": d / f"{run_id}.standard.json"}
    shutil.rmtree(tmplogs, ignore_errors=True)
    return {"line": line, "record": record, "standard_doc": std_doc, "paths": paths,
            "controls": res["controls"]}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Score a method on the ruler")
    ap.add_argument("--method", required=True)
    ap.add_argument("--track", required=True)
    ap.add_argument("--disturb", nargs="?", type=int, const=-1, default=-1,
                    help="K disturbed runs; no value / absent = K from params/disturbance.yaml; 0 = none")
    ap.add_argument("--policy", default=None, help="policy path (default methods/<method>/policy.py)")
    ap.add_argument("--results-dir", default=None)
    a = ap.parse_args(argv)
    if not NAME_RE.match(a.method) or not NAME_RE.match(a.track):
        print("method and track must match [A-Za-z0-9_-]+", file=sys.stderr)
        return 2
    if not (ROOT / "data" / "tracks" / a.track / "processed.npz").exists():
        print(f"unknown track {a.track}", file=sys.stderr)
        return 2
    policy = Path(a.policy) if a.policy else ROOT / "methods" / a.method / "policy.py"
    if not policy.exists():
        print(f"policy not found: {policy}", file=sys.stderr)
        return 2
    k = prm.load_disturbance_cfg()["K"] if a.disturb < 0 else a.disturb
    try:
        out = score_policy(policy, a.track, a.method, k, a.results_dir)
    except IntegrityError as e:
        print(str(e))
        return 3
    print(out["line"])
    print(f"JSON {out['paths']['json']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
