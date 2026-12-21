"""Isolated trusted processes + environment fingerprint (ruler/README.md "Isolated trusted processes").
Nothing here touches the real home: HOME / PYTHONUSERBASE point into tmp_path."""
import json
import os
import shutil
import subprocess
import sys

from ruler import ROOT, integrity

PYVER = f"python{sys.version_info.major}.{sys.version_info.minor}"


def _env(tmp_path, **extra):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("PYTHON") and k not in ("NUMBA_CACHE_DIR",)}
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    env.update(HOME=str(home), PYTHONUSERBASE=str(tmp_path / "ub"), **extra)
    return env


def _score(cwd, tmp_path, env, entry_args=("-B", "-m", "ruler.score")):
    r = subprocess.run([sys.executable, *entry_args, "--method", "reference", "--track", "suzuka",
                        "--disturb", "0", "--results-dir", str(tmp_path / "res")],
                       cwd=cwd, env=env, capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stdout + r.stderr
    path = r.stdout.strip().splitlines()[-1]
    assert path.startswith("JSON ")
    return json.loads(open(path[5:]).read())


def test_scorer_reexecs_isolated_and_user_site_is_not_run(tmp_path):
    """Started WITHOUT -I (only the launcher stage), the scorer ends up isolated, and a
    usercustomize.py in the (fake) user site runs in no process but that first launcher stage."""
    usite = tmp_path / "ub" / "lib" / PYVER / "site-packages"
    usite.mkdir(parents=True)
    marker = tmp_path / "marker.txt"
    (usite / "usercustomize.py").write_text(
        "import os, sys\n"
        f"open({str(marker)!r}, 'a').write(f'{{os.getpid()}} isolated={{sys.flags.isolated}} "
        "no_user_site={sys.flags.no_user_site}\\n')\n")
    # the trap is live for an ordinary (non -I) interpreter ...
    subprocess.run([sys.executable, "-c", "pass"], env=_env(tmp_path), check=True)
    assert marker.read_text().count("no_user_site=0") == 1
    marker.unlink()
    rec = _score(ROOT, tmp_path, _env(tmp_path))
    assert rec["isolated"] is True
    assert rec["standard"]["valid"] is True
    # ... and ran exactly once more: in the launcher stage before the re-exec; never in the isolated
    # scorer nor in the controller subprocess (-s).
    lines = marker.read_text().splitlines()
    assert len(lines) == 1 and "isolated=0 no_user_site=0" in lines[0], lines
    # -I from the start: never
    marker.unlink()
    subprocess.run([sys.executable, "-I", "-B", "-c", "pass"], env=_env(tmp_path), check=True)
    assert not marker.exists()


def test_stray_modules_in_cwd_and_repo_root_are_not_imported(tmp_path):
    """Files dropped at the repo root (outside the hash scope) and in the cwd: not imported by the
    scorer, neither before nor after its re-exec, nor by the reference controller."""
    tree = tmp_path / "tree"
    tree.mkdir()
    for d in ("ruler", "params", "data", "harness", "methods"):
        shutil.copytree(ROOT / d, tree / d, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    marker = tmp_path / "marker.txt"
    trap = f"open({str(marker)!r}, 'a').write(__name__ + '\\n')\n"
    for name in ("numpy", "scipy", "yaml", "sitecustomize", "usercustomize", "numba"):
        (tree / f"{name}.py").write_text(trap)
    rec = _score(tree, tmp_path, _env(tmp_path))                       # cwd = tree, started without -I
    assert rec["isolated"] is True and rec["standard"]["valid"] is True
    assert not marker.exists(), marker.read_text()
    rec = _score(tree, tmp_path, _env(tmp_path),                       # started isolated, by entry script
                 entry_args=("-I", "-B", str(tree / "ruler" / "entry.py"), "ruler.score"))
    assert not marker.exists()
    assert rec["isolated"] is True


def test_entry_script_requires_isolation_and_known_module(tmp_path):
    e = str(ROOT / "ruler" / "entry.py")
    r = subprocess.run([sys.executable, "-I", "-B", e, "os"], capture_output=True, text=True)
    assert r.returncode == 2
    r = subprocess.run([sys.executable, "-B", e, "ruler.score"], capture_output=True, text=True)
    assert r.returncode == 2


def test_env_fingerprint_stable_and_complete():
    a = integrity.env_fingerprint()
    b = integrity.env_fingerprint()
    assert a == b and len(a["sha256"]) == 64
    assert a["interpreter"]["path"] == sys.executable and len(a["interpreter"]["sha256"]) == 64
    assert a["distributions"] and all(len(x) == 2 for x in a["distributions"])
    # a different process (CLI, isolated) computes the same digest as the scorer's in-process call
    cmd = [sys.executable, "-I", "-B", str(ROOT / "ruler" / "integrity.py"), "env-fingerprint"]
    c = json.loads(subprocess.run(cmd, capture_output=True, text=True, check=True).stdout)
    d = json.loads(subprocess.run(cmd, capture_output=True, text=True, check=True).stdout)
    assert c == d and c["sha256"] == a["sha256"]


def test_env_fingerprint_sees_startup_files(tmp_path, monkeypatch):
    d = tmp_path / "sp"
    d.mkdir()
    monkeypatch.syspath_prepend(str(d))
    fp0 = integrity.env_fingerprint()
    (d / "evil.pth").write_text("# x\n")
    fp1 = integrity.env_fingerprint()
    assert fp1["sha256"] != fp0["sha256"]
    assert any(f["path"].endswith("evil.pth") for f in fp1["startup_files"])
    (d / "sitecustomize.py").write_text("x = 1\n")
    assert integrity.env_fingerprint()["sha256"] != fp1["sha256"]
