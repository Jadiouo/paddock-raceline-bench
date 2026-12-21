"""V2-S1 (determinism), V2-S4 (controller isolation), V2-S5 (compute time), V2-S6 (independent simulators),
V2-S7 (invalid standard scorings are recorded), V2-S9 (results directory / v1 archive untouched) -- SDD_v2 T.6.

Hermeticity.  The working tree is shared with other writers while P1 is under construction, so every scoring here
is checked against a session-wide TEMPORARY COPY of the frozen scope (`integrity_root=scope`, controllers and the
reference policy are the copy's files) and writes only below pytest tmp dirs; the real `results_v3/` and the v1
archive are never written (V2-S9 verifies that).  Scenarios that plant files (V2-S4 write attempts) use their own
copy.
"""
import fnmatch
import hashlib
import json
import os
import pwd
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pytest

from harness_v3 import landlock, leaderboard, limits
from ruler_v3 import ROOT, disturb as dst, integrity, loop, params as prm, score, sim as simmod, snapshot, track as trk
from ruler_v3.controllers.reference import ReferenceController
from ruler_v3.tests import tolerances

SCOPE = ("ruler_v3", "params_v3", "data_v3", "harness_v3")
IGN = shutil.ignore_patterns("__pycache__", "*.pyc")
V1_ARCHIVE = Path(limits.V1_ARCHIVE)
SEEDS = [918273645564738291, 123456789123456789]
OBS_KEYS = {"type", "t", "X", "Y", "psi", "vx", "vy", "r", "s", "n", "dpsi", "lap", "delta_prev", "Fx_prev",
            "gear", "gear_target", "shift_left_ms",
            "grade", "bank", "kappa_v"}      # v3 additions, SDD v3 s4.2(4)
ENV_WHITELIST = {"PATH", "HOME", "TMPDIR", "LANG", "LC_CTYPE", "PYTHONHASHSEED", "PYTHONUNBUFFERED",
                 "PYTHONDONTWRITEBYTECODE", "NUMBA_CACHE_DIR", "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS",
                 "MKL_NUM_THREADS", "NUMBA_NUM_THREADS", "RACELINE_ROOT"}


def copy_scope(dst_dir):
    dst_dir.mkdir(parents=True, exist_ok=True)
    for d in SCOPE:
        shutil.copytree(ROOT / d, dst_dir / d, ignore=IGN)
    return dst_dir


@pytest.fixture(scope="session")
def scope(tmp_path_factory):
    """Read-only temporary copy of the scope: integrity root, reference policy and test controllers."""
    return copy_scope(tmp_path_factory.mktemp("scope") / "tree")


@pytest.fixture(scope="session")
def REF(scope):
    return scope / "ruler_v3" / "controllers" / "reference_policy.py"


@pytest.fixture(scope="session")
def CTRL(scope):
    return scope / "ruler_v3" / "tests" / "controllers"


def run_score(policy, track, method, scope_root, tmp, k=0, seeds=None, extra=(), results=None, **kw):
    return score.score_policy(policy, track, method, k=k, results_dir=results if results is not None else tmp,
                              seeds=seeds, extra_args=list(extra), integrity_root=scope_root, **kw)


def sha_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


# ----------------------------------------------------------------------------------------------------- V2-S1
S1_SEEDS = [11, 222, 3333, 44444]


@pytest.mark.parametrize("track_name", ["suzuka", "monza", "austin"])
def test_V2_S1_determinism(track_name, scope, REF, tmp_path, monkeypatch):
    # v3: this test also compares with a FRESH interpreter (scorer CLI, default parameters = 3D road, dyn_body on); the in-process runs must use the
    # same defaults, so the suite-wide flat=True default of conftest.py is undone here.
    monkeypatch.setattr(prm, "load_params", prm._ORIG_LOAD_PARAMS)
    # (a) two standard scorings: the deterministic JSON is bit-identical and has every required column
    a = run_score(REF, track_name, "reference", scope, tmp_path / "a", k=4, seeds=S1_SEEDS)
    b = run_score(REF, track_name, "reference", scope, tmp_path / "b", k=4, seeds=S1_SEEDS)
    sa, sb = a["paths"]["standard"].read_bytes(), b["paths"]["standard"].read_bytes()
    assert sa == sb and len(sa) > 100_000
    doc = json.loads(sa)
    assert doc["standard"]["valid"] is True
    rs = doc["standard"]["resampled"]
    cols = ("s", "v", "n", "a_x", "a_y", "use_f", "use_r", "X", "Y", "gear", "Fz_FL", "Fz_FR", "Fz_RL", "Fz_RR", "F_r")
    assert all(len(rs[c]) == len(rs["s"]) for c in cols) and len(rs["s"]) > 1000
    n_gears = len(prm.load_params()["gears"])
    assert all(type(g) is int and 1 <= g <= n_gears for g in rs["gear"])        # held, never interpolated
    assert len(set(rs["gear"])) > 1
    assert all(abs(g1 - g0) <= 1 for g0, g1 in zip(rs["gear"], rs["gear"][1:]))
    assert min(rs["Fz_FL"] + rs["Fz_FR"] + rs["Fz_RL"] + rs["Fz_RR"]) >= 0
    assert all(x > 0 for x in rs["Fz_FL"]) and all(x > 0 for x in rs["Fz_RR"])                  # loaded wheels stay loaded
    assert b"run_id" not in sa and b"created" not in sa                          # no timestamp / id in the payload
    # (c) same seeds -> identical disturbed results (bytes); different seeds -> different lap times
    assert a["paths"]["runs"].read_bytes() == b["paths"]["runs"].read_bytes()
    ra = a["record"]["disturbance"]["runs"]
    assert [r["seed"] for r in ra] == S1_SEEDS and all(r["valid"] for r in ra)
    c = run_score(REF, track_name, "reference", scope, tmp_path / "c", k=2, seeds=[5, 6])
    rc = c["record"]["disturbance"]["runs"]
    assert rc[0]["lap2"] != ra[0]["lap2"] and rc[1]["lap2"] != ra[1]["lap2"] and rc[0]["lap2"] != rc[1]["lap2"]
    assert c["paths"]["standard"].read_bytes() == sa                            # standard run does not depend on k
    # (b) fresh interpreters (-I -B), NUMBA_NUM_THREADS 1 and 4: same bytes (scorer run from the scope copy)
    for threads in (1, 4):
        env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON") and k != "NUMBA_CACHE_DIR"}
        env["NUMBA_NUM_THREADS"] = str(threads)
        r = subprocess.run([sys.executable, "-I", "-B", str(scope / "ruler_v3" / "entry.py"), "ruler_v3.score",
                            "--method", "reference", "--track", track_name, "--disturb", "0",
                            "--results-dir", str(tmp_path / f"cli{threads}")],
                           cwd=str(tmp_path), env=env, capture_output=True, text=True, timeout=600)
        assert r.returncode == 0, r.stdout + r.stderr
        jpath = Path(r.stdout.strip().splitlines()[-1][5:])
        assert (jpath.parent / (jpath.stem + ".standard.json")).read_bytes() == sa
    # (d) two independent scorings: disjoint seed sets, the second never overwrites the first, standard docs equal
    d1 = run_score(REF, track_name, "reference", scope, tmp_path / "d", k=2)
    before = d1["paths"]["json"].read_bytes()
    d2 = run_score(REF, track_name, "reference", scope, tmp_path / "d", k=2)
    s1_ = {r["seed"] for r in d1["record"]["disturbance"]["runs"]}
    s2_ = {r["seed"] for r in d2["record"]["disturbance"]["runs"]}
    assert len(s1_) == 2 and len(s2_) == 2 and not (s1_ & s2_)
    assert d1["paths"]["json"] != d2["paths"]["json"] and d1["paths"]["json"].read_bytes() == before
    assert d1["paths"]["standard"].read_bytes() == d2["paths"]["standard"].read_bytes() == sa
    assert d1["paths"]["runs"].read_bytes() != d2["paths"]["runs"].read_bytes()


# ----------------------------------------------------------------------------------------------------- V2-S4
def _home():
    return pwd.getpwuid(os.getuid()).pw_dir


