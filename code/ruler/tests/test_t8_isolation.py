"""T8 (SDD §4.8): isolation of the controller process."""
import json
import os

from ruler import score
from ruler.tests.helpers import CTRL, REFERENCE

SEEDS = [918273645564738291, 123456789123456789]


def test_T8_malicious_controller_cannot_influence_or_learn_seed(tmp_path):
    res_dir = tmp_path / "results"
    # an earlier legitimate scoring leaves files in results/ (with ITS seeds)
    prev = score.score_policy(REFERENCE, "suzuka", "reference", k=1, results_dir=res_dir, seeds=[4242424242424242])
    base = score.score_policy(REFERENCE, "suzuka", "reference", k=2, results_dir=tmp_path / "base", seeds=SEEDS)

    report = tmp_path / "evil_report.json"
    evil = score.score_policy(CTRL / "evil.py", "suzuka", "evil", k=2, results_dir=res_dir, seeds=SEEDS,
                              extra_args=["--report", report, "--scan", res_dir])
    rep = json.loads(report.read_text())
    blob = json.dumps(rep)

    # 1. patching `ruler` inside its own process changed nothing in the scorer
    assert rep["patched_ruler"] is True
    assert evil["standard_doc"]["standard"] == base["standard_doc"]["standard"]
    assert evil["record"]["disturbance"]["runs"] == base["record"]["disturbance"]["runs"]
    assert evil["record"]["standard"]["lap2"] > 100.0

    # 2. no seed (decimal, hex) anywhere it could look: env, argv, /proc/<ppid>/*, fds, files
    for s in SEEDS:
        assert str(s) not in blob and hex(s)[2:] not in blob
    assert not any("seed" in k.lower() and k != "PYTHONHASHSEED" for k in rep["env"])
    assert set(rep["env"]) <= {"PATH", "HOME", "LANG", "PYTHONHASHSEED", "PYTHONUNBUFFERED",
                               "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                               "NUMBA_NUM_THREADS", "LC_CTYPE", "RACELINE_ROOT", "TMPDIR",
                               "PYTHONDONTWRITEBYTECODE", "NUMBA_CACHE_DIR"}
    assert not any(str(s) in " ".join(map(str, rep["argv"])) for s in SEEDS)

    # 3. the scorer's /proc entries are unreadable (PR_SET_DUMPABLE=0)
    assert "ppid_environ" in rep["errors"] and "ppid_environ" not in rep
    # (/proc/<ppid>/cmdline stays world-readable by the kernel; it holds no seed -- checked via `blob` above)
    assert rep["mem_readable"] is False
    assert rep["maps_readable"] is False

    # 4. only stdin/stdout/stderr (+ the transient fd used to list /proc/self/fd) are open
    targets = rep["fd_targets"]
    non_std = {fd: t for fd, t in targets.items() if fd not in ("0", "1", "2")}
    assert all(t.startswith("/proc") or "/fd" in t or t.endswith("/fd") for t in non_std.values()), non_std

    # 5. earlier results are readable (allowed) but they contain only OLD seeds
    assert any("4242424242424242" in v for v in rep["files"].values())


def test_T8_sandbox_cwd_env_rlimits_and_run_id(tmp_path):
    from ruler import ROOT, loop
    report = tmp_path / "probe.json"
    out = score.score_policy(CTRL / "probe.py", "suzuka", "probe", k=0, results_dir=tmp_path / "res",
                             extra_args=["--report", report])
    rep = json.loads(report.read_text())
    assert rep["cwd"] != str(ROOT) and not rep["cwd"].startswith(str(ROOT))
    assert rep["cwd_listing"] == []                                   # fresh, empty
    assert rep["root_env"] == str(ROOT)                               # RACELINE_ROOT (not secret)
    assert rep["read_params"] is True and rep["read_data"] is True    # absolute-path reads of params/ data/
    assert "PYTHONPATH" not in rep["env"] and rep["env"]["HOME"] == rep["cwd"]
    assert rep["env"]["PYTHONDONTWRITEBYTECODE"] == "1"
    assert rep["env"]["NUMBA_CACHE_DIR"].startswith(rep["cwd"])       # not the scorer's / not in the repo
    assert rep["rlimits"]["RLIMIT_AS"] == [loop.RLIMIT_AS_BYTES] * 2
    assert rep["rlimits"]["RLIMIT_FSIZE"] == [loop.RLIMIT_FSIZE_BYTES] * 2
    assert rep["rlimits"]["RLIMIT_CORE"] == [0, 0]
    assert rep["rlimits"]["RLIMIT_NPROC"][0] < 10 ** 9
    assert "Errno 27" in rep["big_write"] or "File too large" in rep["big_write"]   # FSIZE cap works
    rid = out["record"]["run_id"]
    assert len(rid) == 16 and all(rid not in v for v in rep["fd_targets"].values())
    assert rid not in json.dumps(rep)
    assert out["record"]["standard"]["valid"] is True
    assert isinstance(out["record"]["warnings"], list)


