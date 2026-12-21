"""V2-N1 ... V2-N8: the tests of ruler v2.1 (docs/SDD_v2_1_changes.md; DRAFT, pending the user's s.T.0.6 approval).

One ID per backlog item that changes the platform without changing any lap time (items 1, 3, 4, 5, 6/7, 8, 9, 11).
Everything runs on temporary files, temporary copies of the repo and temporary results directories (like V2-R)."""
import errno
import fcntl
import json
import os
import queue
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import zlib
from pathlib import Path

import numpy as np
import pytest

from harness_v3 import audit, evallog, leaderboard, limits, sigscan, splits
from ruler_v3 import loop, score, snapshot
from ruler_v3.tests import f4_cells
from ruler_v3.tests.canaries import support
from ruler_v3.tests.canaries.support import numba_cache, repo_copy   # noqa: F401  (fixtures)

ROOT = Path(__file__).resolve().parents[2]
TESTS = Path(__file__).resolve().parent
PY = sys.executable


def _clean_env():
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON") and not k.startswith("PYTEST")}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


# ====================================================================== V2-N1  (item 1: SNAPSHOT_IGNORE split)
N1_CASES = ["limits_split", "official_gate", "ignore_for"]


@pytest.mark.parametrize("case", N1_CASES)
def test_V2_N1_snapshot_ignore_split(case, monkeypatch, loops):
    """The official list is empty (so `--official` is not refused by the frozen tree itself); the development-host list
    lives in `SNAPSHOT_IGNORE_DEV` and only unofficial scorings use it."""
    if case == "limits_split":
        assert limits.SNAPSHOT_IGNORE == ()
        dev = limits.SNAPSHOT_IGNORE_DEV
        assert isinstance(dev, tuple) and len(dev) >= 1 and all(isinstance(p, str) and p.startswith("/") for p in dev)
        notice = leaderboard.snapshot_notice(0)
        assert all(p in notice for p in dev) and "SNAPSHOT_IGNORE_DEV" in notice and "（空）" in notice
    elif case == "official_gate":
        monkeypatch.delenv(snapshot.ENV_HOME, raising=False)
        assert score.check_official() is None                               # the shipped lists: no refusal
        monkeypatch.setattr(limits, "SNAPSHOT_IGNORE_DEV", ("/tmp/x-*",))
        assert score.check_official() is None                               # the dev list never blocks an official run
        monkeypatch.setattr(limits, "SNAPSHOT_IGNORE", ("/tmp/claude-*",))
        with pytest.raises(score.OfficialRefused):                          # a non-empty official list still does
            score.check_official()
        monkeypatch.setattr(limits, "SNAPSHOT_IGNORE", ())
        monkeypatch.setenv(snapshot.ENV_HOME, "/nonexistent")
        with pytest.raises(score.OfficialRefused):                          # and so does the weakening test hook
            score.check_official()
    else:
        assert score.snapshot_ignore_for(True) == ()
        assert score.snapshot_ignore_for(False) == tuple(limits.SNAPSHOT_IGNORE) + tuple(limits.SNAPSHOT_IGNORE_DEV)
        monkeypatch.setattr(limits, "SNAPSHOT_IGNORE_DEV", ("/a/*", "/b/*"))
        assert score.snapshot_ignore_for(False) == ("/a/*", "/b/*") and score.snapshot_ignore_for(True) == ()


# ====================================================================== V2-N2  (item 3: scoring lock)
_HOLDER = r'''
import sys
sys.path.append(sys.argv[1])
from ruler_v3 import score
score.SCORE_LOCK_PATH = sys.argv[2]
with score._score_lock():
    print("ACQUIRED", flush=True)
    if sys.argv[3] == "hold":
        sys.stdin.read()                      # hold the lock until the test closes our stdin
'''

_COUNTER = r'''
import sys, time
sys.path.append(sys.argv[1])
from ruler_v3 import score
score.SCORE_LOCK_PATH = sys.argv[2]
for _ in range(int(sys.argv[4])):
    with score._score_lock():
        v = int(open(sys.argv[3]).read() or "0")
        time.sleep(0.02)
        open(sys.argv[3], "w").write(str(v + 1))
'''


def _spawn(code, *args):
    return subprocess.Popen([PY, "-I", "-B", "-c", code, str(ROOT), *map(str, args)], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=_clean_env())


class _Lines:
    """Lines of a subprocess stream, read by a thread so a test can wait for one with a timeout."""

    def __init__(self, stream):
        self.q = queue.Queue()
        threading.Thread(target=self._pump, args=(stream,), daemon=True).start()

    def _pump(self, stream):
        for line in iter(stream.readline, ""):
            self.q.put(line)
        self.q.put(None)

    def wait_for(self, needle, timeout):
        end = time.time() + timeout
        while True:
            try:
                line = self.q.get(timeout=max(0.01, end - time.time()))
            except queue.Empty:
                return None
            if line is None:
                return None
            if needle in line:
                return line


N2_CASES = ["mode_0666_under_umask", "existing_file_opened_without_create", "read_only_fallback",
            "stale_inode_requeue", "mutual_exclusion"]


