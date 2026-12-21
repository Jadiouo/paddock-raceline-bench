"""Replay two recorded failures of the network, save the full trajectory, and check it against the recorded result (expected.json).

Only files in this folder are written.  Per case it saves <case>_trace.npz with
  the network's drive (ruler_v2 log, one row per 20 ms control step),
  the teacher's command in each state the network got into, with and without the limit on how fast a command may change,
  the teacher driving the same track by itself (own run, same simulator), and the track geometry.
Why both teacher commands: a legal command may differ from the previous one by at most 3,000 N (0.02 s), and the previous one is the
NETWORK's.  The limited command therefore follows the network whatever the teacher wants, and says nothing about agreement.
It also counts brake releases: places where the network lets go of the brake and brakes again while the teacher, alone, keeps braking.
Run from the folder that holds ruler_v2/:  .venv/bin/python -B studies/failure_traces/run_traces.py
Test tracks (suzuka, monza, spa, budapest) are refused.
"""
import hashlib, json, sys, time
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "methods" / "G"))
sys.path.insert(0, str(ROOT))

import obs_lib as OL
import eval_shield as ES               # its _Ctl is the evaluation's controller: network -> limits -> gearbox (no torch needed)
import teach as TE
from ruler_v2 import params as prm
from ruler_v2.sim import Simulator, S_SUNW
from ruler_v2.track import load_track
from harness_v2 import splits

TEST_NAMES = {"suzuka", "monza", "spa", "budapest"}
SU, FX = 1, 21          # log columns: distance driven (m), longitudinal force command (N)
EXPECTED = OUT / "expected.json"        # the recorded results (from studies/failure_location, identical in studies/hold_check)
WEIGHTS = {"s0": ("studies/rg2_eval/run/v_w8/policy_alone.npz", "e9d3288994777954"),
           "s1": ("studies/rg2_eval/run/v_w8_s1/policy_alone.npz", "bc148bba7f32f72b"),
           "s2": ("studies/rg2_eval/run/v_w8_s2/policy_alone.npz", "c844959d12a112dd")}
CASES = {"melbourne": ("melbourne", "s0"), "sepang": ("sepang", "s1")}     # name: (track, training run)


def sha_ok(kind):
    path, prefix = WEIGHTS[kind]
    assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest().startswith(prefix), path
    return str(ROOT / path)


def make_teacher(track, rate_limit=True):
    T = TE.Teacher(track, None, launch_ramp_m=150.0)        # as in training (launch ramp 150 m, plan from methods/G/teacher/plans)
    T.set_mode("RB"); T.reset()
    if not rate_limit:
        T.pol.p = dict(T.pol.p, Fx_dot_max=1e9, delta_dot_max=1e9)
    return T


def ask(T, o):
    """The teacher's command in state o; it is only queried, so its gear-shift timer is put back (as in dagger.shadow_label)."""
    saved = T.pol.t_last_shift
    d, F, _g = T.act(dict(o))
    T.pol.t_last_shift = saved
    return d, F


def drive(tr, act):
    """Two laps; returns the result, the log, the distance at the end."""
    sim = Simulator(tr, record=True)
    while not sim.finished:
        sim.step(*act(sim.obs()))
    r = sim.result()
    return r, r["log"], float(sim.S[S_SUNW])


def outcome(r, s_end):
    return dict(valid=bool(r["valid"]), reason=r["reason"], s_end=s_end, t_end=float(r["t_end"]), steps=int(r["steps"]),
                min_margin=r["min_margin"], track_length=float(r["track_length"]))


def same(name, got, want):
    ok = True
    for f, w in want.items():
        g = got[f]
        hit = abs(g - w) <= 1e-6 * max(1.0, abs(w)) if isinstance(w, float) else g == w
        ok &= bool(hit)
        print(f"  {name:13s} {f:13s} replay={g!s:22s} recorded={w!s:22s} {'OK' if hit else 'MISMATCH'}")
    return ok


