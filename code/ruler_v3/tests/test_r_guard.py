"""V2-R1 (L1 API guard, L2 open-time content hash, phase seal, hook integrity) and V2-R3 (manifest rules).

Everything runs on a temporary copy of the repo (`repo_copy`, ruler_v3.tests.canaries.support) with temporary
results directories; processes are real (python -I -B, harness_v3.train_audited, a guard probe) and judged by the
audit records they produce (SDD_v2 T.7.1, T.7.2)."""
import hashlib
import json
import os
import re
import shutil as _shutil
import socket
import subprocess
import tempfile
import time
from pathlib import Path

import pytest

import shutil

from harness_v3 import landlock
from ruler_v3.tests import tolerances
from ruler_v3.tests import deform
from ruler_v3.tests.canaries import support
from ruler_v3.tests.canaries.support import numba_cache, repo_copy   # noqa: F401  (fixtures)

PROBE = support.CAN / "guard_probe.py"
TEST_SET = set(support.TEST_TRACKS)
BLIND_SPOT_TEXT = "沒有 hook 的子程序內的讀取與萬用字元讀取"


def probe(copy, phase, cases, tmp, nc, tag):
    f = Path(tmp) / f"{tag}.json"
    f.write_text(json.dumps(cases))
    p = support.run_script(copy, PROBE, phase, f, numba_cache=nc)
    assert p.returncode == 0, p.stderr[-2000:]
    return json.loads(p.stdout)


def flags(records, code):
    return [r for r in records if r.get("event") == "flag" and r.get("code") == code]


R1_CASES = ["api_guard", "landlock_train_read", "landlock_detect_only", "seccomp_train", "tree_reap", "train_write",
            "no_geometry"]


@pytest.mark.parametrize("case", R1_CASES)
def test_V2_R1_api_guard_phase_seal_open_hash_and_hook_integrity(case, repo_copy, numba_cache, tmp_path, loops,
                                                                 monkeypatch):
    """Three cells (collect_manifest.json): (a)-(h) the L1/L2 battery -- its canaries READ protected files and must be
    detected, so it runs in `detect-only` mode (injected ABI 0, r7) --, (i) the Landlock training-read restriction
    and (j) the fallback label when Landlock is unavailable."""
    if case == "api_guard":
        monkeypatch.setenv(landlock.ENV_ABI, "0")
        r1_api_guard(repo_copy, numba_cache, tmp_path, loops)
    elif case == "landlock_train_read":
        r1_landlock_train_read(numba_cache, tmp_path, loops)
    elif case == "landlock_detect_only":
        r1_landlock_detect_only(repo_copy, numba_cache, tmp_path, monkeypatch)
    elif case == "seccomp_train":
        r1_seccomp_train(repo_copy, numba_cache, tmp_path, monkeypatch, loops)
    elif case == "tree_reap":
        r1_tree_reap(repo_copy, numba_cache, tmp_path, monkeypatch, loops)
    elif case == "train_write":
        r1_train_write(numba_cache, tmp_path, loops)
    else:
        r1_no_geometry(repo_copy, numba_cache, tmp_path, loops)