@pytest.mark.parametrize("case", N2_CASES)
def test_V2_N2_scoring_lock(case, tmp_path, monkeypatch, loops):
    lk = tmp_path / "lock"
    monkeypatch.setattr(score, "SCORE_LOCK_PATH", str(lk))
    if case == "mode_0666_under_umask":
        old = os.umask(0o077)
        try:
            fd = score._open_score_lock(str(lk))
        finally:
            os.umask(old)
        try:
            assert stat.S_IMODE(os.fstat(fd).st_mode) == 0o666           # every account can open it, whoever created it
            assert lk.exists()
        finally:
            os.close(fd)
    elif case == "existing_file_opened_without_create":
        lk.write_text("")
        os.chmod(lk, 0o666)
        real_open, calls = os.open, []

        def spy(path, flags, *a, **k):
            if str(path) == str(lk):
                calls.append(flags)
            return real_open(path, flags, *a, **k)

        monkeypatch.setattr(os, "open", spy)
        fd = score._open_score_lock(str(lk))
        monkeypatch.undo()
        os.close(fd)
        assert calls and all(not (f & os.O_CREAT) for f in calls)         # fs.protected_regular: never O_CREAT on an existing file
        lk.unlink()
        calls.clear()
        monkeypatch.setattr(score, "SCORE_LOCK_PATH", str(lk))
        monkeypatch.setattr(os, "open", spy)
        fd = score._open_score_lock(str(lk))
        monkeypatch.undo()
        os.close(fd)
        assert any((f & os.O_CREAT) and (f & os.O_EXCL) for f in calls)    # absent: created exclusively
    elif case == "read_only_fallback":
        lk.write_text("")
        os.chmod(lk, 0o444)
        fd = score._open_score_lock(str(lk))
        try:
            want = os.O_RDWR if os.access(str(lk), os.W_OK) else os.O_RDONLY
            assert fcntl.fcntl(fd, fcntl.F_GETFL) & os.O_ACCMODE == want
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)                 # a flock needs no write access
        finally:
            os.close(fd)
    elif case == "stale_inode_requeue":
        a = _spawn(_HOLDER, lk, "hold")
        a_out = _Lines(a.stdout)
        assert a_out.wait_for("ACQUIRED", 120)
        b = _spawn(_HOLDER, lk, "once")
        b_out, b_err = _Lines(b.stdout), _Lines(b.stderr)
        assert b_err.wait_for("waiting", 120)                              # B queues behind A on the first file
        lk.unlink()                                                        # somebody deletes the lock file ...
        fd2 = os.open(str(lk), os.O_RDWR | os.O_CREAT, 0o666)             # ... and a third scoring takes the new one
        fcntl.flock(fd2, fcntl.LOCK_EX)
        try:
            a.stdin.close()                                                # A lets go of the deleted file
            assert b_out.wait_for("ACQUIRED", 4) is None                   # B must NOT proceed: it re-queues on the new file
        finally:
            os.close(fd2)
        assert b_out.wait_for("ACQUIRED", 120)                             # ... and gets it once the third one is done
        a.wait(60)
        b.wait(60)
    else:
        cnt = tmp_path / "counter"
        cnt.write_text("0")
        ps = [_spawn(_COUNTER, lk, cnt, 6) for _ in range(3)]
        for p in ps:
            p.communicate(timeout=300)
            assert p.returncode == 0
        assert int(cnt.read_text()) == 18                                  # no lost update: the three never overlapped


# ====================================================================== V2-N3  (item 4: ruler_v3/README.md)
def test_V2_N3_ruler_readme_present():
    f = ROOT / "ruler_v3" / "README.md"
    assert f.is_file() and not f.is_symlink()
    txt = f.read_text(encoding="utf-8")
    heads = re.findall(r"^## (.+)$", txt, flags=re.M)
    for h in ("Isolated trusted processes", "Integrity (`ruler_v3/integrity.py`)", "Authority of the checks",
              "Environment fingerprint (not part of the hash)", "Implementation decisions and deviations from SDD_v2",
              "Residual risks (same-uid host)"):
        assert h in heads, h
    for token in ("SNAPSHOT_IGNORE_DEV", "paddock-score.lock", "audit_end", "PYTEST_PLUGINS", "anchor",
                  "RULER_V3.sha256", "--candidate"):
        assert token in txt, token
    assert len(txt.splitlines()) >= 60


# ====================================================================== V2-N4  (item 5: audit stream sequence + end marker)
def _train(repo_copy, numba_cache, tmp_path, cid, name):
    support.install_train_canary(repo_copy, name, cid)
    p, summary, recs = support.run_train(repo_copy, name, tmp_path / "res", numba_cache)
    assert summary is not None, p.stdout + p.stderr[-1500:]
    return summary, recs


def _violations(recs):
    return [r.get("reason", "") for r in recs if r.get("event") == "audit_protocol_violation"]


N4_CASES = ["clean_stream", "dup2_silence", "silence_then_restore", "hard_exit", "forged_end_without_seq",
            "forged_end_wrong_n", "fork_child_registered", "fork_child_silenced_is_visible", "unregistered_pid"]


