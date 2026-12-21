"""Support for the V2-R platform tests (no assertions here: asserts live in the test files, V2-G6).

Everything that spawns a process or writes a file works on a TEMPORARY COPY of the repo (`repo_copy` fixture) and
temporary results directories: the real tree, the real results_v3/ and the real methods_v2/ are never touched.
The copy holds ruler_v3 (without tests/), harness_v3, params_v3, data_v3, data (v1 tracks), scripts; its
hash scope is therefore independent of the tests directory.
"""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
CAN = Path(__file__).resolve().parent
PY = sys.executable
V1_ARCHIVE = Path("/home/lex/Documents/raceline-bench")
TEST_TRACKS = ("suzuka", "monza", "budapest", "spa")
ALL_TRACKS = ("austin", "brandshatch", "budapest", "catalunya", "hockenheim", "ims", "melbourne", "mexicocity",
              "montreal", "monza", "moscowraceway", "norisring", "nuerburgring", "oschersleben", "sakhir",
              "saopaulo", "sepang", "shanghai", "silverstone", "sochi", "spa", "spielberg", "suzuka", "yasmarina",
              "zandvoort")
TRAIN_SAMPLE = ("austin", "brandshatch")          # two cheap training tracks for canaries


def _ignore(dirpath, names):
    out = {n for n in names if n in ("__pycache__", ".pytest_cache")}
    if Path(dirpath).name == "ruler_v3":
        out.add("tests")
    return out


def make_repo_copy(dst):
    dst = Path(dst)
    for top in ("ruler_v3", "harness_v3", "params_v3", "data_v3", "data", "scripts"):
        src = ROOT / top
        if src.is_dir():
            shutil.copytree(src, dst / top, ignore=_ignore, copy_function=shutil.copy2)
    (dst / "methods_v2").mkdir()
    (dst / "results_v3").mkdir()
    return dst


_MEMO = {}      # fixtures imported into several test modules are separate fixture objects: memoise here


@pytest.fixture(scope="session")
def repo_copy(tmp_path_factory):
    if "copy" not in _MEMO:
        _MEMO["copy"] = make_repo_copy(tmp_path_factory.mktemp("paddock_copy") / "repo")
    return _MEMO["copy"]


@pytest.fixture(scope="session")
def numba_cache(tmp_path_factory):
    if "numba" not in _MEMO:
        _MEMO["numba"] = tmp_path_factory.mktemp("numba_cache")
    return _MEMO["numba"]


