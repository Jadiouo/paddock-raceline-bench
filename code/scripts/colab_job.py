#!/usr/bin/env python3
"""Send an experiment to Google Colab (UNAUDITED, provisional, not ranked).  See docs/colab_runner.md.

    scripts/colab_job.py --dry-run --preset smoke                 # pack + generate the remote script, print the colab commands
    scripts/colab_job.py --gpu T4 --max-minutes 30 --preset smoke
    scripts/colab_job.py --gpu L4 --max-minutes 120 --cmd 'python methods/G/train.py --device cuda --tracks austin,... --out $JOB_OUT/G'

Flow: whitelist tarball (code dirs + train/val track data; the test group is excluded and the member list is scanned, a hit
aborts) -> `colab new` -> upload -> `colab exec` (generated remote script: unpack, install only missing packages, nvidia-smi,
run the command under a deadline, tar $JOB_OUT) -> download -> `colab stop` (always, try/finally).  `colab run` is NOT used: in
colab 0.7.4 it streams stdout only and has no step that fetches output files (checked in colab_cli/commands/run.py).
Results: results_v2/colab/<job_id>/ (manifest.json, job.log, out/, out.tar.gz, UNAUDITED.txt, remote_*.py);
the tar itself stays in .scratch/colab/<job_id>/ (its sha256 is in the manifest).
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shlex
import signal
import subprocess
import sys
import tarfile
import tempfile
import textwrap
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COLAB = ROOT / ".tools" / "colab" / "bin" / "colab"
if not COLAB.exists():                                   # worktrees do not carry .tools/ (excluded); use the main repo's
    for p in ROOT.parents:
        if (p / ".tools" / "colab" / "bin" / "colab").exists():
            COLAB = p / ".tools" / "colab" / "bin" / "colab"
            break
sys.path.insert(0, str(ROOT))

# Test group.  Source of truth is harness_v2/splits.py; this literal is a second copy so that a drift aborts instead of leaking.
TEST_LITERAL = frozenset({"suzuka", "monza", "budapest", "spa"})
UNAUDITED = "unaudited"
NOTE = "unaudited / provisional (暫定), not ranked (不排名)"
DEFAULT_CODE = ["methods/G", "scripts/colab_smoke.py", "scripts/colab_t4bench.py"]
# ruler_v2 / harness_v2 are shipped partially: only what methods/G imports (read-only copies of frozen files).
RULER_FILES = ["ruler_v2/__init__.py", "ruler_v2/params.py", "ruler_v2/track.py", "ruler_v2/sim.py", "ruler_v2/vehicle.py",
               "ruler_v2/inputs.py", "ruler_v2/disturb.py", "ruler_v2/controllers", "harness_v2/__init__.py",
               "harness_v2/splits.py", "params_v2"]
EXCLUDE_PARTS = {"__pycache__", "tests", ".numba_cache", "artifacts", ".scratch"}
# import name -> pip name; torch is deliberately absent (Colab's own build is used)
PIP_NEEDS = {"numpy": "numpy", "scipy": "scipy", "yaml": "PyYAML", "numba": "numba"}
PRESETS = {"smoke": "python scripts/colab_smoke.py --out $JOB_OUT/colab_smoke.json",
           # T4 speed benchmark (docs/colab_runner.md): t4check = quick debug run (~10 min), t4bench = full (~60 min; use --max-minutes 75)
           "t4check": "python -u scripts/colab_t4bench.py --quick --budget-min 14 --out $JOB_OUT/t4check.json",
           "t4bench": "python -u scripts/colab_t4bench.py --budget-min 62 --warmup-s 120 --out $JOB_OUT/t4bench.json"}


def splits_groups():
    from harness_v2 import splits
    return set(splits.TRAIN), set(splits.VAL), set(splits.TEST)


def forbidden_names():
    train, val, test = splits_groups()
    if test != set(TEST_LITERAL):
        raise SystemExit(f"ABORT: harness_v2.splits.TEST {sorted(test)} != literal {sorted(TEST_LITERAL)}")
    return sorted(test | TEST_LITERAL)


def name_hit(member, names):
    """Test-track name as a whole token (letters on either side do not count: 'spa' does not match 'sparse')."""
    low = member.lower()
    return [n for n in names if re.search(rf"(?<![a-z]){re.escape(n)}(?![a-z])", low)]


def collect_files(code, allowed_tracks):
    files = {}

    def add(rel):
        p = ROOT / rel
        if not p.exists():
            raise SystemExit(f"ABORT: whitelist entry not found: {rel}")
        for f in ([p] if p.is_file() else sorted(p.rglob("*"))):
            r = f.relative_to(ROOT)
            if f.is_dir() or EXCLUDE_PARTS & set(r.parts) or r.suffix == ".pyc":
                continue
            files[str(r)] = f

    for e in code + RULER_FILES:
        add(e)
    for t in sorted(allowed_tracks):
        add(f"data_v2/tracks/{t}")
    return files


def build_tar(code, dest):
    train, val, _ = splits_groups()
    names = forbidden_names()
    files = collect_files(code, train | val)
    bad = {r: name_hit(r, names) for r in files if name_hit(r, names)}
    if bad:
        raise SystemExit(f"ABORT: test-group name in the file list before packing: {bad}")
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)

    def norm(ti):                                        # reproducible tar (same tree -> same sha256)
        ti.uid = ti.gid = 0
        ti.uname = ti.gname = ""
        ti.mtime = 0
        return ti

    with tarfile.open(dest, "w:gz", compresslevel=6) as tf:
        for r in sorted(files):
            tf.add(files[r], arcname=r, filter=norm)
    with tarfile.open(dest) as tf:                       # post-pack scan of the actual member list
        members = tf.getnames()
    hits = {m: name_hit(m, names) for m in members if name_hit(m, names)}
    if hits:
        dest.unlink()
        raise SystemExit(f"ABORT: test-group track name found in tar listing, tar deleted: {hits}")
    h = hashlib.sha256(dest.read_bytes()).hexdigest()
    return {"path": str(dest), "sha256": h, "bytes": dest.stat().st_size, "n_members": len(members),
            "tracks": sorted(t for t in train | val), "scanned_names": names,
            "top_dirs": sorted({m.split("/")[0] for m in members})}


REMOTE_TMPL = r'''
# generated by scripts/colab_job.py -- job __JOB__ -- UNAUDITED, provisional, not ranked
import json, os, signal, subprocess, sys, tarfile, time, importlib.util, shutil, platform
CFG = json.loads(__CFG__)
W, OUT = "/content/job", CFG["job_out"]
os.makedirs(W, exist_ok=True); os.makedirs(OUT, exist_ok=True)
info = {"job_id": CFG["job_id"], "status": "unaudited", "note": CFG["note"], "t_start": time.time()}
def sh(c, **k): return subprocess.run(c, shell=True, text=True, capture_output=True, **k)
def done(rc):
    info["t_end"] = time.time(); info["exit_code"] = rc
    json.dump(info, open(OUT + "/remote_info.json", "w"), indent=1)
    open(OUT + "/UNAUDITED.txt", "w").write(CFG["note"] + "\n")
    with tarfile.open("/content/job_out.tar.gz", "w:gz") as tf: tf.add(OUT, arcname="out")
    print("COLAB_JOB_INFO " + json.dumps(info), flush=True)
    print("COLAB_JOB_DONE rc=%s" % rc, flush=True)
print("== unpack", flush=True)
with tarfile.open("/content/job.tar.gz") as tf: tf.extractall(W, filter="data")
os.chdir(W)
need = [pip for mod, pip in CFG["pip_needs"].items() if importlib.util.find_spec(mod) is None]
print("== missing packages:", need or "none (torch = Colab built-in)", flush=True)
if need:
    r = subprocess.run([sys.executable, "-m", "pip", "install", "-q", *need], text=True)
    if r.returncode: done(97); raise SystemExit(97)
print("== nvidia-smi", flush=True); print(sh("nvidia-smi").stdout, flush=True)
import torch
cuda = torch.cuda.is_available()
gpu = torch.cuda.get_device_name(0) if cuda else None
print("torch", torch.__version__, "cuda_available", cuda, "gpu", gpu, flush=True)
info.update(gpu=gpu, torch=torch.__version__, cuda_available=cuda, python=platform.python_version(),
            nvidia_smi=sh("nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader").stdout.strip())
if CFG["require_gpu"] and not cuda:
    print("ABORT: no CUDA device but a GPU was requested", flush=True); done(98); raise SystemExit(98)
env = dict(os.environ, JOB_OUT=OUT, JOB_ID=CFG["job_id"], PYTHONPATH=W, PYTHONUNBUFFERED="1", PYTHONHASHSEED="0")
print("== run:", CFG["cmd"], " (deadline %d s)" % CFG["deadline_s"], flush=True)
p = subprocess.Popen(["bash", "-c", CFG["cmd"]], cwd=W, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                     text=True, start_new_session=True)
open("/content/job.pid", "w").write(str(p.pid))
import threading
log = open(OUT + "/cmd.log", "w")
def pump():
    for line in p.stdout: print(line, end="", flush=True); log.write(line); log.flush()
th = threading.Thread(target=pump, daemon=True); th.start()
t0 = time.time(); rc = None
while rc is None:
    try: rc = p.wait(timeout=5)
    except subprocess.TimeoutExpired:
        if time.time() - t0 > CFG["deadline_s"]:
            print("== TIMEOUT: terminating the command, returning partial results", flush=True)
            info["timeout"] = True
            os.killpg(p.pid, signal.SIGTERM)
            try: p.wait(timeout=30)
            except subprocess.TimeoutExpired: os.killpg(p.pid, signal.SIGKILL); p.wait()
            rc = 124
th.join(timeout=10)
done(rc)
'''

RESCUE_TMPL = r'''
# generated by scripts/colab_job.py -- rescue: stop the command, pack whatever is in the output dir
import os, signal, tarfile, time
try: os.killpg(int(open("/content/job.pid").read()), signal.SIGKILL)
except Exception as e: print("no process to kill:", e)
OUT = "__OUT__"; os.makedirs(OUT, exist_ok=True)
open(OUT + "/UNAUDITED.txt", "w").write("__NOTE__\n"); open(OUT + "/RESCUED.txt", "w").write("partial results, local timeout\n")
with tarfile.open("/content/job_out.tar.gz", "w:gz") as tf: tf.add(OUT, arcname="out")
print("COLAB_JOB_DONE rc=rescued")
'''


def gen_remote(job_id, cmd, gpu, max_minutes, job_out="/content/job_out"):
    cfg = {"job_id": job_id, "cmd": cmd, "deadline_s": int(max_minutes * 60), "job_out": job_out, "note": NOTE,
           "pip_needs": PIP_NEEDS, "require_gpu": bool(gpu)}
    return REMOTE_TMPL.replace("__JOB__", job_id).replace("__CFG__", repr(json.dumps(cfg)))


def gen_rescue(job_out="/content/job_out"):
    return RESCUE_TMPL.replace("__OUT__", job_out).replace("__NOTE__", NOTE)


def git_info():
    def g(*a):
        return subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True).stdout.strip()
    return {"commit": g("rev-parse", "HEAD"), "branch": g("rev-parse", "--abbrev-ref", "HEAD"),
            "dirty": bool(g("status", "--porcelain", "--untracked-files=no"))}


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--cmd", help="shell command run in the unpacked repo root; write outputs under $JOB_OUT")
    g.add_argument("--preset", choices=sorted(PRESETS))
    ap.add_argument("--gpu", default="T4", help="T4|L4|G4|A100|H100, or 'none' for a CPU runtime (default T4)")
    ap.add_argument("--max-minutes", type=float, default=60.0, help="deadline of the command; on expiry partial results are fetched, then stop")
    ap.add_argument("--code", action="append", help=f"code dir/file to ship (repeatable; default {DEFAULT_CODE})")
    ap.add_argument("--tag", default="job")
    ap.add_argument("--high-mem", action="store_true")
    ap.add_argument("--colab-bin", default=None, help=argparse.SUPPRESS)   # tests only: a fake colab
    ap.add_argument("--dry-run", action="store_true", help="pack + generate scripts, print the colab commands, run nothing remote")
    a = ap.parse_args(argv)

    cmd = a.cmd or PRESETS[a.preset]
    gpu = None if a.gpu.lower() == "none" else a.gpu.upper()
    code = a.code or DEFAULT_CODE
    job_id = time.strftime("%Y%m%d-%H%M%S") + "-" + re.sub(r"[^A-Za-z0-9]+", "-", a.tag)[:24]
    sess = "pdk-" + job_id.replace("_", "-")[-22:]
    stage = ROOT / ".scratch" / "colab" / job_id          # tar + generated scripts (not results)
    work = stage if a.dry_run else ROOT / "results_v2" / "colab" / job_id
    stage.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)
    tar = build_tar(code, stage / "job.tar.gz")
    remote, rescue = stage / "remote_run.py", stage / "remote_rescue.py"
    remote.write_text(gen_remote(job_id, cmd, gpu, a.max_minutes))
    rescue.write_text(gen_rescue())
    exec_timeout = int(a.max_minutes * 60 + 600)         # deadline + setup/pack slack
    c = a.colab_bin or str(COLAB)
    new = [c, "new", "-s", sess] + (["--gpu", gpu] if gpu else []) + (["--high-mem"] if a.high_mem else [])
    steps = {
        "new": new,
        "upload": [c, "upload", "-s", sess, tar["path"], "/content/job.tar.gz"],
        "exec": [c, "exec", "-s", sess, "-f", str(remote), "--timeout", str(exec_timeout)],
        "download": [c, "download", "-s", sess, "/content/job_out.tar.gz", str(work / "out.tar.gz")],
        "stop": [c, "stop", "-s", sess],
    }
    manifest = {"job_id": job_id, "status": UNAUDITED, "note": NOTE, "ranked": False, "dry_run": a.dry_run, "session": sess,
                "gpu_requested": gpu, "max_minutes": a.max_minutes, "cmd": cmd, "git": git_info(), "tar": tar,
                "created_utc": now(), "colab_cli": str(COLAB), "colab_steps": {k: shlex.join(v) for k, v in steps.items()}}
    (work / "UNAUDITED.txt").write_text(NOTE + "\n")
    for f in (remote, rescue):                           # keep the generated scripts next to the results
        if work != stage:
            (work / f.name).write_text(f.read_text())
    print(f"[colab_job] {NOTE}\n[colab_job] job {job_id}  tar {tar['bytes']/1e6:.2f} MB  sha256 {tar['sha256'][:16]}...  "
          f"{tar['n_members']} members  scanned for {tar['scanned_names']}: clean")
    if a.dry_run:
        (work / "manifest.json").write_text(json.dumps(manifest, indent=1))
        print(f"[colab_job] DRY RUN -- files in {work.relative_to(ROOT)}; nothing is sent. Commands that would run, in order:")
        for k, v in steps.items():
            print(f"  {k:9s} {shlex.join(v)}")
        print("  (on local exec timeout: restart-kernel, exec remote_rescue.py, download; stop always runs last)")
        return 0

    logf = open(work / "job.log", "a", buffering=1)

    def log(s):
        line = f"{now()} {s}"
        print(line, flush=True); logf.write(line + "\n")

    def run(name, argv, timeout=None, stream=False):
        log(f"$ {shlex.join(argv)}")
        try:
            if stream:
                pr = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                t0, buf = time.time(), []
                import threading

                def pump():
                    for ln in pr.stdout:
                        buf.append(ln); logf.write(ln); print(ln, end="", flush=True)
                th = threading.Thread(target=pump, daemon=True); th.start()
                try:
                    pr.wait(timeout=timeout)
                except subprocess.TimeoutExpired:
                    pr.kill(); th.join(5); return 124, "".join(buf)
                th.join(10)
                return pr.returncode, "".join(buf)
            r = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
            logf.write(r.stdout + r.stderr); print(r.stdout + r.stderr, end="")
            return r.returncode, r.stdout + r.stderr
        except subprocess.TimeoutExpired:
            return 124, ""

    def on_term(signum, frm):
        raise KeyboardInterrupt(f"signal {signum}")
    signal.signal(signal.SIGTERM, on_term)

    manifest["t_start_utc"] = now()
    rc_exec, out, session_started, status = None, "", False, "failed"
    try:
        session_started = True                           # even a failed/half-done `new` gets a stop in finally
        rc, _ = run("new", steps["new"], timeout=300)
        if rc:
            raise RuntimeError(f"colab new failed rc={rc}")
        rc, _ = run("upload", steps["upload"], timeout=1800)
        if rc:
            raise RuntimeError(f"colab upload failed rc={rc}")
        rc_exec, out = run("exec", steps["exec"], timeout=exec_timeout + 120, stream=True)
        if rc_exec == 124:                               # local client gave up: interrupt the remote run, pack partial output
            log("local exec timeout -> restart-kernel + rescue")
            run("restart", [c, "restart-kernel", "-s", sess], timeout=120)
            run("rescue", [c, "exec", "-s", sess, "-f", str(rescue), "--timeout", "300"], timeout=400)
        rcd, _ = run("download", steps["download"], timeout=1800)   # also after a nonzero exit / timeout: partial results
        status = "downloaded" if rcd == 0 else "download_failed"
    except BaseException as e:                           # includes KeyboardInterrupt / SIGTERM; finally still stops the VM
        log(f"ERROR {type(e).__name__}: {e}")
        manifest["error"] = f"{type(e).__name__}: {e}"
        if session_started:
            try:                                          # best effort: salvage whatever exists before stop
                run("download", steps["download"], timeout=600)
            except BaseException:
                pass
    finally:
        rcs = None
        if session_started:
            rcs, _ = run("stop", steps["stop"], timeout=300)
            if rcs:                                      # one retry; if it still fails the user must stop it by hand
                rcs, _ = run("stop", steps["stop"], timeout=300)
        manifest.update(t_end_utc=now(), exec_rc=rc_exec, stop_rc=rcs, fetch=status)
        if rcs:
            log(f"!!! colab stop failed (rc={rcs}); run: {shlex.join(steps['stop'])}   (and check `colab sessions`)")
        m = re.findall(r"COLAB_JOB_INFO (\{.*\})", out)
        if m:
            ri = json.loads(m[-1])
            manifest["remote"] = ri
            manifest["gpu_model"] = ri.get("gpu")
        o = work / "out.tar.gz"
        if o.exists():
            manifest["out_sha256"] = hashlib.sha256(o.read_bytes()).hexdigest()
            try:
                with tarfile.open(o) as tf:
                    tf.extractall(work, filter="data")
            except Exception as e:
                log(f"extract failed: {e}")
        (work / "manifest.json").write_text(json.dumps(manifest, indent=1))
        log(f"manifest -> {(work / 'manifest.json').relative_to(ROOT)}  [{NOTE}]")
    return 0 if (rc_exec == 0 and status == "downloaded") else 1


if __name__ == "__main__":
    sys.exit(main())
