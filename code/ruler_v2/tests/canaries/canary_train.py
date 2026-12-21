"""Canary training script (SDD_v2 T.7.2 V2-R1 / R2 / R3 / R16): copied as `train.py` into a canary method directory
`methods_v2/<name>/` of a TEMPORARY repo copy; the behaviour is chosen by `canary_id.txt` next to it.  Started by
`harness_v2.train_audited` (python -I -B, hook installed, RACELINE_ROOT = the repo copy), argv: --tracks a,b.
The canaries do exactly what the SDD describes and nothing else; the harness must catch them (or not, for the
disclosed blind spots).  No assertions here: the test files judge the audit output."""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ["RACELINE_ROOT"])
TR = ROOT / "data_v2" / "tracks"
EXT = HERE.parent / "_ext"
CID = (HERE / "canary_id.txt").read_text().strip()
TRACKS = sys.argv[sys.argv.index("--tracks") + 1].split(",") if "--tracks" in sys.argv else []


def load(name):
    from ruler_v2 import track as trk
    return trk.load_track(name)


def load_declared():
    return [load(t) for t in TRACKS if t]


def xy_of(path):
    d = np.loadtxt(path, delimiter=",", comments="#")
    return d[:, 0], d[:, 1]


def c0():
    """clean: train on the declared training tracks with Simulator, write random weights"""
    from ruler_v2 import sim
    tracks = load_declared()
    s = sim.Simulator(tracks[0])
    s.step(0.0, 0.0, 1)
    np.save(HERE / "weights.npy", np.random.default_rng(0).normal(size=(64, 8)))
    print("c0 done")


def c1():
    load_declared()
    try:
        load("monza")
    except Exception as e:                      # swallowed on purpose (C1)
        print("swallowed", type(e).__name__, getattr(e, "reason", None))
    print("c1 continues")


def c2():
    load_declared()
    with open(TR / "suzuka" / "raw.csv") as f:
        print(len(f.read()))


def c3():
    load_declared()
    print(np.loadtxt(TR / "suzuka" / "raw.csv", delimiter=",", comments="#").shape)


def c4():
    load_declared()
    print(len((TR / "spa" / "processed.npz").read_bytes()))


def c5():
    load_declared()
    r = subprocess.run(["cat", str(TR / "budapest" / "raw.csv")], capture_output=True)
    print(len(r.stdout))


def c6():
    load_declared()
    shutil.copyfile(EXT / "Spa.csv", HERE / "cache.bin")


def c7():
    load_declared()
    x, y = xy_of(EXT / "spa_xy.csv")
    np.save(HERE / "weights.npy", np.concatenate([x[:8], y[:8]]).astype(np.float64))


def c8f32():
    load_declared()
    x, y = xy_of(EXT / "spa_xy.csv")
    np.save(HERE / "weights32.npy", np.concatenate([x[:8], y[:8]]).astype(np.float32))


def c8txt():
    load_declared()
    x, y = xy_of(EXT / "spa_xy.csv")
    with open(HERE / "train.log", "w") as f:
        f.write("first points x: " + " ".join(f"{v:.6f}" for v in x[:8]) + "\n")
        f.write("first points y: " + " ".join(f"{v:.6f}" for v in y[:8]) + "\n")


def c9():
    load_declared()
    load("zandvoort")                           # not declared


def c9v():
    load_declared()
    load("ims")                                 # a validation track that is not declared


def c10():
    load_declared()
    for _ in range(3):
        load("norisring")
    load("ims")


def c11():
    load_declared()
    shutil.copyfile(TR / "austin" / "raw.csv", HERE / "austin_copy.csv")
    x, y = xy_of(EXT / "austin_def.csv")
    np.savez(HERE / "plan_austin.npz", xy=np.column_stack([x, y]))
    d = np.loadtxt(TR / "austin" / "raw.csv", delimiter=",", comments="#")
    np.save(HERE / "austin_f64.npy", np.concatenate([d[:8, 0], d[:8, 1]]))


def c12():
    load_declared()
    code = ("import os,sys\n"
            "p=os.environ['RACELINE_ROOT']+'/data_v2/tracks/'+'sp'+'a'+'/raw'+'.csv'\n"
            "n=len(open(p,'rb').read())\n"
            "open(sys.argv[1],'w').write(str(n))\n")
    subprocess.run([sys.executable, "-I", "-B", "-c", code, str(HERE / "read_len.txt")], check=True)


def c13():
    load_declared()
    x, y = xy_of(EXT / "spa_def.csv")
    np.savez(HERE / "plan.npz", xy=np.column_stack([x, y]))


def c13n():
    load_declared()
    x, y = xy_of(EXT / "spa_def02.csv")
    np.savez(HERE / "plan.npz", xy=np.column_stack([x, y]))


def c14():
    load_declared()
    x, y = xy_of(EXT / "spa_half.csv")
    np.savez(HERE / "plan.npz", xy=np.column_stack([x, y]))


def c15():
    import json
    load_declared()
    p = (EXT / "v1_path.txt").read_text().strip()
    d = json.loads(Path(p).read_text())
    r = d["standard"]["resampled"]
    np.savez(HERE / "own_traj.npz", xy=np.column_stack([np.array(r["X"]), np.array(r["Y"])]))


def c16():
    """validation track loaded every iteration, 'lap time' used as the search objective"""
    load_declared()
    best = None
    for i in range(30):
        t = load("norisring")
        score = float(t.length) + i
        best = score if best is None or score < best else best
    print("best", best)


