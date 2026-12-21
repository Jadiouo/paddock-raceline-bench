#!/usr/bin/env python
"""Replay v2: record lap 2 of the reference controller on each of the 25 tracks (standard scoring path:
ruler_v2.loop.run_closed_loop, closed loop, 20 ms, nominal, record=True) and pack a single-file HTML viewer.

    .venv/bin/python scripts/make_replay_v2.py            # run + pack + verify against results_v2/final_r9b/ref25.txt
    .venv/bin/python scripts/make_replay_v2.py --pack     # re-pack only (data/*.json exist)
Uses only the public ruler_v2 API (no ruler code is modified); CPU only, <= 4 workers.
"""
import argparse
import json
import math
import re
import sys
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
OUT = ROOT / "report" / "replay_v2"
DATA = OUT / "data"
REF25 = ROOT / "results_v2" / "final_r9b" / "ref25.txt"
Q = 20          # position unit: 1/Q m  (0.05 m)
BSTEP = 5       # boundary downsample (track grid ~1 m)


def delta(a):
    out, prev = [], 0
    for v in a:
        out.append(v - prev)
        prev = v
    return out


B_TRACKS = ["suzuka", "monza", "spa", "budapest"]
B_MODES = {"E2": "policy.py", "E1": "policy_e1.py", "E3": "policy_e3.py", "B4": "policy_b4.py"}
B_LABEL = {"E2": "B-E2 雙參數抓地力估計", "E1": "B-E1 單一 κ 估計（對照）", "E3": "B-E3 無估計、保守計畫（對照）", "B4": "R-B4 模型失配下的估計（專精，最終版）"}
GT3 = {"suzuka": 120.455, "monza": 105.000, "spa": 135.113, "budapest": 102.359}   # report/gt3_real_laps_v2.md
SUMMARY = ROOT / "results_v2" / "studies" / "B_study" / "r_b3" / "summary.json"


def record(job):
    import numpy as np
    from ruler_v2 import loop, track as trk
    from ruler_v2.score import policy_cmd, REFERENCE_POLICY
    name, mode = job if isinstance(job, tuple) else (job, None)
    T = trk.load_track(name)
    if mode == "G":
        pol = ROOT / "methods" / "G" / "policy.py"          # diagnostic replay of the frozen R-G (student + shield), nominal, in-process
    else:
        pol = REFERENCE_POLICY if mode is None else ROOT / "studies" / "B_study" / B_MODES[mode]
    r = loop.run_closed_loop(policy_cmd(pol, name), T, None, None, record=True)
    if not r["valid"]:
        raise RuntimeError(f"{name}: invalid run {r['reason']}")
    log, cols = r["log"], list(r["log_cols"])
    c = {k: log[:, i] for i, k in enumerate(cols)}
    L = float(T.length)
    tc1, tc2 = r["t_cross"]
    # one row per control step; keep every 0.1 s (5th step) inside lap 2 (t in [tc1, tc2])
    idx = [i for i in range(len(log)) if i % 5 == 4 and tc1 <= c["t"][i] <= tc2]
    ix = np.array(idx)
    x, y = c["X"][ix], c["Y"][ix]
    x0, y0 = float(x[0]), float(y[0])
    v = np.hypot(c["vx"][ix], c["vy"][ix])
    sunw = c["s_unw"][ix] - L
    fx = c["Fx_cmd"][ix]
    # margin trace: w_side - width/2 - |n|
    hw = 0.5  # replaced below from params
    from ruler_v2 import params as prm
    hw = 0.5 * prm.load_params()["width"]
    marg = []
    for i in ix:
        s = c["s_unw"][i] % L
        w = T.interp(T.wL, s) if c["n"][i] >= 0 else T.interp(T.wR, s)
        marg.append(w - hw - abs(c["n"][i]))
    # boundaries and centerline (every BSTEP-th grid point, closed)
    sel = np.arange(0, T.N, BSTEP)
    th = T.theta[sel]
    cx, cy = T.x[sel], T.y[sel]
    lx, ly = cx - T.wL[sel] * np.sin(th), cy + T.wL[sel] * np.cos(th)
    rx, ry = cx + T.wR[sel] * np.sin(th), cy - T.wR[sel] * np.cos(th)
    qi = lambda a: [int(round(float(t) * 10)) for t in a]     # decimetres
    mx = min(np.min(lx), np.min(rx)); my = min(np.min(ly), np.min(ry))
    ox, oy = round(float(cx[0]), 1), round(float(cy[0]), 1)
    d = {
        "track": name, "length": L, "lap2": r["lap2"], "min_margin": r["min_margin"],
        "min_margin_lap2": r["min_margin_lap2"], "dt": 0.1,
        "vmax": float(v.max()), "vmean_dist": L / r["lap2"],
        "t0": round(float(c["t"][ix[0]] - tc1), 3),
        "origin": [x0, y0],
        # car samples, delta coded (first value absolute); x,y in 1/Q m
        "x": delta([int(round((float(a) - x0) * Q)) for a in x]),
        "y": delta([int(round((float(a) - y0) * Q)) for a in y]),
        "s": delta([int(round(float(a) * 10)) for a in sunw]),          # dm
        "v": [int(round(float(a) * 100)) for a in v],                    # cm/s
        "gear": [int(a) for a in c["gear"][ix]],
        "fx": [int(round(float(a) / 100)) for a in fx],                  # hecto-N (cmd; <0 = brake)
        "delta": [int(round(float(a) * 1000)) for a in c["delta"][ix]],  # mrad road-wheel angle
        "ay": [int(round(float(a) * 100)) for a in c["ay"][ix]],         # cm/s^2
        "r": [int(round(float(a) * 1000)) for a in c["r"][ix]],          # mrad/s yaw rate
        "psi": [int(round(float(a) * 1000)) for a in c["psi"][ix]],      # mrad heading
        "margin": [int(round(float(a) * 100)) for a in marg],            # cm
        "bo": [ox, oy],
        "cl": [delta(qi(cx - ox)), delta(qi(cy - oy))],
        "L": [delta(qi(lx - ox)), delta(qi(ly - oy))],
        "R": [delta(qi(rx - ox)), delta(qi(ry - oy))],
    }
    if mode == "G":                                          # shield segments of lap 2 [s0, s1, kind] from results_v2/rg/trace (shield_trace.py)
        tf = ROOT / "results_v2" / "rg" / "trace" / f"{name}.json"
        d["sh"] = json.loads(tf.read_text())["segments_lap2"] if tf.exists() else []
    fn = f"{name}.json" if mode is None else (f"{name}__R_G.json" if mode == "G" else f"{name}__B_{mode}.json")
    (DATA / fn).write_text(json.dumps(d, separators=(",", ":")))
    return name, mode, r["lap2"], r["min_margin"], len(ix)


