"""Leaderboard harness (SDD §3, §4.6, §4.7, §7, §10).

    python -m harness.leaderboard --track <track> [--methods A,B,...] [--K <int>]

Started without -I it first re-execs itself as `python -I -B ruler/entry.py harness.leaderboard ...`
(before importing anything else).  Each method is scored in a clean subprocess
(`<abs python> -I -B ruler/entry.py ruler.score ...`, minimal environment without the real HOME,
cwd = repo root, absolute paths for bash and python).  The environment fingerprint
(ruler/integrity.py env-fingerprint) of every scored run is printed in the header; two different
fingerprints within one invocation -> exit 5, nothing written.  Nothing a method writes is trusted
except methods/<name>/predicted.json, which is used ONLY for the
"predicted - ruler" column.  Outputs: results/leaderboard.{md,json} (derived,
overwritten) and one appended line in results/history.jsonl.  Per-run JSONs
under results/runs are written by ruler.score and are never touched here.
"""
import os
import sys

if __name__ == "__main__" and not sys.flags.isolated:
    _entry = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ruler", "entry.py")
    os.execv(sys.executable, [sys.executable, "-I", "-B", _entry, "harness.leaderboard", *sys.argv[1:]])

import argparse
import datetime
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENTRY = ROOT / "ruler" / "entry.py"
PY = os.path.abspath(sys.executable)
BASH = next((b for b in ("/usr/bin/bash", "/bin/bash") if os.access(b, os.X_OK)), "/bin/bash")
RESULTS = ROOT / "results"
METHODS = ROOT / "methods"
UNFROZEN_TAG = "UNFROZEN — not an official leaderboard"
PRED_KEYS = ("lap_time_s", "predicted_lap_time_s", "lap_time", "lap2_s", "lap2")


def check_ruler():
    p = subprocess.run([BASH, str(ROOT / "scripts" / "check_ruler.sh")], cwd=ROOT, env=clean_env(),
                       stdin=subprocess.DEVNULL, capture_output=True, text=True)
    out = (p.stdout + p.stderr).strip()
    if "RULER MODIFIED" in out:
        return "modified", out
    if "UNFROZEN" in out:
        return "unfrozen", out
    if out.startswith("RULER OK") and p.returncode == 0:
        return "ok", out
    return "error", out


def discover():
    return sorted(d.name for d in METHODS.iterdir()
                  if d.is_dir() and not d.name.startswith("_") and (d / "policy.py").is_file())


_HOME = None


