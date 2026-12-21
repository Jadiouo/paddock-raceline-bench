"""T5 (SDD §4.8): input rejection with the correct reason (reject, never clip)."""
import pytest

from ruler.tests.helpers import CTRL, cmd_for, run_cmd

AT = 100            # control step at which the fault is committed (t = 2.0 s)


@pytest.mark.parametrize("mode,reason", [
    ("delta_range", "input_delta_range"),
    ("fx_range", "input_fx_range"),
    ("delta_rate", "input_delta_rate"),
    ("fx_rate", "input_fx_rate"),
    ("garbage", "malformed_output"),
    ("missing_key", "malformed_output"),
    ("nan", "malformed_output"),
    ("string", "malformed_output"),
    ("exit", "controller_exited"),
    ("bigint", "malformed_output"),
    ("bool", "malformed_output"),
    ("null", "malformed_output"),
    ("str_num", "malformed_output"),
    ("list", "malformed_output"),
    ("oversize", "malformed_output"),
    ("extra_line", "malformed_output"),
    ("late_extra", "malformed_output"),
])
def test_T5_bad_controller_is_invalid(mode, reason, tmp_path):
    res = run_cmd(cmd_for(CTRL / "faulty.py", "suzuka", "--mode", mode, "--at", AT), "suzuka",
                  tmp_path=tmp_path)
    print(f"T5 {mode}: valid={res['valid']} reason={res['reason']} t={res['t_violation']} s={res['s_violation']:.1f}")
    assert res["valid"] is False
    assert res["reason"] == reason
    assert res["lap2"] is None
    # first violation happens near the injected step (range faults need a few legal steps first)
    assert AT * 0.02 - 1e-9 <= res["t_violation"] <= AT * 0.02 + 1.5


def test_T5_response_timeout(tmp_path):
    res = run_cmd(cmd_for(CTRL / "faulty.py", "suzuka", "--mode", "timeout", "--at", AT), "suzuka",
                  tmp_path=tmp_path)
    assert res["valid"] is False
    assert res["reason"] == "timeout_step"
    assert abs(res["t_violation"] - AT * 0.02) < 1e-6
    assert res["wall_s"] < 10.0          # killed after 1 s, not waited for 3 s + more


def test_T5_total_wallclock_limit(tmp_path):
    res = run_cmd(cmd_for(CTRL / "faulty.py", "suzuka", "--mode", "none"), "suzuka", tmp_path=tmp_path,
                  total_timeout=0.5)
    assert res["valid"] is False
    assert res["reason"] == "timeout_total"


def test_T5_valid_reference_is_not_rejected(tmp_path):
    """Control experiment: the unmodified behaviour of the faulty controller
    (mode 'none') survives the same first seconds."""
    res = run_cmd(cmd_for(CTRL / "faulty.py", "suzuka", "--mode", "none"), "suzuka", tmp_path=tmp_path)
    assert res["valid"] is True


def test_T5_controller_that_never_reads_stdin(tmp_path):
    """A controller that never reads its stdin must end the run quickly as invalid."""
    import time
    t0 = time.monotonic()
    res = run_cmd(cmd_for(CTRL / "never_read.py", "suzuka"), "suzuka", tmp_path=tmp_path,
                  step_timeout=0.5, startup_grace=0.5)
    assert res["valid"] is False and res["reason"] == "timeout_step"
    assert time.monotonic() - t0 < 10.0


def test_T5_watchdog_kills_process_group_at_total_timeout(tmp_path):
    import time
    t0 = time.monotonic()
    res = run_cmd(cmd_for(CTRL / "never_read.py", "suzuka"), "suzuka", tmp_path=tmp_path,
                  step_timeout=60.0, startup_grace=0.0, total_timeout=0.5)
    assert res["valid"] is False and res["reason"] == "timeout_total"
    assert time.monotonic() - t0 < 10.0


def test_T5_write_to_nonreading_controller_has_deadline(tmp_path):
    """A blocking write (pipe full) must hit its deadline instead of hanging the scorer."""
    import time
    from ruler import loop
    ctl = loop.ControllerProc(cmd_for(CTRL / "never_read.py", "suzuka"), "/dev/null", tmp_path)
    try:
        t0 = time.monotonic()
        try:
            ctl.send({"type": "obs", "pad": "a" * 400_000}, 0.5)
            raised = False
        except loop.SendTimeout:
            raised = True
        assert raised and time.monotonic() - t0 < 5.0
    finally:
        t0 = time.monotonic()
        ctl.close()                                   # close() must not block either
        assert time.monotonic() - t0 < 5.0


def test_T5_process_tree_is_killed(tmp_path):
    """A controller that spawns detached children leaves nothing behind."""
    import os
    import time
    marker = tmp_path / "pids.txt"
    res = run_cmd(cmd_for(CTRL / "forker.py", "suzuka", "--pids", marker), "suzuka", tmp_path=tmp_path)
    assert res["valid"] is False
    time.sleep(0.2)
    pids = [int(x) for x in marker.read_text().split()]
    assert pids
    for pid in pids:
        alive = os.path.exists(f"/proc/{pid}") and "Z" not in open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1][:3]
        assert not alive, f"process {pid} survived"