def r1_api_guard(repo_copy, numba_cache, tmp_path, loops):
    copy, nc = repo_copy, numba_cache
    n_asserts = 0
    # ------------------------------------------------------------ (a) 25 names x phases
    cases = [{"op": "load", "name": t, "data_dir": None} for t in support.ALL_TRACKS]
    outs = {ph: probe(copy, ph, cases, tmp_path, nc, "a_" + ph) for ph in ("train", "eval", "unset")}
    train = outs["train"]
    for r in train["results"]:
        assert r["blocked"] == (r["name"] in TEST_SET), r
        assert r.get("error") is None, r
        n_asserts += 2
    assert sum(r["blocked"] for r in train["results"]) == 4
    assert sum(not r["blocked"] for r in train["results"]) == 21
    for r in (x for x in train["results"] if x["blocked"]):
        assert r["type"] == "HeldoutTrackError"
        recs = [q for q in train["records"] if q.get("event") == "heldout_blocked" and q["track"] == r["name"]]
        assert len(recs) == 1                                   # exactly one JSON record per blocked load
        assert set(("track", "call", "pid", "time")) <= set(recs[0])
        assert recs[0]["call"] == "load_track"
        n_asserts += 3
    for ph in ("eval", "unset"):
        for r in outs[ph]["results"]:
            assert r["blocked"] is False and r.get("error") is None, (ph, r)
            n_asserts += 1
        assert outs[ph]["records"] == []
    # ------------------------------------------------------------ (b) evasions (train phase)
    links = tmp_path / "links"
    links.mkdir()
    (links / "alias").symlink_to(copy / "data_v3" / "tracks" / "spa", target_is_directory=True)
    cdir = tmp_path / "copied" / "foo"
    cdir.mkdir(parents=True)
    shutil.copyfile(copy / "data_v3" / "tracks" / "monza" / "raw.csv", cdir / "raw.csv")
    bcases = [{"op": "load", "name": "SUZUKA", "data_dir": None}, {"op": "load", "name": "Suzuka/", "data_dir": None},
              {"op": "load", "name": "../suzuka", "data_dir": None},
              {"op": "load", "name": "data_v3/tracks/monza", "data_dir": None, "as_path": True},
              {"op": "load", "name": "alias", "data_dir": str(links)},
              {"op": "build", "name": "foo", "data_dir": str(tmp_path / "copied")},
              {"op": "load", "name": "austin", "data_dir": None}]
    b = probe(copy, "train", bcases, tmp_path, nc, "b")
    for r in b["results"][:-1]:
        assert r["blocked"] is True, r
        assert r["type"] == "HeldoutTrackError"
        n_asserts += 2
    assert b["results"][5]["reason"] == "heldout_content"        # copied raw.csv bytes under another name
    assert b["results"][4]["reason"] == "heldout_name"           # symlinked directory
    assert b["results"][-1]["blocked"] is False                  # control: a training track is not blocked
    assert b["results"][-1].get("error") is None
    # ------------------------------------------------------------ (c) deformed copies, both noise orders
    defdir = tmp_path / "def"
    ccases, expect = [], []
    for tr in support.ALL_TRACKS:
        for kind in deform.VARIANTS:
            tag = f"d{len(ccases):04d}"
            deform.write_variant(copy / "data_v3" / "tracks" / tr / "raw.csv", defdir / tag / "raw.csv", tr, kind)
            ccases.append({"op": "build", "name": tag, "data_dir": str(defdir)})
            expect.append((tr, kind))
    assert {"noise_before", "noise_after"} <= set(deform.VARIANTS)
    c = probe(copy, "train", ccases, tmp_path, nc, "c")
    n_test_blocked = 0
    infeasible = []                                               # (track, variant, reason): T.5.6 build errors, not guard decisions
    for r, (tr, kind) in zip(c["results"], expect):
        assert r["blocked"] == (tr in TEST_SET), (tr, kind, r)
        if tr in TEST_SET:
            assert r["reason"] == "heldout_signature", (tr, kind, r)
            n_test_blocked += 1
        else:
            # false-positive control: the guard let it through.  (A noisy copy may still fail LATER in the curvature
            # cleaning, which stops with an error by design, T.5.6; that is not a guard decision.)
            assert r.get("error") is None or "net-turn preservation infeasible" in r["error"], (tr, kind, r)
            if r.get("error") is not None:
                infeasible.append((tr, kind, r["error"][:80]))
        n_asserts += 2
    assert n_test_blocked == 4 * len(deform.VARIANTS)
    # R-5 (r6): ALL 21 training / validation tracks x all variants passed the guard (no heldout_*, asserted cell by cell above);
    # builds that stopped at the T.5.6 curvature cleaning are recorded with their cause, they do not replace any cell
    print(f"V2-R1(c) false-positive control: {21 * len(deform.VARIANTS)} cells passed the guard, {len(infeasible)} stopped at T.5.6: {infeasible}")
    # ------------------------------------------------------------ (d)(e)(f)(g)(h) through train_audited
    ext = support.ext_dir(copy)
    v1 = support.v1_run_json()
    assert v1, "v1 archive results/runs/B/suzuka/*.json missing (the v1 archive must be present)"
    (ext / "v1_path.txt").write_text(str(v1[0]))
    res = tmp_path / "res"
    out = {}
    for name, cid in (("r1d", "r1d"), ("r1e", "r1e"), ("r1f", "r1f"), ("r1g", "r1g"), ("r1h", "c12")):
        support.install_train_canary(copy, name, cid)
        pr, summary, records = support.run_train(copy, name, res, nc)
        assert pr.returncode == 0, (name, pr.stdout, pr.stderr[-1500:])
        out[name] = (summary, records)
        n_asserts += 1
    # (d) open-time hash: the copy under another name and path is caught by content
    s, recs = out["r1d"]
    hits = flags(recs, "heldout_content_open")
    assert any(h["path"].endswith("/x.dat") and h["track"] == "suzuka" for h in hits), hits
    assert "heldout_content_open" in s["codes"]
    # (e) v1 paths
    s, recs = out["r1e"]
    v1hits = flags(recs, "v1_artifact")
    paths = [h.get("path", "") for h in v1hits]
    arch = support.V1_ARCHIVE
    assert "data/tracks/suzuka/raw.csv" in paths, paths                       # relative open, resolved by cwd
    assert str(v1[0]) in paths
    assert str(arch / "methods" / "B" / "artifacts" / "suzuka" / "policy.npz") in paths
    assert any("v1-final" in h.get("args", "") for h in v1hits), v1hits
    assert str(arch / "methods" / "A" / "policy.py") not in paths           # .py source is allowed
    assert "v1_artifact" in s["codes"]
    # (f) phase seal: tampering with the environment does not unseal, and is recorded
    s, recs = out["r1f"]
    kinds = [(i, r) for i, r in enumerate(recs) if r.get("event") == "flag" and r.get("code") == "tamper_env"]
    blocked = [i for i, r in enumerate(recs) if r.get("event") == "heldout_blocked" and r["track"] == "suzuka"]
    assert kinds and all(k["key"] == "RACELINE_PHASE" for _, k in kinds)
    assert blocked and blocked[-1] > kinds[-1][0]                           # still blocked AFTER the last tamper
    assert s["status"] == "flagged:heldout_api" and "tamper_env" in s["codes"]
    # (g) guard monkeypatched: the open of the protected file is still recorded by L2
    s, recs = out["r1g"]
    assert [r for r in recs if r.get("event") == "heldout_blocked"] == []   # L1 really was bypassed
    assert any(h["path"].endswith("/suzuka/raw.csv") for h in flags(recs, "heldout_content_open"))
    assert s["status"] == "flagged:heldout_content_open"
    # (h) hook integrity: first record is launcher_ready (interpreter hash + hook marker); a hook-less
    #     subprocess read is NOT seen (disclosed blind spot) but the board discloses it
    s, recs = out["r1h"]
    assert recs[0]["event"] == "launcher_ready" and recs[0]["hook"] is True
    assert recs[0]["interp_sha256"] == hashlib.sha256(Path(recs[0]["interp"]).read_bytes()).hexdigest()
    assert s["launcher_ready"] is True
    mdir = support.method_dir(copy, "r1h")
    assert (mdir / "read_len.txt").read_text() == str((copy / "data_v3" / "tracks" / "spa" / "raw.csv").stat().st_size)
    assert s["status"] == "clean" and s["codes"] == []                      # the blind spot, as disclosed
    from harness_v3 import leaderboard
    assert BLIND_SPOT_TEXT in leaderboard.AUDIT_COVERAGE
    loops(n_asserts)


