#!/usr/bin/env python
"""P2 platform report: collect the numbers that the figures, results_v2/report.md and the DEMO read.

    .venv/bin/python -I -B scripts/p2_data.py

Inputs (read only): results_v2/p2/runs/reference/<track>/<run>.json (CLI scorings of the frozen ruler, written by
`python -m ruler_v2.score --method reference --track <t> --disturb [--offmodel --workers 5]` as the `paddock` account),
data_v2/, params_v2/, report/gcal_v2.md-side files results_v2/gcal/gcal_table.json.
Outputs: results_v2/p2/p2_data.json   (per-track standard / disturbance / off-model summary, accel curve, shifts, fail map)
Nothing here modifies a file in the RULER_V2 hash scope.  CPU only.
"""
import glob
import importlib.util
import json
import math
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT))

import numpy as np  # noqa: E402

from ruler_v2 import params as prm, track as trk, sim  # noqa: E402
from ruler_v2.disturb import sample_offmodel, wilson_lower  # noqa: E402
from ruler_v2.controllers.reference import ReferenceController  # noqa: E402
from ruler_v2.tests import pinned_tracks  # noqa: E402
from harness_v2.splits import GROUP_OF, TEST_PUBLIC, TEST_FRESH  # noqa: E402

RUNS = ROOT / "results_v2" / "p2" / "runs" / "reference"
OUT = ROOT / "results_v2" / "p2" / "p2_data.json"
THR_LAP_LO, THR_LAP_HI, THR_MARGIN = 0.9, 1.7, 0.5          # SDD_v2 s9 (7)


def main_record(track):
    fs = [f for f in glob.glob(str(RUNS / track / "*.json")) if len(os.path.basename(f)) == len("0123456789abcdef.json")]
    assert len(fs) == 1, (track, fs)
    return json.loads(Path(fs[0]).read_text()), fs[0]