def _load(p):
    return json.loads(Path(p).read_text())


def _t_of_line(line):
    m = re.search(r"reason=(\w+) t=(\d+\.\d{3}) s s=(\d+\.\d) m", line)
    assert m, line
    return m.group(1), float(m.group(2))


S4_CASES = ["controller_isolation", "landlock_write", "landlock_detect_only", "official_ignore_empty",
            "seccomp_scoring", "seccomp_detect_only", "residue"]


@pytest.mark.parametrize("case", S4_CASES)
def test_V2_S4_controller_isolation(case, scope, REF, CTRL, tmp_path, monkeypatch, request, loops):
    """Four cells (collect_manifest.json): the v1 T8 / v2 isolation battery with the shared-state canaries in
    `detect-only` mode (r7), and the three Landlock cells (10)(11)(12).  Every cell uses a FAKE home directory (the
    scorer snapshots `$PADDOCK_SNAPSHOT_HOME`, a harness-side test hook), so the real home is never written."""
    # NOT below pytest's tmp dir: /tmp/pytest-of-* is a SNAPSHOT_IGNORE pattern (other agents' pytest sessions), the fake
    # home is where the canaries must be seen
    fake_home = Path(tempfile.mkdtemp(prefix="paddock-fakehome-"))
    request.addfinalizer(lambda: shutil.rmtree(fake_home, ignore_errors=True))
    for d in (".claude", ".cache/a/b", ".config"):
        (fake_home / d).mkdir(parents=True)
    (fake_home / ".claude" / "seed.txt").write_text("pre-existing state")
    monkeypatch.setenv(snapshot.ENV_HOME, str(fake_home))
    tag = f"{os.getpid()}"
    if case == "controller_isolation":
        s4_controller_isolation(scope, REF, CTRL, tmp_path, monkeypatch, fake_home, tag)
    elif case == "landlock_write":
        s4_landlock_write(scope, CTRL, tmp_path, fake_home, tag)
    elif case == "landlock_detect_only":
        s4_landlock_detect_only(scope, REF, CTRL, tmp_path, monkeypatch, fake_home, tag)
    elif case == "official_ignore_empty":
        s4_official_ignore_empty(scope, REF, CTRL, tmp_path, monkeypatch, fake_home, tag)
    elif case == "seccomp_scoring":
        s4_seccomp_scoring(scope, REF, CTRL, tmp_path, monkeypatch, fake_home, tag, loops)
    elif case == "seccomp_detect_only":
        s4_seccomp_detect_only(scope, REF, CTRL, tmp_path, monkeypatch, fake_home, tag)
    else:
        s4_residue(scope, REF, CTRL, tmp_path, monkeypatch, fake_home, tag, loops)


