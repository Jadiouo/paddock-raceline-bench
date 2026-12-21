"""V2-S2 (freeze integrity, 13 cells) and V2-S3 (-I isolation, user site, env fingerprint) -- SDD_v2 T.6, T.0.10.

Everything that modifies, plants or freezes anything runs on a TEMPORARY COPY of the frozen scope
(ruler_v3/ params_v3/ data_v3/ harness_v3/ + scripts/); the real tree is only read (V2-S2(7)(9)) or scored from
(V2-S3, which needs an isolated tree only for the stray-module check).
"""
import hashlib
import importlib.util
import json
import os
import py_compile
import re
import shutil
import subprocess
import sys
from importlib import _bootstrap_external as be
from pathlib import Path

import pytest

from ruler_v3 import ROOT, integrity, score

SCOPE = ("ruler_v3", "params_v3", "data_v3", "harness_v3", "ruler_v2")      # v3: plus the frozen ruler_v2 tree (integrity.SCOPE)
REFERENCE = ROOT / "ruler_v3" / "controllers" / "reference_policy.py"
MANIFEST = "RULER_V3.sha256"
CHECK_SH = ROOT / "scripts" / "check_ruler_v3.sh"
FREEZE_SH = ROOT / "scripts" / "freeze_ruler_v3.sh"
TAG = sys.implementation.cache_tag
PYVER = f"python{sys.version_info.major}.{sys.version_info.minor}"
IGN = shutil.ignore_patterns("__pycache__", "*.pyc")
GOOD_QUOTE = "G1-APPROVED 2026-10-20 approved by the integrity test"      # v3 freeze script: fixed approval-text format (exit 66 otherwise)


# ----------------------------------------------------------------------------------------- fixtures / helpers
def copy_scope(dst):
    dst.mkdir(parents=True, exist_ok=True)
    for d in SCOPE:
        shutil.copytree(ROOT / d, dst / d, ignore=IGN)


@pytest.fixture()
def tree(tmp_path):
    """Unfrozen temporary copy of the scope (no manifest)."""
    t = tmp_path / "tree"
    copy_scope(t)
    return t


@pytest.fixture()
def frozen(tree):
    """Same copy, frozen with the low-level primitive (T.0.10(5): never via the freeze script)."""
    integrity.write_manifest(tree)
    return tree


def run_check(*args, root=None):
    cmd = [str(CHECK_SH)] + (["--root", str(root)] if root is not None else []) + list(args)
    return subprocess.run(cmd, capture_output=True, text=True, timeout=120)


def bad_of(root):
    r = integrity.check(root)
    assert r["status"] == "MODIFIED"
    return r["bad"]


def legit_pyc(src, mode=None):
    cfile = importlib.util.cache_from_source(str(src))
    kw = {} if mode is None else {"invalidation_mode": mode}
    py_compile.compile(str(src), cfile=cfile, doraise=True, **kw)
    return cfile


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ----------------------------------------------------------------------------------------- V2-S2 cases
def case_01_clean_copy_ok_and_manifest_format(root, tmp):
    h = integrity.write_manifest(root)
    r = integrity.check(root)
    assert r["status"] == "OK" and r["bad"] == [] and r["overall"] == h
    lines = (root / MANIFEST).read_text().splitlines()
    assert lines[0] == f"{h}  OVERALL"
    body = lines[1:]
    assert len(body) > 100
    assert all(re.fullmatch(r"[0-9a-f]{64} [0-7]{4} \S+", ln) for ln in body)
    paths = [ln.split(" ", 2)[2] for ln in body]
    assert paths == sorted(paths, key=lambda p: p.encode())              # sorted bytewise
    assert hashlib.sha256(("".join(ln + "\n" for ln in body)).encode()).hexdigest() == h
    assert all(p.split("/")[0] in SCOPE for p in paths)
    assert {"ruler_v3/tests/tolerances.py", "ruler_v3/tests/oracle.py", "ruler_v3/tests/pytest.ini",
            "ruler_v3/tests/collect_manifest.json", "params_v3/gt3.yaml"} <= set(paths)
    c = run_check(root=root)
    assert c.returncode == 0 and c.stdout.strip() == f"RULER OK {h}"