def brake_releases(log, own):
    """For each braking zone of the teacher alone (force below -8 kN for at least 0.6 s): how often does the network, after braking
    harder than 8 kN, let the force rise above -5 kN and then brake harder than 8 kN again?  -> [{end, peaks_kN}], zones reached."""
    F0 = own[:, FX]
    e = np.flatnonzero(np.diff(np.r_[0, (F0 < -8e3).astype(int), 0]))
    s, F, s_end = log[:, SU], log[:, FX], log[-1, SU]
    out, reached = [], 0
    for a, b in zip(e[::2], e[1::2]):
        if b - a < 30 or own[a, SU] > s_end:
            continue
        reached += 1
        braked, hi, peaks = False, None, []
        for f in F[(s >= own[a, SU]) & (s <= own[b - 1, SU])]:
            if f < -8e3:
                if hi is not None:
                    peaks.append(round(float(hi) / 1e3, 1))
                braked, hi = True, None
            elif f > -5e3 and braked:
                hi = f if hi is None else max(hi, f)
        if peaks:
            out.append({"zone_start_m": round(float(own[a, SU]), 0), "metres_before_end": round(float(s_end - own[a, SU]), 0), "peaks_kN": peaks})
    return out, reached


def run_case(track, kind):
    assert track not in TEST_NAMES and track not in splits.TEST
    tr = load_track(track)
    ctl = ES._Ctl(tr, sha_ok(kind), None, None)               # one decision every control step, as in the evaluation; no safety layer
    T, Tfree = make_teacher(track), make_teacher(track, rate_limit=False)
    tcmd, tfree = [], []

    def act(o):
        cmd = ctl.act(o)
        tcmd.append(ask(T, o)); tfree.append(ask(Tfree, o))
        return cmd
    r, log, s_end = drive(tr, act)
    r2, own, s2 = drive(tr, make_teacher(track).act)          # the teacher alone, with its own gear choice
    return tr, outcome(r, s_end), outcome(r2, s2), log, np.array(tcmd), np.array(tfree), own


def main():
    want = json.loads(EXPECTED.read_text())
    ok, summary, own_logs = True, {}, {}
    for case, (track, kind) in CASES.items():
        t0 = time.time()
        tr, stu, tea, log, tcmd, tfree, own = run_case(track, kind)
        own_logs[track] = own
        np.savez_compressed(OUT / f"{case}_trace.npz", student_log=log, teacher_cmd=tcmd, teacher_cmd_no_rate_limit=tfree,
                            teacher_own_log=own, track_s=tr.s, track_x=tr.x, track_y=tr.y, track_theta=tr.theta, track_wL=tr.wL,
                            track_wR=tr.wR, track_length=tr.length, vehicle_width=float(prm.load_params()["width"]),
                            meta=json.dumps({"student": stu, "teacher_own": tea, "weights": WEIGHTS[kind][0], "hold": 1}))
        print(f"\n{case}, training run {kind[1]} ({time.time() - t0:.1f} s): {stu['reason']} after {stu['s_end']:.0f} m; "
              f"the teacher alone finishes: {tea['valid']}")
        ok &= same(f"{track} {kind}", stu, want[f"{track}_{kind}"])
        summary[case] = {"student": stu, "teacher_own": tea}
    print("\nBrake releases (network lets go of the brake where the teacher, alone, keeps braking):")
    rel = {}
    for track, own in own_logs.items():
        tr = load_track(track)
        assert not brake_releases(own, own)[0]
        for kind in WEIGHTS:
            r, log, s_end = drive(tr, ES._Ctl(tr, sha_ok(kind), None, None).act)
            if f"{track}_{kind}" in want and (track, kind) not in CASES.values():
                ok &= same(f"{track} {kind}", outcome(r, s_end), want[f"{track}_{kind}"])
            z, n = brake_releases(log, own)
            rel[f"{track}_{kind}"] = {"finished": bool(r["valid"]), "s_end": s_end, "braking_zones_reached": n, "zones_with_release": z}
            print(f"  {track} run {kind[1]}: finished={bool(r['valid'])}, {len(z)} of {n} braking zones: "
                  + "; ".join(f"{q['metres_before_end']:.0f} m before the end, peaks {q['peaks_kN']} kN" for q in z))
    print("\nALL MATCH" if ok else "\nMISMATCH FOUND - DO NOT PLOT")
    (OUT / "comparison.json").write_text(json.dumps({"all_match": ok, **summary, "brake_releases": rel}, indent=1) + "\n")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