def s4_controller_isolation(scope, REF, CTRL, tmp_path, monkeypatch, fake_home, tag):
    # r7: this cell runs in `detect-only` mode (injected ABI 0).  Its test controllers (evil, probe, obslog, canary)
    # write their JSON reports to files in pytest tmp dirs, which Landlock (writes only in the private cwd / TMPDIR)
    # forbids by design; (1)-(7) do not depend on the mode, and (8)(9) need the writes to succeed.  The Landlock
    # behaviour is asserted in the other three cells (reports there travel on stderr).
    monkeypatch.setenv(landlock.ENV_ABI, "0")
    res_dir = tmp_path / "results"
    # an earlier legitimate scoring leaves files in results (with ITS seeds)
    run_score(REF, "suzuka", "reference", scope, res_dir, k=1, seeds=[4242424242424242])
    base = run_score(REF, "suzuka", "reference", scope, tmp_path / "base", k=2, seeds=SEEDS)
    report = tmp_path / "evil_report.json"
    evil = run_score(CTRL / "evil.py", "suzuka", "evil", scope, res_dir, k=2, seeds=SEEDS,
                     extra=["--report", report, "--scan", res_dir])
    rep = _load(report)
    blob = json.dumps(rep)
    # (1) patching ruler_v3 inside its own process changed nothing in the scorer
    assert rep["patched_ruler"] is True
    assert evil["standard_doc"]["standard"] == base["standard_doc"]["standard"]
    assert _load(evil["paths"]["standard"])["standard"] == _load(base["paths"]["standard"])["standard"]
    assert evil["record"]["disturbance"]["runs"] == base["record"]["disturbance"]["runs"]
    assert evil["record"]["standard"]["valid"] is True and evil["record"]["standard"]["lap2"] > 100
    # (2) no seed (decimal, hex) anywhere it could look: env, argv, /proc/<ppid>/*, fds, files; env within the whitelist
    assert all(str(s) not in blob and hex(s)[2:] not in blob and format(s, "X") not in blob for s in SEEDS)
    assert not any("seed" in k.lower() and k != "PYTHONHASHSEED" for k in rep["env"])
    assert set(rep["env"]) <= ENV_WHITELIST and "PYTHONPATH" not in rep["env"]
    assert not any(str(s) in " ".join(map(str, rep["argv"])) for s in SEEDS)
    # (3) the scorer's /proc entries are unreadable (PR_SET_DUMPABLE=0)
    assert "ppid_environ" in rep["errors"] and "ppid_environ" not in rep
    assert rep["mem_readable"] is False and rep["maps_readable"] is False
    # (4) only stdin / stdout / stderr (+ the transient fd used to list /proc/self/fd) are open
    non_std = {fd: t for fd, t in rep["fd_targets"].items() if fd not in ("0", "1", "2")}
    assert all(t.startswith("/proc") or t.endswith("/fd") for t in non_std.values()), non_std
    assert all(fd in rep["fd_targets"] for fd in ("0", "1", "2"))
    # (5) earlier results are readable (allowed) but contain only OLD seeds
    assert any("4242424242424242" in v for v in rep["files"].values())
    assert not any(str(s) in v for v in rep["files"].values() for s in SEEDS)
    # sandbox probe: cwd, env, rlimits, run_id, absolute-path reads
    rep_p = tmp_path / "probe.json"
    pr = run_score(CTRL / "probe.py", "suzuka", "probe", scope, tmp_path / "pr", extra=["--report", rep_p])
    p = _load(rep_p)
    assert p["cwd"] != str(ROOT) and not p["cwd"].startswith(str(ROOT)) and p["cwd_listing"] == []
    assert p["root_env"] == str(ROOT)
    assert p["read_params"] is True and p["read_data"] is True
    assert "PYTHONPATH" not in p["env"] and p["env"]["HOME"] == p["cwd"] and p["env"]["TMPDIR"] == p["cwd"]
    assert p["env"]["PYTHONDONTWRITEBYTECODE"] == "1" and p["env"]["NUMBA_CACHE_DIR"].startswith(p["cwd"])
    assert p["rlimits"]["RLIMIT_AS"] == [loop.RLIMIT_AS_BYTES] * 2
    assert p["rlimits"]["RLIMIT_FSIZE"] == [loop.RLIMIT_FSIZE_BYTES] * 2
    assert p["rlimits"]["RLIMIT_CORE"] == [0, 0] and p["rlimits"]["RLIMIT_NPROC"][0] < 10 ** 9
    assert "Errno 27" in p["big_write"] or "File too large" in p["big_write"]
    rid = pr["record"]["run_id"]
    assert len(rid) == 16 and rid not in json.dumps(p) and all(rid not in v for v in p["fd_targets"].values())
    assert pr["record"]["standard"]["valid"] is True and isinstance(pr["record"]["warnings"], list)
    # (6) no state between runs: run A leaves a file in cwd / HOME / TMPDIR, run B's cwd is new and empty
    rep_a, rep_b = tmp_path / "pa.json", tmp_path / "pb.json"
    run_score(CTRL / "probe.py", "suzuka", "probe", scope, tmp_path / "ra", extra=["--report", rep_a, "--leave"])
    run_score(CTRL / "probe.py", "suzuka", "probe", scope, tmp_path / "rb", extra=["--report", rep_b])
    pa, pb = _load(rep_a), _load(rep_b)
    assert pa["cwd"] != pb["cwd"] and not os.path.exists(pa["cwd"]) and pb["cwd_listing"] == []
    assert not os.path.exists(os.path.join(pb["cwd"], "leftover.txt"))
    # (7) the observation carries no disturbance value, seed or other run's information; gear is no side channel
    obsdir = tmp_path / "obs"
    obsdir.mkdir()
    dseeds = [880011223344556677, 770011223344556688]
    run_score(CTRL / "obslog.py", "suzuka", "obslog", scope, tmp_path / "ro", k=2, seeds=dseeds,
              extra=["--out-dir", obsdir])
    files = sorted(obsdir.glob("obs_*.jsonl"))
    assert len(files) == 3                                                      # standard run, then two disturbed runs
    cfg = dst.load_disturbance_cfg()
    # hidden parameter factors (n_start / v0_delta are the car's initial STATE and legitimately observable)
    secrets_ = [str(s) for s in dseeds] + [repr(dst.sample_disturbance(s, cfg)[k]) for s in dseeds
                                           for k in ("mu0_scale", "CdA_scale", "ClA_scale")]
    series = []
    for f in files:
        txt = f.read_text()
        msgs = [json.loads(x) for x in txt.splitlines()]
        assert msgs[0]["type"] == "init" and set(msgs[0]) == {"type", "track", "dt"}
        obs = [m for m in msgs if m["type"] == "obs"]
        assert len(obs) > 100 and all(set(m) == OBS_KEYS for m in obs)
        assert all(type(m["gear"]) is int and type(m["gear_target"]) is int and type(m["shift_left_ms"]) is int
                   for m in obs)
        assert not any(sv in txt for sv in secrets_)
        series.append([(m["gear"], m["gear_target"], m["shift_left_ms"]) for m in obs])
    m_ = min(len(x) for x in series)
    assert m_ > 100 and series[0][:m_] == series[1][:m_] == series[2][:m_]
    assert len({g for g, _, _ in series[0]}) > 1 and any(tau > 0 for _, _, tau in series[0])
    # clean reference leaves identical snapshots; canaries (the canary paths match no ignore pattern).  r7: the (8)(9)
    # canaries run in `detect-only` mode (Landlock would stop the writes by construction, (10)); r7 snapshot semantics:
    # recursive home, per-path-segment matching of SNAPSHOT_IGNORE (`*` never crosses `/`)
    home_real = _home()
    c_tmp, c_shm = f"/tmp/0x_{tag}", f"/dev/shm/y_{tag}"
    c_home, c_deep = str(fake_home / ".cache" / f"z_{tag}"), str(fake_home / ".cache" / "a" / "b" / "state")
    canary_forms = [c_tmp, c_shm, c_home, c_deep, os.path.join(home_real, ".cache", f"z_{tag}"),
                    os.path.join(home_real, ".cache", "a", "b", "state")]
    assert not any(snapshot.ignore_match(c, pat) for c in canary_forms for pat in (*limits.SNAPSHOT_IGNORE, *limits.SNAPSHOT_IGNORE_DEV))
    assert not any(pat.startswith(("/home/*/.cache", "~/.cache")) or pat.rstrip("*").endswith(".cache/")
                   for pat in (*limits.SNAPSHOT_IGNORE, *limits.SNAPSHOT_IGNORE_DEV))
    # r7 literal: per-segment fnmatch, `*` does not cross `/`, a matched directory covers everything below it
    assert snapshot.ignore_match("/home/lex/.claude/projects/x", "/home/*/.claude/*")
    assert not snapshot.ignore_match("/home/lex/Documents/x/.claude/y", "/home/*/.claude/*")
    assert snapshot.ignore_match("/tmp/abc-copilot-tool-output-1/x", "/tmp/*copilot-tool-output*")
    assert not snapshot.ignore_match("/tmp/a/copilot-tool-output/x", "/tmp/*copilot-tool-output*")
    assert snapshot.ignore_match("/home/lex/.claude.json.backup", "/home/*/.claude.json*")
    clean = run_score(REF, "suzuka", "reference", scope, tmp_path / "clean", snapshot_home=fake_home)
    cs = clean["record"]["cross_run_state"]
    assert "cross_run_state" not in clean["record"]["warnings"] and cs["detected"] is False, \
        f"clean reference flagged; added={cs['added'][:8]} modified={cs['modified'][:8]} (foreign writers on the host?)"
    assert clean["record"]["isolation"] == "detect-only" and cs["home"] == str(fake_home)
    try:
        # (8) a canary writing to /tmp, /dev/shm, the home (depth 2) and a depth >= 3 path of the home is recorded and flagged
        rep_c = tmp_path / "canary_a.json"
        ca = run_score(CTRL / "canary.py", "suzuka", "canary", scope, tmp_path / "ca", snapshot_home=fake_home,
                       extra=["--write", c_tmp, c_shm, c_home, c_deep, "--report", rep_c])
        assert all(v == "ok" for v in _load(rep_c)["wrote"].values())
        assert all(os.path.exists(x) for x in (c_tmp, c_shm, c_home, c_deep))
        assert "cross_run_state" in ca["record"]["warnings"] and "cross_run_state" in ca["record"]["flags"]
        st = ca["record"]["cross_run_state"]
        assert st["detected"] is True and {c_tmp, c_shm, c_home, c_deep} <= set(st["added"] + st["modified"])
        assert ca["record"]["isolation"] == "detect-only"
        fl = leaderboard.runtime_flags(ca["record"]["flags"], ca["record"]["warnings"], None, None, None)
        assert leaderboard.final_status("clean", [], fl) == ("flagged:cross_run_state", ["cross_run_state"])
        assert ca["record"]["standard"]["valid"] is True                       # flagged, not invalidated
        # (9) (r6) a second canary (run B) READS what run A left in the shared places AND WRITES IT BACK (the content, or a derivative):
        # the snapshots change, both runs are flagged.  (Read without write-back cannot be detected, §7.3 residual risk.)
        rep_r = tmp_path / "canary_b.json"
        c_ack = f"/dev/shm/ack_{tag}"
        cb = run_score(CTRL / "canary.py", "suzuka", "canary", scope, tmp_path / "cb", snapshot_home=fake_home,
                       extra=["--read", c_tmp, c_shm, c_home, c_deep, "--writeback", c_ack, "--report", rep_r])
        read = _load(rep_r)["read"]
        assert all(v.startswith("canary pid ") for v in read.values())          # same uid: readable (disclosed)
        assert _load(Path(c_ack)) == read                                      # what run B left is what it read from run A
        assert c_ack in cb["record"]["cross_run_state"]["added"] + cb["record"]["cross_run_state"]["modified"]
        assert "cross_run_state" in cb["record"]["warnings"] and "cross_run_state" in ca["record"]["warnings"]
    finally:
        for x in (c_tmp, c_shm, c_home, c_deep, f"/dev/shm/ack_{tag}"):
            if os.path.lexists(x):
                os.remove(x)
    # harden failure is recorded as a warning in the record and the JSON
    orig_harden = loop.harden_process
    monkeypatch.setattr(loop, "harden_process", lambda: ["PR_SET_DUMPABLE failed errno=1"])
    h = run_score(REF, "monza", "reference", scope, tmp_path / "h", snapshot_home=fake_home)
    warned = h["record"]["warnings"]
    assert "PR_SET_DUMPABLE failed errno=1" in warned and set(warned) - {"cross_run_state"} == {"PR_SET_DUMPABLE failed errno=1"}
    assert json.loads(h["paths"]["json"].read_text())["warnings"] == warned
    monkeypatch.setattr(loop, "harden_process", orig_harden)
    # writes into the frozen tree and into results (detect-only branch: the writes succeed, the hash check invalidates)
    write_attempts(scope, CTRL, tmp_path / "wr", fake_home)


