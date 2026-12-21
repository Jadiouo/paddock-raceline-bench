"""T9 (SDD §4.8): open-loop replay of the reference's standard-run controls."""
import json

from ruler import params as prm, track as trk, loop
from ruler.tests.helpers import CTRL, REFERENCE, cmd_for, run_cmd

SEEDS = [101, 202, 303, 404, 505, 606, 707, 808, 909, 1001]     # K = 10


def test_T9_replay_matches_standard_and_is_not_more_robust(tmp_path):
    cfg = prm.load_disturbance_cfg()
    ref_cmd = cmd_for(REFERENCE, "suzuka")
    closed = run_cmd(ref_cmd, "suzuka", record=True, tmp_path=tmp_path)
    assert closed["valid"]
    ctl_file = tmp_path / "controls.json"
    ctl_file.write_text(json.dumps(closed["controls"]))
    replay_cmd = cmd_for(CTRL / "replay.py", "suzuka", "--controls", ctl_file)

    # standard scoring: identical lap time (bitwise)
    replay = run_cmd(replay_cmd, "suzuka", tmp_path=tmp_path)
    assert replay["valid"]
    assert replay["lap2"] == closed["lap2"]
    assert replay["t_cross"] == closed["t_cross"]

    # disturbance scoring with the same seeds
    ok_closed = ok_replay = 0
    for seed in SEEDS:
        d = prm.sample_disturbance(seed, cfg)
        rc = run_cmd(ref_cmd, "suzuka", disturb=d, tmp_path=tmp_path)
        rr = run_cmd(replay_cmd, "suzuka", disturb=d, tmp_path=tmp_path)
        ok_closed += bool(rc["valid"])
        ok_replay += bool(rr["valid"])
        print(f"T9 seed {seed}: closed valid={rc['valid']} lap2={rc['lap2']} | replay valid={rr['valid']} "
              f"({rr['reason']}) lap2={rr['lap2']}")
    print(f"T9 success closed-loop {ok_closed}/{len(SEEDS)}  replay {ok_replay}/{len(SEEDS)}")
    assert ok_replay <= ok_closed