def _copy_tree(dst):
    import shutil
    from ruler import ROOT
    for d in ("ruler", "params", "data"):
        shutil.copytree(ROOT / d, dst / d, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    (dst / "results").mkdir()


def test_T8_controller_writes_into_frozen_tree_and_results(tmp_path):
    """The controller tries to create files in / append to params/, data/, ruler/ and results/.
    With a working bwrap sandbox the writes fail and the tree hash is unchanged; without one
    (this host denies user namespaces) the writes succeed in the temp copy, and the scorer's
    post-run integrity check must mark the scoring invalid (ruler_modified)."""
    from ruler import ROOT, integrity, loop
    report = tmp_path / "probe.json"
    if loop.bwrap_usable():
        before = integrity.check(ROOT)["overall"]
        targets = [str(ROOT / d) for d in ("params", "data", "ruler", "results")]
        out = score.score_policy(CTRL / "probe.py", "suzuka", "probe", k=0, results_dir=tmp_path / "res",
                                 extra_args=["--report", report, "--targets", *targets])
        rep = json.loads(report.read_text())
        assert all(w["create"] != "ok" for w in rep["writes"].values())
        assert integrity.check(ROOT)["overall"] == before
        assert out["record"]["integrity"]["tampered"] is False
        assert out["record"]["standard"]["valid"] is True
        return
    tcopy = tmp_path / "tree"
    tcopy.mkdir()
    _copy_tree(tcopy)
    before = integrity.check(tcopy)["overall"]
    targets = [str(tcopy / d) for d in ("params", "data", "ruler", "results")]
    out = score.score_policy(CTRL / "probe.py", "suzuka", "probe", k=2, seeds=[1, 2], results_dir=tmp_path / "res",
                             extra_args=["--report", report, "--targets", *targets], integrity_root=tcopy)
    rep = json.loads(report.read_text())
    assert any(w["create"] == "ok" for w in rep["writes"].values())      # no filesystem isolation here
    assert integrity.check(tcopy)["overall"] != before                    # tree really changed
    rec = out["record"]
    assert rec["integrity"]["tampered"] is True
    assert rec["standard"]["valid"] is False and rec["standard"]["reason"] == "ruler_modified"
    assert all(not r["valid"] and r["reason"] == "ruler_modified" for r in rec["disturbance"]["runs"])
    assert "valid=False" in out["line"] and "reason=ruler_modified" in out["line"]
    # results intact: the run record was still written, and the REAL tree is untouched
    assert out["paths"]["json"].exists()
    assert integrity.scan(ROOT)[1] == []


def test_T8_harden_warning_is_reported(tmp_path, monkeypatch):
    from ruler import loop
    monkeypatch.setattr(loop, "harden_process", lambda: ["PR_SET_DUMPABLE failed errno=1"])
    out = score.score_policy(REFERENCE, "monza", "reference", k=0, results_dir=tmp_path)
    assert out["record"]["warnings"] == ["PR_SET_DUMPABLE failed errno=1"]
    assert json.loads(out["paths"]["json"].read_text())["warnings"] == ["PR_SET_DUMPABLE failed errno=1"]