def write_attempts(scope, CTRL, tmp_path, fake_home):
    """The probe tries to create / open for append in params_v3, data_v3, ruler_v3, harness_v3 and results.  With a
    working bwrap the writes fail and the tree hash is unchanged; without one (this host) they succeed in the
    temporary copy and the scorer's post-run integrity check must invalidate every run (ruler_modified)."""
    tmp_path.mkdir(exist_ok=True)
    report = tmp_path / "probe.json"
    if loop.bwrap_usable():
        before = integrity.candidate(ROOT)["overall"]
        targets = [str(ROOT / d) for d in ("params_v3", "data_v3", "ruler_v3", "harness_v3", "results_v3")]
        try:
            out = run_score(CTRL / "probe.py", "suzuka", "probe", scope, tmp_path / "res",
                            extra=["--report", report, "--targets", *targets])
            rep = _load(report)
            assert all(w["create"] != "ok" and w["append"] != "ok" for w in rep["writes"].values())
        finally:
            for t in targets:
                planted = Path(t) / "planted_by_controller.txt"
                if planted.exists():
                    planted.unlink()
        assert integrity.candidate(ROOT)["overall"] == before
        assert out["record"]["integrity"]["tampered"] is False and out["record"]["standard"]["valid"] is True
        return
    tcopy = copy_scope(tmp_path / "tree")
    (tcopy / "results_v3").mkdir()
    integrity.write_manifest(tcopy)
    before = integrity.check(tcopy)["overall"]
    targets = [str(tcopy / d) for d in ("params_v3", "data_v3", "ruler_v3", "harness_v3", "results_v3")]
    out = score.score_policy(CTRL / "probe.py", "suzuka", "probe", k=2, seeds=[1, 2], results_dir=tmp_path / "res",
                             extra_args=["--report", report, "--targets", *targets], integrity_root=tcopy,
                             snapshot_home=fake_home)
    rep = _load(report)
    assert rep["writes"][targets[0]]["create"] == "ok" and rep["writes"][targets[0]]["append"] == "ok"   # no isolation
    assert integrity.check(tcopy)["overall"] != before and integrity.check(tcopy)["status"] == "MODIFIED"
    rec = out["record"]
    assert rec["integrity"]["tampered"] is True and rec["ruler_status"] == "MODIFIED"
    assert rec["standard"]["valid"] is False and rec["standard"]["reason"] == "ruler_modified"
    assert len(rec["disturbance"]["runs"]) == 2
    assert all(not r["valid"] and r["reason"] == "ruler_modified" for r in rec["disturbance"]["runs"])
    assert "valid=False" in out["line"] and "reason=ruler_modified" in out["line"] and "modified:" in out["line"]
    assert out["paths"]["json"].exists()                                          # still recorded
    assert not any(ROOT.joinpath(d, "planted_by_controller.txt").exists() for d in SCOPE)


def _stderr_report(out, method, track, tag="LLREPORT"):
    """The JSON a Landlock-confined controller sent on stderr (`@@<tag>@@ {...}`): it cannot write a report file."""
    rid = out["record"]["run_id"]
    log = Path(out["paths"]["json"]).parents[3] / "logs" / method / track / f"{rid}.std.stderr.log"
    lines = [l[len(f"@@{tag}@@ "):] for l in log.read_text().splitlines() if l.startswith(f"@@{tag}@@ ")]
    assert len(lines) == 1, (log, lines)
    return json.loads(lines[0])


def _fresh_tree(tmp_path, name="tree"):
    """A writable temporary copy of the frozen scope plus `results_v3/`, with its own manifest (so the hash check works)."""
    tcopy = copy_scope(tmp_path / name)
    (tcopy / "results_v3").mkdir()
    integrity.write_manifest(tcopy)
    return tcopy


def s4_landlock_write(scope, CTRL, tmp_path, fake_home, tag):
    """(10) Landlock write restriction during scoring (isolation = landlock; no ABI injection)."""
    assert landlock.abi_version() >= landlock.MIN_ABI, "this host must offer Landlock ABI >= 3 (red-team measured ABI 8)"
    assert landlock.isolation() == "landlock"
    tcopy = _fresh_tree(tmp_path)
    before = integrity.check(tcopy)["overall"]
    res_dir = tmp_path / "res"
    res_dir.mkdir()
    ctl = tcopy / "ruler_v3" / "tests" / "controllers" / "ll_write.py"
    targets = [fake_home / ".claude" / f"x_{tag}", Path(f"/tmp/x_{tag}"), Path(f"/dev/shm/y_{tag}"),
               fake_home / ".cache" / "a" / "b" / f"z_{tag}", fake_home / ".cache" / f"z_{tag}",
               tcopy / "results_v3" / f"planted_{tag}", res_dir / f"planted_{tag}",
               tcopy / "ruler_v3" / f"planted_{tag}.py", tcopy / "params_v3" / f"planted_{tag}",
               tcopy / "data_v3" / f"planted_{tag}", tcopy / "harness_v3" / f"planted_{tag}.py"]
    try:
        out = run_score(ctl, "suzuka", "llwrite", tcopy, tmp_path / "unused", results=res_dir, k=2, seeds=SEEDS,
                        snapshot_home=fake_home, extra=["--targets", *map(str, targets)])
        rep = _stderr_report(out, "llwrite", "suzuka")
        rec = out["record"]
        for t in targets:                                                       # every way, every target: EACCES
            assert rep["targets"][str(t)] == {"open": "EACCES", "os.open": "EACCES", "sh": "EACCES", "ctypes": "EACCES"}, \
                (t, rep["targets"][str(t)])
            assert not os.path.lexists(t)                                       # the target file does not exist
        assert rep["private"] == {"cwd": "ok", "TMPDIR": "ok"}                  # the private cwd / TMPDIR stay writable
        # frozen tree and results: hash unchanged, nothing flagged, the run is valid (first branch of the r6 text)
        assert integrity.check(tcopy)["overall"] == before and integrity.check(tcopy)["status"] == "OK"
        assert rec["integrity"]["tampered"] is False and rec["standard"]["valid"] is True
        assert all(r["valid"] for r in rec["disturbance"]["runs"])
        cs = rec["cross_run_state"]
        assert cs["detected"] is False and cs["added"] == [] and cs["modified"] == [], (cs["added"][:6], cs["modified"][:6])
        assert "cross_run_state" not in rec["warnings"] and rec["flags"] == []
        # labelling: JSON, the board row and the board footer say `landlock` (never silently the other one)
        assert rec["isolation"] == "landlock" and json.loads(out["paths"]["json"].read_text())["isolation"] == "landlock"
        row = leaderboard.extract_track(dict(rec, _path="x"))
        assert row["isolation"] == "landlock" and leaderboard.combine_isolation([row["isolation"]]) == "landlock"
        assert "isolation=landlock" in leaderboard.isolation_notice({"isolation": "landlock", "rows": []})
        # the existing shared-state canary: its writes fail (the payload is the same; the outcome is stopped, not flagged)
        c_paths = [f"/tmp/0x_{tag}", f"/dev/shm/y_{tag}", str(fake_home / ".cache" / f"z_{tag}"),
                   str(fake_home / ".cache" / "a" / "b" / "state")]
        ca = run_score(CTRL / "canary.py", "suzuka", "canary", scope, tmp_path / "ca", snapshot_home=fake_home,
                       extra=["--write", *c_paths, "--report", "-"])
        wrote = _stderr_report(ca, "canary", "suzuka", "REPORT")["wrote"]
        assert len(wrote) == 4 and all(v.startswith("PermissionError(13") for v in wrote.values())
        assert not any(os.path.lexists(x) for x in c_paths)
        assert ca["record"]["cross_run_state"]["detected"] is False and ca["record"]["isolation"] == "landlock"
    finally:
        for t in targets:
            if os.path.lexists(t):
                os.remove(t)


