"""Freeze integrity: modified file / mode / planted .pyc / symlink / __pycache__ / new / missing are
each detected (on a temp copy of the tree), by the python API, by scripts/check_ruler.sh and by the scorer."""
import os
import shutil
import subprocess

import pytest

from ruler import ROOT, integrity, score
from ruler.tests.helpers import REFERENCE


@pytest.fixture()
def tree(tmp_path):
    t = tmp_path / "tree"
    t.mkdir()
    for d in ("ruler", "params", "data"):
        shutil.copytree(ROOT / d, t / d, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    text, viol = integrity.manifest_text(t)
    assert not viol
    (t / "RULER.sha256").write_text(text)
    return t


def test_clean_copy_is_ok_and_matches_manifest_format(tree):
    r = integrity.check(tree)
    assert r["status"] == "OK" and r["bad"] == []
    head = (tree / "RULER.sha256").read_text().splitlines()[0]
    assert head == f"{r['overall']}  OVERALL"


def test_unfrozen_when_no_manifest(tree):
    (tree / "RULER.sha256").unlink()
    assert integrity.check(tree)["status"] == "UNFROZEN"


def _bad(tree):
    r = integrity.check(tree)
    assert r["status"] == "MODIFIED"
    return r["bad"]


def test_modified_file_detected(tree):
    with open(tree / "params" / "gt3.yaml", "a") as f:
        f.write("\n# edit\n")
    assert _bad(tree) == ["params/gt3.yaml"]


def test_mode_change_detected(tree):
    os.chmod(tree / "ruler" / "sim.py", 0o755)
    assert _bad(tree) == ["ruler/sim.py"]


def test_new_and_missing_files_detected(tree):
    (tree / "data" / "extra.txt").write_text("x")
    (tree / "ruler" / "vehicle.py").unlink()
    assert sorted(_bad(tree)) == ["data/extra.txt(new)", "ruler/vehicle.py(missing)"]


def test_planted_pyc_detected(tree):
    (tree / "ruler" / "__pycache__").mkdir()
    (tree / "ruler" / "__pycache__" / "sim.cpython-312.pyc").write_bytes(b"\0")
    assert "ruler/__pycache__/sim.cpython-312.pyc(pyc)" in _bad(tree)
    shutil.rmtree(tree / "ruler" / "__pycache__")
    (tree / "ruler" / "stray.pyc").write_bytes(b"\0")
    assert _bad(tree) == ["ruler/stray.pyc(pyc)"]


def test_symlinks_detected(tree):
    os.symlink(tree / "ruler" / "sim.py", tree / "ruler" / "sim_link.py")
    assert "ruler/sim_link.py(symlink)" in _bad(tree)
    os.unlink(tree / "ruler" / "sim_link.py")
    os.symlink("/tmp", tree / "data" / "dirlink")
    assert _bad(tree) == ["data/dirlink(symlink)"]
    os.unlink(tree / "data" / "dirlink")
    assert integrity.check(tree)["status"] == "OK"


def test_symlink_replacing_a_file_with_identical_content_detected(tree):
    f = tree / "params" / "gt3.yaml"
    target = tree / "elsewhere.yaml"
    shutil.copy(f, target)
    f.unlink()
    os.symlink(target, f)          # same bytes through the link, hash would match
    assert "params/gt3.yaml(symlink)" in _bad(tree)


def test_check_script_and_freeze_refusal(tree):
    sh = ROOT / "scripts" / "check_ruler.sh"
    r = subprocess.run([str(sh), "--root", str(tree)], capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.startswith("RULER OK ")
    (tree / "ruler" / "x.pyc").write_bytes(b"\0")
    r = subprocess.run([str(sh), "--root", str(tree)], capture_output=True, text=True)
    assert r.returncode == 1 and r.stdout.startswith("RULER MODIFIED ") and "ruler/x.pyc(pyc)" in r.stdout
    r = subprocess.run([str(sh), "--root", str(tree), "--manifest"], capture_output=True, text=True)
    assert r.returncode == 1                                      # freeze refuses with violations
    (tree / "ruler" / "x.pyc").unlink()
    (tree / "ruler" / "sim.py").write_text("x = 1\n")
    r = subprocess.run([str(sh), "--root", str(tree)], capture_output=True, text=True)
    assert r.returncode == 1 and "ruler/sim.py" in r.stdout


def test_scorer_refuses_modified_tree_and_shows_computed_hash(tree, tmp_path):
    (tree / "ruler" / "stray.pyc").write_bytes(b"\0")
    with pytest.raises(score.IntegrityError) as e:
        score.score_policy(REFERENCE, "suzuka", "reference", k=0, results_dir=tmp_path / "r", integrity_root=tree)
    assert "ruler/stray.pyc(pyc)" in e.value.files
    (tree / "ruler" / "stray.pyc").unlink()
    out = score.score_policy(REFERENCE, "suzuka", "reference", k=0, results_dir=tmp_path / "r2",
                             integrity_root=tree)
    full = integrity.check(tree)["overall"]
    assert out["record"]["ruler_sha256"] == full[:12]            # computed hash, first 12 chars
    assert f"sha256={full[:12]} |" in out["line"]
    assert out["record"]["integrity"]["tampered"] is False


def test_real_tree_is_clean_of_bytecode_and_links():
    lines, viol = integrity.scan(ROOT)
    assert viol == [], viol


# ---------------------------------------------------------------- benign vs tampered bytecode
def _legit_pyc(src, mode=None):
    import importlib.util
    import py_compile
    cfile = importlib.util.cache_from_source(str(src))
    kw = {} if mode is None else {"invalidation_mode": mode}
    py_compile.compile(str(src), cfile=cfile, doraise=True, **kw)
    return cfile


def test_benign_pyc_accepted_and_not_hashed(tree):
    import py_compile
    before = integrity.check(tree)["overall"]
    c1 = _legit_pyc(tree / "ruler" / "params.py")
    c2 = _legit_pyc(tree / "ruler" / "sim.py", py_compile.PycInvalidationMode.CHECKED_HASH)
    
    r = integrity.check(tree)
    assert r["status"] == "OK" and r["bad"] == [] and r["overall"] == before
    assert os.path.exists(c1) and os.path.exists(c2)


def test_real_interpreter_written_pyc_is_benign(tree):
    """A pyc written by the real import system (as a plain `python -m ruler.score` does)."""
    import sys
    subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, %r); import ruler" % str(tree)],
                   check=True)
    pyc = tree / "ruler" / "__pycache__"
    assert pyc.is_dir() and any(pyc.iterdir())
    assert integrity.check(tree)["status"] == "OK"