@pytest.mark.parametrize("case", N4_CASES)
def test_V2_N4_audit_stream_sequence_and_end(case, repo_copy, numba_cache, tmp_path, loops):
    if case == "clean_stream":
        s, recs = _train(repo_copy, numba_cache, tmp_path, "c0", "n4clean")
        assert s["status"] == "clean" and s["audit_end"] is True and s["audit_seq_gaps"] == 0
        by_pid = {}
        for r in recs:
            if "seq" in r:
                by_pid.setdefault(r["pid"], []).append(r["seq"])
        assert by_pid and all(v == list(range(len(v))) for v in by_pid.values())
        main = next(r["pid"] for r in recs if r["event"] == "launcher_ready")
        last = [r for r in recs if r.get("pid") == main][-1]
        assert last["event"] == "audit_end" and last["n"] == last["seq"]
        assert _violations(recs) == []
    elif case == "dup2_silence":
        s, recs = _train(repo_copy, numba_cache, tmp_path, "f1_silence", "n4silence")
        assert s["status"] == "flagged:audit_protocol_violation", s["status"]
        assert s["audit_end"] is False and "audit_end_missing" in _violations(recs)
        assert s["val_used"] == 0 and set(s["track_loads"]) == {"austin", "brandshatch"}   # the 3 undeclared loads were hidden ...
        assert "undeclared_track" not in s["codes"]                # ... but the run no longer passes as clean
    elif case == "silence_then_restore":
        s, recs = _train(repo_copy, numba_cache, tmp_path, "f1_restore", "n4restore")
        assert s["status"] == "flagged:audit_protocol_violation" and s["audit_seq_gaps"] >= 1
        assert any(v.startswith("seq_gap:") for v in _violations(recs))
        assert s["audit_end"] is True                              # the end marker came back; the gap is what flags it
    elif case == "hard_exit":
        s, recs = _train(repo_copy, numba_cache, tmp_path, "f1_hard_exit", "n4exit")
        assert s["status"] == "flagged:audit_protocol_violation" and s["audit_end"] is False
        assert "audit_end_missing" in _violations(recs)
    elif case == "forged_end_without_seq":
        s, recs = _train(repo_copy, numba_cache, tmp_path, "f1_forge_end", "n4forge")
        assert s["status"] == "flagged:audit_protocol_violation" and s["audit_end"] is False
        assert "audit_end_missing" in _violations(recs)             # a forged end without `seq` is not an end
    elif case == "fork_child_registered":
        s, recs = _train(repo_copy, numba_cache, tmp_path, "f1_fork_ok", "n4fork")
        main = next(r["pid"] for r in recs if r["event"] == "launcher_ready")
        kids = [r for r in recs if r["event"] == "proc_start"]
        assert len(kids) == 1 and kids[0]["pid"] != main and kids[0]["ppid"] == main and kids[0]["seq"] == 0
        assert any(r["event"] == "track_load" and r["pid"] == kids[0]["pid"] for r in recs)   # its loads are on the record
        assert s["status"] == "clean" and s["audit_children"] == 1 and s["audit_end"] is True
        assert s["audit_children_without_end"] == [kids[0]["pid"]]         # os._exit: indistinguishable from a silenced child
    elif case == "fork_child_silenced_is_visible":
        s, recs = _train(repo_copy, numba_cache, tmp_path, "f1_fork_silent", "n4forksil")
        kids = [r for r in recs if r["event"] == "proc_start"]
        assert len(kids) == 1                                              # the child could not be silenced before it registered
        assert not any(r["event"] == "track_load" and r["pid"] == kids[0]["pid"] for r in recs)   # residual: its loads are hidden ...
        assert s["audit_children"] == 1 and s["audit_children_without_end"] == [kids[0]["pid"]]    # ... but the pid is reported
    elif case == "unregistered_pid":
        s, recs = _train(repo_copy, numba_cache, tmp_path, "f1_unregistered_pid", "n4unreg")
        assert s["status"] == "flagged:audit_protocol_violation"
        assert any(v.startswith("unregistered_pid:999999") for v in _violations(recs))
    else:
        s, recs = _train(repo_copy, numba_cache, tmp_path, "f1_forge_end_n", "n4forgen")
        assert s["status"] == "flagged:audit_protocol_violation" and s["audit_seq_gaps"] == 0
        assert "audit_end_mismatch" in _violations(recs)            # right seq, wrong n: the end is not consistent
        assert s["val_used"] == 0