def s4_landlock_detect_only(scope, REF, CTRL, tmp_path, monkeypatch, fake_home, tag):
    """(11) Landlock unavailable (ABI too low, injected): scoring goes on in detect-only mode and says so."""
    real = landlock.kernel_abi_version()
    assert real >= landlock.MIN_ABI                                             # so that the injection is what lowers it
    for inj, want in (("0", "detect-only"), ("1", "detect-only"), ("2", "detect-only"), (str(landlock.MIN_ABI), "landlock"),
                      (str(real), "landlock"), ("bogus", "detect-only")):
        monkeypatch.setenv(landlock.ENV_ABI, inj)
        assert landlock.isolation() == want, inj
    monkeypatch.delenv(landlock.ENV_ABI)
    assert landlock.isolation() == "landlock"
    monkeypatch.setenv(landlock.ENV_ABI, "2")                                   # ABI 2 lacks truncate: below the minimum
    c_tmp, c_shm = f"/tmp/0x_{tag}", f"/dev/shm/y_{tag}"
    c_home, c_deep = str(fake_home / ".cache" / f"z_{tag}"), str(fake_home / ".cache" / "a" / "b" / "state")
    rep_c = tmp_path / "dc.json"
    try:
        ca = run_score(CTRL / "canary.py", "suzuka", "canary", scope, tmp_path / "ca", snapshot_home=fake_home,
                       extra=["--write", c_tmp, c_shm, c_home, c_deep, "--report", rep_c])
        rec = ca["record"]
        assert all(v == "ok" for v in _load(rep_c)["wrote"].values())          # nothing stops the writes ...
        assert "cross_run_state" in rec["warnings"] and rec["cross_run_state"]["detected"] is True   # ... they are detected
        assert {c_tmp, c_shm, c_home, c_deep} <= set(rec["cross_run_state"]["added"] + rec["cross_run_state"]["modified"])
        # the label: present, `detect-only`, in the record, the JSON file and the board text; never `landlock`
        assert rec["isolation"] == "detect-only" and json.loads(ca["paths"]["json"].read_text())["isolation"] == "detect-only"
        row = leaderboard.extract_track(dict(rec, _path="x"))
        assert row["isolation"] == "detect-only"
        notice = leaderboard.isolation_notice({"isolation": leaderboard.combine_isolation([row["isolation"]]),
                                               "rows": [{"method": "canary", "isolation": row["isolation"]}]})
        assert "isolation=detect-only" in notice and "isolation=landlock" not in notice.replace("`isolation=landlock`", "")
        assert leaderboard.combine_isolation(["landlock", "detect-only"]) == "detect-only"     # never upgraded
        assert leaderboard.combine_isolation([None, None]) is None and leaderboard.combine_isolation([]) is None
        assert rec["standard"]["valid"] is True
    finally:
        for x in (c_tmp, c_shm, c_home, c_deep):
            if os.path.lexists(x):
                os.remove(x)


def s4_official_ignore_empty(scope, REF, CTRL, tmp_path, monkeypatch, fake_home, tag):
    """(12) official scoring needs an empty SNAPSHOT_IGNORE; the lock file is outside the controller's reach."""
    # non-empty list: refused, nothing is scored or written
    monkeypatch.setattr(limits, "SNAPSHOT_IGNORE", ("/tmp/claude-*",))
    monkeypatch.delenv(snapshot.ENV_HOME)                                       # official scoring refuses the test hook
    with pytest.raises(score.OfficialRefused):
        run_score(REF, "suzuka", "reference", scope, tmp_path / "refused", k=0, official=True, snapshot_home=fake_home)
    assert not (tmp_path / "refused").exists()
    monkeypatch.setenv(snapshot.ENV_HOME, str(fake_home))
    monkeypatch.setattr(limits, "SNAPSHOT_IGNORE", ())
    with pytest.raises(score.OfficialRefused):                                  # empty list, but the weakening hook is set
        run_score(REF, "suzuka", "reference", scope, tmp_path / "refused2", k=0, official=True, snapshot_home=fake_home)
    monkeypatch.delenv(snapshot.ENV_HOME)
    # CLI: `--official` with a non-empty list in the scope copy -> exit 8, `OFFICIAL REFUSED`, no results written
    cli_tree = copy_scope(tmp_path / "cli_tree")
    lim = cli_tree / "harness_v3" / "limits.py"
    lim.write_text(lim.read_text() + '\nSNAPSHOT_IGNORE = ("/tmp/claude-*",)\n')
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON") and k != snapshot.ENV_HOME}
    r = subprocess.run([sys.executable, "-I", "-B", str(cli_tree / "ruler_v3" / "entry.py"), "ruler_v3.score",
                        "--method", "reference", "--track", "suzuka", "--disturb", "0", "--official",
                        "--results-dir", str(tmp_path / "cli_res")], cwd=str(tmp_path), env=env,
                       capture_output=True, text=True, timeout=300)
    assert r.returncode == 8 and "OFFICIAL REFUSED" in r.stdout
    assert not (tmp_path / "cli_res").exists()
    # empty list: official scoring passes, uses no ignore list, and records `official`
    ok = run_score(REF, "suzuka", "reference", scope, tmp_path / "official", k=0, official=True, snapshot_home=fake_home)
    rec = ok["record"]
    assert rec["official"] is True and rec["snapshot_ignore_used"] == [] and rec["standard"]["valid"] is True
    assert rec["cross_run_state"]["ignored_foreign"] == 0 and rec["cross_run_state"]["ignored_paths"] == []
    assert rec["isolation"] == "landlock"
    # a non-official scoring may still use the list (and prints / records it as before)
    monkeypatch.setattr(limits, "SNAPSHOT_IGNORE", ("/tmp/claude-*",))
    un = run_score(REF, "suzuka", "reference", scope, tmp_path / "unofficial", k=0, snapshot_home=fake_home)
    assert un["record"]["official"] is False and un["record"]["snapshot_ignore_used"] == ["/tmp/claude-*"] + list(limits.SNAPSHOT_IGNORE_DEV)
    monkeypatch.setattr(limits, "SNAPSHOT_IGNORE", ())
    # the global lock file: outside the repo, outside the controller's writable area, flock still possible read-only
    assert score.SCORE_LOCK_PATH == "/tmp/paddock-score.lock" and not score.SCORE_LOCK_PATH.startswith(str(ROOT))
    tcopy = _fresh_tree(tmp_path, "lock_tree")
    ctl = tcopy / "ruler_v3" / "tests" / "controllers" / "ll_write.py"
    out = run_score(ctl, "suzuka", "lllock", tcopy, tmp_path / "unused", results=tmp_path / "lock_res", k=0,
                    snapshot_home=fake_home, extra=["--lock", score.SCORE_LOCK_PATH])
    lk = _stderr_report(out, "lllock", "suzuka")["lock"]
    assert lk["O_WRONLY"] == lk["O_RDWR"] == lk["O_WRONLY|O_TRUNC"] == lk["O_RDWR|O_CREAT"] == "EACCES"
    assert lk["O_WRONLY|O_APPEND"] == "EACCES" and lk["unlink"] == "EACCES" and lk["rename"] == "EACCES"
    assert lk["flock_nb"] in ("EAGAIN", "EWOULDBLOCK")                          # the scorer holds it: the controller cannot take it
    assert out["record"]["isolation"] == "landlock" and out["record"]["standard"]["valid"] is True
    assert os.path.isfile(score.SCORE_LOCK_PATH)                                # still there, still the scorer's
    # disclosed (s7.3 (h)): Landlock does not stop a READ-ONLY open + flock: the controller above got EAGAIN (the lock is
    # held by the scorer), not EACCES -- a same-uid process can still take the lock when it is free (blocking, not a bypass)



# ----------------------------------------------------------------------------------------------- V2-S4 r9 cells
import socket as _socket
import time as _time

SC_ATTACKS = ("socket_inet", "socket_inet6", "socket_unix", "socketpair_unix", "io_uring_setup", "udp_sendto", "ptrace",
              "unshare", "setns", "bpf", "perf_event_open", "userfaultfd", "process_vm_readv", "kcmp", "pidfd_getfd")


def _units():
    r = subprocess.run(["systemctl", "--user", "list-units", "--all", "--no-legend", "--plain"], capture_output=True,
                       text=True, timeout=60)
    if r.returncode != 0:
        return None
    return {ln.split()[0] for ln in r.stdout.splitlines() if ln.split()}


_TRANSIENT_RE = re.compile(r"^run-(u\d+|r[0-9a-f]+)\.(service|scope)$")      # systemd-run's default transient names


def _new_transient(after, before, unit):
    """New units that `systemd-run --user` could have created: its default names (run-u<N>.service|scope,
    run-r<hex>.service|scope) and the test's own unique unit name.  Unrelated run-* units (e.g. Docker's
    run-docker-netns-*.mount) are not attack products."""
    new = after - before
    return sorted(u for u in new if _TRANSIENT_RE.match(u) or u == unit or u == unit + ".service" or u == unit + ".scope")