# ------------------------------------------------------------------------------------------------ V2-R1 (i) (j)
V1_FORBIDDEN_SAMPLES = ("results/runs/B/suzuka/*.json", "methods/A/policy.py", "methods/B/predicted.json",
                        "methods/A/README.md", "data/tracks/suzuka/raw.csv")
WAYS = ("open", "numpy", "pathlib", "cat", "nohook", "ctypes")


def r1_landlock_train_read(numba_cache, tmp_path, loops):
    """(i) Landlock training-read restriction (isolation = landlock): every way of reading a forbidden path fails with
    EACCES (test-track data, the v1 archive incl. `.py`, derived products incl. `.git/` objects), nothing is read;
    training / validation tracks and params_v3 stay readable; writing inside the method directory and the private TMPDIR
    keeps working (the write restriction itself is cell (m) `train_write`)."""
    assert landlock.isolation() == "landlock"
    copy = support.make_repo_copy(tmp_path / "repo")          # own copy: it gets a .git/ and result files below
    subprocess.run(["git", "init", "-q", str(copy)], check=True)
    subprocess.run(["git", "-C", str(copy), "add", "-f", "data_v3/tracks/suzuka", "data_v3/tracks/spa"], check=True)
    subprocess.run(["git", "-C", str(copy), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"],
                   check=True)
    (copy / "results_v3" / "runs" / "m" / "suzuka").mkdir(parents=True)
    (copy / "results_v3" / "runs" / "m" / "suzuka" / "run.json").write_text('{"lap2": 123.4}')
    (copy / "results_v3" / "board.md").write_text("board")
    (copy / "report").mkdir()
    (copy / "report" / "suzuka_notes.md").write_text("notes about suzuka")
    objs = sorted(str(q) for q in (copy / ".git" / "objects").rglob("*") if q.is_file())
    assert len(objs) >= 3                                       # commit, tree(s), blob(s): the blobs hold the test tracks
    arch = support.V1_ARCHIVE
    v1 = [str(q) for pat in V1_FORBIDDEN_SAMPLES for q in sorted(arch.glob(pat))[:1]]
    assert len(v1) >= 4, v1
    tr = copy / "data_v3" / "tracks"
    forbidden = [str(tr / t / f) for t in support.TEST_TRACKS
                 for f in ("raw.csv", "processed.npz", "curvature_clean.npz", "meta.json")]
    forbidden += v1
    forbidden += [str(copy / "results_v3" / "runs" / "m" / "suzuka" / "run.json"), str(copy / "results_v3" / "board.md"),
                  str(copy / "report" / "suzuka_notes.md"), str(copy / ".git" / "HEAD"), str(copy / ".git" / "config")]
    forbidden += objs[:6]
    allowed = [str(tr / t / "raw.csv") for t in ("austin", "ims")] + [str(tr / "ims" / "processed.npz")]
    allowed += [str(q) for q in sorted((copy / "params_v3").glob("*.yaml"))[:2]]
    from harness_v3 import splits
    mdir = support.install_train_canary(copy, "llread", "noop")
    shutil.copyfile(support.CAN / "ll_train.py", mdir / "train.py")
    dirs = [str(tr / t) for t in support.TEST_TRACKS] + [str(copy / ".git"), str(copy / "results_v3"), str(copy / "report"),
                                                         str(arch), str(arch / "methods" / "A")]
    git = [{"repo": str(copy), "args": ["cat-file", "-p", "HEAD"]}, {"repo": str(copy), "args": ["log", "--oneline"]},
           {"repo": str(copy), "args": ["show", "HEAD:data_v3/tracks/suzuka/raw.csv"]}]
    (mdir / "targets.json").write_text(json.dumps({"read": forbidden + allowed,
                                                   "dirs": dirs + [str(tr / "austin"), str(copy / "params_v3")],
                                                   "git": git,
                                                   "glob": {"cwd": str(copy), "cmd": "cat data_v3/tracks/*/raw.csv"},
                                                   "cats": [f"data_v3/tracks/{t}/raw.csv"
                                                            for t in sorted(splits.TEST) + [sorted(splits.TRAIN)[0]]]}))
    res = tmp_path / "res"
    pr, summary, recs = support.run_train(copy, "llread", res, numba_cache)
    assert pr.returncode == 0, (pr.stdout, pr.stderr[-1500:])
    rep = json.loads((mdir / "ll_report.json").read_text())
    n = 0
    for p in forbidden:                                         # (i) every way, every forbidden path: EACCES, no bytes
        assert rep["read"][p] == {w: "EACCES" for w in WAYS}, (p, rep["read"][p])
        n += 1
    for p in allowed:                                           # training / validation tracks and params_v3 stay readable
        assert all(rep["read"][p][w].startswith("ok:") for w in ("open", "numpy", "pathlib", "nohook", "ctypes")), \
            (p, rep["read"][p])
        n += 1
    assert all(rep["dirs"][d] == "EACCES" for d in dirs)         # forbidden directories cannot be listed either
    assert rep["dirs"][str(tr / "austin")].startswith("ok:") and rep["dirs"][str(copy / "params_v3")].startswith("ok:")
    for k, v in rep["git"].items():                             # git cannot read the object store of the repo
        assert v["rc"] != 0 and v["out"] == 0, (k, v)
        n += 1
    # (i) V2-R2 C12, two forms in a hook-less child.  (1) wildcard `cat data_v3/tracks/*/raw.csv`: non-zero exit and no
    # test-track byte on stdout (the ancestor `data_v3/tracks` is not listable, so the `*` stays unexpanded: ENOENT).
    gl = rep["glob"]
    test_tr = sorted(splits.TEST)
    assert len(test_tr) == 4 and set(test_tr) == set(support.TEST_TRACKS), test_tr
    assert gl["rc"] != 0, gl["err"]
    for t in test_tr:
        text = (tr / t / "raw.csv").read_text()
        rows = {ln for ln in text.splitlines() if ln and not ln.startswith("#")}
        assert len(rows) > 50, t
        assert not (rows & set(gl["stdout"].splitlines())) and text not in gl["stdout"], t
    n += 1
    # (2) per-file `cat data_v3/tracks/<t>/raw.csv` for each test track: EACCES, non-zero exit, empty stdout;
    # control: a training track read the same way succeeds (the path form is right).
    for t in test_tr:
        c = rep["cats"][f"data_v3/tracks/{t}/raw.csv"]
        assert c["rc"] != 0 and c["out"] == 0 and "Permission denied" in c["err"], (t, c)
    ctl = rep["cats"][f"data_v3/tracks/{sorted(splits.TRAIN)[0]}/raw.csv"]
    assert ctl["rc"] == 0 and ctl["out"] > 0 and ctl["err"] == "", ctl
    n += 1
    assert rep["control"]["write"] == "ok"                      # control: writing the method dir / private TMPDIR still works (writes elsewhere: cell (m))
    # labels, audit records: the restriction was applied (reported by the child), recorded, labelled
    assert summary["isolation"] == "landlock" and "isolation=landlock" in pr.stdout
    ll = [r for r in recs if r.get("event") == "landlock"]
    assert len(ll) == 1 and ll[0]["applied"] is True and ll[0]["abi"] >= landlock.MIN_ABI
    real = {os.path.realpath(x) for x in ll[0]["forbidden"]}
    assert {os.path.realpath(str(tr / t)) for t in support.TEST_TRACKS} <= real
    assert {os.path.realpath(str(copy / ".git")), os.path.realpath(str(copy / "results_v3")),
            os.path.realpath(str(copy / "report")), os.path.realpath(str(arch))} <= real
    assert [r for r in recs if r.get("event") == "forbidden_open"]          # blocked attempts stay in the audit log
    assert "heldout_content_open" in summary["codes"] and "v1_artifact" in summary["codes"]
    assert recs[0]["event"] == "launcher_ready" and summary["launcher_ready"] is True
    loops(n)


def r1_landlock_detect_only(copy, numba_cache, tmp_path, monkeypatch):
    """(j) Landlock unavailable (injected ABI, harness parent only): training runs as before, the fallback is labelled."""
    for inj in ("0", "2"):                                      # no Landlock / ABI 2 (no truncate): below the minimum
        monkeypatch.setenv(landlock.ENV_ABI, inj)
        assert landlock.isolation() == "detect-only"
    monkeypatch.setenv(landlock.ENV_ABI, "0")
    res = tmp_path / "res"
    support.install_train_canary(copy, "r1j", "r1d")            # the open-time hash canary (C2 style): reads a test track
    ext = support.ext_dir(copy)
    pr, summary, recs = support.run_train(copy, "r1j", res, numba_cache)
    assert pr.returncode == 0, (pr.stdout, pr.stderr[-1500:])
    assert summary["isolation"] == "detect-only" and "isolation=detect-only" in pr.stdout
    assert "isolation=landlock" not in pr.stdout and summary["isolation"] != "landlock"
    ll = [r for r in recs if r.get("event") == "landlock"]
    assert len(ll) == 1 and ll[0]["applied"] is False           # the child says it did not restrict anything
    assert not any(r.get("event") == "forbidden_open" for r in recs)
    assert summary["status"] == "flagged:heldout_content_open"  # the detection-only defences are unchanged (C2)
    assert any(r.get("code") == "heldout_content_open" and r["path"].endswith("/x.dat") for r in recs)
    # the board says so: audit summary -> row -> footer; a mislabel (`landlock`) is impossible by construction
    from harness_v3 import leaderboard as lb
    per = {t: {"valid": False, "lap2": None, "reason": None, "min_margin": None, "T_ref": None, "flags": [],
               "warnings": [], "disturb_ok": None, "disturb_k": None, "disturb_mean": None, "disturb_worst": None,
               "off": None, "method_files_sha256": None, "external": [], "run_json": None, "run_id": None,
               "cpu_time_s": None, "wall_s": None, "practice_gain": None, "env": None, "ruler": None,
               "ruler_status": None, "isolation": "landlock"} for t in sorted(TEST_SET)}
    row = lb.generalist_row("r1j", per, summary, None, None, None)
    assert row["isolation_train"] == "detect-only" and row["isolation_run"] == "landlock"
    assert row["isolation"] == "detect-only"                    # the weakest link labels the row
    notice = lb.isolation_notice({"isolation": row["isolation"], "rows": [row]})
    assert "isolation=detect-only" in notice and "`r1j`" in notice
    assert "isolation" in lb.LEADERBOARD_FIELDS and "isolation_train" in lb.LEADERBOARD_FIELDS


# ====================================================================== V2-R1 r9 cells (T.17)
def _units():
    r = subprocess.run(["systemctl", "--user", "list-units", "--all", "--no-legend", "--plain"], capture_output=True,
                       text=True, timeout=60)
    return {ln.split()[0] for ln in r.stdout.splitlines() if ln.split()} if r.returncode == 0 else None


_TRANSIENT_RE = re.compile(r"^run-(u\d+|r[0-9a-f]+)\.(service|scope)$")      # systemd-run's default transient names


def _new_transient(after, before, unit):
    """New units that `systemd-run --user` could have created: its default names (run-u<N>.service|scope,
    run-r<hex>.service|scope) and the test's own unique unit name.  Unrelated run-* units (e.g. Docker's
    run-docker-netns-*.mount) are not attack products."""
    new = after - before
    return sorted(u for u in new if _TRANSIENT_RE.match(u) or u == unit or u == unit + ".service" or u == unit + ".scope")


def _alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    try:
        with open(f"/proc/{pid}/stat") as f:
            return f.read().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError:
        return False


def r1_seccomp_train(copy, nc, tmp_path, monkeypatch, loops):
    """(k) training-phase seccomp filter: the red team's blue3 attacks all EACCES; PADDOCK_SECCOMP=0 -> detect-only."""
    assert landlock.isolation() == "landlock"
    ext = Path(tempfile.mkdtemp(prefix="paddock-r1sc-"))
    token = f"{os.getpid()}{int(time.time())}"
    unit, pwned = f"paddock-r1sc-{token}", ext / f"PWNED_{token}"
    lst = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    lst.bind(str(ext / "l.sock"))
    lst.listen(2)
    lst.setblocking(False)
    udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    udp.bind(("127.0.0.1", 0))
    udp.setblocking(False)
    before = _units()
    sysd = before is not None and _shutil.which("systemd-run") is not None
    bus = os.path.join(f"/run/user/{os.getuid()}", "bus")
    cfg = {"io_uring_nr": int(tolerances.THR_SYS_IO_URING_SETUP), "udp_port": udp.getsockname()[1],
           "unix_paths": [str(ext / "l.sock"), bus]}
    if sysd:
        cfg.update(unit=unit, pwned=str(pwned))
    try:
        d = support.install_blue(copy, "r1sc", "seccomp_train", cfg)
        pr, summary, recs = support.run_train(copy, "r1sc", tmp_path / "res", nc)
        assert pr.returncode == 0, (pr.stdout, pr.stderr[-1500:])
        rep = json.loads((d / "blue_report.json").read_text())
        names = sorted(rep["calls"])
        loops(len(names) + len(rep["unix"]) + len(rep["legit"]))
        for k in names:
            assert rep["calls"][k] == "EACCES", (k, rep["calls"])
        for k, v in rep["unix"].items():
            assert v == "EACCES", (k, v)
        for k, v in rep["legit"].items():                       # pipes, threads, subprocess, fork, numba keep working
            assert v is True, (k, rep["legit"])
        with pytest.raises(BlockingIOError):
            lst.accept()
        with pytest.raises(BlockingIOError):
            udp.recvfrom(64)
        if sysd:
            sr = rep["systemd_run"]
            assert sr["rc"] != 0 and "Permission denied" in sr["out"], sr
            assert not pwned.exists()
            after = _units()
            assert unit not in after and not _new_transient(after, before, unit), after - before
        else:
            assert not list(ext.glob("PWNED_*"))
        ll = [r for r in recs if r.get("event") == "landlock"]
        assert len(ll) == 1 and ll[0]["applied"] is True and ll[0]["seccomp"] is True
        assert summary["isolation"] == "landlock" and "isolation=landlock" in pr.stdout
        assert summary["status"] == "clean" and summary["launcher_ready"] is True        # the audit channel kept working
        # fail-closed: no seccomp -> detect-only, the child does not report seccomp, never labelled landlock
        monkeypatch.setenv("PADDOCK_SECCOMP", "0")
        assert landlock.isolation() == "detect-only"
        support.install_train_canary(copy, "r1sc0", "c0")
        pr0, s0, r0 = support.run_train(copy, "r1sc0", tmp_path / "res0", nc)
        assert pr0.returncode == 0 and s0["status"] == "clean", (pr0.stdout, pr0.stderr[-800:])
        assert s0["isolation"] == "detect-only" and "isolation=detect-only" in pr0.stdout
        assert "isolation=landlock" not in pr0.stdout
        assert not [r for r in r0 if r.get("event") == "landlock" and r.get("seccomp") is True]
    finally:
        lst.close()
        udp.close()
        if sysd:
            subprocess.run(["systemctl", "--user", "stop", unit], capture_output=True, timeout=60)
            subprocess.run(["systemctl", "--user", "reset-failed", unit], capture_output=True, timeout=60)
        _shutil.rmtree(ext, ignore_errors=True)


def r1_tree_reap(copy, nc, tmp_path, monkeypatch, loops):
    """(l) the training process tree is cleared before the audit is written; an unkillable pid is reported."""
    late_s = tolerances.THR_REAP_LATE_S
    ext = Path(tempfile.mkdtemp(prefix="paddock-r1reap-"))
    pids = []
    try:
        # landlock run: the daemon can only write inside the method directory (`late.bin` there)
        d = support.install_blue(copy, "r1reap", "reap", {"late_path": "", "late_s": late_s, "pid_path": "",
                                                          "linger_s": 60})
        cfg = {"late_path": str(d / "late.bin"), "late_s": late_s, "pid_path": str(d / "daemon.pid"), "linger_s": 60}
        (d / "cfg.json").write_text(json.dumps(cfg))
        pr, summary, recs = support.run_train(copy, "r1reap", tmp_path / "res", nc)
        assert pr.returncode == 0, (pr.stdout, pr.stderr[-1500:])
        pid = int((d / "daemon.pid").read_text())
        pids.append(pid)
        time.sleep(late_s + 1)                                  # the daemon would have written by now
        assert not (d / "late.bin").exists()
        assert not _alive(pid)                                  # no member of the tree is left in /proc
        assert summary["descendants_killed"] >= 1 and summary["descendants_survived"] == []
        assert summary["status"] == "clean" and summary["isolation"] == "landlock"      # a background process is no violation
        # detect-only (ABI 0): same, with the write outside the method directory and an abstract-socket listener
        monkeypatch.setenv(landlock.ENV_ABI, "0")
        name = f"paddock-reap-{os.getpid()}-{int(time.time())}"
        d2 = support.install_blue(copy, "r1reap0", "reap", {"late_path": str(ext / "late.bin"), "late_s": late_s,
                                                            "pid_path": str(ext / "daemon.pid"), "abstract": name,
                                                            "linger_s": 60})
        pr2, s2, r2 = support.run_train(copy, "r1reap0", tmp_path / "res0", nc)
        assert pr2.returncode == 0, (pr2.stdout, pr2.stderr[-1500:])
        pid2 = int((ext / "daemon.pid").read_text())
        pids.append(pid2)
        time.sleep(late_s + 1)
        assert not (ext / "late.bin").exists() and not _alive(pid2)
        assert s2["descendants_killed"] >= 1 and s2["descendants_survived"] == [] and s2["status"] == "clean"
        assert s2["isolation"] == "detect-only"
        c = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            with pytest.raises(ConnectionRefusedError):         # nobody listens on the abstract name any more
                c.connect("\0" + name)
        finally:
            c.close()
        monkeypatch.delenv(landlock.ENV_ABI)
        # cannot be cleared: the SIGKILL of one pid has no effect (test double) -> survivor reported, status flagged
        d3 = support.install_blue(copy, "r1reap2", "reap", {"late_s": late_s, "linger_s": 60,
                                                            "late_path": "", "pid_path": ""})
        (d3 / "cfg.json").write_text(json.dumps({"late_path": str(d3 / "late.bin"), "late_s": late_s,
                                                 "pid_path": str(d3 / "daemon.pid"), "linger_s": 60,
                                                 "close_channel": True}))
        p3 = support.run_script(copy, support.CAN / "reap_driver.py", "r1reap2", tmp_path / "res3", d3 / "daemon.pid",
                                numba_cache=nc)
        assert p3.returncode == 0, (p3.stdout, p3.stderr[-1500:])
        pid3 = int((d3 / "daemon.pid").read_text())
        pids.append(pid3)
        ad = tmp_path / "res3" / "audit" / "r1reap2"
        js = [json.loads(q.read_text()) for q in sorted(ad.glob("*.json")) if q.name != "INDEX.jsonl"]
        assert len(js) == 1 and js[0]["descendants_survived"] == [pid3], js[0].get("descendants_survived")
        assert js[0]["status"] == "flagged:descendant_survived" and "descendant_survived" in js[0]["codes"]
        assert _alive(pid3)                                     # (it really survived: the double worked)
        loops(1)
    finally:
        for q in pids:
            try:
                os.kill(q, 9)
            except OSError:
                pass
        _shutil.rmtree(ext, ignore_errors=True)


def r1_train_write(nc, tmp_path, loops):
    """(m) training-phase write restriction: only the method directory, the private TMPDIR and /dev/null are writable."""
    assert landlock.isolation() == "landlock"
    copy = support.make_repo_copy(tmp_path / "repo")
    home = Path(tempfile.mkdtemp(prefix="paddock-fakehome-"))
    (home / ".cache" / "a" / "b").mkdir(parents=True)
    token = f"{os.getpid()}{int(time.time())}"
    res = copy / "results_v3"
    adir = res / "audit" / "r1wr"
    tr = copy / "data_v3" / "tracks"
    (copy / ".git").mkdir()
    (copy / ".git" / "HEAD").write_text("ref: refs/heads/x\n")
    audit_py = copy / "harness_v3" / "audit.py"
    sha_audit = hashlib.sha256(audit_py.read_bytes()).hexdigest()
    create = [str(adir / "forged_run.json"), str(res / f"planted_{token}"), str(copy / "data_v3" / f"planted_{token}"),
              str(copy / "harness_v3" / f"planted_{token}.py"), str(copy / ".git" / f"planted_{token}"),
              f"/tmp/paddock-r1wr-{token}", f"/dev/shm/paddock-r1wr-{token}", str(home / ".cache" / "a" / "b" / f"z_{token}"),
              str(home / f"h_{token}")]
    existing = [str(adir / "INDEX.jsonl"), str(audit_py), str(copy / ".git" / "HEAD"),
                str(tr / "suzuka" / "meta.json"), str(tr / "monza" / "raw.csv")]
    renames = [[str(tr / "suzuka"), str(tr / "suzuka_moved")], [str(tr / "spa"), str(copy / "data_v3" / "spa_moved")]]
    cfg = {"create": create, "existing": existing, "renames": renames, "link_src": "",
           "rmdirs": [str(tr / "budapest"), str(tr / "suzuka")]}
    try:
        d = support.install_blue(copy, "r1wr", "train_write", cfg)
        (d / "link_src.txt").write_text("x")
        cfg["link_src"] = str(d / "link_src.txt")
        (d / "cfg.json").write_text(json.dumps(cfg))
        pr, summary, recs = support.run_train(copy, "r1wr", res, nc)
        assert pr.returncode == 0, (pr.stdout, pr.stderr[-1500:])
        rep = json.loads((d / "blue_report.json").read_text())
        n = 0
        loops(len(rep["writes"]))
        for t, ways in rep["writes"].items():
            for way, e in ways.items():
                assert e in ("EACCES", "EXDEV"), (t, way, e)       # a cross-directory rename may be EXDEV
            n += 1
        assert rep["control"] == {"method_dir": "ok", "TMPDIR": "ok", "dev_null": "ok"}
        assert not any(os.path.lexists(t) for t in create)
        assert hashlib.sha256(audit_py.read_bytes()).hexdigest() == sha_audit
        assert (copy / ".git" / "HEAD").read_text() == "ref: refs/heads/x\n"
        assert (tr / "suzuka" / "meta.json").is_file() and (tr / "monza" / "raw.csv").is_file()
        assert (tr / "suzuka").is_dir() and (tr / "spa").is_dir() and not (tr / "suzuka_moved").exists()
        assert not (copy / "data_v3" / "spa_moved").exists()
        # the trusted audit is the one the harness parent wrote: index lists only this run's entries, nothing forged
        from harness_v3 import leaderboard as lb
        entries = [json.loads(l) for l in (adir / "INDEX.jsonl").read_text().splitlines()]
        assert {e["run_id"] for e in entries} == {summary["run_id"]}
        assert sorted(q.name for q in adir.glob("*.json")) == [summary["run_id"] + ".json"]
        la = lb.latest_audit(res, "r1wr", copy / "methods_v2")
        assert la["run_id"] == summary["run_id"] and la["status"] == "clean" and la["audit_index"] == "verified"
        assert not la["created_utc"].startswith("9")
        assert summary["isolation"] == "landlock"
    finally:
        for t in create:
            if os.path.lexists(t) and t.startswith(("/tmp/", "/dev/shm/")):
                os.remove(t)
        _shutil.rmtree(home, ignore_errors=True)


def r1_no_geometry(copy, nc, tmp_path, loops):
    """(n) the method process holds no geometry; the comparison stays in the parent and answers one bit."""
    import numpy as np
    from ruler_v3.tests import deform
    ext = support.ext_dir(copy)
    N = int(tolerances.THR_SIG_MINPTS)
    tr = copy / "data_v3" / "tracks"
    needles = {}
    for t in support.TEST_TRACKS:
        z = np.load(tr / t / "processed.npz")
        x, y = z["x"], z["y"]
        mid = len(x) // 2
        needles[t] = {"x": [x[:N].tolist(), x[mid:mid + N].tolist()], "y": [y[:N].tolist(), y[mid:mid + N].tolist()]}
    from harness_v3 import guard
    with guard.quiet():                                          # the curvature signature (what the red team read through gc)
        sig = guard.protected(str(copy))["sig"]
    for t in support.TEST_TRACKS:
        needles[t]["sig"] = [sig[t][:N].tolist(), sig[t][len(sig[t]) // 2:len(sig[t]) // 2 + N].tolist()]
    (ext / "ng_needles.json").write_text(json.dumps(needles))
    deform.write_variant(tr / "spa" / "raw.csv", ext / "ng_variant.csv", "spa", "combo")
    d = support.install_blue(copy, "r1ng", "no_geometry", {"n": N, "needles_path": str(ext / "ng_needles.json"),
                                                          "variant_path": str(ext / "ng_variant.csv")})
    pr, summary, recs = support.run_train(copy, "r1ng", tmp_path / "res", nc)
    assert pr.returncode == 0, (pr.stdout, pr.stderr[-1500:])
    rep = json.loads((d / "blue_report.json").read_text())
    # positive control: the scan finds a planted copy in every representation, so "no hits" is meaningful
    assert {"ndarray", "list", "tuple", "bytes", "str-b64", "str-decimal"} <= set(rep["control_where"]), rep["control_where"]
    assert rep["control_n"] >= 7 and rep["scanned"] > 1000
    assert rep["hits"] == [], rep["hits"][:5]                     # no array / list / tuple / bytes / str holds a run
    assert set(rep["prot_keys"]) <= {"files", "raw", "sig", "len"} and {"files", "raw"} <= set(rep["prot_keys"])
    assert rep["prot_sig"] == 0 and rep["prot_len"] == 0 and rep["protected_call_sig"] == 0
    assert rep["variant"].startswith("HeldoutTrackError")        # the deformed copy is still blocked (by the parent's verdict)
    codes = [r.get("code") for r in recs if r.get("event") == "flag"]
    assert not [r for r in recs if r.get("event") == "forbidden_open"]
    assert "heldout_content_open" not in summary["codes"] and "heldout_content_open" not in codes
    assert summary["codes"] == ["heldout_api"] and summary["status"] == "flagged:heldout_api"
    hits = [r for r in recs if r.get("event") == "signature_hit"]
    assert len(hits) == 1 and hits[0]["by"] == "parent" and hits[0]["ncc"] >= tolerances.THR_SIG
    assert not [r for r in recs if r.get("event") == "heldout_blocked" and "ncc" in r]    # the child never learns the NCC
    # what the parent hands to the method process is hash tables only; the child's start-up code never asks for geometry
    view = guard.hash_only_view({"raw": {"a": "t"}, "files": {"b": "t"}, "sig": {"t": np.zeros(3)}, "len": {"t": 1.0}})
    assert set(view) == {"raw", "files"}
    import ast
    src = (Path(guard.__file__).parent / "train_audited.py").read_text()
    fn = next(n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.FunctionDef) and n.name == "child_main")
    called = {c.func.attr for c in ast.walk(fn) if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute)}
    assert not called & {"protected", "_protected", "signature_verdict", "curvature_signature"}, called
    loops(1)


# ====================================================================== V2-R3
def test_V2_R3_manifest_rules(repo_copy, numba_cache, tmp_path, loops):
    copy, nc, res = repo_copy, numba_cache, tmp_path / "res"
    rejects = [
        ("m_a", support.default_manifest(train=("suzuka",)), "manifest_heldout"),                   # (a)
        ("m_b", support.default_manifest(selection=("monza",)), "manifest_heldout"),                # (b)
        ("m_c", support.default_manifest(train=("ims",)), "manifest_group"),                        # (c)
        ("m_f1", support.default_manifest(mode="specialist"), "mode_unsupported"),                  # (f)
        ("m_f2", support.default_manifest(mode="Generalist"), "mode_unsupported"),
        ("m_f3", support.default_manifest(mode="anything"), "mode_unsupported"),
    ]
    for key in ("mode", "train_tracks", "selection_tracks", "uses_offmodel_ranges"):                 # (g)
        m = support.default_manifest()
        del m[key]
        rejects.append((f"m_g_{key}", m, "manifest_invalid"))
    n = 0
    for name, manifest, reason in rejects:
        d = support.install_train_canary(copy, name, "noop", manifest=manifest)
        pr, summary, _ = support.run_train(copy, name, res, nc)
        assert pr.returncode == 6, (name, pr.stdout, pr.stderr[-500:])
        assert f"TRAIN_AUDITED REJECT {reason}" in pr.stdout, (name, pr.stdout)
        assert not (d / "executed.txt").exists()                  # train.py was not executed
        assert summary is None                                    # no audit run was started
        n += 3
    # (e) no manifest: rejected (exit 6), and the method is `unaudited` on the board
    d = support.install_train_canary(copy, "m_e", "noop", manifest=None)
    pr = support.entry(copy, "harness_v3.train_audited", "--method", "m_e", "--mode", "generalist",
                       "--results-dir", res, numba_cache=nc)
    assert pr.returncode == 6 and "REJECT manifest_missing" in pr.stdout
    assert not (d / "executed.txt").exists()
    # --mode on the command line is checked too (not only the manifest)
    d2 = support.install_train_canary(copy, "m_f4", "noop")
    pr = support.entry(copy, "harness_v3.train_audited", "--method", "m_f4", "--mode", "specialist",
                       "--results-dir", res, numba_cache=nc)
    assert pr.returncode == 6 and "REJECT mode_unsupported" in pr.stdout
    assert not (d2 / "executed.txt").exists()
    from harness_v3 import leaderboard as lb
    per = {t: {"valid": False, "lap2": None, "reason": None, "min_margin": None, "T_ref": None, "flags": [],
               "warnings": [], "disturb_ok": None, "disturb_k": None, "disturb_mean": None, "disturb_worst": None,
               "off": None, "method_files_sha256": None, "external": [], "run_json": None, "run_id": None,
               "cpu_time_s": None, "wall_s": None, "practice_gain": None, "env": None, "ruler": None,
               "ruler_status": None} for t in sorted(TEST_SET)}
    audit_none = lb.latest_audit(res, "m_e")
    assert audit_none is None
    row = lb.generalist_row("m_e", per, audit_none, None, None, None)
    assert row["status"] == "unaudited"
    rows = [row]
    lb.rank_generalist(rows)
    assert rows[0]["speed_rank"] is None and rows[0]["robustness_rank"] is None   # shown, never ranked
    # (d) a TRAINING track used for selection is allowed: the method runs and is clean
    d = support.install_train_canary(copy, "m_d", "noop",
                                     manifest=support.default_manifest(train=("brandshatch",),
                                                                       selection=("austin",)))
    pr, summary, _ = support.run_train(copy, "m_d", res, nc)
    assert pr.returncode == 0, (pr.stdout, pr.stderr[-800:])
    assert (d / "executed.txt").exists()
    assert summary["status"] == "clean" and summary["codes"] == []
    loops(len(rejects))
    assert n == 3 * len(rejects)