def case_02_no_manifest_is_unfrozen(root, tmp):
    assert not (root / MANIFEST).exists()
    assert integrity.check(root)["status"] == "UNFROZEN"
    c = run_check(root=root)
    assert c.returncode == 2 and c.stdout.startswith("RULER UNFROZEN")
    before = sorted(str(p.relative_to(root)) for p in root.rglob("*"))
    k = run_check("--candidate", root=root)
    assert k.returncode == 0 and re.fullmatch(r"RULER CANDIDATE [0-9a-f]{64}", k.stdout.strip())
    assert not (root / MANIFEST).exists()                                 # --candidate writes nothing
    assert sorted(str(p.relative_to(root)) for p in root.rglob("*")) == before


def case_03_modified_mode_new_missing(root, tmp):
    integrity.write_manifest(root)
    with open(root / "params_v3" / "gt3.yaml", "a") as f:
        f.write("\n# edit\n")
    assert bad_of(root) == ["params_v3/gt3.yaml"]
    c = run_check(root=root)
    assert c.returncode == 1 and c.stdout.strip() == "RULER MODIFIED params_v3/gt3.yaml"
    integrity.write_manifest(root)
    mode0 = os.stat(root / "ruler_v3" / "sim.py").st_mode & 0o777
    os.chmod(root / "ruler_v3" / "sim.py", 0o755)                         # mode change only
    assert bad_of(root) == ["ruler_v3/sim.py"]
    os.chmod(root / "ruler_v3" / "sim.py", mode0)
    assert integrity.check(root)["status"] == "OK"
    (root / "data_v3" / "extra.txt").write_text("x")                      # new file
    (root / "harness_v3" / "limits.py").unlink()                          # deleted file
    assert bad_of(root) == ["data_v3/extra.txt(new)", "harness_v3/limits.py(missing)"]
    c = run_check(root=root)
    assert c.returncode == 1 and "harness_v3/limits.py(missing)" in c.stdout and "data_v3/extra.txt(new)" in c.stdout


def case_04_planted_bytecode(root, tmp):
    integrity.write_manifest(root)
    sim = root / "ruler_v3" / "sim.py"
    pc = root / "ruler_v3" / "__pycache__"
    # inside __pycache__, junk bytes
    pc.mkdir()
    (pc / f"sim.{TAG}.pyc").write_bytes(b"\0")
    assert bad_of(root) == [f"ruler_v3/__pycache__/sim.{TAG}.pyc(pyc)"]
    shutil.rmtree(pc)
    # outside __pycache__ (stray; and a legitimate one moved out)
    (root / "ruler_v3" / "stray.pyc").write_bytes(b"\0")
    assert bad_of(root) == ["ruler_v3/stray.pyc(pyc)"]
    (root / "ruler_v3" / "stray.pyc").unlink()
    good = legit_pyc(root / "ruler_v3" / "params.py")
    shutil.copy(good, root / "ruler_v3" / f"params.{TAG}.pyc")
    assert bad_of(root) == [f"ruler_v3/params.{TAG}.pyc(pyc)"]
    (root / "ruler_v3" / f"params.{TAG}.pyc").unlink()
    assert integrity.check(root)["status"] == "OK"                        # the legitimate one inside is benign
    # orphan (no source)
    orphan = Path(good).parent / f"ghost.{TAG}.pyc"
    shutil.copy(good, orphan)
    assert bad_of(root) == [f"ruler_v3/__pycache__/ghost.{TAG}.pyc(pyc)"]
    orphan.unlink()
    # stale: the source is touched after compilation
    st = os.stat(root / "ruler_v3" / "params.py")
    os.utime(root / "ruler_v3" / "params.py", (st.st_atime, st.st_mtime + 5))
    assert bad_of(root) == [f"ruler_v3/__pycache__/params.{TAG}.pyc(pyc)"]
    os.utime(root / "ruler_v3" / "params.py", (st.st_atime, st.st_mtime))
    assert integrity.check(root)["status"] == "OK"
    # wrong cache tag, optimisation level, notes file, nested dir
    d = Path(good).parent
    shutil.copy(good, d / "params.cpython-399.pyc")
    shutil.copy(good, d / f"params.{TAG}.opt-1.pyc")
    (d / "notes.txt").write_text("x")
    (d / "sub").mkdir()
    assert sorted(bad_of(root)) == sorted(f"ruler_v3/__pycache__/{n}(pyc)" for n in
                                          ("params.cpython-399.pyc", f"params.{TAG}.opt-1.pyc", "notes.txt", "sub"))
    for n in ("params.cpython-399.pyc", f"params.{TAG}.opt-1.pyc", "notes.txt"):
        (d / n).unlink()
    (d / "sub").rmdir()
    assert integrity.check(root)["status"] == "OK"
    # tampered code whose header matches the source (same size, same mtime): timestamp and hash based
    src = root / "ruler_v3" / "params.py"
    stt = os.stat(src)
    evil = src.read_bytes().replace(b"def load_params", b"def load_parAms", 1)
    assert len(evil) == stt.st_size
    code = compile(evil, str(src), "exec", dont_inherit=True, optimize=-1)
    with open(good, "wb") as f:
        f.write(be._code_to_timestamp_pyc(code, int(stt.st_mtime), stt.st_size))
    assert bad_of(root) == [f"ruler_v3/__pycache__/params.{TAG}.pyc(pyc)"]
    with open(good, "wb") as f:
        f.write(be._code_to_hash_pyc(code, importlib.util.source_hash(src.read_bytes()), True))
    assert bad_of(root) == [f"ruler_v3/__pycache__/params.{TAG}.pyc(pyc)"]
    # co_filename pointing elsewhere
    os.unlink(good)
    py_compile.compile(str(src), cfile=good, dfile="/somewhere/else.py", doraise=True)
    assert bad_of(root) == [f"ruler_v3/__pycache__/params.{TAG}.pyc(pyc)"]
    c = run_check(root=root)
    assert c.returncode == 1 and f"ruler_v3/__pycache__/params.{TAG}.pyc(pyc)" in c.stdout