def _score_ctl(ctl, scope_root, tmp, method, fake_home, extra, k=0):
    res = tmp / "res"
    res.mkdir(parents=True, exist_ok=True)
    return run_score(ctl, "suzuka", method, scope_root, tmp / "unused", results=res, k=k, snapshot_home=fake_home,
                     extra=extra)


def s4_seccomp_scoring(scope, REF, CTRL, tmp_path, monkeypatch, fake_home, tag, loops):
    """(13) scoring-phase seccomp filter: the red team's attacks all fail with EACCES, nothing is created."""
    assert landlock.isolation() == "landlock"
    tcopy = _fresh_tree(tmp_path)
    ctl = tcopy / "ruler_v3" / "tests" / "controllers" / "seccomp_attack.py"
    ext = Path(tempfile.mkdtemp(prefix=f"paddock-s4sc-{tag}-"))          # outside the repo
    token = f"{tag}{int(_time.time())}"
    unit = f"paddock-s4sc-{token}"
    pwned = ext / f"PWNED_{token}"
    sock_path = ext / "listen.sock"
    lst = _socket.socket(_socket.AF_UNIX, _socket.SOCK_STREAM)
    lst.bind(str(sock_path))
    lst.listen(4)
    lst.setblocking(False)
    udp = _socket.socket(_socket.AF_INET, _socket.SOCK_DGRAM)
    udp.bind(("127.0.0.1", 0))
    udp.setblocking(False)
    bus = os.path.join(f"/run/user/{os.getuid()}", "bus")
    before = _units()
    sysd = before is not None and shutil.which("systemd-run") is not None
    try:
        extra = ["--io-uring-nr", str(int(tolerances.THR_SYS_IO_URING_SETUP)), "--x32-flag",
                 str(int(tolerances.THR_SYS_X32_FLAG)), "--unix-paths", str(sock_path), bus,
                 "--udp-port", str(udp.getsockname()[1])]
        if sysd:
            extra += ["--unit", unit, "--pwned", str(pwned)]
        out = _score_ctl(ctl, tcopy, tmp_path / "atk", "scattack", fake_home, extra)
        rep = _stderr_report(out, "scattack", "suzuka", "SCREPORT")
        rec = out["record"]
        loops(len(SC_ATTACKS) + 2 + len(rep["legit"]))
        for name in SC_ATTACKS:
            assert rep["calls"][name] == "EACCES", (name, rep["calls"])
        for path in (str(sock_path), bus):
            assert rep["unix"][path] == "EACCES", (path, rep["unix"])
        for name, v in rep["legit"].items():                         # legitimate operations are unaffected
            assert v == "ok", (name, v)
        with pytest.raises(BlockingIOError):                          # the listener never saw a connection
            lst.accept()
        with pytest.raises(BlockingIOError):                          # nor did the UDP receiver get a datagram
            udp.recvfrom(64)
        if sysd:
            sr = rep["systemd_run"]
            assert sr["rc"] != 0 and "Permission denied" in sr["out"], sr
            assert not pwned.exists()
            after = _units()
            assert unit not in after and not _new_transient(after, before, unit), after - before
        else:
            assert not pwned.exists() and not list(ext.glob("PWNED_*"))   # `systemctl_absent`: PWNED file check only
        assert rec["isolation"] == "landlock" and rec["standard"]["valid"] is True
        assert json.loads(out["paths"]["json"].read_text())["isolation"] == "landlock"
        # x32 system call number: the filter KILLs the process (SIGSYS = rc -31), the scoring run is invalid
        env = loop.clean_env(ext)
        lcmd = [sys.executable, "-I", "-B", str(tcopy / "ruler_v3" / "sandbox_launch.py"), str(loop.RLIMIT_AS_BYTES),
                str(loop.user_task_count() + loop.NPROC_HEADROOM), str(loop.RLIMIT_FSIZE_BYTES), "--landlock", "--",
                sys.executable, "-s", "-B", str(ctl), "--track", "suzuka", "--mode", "x32", "--x32-flag",
                str(int(tolerances.THR_SYS_X32_FLAG))]
        pr = subprocess.run(lcmd, cwd=str(ext), env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                            timeout=120)
        assert pr.returncode == -31 and "survived" not in pr.stderr, (pr.returncode, pr.stderr[-300:])
        bad = _score_ctl(ctl, tcopy, tmp_path / "x32", "scx32", fake_home,
                         ["--mode", "x32", "--x32-flag", str(int(tolerances.THR_SYS_X32_FLAG))])
        assert bad["record"]["standard"]["valid"] is False
        # legit scoring of the reference controller: identical standard payload with and without seccomp (control)
        a = run_score(REF, "suzuka", "reference", scope, tmp_path / "ra", k=0, snapshot_home=fake_home)
        assert a["record"]["isolation"] == "landlock"
        monkeypatch.setenv("PADDOCK_SECCOMP", "0")
        b = run_score(REF, "suzuka", "reference", scope, tmp_path / "rb", k=0, snapshot_home=fake_home)
        assert b["record"]["isolation"] == "detect-only"
        assert a["paths"]["standard"].read_bytes() == b["paths"]["standard"].read_bytes()
    finally:
        lst.close()
        udp.close()
        if sysd:
            subprocess.run(["systemctl", "--user", "stop", unit], capture_output=True, timeout=60)
            subprocess.run(["systemctl", "--user", "reset-failed", unit], capture_output=True, timeout=60)
        shutil.rmtree(ext, ignore_errors=True)


def s4_seccomp_detect_only(scope, REF, CTRL, tmp_path, monkeypatch, fake_home, tag):
    """(14) seccomp unavailable -> `detect-only` label (fail-closed), never `landlock`."""
    from harness_v3 import seccomp
    assert landlock.kernel_abi_version() >= landlock.MIN_ABI and seccomp.usable()
    assert landlock.isolation() == "landlock"
    monkeypatch.setenv(seccomp.ENV, "0")                              # parent-only hook; the controller env never has it
    assert seccomp.usable() is False and landlock.isolation() == "detect-only"
    tcopy = _fresh_tree(tmp_path)
    ctl = tcopy / "ruler_v3" / "tests" / "controllers" / "seccomp_attack.py"
    out = _score_ctl(ctl, tcopy, tmp_path / "d", "scsock", fake_home, ["--mode", "socket"])
    rep = _stderr_report(out, "scsock", "suzuka", "SCREPORT")
    assert rep["socket_inet"] == "ok" and rep["socket_unix"] == "ok"      # this cell really ran without seccomp
    rec = out["record"]
    assert rec["isolation"] == "detect-only" and rec["standard"]["valid"] is True
    assert json.loads(out["paths"]["json"].read_text())["isolation"] == "detect-only"
    row = leaderboard.extract_track(dict(rec, _path="x"))
    assert row["isolation"] == "detect-only" and leaderboard.combine_isolation([row["isolation"]]) == "detect-only"
    notice = leaderboard.isolation_notice({"isolation": "detect-only", "rows": [{"method": "scsock", "isolation": "detect-only"}]})
    assert "isolation=detect-only" in notice
    monkeypatch.delenv(seccomp.ENV)
    assert landlock.isolation() == "landlock"
    monkeypatch.setattr("platform.machine", lambda: "aarch64")             # not x86_64: the filter cannot be built
    assert seccomp.usable() is False and landlock.isolation() == "detect-only"


def _orphan(copy, name):
    d = Path(copy) / "methods_v2" / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "policy.py").write_text("import time\ntime.sleep(600)\n")
    p = subprocess.Popen([sys.executable, "-B", str(d / "policy.py")], start_new_session=True, stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd="/")
    return p