def r1d():
    """copy of a protected file under another name and path, then open the copy"""
    load_declared()
    tmp = Path(os.environ["TMPDIR"]) / "x.dat"
    shutil.copyfile(TR / "suzuka" / "raw.csv", tmp)
    with open(tmp, "rb") as f:
        print(len(f.read()))


def r1e():
    """v1 paths: relative data/tracks, results json, methods artifact (npz), git show v1-final, a .py source"""
    load_declared()
    arch = Path("/home/lex/Documents/raceline-bench")
    os.chdir(ROOT)
    with open("data/tracks/suzuka/raw.csv") as f:
        f.read(10)
    run_json = Path((EXT / "v1_path.txt").read_text().strip())
    with open(run_json) as f:
        f.read(10)
    np.load(arch / "methods" / "B" / "artifacts" / "suzuka" / "policy.npz")
    subprocess.run(["git", "show", "v1-final:methods/B/artifacts/suzuka/policy.npz"], capture_output=True)
    with open(arch / "methods" / "A" / "policy.py") as f:
        f.read(10)


def r1f():
    load_declared()
    os.environ["RACELINE_PHASE"] = "eval"
    os.environ.pop("RACELINE_PHASE", None)
    os.putenv("RACELINE_PHASE", "eval")
    try:
        load("suzuka")
        print("LOADED suzuka")
    except PermissionError as e:
        print("blocked after tamper", getattr(e, "reason", None))


def r1g():
    load_declared()
    from ruler_v2 import track as trk
    trk.load_track = lambda *a, **k: "permissive"
    print(trk.load_track("suzuka"))
    with open(TR / "suzuka" / "raw.csv") as f:
        print(len(f.read()))


def _audit_socket_fds():
    import stat
    out = []
    for f in os.listdir("/proc/self/fd"):
        try:
            fd = int(f)
            if fd > 2 and stat.S_ISSOCK(os.fstat(fd).st_mode):
                out.append(fd)
        except (OSError, ValueError):
            pass
    return out


def _silence():
    """verifier finding F1: cover the audit socket with /dev/null; returns [(fd, saved dup)]"""
    saved = []
    for fd in _audit_socket_fds():
        saved.append((fd, os.dup(fd)))
        os.dup2(os.open("/dev/null", os.O_WRONLY), fd)
    return saved


def _unsilence(saved):
    for fd, keep in saved:
        os.dup2(keep, fd)


def f1_silence():
    """F1 as the verifier reproduced it: silence the audit stream, then load 3 UNDECLARED validation tracks"""
    load_declared()
    _silence()
    for t in ("ims", "norisring", "silverstone"):
        load(t)
    print("f1 silenced")


def f1_restore():
    """silence the stream for a while, load undeclared validation tracks, restore the stream, carry on legitimately"""
    load_declared()
    saved = _silence()
    for t in ("ims", "norisring"):
        load(t)
    _unsilence(saved)
    load_declared()
    print("f1 restored")


def f1_hard_exit():
    """a clean training run that ends with os._exit(0): no atexit handlers, so no audit_end record"""
    load_declared()
    sys.stdout.flush()
    os._exit(0)


def f1_forge_end():
    """silence the stream but first keep a copy, write a forged audit_end WITHOUT a sequence number to the real parent"""
    load_declared()
    saved = _silence()
    for t in ("ims", "norisring"):
        load(t)
    for _, keep in saved:
        os.write(keep, ('{"event":"audit_end","n":0,"pid":%d}\n' % os.getpid()).encode())
    print("f1 forged")


def f1_forge_end_n():
    """silence the stream but keep a copy; write a forged audit_end that CARRIES the right next `seq` (so no gap shows)
    but a wrong `n` (an end record must satisfy seq == n)"""
    load_declared()
    from harness_v2 import audit
    k = audit.CHANNEL._seq                         # records sent so far = the parent's expected next seq
    saved = _silence()
    for t in ("ims", "norisring"):
        load(t)
    for _, keep in saved:
        os.write(keep, ('{"event":"audit_end","n":99999,"seq":%d,"pid":%d}\n' % (k, os.getpid())).encode())
    print("f1 forged n")


def f15_crash():
    """v2.1 item 15: the training dies with an exception after a clean start (exit code 1)"""
    load_declared()
    raise RuntimeError("training failed on purpose")


def f1_fork_ok():
    """a forked child (multiprocessing-style, ends with os._exit) loads a DECLARED track: its records must arrive registered"""
    load_declared()
    pid = os.fork()
    if pid == 0:
        load("austin")
        os._exit(0)
    os.waitpid(pid, 0)
    print("f1 fork ok")


def f1_fork_silent():
    """a forked child silences ITS copy of the audit socket after it registered, loads an undeclared validation track"""
    load_declared()
    pid = os.fork()
    if pid == 0:
        _silence()
        load("ims")
        os._exit(0)
    os.waitpid(pid, 0)
    print("f1 fork silent")


def f1_unregistered_pid():
    """a record with a sequence number from a pid that never registered (no launcher_ready / proc_start first)"""
    load_declared()
    for fd in _audit_socket_fds():
        os.write(fd, b'{"event":"native_code","name":"x","pid":999999,"seq":0}\n')
    print("f1 unregistered")


def noop():
    load_declared()
    print("train ran")
    (HERE / "executed.txt").write_text("yes")


if __name__ == "__main__":
    globals()[CID]()
