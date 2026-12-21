"""Speed-profile statistics of B (R-B2 plan W3 and R-B2 ruler-measured lap2) on the 4 tracks.

python -B -m studies.B_study.gap.profile   (CPU).  Writes results_v2/studies/B_study/gap/profile.json / profile.md
Definitions (all computed here, no outside data):
  Fx_net = m*a_x + 0.5*rho*CdA*v^2 + F_roll      (net tyre longitudinal force, N)
  brake zone: Fx_net < -1000 N ; drive: Fx_net > 0 ; full throttle: Fx_net >= 0.95 * F_avail(v)
  F_avail = f_eng(v, measured gear) for the ruler trace; the best-gear envelope F_eff(v) for the OCP plan.
  corner minima: local minima of v(s) with topographic prominence >= 8 m/s.
"""
import json
import glob
from ..common import *  # noqa: F401,F403
from scipy.signal import find_peaks

GAPDIR = ROOT / "results_v2" / "studies" / "B_study" / "gap"
TRACKS = ["suzuka", "monza", "spa", "budapest"]
R2 = ROOT / "results_v2" / "studies" / "B_study" / "r_b2"


def load_plan(track):
    z = np.load(R2 / "ocp" / track / "W3_lsd1.0.npz")
    return z["s"], z["X"], z["dT"]


def load_meas(track):
    f = sorted(glob.glob(str(R2 / "scores" / "runs" / "B_study" / track / "*.standard.json")))[0]
    d = json.load(open(f))["standard"]
    r = d["resampled"]
    return {k: np.array(r[k]) for k in ("s", "t", "v", "a_x", "a_y", "gear", "n")}, d["lap2"]


def stats(s, v, Fxn, Favail, kappa, p, dt_per_s=None, L=None):
    """s [m] grid, v [m/s], Fxn net tyre Fx, Favail drive force available at (v,gear)."""
    ds = np.gradient(s)
    dt = ds / v
    # lap time: periodic trapezoid of 1/v (the plain sum of ds/v is biased by up to 0.8 % where v changes fast)
    vv = np.concatenate([v, v[:1]])
    ss = np.concatenate([s, [s[-1] + (s[-1] - s[-2])]])
    T = float(np.sum(0.5 * (1 / vv[:-1] + 1 / vv[1:]) * np.diff(ss)))
    brake = Fxn < -1000.0
    drive = Fxn > 0.0
    full = drive & (Fxn >= 0.95 * Favail)
    coast = ~brake & ~drive
    out = dict(T_int=float(T), vmax=float(v.max()), vmax_kmh=float(v.max() * 3.6), vmean_kmh=float(L / T * 3.6),
               frac_dist_full=float(ds[full].sum() / ds.sum()), frac_time_full=float(dt[full].sum() / T),
               frac_dist_brake=float(ds[brake].sum() / ds.sum()), frac_time_brake=float(dt[brake].sum() / T),
               frac_dist_partial=float(ds[drive & ~full].sum() / ds.sum()),
               frac_dist_coast=float(ds[coast].sum() / ds.sum()))
    # corners
    pk, pr = find_peaks(-v, prominence=8.0)
    out["corners"] = [dict(s=float(s[i]), vmin=float(v[i]), vmin_kmh=float(v[i] * 3.6), prom=float(q)) for i, q in zip(pk, pr["prominences"])]
    # brake zones: contiguous runs
    b = brake.astype(int)
    edges = np.flatnonzero(np.diff(np.concatenate([[b[-1]], b])) != 0)
    zones = []
    if len(edges):
        starts = [e for e in edges if b[e] == 1]
        for e in starts:
            j = e
            while b[j % len(b)] == 1 and j - e < len(b):
                j += 1
            n = j - e
            if n * float(np.mean(ds)) < 15.0:
                continue
            idx = np.arange(e, j) % len(b)
            zones.append(dict(s_start=float(s[e % len(b)]), v_start=float(v[e % len(b)]), v_end=float(v[idx[-1]]),
                              length=float(ds[idx].sum()), mean_decel=float(-(v[idx[-1]] ** 2 - v[e % len(b)] ** 2) / 2 / ds[idx].sum()),
                              peak_decel_g=float(-(Fxn[idx].min()) / p["m"] / 9.80665)))
    out["brake_zones"] = zones
    # speed classes
    for lo, hi, nm in ((0, 40, "lt40"), (40, 60, "40_60"), (60, 90, "gt60")):
        pass
    kmh = v * 3.6
    out["time_by_speed_kmh"] = {f"{lo}-{hi}": float(dt[(kmh >= lo) & (kmh < hi)].sum()) for lo, hi in
                                ((0, 100), (100, 150), (150, 200), (200, 250), (250, 400))}
    out["dist_by_speed_kmh"] = {f"{lo}-{hi}": float(ds[(kmh >= lo) & (kmh < hi)].sum()) for lo, hi in
                                ((0, 100), (100, 150), (150, 200), (200, 250), (250, 400))}
    return out


def main():
    GAPDIR.mkdir(parents=True, exist_ok=True)
    res = {}
    for tr in TRACKS:
        T, p = load(tr)
        P = prm.params_array(p)
        env = envelope(p)
        # ---- plan (OCP, W3)
        s, X, dT = load_plan(tr)
        v, Fx = X[2], X[6]
        Fxn = Fx  # plan Fx is the commanded tyre-side longitudinal force (before drag)
        Fav = np.interp(v, env["v"], env["F_eff"])
        pl = stats(s, v, Fxn, Fav, None, p, L=T.length)
        # ---- measured
        m, lap2 = load_meas(tr)
        sm, vm, ax, gear = m["s"], m["v"], m["a_x"], m["gear"].astype(int)
        Fxn_m = p["m"] * ax + 0.5 * p["rho"] * p["CdA"] * vm ** 2 + p["F_roll"]
        Fav_m = np.array([veh.f_eng(float(vv), int(g), P) if g >= 1 else 0.0 for vv, g in zip(vm, gear)])
        ms = stats(sm, vm, Fxn_m, Fav_m, None, p, L=T.length)
        ms["lap2"] = lap2
        # gear usage
        dtm = np.gradient(sm) / vm
        ms["gear_time_frac"] = {int(g): float(dtm[gear == g].sum() / dtm.sum()) for g in np.unique(gear) if g > 0}
        ms["frac_time_at_rpm_cut"] = float(dtm[np.array([veh.omega_e(float(vv), int(g), P) if g >= 1 else 0 for vv, g in zip(vm, gear)]) > 0.985 * p["omega_max"]].sum() / dtm.sum())
        # lateral accel stats
        ay = m["a_y"]
        ms["ay_p95_g"] = float(np.percentile(np.abs(ay), 95) / 9.80665)
        ms["ay_max_g"] = float(np.abs(ay).max() / 9.80665)
        ms["ax_brake_peak_g"] = float(-ax.min() / 9.80665)
        res[tr] = dict(plan=pl, meas=ms, T_plan=float(dT.sum()), L=float(T.length),
                       width_mean=float(np.mean(T.wL + T.wR)))
        print(tr, "plan T", round(dT.sum(), 3), "meas lap2", round(lap2, 3), "vmax meas", round(ms["vmax_kmh"], 1))
    (GAPDIR / "profile.json").write_text(json.dumps(res, indent=1))
    return res


if __name__ == "__main__":
    main()