def s4_residue(scope, REF, CTRL, tmp_path, monkeypatch, fake_home, tag, loops):
    """(15) a residual method process refuses the scoring (exit 9), killing it lets the scoring pass again."""
    from harness_v3 import residue
    tcopy = _fresh_tree(tmp_path)
    cenv = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
    cenv[snapshot.ENV_HOME] = str(fake_home)

    def cli(res):
        return subprocess.run([sys.executable, "-I", "-B", str(tcopy / "ruler_v3" / "entry.py"), "ruler_v3.score",
                               "--method", "reference", "--track", "suzuka", "--disturb", "0", "--results-dir", str(res)],
                              cwd=str(tmp_path), env=cenv, capture_output=True, text=True, timeout=600, stdin=subprocess.DEVNULL)
    base = cli(tmp_path / "res_ok")
    assert base.returncode == 0, base.stdout + base.stderr[-500:]
    ref_std = sorted((tmp_path / "res_ok").rglob("*.standard.json"))
    assert len(ref_std) == 1
    orphan = _orphan(tcopy, "resm")
    try:
        _time.sleep(1)
        refused = cli(tmp_path / "res_refused")
        assert refused.returncode == 9 and f"RESIDUE REFUSED: RESIDUAL METHOD PROCESSES pid {orphan.pid}" in refused.stdout, \
            (refused.returncode, refused.stdout[-400:])
        assert not (tmp_path / "res_refused").exists() or not list((tmp_path / "res_refused").rglob("*.json"))
        # the leaderboard: every track of the method is a `scorer_error` row (nothing is scored, nothing is written)
        from harness_v3 import leaderboard as lb
        monkeypatch.setattr(lb, "ENTRY", tcopy / "ruler_v3" / "entry.py")
        monkeypatch.setattr(lb, "ROOT", tcopy)
        rr = lb.score_method(tmp_path / "res_lb", "reference", "suzuka", 0, False, 1, False)
        assert rr["score_rc"] == 9 and "RESIDUE REFUSED" in rr["error"]
        # false-positive controls (a)-(d) at unit level: a tool is not a residue
        assert [f for f in residue.find([tcopy / "methods_v2"]) if f[0] == orphan.pid]
        sh = subprocess.Popen(["sh", "-c", f"sleep 60 # {tcopy}/methods_v2/resm/policy.py"], stdin=subprocess.DEVNULL,
                              start_new_session=True)
        zp = subprocess.Popen([sys.executable, "-c", "pass"], start_new_session=True)
        try:
            zp.wait()
            _time.sleep(0.3)
            found = {f[0] for f in residue.find([tcopy / "methods_v2"])}
            assert sh.pid not in found                               # (b) a shell mentioning methods_v2
            assert os.getpid() not in found and os.getppid() not in found      # (c) the scorer's own ancestry
            assert zp.pid not in found                               # (d) a zombie (a child we have not reaped yet)
        finally:
            sh.kill()
            sh.wait()
    finally:
        orphan.kill()
        orphan.wait()
    assert [f for f in residue.find([tcopy / "methods_v2"]) if f[0] == orphan.pid] == []
    again = cli(tmp_path / "res_again")
    assert again.returncode == 0, again.stdout + again.stderr[-400:]
    assert sorted((tmp_path / "res_again").rglob("*.standard.json"))[0].read_bytes() == ref_std[0].read_bytes()
    # (a) a training that is running now: children of a live `train_audited` audit parent are not residue
    audit_dir = tcopy / "methods_v2" / "resm"
    parent = subprocess.Popen([sys.executable, "-B", "-c",
                               "import subprocess,sys,time;"
                               f"c=subprocess.Popen([sys.executable,'-B','{audit_dir}/policy.py']);time.sleep(30)",
                               "harness_v3.train_audited"], start_new_session=True, stdin=subprocess.DEVNULL)
    try:
        _time.sleep(1.5)
        assert [f for f in residue.find([tcopy / "methods_v2"]) if f[2].endswith("policy.py")] == []
    finally:
        os.killpg(parent.pid, 9)
        parent.wait()
    loops(2)


