"""Invalid standard runs must be scored and recorded (no crash), library and CLI."""
import json
import os
import subprocess
import sys

from ruler import ROOT, score
from ruler.tests.helpers import CTRL

POLICY = CTRL / "faulty_delta_rate.py"


def _check_line_and_files(line, json_paths, std_path):
    assert line.startswith("RULER sha256=")
    assert "| valid=False |" in line
    assert "reason=input_delta_rate" in line
    import re
    m = re.search(r"reason=input_delta_rate t=(\d+\.\d{3}) s s=(\d+\.\d) m", line)
    assert m, line
    assert abs(float(m.group(1)) - 2.0) < 1e-6
    rec = json.loads(open(json_paths).read())
    std = json.loads(open(std_path).read())
    assert rec["standard"]["valid"] is False and rec["standard"]["reason"] == "input_delta_rate"
    assert rec["standard"]["t_cross"] == [None, None]
    assert rec["standard"]["lap2"] is None and rec["summary_line"] == line
    assert std["standard"] == rec["standard"]


def test_invalid_standard_run_via_score_policy(tmp_path):
    out = score.score_policy(POLICY, "suzuka", "faulty", k=2, results_dir=tmp_path, seeds=[1, 2])
    _check_line_and_files(out["line"], out["paths"]["json"], out["paths"]["standard"])
    assert out["record"]["disturbance"]["success"] == 0


def test_invalid_standard_run_via_cli(tmp_path):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    r = subprocess.run([sys.executable, "-B", "-m", "ruler.score", "--method", "faulty", "--track", "suzuka",
                        "--policy", str(POLICY), "--results-dir", str(tmp_path), "--disturb", "2"],
                       cwd=ROOT, env=env, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr
    lines = r.stdout.strip().splitlines()
    assert len(lines) == 2 and lines[1].startswith("JSON ")
    jpath = lines[1][5:]
    assert os.path.exists(jpath) and jpath.endswith(".json") and not jpath.endswith(".standard.json")
    _check_line_and_files(lines[0], jpath, jpath[:-5] + ".standard.json")
    assert json.loads(open(jpath).read())["disturbance"]["k"] == 2


def test_cli_rejects_bad_names(tmp_path):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    for args in (["--method", "../evil", "--track", "suzuka"], ["--method", "ok", "--track", "no/such"]):
        r = subprocess.run([sys.executable, "-B", "-m", "ruler.score", *args, "--results-dir", str(tmp_path)],
                           cwd=ROOT, env=env, capture_output=True, text=True, timeout=60)
        assert r.returncode == 2
