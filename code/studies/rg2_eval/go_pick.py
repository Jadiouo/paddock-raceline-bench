"""R-G2 GO: pick 60 gen + 60 osm auxiliary tracks, paired by (kmax, length) strata. Fixed seed. Only data_aux/tracks and train_set.json are read.
    python studies/rg2_eval/go_pick.py
"""
import json
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
SEED = 20251019
N = 60


def stats(t):
    z = np.load(ROOT / "data_aux" / "tracks" / t / "curvature_clean.npz")
    s, k = z["s"], np.abs(z["kappa_clean"])
    return float(np.max(k)), float(s[-1] - s[0])


def main():
    use = json.loads((ROOT / "data_aux/teacher/train_set.json").read_text())["usable"]
    S = {t: stats(t) for t in use}
    gen = sorted(t for t in use if t.startswith("gen_"))
    osm = sorted(t for t in use if t.startswith("osm_"))
    # Pairing: greedy closest-pair one-to-one matching gen -> osm on (kmax, log length), each standardised by the pooled spread
    # (N pairs).  Seeded jitter breaks ties.  This forces matched kmax / length (gen has more sharp corners and is longer).
    km = np.array([S[t][0] for t in use]); ln = np.log([S[t][1] for t in use])
    f = lambda t: np.array([(S[t][0] - km.mean()) / km.std(), (np.log(S[t][1]) - ln.mean()) / ln.std()])
    rng = np.random.default_rng(SEED)
    Fg = np.array([f(t) for t in gen]); Fo = np.array([f(t) for t in osm])
    C = np.sqrt(((Fg[:, None, :] - Fo[None, :, :]) ** 2).sum(-1)) + rng.random((len(gen), len(osm))) * 1e-6
    # greedy closest-pair matching: repeatedly take the globally closest unused (gen, osm) pair, N times
    Cw = C.copy(); pairs = []
    for _ in range(N):
        i, j = np.unravel_index(np.argmin(Cw), Cw.shape)
        pairs.append((i, j, Cw[i, j])); Cw[i, :] = np.inf; Cw[:, j] = np.inf
    G = sorted(gen[i] for i, _, _ in pairs); O = sorted(osm[j] for _, j, _ in pairs)
    pair_cost = np.array([x[2] for x in pairs])
    d = ROOT / "studies/rg2_eval/run/go_lists"
    (d / "gen60.txt").write_text("\n".join(G) + "\n"); (d / "osm60.txt").write_text("\n".join(O) + "\n")
    q = lambda v: [float(np.percentile(v, p)) for p in (25, 50, 75)]
    rep = {"seed": SEED, "pairing": "greedy closest-pair matching on standardised (kmax, ln length), 60 pairs", "pair_dist_max": float(pair_cost.max()), "pair_dist_mean": float(pair_cost.mean())}
    for nm, L in (("gen_all", gen), ("osm_all", osm), ("gen60", G), ("osm60", O)):
        rep[nm] = {"n": len(L), "kmax_q25_50_75": q([S[t][0] for t in L]), "len_q25_50_75": q([S[t][1] for t in L]),
                   "kmax_max": max(S[t][0] for t in L), "frac_kmax>=0.09": float(np.mean([S[t][0] >= 0.09 for t in L]))}
    (d / "go_pick_stats.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main()