def sub_env(numba_cache=None, extra=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    if numba_cache is not None:
        env["NUMBA_CACHE_DIR"] = str(numba_cache)
    env.update(extra or {})
    return env


def entry(copy, module, *args, numba_cache=None, timeout=3000, extra_env=None, cwd=None):
    """python -I -B <copy>/ruler_v3/entry.py <module> args... (the trusted-process start of SDD s4.7)."""
    cmd = [PY, "-I", "-B", str(Path(copy) / "ruler_v3" / "entry.py"), module, *map(str, args)]
    return subprocess.run(cmd, cwd=str(cwd or copy), env=sub_env(numba_cache, extra_env), capture_output=True,
                          text=True, stdin=subprocess.DEVNULL, timeout=timeout)


def run_script(copy, script, *args, numba_cache=None, timeout=3000, extra_env=None):
    """python -I -B <script> <copy> args... (driver / probe scripts of this directory; they append <copy> to sys.path)."""
    cmd = [PY, "-I", "-B", str(script), str(copy), *map(str, args)]
    return subprocess.run(cmd, cwd=str(copy), env=sub_env(numba_cache, extra_env), capture_output=True, text=True,
                          stdin=subprocess.DEVNULL, timeout=timeout)


# ------------------------------------------------------------------ canary methods
def method_dir(copy, name):
    return Path(copy) / "methods_v2" / name


def default_manifest(train=TRAIN_SAMPLE, selection=(), offmodel=False, mode="generalist"):
    return {"mode": mode, "train_tracks": list(train), "selection_tracks": list(selection),
            "uses_offmodel_ranges": offmodel}


def install_train_canary(copy, name, cid, manifest="default", readme=None):
    d = method_dir(copy, name)
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    shutil.copyfile(CAN / "canary_train.py", d / "train.py")
    (d / "canary_id.txt").write_text(cid + "\n")
    if manifest == "default":
        manifest = default_manifest()
    if manifest is not None:
        (d / "MANIFEST.json").write_text(json.dumps(manifest))
    if readme is not None:
        (d / "README.md").write_text(readme)
    return d


def ext_dir(copy):
    d = Path(copy) / "methods_v2" / "_ext"
    d.mkdir(parents=True, exist_ok=True)
    return d


def run_train(copy, name, results, numba_cache=None, extra=(), timeout=900):
    """harness_v3.train_audited on method `name` -> (CompletedProcess, summary dict | None, jsonl records list)."""
    p = entry(copy, "harness_v3.train_audited", "--method", name, "--mode", "generalist", "--results-dir", results,
              *extra, numba_cache=numba_cache, timeout=timeout)
    m = re.search(r"run_id=(\w+)", p.stdout)
    summary, records = None, []
    if m:
        ad = Path(results) / "audit" / name
        summary = json.loads((ad / f"{m.group(1)}.json").read_text())
        records = [json.loads(l) for l in (ad / f"{m.group(1)}.jsonl").read_text().splitlines() if l.strip()]
    return p, summary, records


def v1_run_json():
    """A v1 results json (full record, not .standard.json) of method B on suzuka that holds the driven trajectory."""
    ds = sorted((V1_ARCHIVE / "results" / "runs" / "B" / "suzuka").glob("*.json"))
    return [p for p in ds if not p.name.endswith(".standard.json")]


def write_policy(copy, name, source, extra_files=None):
    d = method_dir(copy, name)
    d.mkdir(parents=True, exist_ok=True)
    (d / "policy.py").write_text(source)
    for fn, txt in (extra_files or {}).items():
        (d / fn).write_text(txt)
    return d


def install_drive(copy, name, config, manifest=None):
    """Standalone driving controller (canaries/drive.py) with behaviour switches from `config` (config.json)."""
    d = method_dir(copy, name)
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    shutil.copyfile(CAN / "drive.py", d / "policy.py")
    (d / "config.json").write_text(json.dumps(config))
    if manifest is not None:
        (d / "MANIFEST.json").write_text(json.dumps(manifest))
    return d


# ------------------------------------------------------------------ copies with shrunk suite constants
def set_k(copy, k):
    """runs_per_scenario of the COPY's params_v3/offmodel.yaml (the real file says THR-KOFF = 40)."""
    y = Path(copy) / "params_v3" / "offmodel.yaml"
    txt = y.read_text()
    new = re.sub(r"^runs_per_scenario: \d+", f"runs_per_scenario: {k}", txt, flags=re.M)
    y.write_text(new)


def set_limit(copy, name, value):
    """Replace `NAME = <old>` in the COPY's harness_v3/limits.py (the scaled-down test settings of V2-R5 / R12)."""
    f = Path(copy) / "harness_v3" / "limits.py"
    txt = f.read_text()
    new = re.sub(rf"^{name} = [^\s#]+", f"{name} = {value!r}", txt, flags=re.M)
    f.write_text(new)


@pytest.fixture(scope="session")
def repo_copy_k2(tmp_path_factory):
    """Repo copy with 2 runs per off-model scenario (14 runs per suite instead of 280)."""
    if "k2" not in _MEMO:
        c = make_repo_copy(tmp_path_factory.mktemp("pcopy_k2") / "repo")
        set_k(c, 2)
        _MEMO["k2"] = c
    return _MEMO["k2"]


@pytest.fixture(scope="session")
def lb_run(tmp_path_factory):
    """ONE real `harness_v3.leaderboard --mode generalist` run on a repo copy with K = 2 and a total off-model CPU
    budget of 0.002 h (7.2 s): method `pidprobe` (standalone driver that logs its pid / sys.path / argv) next to the
    baseline `reference`.  Shared by V2-R2 (board text), R5 (fresh process per track, start isolation, CPU) and R12(c)."""
    if "lb" in _MEMO:
        return _MEMO["lb"]
    base = tmp_path_factory.mktemp("pcopy_lb")
    copy = make_repo_copy(base / "repo")
    set_k(copy, 2)
    set_limit(copy, "THR_OFF_CPU_H", 0.002)
    install_drive(copy, "pidprobe", {"pid_log": True, "probe": True})
    results = base / "results"
    p = entry(copy, "harness_v3.leaderboard", "--mode", "generalist", "--methods", "pidprobe", "--K", "0",
              "--workers", "1", "--results-dir", results, "--eval-log", base / "eval_log.jsonl", "--anchor",
              base / "anchor.txt", timeout=3600)
    doc = None
    if (results / "leaderboard_generalist.json").exists():
        doc = json.loads((results / "leaderboard_generalist.json").read_text())
    _MEMO["lb"] = {"copy": copy, "results": results, "eval_log": base / "eval_log.jsonl", "anchor": base / "anchor.txt",
                   "rc": p.returncode, "stdout": p.stdout, "stderr": p.stderr, "doc": doc, "method": "pidprobe"}
    return _MEMO["lb"]


# ------------------------------------------------------------------ score_policy with its test hooks
def drive_score(copy, nc, tmp, name, track, k=0, config=None, install=True, policy=None, timeout=3000, repeat=1,
                **kwargs):
    """Run `ruler_v3.score.score_policy` of the copy (python -I -B drive_score.py) with test-hook kwargs.  With
    `install` the method `name` is (re)installed as the standalone driver with `config`.  Returns
    (record, stderr log text of the standard run, line)."""
    if install:
        install_drive(copy, name, config or {})
    pol = Path(policy) if policy else method_dir(copy, name) / "policy.py"
    tmp = Path(tmp)
    tmp.mkdir(parents=True, exist_ok=True)
    res = tmp / "results"
    n = len(list(tmp.glob("args_*.json")))
    a, o = tmp / f"args_{n}.json", tmp / f"out_{n}.json"
    a.write_text(json.dumps({"policy": str(pol), "track": track, "method": name, "k": k, "results_dir": str(res),
                             "repeat": repeat, "kwargs": kwargs}))
    p = run_script(copy, CAN / "drive_score.py", a, o, numba_cache=nc, timeout=timeout)
    if p.returncode != 0:
        raise RuntimeError(f"drive_score failed rc={p.returncode}: {p.stderr[-3000:]}")
    out = json.loads(o.read_text())
    if repeat > 1:
        return out["records"]
    rec = out["record"]
    logs = sorted((res / "logs" / name / track).glob(f"{rec['run_id']}.std.stderr.log"))
    return rec, (logs[0].read_text(errors="replace") if logs else ""), out["line"]


def stderr_tags(text, tag):
    """All `@@TAG@@ {json}` lines of a controller stderr log as parsed objects."""
    pre = f"@@{tag}@@ "
    return [json.loads(l[len(pre):]) for l in text.splitlines() if l.startswith(pre)]


def install_blue(copy, name, cid, cfg=None, manifest="default", extra_files=None):
    """Method `name` whose train.py is canaries/blue_train.py (V2-R1 r9 cells, V2-R2 audit cells)."""
    d = method_dir(copy, name)
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    shutil.copyfile(CAN / "blue_train.py", d / "train.py")
    (d / "canary_id.txt").write_text(cid + "\n")
    if cfg is not None:
        (d / "cfg.json").write_text(json.dumps(cfg))
    if manifest == "default":
        manifest = default_manifest()
    if manifest is not None:
        (d / "MANIFEST.json").write_text(json.dumps(manifest))
    for fn, txt in (extra_files or {}).items():
        (d / fn).write_text(txt)
    return d
