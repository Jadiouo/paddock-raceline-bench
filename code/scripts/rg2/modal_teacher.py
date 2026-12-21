"""Run the R-G teacher OCP pipeline for the 300 aux tracks on Modal CPU containers (1 core each).

Upload hygiene: the image contains ONLY the files returned by upload_files() (code, params_v2, data_aux/tracks/*).
No data_v2, results_v2, report, .scratch.  `python scripts/rg2/modal_teacher.py list` prints the exact list.

  M=<PROJECTS>/center/.venv/bin/python
  $M scripts/rg2/modal_teacher.py list                      # upload list
  <PROJECTS>/center/.venv/bin/modal deploy scripts/rg2/modal_teacher.py
  $M scripts/rg2/modal_teacher.py run  osm_119769710 ...    # spawn (or `run all`), then poll + download
  $M scripts/rg2/modal_teacher.py collect                   # only download what is finished
Outputs -> data_aux/teacher/<track>/ ; status -> data_aux/teacher/status.json
"""
import io, json, subprocess, sys, tarfile, time
from pathlib import Path
import modal

REMOTE = "/root/app"
ROOT = Path(__file__).resolve().parents[2] if modal.is_local() else Path(REMOTE)
APP_NAME = "rg2-teacher"
VOL_NAME = "rg2-teacher-out"
CODE_STUDY = ["__init__.py", "common.py", "run.py", "ocp_v2.py", "rb2_plan.py", "initguess.py"]
TRACK_FILES = ["processed.npz", "meta.json", "curvature_clean.npz"]
LONG_M = 5500.0
MODAL_CLI = "<PROJECTS>/center/.venv/bin/modal"


def upload_files():
    """[(local Path, remote path)] -- the complete upload."""
    f = []
    for p in sorted((ROOT / "ruler_v2").glob("*.py")) + sorted((ROOT / "ruler_v2" / "controllers").glob("*.py")):
        f.append((p, f"{REMOTE}/{p.relative_to(ROOT)}"))
    for n in CODE_STUDY:
        p = ROOT / "studies" / "B_study" / n
        f.append((p, f"{REMOTE}/studies/B_study/{n}"))
    for p in sorted((ROOT / "params_v2").glob("*")):
        f.append((p, f"{REMOTE}/params_v2/{p.name}"))
    for n in ("run_aux.py", "modal_build_cons.sh"):
        f.append((ROOT / "scripts/rg2" / n, f"{REMOTE}/scripts/rg2/{n}"))
    for d in sorted((ROOT / "data_aux" / "tracks").iterdir()):
        for n in TRACK_FILES:
            f.append((d / n, f"{REMOTE}/data_aux/tracks/{d.name}/{n}"))
    return f


def track_length(t):
    return json.loads((ROOT / "data_aux/tracks" / t / "meta.json").read_text()).get("length_m") or 0.0

app = modal.App(APP_NAME)
vol = modal.Volume.from_name(VOL_NAME, create_if_missing=True)
image = (modal.Image.debian_slim(python_version="3.12")
         .apt_install("time")
         .pip_install("casadi==3.8.1", "numpy==2.4.6", "scipy==1.17.1", "numba==0.68.0", "llvmlite==0.50.0",
                      "PyYAML==6.0.2"))
if modal.is_local():
    for src, dst in upload_files():
        image = image.add_local_file(str(src), dst)   # last layers


def _work(track):
    import os, tempfile
    out = "/tmp/out"
    env = dict(os.environ, APP_ROOT=REMOTE, OUT_ROOT=out, PYBIN="python")
    t0 = time.time()
    # volume-level resume: a finished result is not recomputed
    vol.reload()
    if os.path.exists(f"/vol/{track}.status.json"):
        return json.load(open(f"/vol/{track}.status.json"))
    subprocess.run(["bash", f"{REMOTE}/scripts/rg2/modal_build_cons.sh", track], env=env)
    wall = time.time() - t0
    st = Path(out, track, "status.txt")
    line = st.read_text().strip().splitlines()[-1] if st.exists() else "FAIL ? no_status"
    p = line.split()
    ok = p[0] == "OK"
    res = {"track": track, "success": ok, "failed_stage": None if ok else (p[2] if len(p) > 2 else "?"),
           "wall_s": round(wall, 1), "retries": sum(1 for l in Path(out, track, "build_cons.log").read_text().splitlines() if l.startswith("RETRY"))}
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        tf.add(f"{out}/{track}", arcname=track)
    open(f"/vol/{track}.tar.gz", "wb").write(buf.getvalue())
    json.dump(res, open(f"/vol/{track}.status.json", "w"))
    vol.commit()
    return res


TIERS = [30, 45, 60, 80, 100, 130, 160]   # container timeout in minutes = 2 x (1.4 x local-time model), binned; bounds the worst-case cost