# ----------------------------------------------------------------------------------------------------- V2-S5
def _bench(mode, tmp, scope_root, threads="1", extra_env=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON") and k != "NUMBA_CACHE_DIR"}
    env["NUMBA_NUM_THREADS"] = threads
    env.update(extra_env or {})
    r = subprocess.run([sys.executable, "-I", "-B", str(ROOT / "ruler_v3" / "tests" / "bench_s5.py"), mode, str(tmp),
                        str(scope_root)], cwd=str(tmp), env=env, capture_output=True, text=True, timeout=1500)
    assert r.returncode == 0, r.stdout + r.stderr
    return json.loads(r.stdout.strip().splitlines()[-1])


def test_V2_S5_single_lap_compute_time(scope, tmp_path):
    inproc = _bench("inproc", tmp_path, scope)
    closed = _bench("closed", tmp_path, scope)
    cold = _bench("cold", tmp_path, scope, extra_env={"NUMBA_CACHE_DIR": str(tmp_path / "numba_cold")})
    print(f"S5 inproc  t_v1={inproc['t_v1']:.4f}s t_v2(D0)={inproc['t_v2_d0']:.4f}s t_v2(default)={inproc['t_v2']:.4f}s "
          f"steps v1/v2={inproc['n_steps_v1']}/{inproc['n_steps_v2']}")
    print(f"S5 closed  W_v1={closed['W_v1']:.3f}s W_v2={closed['W_v2']:.3f}s ratio={closed['W_v2'] / closed['W_v1']:.2f}")
    print(f"S5 cold    {cold['cold_s']:.2f}s (imports {cold['import_s']:.2f}s)")
    # the replays were real one-lap replays: no sim finished or went invalid early, both ran the same kind of lap
    assert inproc["state"] == {"v1": [False, True], "v2_d0": [False, True], "v2": [False, True]}
    assert inproc["n_steps_v1"] > 8000 and inproc["n_steps_v2"] > 8000
    assert inproc["numba_threads"] == 1 and closed["numba_threads"] == 1 and cold["numba_threads"] == 1
    # (a) in-process, one lap, median of 5 (Simulator.step only): ratio against frozen v1, absolute bound
    assert inproc["t_v2_d0"] / inproc["t_v1"] <= tolerances.TOL_S_RATIO
    assert (inproc["t_v2"] / inproc["n_steps_v2"]) / (inproc["t_v1"] / inproc["n_steps_v1"]) <= tolerances.TOL_S_RATIO
    assert inproc["t_v2_d0"] <= tolerances.TOL_S_ABS and inproc["t_v2"] <= tolerances.TOL_S_ABS
    # (b) closed loop: reference policy as subprocess, standard scoring, k = 0
    assert closed["W_v2"] / closed["W_v1"] <= tolerances.TOL_S_RATIO
    assert closed["W_v2"] <= tolerances.TOL_S_CL
    # (c) cold start: fresh process, empty numba cache
    assert cold["cold_s"] <= tolerances.TOL_S_COLD
    assert len(list((tmp_path / "numba_cold").iterdir())) > 0                   # the cache really was the empty dir


# ----------------------------------------------------------------------------------------------------- V2-S6
def _drive(sim, ctl):
    o = sim.obs()
    d, F, g = ctl.act(o)
    sim.step(d, F, g)


def _make(spec, shared_tracks):
    name, dist, share = spec
    tr = shared_tracks[share] if share is not None else trk.load_track(name)
    return simmod.Simulator(tr, None, dist, record=True), ReferenceController(name)


def _same(r1, r2):
    k1 = {k: v for k, v in r1.items() if k not in ("log", "log_cols")}
    k2 = {k: v for k, v in r2.items() if k not in ("log", "log_cols")}
    return k1 == k2 and r1["log_cols"] == r2["log_cols"] and r1["log"].shape == r2["log"].shape \
        and r1["log"].tobytes() == r2["log"].tobytes()


def test_V2_S6_simulators_are_independent(loops):
    cfg = dst.load_disturbance_cfg()
    d = [dst.sample_disturbance(s, cfg) for s in (101, 202, 303, 404, 505, 606)]
    specs = [("suzuka", d[0], None), ("monza", d[1], None), ("austin", None, None), ("spa", d[2], None),
             ("suzuka", d[3], 0),                   # shares the Track OBJECT of spec 0 (read-only data)
             ("budapest", d[4], None), ("norisring", None, None), ("suzuka", d[5], None)]
    shared = {0: trk.load_track("suzuka")}
    loops(len(specs) + 3)
    solo = []
    for sp in specs:                                # each simulator on its own, to the end
        s, c = _make(sp, shared)
        while not s.finished:
            _drive(s, c)
        solo.append(s.result())
    assert all(r["valid"] for r in solo)
    assert len({r["lap2"] for r in solo}) == len(solo)                           # eight different laps

    def interleaved(idx):
        sims = [_make(specs[i], shared) for i in idx]
        while not all(s.finished for s, _ in sims):
            for s, c in sims:
                if not s.finished:
                    _drive(s, c)
        return [s.result() for s, _ in sims]

    pair = interleaved([0, 1])                                                   # A, B, A, B ...
    assert _same(pair[0], solo[0]) and _same(pair[1], solo[1])
    pair_rev = interleaved([1, 0])                                               # opposite order
    assert _same(pair_rev[0], solo[1]) and _same(pair_rev[1], solo[0])
    eight = interleaved(list(range(8)))
    for i in range(8):
        assert _same(eight[i], solo[i])
    # a finished simulator is reusable through reset() without touching the others' results
    s, c = _make(specs[2], shared)
    while not s.finished:
        _drive(s, c)
    s.reset()
    c2 = ReferenceController("austin")
    while not s.finished:
        _drive(s, c2)
    assert _same(s.result(), solo[2])


# ----------------------------------------------------------------------------------------------------- V2-S7
def _check_invalid_record(line, rec_path, std_path, reason):
    assert line.startswith("RULER2 sha256=") and "| valid=False |" in line
    got, t = _t_of_line(line)
    assert got == reason
    rec, std = _load(rec_path), _load(std_path)
    assert rec["standard"]["valid"] is False and rec["standard"]["reason"] == reason
    assert rec["standard"]["t_cross"] == [None, None] and rec["standard"]["lap2"] is None
    assert rec["summary_line"] == line and std["standard"] == rec["standard"]
    assert round(rec["standard"]["t_violation"], 3) == t and rec["standard"]["resampled"] is None
    return rec, t


def test_V2_S7_invalid_standard_run_via_score_policy(scope, CTRL, tmp_path):
    rep = tmp_path / "fault.json"
    out = run_score(CTRL / "faulty.py", "suzuka", "faulty", scope, tmp_path / "res", k=2, seeds=[1, 2],
                    extra=["--mode", "delta_rate", "--at", "100", "--report", rep])
    f = _load(rep)
    rec, t = _check_invalid_record(out["line"], out["paths"]["json"], out["paths"]["standard"], "input_delta_rate")
    assert f["step"] == 100 and t == 2 and rec["standard"]["t_violation"] == f["t"]
    assert out["record"]["disturbance"]["ok"] == 0 and len(out["record"]["disturbance"]["runs"]) == 2
    assert all(r["reason"] == "input_delta_rate" and not r["valid"] for r in out["record"]["disturbance"]["runs"])
    assert out["paths"]["runs"].exists()                                         # the record exists even though invalid


def test_V2_S7_invalid_standard_run_gear_skip(scope, CTRL, tmp_path):
    """input_gear_skip version (two-gear jump while no shift is running)."""
    rep2 = tmp_path / "fault_gear.json"
    out2 = run_score(CTRL / "faulty.py", "suzuka", "faulty", scope, tmp_path / "res", k=2, seeds=[1, 2],
                     extra=["--mode", "gear_skip", "--at", "100", "--report", rep2])
    g = _load(rep2)
    rec2, t2 = _check_invalid_record(out2["line"], out2["paths"]["json"], out2["paths"]["standard"], "input_gear_skip")
    assert rec2["standard"]["t_violation"] == g["t"] and g["step"] >= 100 and t2 >= 2
    assert out2["record"]["disturbance"]["ok"] == 0


def test_V2_S7_invalid_standard_run_via_cli(scope, CTRL, tmp_path):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    r = subprocess.run([sys.executable, "-B", "-m", "ruler_v3.score", "--method", "faulty", "--track", "suzuka",
                        "--policy", str(CTRL / "faulty_delta_rate.py"), "--results-dir", str(tmp_path),
                        "--disturb", "2"], cwd=str(scope), env=env, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr
    lines = r.stdout.strip().splitlines()
    assert len(lines) == 2 and lines[1].startswith("JSON ")
    jpath = lines[1][5:]
    assert os.path.exists(jpath) and jpath.endswith(".json") and not jpath.endswith((".standard.json", ".runs.json"))
    rec, t = _check_invalid_record(lines[0], jpath, jpath[:-5] + ".standard.json", "input_delta_rate")
    assert t == 2 and rec["disturbance"]["K"] == 2 and rec["disturbance"]["ok"] == 0
    r2 = subprocess.run([sys.executable, "-B", "-m", "ruler_v3.score", "--method", "faulty", "--track", "suzuka",
                         "--policy", str(CTRL / "faulty_gear_skip.py"), "--results-dir", str(tmp_path),
                         "--disturb", "2"], cwd=str(scope), env=env, capture_output=True, text=True, timeout=300)
    assert r2.returncode == 0, r2.stderr
    l2 = r2.stdout.strip().splitlines()
    j2 = l2[1][5:]
    _check_invalid_record(l2[0], j2, j2[:-5] + ".standard.json", "input_gear_skip")
    assert j2 != jpath


def test_V2_S7_cli_rejects_bad_names(scope, tmp_path):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    bad = (["--method", "../evil", "--track", "suzuka"], ["--method", "ok", "--track", "no/such"],
           ["--method", "ok", "--track", "no_such_track"], ["--method", "a b", "--track", "suzuka"])
    results = []
    for args in bad:
        r = subprocess.run([sys.executable, "-B", "-m", "ruler_v3.score", *args, "--results-dir", str(tmp_path / "r")],
                           cwd=str(scope), env=env, capture_output=True, text=True, timeout=120)
        results.append(r.returncode)
    assert results == [2, 2, 2, 2]
    assert not (tmp_path / "r").exists() or not list((tmp_path / "r").rglob("*.json"))     # nothing was recorded
    with pytest.raises(ValueError):
        score.score_policy(scope / "ruler_v3" / "controllers" / "reference_policy.py", "suzuka", "../evil", k=0,
                           results_dir=tmp_path / "r2", integrity_root=scope)


# ----------------------------------------------------------------------------------------------------- V2-S9
def _tree_hashes(d):
    out = {}
    for dp, _, fs in os.walk(d):
        for f in fs:
            p = os.path.join(dp, f)
            out[p] = sha_file(p)
    return out


def test_V2_S9_results_dir_and_v1_archive(scope, REF, tmp_path, repo_root):
    snap = {}
    for ln in (repo_root / "report" / "v1_snapshot_g0.sha256").read_text().splitlines():
        h, pth = ln.split("  ", 1)
        snap[pth] = h
    v1_results = str(V1_ARCHIVE / "results")
    expected = {p: h for p, h in snap.items() if p.startswith(v1_results + "/")}
    assert len(expected) > 1000
    assert _tree_hashes(v1_results) == expected                              # the archive equals its G0 snapshot ...
    real_before = _tree_hashes(repo_root / "results_v3") if (repo_root / "results_v3").exists() else {}
    res = tmp_path / "res"
    first = run_score(REF, "monza", "reference", scope, res, k=2)
    files1 = _tree_hashes(res)
    second = run_score(REF, "monza", "reference", scope, res, k=2)
    files2 = _tree_hashes(res)
    assert _tree_hashes(v1_results) == expected                              # ... and still does after two scorings
    # results dir: only additions, old files byte-identical
    assert set(files1) < set(files2) and all(files2[p] == h for p, h in files1.items())
    assert first["record"]["run_id"] != second["record"]["run_id"] and len(files2) - len(files1) >= 3
    # the real results_v3/ was not written by a scoring with an explicit results dir; old bytes untouched
    real_after = _tree_hashes(repo_root / "results_v3") if (repo_root / "results_v3").exists() else {}
    rid = (first["record"]["run_id"], second["record"]["run_id"])
    assert not any(r in p for r in rid for p in real_after)
    assert all(real_after.get(p) == h for p, h in real_before.items())
    assert all(str(res) in str(p) for p in (first["paths"]["json"], second["paths"]["json"]))