def case_05_symlinks(root, tmp):
    integrity.write_manifest(root)
    os.symlink(root / "ruler_v3" / "sim.py", root / "ruler_v3" / "sim_link.py")          # new file link
    assert bad_of(root) == ["ruler_v3/sim_link.py(symlink)"]
    os.unlink(root / "ruler_v3" / "sim_link.py")
    os.symlink("/tmp", root / "data_v3" / "dirlink")                                       # directory link
    assert bad_of(root) == ["data_v3/dirlink(symlink)"]
    os.unlink(root / "data_v3" / "dirlink")
    assert integrity.check(root)["status"] == "OK"
    f = root / "params_v3" / "gt3.yaml"                                                    # same bytes through a link
    target = tmp / "elsewhere.yaml"
    shutil.copy(f, target)
    f.unlink()
    os.symlink(target, f)
    assert "params_v3/gt3.yaml(symlink)" in bad_of(root)
    c = run_check(root=root)
    assert c.returncode == 1 and "params_v3/gt3.yaml(symlink)" in c.stdout
    os.unlink(f)
    shutil.copy(target, f)
    assert integrity.check(root)["status"] == "OK"
    moved = tmp / "harness_moved"                                                          # a whole scope dir as a link
    shutil.move(str(root / "harness_v3"), str(moved))
    os.symlink(moved, root / "harness_v3")
    assert "harness_v3(symlink)" in bad_of(root)


def case_06_benign_pyc_accepted_and_not_hashed(root, tmp):
    h = integrity.write_manifest(root)
    c1 = legit_pyc(root / "ruler_v3" / "params.py")
    c2 = legit_pyc(root / "ruler_v3" / "sim.py", py_compile.PycInvalidationMode.CHECKED_HASH)
    r = integrity.check(root)
    assert r["status"] == "OK" and r["bad"] == [] and r["overall"] == h
    assert os.path.exists(c1) and os.path.exists(c2)
    assert integrity.candidate(root)["overall"] == h
    # a pyc written by the real import system (as `python -m ruler_v3.score` without -B would)
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
    subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, {str(root)!r}); import ruler_v3.params"],
                   check=True, env=env, cwd=str(tmp))
    pycs = list((root / "ruler_v3" / "__pycache__").iterdir())
    assert any(p.name.startswith("params.") for p in pycs) and any(p.name.startswith("__init__.") for p in pycs)
    r = integrity.check(root)
    assert r["status"] == "OK" and r["overall"] == h
    c = run_check(root=root)
    assert c.returncode == 0 and c.stdout.strip() == f"RULER OK {h}"