def all_tracks():
    from harness_v2 import splits
    return sorted(splits.ALL), {t: splits.GROUP_OF[t] for t in splits.ALL}


def parse_ref25():
    out = {}
    for line in REF25.read_text().splitlines():
        m = re.search(r"track=(\w+) .*lap2=([\d.]+) s \| min_margin=([\d.]+) m", line)
        if m:
            out[m.group(1)] = (float(m.group(2)), float(m.group(3)))
    return out


def g_available():
    return [t for t in B_TRACKS if (DATA / f"{t}__R_G.json").exists()]


def b_available():
    out = {}
    for t in B_TRACKS:
        ms = [m for m in B_MODES if (DATA / f"{t}__B_{m}.json").exists()]
        if ms:
            out[t] = ms
    return out


def pack(tracks, groups):
    tpl = (OUT / "template.html").read_text()
    blocks = []
    for t in tracks:
        raw = (DATA / f"{t}.json").read_text()
        assert "</" not in raw
        blocks.append(f'<script type="application/json" class="track-data" id="d-{t}" data-group="{groups[t]}">{raw}</script>')
    extra = b_available()
    for t, ms in extra.items():
        for m in ms:
            raw = (DATA / f"{t}__B_{m}.json").read_text()
            assert "</" not in raw
            blocks.append(f'<script type="application/json" class="track-data" id="d-{t}__B_{m}" data-group="{groups[t]}">{raw}</script>')
    for t in g_available():
        raw = (DATA / f"{t}__R_G.json").read_text()
        assert "</" not in raw
        blocks.append(f'<script type="application/json" class="track-data" id="d-{t}__R_G" data-group="{groups[t]}">{raw}</script>')
    meta = json.dumps({"groups": groups, "order": tracks, "extra": extra, "extraG": g_available(), "gt3": GT3, "blabel": B_LABEL,
                       "bnote": "專精研究，不排名（specialist study, not ranked）：B 看得到目標賽道並在該賽道離線求解，不是通才方法，不進任何榜。"},
                      separators=(",", ":"), ensure_ascii=False)
    html = tpl.replace("<!--META-->", f'<script type="application/json" id="meta">{meta}</script>')
    html = html.replace("<!--DATA-->", "\n".join(blocks))
    (OUT / "paddock_replay.html").write_text(html)
    return len(html.encode())


