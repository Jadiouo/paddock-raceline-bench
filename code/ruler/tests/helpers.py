import sys

from ruler import ROOT, loop, params as prm, track as trk, score

CTRL = ROOT / "ruler" / "tests" / "controllers"
REFERENCE = ROOT / "ruler" / "controllers" / "reference_policy.py"


def cmd_for(script, track, *extra):
    return score.policy_cmd(script, track, extra)


def run_cmd(cmd, track_name, disturb=None, record=False, tmp_path=None, **kw):
    track = trk.load_track(track_name)
    log = (tmp_path / "stderr.log") if tmp_path is not None else "/dev/null"
    return loop.run_closed_loop(cmd, track, prm.load_params(), disturb, stderr_path=log,
                                record=record, **kw)


from ruler import sim as _simmod  # noqa: E402


class TeleSim(_simmod.Simulator):
    """Test-only subclass: can teleport the CG / poke state fields (never available to controllers)."""

    def set_pose(self, X, Y, psi):
        self.S[_simmod.S_X] = X
        self.S[_simmod.S_Y] = Y
        self.S[_simmod.S_PSI] = psi

    def poke(self, idx, value):
        self.S[idx] = value