def case_07_scripts_on_real_tree_and_on_a_copy(root, tmp):
    # --- the REAL tree, read-only: the two states of T.0.10 (both branches carry assertions)
    mf = ROOT / MANIFEST
    rec = ROOT / "report" / "freeze_record_v3.txt"
    rec_before = rec.read_bytes() if rec.exists() else None
    was_frozen = mf.exists()
    c = run_check()
    if was_frozen:
        assert c.returncode == 0 and re.fullmatch(r"RULER OK [0-9a-f]{64}", c.stdout.strip())
        assert c.stdout.split()[2] in (rec.read_text() if rec.exists() else "")
    else:
        assert c.returncode == 2 and c.stdout.splitlines()[0].startswith("RULER UNFROZEN")
    f = subprocess.run([str(FREEZE_SH)], capture_output=True, text=True, timeout=120)       # no authorisation flag
    assert f.returncode != 0 and f.stdout == "" and "--human-g1-approved" in f.stderr
    f = subprocess.run([str(FREEZE_SH), "--human-g1-approved", ""], capture_output=True, text=True, timeout=120)
    assert f.returncode != 0 and f.stdout == ""
    assert mf.exists() == was_frozen                                                          # nothing created / removed
    assert (rec.read_bytes() if rec.exists() else None) == rec_before
    assert not (ROOT / "RULER_V3.sha256.tmp").exists()
    # --- a COPY that has the scripts: the whole freeze path (the human-gated wrapper, run in the copy only)
    shutil.copytree(ROOT / "scripts", root / "scripts", ignore=IGN)
    (root / "report").mkdir()
    os.symlink(ROOT / ".venv", root / ".venv")
    cs, fs = root / "scripts" / "check_ruler_v3.sh", root / "scripts" / "freeze_ruler_v3.sh"
    u = subprocess.run([str(cs)], capture_output=True, text=True, timeout=120)
    assert u.returncode == 2 and u.stdout.splitlines()[0].startswith("RULER UNFROZEN")
    r1 = subprocess.run([str(fs)], capture_output=True, text=True, timeout=120)
    assert r1.returncode == 64 and not (root / MANIFEST).exists() and not (root / "report" / "freeze_record_v3.txt").exists()
    r2 = subprocess.run([str(fs), "--human-g1-approved", ""], capture_output=True, text=True, timeout=120)
    assert r2.returncode == 64 and not (root / MANIFEST).exists()
    r3 = subprocess.run([str(fs), "--human-g1-approved", GOOD_QUOTE], capture_output=True, text=True, timeout=300)
    assert r3.returncode == 0, r3.stdout + r3.stderr
    h = (root / MANIFEST).read_text().splitlines()[0].split()[0]
    assert r3.stdout.strip().splitlines()[-1] == f"RULER OK {h}"
    assert re.fullmatch(rf"RULER_V3 {h} {re.escape(GOOD_QUOTE)} \S+", (root / "report" / "freeze_record_v3.txt").read_text().strip())
    before = (root / MANIFEST).read_bytes()
    r4 = subprocess.run([str(fs), "--human-g1-approved", GOOD_QUOTE], capture_output=True, text=True, timeout=120)
    assert r4.returncode == 65 and (root / MANIFEST).read_bytes() == before                 # never overwrites
    ok = subprocess.run([str(cs)], capture_output=True, text=True, timeout=120)
    assert ok.returncode == 0 and ok.stdout.strip() == f"RULER OK {h}"


def case_08_scorer_refuses_tampered_tree_and_shows_computed_hash(root, tmp):
    integrity.write_manifest(root)
    (root / "ruler_v3" / "stray.pyc").write_bytes(b"\0")
    with pytest.raises(score.IntegrityError) as e:
        score.score_policy(REFERENCE, "suzuka", "reference", k=0, results_dir=tmp / "r", integrity_root=root)
    assert "ruler_v3/stray.pyc(pyc)" in e.value.files and str(e.value).startswith("RULER_V3 MODIFIED ")
    assert not (tmp / "r").exists() or not any((tmp / "r").rglob("*.json"))                  # nothing recorded
    (root / "ruler_v3" / "stray.pyc").unlink()
    out = score.score_policy(REFERENCE, "suzuka", "reference", k=0, results_dir=tmp / "r2", integrity_root=root)
    full = integrity.check(root)["overall"]
    assert out["record"]["ruler_sha256"] == full and out["record"]["ruler_status"] == "FROZEN"
    assert f"sha256={full[:12]} |" in out["line"]                                            # computed hash, first 12
    assert out["record"]["integrity"]["tampered"] is False and out["record"]["standard"]["valid"] is True
    (root / MANIFEST).unlink()                                                               # unfrozen: candidate hash
    out = score.score_policy(REFERENCE, "suzuka", "reference", k=0, results_dir=tmp / "r3", integrity_root=root)
    cand = integrity.candidate(root)["overall"]
    assert f"sha256=unfrozen:{cand[:12]} |" in out["line"] and out["record"]["ruler_status"] == "UNFROZEN"