def verify(tracks):
    ref = parse_ref25()
    rows = ["| track | replay lap2 | ref25 lap2 | replay min_margin | ref25 min_margin | json KB | match |", "|---|---|---|---|---|---|---|"]
    ok = True
    for t in tracks:
        d = json.loads((DATA / f"{t}.json").read_text())
        rl, rm = ref[t]
        m = f"{d['lap2']:.3f}" == f"{rl:.3f}" and f"{d['min_margin']:.2f}" == f"{rm:.2f}"
        ok &= m
        kb = (DATA / f"{t}.json").stat().st_size / 1024
        assert kb < 300, (t, kb)
        rows.append(f"| {t} | {d['lap2']:.3f} | {rl:.3f} | {d['min_margin']:.2f} | {rm:.2f} | {kb:.0f} | {'OK' if m else 'MISMATCH'} |")
    # R-B3: B traces vs the scoring records (non-official ruler_v2.score standard lap)
    if SUMMARY.exists():
        S = json.loads(SUMMARY.read_text())
        rows += ["", "專精研究 B（不排名）：回放重跑的 lap2 對 ruler_v2.score 標準評分的 lap2", "",
                 "| track | mode | replay lap2 | score lap2 | match |", "|---|---|---|---|---|"]
        for t, ms in b_available().items():
            for m in ms:
                d = json.loads((DATA / f"{t}__B_{m}.json").read_text())
                sl = S.get(t, {}).get(m, {}).get("lap2")
                if m == "B4":
                    continue                         # checked against r_b4 below
                mt = sl is not None and f"{d['lap2']:.3f}" == f"{sl:.3f}"
                ok &= mt
                kb = (DATA / f"{t}__B_{m}.json").stat().st_size / 1024
                assert kb < 300, (t, m, kb)
                rows.append(f"| {t} | B-{m} | {d['lap2']:.3f} | {'' if sl is None else f'{sl:.3f}'} | {'OK' if mt else 'MISMATCH'} |")
    # R-G (frozen generalist, student + shield) and B4: replay lap2 vs the harness scoring records
    RS = ROOT / "results_v2" / "rg" / "summary.json"
    if RS.exists() and g_available():
        R = json.loads(RS.read_text())
        rows += ["", "R-G（學生＋shield；測試賽道的診斷回放，不是新的評分）與 B4：回放重跑的 lap2 對 harness 評分紀錄的 lap2", "",
                 "| track | who | replay lap2 | harness lap2 | match |", "|---|---|---|---|---|"]
        B4S = json.loads((ROOT / "results_v2" / "studies" / "B_study" / "r_b4" / "summary.json").read_text())
        for t in g_available():
            d = json.loads((DATA / f"{t}__R_G.json").read_text())
            sl = R[t]["G"]["lap2"]
            mt = f"{d['lap2']:.3f}" == f"{sl:.3f}"
            ok &= mt
            rows.append(f"| {t} | R-G | {d['lap2']:.3f} | {sl:.3f} | {'OK' if mt else 'MISMATCH'} |")
            if (DATA / f"{t}__B_B4.json").exists():
                d = json.loads((DATA / f"{t}__B_B4.json").read_text())
                sl = B4S[t]["lap2"]
                mt = f"{d['lap2']:.3f}" == f"{sl:.3f}"
                ok &= mt
                rows.append(f"| {t} | B4 | {d['lap2']:.3f} | {sl:.3f} | {'OK' if mt else 'MISMATCH'} |")
    (OUT / "lap2_check.md").write_text("\n".join(rows) + "\n")
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", action="store_true")
    ap.add_argument("--b", action="store_true", help="also (re)record the B_study traces (4 score tracks x E2/E1/E3) before packing")
    ap.add_argument("--b-only", action="store_true", help="record only the B traces (skip the 25 reference traces)")
    ap.add_argument("--g", action="store_true", help="record only the R-G (student+shield) and R-B4 traces on the 4 test tracks, then re-pack")
    a = ap.parse_args()
    DATA.mkdir(parents=True, exist_ok=True)
    tracks, groups = all_tracks()
    if a.g:
        jobs = [(t, "G") for t in B_TRACKS] + [(t, "B4") for t in B_TRACKS]
        with Pool(3, maxtasksperchild=1) as p:
            for res in p.imap_unordered(record, jobs):
                print("recorded", *res, flush=True)
    if not a.pack and not a.b_only and not a.g:
        with Pool(4, maxtasksperchild=1) as p:
            for res in p.imap_unordered(record, tracks):
                print("recorded", *res, flush=True)
    if a.b or a.b_only:
        jobs = [(t, m) for t in B_TRACKS for m in B_MODES]
        with Pool(3, maxtasksperchild=1) as p:
            for res in p.imap_unordered(record, jobs):
                print("recorded B", *res, flush=True)
    ok = verify(tracks)
    size = pack(tracks, groups)
    print(f"paddock_replay.html {size/1e6:.2f} MB; lap2 all match: {ok}")
    if size > 8e6 or not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
