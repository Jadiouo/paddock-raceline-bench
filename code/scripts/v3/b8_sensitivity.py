"""V3-B8 (SDD v3 s6.3): sensitivity of the lap time and of the minimum track margin to the unsourced roll parameters (R-2, D4).
Single-factor sweeps (roll gradient 0.8/1.2/1.8 deg/g, damping ratio 0.5/0.7/1.0, I_xs 230/500/600 kg m^2) and the 2^3 corner combinations,
on four NON-test tracks (austin, silverstone, zandvoort, brandshatch), with the v2 reference controller (2 laps).  Report only: no pass/fail criterion,
no parameter is chosen or tuned from these numbers (SDD v3 s3.6: parameters are never calibrated on lap times).
python3 -I -B scripts/v3/b8_sensitivity.py   (single process, ~3 min)"""
import itertools, json, math, os, sys
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
import numpy as np
import ruler_v3.params as p3, ruler_v3.sim as s3, ruler_v3.track as t3
from ruler_v2.controllers.reference import ReferenceController
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
TRACKS = ["austin", "silverstone", "zandvoort", "brandshatch"]
M = p3.load_params()["m"]
def rg(I): return math.sqrt(I / M)
GRAD, ZETA, IXS = (0.8, 1.2, 1.8), (0.5, 0.7, 1.0), (230.0, 500.0, 600.0)
def run(name, over):
    tr = t3.load_track(name); ctrl = ReferenceController(name)
    r = s3.run_policy(ctrl.act, tr, p3.load_params(over), record=False)
    return dict(valid=bool(r["valid"]), lap2=r["lap2"], min_margin=r["min_margin_lap2"], airborne=r["airborne_steps"])
base = dict(roll_gradient_deg_per_g=1.2, roll_damping_ratio=0.7, roll_gyration_radius_m=rg(500.0))
out = {}
for name in TRACKS:
    res = {"dyn_off": run(name, dict(dyn_body=False)), "base": run(name, dict(dyn_body=True, **base))}
    for g in GRAD: res[f"grad={g}"] = run(name, dict(base, roll_gradient_deg_per_g=g, dyn_body=True))
    for z in ZETA: res[f"zeta={z}"] = run(name, dict(base, roll_damping_ratio=z, dyn_body=True))
    for i in IXS: res[f"Ixs={i:g}"] = run(name, dict(base, roll_gyration_radius_m=rg(i), dyn_body=True))
    for g, z, i in itertools.product((GRAD[0], GRAD[2]), (ZETA[0], ZETA[2]), (IXS[0], IXS[2])):
        res[f"corner g={g} z={z} I={i:g}"] = run(name, dict(roll_gradient_deg_per_g=g, roll_damping_ratio=z, roll_gyration_radius_m=rg(i), dyn_body=True))
    out[name] = res
    print(name, "done", flush=True)
json.dump(out, open(os.path.join(ROOT, 'report', 'v3_b8_sensitivity.json'), 'w'), indent=1)
md = ["# V3-B8：R7b 無來源參數的敏感度（僅報告，無通過／失敗判準）", "",
      "參考控制器（v2 的，對 3D 與車體動態一無所知）、2 圈、非測試賽道。`Δ` ＝ 相對 `base`（梯度 1.2°/g、ζ 0.7、I_xs 500）的 lap2 變化百分比；`dyn_off→base` ＝ 開啟車體動態本身的效果（相對 `dyn_body=off`）。**這些數字不得用來挑選或校準任何參數**（SDD v3 §3.6）。", ""]
for name, res in out.items():
    b = res["base"]["lap2"]; o = res["dyn_off"]["lap2"]
    md += [f"## {name}", "", f"- dyn_body=off lap2 = {o:.3f} s；base lap2 = {b:.3f} s；dyn_off→base = {100*(b-o)/o:+.3f} %", "",
           "| 設定 | valid | lap2 (s) | Δ vs base (%) | min_margin_lap2 (m) | airborne |", "|---|---|---|---|---|---|"]
    for k, r in res.items():
        if k in ("dyn_off",): continue
        d = "" if r["lap2"] is None else f"{100*(r['lap2']-b)/b:+.4f}"
        md.append(f"| {k} | {r['valid']} | {r['lap2'] if r['lap2'] is None else round(r['lap2'], 3)} | {d} | {None if r['min_margin'] is None else round(r['min_margin'], 2)} | {r['airborne']} |")
    allv = [abs(100 * (r['lap2'] - b) / b) for k, r in res.items() if k not in ('dyn_off',) and r['lap2'] is not None]
    md += ["", f"- 全範圍最大 |Δ| = {max(allv):.4f} %（H3 的 0.3% 與 §3.6(4) 的 0.1% 對照）", ""]
open(os.path.join(ROOT, 'report', 'v3_b8_sensitivity.md'), 'w').write("\n".join(md))