def case_09_real_tree_has_no_bytecode_or_links(root, tmp):
    lines, viol = integrity.scan(ROOT)
    assert viol == [], viol
    r = subprocess.run([sys.executable, "-I", "-B", str(ROOT / "ruler_v3" / "entry.py"), "integrity", "--candidate"],
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0 and re.fullmatch(r"RULER CANDIDATE [0-9a-f]{64}", r.stdout.strip()), r.stdout + r.stderr
    lst = subprocess.run([sys.executable, "-I", "-B", str(ROOT / "ruler_v3" / "entry.py"), "integrity", "--candidate",
                          "--list"], capture_output=True, text=True, timeout=120)
    rows = lst.stdout.splitlines()
    assert lst.returncode == 0 and rows and not any("OVERALL" in ln for ln in rows)
    assert all(re.fullmatch(r"[0-9a-f]{64} [0-7]{4} \S+", ln) for ln in rows)
    # no planted symlink anywhere in the scope, checked independently of the integrity module
    bad = [p for d in SCOPE for p in (ROOT / d).rglob("*") if p.is_symlink()]
    assert bad == []


def case_10_tests_oracle_tolerances_mutants_frozen_v1_are_covered(root, tmp, loops):
    integrity.write_manifest(root)
    tdir = root / "ruler_v3" / "tests"
    targets = [tdir / "tolerances.py", tdir / "oracle.py", tdir / "pytest.ini", tdir / "collect_manifest.json",
               tdir / "conftest.py", tdir / "mutants" / "mutants.json"]
    targets += sorted(tdir.glob("test_*.py"))
    targets += sorted(p for p in (tdir / "frozen_v1").rglob("*") if p.is_file()) if (tdir / "frozen_v1").is_dir() else []
    loops(len(targets) + 2)
    for t in targets:
        orig = t.read_bytes()
        t.write_bytes(orig + b"\n# relaxed\n")
        assert bad_of(root) == [str(t.relative_to(root))]
        t.write_bytes(orig)
        assert integrity.check(root)["status"] == "OK"
    new_frozen = tdir / "frozen_v1" / "planted.py"                      # a new file in frozen_v1/ is covered too
    new_frozen.parent.mkdir(exist_ok=True)
    new_frozen.write_text("x = 1\n")
    assert bad_of(root) == ["ruler_v3/tests/frozen_v1/planted.py(new)"]
    new_frozen.unlink()
    (tdir / "test_zz_new.py").write_text("def test_x():\n    assert True\n")
    assert bad_of(root) == ["ruler_v3/tests/test_zz_new.py(new)"]
    c = run_check(root=root)
    assert c.returncode == 1 and "ruler_v3/tests/test_zz_new.py(new)" in c.stdout


def case_11_track_data_files_are_covered(root, tmp, loops):
    integrity.write_manifest(root)
    tracks = sorted(p for p in (root / "data_v3" / "tracks").iterdir() if p.is_dir())
    assert len(tracks) == 25
    loops(2 * len(tracks))
    for t in tracks:
        for name in ("raw.csv", "processed.npz"):
            f = t / name
            orig = f.read_bytes()
            f.write_bytes(orig + b"0")
            assert bad_of(root) == [f"data_v3/tracks/{t.name}/{name}"]
            f.write_bytes(orig)
    assert integrity.check(root)["status"] == "OK"


def case_12_symlink_or_pyc_planted_in_tests_dir(root, tmp):
    integrity.write_manifest(root)
    tdir = root / "ruler_v3" / "tests"
    os.symlink(tdir / "oracle.py", tdir / "oracle_link.py")
    assert bad_of(root) == ["ruler_v3/tests/oracle_link.py(symlink)"]
    os.unlink(tdir / "oracle_link.py")
    (tdir / "stray.pyc").write_bytes(b"\0")
    assert bad_of(root) == ["ruler_v3/tests/stray.pyc(pyc)"]
    (tdir / "stray.pyc").unlink()
    (tdir / "__pycache__").mkdir()
    (tdir / "__pycache__" / f"oracle.{TAG}.pyc").write_bytes(b"junk")
    assert bad_of(root) == [f"ruler_v3/tests/__pycache__/oracle.{TAG}.pyc(pyc)"]
    shutil.rmtree(tdir / "__pycache__")
    os.symlink("/tmp", tdir / "mutants_link")
    assert bad_of(root) == ["ruler_v3/tests/mutants_link(symlink)"]
    os.unlink(tdir / "mutants_link")
    legit_pyc(tdir / "tolerances.py")                                    # the interpreter's own pyc stays benign
    assert integrity.check(root)["status"] == "OK"
    os.symlink(tdir / "mutants", tdir / "mutants_alias")                 # link to a directory inside the scope
    c = run_check(root=root)
    assert c.returncode == 1 and "ruler_v3/tests/mutants_alias(symlink)" in c.stdout


def case_13_candidate_hash_equals_frozen_hash(root, tmp):
    k = run_check("--candidate", root=root)
    cand = k.stdout.split()[-1]
    assert k.returncode == 0 and k.stdout.startswith("RULER CANDIDATE ") and len(cand) == 64
    assert integrity.candidate(root)["overall"] == cand
    listing = run_check("--candidate", "--list", root=root).stdout.splitlines()
    assert hashlib.sha256(("".join(ln + "\n" for ln in listing)).encode()).hexdigest() == cand
    h = integrity.write_manifest(root)
    assert h == cand
    ok = run_check(root=root)
    assert ok.returncode == 0 and ok.stdout.strip() == f"RULER OK {cand}"
    assert run_check("--candidate", root=root).stdout.split()[-1] == cand        # frozen state: same candidate
    changes = []
    with open(root / "params_v3" / "gt3.yaml", "a") as f:                         # content
        f.write("\n# edit\n")
    changes.append(integrity.candidate(root)["overall"])
    with open(root / "params_v3" / "gt3.yaml", "rb+") as f:
        f.truncate(f.seek(0, 2) - 8)
    mode0 = os.stat(root / "ruler_v3" / "sim.py").st_mode & 0o777
    os.chmod(root / "ruler_v3" / "sim.py", 0o755 if mode0 != 0o755 else 0o644)    # mode
    changes.append(integrity.candidate(root)["overall"])
    os.chmod(root / "ruler_v3" / "sim.py", mode0)
    (root / "data_v3" / "extra.txt").write_text("x")                              # new file
    changes.append(integrity.candidate(root)["overall"])
    (root / "data_v3" / "extra.txt").unlink()
    (root / "harness_v3" / "limits.py").unlink()                                  # deleted file
    changes.append(integrity.candidate(root)["overall"])
    assert all(c != cand for c in changes) and len(set(changes)) == len(changes)
    assert run_check(root=root).returncode == 1


CASES = {1: case_01_clean_copy_ok_and_manifest_format, 2: case_02_no_manifest_is_unfrozen,
         3: case_03_modified_mode_new_missing, 4: case_04_planted_bytecode, 5: case_05_symlinks,
         6: case_06_benign_pyc_accepted_and_not_hashed, 7: case_07_scripts_on_real_tree_and_on_a_copy,
         8: case_08_scorer_refuses_tampered_tree_and_shows_computed_hash,
         9: case_09_real_tree_has_no_bytecode_or_links,
         10: case_10_tests_oracle_tolerances_mutants_frozen_v1_are_covered,
         11: case_11_track_data_files_are_covered, 12: case_12_symlink_or_pyc_planted_in_tests_dir,
         13: case_13_candidate_hash_equals_frozen_hash}
LOOP_CASES = (10, 11)


@pytest.mark.parametrize("case", sorted(CASES), ids=lambda c: f"S2_{c:02d}")
def test_V2_S2_integrity(case, tree, tmp_path, loops):
    """Clause (n) of V2-S2, n = 1..13, on a temporary copy of the scope (see the case functions)."""
    fn = CASES[case]
    if case in LOOP_CASES:
        fn(tree, tmp_path, loops)
    else:
        fn(tree, tmp_path)
    assert fn.__name__.startswith(f"case_{case:02d}_")


# ----------------------------------------------------------------------------------------- V2-S3
def _env(tmp, **extra):
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON") and k != "NUMBA_CACHE_DIR"}
    home = tmp / "home"
    home.mkdir(exist_ok=True)
    env.update(HOME=str(home), PYTHONUSERBASE=str(tmp / "ub"), **extra)
    return env


def _plant_user_site(tmp, marker):
    usite = tmp / "ub" / "lib" / PYVER / "site-packages"
    usite.mkdir(parents=True)
    (usite / "usercustomize.py").write_text(
        "import os, sys\n"
        f"open({str(marker)!r}, 'a').write(f'{{os.getpid()}} isolated={{sys.flags.isolated}} "
        "no_user_site={sys.flags.no_user_site}\\n')\n")
    (usite / "evil.pth").write_text(f"import sys; open({str(marker)!r}, 'a').write('pth\\n')\n")
    return usite


def _score_cli(cwd, tmp, env, entry_args):
    r = subprocess.run([sys.executable, *entry_args, "--method", "reference", "--track", "suzuka", "--disturb", "0",
                        "--results-dir", str(tmp / "res")], cwd=cwd, env=env, capture_output=True, text=True,
                       timeout=600)
    assert r.returncode == 0, r.stdout + r.stderr
    last = r.stdout.strip().splitlines()[-1]
    assert last.startswith("JSON ")
    return json.loads(Path(last[5:]).read_text())


def test_V2_S3_isolation_user_site_cwd_entry_and_env_fingerprint(tmp_path, monkeypatch):
    marker = tmp_path / "marker.txt"
    _plant_user_site(tmp_path, marker)
    env = _env(tmp_path)
    t = tmp_path / "tree"                                  # all scoring happens on a temporary copy of the scope
    copy_scope(t)
    # the trap is live for an ordinary (non -I) interpreter ...
    subprocess.run([sys.executable, "-c", "pass"], env=env, check=True)
    assert marker.read_text().count("no_user_site=0") == 1 and marker.read_text().count("pth") == 1
    marker.unlink()
    # (a)(b) scorer started with plain `python -B -m`: the only process that runs the trap is the first
    # launcher stage (disclosed residual risk); the re-executed scorer and the controller run none
    rec = _score_cli(t, tmp_path, env, ("-B", "-m", "ruler_v3.score"))
    assert rec["isolated"] is True and rec["standard"]["valid"] is True
    rows = marker.read_text().splitlines()
    assert len([r for r in rows if r.startswith(tuple("0123456789"))]) == 1 and rows.count("pth") == 1, rows
    assert "isolated=0 no_user_site=0" in rows[0] or "isolated=0 no_user_site=0" in rows[1]
    marker.unlink()
    # the harness started the same way
    h = subprocess.run([sys.executable, "-B", "-m", "harness_v3.leaderboard", "--help"], cwd=t, env=env,
                       capture_output=True, text=True, timeout=300)
    assert h.returncode == 0 and "Build the v2 leaderboards" in h.stdout
    rows = marker.read_text().splitlines()
    assert len([r for r in rows if r.startswith(tuple("0123456789"))]) == 1 and rows.count("pth") == 1, rows
    marker.unlink()
    # integrity checker (script), isolated entry points and the pytest launcher (`python -I -B -m pytest`): never
    chk = subprocess.run([str(CHECK_SH), "--candidate", "--root", str(t)], env=env, capture_output=True, text=True, timeout=120)
    assert chk.returncode == 0 and chk.stdout.startswith("RULER CANDIDATE ")
    ent = subprocess.run([sys.executable, "-I", "-B", str(ROOT / "ruler_v3" / "entry.py"), "harness_v3.leaderboard",
                          "--help"], env=env, capture_output=True, text=True, timeout=300)
    assert ent.returncode == 0
    pyt = subprocess.run([sys.executable, "-I", "-B", "-m", "pytest", "--version"], env=env, capture_output=True,
                         text=True, timeout=120)
    assert pyt.returncode == 0 and "pytest" in (pyt.stdout + pyt.stderr)
    assert not marker.exists()
    # (d) entry.py refuses: not isolated / not on the whitelist / no module
    e = str(ROOT / "ruler_v3" / "entry.py")
    assert subprocess.run([sys.executable, "-I", "-B", e, "os"], capture_output=True, text=True).returncode == 2
    assert subprocess.run([sys.executable, "-B", e, "ruler_v3.score"], capture_output=True, text=True,
                          env=_env(tmp_path)).returncode == 2
    assert subprocess.run([sys.executable, "-I", "-B", e], capture_output=True, text=True).returncode == 2
    marker.unlink(missing_ok=True)
    # (c) stray modules in cwd and repo root are not imported (temporary copy of the repo scope)
    trap_marker = tmp_path / "trap.txt"
    trap = f"open({str(trap_marker)!r}, 'a').write(__name__ + '\\n')\n"
    for name in ("numpy", "scipy", "yaml", "numba", "json", "sitecustomize", "usercustomize", "ruler_v3_x"):
        (t / f"{name}.py").write_text(trap)
    rec = _score_cli(t, tmp_path, _env(tmp_path), ("-B", "-m", "ruler_v3.score"))           # cwd = tree, no -I
    assert rec["isolated"] is True and rec["standard"]["valid"] is True
    assert not trap_marker.exists(), trap_marker.read_text()
    rec = _score_cli(t, tmp_path, _env(tmp_path), ("-I", "-B", str(t / "ruler_v3" / "entry.py"), "ruler_v3.score"))
    assert rec["isolated"] is True and not trap_marker.exists()
    # (e)(f) environment fingerprint
    fingerprint_checks(tmp_path / "fp", monkeypatch)


def fingerprint_checks(tmp_path, monkeypatch):
    tmp_path.mkdir()
    a = integrity.env_fingerprint()
    b = integrity.env_fingerprint()
    assert a == b and len(a["sha256"]) == 64
    assert a["interpreter"]["path"] == sys.executable and len(a["interpreter"]["sha256"]) == 64
    assert a["distributions"] and all(len(x) == 2 for x in a["distributions"])
    names = {n for n, _ in a["distributions"]}
    assert {"numpy", "numba", "pytest", "scipy"} <= names
    # complete: every *.pth / *customize* on sys.path (user site included when it is on the path) is listed
    want = set()
    for d in sys.path:
        rp = os.path.realpath(d or ".")
        if rp != os.path.realpath(ROOT) and os.path.isdir(rp):
            want |= {os.path.join(rp, n) for n in os.listdir(rp)
                     if n.endswith(".pth") or n.startswith(("sitecustomize", "usercustomize"))}
    assert want <= {x["path"] for x in a["startup_files"]}
    assert set(a["sys_path"]) <= {os.path.realpath(d or ".") for d in sys.path}
    # appearance of a startup file changes the digest
    d = tmp_path / "sp"
    d.mkdir()
    monkeypatch.syspath_prepend(str(d))
    fp0 = integrity.env_fingerprint()
    (d / "evil.pth").write_text("# x\n")
    fp1 = integrity.env_fingerprint()
    assert fp1["sha256"] != fp0["sha256"] and any(f["path"].endswith("evil.pth") for f in fp1["startup_files"])
    (d / "sitecustomize.py").write_text("x = 1\n")
    fp2 = integrity.env_fingerprint()
    assert fp2["sha256"] != fp1["sha256"] and any(f["path"].endswith("sitecustomize.py") for f in fp2["startup_files"])
    # another process (CLI, isolated) computes the same digest as this process; repeated calls are stable
    cmd = [sys.executable, "-I", "-B", str(ROOT / "ruler_v3" / "integrity.py"), "env-fingerprint"]
    c = json.loads(subprocess.run(cmd, capture_output=True, text=True, check=True).stdout)
    c2 = json.loads(subprocess.run(cmd, capture_output=True, text=True, check=True).stdout)
    assert c == c2 and len(c["sha256"]) == 64
    # NON-isolated run sees a user-site hook (usercustomize + .pth) that the isolated run does not
    marker = tmp_path / "marker.txt"
    usite = _plant_user_site(tmp_path, marker)
    env = _env(tmp_path)
    plain = json.loads(subprocess.run([sys.executable, "-B", str(ROOT / "ruler_v3" / "integrity.py"), "env-fingerprint"],
                                      env=env, capture_output=True, text=True, check=True).stdout)
    paths = {os.path.realpath(x["path"]) for x in plain["startup_files"]}
    assert os.path.realpath(usite / "usercustomize.py") in paths and os.path.realpath(usite / "evil.pth") in paths
    assert os.path.realpath(usite) in plain["sys_path"]
    iso = json.loads(subprocess.run(cmd, env=env, capture_output=True, text=True, check=True).stdout)
    assert not any(str(usite) in x["path"] for x in iso["startup_files"])
    assert plain["sha256"] != iso["sha256"]
    plain2 = json.loads(subprocess.run([sys.executable, "-B", str(ROOT / "ruler_v3" / "integrity.py"),
                                        "env-fingerprint"], env=env, capture_output=True, text=True,
                                       check=True).stdout)
    assert plain2 == plain
    (usite / "extra.pth").write_text("# new startup file\n")
    plain3 = json.loads(subprocess.run([sys.executable, "-B", str(ROOT / "ruler_v3" / "integrity.py"),
                                        "env-fingerprint"], env=env, capture_output=True, text=True,
                                       check=True).stdout)
    assert plain3["sha256"] != plain["sha256"]