def test_tampered_pyc_with_matching_header_rejected(tree):
    import importlib.util
    from importlib import _bootstrap_external as be
    src = tree / "ruler" / "params.py"
    good = _legit_pyc(src)
    st = os.stat(src)
    evil_src = src.read_bytes().replace(b"def load_params", b"def load_parAms", 1)   # same size
    assert len(evil_src) == st.st_size
    code = compile(evil_src, str(src), "exec", dont_inherit=True, optimize=-1)
    with open(good, "wb") as f:
        f.write(be._code_to_timestamp_pyc(code, int(st.st_mtime), st.st_size))   # header matches the source
    assert _bad(tree) == ["ruler/__pycache__/params.cpython-312.pyc(pyc)"]
    # same, hash-based header
    code2 = compile(evil_src, str(src), "exec", dont_inherit=True, optimize=-1)
    with open(good, "wb") as f:
        f.write(be._code_to_hash_pyc(code2, importlib.util.source_hash(src.read_bytes()), True))
    assert _bad(tree) == ["ruler/__pycache__/params.cpython-312.pyc(pyc)"]


def test_pyc_with_foreign_filename_stale_orphan_and_junk_rejected(tree):
    src = tree / "ruler" / "params.py"
    good = _legit_pyc(src)
    # stale: source touched after compilation
    os.utime(src, (os.stat(src).st_atime, os.stat(src).st_mtime + 5))
    assert _bad(tree) == ["ruler/__pycache__/params.cpython-312.pyc(pyc)"]
    os.unlink(good)
    # pyc whose co_filename points at a different file
    import py_compile
    cf = py_compile.compile(str(src), cfile=good, dfile="/somewhere/else.py", doraise=True)
    assert _bad(tree) == ["ruler/__pycache__/params.cpython-312.pyc(pyc)"]
    os.unlink(good)
    # orphan pyc (no source)
    legit = _legit_pyc(tree / "ruler" / "sim.py")
    orphan = os.path.join(os.path.dirname(legit), "ghost.cpython-312.pyc")
    shutil.copy(legit, orphan)
    assert _bad(tree) == ["ruler/__pycache__/ghost.cpython-312.pyc(pyc)"]
    os.unlink(orphan)
    assert integrity.check(tree)["status"] == "OK"
    # other files / wrong tag / opt level / nested dirs inside __pycache__
    d = os.path.dirname(legit)
    open(os.path.join(d, "notes.txt"), "w").write("x")
    shutil.copy(legit, os.path.join(d, "sim.cpython-399.pyc"))
    shutil.copy(legit, os.path.join(d, "sim.cpython-312.opt-1.pyc"))
    os.mkdir(os.path.join(d, "sub"))
    bad = _bad(tree)
    assert sorted(bad) == sorted(f"ruler/__pycache__/{n}(pyc)" for n in
                                 ("notes.txt", "sim.cpython-399.pyc", "sim.cpython-312.opt-1.pyc", "sub"))


def test_pyc_outside_pycache_rejected_even_if_legit(tree):
    legit = _legit_pyc(tree / "ruler" / "params.py")
    shutil.copy(legit, tree / "ruler" / "params.cpython-312.pyc")
    assert _bad(tree) == ["ruler/params.cpython-312.pyc(pyc)"]
