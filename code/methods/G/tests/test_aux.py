"""R-G2: auxiliary-track plumbing (names, merged track directory, plan sources, episode shares)."""
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1]))

import aux_tracks as AX
import teach
import train as TR


def test_check_tracks_aux_names():
    assert TR.check_tracks(["osm_123", "gen_007"], allow_aux=True) == ["osm_123", "gen_007"]
    with pytest.raises(SystemExit):
        TR.check_tracks(["osm_123"])                              # not allowed without allow_aux
    for bad in ("suzuka", "monza", "spa", "budapest"):
        with pytest.raises(SystemExit):
            TR.check_tracks([bad], allow_aux=True)
    with pytest.raises(SystemExit):
        TR.check_tracks(["gen_12"], allow_aux=True)               # bad format
    with pytest.raises(SystemExit):
        AX.check_aux(["ims"])                                      # a validation track is not an auxiliary track
    with pytest.raises(SystemExit):
        AX.check_aux(["suzuka"])


def test_merged_dir_has_no_test_track(tmp_path):
    import ruler_v2.track as T
    old = T._DATA_DIR
    try:
        aux = tmp_path / "aux"
        (aux / "gen_000").mkdir(parents=True)
        d = AX.install_track_dir(tmp_path / "m", aux, ["gen_000"], data_root=old)
        names = {p.name for p in d.iterdir()}
        assert len(names) == 17 + 4 + 1 and "gen_000" in names
        assert not names & {"suzuka", "monza", "spa", "budapest"}
        assert T._DATA_DIR == d
    finally:
        T._DATA_DIR = old


def test_plan_sources_union(tmp_path):
    (tmp_path / "gen_000.npz").write_bytes(b"x")
    av = teach.available_plans(str(tmp_path))
    assert "gen_000" in av and "sakhir" in av                     # both sources readable
    assert teach.plan_path("sakhir", str(tmp_path)) == teach.PLAN_DIR / "sakhir.npz"
    assert teach.plan_path("gen_000", str(tmp_path)) == tmp_path / "gen_000.npz"


def test_capped_and_episode_table():
    s = AX._capped([100.0, 1.0, 1.0, 1.0], 1.0, 0.4)
    assert abs(s.sum() - 1.0) < 1e-12 and s.max() <= 0.4 + 1e-12
    share = {"a": 0.5, "b": 0.5}
    tot = 0
    for i in range(200):
        tab = AX.episode_table(share, 10, True, np.random.default_rng(i))
        assert set(tab) <= {"a", "a@m", "b", "b@m"}
        tot += sum(tab.values())
    assert abs(tot / 200 - 10) < 0.5                               # unbiased rounding


def test_teacher_share_and_aux_list(tmp_path):
    t = ["a", "b"]
    x = ["gen_000", "gen_001", "osm_1", "osm_2"]
    sh, _ = AX.shares(t, x, "uniform", None, None, teacher_share=0.5)
    assert abs(sum(sh.values()) - 1) < 1e-12 and abs(sh["a"] - 0.25) < 1e-12 and abs(sh["osm_1"] - 0.125) < 1e-12
    sh0, _ = AX.shares(t, x, "uniform", None, None)
    assert all(abs(v - 1 / 6) < 1e-12 for v in sh0.values())               # default unchanged
    f = tmp_path / "l.txt"
    f.write_text("# c\ngen_000\n\nosm_1  # tail\n")
    assert TR.read_aux_list(f) == ["gen_000", "osm_1"]
    f.write_text("gen_000\ngen_000\n")
    with pytest.raises(SystemExit):
        TR.read_aux_list(f)


def test_n_layers_option_default_and_3x512_roundtrip(tmp_path):
    """R10c: --n-layers defaults to 2 (unchanged behaviour); a 3 x 512 actor exports to an npz that the numpy policy loads and evaluates."""
    import inspect
    import re
    import obs_lib as OL
    from ppo import PPOCfg, ActorCritic, export_npz
    assert re.search(r'"--n-layers", type=int, default=2', inspect.getsource(TR))
    assert PPOCfg().n_layers == 2 and PPOCfg().hidden == 256
    ac = ActorCritic(OL.OBS_DIM, 2, PPOCfg(hidden=512, n_layers=3))
    assert len([m for m in ac.actor if m.__class__.__name__ == "Linear"]) == 4
    export_npz(ac, tmp_path / "p.npz")
    net = OL.NumpyMLP(tmp_path / "p.npz")
    assert net.n == 4 and net.W[0].shape == (512, OL.OBS_DIM) and net.W[1].shape == (512, 512) and net.W[3].shape == (2, 512)
    a = net(np.zeros(OL.OBS_DIM))
    assert a.shape == (2,) and np.all(np.abs(a) <= 1.0)
    ac2 = ActorCritic(OL.OBS_DIM, 2, PPOCfg())
    export_npz(ac2, tmp_path / "q.npz")
    assert OL.NumpyMLP(tmp_path / "q.npz").n == 3