def clean_env():
    """Minimal fixed environment; HOME is an empty private temp dir (never the real home)."""
    global _HOME
    if _HOME is None:
        _HOME = tempfile.mkdtemp(prefix="rl-harness-home-")
    return {"PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": _HOME, "LANG": "C.UTF-8",
            "LC_ALL": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1"}


def env_fingerprint():
    """Fingerprint of the environment this harness runs in (same code the scorer records)."""
    p = subprocess.run([PY, "-I", "-B", str(ROOT / "ruler" / "integrity.py"), "env-fingerprint"], cwd=ROOT,
                       env=clean_env(), stdin=subprocess.DEVNULL, capture_output=True, text=True)
    return json.loads(p.stdout)["sha256"] if p.returncode == 0 else None


def read_predicted(method):
    f = METHODS / method / "predicted.json"
    if not f.is_file():
        return None
    try:
        d = json.loads(f.read_text())
        if isinstance(d, (int, float)) and not isinstance(d, bool):
            v = d
        else:
            v = next((d[k] for k in PRED_KEYS if k in d), None)
        v = float(v)
        return v if v == v and abs(v) != float("inf") else None
    except Exception:
        return None


def run_jsons(method, track):
    d = RESULTS / "runs" / method / track
    if not d.is_dir():
        return {}
    return {p.name: p.stat().st_mtime_ns for p in d.glob("*.json") if not p.name.endswith(".standard.json")}


def score_method(method, track, K):
    before = run_jsons(method, track)
    cmd = [PY, "-I", "-B", str(ENTRY), "ruler.score", "--method", method, "--track", track,
           "--disturb", str(K)]
    p = subprocess.run(cmd, cwd=ROOT, env=clean_env(), capture_output=True, text=True,
                       stdin=subprocess.DEVNULL, timeout=7200)
    line = next((l for l in reversed(p.stdout.splitlines()) if l.startswith("RULER ")), None)
    row = {"method": method, "baseline": method == "reference", "score_rc": p.returncode,
           "summary_line": line}
    after = run_jsons(method, track)
    new = sorted((n for n in after if n not in before), key=lambda n: after[n])
    if p.returncode != 0 or not new:
        row.update(error=f"ruler.score failed (rc={p.returncode}) or wrote no run JSON: "
                         f"{(p.stderr or p.stdout).strip()[-400:]}", valid=False)
        return row
    path = RESULTS / "runs" / method / track / new[-1]
    rec = json.loads(path.read_text())
    if line is not None and rec.get("summary_line") != line:
        # concurrent writer or mismatch: look for the new file whose line matches
        for n in reversed(new):
            r = json.loads((RESULTS / "runs" / method / track / n).read_text())
            if r.get("summary_line") == line:
                path, rec = RESULTS / "runs" / method / track / n, r
                break
    std = rec["standard"]
    dist = rec.get("disturbance")
    ok = [r["lap2"] for r in dist["runs"] if r["valid"]] if dist else []
    pred = read_predicted(method)
    row.update(
        run_json=str(path.relative_to(ROOT)), run_id=rec.get("run_id"),
        ruler_hash=rec.get("ruler_sha256"), env_fingerprint=_fp(rec), isolated=rec.get("isolated"),
        valid=bool(std["valid"]),
        lap2=std["lap2"] if std["valid"] else None,
        reason=None if std["valid"] else std["reason"],
        t_violation=std.get("t_violation"), s_violation=std.get("s_violation"),
        min_margin=std.get("min_margin"),
        predicted=pred,
        pred_minus_ruler=(pred - std["lap2"]) if (pred is not None and std["valid"]) else None,
        dist_k=dist["k"] if dist else None, dist_success=dist["success"] if dist else None,
        dist_mean=(sum(ok) / len(ok)) if ok else None, dist_worst=max(ok) if ok else None)
    return row


def _fp(rec):
    fp = rec.get("env_fingerprint")
    return fp.get("sha256") if isinstance(fp, dict) else None


def f(v, nd):
    return "n/a" if v is None else f"{v:.{nd}f}"


def fmt_row(rank, r, unfrozen):
    name = r["method"] + (" (baseline)" if r["baseline"] else "")
    if r.get("error"):
        reason = "SCORING ERROR: " + r["error"].replace("\n", " ").replace("|", "/")[:200]
    elif r["valid"]:
        reason = ""
    else:
        reason = f"{r['reason']} (t={f(r['t_violation'], 2)} s, s={f(r['s_violation'], 1)} m)"
    dist = "n/a" if r.get("dist_k") is None else f"{r['dist_success']}/{r['dist_k']}"
    h = (r.get("ruler_hash") or "n/a")[:12]
    cells = [str(rank) if rank else "-", name, "True" if r["valid"] else "False", f(r.get("lap2"), 3),
             f(r.get("predicted"), 3), f(r.get("pred_minus_ruler"), 3), dist,
             f(r.get("dist_mean"), 2), f(r.get("dist_worst"), 2), f(r.get("min_margin"), 2),
             reason, h if (h == "UNFROZEN" or not unfrozen) else h + " UNFROZEN"]
    return "| " + " | ".join(cells) + " |"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Re-score all methods in clean subprocesses and build the leaderboard")
    ap.add_argument("--track", required=True)
    ap.add_argument("--methods", default=None, help="comma-separated method names (default: discover)")
    ap.add_argument("--K", type=int, default=10, help="disturbed runs per method (default 10)")
    a = ap.parse_args(argv)

    state, out = check_ruler()
    if state in ("modified", "error"):
        print(out)
        print("ABORT: ruler check failed before scoring; nothing scored.", file=sys.stderr)
        return 3
    unfrozen = state == "unfrozen"

    avail = discover()
    names = [m.strip() for m in a.methods.split(",") if m.strip()] if a.methods else avail
    bad = [m for m in names if m not in avail]
    if bad:
        print(f"unknown/unscoreable methods (need methods/<name>/policy.py, no leading '_'): {bad}", file=sys.stderr)
        return 2

    rows = [score_method(m, a.track, a.K) for m in names]

    fps = sorted({r["env_fingerprint"] for r in rows if r.get("env_fingerprint")})
    if len(fps) > 1:
        print("ENV FINGERPRINT MISMATCH: methods were scored under different environments: " +
              "; ".join(f"{r['method']}={r['env_fingerprint'][:12]}" for r in rows if r.get("env_fingerprint")),
              file=sys.stderr)
        print("ABORT: leaderboard not written.", file=sys.stderr)
        return 5
    fingerprint = fps[0] if fps else env_fingerprint()
    fp12 = (fingerprint or "n/a")[:12]

    state2, out2 = check_ruler()
    invalid_board = state2 in ("modified", "error") or (state == "ok") != (state2 == "ok")
    if invalid_board:
        print(out2)
        print("LEADERBOARD INVALID: ruler changed during scoring.", file=sys.stderr)

    good = sorted([r for r in rows if r["valid"]], key=lambda r: r["lap2"])
    bad_rows = sorted([r for r in rows if not r["valid"]], key=lambda r: r["method"])
    ranked = [(i + 1, r) for i, r in enumerate(good)] + [(0, r) for r in bad_rows]

    now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    hash12 = next((r["ruler_hash"][:12] for r in rows if r.get("ruler_hash")), "UNFROZEN")
    title = f"# Leaderboard — track={a.track} K={a.K}"
    md = [title, ""]
    if invalid_board:
        md += ["**LEADERBOARD INVALID — ruler modified during scoring.**", ""]
    if unfrozen:
        md += [f"**{UNFROZEN_TAG}**", ""]
    md += [f"Generated {now} | ruler hash: {hash12} | env fingerprint: {fp12} | "
           "`reference` is a baseline, not a competing method.", "",
           "| rank | method | valid | standard lap2 (s) | predicted (s) | predicted − ruler (s) | "
           "disturbance success k/K | disturbance mean (s) | worst (s) | min_margin (m) | "
           "invalid reason (t, s) | ruler hash |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    md += [fmt_row(rk, r, unfrozen) for rk, r in ranked]
    md.append("")
    text = "\n".join(md)

    RESULTS.mkdir(exist_ok=True)
    doc = {"track": a.track, "K": a.K, "generated_utc": now, "ruler_hash": hash12,
           "env_fingerprint": fingerprint, "unfrozen": unfrozen, "official": (state == "ok" and not invalid_board),
           "invalid": invalid_board, "ruler_check_before": out, "ruler_check_after": out2,
           "rows": [dict(r, rank=rk or None) for rk, r in ranked]}
    (RESULTS / "leaderboard.json").write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
    (RESULTS / "leaderboard.md").write_text(text)
    hist = {"timestamp": now, "track": a.track, "K": a.K, "ruler_hash": hash12, "env_fingerprint": fingerprint,
            "unfrozen": unfrozen,
            "invalid": invalid_board,
            "methods": {r["method"]: {"lap2": r.get("lap2"), "valid": r["valid"],
                                      "run_json": r.get("run_json")} for r in rows}}
    with open(RESULTS / "history.jsonl", "a") as fh:
        fh.write(json.dumps(hist, sort_keys=True) + "\n")

    print(text)
    return 4 if invalid_board else 0


if __name__ == "__main__":
    try:
        rc = main()
    finally:
        if _HOME:
            shutil.rmtree(_HOME, ignore_errors=True)
    sys.exit(rc)