def load_accel():
    spec = importlib.util.spec_from_file_location("p1_slice", ROOT / "scripts" / "p1_slice.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    p = prm.load_params()
    P = prm.params_array(p)
    rows, t100, t200 = m.accel_run(p, P, t_max=20.0, v_stop=215.0)
    v_term, v_peak, _ = m.top_speed(p, P)
    tau = rows[:, 4]
    shifts = [dict(t=float(rows[i, 0]), v=float(rows[i, 1]), frm=int(rows[i, 2]), to=int(rows[i, 3]),
                   omega=float(rows[i - 1, 7])) for i in range(1, len(rows)) if tau[i] > 0 and tau[i - 1] == 0]
    ds = 5
    names = ["t", "vx", "gear", "gear_target", "shift_left", "F_r", "F_eng", "omega_e", "ax"]
    series = {k: [round(float(x), 5) for x in rows[::ds, i]] for i, k in enumerate(names)}
    return dict(t_0_100=t100, t_0_200=t200, terminal_kmh=v_term * 3.6, peak_kmh=v_peak * 3.6, shifts=shifts,
                series=series, omega_max=p["omega_max"], gears=p["gears"], i_f=p["i_f"], R_w=p["R_w"],
                t_shift_ms=int(round(p["t_shift"] * 1000)))


def replay_failures(track, runs):
    """Re-simulate (in-process, same controller logic as the reference policy) each invalid off-model run to get
    the failure position; the reason must equal the recorded one (else flagged)."""
    T = trk.load_track(track)
    out = []
    for r in runs:
        if r["valid"]:
            continue
        _, dist = sample_offmodel(r["seed"], r["scenario"])
        c = ReferenceController(track)
        res = sim.run_policy(c.act, T, disturb=dist)
        s_unw = res.get("s_violation")
        out.append(dict(track=track, scenario=r["scenario"], seed=r["seed"], reason=r["reason"],
                        replay_reason=res["reason"], replay_s=None if s_unw is None else float(s_unw) % T.length,
                        factors=r["factors"], replay_matches=(res["reason"] == r["reason"])))
    return out


def main():
    tracks = sorted(GROUP_OF)
    per = {}
    fails = []
    for t in tracks:
        rec, path = main_record(t)
        std = rec["standard"]
        T = trk.load_track(t)
        pin = pinned_tracks.BY_NAME[t]
        d = rec["disturbance"]
        row = dict(
            group=GROUP_OF[t], kind=("public" if t in TEST_PUBLIC else "fresh" if t in TEST_FRESH else None),
            file=os.path.relpath(path, ROOT), run_id=rec["run_id"], ruler_sha256=rec["ruler_sha256"], official=rec["official"],
            isolation=rec["isolation"], warnings=rec["warnings"], summary_line=rec["summary_line"],
            valid=std["valid"], reason=std["reason"], lap2=std["lap2"], length=std["track_length"], min_margin=std["min_margin"],
            vbar=pin["vbar"], ratio=std["lap2"] / (std["track_length"] / pin["vbar"]), T_lim=trk.time_limit_s(T),
            t_end=std["t_end"], steps=std["steps"],
            dist=dict(K=d["K"], ok=d["ok"], mean=d["mean"], worst=d["worst"], laps=[r["lap2"] for r in d["runs"]],
                      min_margins=[r["min_margin"] for r in d["runs"]], cpu_s=sum(x["cpu_time_s"] for x in d["resources"])),
            cross_run_state=rec["cross_run_state"].get("detected"), wall_s=rec["resources"]["wall_s"],
            cpu_s=rec["resources"]["cpu_time_s"],
        )
        o = rec.get("offmodel")
        if o:
            ps = {k: dict(v, wilson_lo=wilson_lower(v["valid"], v["n"])) for k, v in o["per_scenario"].items()}
            row["off"] = dict(n=o["n"], valid=o["valid"], R_valid=o["R_valid"], R_lo=o["R_lo"], R_slow=o["R_slow"],
                              status=o["status"], per_scenario=ps, cpu_h=o["offmodel_cpu_h"],
                              reasons={})
            for r in o["runs"]:
                if not r["valid"]:
                    row["off"]["reasons"][r["reason"]] = row["off"]["reasons"].get(r["reason"], 0) + 1
            fails += replay_failures(t, o["runs"])
        per[t] = row
        print(f"{t:14s} lap2={row['lap2']:.3f} ratio={row['ratio']:.4f} margin={row['min_margin']:.2f} "
              f"dist={d['ok']}/{d['K']} off={'%d/%d' % (o['valid'], o['n']) if o else '-'}", file=sys.stderr)
    test4 = ["suzuka", "monza", "budapest", "spa"]
    nv = sum(per[t]["off"]["valid"] for t in test4)
    nn = sum(per[t]["off"]["n"] for t in test4)
    pooled = dict(valid=nv, n=nn, R_valid=nv / nn, R_lo=wilson_lower(nv, nn), tracks=test4)
    sc_names = list(per["suzuka"]["off"]["per_scenario"])
    pooled["per_scenario"] = {}
    for s in sc_names:
        v = sum(per[t]["off"]["per_scenario"][s]["valid"] for t in test4)
        n = sum(per[t]["off"]["per_scenario"][s]["n"] for t in test4)
        pooled["per_scenario"][s] = dict(valid=v, n=n, rate=v / n, wilson_lo=wilson_lower(v, n))
    acc = load_accel()
    data = dict(tracks=per, pooled=pooled, accel=acc, fails=fails, scenario_names=sc_names,
                thr=dict(lap_lo=THR_LAP_LO, lap_hi=THR_LAP_HI, margin=THR_MARGIN))
    OUT.write_text(json.dumps(data, indent=1))
    bad = [f for f in fails if not f["replay_matches"]]
    print(f"P2 DATA OK tracks={len(per)} valid={sum(v['valid'] for v in per.values())} pooled_off={nv}/{nn} "
          f"R_lo={pooled['R_lo']:.4f} fails_replayed={len(fails)} replay_mismatch={len(bad)}")


if __name__ == "__main__":
    main()