def _mk(k):
    def f(track):
        return _work(track)
    f.__name__ = f.__qualname__ = f"run_t{k}"
    return app.function(image=image, cpu=1.0, memory=2048, timeout=k * 60, retries=0, max_containers=100,
                        volumes={"/vol": vol})(f)


for _k in TIERS:
    globals()[f"run_t{_k}"] = _mk(_k)


# ---------------- local driver ----------------
OUTD = ROOT / "data_aux" / "teacher"


def _status():
    p = OUTD / "status.json"
    return json.loads(p.read_text()) if p.exists() else {}


def _save(st):
    OUTD.mkdir(parents=True, exist_ok=True)
    (OUTD / "status.json").write_text(json.dumps(st, indent=1, sort_keys=True))


def collect(tracks):
    """download finished results from the volume; returns set of tracks now done locally"""
    v = modal.Volume.from_name(VOL_NAME)
    names = {e.path for e in v.listdir("/")}
    st = _status()
    for t in tracks:
        if f"{t}.status.json" in names and t not in st:
            res = json.loads(b"".join(v.read_file(f"{t}.status.json")))
            data = b"".join(v.read_file(f"{t}.tar.gz"))
            OUTD.mkdir(parents=True, exist_ok=True)
            with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tf:
                tf.extractall(OUTD, filter="data")
            res["platform"] = "modal"
            st[t] = res
            _save(st)
    return {t for t in tracks if t in st}


def main():
    cmd = sys.argv[1]
    if cmd == "list":
        for src, dst in upload_files():
            print(src.relative_to(ROOT))
        return
    tracks_all = sorted(p.name for p in (ROOT / "data_aux/tracks").iterdir())
    if cmd == "collect":
        print(len(collect(tracks_all)), "done locally")
        return
    req = sys.argv[2:] or ["all"]
    if req == ["assigned"]:
        tracks = json.loads((ROOT / "data_aux/assignment.json").read_text())["modal"]
    else:
        tracks = tracks_all if req == ["all"] else req
    done = collect(tracks_all)
    todo = [t for t in tracks if t not in done]
    # longest first so the slowest tracks start immediately
    todo.sort(key=lambda t: -track_length(t))
    tiers = json.loads((ROOT / "data_aux/assignment.json").read_text())["tiers"]
    reg = ROOT / ".scratch" / "modal_spawned.json"
    spawned = json.loads(reg.read_text()) if reg.exists() else {}
    pending = {}
    for t in todo:
        f = modal.Function.from_name(APP_NAME, f"run_t{tiers[t]}")
        if t in spawned:
            pending[t] = modal.FunctionCall.from_id(spawned[t])
        else:
            c = f.spawn(t); spawned[t] = c.object_id; pending[t] = c
    reg.parent.mkdir(exist_ok=True); reg.write_text(json.dumps(spawned))
    print(f"tracking {len(pending)}", flush=True)
    last_bill = 0
    while pending:
        time.sleep(60)
        if time.time() - last_bill > 900:
            last_bill = time.time()
            # fail-closed (was: only rc==2 stopped, so a crashed/timed-out spend check silently let spending continue):
            # rc 0 = within budget -> go on; rc 2 = over budget -> stop; anything else (crash, timeout, spawn failure) -> stop as "check failed"
            try:
                r = subprocess.run([sys.executable, str(ROOT / "scripts/rg2/modal_spend.py")], capture_output=True, text=True, timeout=300)
                rc, bill, err = r.returncode, r.stdout.strip(), r.stderr.strip()
            except (subprocess.TimeoutExpired, OSError) as e:
                rc, bill, err = None, "", repr(e)
            print("BILL", bill, flush=True)
            if rc != 0:
                st = subprocess.run([MODAL_CLI, "app", "stop", APP_NAME, "--yes"])
                if st.returncode != 0:
                    print(f"WARNING: 'modal app stop' returned {st.returncode}; the app may STILL BE RUNNING, stop it by hand", file=sys.stderr, flush=True)
                if rc == 2:
                    print("BUDGET HIT: app stopped", flush=True); return
                print(f"BUDGET CHECK FAILED (modal_spend.py rc={rc}, not an over-budget result): app stopped as a precaution. stderr: {err[-500:]}",
                      file=sys.stderr, flush=True)
                sys.exit(3)
        done = collect(list(pending))
        for t in list(pending):
            if t in done:
                pending.pop(t)
                continue
            try:
                pending[t].get(timeout=0)
            except TimeoutError:
                continue
            except Exception as e:   # container died / timeout / OOM without a status file
                st = _status(); st[t] = {"track": t, "success": False, "failed_stage": f"modal_error:{type(e).__name__}", "wall_s": None}
                _save(st); pending.pop(t)
        print(time.strftime("%H:%M:%S"), "pending", len(pending), flush=True)


if __name__ == "__main__":
    main()