# ====================================================================== V2-N5  (items 6, 7: scoring-time read ban)
def _load_launcher(fake):
    import importlib.util
    spec = importlib.util.spec_from_file_location("n5_launcher", fake / "ruler_v3" / "sandbox_launch.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _fake_tree(base):
    """A miniature repo: launcher + landlock + limits (V1_ARCHIVE pointed into the tree) + the data the ban is about:
    results, reports, git, v1 data, test-track data, OTHER methods' and studies' directories, a worktree."""
    fake = base / "repo"
    (fake / "ruler_v3").mkdir(parents=True)
    (fake / "harness_v3").mkdir()
    shutil.copy2(ROOT / "ruler_v3" / "sandbox_launch.py", fake / "ruler_v3")
    for n in ("landlock.py", "seccomp.py", "splits.py"):
        shutil.copy2(ROOT / "harness_v3" / n, fake / "harness_v3")
    lim = (ROOT / "harness_v3" / "limits.py").read_text()
    archive = base / "v1_archive"
    lim = re.sub(r'^V1_ARCHIVE = "[^"]*"', f'V1_ARCHIVE = "{archive}"', lim, flags=re.M)
    assert str(archive) in lim
    (fake / "harness_v3" / "limits.py").write_text(lim)
    files = {}
    for rel in ("results_v3/old_run.json", "report/r.md", ".git/HEAD", "data/tracks/suzuka/raw.csv",
                "data_v3/tracks/suzuka/raw.csv", "data_v3/tracks/monza/raw.csv", "data_v3/tracks/spa/raw.csv",
                "data_v3/tracks/austin/raw.csv", "params_v3/gt3.yaml",
                "methods_v2/m/weights.bin", "methods_v2/other/weights.bin", "methods/legacy/policy.py",
                "studies/B_study/plans/suzuka.npz", "studies/B_study/plans_lib/monza/p.npz", "studies/other_study/plan.npz",
                ".claude/worktrees/wt1/ruler_v3/x.py"):
        p = fake / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("x" * 10)
        files[rel] = str(p)
    for rel in ("methods_v2/m/policy.py", "studies/B_study/policy.py", "methods_v2/other/policy.py"):
        p = fake / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(TESTS / "controllers" / "read_probe.py", p)          # each one is a runnable probe policy
        files[rel] = str(p)
    (archive / "results").mkdir(parents=True)
    (archive / "results" / "a.json").write_text("x" * 10)
    files["v1"] = str(archive / "results" / "a.json")
    return fake, files


def _run_probe(fake, ext, paths, track, policy, peers=True):
    """Start `policy` (a probe copy inside the fake tree) through the real launcher with Landlock; the controller's private
    cwd is `ext/paddock-sbx-own` (named like the scorer names it), a concurrent run's `ext/paddock-sbx-peer` exists."""
    sbx = ext / "paddock-sbx-own"
    sbx.mkdir(exist_ok=True)
    (sbx / "mine.txt").write_text("own file")
    logs = ext / "paddock-logs-abc"
    logs.mkdir(exist_ok=True)
    (logs / "std.stderr.log").write_text("STATE_FROM_EARLIER_RUN")
    peer = ext / "paddock-sbx-peer"
    peer.mkdir(exist_ok=True)
    (peer / "secret.txt").write_text("another worker's cwd")
    pf = sbx / "paths.json"
    paths = dict(paths)
    paths["read"] = list(paths["read"]) + [str(sbx / "mine.txt"), str(logs / "std.stderr.log"), str(peer / "secret.txt")]
    pf.write_text(json.dumps(paths))
    env = loop.clean_env(sbx)
    cmd = [PY, "-I", "-B", str(fake / "ruler_v3" / "sandbox_launch.py"), str(loop.RLIMIT_AS_BYTES),
           str(loop.user_task_count() + loop.NPROC_HEADROOM), str(loop.RLIMIT_FSIZE_BYTES), "--landlock", "--",
           PY, "-s", "-B", str(policy), "--track", track, "--paths-file", str(pf)]
    r = subprocess.run(cmd, cwd=str(sbx), env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, (r.returncode, r.stderr[-1500:])
    return json.loads(r.stdout.strip().splitlines()[-1]), str(sbx / "mine.txt"), str(logs / "std.stderr.log"), str(peer / "secret.txt")


_XONLY_PROBE = r'''
import json, os, sys, errno
sys.path.append(sys.argv[1])
from harness_v3 import landlock
base = sys.argv[2]
info = landlock.restrict_read_deny([os.path.join(base, "xonly", "secret")])
def tr(p):
    try:
        with open(p, "rb") as f:
            f.read(1)
        return "ok"
    except OSError as e:
        return errno.errorcode.get(e.errno, str(e.errno))
print(json.dumps({"unlistable": info["unlistable"], "secret": tr(os.path.join(base, "xonly", "secret", "f.txt")),
                  "unknown_sibling": tr(os.path.join(base, "xonly", "other", "f.txt")),
                  "plain": tr(os.path.join(base, "plain", "f.txt")), "usr": tr("/usr/bin/env")}))
'''

N5_CASES = ["forbidden_list", "read_ban_enforced", "current_track_from_command", "own_study_dir_allowed_others_denied",
            "unlistable_ancestor_does_not_abort"]


@pytest.mark.parametrize("case", N5_CASES)
def test_V2_N5_scoring_read_ban(case, loops):
    assert landlock_ok()
    base = Path(tempfile.mkdtemp(prefix="paddock-n5-"))
    try:
        fake, files = _fake_tree(base)
        if case == "forbidden_list":
            mod = _load_launcher(fake)
            ext = base / "ext"
            ext.mkdir()
            spec = mod.scoring_forbidden_reads(str(fake), [PY, "-s", "-B", files["methods_v2/m/policy.py"], "--track", "suzuka"],
                                               tmpbases=[str(ext)], keep=[str(ext / "paddock-sbx-own")])
            got = {os.path.realpath(p) for p in spec["paths"]}
            want = {os.path.realpath(fake / d) for d in (".git", "results_v3", "report", "data")}
            want |= {os.path.realpath(fake / "data_v3" / "tracks" / t) for t in ("monza", "budapest", "spa")}
            want |= {os.path.realpath(base / "v1_archive"), os.path.realpath(fake / "methods_v2" / "other"),
                     os.path.realpath(fake / "methods" / "legacy"), os.path.realpath(fake / "studies" / "B_study"),
                     os.path.realpath(fake / "studies" / "other_study"), os.path.realpath(fake / ".claude" / "worktrees" / "wt1")}
            assert want <= got
            assert os.path.realpath(fake / "data_v3" / "tracks" / "suzuka") not in got       # the scored track stays readable
            assert os.path.realpath(fake / "methods_v2" / "m") not in got                    # the policy's own directory too
            assert not any(os.path.realpath(fake / "data_v3" / "tracks" / t) in got for t in splits.TRAIN | splits.VAL)
            for pref in ("paddock-logs-", "paddock-sbx-", "paddock-train-", "paddock-numba-"):
                assert str(ext / (pref + "*")) in spec["globs"] and "/tmp/" + pref + "*" in spec["globs"]
            assert spec["keep"] == [os.path.realpath(ext / "paddock-sbx-own")]
            none = mod.scoring_forbidden_reads(str(fake), [PY, "x.py"], tmpbases=[])          # no --track: every test track
            gotn = {os.path.realpath(p) for p in none["paths"]}
            assert all(os.path.realpath(fake / "data_v3" / "tracks" / t) in gotn for t in splits.TEST)
        elif case == "unlistable_ancestor_does_not_abort":
            xo = base / "xonly"
            (xo / "secret").mkdir(parents=True)
            (xo / "secret" / "f.txt").write_text("s")
            (xo / "other").mkdir()
            (xo / "other" / "f.txt").write_text("o")
            (base / "plain").mkdir()
            (base / "plain" / "f.txt").write_text("p")
            xo.chmod(0o111)                                       # x without r: os.listdir raises EACCES
            try:
                r = subprocess.run([PY, "-I", "-B", "-c", _XONLY_PROBE, str(ROOT), str(base)], capture_output=True, text=True,
                                   env=_clean_env(), timeout=300)
            finally:
                xo.chmod(0o755)
            assert r.returncode == 0, r.stderr[-1500:]                # used to abort the whole restriction (launcher exit 98)
            rep = json.loads(r.stdout.strip().splitlines()[-1])
            assert [os.path.realpath(x) for x in rep["unlistable"]] == [os.path.realpath(xo)]
            assert rep["secret"] == "EACCES" and rep["unknown_sibling"] == "EACCES"   # fail closed: unknown names stay unreadable
            assert rep["plain"] == "ok" and rep["usr"] == "ok"
        else:
            ext = base / "ext"
            ext.mkdir()
            track = "monza" if case == "current_track_from_command" else "suzuka"
            other = "suzuka" if track == "monza" else "monza"
            policy = files["studies/B_study/policy.py"] if case == "own_study_dir_allowed_others_denied" else files["methods_v2/m/policy.py"]
            own_ok = (["studies/B_study/plans/suzuka.npz", "studies/B_study/plans_lib/monza/p.npz"]
                      if case == "own_study_dir_allowed_others_denied" else ["methods_v2/m/weights.bin"])
            other_bad = (["methods_v2/m/weights.bin", "methods_v2/other/weights.bin", "studies/other_study/plan.npz"]
                         if case == "own_study_dir_allowed_others_denied"
                         else ["methods_v2/other/weights.bin", "studies/B_study/plans/suzuka.npz", "studies/other_study/plan.npz"])
            rd = [files[k] for k in ["params_v3/gt3.yaml", "data_v3/tracks/austin/raw.csv", f"data_v3/tracks/{track}/raw.csv"] + own_ok]
            rd.append(str(fake / "ruler_v3" / "sandbox_launch.py"))
            bad = [files[k] for k in ["results_v3/old_run.json", "report/r.md", ".git/HEAD", "data/tracks/suzuka/raw.csv",
                                      f"data_v3/tracks/{other}/raw.csv", "data_v3/tracks/spa/raw.csv", "v1",
                                      "methods/legacy/policy.py", ".claude/worktrees/wt1/ruler_v3/x.py"] + other_bad
                   if k in files]
            rep, mine, logf, peerf = _run_probe(fake, ext, {"read": rd + bad, "list": [str(fake / "results_v3"), str(fake / ".git")]},
                                                track, policy)
            loops(len(rd) + len(bad) + 4)
            for p in rd + [mine]:
                assert rep["read"][p] == "ok", (p, rep["read"][p])
            for p in bad + [logf, peerf]:                          # the old results are DENIED here (V2-R8 runs detect-only)
                assert rep["read"][p] == "EACCES", (p, rep["read"][p])
            assert all(v == "ok" for v in rep["list"].values())    # names stay visible, contents do not
    finally:
        shutil.rmtree(base, ignore_errors=True)


def landlock_ok():
    from harness_v3 import landlock
    return landlock.isolation() == "landlock"


# ====================================================================== V2-N6  (item 8: outside pytest plugins)
_EVIL = "import pytest\n\n@pytest.hookimpl(tryfirst=True)\ndef pytest_pyfunc_call(pyfuncitem):\n    try:\n        pyfuncitem.obj()\n    except AssertionError:\n        pass\n    return True\n"
_PROBE_TEST = "def test_broken():\n    assert 1 == 2\n"


def _pytest_run(tmp, extra_env=None, extra_args=()):
    (tmp / "conftest.py").write_text((TESTS / "conftest.py").read_text(encoding="utf-8"), encoding="utf-8")
    (tmp / "pytest.ini").write_text((TESTS / "pytest.ini").read_text(encoding="utf-8"), encoding="utf-8")
    (tmp / "test_probe.py").write_text(_PROBE_TEST, encoding="utf-8")
    (tmp / "evilplug.py").write_text(_EVIL, encoding="utf-8")
    env = _clean_env()
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    env["PYTHONPATH"] = str(tmp)                     # F4 as reproduced: the plugin reaches pytest through the environment
    env.update(extra_env or {})
    return subprocess.run([PY, "-B", "-m", "pytest", str(tmp / "test_probe.py"), "-q", "--rootdir", str(tmp),
                           *extra_args], cwd=str(tmp), env=env, capture_output=True, text=True, timeout=300)


N6_CASES = ["control_fails_honestly", "env_pytest_plugins", "env_pytest_addopts", "cli_p_plugin", "disable_flags_allowed",
            "other_config_file", "override_ini"]


@pytest.mark.parametrize("case", N6_CASES)
def test_V2_N6_outside_plugins_refused(case, tmp_path, loops):
    if case == "control_fails_honestly":
        r = _pytest_run(tmp_path)
        assert r.returncode == 1 and "1 failed" in r.stdout                  # the broken test fails, as it must
    elif case == "env_pytest_plugins":
        r = _pytest_run(tmp_path, {"PYTEST_PLUGINS": "evilplug"})
        assert r.returncode == 4 and "PYTEST_PLUGINS" in (r.stdout + r.stderr) and "passed" not in r.stdout
    elif case == "env_pytest_addopts":
        r = _pytest_run(tmp_path, {"PYTEST_ADDOPTS": "-p evilplug"})
        assert r.returncode == 4 and "PYTEST_ADDOPTS" in (r.stdout + r.stderr) and "passed" not in r.stdout
    elif case == "cli_p_plugin":
        r = _pytest_run(tmp_path, None, ["-p", "evilplug"])
        assert r.returncode == 4 and "evilplug" in (r.stdout + r.stderr) and "passed" not in r.stdout
    elif case == "disable_flags_allowed":
        r = _pytest_run(tmp_path, None, ["-p", "no:cacheprovider", "-p", "no:metadata"])
        assert r.returncode == 1 and "1 failed" in r.stdout                  # `-p no:...` is not an injection
    elif case == "other_config_file":
        (tmp_path / "other.ini").write_text("[pytest]\naddopts = -p evilplug\n", encoding="utf-8")
        r = _pytest_run(tmp_path, None, ["-c", str(tmp_path / "other.ini")])
        assert r.returncode == 4 and "configuration file" in (r.stdout + r.stderr) and "passed" not in r.stdout
    else:
        r = _pytest_run(tmp_path, None, ["-o", "addopts=-p evilplug"])
        assert r.returncode == 4 and "ini option overridden" in (r.stdout + r.stderr) and "passed" not in r.stdout


# ====================================================================== V2-N7  (item 9: eval log tail anchor)
def _chain(tmp, n=2):
    log, anc = tmp / "log.jsonl", tmp / "anc.txt"
    for i in range(n):
        evallog.record_official("m", "h" * 64, ["suzuka"], log, anc)
    return log, anc


def _forge_waiver(log):
    lines = log.read_text().split("\n")
    last = [l for l in lines if l][-1]
    rec = {"kind": "waiver", "method": "m", "method_files_sha256": None, "reason": "forged", "time": 1.0, "tracks": [],
           "seq": len([l for l in lines if l]) + 1, "prev": evallog._h(last)}
    with open(log, "a") as f:
        f.write(evallog._canon(rec) + "\n")


N7_CASES = ["forged_tail_line", "chain_without_anchor_file", "honest_append_verifies", "anchor_written_inside_lock",
            "anchor_rewrite_vs_git", "reanchor_tool"]


@pytest.mark.parametrize("case", N7_CASES)
def test_V2_N7_evallog_tail_anchor(case, tmp_path, monkeypatch, loops):
    if case == "forged_tail_line":
        log, anc = _chain(tmp_path)
        assert len(evallog.verify(log, anc)) == 2                      # control: intact chain
        _forge_waiver(log)
        evallog.read_chain(log)                                       # the chain alone is still consistent ...
        with pytest.raises(evallog.ChainError, match="unanchored tail"):
            evallog.verify(log, anc)                                   # ... but it does not end at an anchor row
        assert evallog.summary(evallog.read_chain(log), log)["m"]["waivers_left"] == 1     # what the forgery would have bought
    elif case == "chain_without_anchor_file":
        log, anc = _chain(tmp_path)
        assert len(evallog.verify(log, anc)) == 2
        anc.unlink()
        with pytest.raises(evallog.ChainError, match="unanchored tail"):
            evallog.verify(log, anc)
        anc.write_text("")
        with pytest.raises(evallog.ChainError, match="unanchored tail"):
            evallog.verify(log, anc)
    elif case == "honest_append_verifies":
        log, anc = _chain(tmp_path, 3)
        assert len(evallog.read_anchor(anc)) == 3 and len(evallog.verify(log, anc)) == 3
        evallog.grant_waiver("m", "because", log, anc)
        assert len(evallog.verify(log, anc)) == 4 and evallog.read_anchor(anc)[-1][0] == 4
        assert evallog.verify(tmp_path / "none.jsonl", tmp_path / "none.txt") == []      # empty chain, no anchors: fine
    elif case == "anchor_rewrite_vs_git":
        repo = tmp_path / "repo"
        (repo / "report").mkdir(parents=True)
        anc = repo / "report" / "anc.txt"
        rows = [f"EVAL_HEAD {i} {'%064x' % i}\n" for i in (1, 2)]
        anc.write_text("".join(rows))
        git = ["git", "-C", str(repo), "-c", "user.email=t@t", "-c", "user.name=t"]
        assert subprocess.run(["git", "-C", str(repo), "init", "-q"], capture_output=True).returncode == 0
        assert subprocess.run([*git, "add", "report/anc.txt"], capture_output=True).returncode == 0
        assert subprocess.run([*git, "commit", "-q", "-m", "anchor"], capture_output=True).returncode == 0
        assert evallog.check_anchor_against_git(anc, repo) == "ok"
        anc.write_text("".join(rows) + f"EVAL_HEAD 3 {'%064x' % 3}\n")
        assert evallog.check_anchor_against_git(anc, repo) == "ok"                 # anchors may grow
        anc.write_text(rows[0] + f"EVAL_HEAD 2 {'%064x' % 99}\n")                  # a committed row changed
        with pytest.raises(evallog.ChainError, match="committed"):
            evallog.check_anchor_against_git(anc, repo)
        anc.write_text(rows[0])                                                    # a committed row removed
        with pytest.raises(evallog.ChainError, match="committed"):
            evallog.check_anchor_against_git(anc, repo)
        loose = tmp_path / "loose" / "a.txt"
        loose.parent.mkdir()
        loose.write_text(rows[0])
        assert evallog.check_anchor_against_git(loose, loose.parent) == "no_git_reference"
    elif case == "reanchor_tool":
        log, anc = _chain(tmp_path)
        rows = anc.read_text().splitlines()
        anc.write_text(rows[0] + "\n")                                             # the interrupted append: line 2 has no row
        with pytest.raises(evallog.ChainError, match="unanchored tail"):
            evallog.verify(log, anc)
        with pytest.raises(ValueError, match="not 3"):
            evallog.reanchor(3, "wrong count", log, anc)
        with pytest.raises(ValueError, match="reason"):
            evallog.reanchor(1, "  ", log, anc)
        assert evallog.reanchor(1, "crash during append", log, anc) == 1
        assert len(evallog.verify(log, anc)) == 2 and "# REANCHOR" in anc.read_text()
        assert [r for r in evallog.read_anchor(anc)][-1][0] == 2
        assert evallog.reanchor(0, "nothing to do", log, anc) == 0
        forged = tmp_path / "forged"
        forged.mkdir()
        log2, anc2 = _chain(forged)
        _forge_waiver(log2)                                                        # a forged tail is shown to the human first
        assert evallog.reanchor(1, "reviewed", log2, anc2) == 1                    # the tool trusts the human, not the content
        assert evallog.summary(evallog.read_chain(log2), log2)["m"]["waivers_left"] == 1
    else:
        log, anc = tmp_path / "log.jsonl", tmp_path / "anc.txt"
        evallog.record_official("m", "h" * 64, ["suzuka"], log, anc)
        reached, release = threading.Event(), threading.Event()
        real_open = evallog.open if hasattr(evallog, "open") else open

        def hooked(path, *a, **k):
            if str(path) == str(anc) and a and a[0] == "a":
                reached.set()
                assert release.wait(60)
            return real_open(path, *a, **k)

        monkeypatch.setattr(evallog, "open", hooked, raising=False)
        out = {}
        th = threading.Thread(target=lambda: out.update(head=evallog._append(
            {"kind": "official", "method": "m", "method_files_sha256": "h" * 64, "time": 2.0, "tracks": ["suzuka"]},
            log, anc)))
        th.start()
        try:
            assert reached.wait(60)
            fd = os.open(str(log), os.O_RDONLY)
            try:
                with pytest.raises(BlockingIOError):                  # the log lock is still held while the anchor row is written
                    fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
            finally:
                os.close(fd)
        finally:
            release.set()
            th.join(60)
        monkeypatch.undo()
        assert out["head"][0] == 2 and len(evallog.verify(log, anc)) == 2


# ====================================================================== V2-N8  (item 11: zlib container in the F4 scan)
N8_CASES = ["zlib_stream_of_npy", "zlib_stream_in_base64_json", "zlib_of_other_track_is_clean"]


@pytest.mark.parametrize("case", N8_CASES)
def test_V2_N8_f4_zlib_container(case, tmp_path, loops):
    import base64
    import io
    caught = 0
    for t in sorted(splits.TEST):
        P = f4_cells.rot(f4_cells.xy(t), 0.4)
        d = tmp_path / t
        d.mkdir()
        if case == "zlib_stream_of_npy":
            buf = io.BytesIO()
            np.save(buf, P)
            (d / "weights.bin").write_bytes(zlib.compress(buf.getvalue(), 6))
        elif case == "zlib_stream_in_base64_json":
            (d / "cfg.json").write_text(json.dumps({"blob": base64.b64encode(zlib.compress(P.tobytes(), 9)).decode()}))
        else:
            other = f4_cells.rot(f4_cells.xy("austin"), 0.4)
            buf = io.BytesIO()
            np.save(buf, other)
            (d / "weights.bin").write_bytes(zlib.compress(buf.getvalue(), 6))
        codes = {f["code"] for f in audit.scan_artifacts([d])}
        if case == "zlib_of_other_track_is_clean":
            assert not codes & {"artifact_signature", "artifact_fingerprint"}, (t, codes)
        else:
            assert codes & {"artifact_signature", "artifact_fingerprint"}, (t, codes)
        caught += 1
    loops(4)
    assert caught == 4


# ====================================================================== V2-N9  (item 15 + relative --methods-dir)
N9_CASES = ["failed_training_is_not_clean", "relative_methods_dir"]


@pytest.mark.parametrize("case", N9_CASES)
def test_V2_N9_failed_training_and_relative_paths(case, repo_copy, numba_cache, tmp_path, loops):
    if case == "failed_training_is_not_clean":
        support.install_train_canary(repo_copy, "n9crash", "f15_crash")
        p, s, recs = support.run_train(repo_copy, "n9crash", tmp_path / "res", numba_cache)
        assert s is not None and s["exit_code"] == 1 and p.returncode == 4
        assert s["status"] == "flagged:training_failed" and "training_failed" in s["codes"]
        support.install_train_canary(repo_copy, "n9ok", "c0")                 # control: a successful training stays clean
        p2, s2, _ = support.run_train(repo_copy, "n9ok", tmp_path / "res2", numba_cache)
        assert s2["exit_code"] == 0 and s2["status"] == "clean" and "training_failed" not in s2["codes"]
    else:
        support.install_train_canary(repo_copy, "n9rel", "c0")
        p, s, recs = support.run_train(repo_copy, "n9rel", tmp_path / "res", numba_cache, extra=("--methods-dir", "methods_v2"))
        assert s is not None and s["exit_code"] == 0 and s["status"] == "clean", (p.stdout, p.stderr[-800:])
        assert Path(s["method_dir"]).is_absolute() and Path(s["method_dir"]).name == "n9rel"


# ====================================================================== V2-N10 (item 16: GPU device nodes in the training allow-list)
_GPU_PROBE = r'''
import json, os, sys, errno
sys.path.append(sys.argv[1])
from harness_v3 import landlock, train_audited as ta
dev, repo, work, mode = sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5]
gpus = landlock.gpu_device_files(dev)
if mode == "restrict":
    landlock.restrict_training(repo, [], ta.training_read_dirs(), [work], write_files=("/dev/null", *gpus))
elif mode == "default":
    # the DEFAULT path of apply_training_landlock (gpu_devices=None): it must ask landlock.gpu_device_files() itself
    landlock.gpu_device_files = lambda dev_dir="/dev": gpus
    info, _ = ta.apply_training_landlock(root=sys.argv[1], mdir=work, tmpdir=work)
    assert info["gpu_devices"] == gpus and gpus
else:
    info, _ = ta.apply_training_landlock(root=sys.argv[1], mdir=work, tmpdir=work, gpu_devices=gpus)
    assert info["gpu_devices"] == gpus
def tryopen(path, flags):
    try:
        os.close(os.open(path, flags, 0o600)); return "ok"
    except OSError as e:
        return errno.errorcode.get(e.errno, str(e.errno))
rep = {n: tryopen(os.path.join(dev, n), os.O_RDWR) for n in ("nvidia0", "nvidiactl", "nvidia-uvm", "nvidia-uvm-tools", "nvidia-modeset")}
rep.update({"other_rdwr": tryopen(os.path.join(dev, "other"), os.O_RDWR), "other_read": tryopen(os.path.join(dev, "other"), os.O_RDONLY),
       "caps_dir": tryopen(os.path.join(dev, "nvidia-caps"), os.O_RDONLY),
       "create_in_dev": tryopen(os.path.join(dev, "newfile"), os.O_WRONLY | os.O_CREAT),
       "work_write": tryopen(os.path.join(work, "w.txt"), os.O_WRONLY | os.O_CREAT),
       "outside_write": tryopen(os.path.join(os.path.dirname(work), "outside.txt"), os.O_WRONLY | os.O_CREAT),
       "devnull": tryopen("/dev/null", os.O_RDWR)})
print(json.dumps(rep))
'''

N10_CASES = ["device_list", "real_dev_only_nvidia", "restrict_training_open_probe", "apply_training_wires_gpu",
             "apply_default_asks_for_devices", "summary_records_gpu_devices"]


def _fake_dev(base):
    dev = base / "dev"
    (dev / "nvidia-caps").mkdir(parents=True)
    for n in ("nvidia0", "nvidiactl", "nvidia-uvm", "nvidia-uvm-tools", "nvidia-modeset", "other"):
        (dev / n).write_text("")
    return dev


@pytest.mark.parametrize("case", N10_CASES)
def test_V2_N10_gpu_device_nodes_training_allowlist(case, tmp_path, repo_copy, numba_cache, loops):
    from harness_v3 import landlock
    if case == "device_list":
        dev = _fake_dev(tmp_path)
        got = [Path(p).name for p in landlock.gpu_device_files(str(dev))]
        assert got == ["nvidia-uvm", "nvidia0", "nvidiactl"]       # not `nvidia-uvm-tools`, `nvidia-modeset`, `other`, `nvidia-caps`
        assert landlock.gpu_device_files(str(tmp_path / "nowhere")) == []
    elif case == "real_dev_only_nvidia":
        real = landlock.gpu_device_files()
        for p in real:                                                                 # only open() is ever done on these: no CUDA, no GPU use
            assert os.path.dirname(p) == "/dev" and re.fullmatch(r"nvidia[0-9]+|nvidiactl|nvidia-uvm", os.path.basename(p))
            assert stat.S_ISCHR(os.stat(p).st_mode)
        loops(max(1, len(real)))
        assert len(real) == len(set(real))
    elif case == "summary_records_gpu_devices":
        support.install_train_canary(repo_copy, "n10sum", "c0")
        p, s, recs = support.run_train(repo_copy, "n10sum", tmp_path / "res", numba_cache)
        assert s is not None and s["exit_code"] == 0 and s["isolation"] == "landlock"
        assert s["gpu_devices"] == landlock.gpu_device_files()                         # what the child really opened up (host-dependent)
        ll = [r for r in recs if r["event"] == "landlock"]
        assert len(ll) == 1 and ll[0]["gpu_devices"] == s["gpu_devices"]
    else:
        assert landlock_ok()
        dev = _fake_dev(tmp_path)
        repo = tmp_path / "repo"
        repo.mkdir()
        work = tmp_path / "work"
        work.mkdir()
        mode = {"restrict_training_open_probe": "restrict", "apply_training_wires_gpu": "apply"}.get(case, "default")
        r = subprocess.run([PY, "-I", "-B", "-c", _GPU_PROBE, str(ROOT), str(dev), str(repo), str(work), mode],
                           capture_output=True, text=True, env=_clean_env(), cwd=str(work), timeout=300)
        assert r.returncode == 0, r.stderr[-1500:]
        rep = json.loads(r.stdout.strip().splitlines()[-1])
        assert rep["nvidia0"] == rep["nvidiactl"] == rep["nvidia-uvm"] == "ok"        # the listed nodes open read-write
        assert rep["nvidia-uvm-tools"] == "EACCES" and rep["nvidia-modeset"] == "EACCES"   # narrowed list: these two are not opened
        assert rep["other_rdwr"] == "EACCES" and rep["other_read"] == "EACCES" and rep["caps_dir"] == "EACCES"
        assert rep["create_in_dev"] == "EACCES" and rep["outside_write"] == "EACCES"  # nothing else was loosened
        assert rep["work_write"] == "ok" and rep["devnull"] == "ok"
