"""Validation numbers + figures for report/rg2_tracks.md  (stdout = markdown fragments, figures -> report/rg2_tracks/).
Reads: TRAIN tracks (data_v2), auxiliary tracks (data_aux).  Val tracks only through their signatures (NCC).
The held-out check goes through heldout_oracle.py: max NCC only."""
import json
import sys
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.stats import ks_2samp, wasserstein_distance

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
from common import ROOT, AUX_DIR, V2_DIR, NCC_AUX  # noqa: E402
from harness_v2 import guard, splits  # noqa: E402

FIG = ROOT / "report" / "rg2_tracks"
FIG.mkdir(parents=True, exist_ok=True)


def load(base, name):
    z = np.load(base / name / "processed.npz")
    k = np.load(base / name / "curvature_clean.npz")["kappa_clean"]
    return dict(x=z["x"], y=z["y"], kappa=k, w=z["wL"] + z["wR"], ds=float(z["s"][1] - z["s"][0]), name=name)


def metrics(t):
    return C.track_metrics(t["x"], t["y"], t["kappa"], t["w"], t["ds"])


def group(base, names):
    return [load(base, n) for n in names]


def main():
    train = group(V2_DIR, sorted(splits.TRAIN))
    osm = group(AUX_DIR, sorted(p.name for p in AUX_DIR.glob("osm_*")))
    gen = group(AUX_DIR, sorted(p.name for p in AUX_DIR.glob("gen_*")))
    G = {"train(17)": train, f"osm({len(osm)})": osm, f"gen({len(gen)})": gen, f"aux({len(osm) + len(gen)})": osm + gen}
    pooled = {k: np.concatenate([np.abs(t["kappa"]) for t in v]) for k, v in G.items()}
    thin = {k: np.concatenate([np.abs(t["kappa"])[::20] for t in v]) for k, v in G.items()}   # ~ 20 m apart
    ks_ = list(G)
    print("### |kappa| pooled distributions (1 m samples)\n")
    print("| pair | Wasserstein-1 [1/m] | KS D (all) | KS D (20 m thinned) | KS p (thinned) |\n|---|---|---|---|---|")
    for a, b in ((1, 0), (2, 0), (2, 1), (3, 0)):
        w1 = wasserstein_distance(pooled[ks_[a]], pooled[ks_[b]])
        k1 = ks_2samp(pooled[ks_[a]], pooled[ks_[b]])
        k2 = ks_2samp(thin[ks_[a]], thin[ks_[b]])
        print(f"| {ks_[a]} vs {ks_[b]} | {w1:.5f} | {k1.statistic:.3f} | {k2.statistic:.3f} | {k2.pvalue:.2g} |")
    # reference scale: train-vs-train leave-one-out Wasserstein (each train track vs the other 16)
    loo = []
    for i, t in enumerate(train):
        rest = np.concatenate([np.abs(u["kappa"]) for j, u in enumerate(train) if j != i])
        loo.append(wasserstein_distance(np.abs(t["kappa"]), rest))
    print(f"\nTrain leave-one-track-out W1 (one train track vs the other 16): median {np.median(loo):.5f}, max {np.max(loo):.5f}\n")
    # per-track metric tables
    keys = [("length_m", "length [m]"), ("straight_frac", "straight frac (|k|<0.002)"), ("longest_straight_m", "longest straight [m]"),
            ("kappa_max", "max |kappa| [1/m]"), ("w_mean", "mean total width [m]"), ("runup_m", "run-up s=0 -> first |k|>=0.004 [m]")]
    M = {k: [metrics(t) for t in v] for k, v in G.items()}
    print("| metric | " + " | ".join(f"{k} mean (min..max)" for k in ks_) + " |\n|---|" + "---|" * len(ks_))
    for key, lab in keys:
        cells = []
        for k in ks_:
            a = np.array([m[key] for m in M[k]])
            cells.append(f"{a.mean():.3g} ({a.min():.3g}..{a.max():.3g})")
        print(f"| {lab} | " + " | ".join(cells) + " |")
    # dkappa/ds
    def dk(v):
        return np.concatenate([np.abs(np.diff(np.concatenate([t["kappa"], t["kappa"][:1]])) / t["ds"]) for t in v])
    print("\n| |dk/ds| [1/m^2] | " + " | ".join(ks_) + " |\n|---|" + "---|" * len(ks_))
    for q in (50, 90, 95, 99):
        print(f"| p{q} | " + " | ".join(f"{np.percentile(dk(v), q):.2e}" for v in G.values()) + " |")
    print("\n| |kappa| upper tail [1/m] | " + " | ".join(ks_) + " |\n|---|" + "---|" * len(ks_))
    for q in (50, 90, 95, 99, 99.9):
        print(f"| pooled p{q} | " + " | ".join(f"{np.percentile(pooled[k], q):.4f}" for k in ks_) + " |")
    print("| pooled max | " + " | ".join(f"{pooled[k].max():.4f}" for k in ks_) + " |")
    print("| per-track max, median | " + " | ".join(f"{np.median([m['kappa_max'] for m in M[k]]):.4f}" for k in ks_) + " |")
    print("| per-track max, p90 | " + " | ".join(f"{np.percentile([m['kappa_max'] for m in M[k]], 90):.4f}" for k in ks_) + " |")
    print("| tracks with max >= 0.09 | " + " | ".join(f"{sum(m['kappa_max'] >= 0.09 for m in M[k])}/{len(M[k])}" for k in ks_) + " |")
    # ---- figure: |kappa| histograms
    fig, ax = plt.subplots(1, 2, figsize=(11, 4))
    bins = np.concatenate([[0], np.logspace(-4, np.log10(0.12), 40)])
    for (k, v), c in zip(pooled.items(), ("#1f77b4", "#d62728", "#2ca02c")):
        h, _ = np.histogram(v, bins=bins)
        ax[0].step(bins[1:], h / h.sum(), where="post", color=c, label=k)
        ax[1].plot(np.sort(v), np.linspace(0, 1, len(v)), color=c, label=k)
    ax[0].set_xscale("log"); ax[0].set_xlabel("|kappa| [1/m]"); ax[0].set_ylabel("fraction of samples"); ax[0].legend(); ax[0].set_title("|kappa| histogram (log bins)")
    ax[1].set_xlim(0, 0.12); ax[1].set_xlabel("|kappa| [1/m]"); ax[1].set_ylabel("CDF"); ax[1].set_title("|kappa| CDF"); ax[1].legend()
    fig.tight_layout(); fig.savefig(FIG / "kappa_hist.png", dpi=110); plt.close(fig)
    # ---- figure: metric scatter
    fig, ax = plt.subplots(1, 3, figsize=(13, 3.8))
    for (k, c) in zip(ks_, ("#1f77b4", "#d62728", "#2ca02c")):
        a = M[k]
        ax[0].scatter([m["length_m"] for m in a], [m["straight_frac"] for m in a], c=c, s=14, label=k)
        ax[1].scatter([m["length_m"] for m in a], [m["longest_straight_m"] for m in a], c=c, s=14)
        ax[2].scatter([m["length_m"] for m in a], [m["kappa_max"] for m in a], c=c, s=14)
    for i, (lab) in enumerate(("straight fraction", "longest straight [m]", "max |kappa| [1/m]")):
        ax[i].set_xlabel("length [m]"); ax[i].set_ylabel(lab)
    ax[1].axhline(2000, c="k", ls=":"); ax[2].axhline(C.KAPPA_KIN, c="k", ls=":")
    ax[0].legend(fontsize=8); fig.tight_layout(); fig.savefig(FIG / "metrics_scatter.png", dpi=110); plt.close(fig)
    # ---- shape grids
    for nm, v in (("osm", osm), ("gen", gen), ("train", train)):
        sel = v[:: max(1, len(v) // 12)][:12]
        fig, axs = plt.subplots(3, 4, figsize=(12, 9))
        for a, t in zip(axs.ravel(), sel):
            a.plot(np.r_[t["x"], t["x"][0]], np.r_[t["y"], t["y"][0]], lw=1.2)
            a.plot(t["x"][0], t["y"][0], "ro", ms=4)
            a.set_aspect("equal"); a.set_xticks([]); a.set_yticks([])
            a.set_title(f'{t["name"]}  {len(t["x"]) * t["ds"] / 1000:.2f} km', fontsize=9)
        for a in axs.ravel()[len(sel):]:
            a.axis("off")
        fig.tight_layout(); fig.savefig(FIG / f"shapes_{nm}.png", dpi=90); plt.close(fig)
    # ---- signature table (max NCC; test via oracle, val via harness signature function)
    refs_val = C.reference_signatures(sorted(splits.VAL))
    print("\n### Signature check (max NCC; pass = max NCC <= 0.6 for both groups)\n")
    rows = []
    with C.HeldoutOracle() as orc:
        for t in osm + gen:
            raw = np.loadtxt(AUX_DIR / t["name"] / "raw.csv", delimiter=",", comments="#")
            nh = orc.query(raw[:, 0], raw[:, 1])
            nv, _ = C.max_ncc(raw[:, 0], raw[:, 1], refs_val)
            m = metrics(t)
            rows.append(dict(name=t["name"], nh=nh, nv=nv, ok=bool(nh <= NCC_AUX and nv <= NCC_AUX), **m))
    n_ok = sum(r["ok"] for r in rows)
    print(f"{n_ok}/{len(rows)} auxiliary tracks pass (max NCC to test <= 0.6 and to val <= 0.6). "
          f"Max over all tracks: test {max(r['nh'] for r in rows):.3f}, val {max(r['nv'] for r in rows):.3f}.\n")
    print("| track | length m | straight | longest str. m | max kappa | NCC test <= 0.6 | NCC val <= 0.6 | pass |\n|---|---|---|---|---|---|---|---|")
    for r in rows:   # per-track continuous test/val NCC is deliberately NOT printed (booleans only)
        print(f"| {r['name']} | {r['length_m']:.0f} | {r['straight_frac']:.2f} | {r['longest_straight_m']:.0f} | {r['kappa_max']:.3f} | "
              f"{'yes' if r['nh'] <= NCC_AUX else 'NO'} | {'yes' if r['nv'] <= NCC_AUX else 'NO'} | {'yes' if r['ok'] else 'NO'} |")
    (ROOT / "data_aux" / "signature_check.json").write_text(json.dumps(
        [dict(name=r["name"], ncc_test_pass=bool(r["nh"] <= NCC_AUX), ncc_val_pass=bool(r["nv"] <= NCC_AUX), ok=r["ok"]) for r in rows], indent=1) + "\n")
    rep = json.loads((ROOT / "data_aux" / "osm_report.json").read_text())
    print("\n### Excluded / unselected OSM clusters (names; centre lat,lon)\n")
    for st in ("excluded_test_group", "excluded_val_group", "excluded_not_road_circuit", "excluded_not_road_circuit_review2"):
        print(f"**{st}** ({sum(r['status'] == st for r in rep)})\n")
        for r in rep:
            if r["status"] == st:
                print(f"- way {r['comp_min_way']}: {', '.join(r['names'][:3]) or '(no name)'} ({r['lat']:.3f}, {r['lon']:.3f}, {r['total_len_m']} m)")
        print()
    import subprocess
    old = {l.split("/")[-1] for l in subprocess.run(["git", "ls-tree", "--name-only", "rg2-tracks", "data_aux/tracks/"], cwd=ROOT,
                                                    capture_output=True, text=True).stdout.split() if "/osm_" in l}
    head = {l.split("/")[-1] for l in subprocess.run(["git", "ls-tree", "--name-only", "HEAD", "data_aux/tracks/"], cwd=ROOT,
                                                     capture_output=True, text=True).stdout.split() if "/osm_" in l}
    repl = {t["name"] for t in osm} - head          # refill tracks added after the review of 35bcbdd5
    print("### Admitted OSM tracks (all %d; NEW = added in this extension; names = OSM name tags of the cluster)\n" % len(osm))
    nm = {}
    for r in rep:
        if r.get("status") == "ok":
            nm[r["track"]] = (r["names"], r["lat"], r["lon"])
    for t in osm:
        mt = json.loads((AUX_DIR / t["name"] / "meta.json").read_text())
        n_, (la, lo) = mt["osm_names"], mt["centre_lat_lon"]
        print(f"- {'NEW ' if t['name'] not in old else ''}{'REPL ' if t['name'] in repl else ''}{t['name']}: {'; '.join(n_[:3]) or '(none)'} ({la:.3f}, {lo:.3f}, {len(t['x']) * t['ds']:.0f} m)")
    print()
    un = [r for r in rep if r["status"] == "valid_unnamed_not_selected"]
    print(f"**valid_unnamed_not_selected** ({len(un)}): valid circuits without any name tag, never selected: " + ", ".join(r["track"] for r in un) + "\n")
    # trial picks: per source the median-length track and the one with the largest max|kappa|
    picks = []
    for v in (osm, gen):
        ms = [metrics(t) for t in v]
        L = np.array([m["length_m"] for m in ms])
        picks.append(v[int(np.argmin(np.abs(L - np.median(L))))]["name"])
        km = np.array([m["kappa_max"] for m in ms])
        j = int(np.argmax(km))
        if v[j]["name"] in picks:
            j = int(np.argsort(-km)[1])
        picks.append(v[j]["name"])
    (ROOT / "data_aux" / "trial_picks.json").write_text(json.dumps(picks) + "\n")
    print("\ntrial picks:", picks, file=sys.stderr)


if __name__ == "__main__":
    main()
