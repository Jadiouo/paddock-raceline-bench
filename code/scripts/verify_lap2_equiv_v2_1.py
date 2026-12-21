"""v2.1 physics-equivalence proof: the reference controller's STANDARD scoring document on all 25 tracks, scored with the
v2.1 candidate tree, must equal the v2 one (results_v2/p2/runs/reference/<track>/*.standard.json, scored on the frozen
ruler h_f 4bbc1e35...) BYTE FOR BYTE.  The standard document holds `lap2`, `valid`, `steps`, `min_margin`, the 1 m
resampled channels (s, v, n, a_x, a_y, X, Y, gear, F_z, ...) -- everything a lap time or a score is derived from.

Usage (from the candidate tree, no manifest = unfrozen candidate; outside the hash scope):
    .venv/bin/python -I -B scripts/verify_lap2_equiv_v2_1.py [--baseline DIR] [--out DIR] [--tracks a,b,...] [--fake-home]
Exit 0 and `LAP2 IDENTICAL 25/25` when every document is identical; otherwise `LAP2 DIFFERENT ...` and exit 1.
Scoring is unofficial (`--disturb 0`, no off-model): the standard run does not depend on K, seeds, or the ignore list.

Extra modes (--mode):
  std        (default) the 25-track standard-document comparison above.
  disturb    K=10 in-model disturbances with the SAME seeds as the v2 record (`--seeds-file <v2 record>`): every run entry
             (seed, disturbance factors, valid, reason, lap2, min_margin) and the standard document must equal v2's.
  generalist `--generalist` launch (BOOT: no ruler_v2 imports, audit hook) of the standalone test driver
             ruler_v2/tests/canaries/drive.py, scored once on the v2 FROZEN tree (`--v2-root`, git archive of tag
             ruler-v2-frozen) and once on this tree; the two standard documents must be byte-identical.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ALL = ("austin", "brandshatch", "budapest", "catalunya", "hockenheim", "ims", "melbourne", "mexicocity", "montreal",
       "monza", "moscowraceway", "norisring", "nuerburgring", "oschersleben", "sakhir", "saopaulo", "sepang",
       "shanghai", "silverstone", "sochi", "spa", "spielberg", "suzuka", "yasmarina", "zandvoort")


def baseline_doc(base, track):
    ds = sorted((Path(base) / track).glob("*.standard.json"))
    if len(ds) != 1:
        raise SystemExit(f"baseline: {len(ds)} standard documents for {track} under {base}")
    return ds[0]


def _env(a):
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON") and not k.startswith("PYTEST")}
    env["CUDA_VISIBLE_DEVICES"] = ""
    if a.fake_home:
        env["PADDOCK_SNAPSHOT_HOME"] = tempfile.mkdtemp(prefix="paddock-fakehome-")
    return env


def _score(root, extra, res, env):
    return subprocess.run([sys.executable, "-I", "-B", str(Path(root) / "ruler_v2" / "entry.py"), "ruler_v2.score", *extra,
                           "--results-dir", str(res)], capture_output=True, text=True, env=env, cwd=str(root), timeout=7200)


def _record(res):
    js = [p for p in Path(res).rglob("*.json") if not p.name.endswith((".standard.json", ".runs.json"))]
    return (json.loads(js[0].read_text()) if len(js) == 1 else None), sorted(Path(res).rglob("*.standard.json"))


def extra_mode(a):
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    env = _env(a)
    bad = []
    if a.mode == "disturb":
        for t in [x for x in a.tracks.split(",") if x]:
            base_js = [p for p in (Path(a.baseline) / t).glob("*.json") if not p.name.endswith((".standard.json", ".runs.json"))]
            if len(base_js) != 1:
                raise SystemExit(f"baseline record for {t}: {len(base_js)} files")
            old = json.loads(base_js[0].read_text())
            r = _score(ROOT, ["--method", "reference", "--track", t, "--disturb", "10", "--seeds-file", str(base_js[0])],
                       out / ("d_" + t), env)
            rec, std = _record(out / ("d_" + t))
            if r.returncode != 0 or rec is None or len(std) != 1:
                bad.append(t)
                print(f"{t}: SCORING FAILED rc={r.returncode} {r.stdout[-200:]} {r.stderr[-300:]}")
                continue
            keys = ("seed", "disturbance", "valid", "reason", "lap2", "min_margin", "s_violation", "t_violation", "index")
            ro, rn = old["disturbance"]["runs"], rec["disturbance"]["runs"]
            same_runs = len(ro) == len(rn) == 10 and all({k: x[k] for k in keys} == {k: y[k] for k in keys} for x, y in zip(ro, rn))
            same_std = std[0].read_bytes() == (Path(a.baseline) / t).glob("*.standard.json").__next__().read_bytes()
            print(f"{t:14s} K=10 same seeds: runs {'IDENTICAL' if same_runs else 'DIFFERENT'}  standard {'IDENTICAL' if same_std else 'DIFFERENT'}  "
                  f"mean v2={old['disturbance']['mean']!r} v2.1={rec['disturbance']['mean']!r}", flush=True)
            if not (same_runs and same_std):
                bad.append(t)
        print(("LAP2-DISTURB DIFFERENT " + str(bad)) if bad else "LAP2-DISTURB IDENTICAL")
        return 1 if bad else 0
    # generalist
    if not a.v2_root:
        raise SystemExit("--v2-root is required in generalist mode")
    pol = out / "gen_policy" / "drive_m"
    pol.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "ruler_v2" / "tests" / "canaries" / "drive.py", pol / "policy.py")
    (pol / "config.json").write_text("{}")
    docs = {}
    for label, root in (("v2", a.v2_root), ("v2.1", ROOT)):
        for t in [x for x in a.tracks.split(",") if x]:
            res = out / f"g_{label}_{t}"
            r = _score(root, ["--method", "drive_m", "--track", t, "--disturb", "0", "--generalist", "--policy", str(pol / "policy.py")],
                       res, env)
            rec, std = _record(res)
            if r.returncode != 0 or rec is None or len(std) != 1:
                bad.append(f"{label}/{t}")
                print(f"{label} {t}: SCORING FAILED rc={r.returncode} {r.stdout[-200:]} {r.stderr[-300:]}")
                continue
            docs[(label, t)] = (std[0].read_bytes(), rec["standard"]["lap2"], rec["standard"]["valid"], rec.get("generalist"))
    for t in [x for x in a.tracks.split(",") if x]:
        if ("v2", t) in docs and ("v2.1", t) in docs:
            same = docs[("v2", t)][0] == docs[("v2.1", t)][0]
            print(f"{t:14s} generalist lap2 v2={docs[('v2', t)][1]!r} v2.1={docs[('v2.1', t)][1]!r} valid={docs[('v2.1', t)][2]} "
                  f"generalist={docs[('v2.1', t)][3]} standard {'IDENTICAL' if same else 'DIFFERENT'}", flush=True)
            if not same:
                bad.append(t)
    print(("LAP2-GENERALIST DIFFERENT " + str(bad)) if bad or not docs else "LAP2-GENERALIST IDENTICAL")
    return 1 if bad or not docs else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", default=str(ROOT / "results_v2" / "p2" / "runs" / "reference"))
    ap.add_argument("--out", default=str(ROOT / ".scratch" / "lap2_equiv"))
    ap.add_argument("--tracks", default=",".join(ALL))
    ap.add_argument("--fake-home", action="store_true", help="snapshot a fake home (faster; the lap time does not depend on it)")
    ap.add_argument("--mode", default="std", choices=["std", "disturb", "generalist"])
    ap.add_argument("--v2-root", default=None, help="generalist mode: an unmodified checkout of the v2 frozen tree")
    a = ap.parse_args()
    if a.mode != "std":
        return extra_mode(a)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON") and not k.startswith("PYTEST")}
    env["CUDA_VISIBLE_DEVICES"] = ""
    fake = None
    if a.fake_home:
        fake = tempfile.mkdtemp(prefix="paddock-fakehome-")
        env["PADDOCK_SNAPSHOT_HOME"] = fake
    cand = subprocess.run([sys.executable, "-I", "-B", str(ROOT / "ruler_v2" / "entry.py"), "integrity", "--candidate"],
                          capture_output=True, text=True, env=env, cwd=str(ROOT)).stdout.strip()
    print("candidate:", cand)
    rows, bad = [], []
    for t in [x for x in a.tracks.split(",") if x]:
        res = out / t
        r = subprocess.run([sys.executable, "-I", "-B", str(ROOT / "ruler_v2" / "entry.py"), "ruler_v2.score",
                            "--method", "reference", "--track", t, "--disturb", "0", "--results-dir", str(res)],
                           capture_output=True, text=True, env=env, cwd=str(ROOT), timeout=3600)
        new = sorted(res.rglob("*.standard.json"))
        if r.returncode != 0 or len(new) != 1:
            bad.append(t)
            print(f"{t}: SCORING FAILED rc={r.returncode} {r.stdout[-200:]} {r.stderr[-300:]}")
            continue
        old = baseline_doc(a.baseline, t)
        nb, ob = new[0].read_bytes(), old.read_bytes()
        same = nb == ob
        lap_new, lap_old = json.loads(nb)["standard"]["lap2"], json.loads(ob)["standard"]["lap2"]
        rows.append((t, repr(lap_old), repr(lap_new), same, hashlib.sha256(nb).hexdigest()[:12]))
        if not same:
            bad.append(t)
        print(f"{t:14s} v2 lap2={lap_old!r:22s} v2.1 lap2={lap_new!r:22s} {'IDENTICAL' if same else 'DIFFERENT'} sha={rows[-1][4]}", flush=True)
    n_ok = sum(1 for r in rows if r[3])
    if fake:
        import shutil
        shutil.rmtree(fake, ignore_errors=True)
    if bad or n_ok != len(rows) or not rows:
        print(f"LAP2 DIFFERENT {n_ok}/{len(a.tracks.split(','))} identical; problems: {bad}")
        return 1
    print(f"LAP2 IDENTICAL {n_ok}/{len(rows)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
