"""R-G2: auxiliary training tracks (data_aux/tracks: 150 OSM + 150 generated, names osm_<id> / gen_<nnn>) and the per-track episode
shares of the BC / DAgger rounds.  Training side only.

* Loading: every track load goes through `ruler_v2.track.load_track`, which reads the module variable `_DATA_DIR`.  `install_track_dir`
  builds a directory of symlinks (17 training + 4 validation tracks from data_v2/tracks, the requested auxiliary tracks from
  data_aux/tracks; NEVER a test-group track) and points `_DATA_DIR` at it.  No frozen file is touched.
* Names: auxiliary names must match osm_<digits> or gen_<3 digits>; test-, validation- and training-group names are refused here.
* Shares: `uniform` = every teacher track gets the same episodes; `hp` (sharp-corner weighting) tilts the auxiliary tracks by
  exp(lam * z), z = standardised share of track length with |kappa| >= 0.06; lam is solved so that the mixture's sharp-corner share
  equals the mean of the 17 TRAINING-group tracks (training-group statistics only; the auxiliary tracks' own h are used only as
  the tilt variable), with a cap on any single track's share.
"""
import os
import re
from pathlib import Path

import numpy as np

from harness_v2 import splits

AUX_RE = re.compile(r"^(osm_[0-9]+|gen_[0-9]{3})$")
KAPPA_SHARP = 0.06


def check_aux(names):
    out = []
    for t in names:
        t = t.strip().lower()
        if not t:
            continue
        if t in splits.TEST or t in splits.VAL or t in splits.TRAIN:
            raise SystemExit("refused: group track name given as an auxiliary track")
        if not AUX_RE.match(t):
            raise SystemExit("refused: auxiliary track name format")
        out.append(t)
    return out


def install_track_dir(dest, aux_root, aux_names, data_root=None):
    """Merged track directory (symlinks) and `ruler_v2.track._DATA_DIR` -> it.  Returns the directory."""
    import ruler_v2.track as T
    data_root = Path(data_root) if data_root else Path(T._DATA_DIR)
    dest, aux_root = Path(dest), Path(aux_root)
    aux_names = check_aux(aux_names)
    dest.mkdir(parents=True, exist_ok=True)
    for t in sorted(splits.TRAIN | splits.VAL):
        _link(data_root / t, dest / t)
    for t in aux_names:
        _link(aux_root / t, dest / t)
    if any(p.name in splits.TEST for p in dest.iterdir()):
        raise SystemExit("refused: test-group track in the merged directory")
    T._DATA_DIR = dest
    return dest


def _link(src, dst):
    if not src.is_dir():
        raise SystemExit(f"missing track directory {src.name}")
    if dst.is_symlink() or dst.exists():
        if dst.resolve() == src.resolve():
            return
        dst.unlink()
    os.symlink(src.resolve(), dst)


def sharp_fraction(track_dir, thr=KAPPA_SHARP):
    """Share of the track length with |kappa_clean| >= thr."""
    z = np.load(Path(track_dir) / "curvature_clean.npz")
    ds = np.gradient(z["s"])
    k = np.abs(z["kappa_clean"])
    return float((ds * (k >= thr)).sum() / ds.sum())


def _capped(raw, total, cap):
    """Shares proportional to `raw` summing to `total`, no entry above `cap` (excess redistributed proportionally)."""
    w = np.asarray(raw, float)
    out = np.zeros_like(w)
    free = np.ones(len(w), bool)
    left = total
    for _ in range(len(w)):
        sh = w[free] / w[free].sum() * left
        over = sh > cap
        if not over.any():
            out[free] = sh
            return out
        idx = np.where(free)[0][over]
        out[idx] = cap
        left -= cap * len(idx)
        free[idx] = False
    return out


def shares(train_teachers, aux_teachers, mode, data_root, aux_root, f_train=0.3, cap=0.05, teacher_share=None):
    """-> (dict base_track -> share summing to 1, info dict).
    uniform: 1/N each.  hp: the training-group teacher tracks get f_train in total (equal parts); the auxiliary tracks share 1 - f_train
    with weights exp(lam z) (capped at `cap` of the total), lam solved so that
    f_train * mean_h(train teachers) + sum(share_aux * h_aux) = mean_h(the 17 training-group tracks)."""
    tracks = list(train_teachers) + list(aux_teachers)
    if mode == "uniform" and teacher_share is not None:      # R-G2 V-w8: teacher tracks `teacher_share` in total (equal parts), aux tracks equal parts of the rest
        out = {t: teacher_share / len(train_teachers) for t in train_teachers}
        out.update({t: (1.0 - teacher_share) / len(aux_teachers) for t in aux_teachers})
        return out, {"mode": "uniform", "teacher_share": teacher_share, "n_tracks": len(tracks)}
    if mode == "uniform":
        return {t: 1.0 / len(tracks) for t in tracks}, {"mode": "uniform", "n_tracks": len(tracks)}
    from scipy.optimize import brentq
    h_star = float(np.mean([sharp_fraction(Path(data_root) / t) for t in sorted(splits.TRAIN)]))
    h_teach = float(np.mean([sharp_fraction(Path(data_root) / t) for t in train_teachers]))
    h_aux = np.array([sharp_fraction(Path(aux_root) / t) for t in aux_teachers])
    z = (h_aux - h_aux.mean()) / h_aux.std()

    def aux_shares(lam):
        return _capped(np.exp(lam * z), 1.0 - f_train, cap)

    def mix(lam):
        return f_train * h_teach + float((aux_shares(lam) * h_aux).sum())

    lam = brentq(lambda l: mix(l) - h_star, 0.0, 3.0)
    if lam > 1.0:
        raise SystemExit(f"hp weighting failed: lambda={lam:.3f} > 1 (stop and look)")
    sa = aux_shares(lam)
    out = {t: f_train / len(train_teachers) for t in train_teachers}
    out.update({t: float(s) for t, s in zip(aux_teachers, sa)})
    info = {"mode": "hp", "lambda": lam, "f_train": f_train, "cap": cap, "h06_target_17train": h_star, "h06_train_teachers": h_teach,
            "h06_aux_mean": float(h_aux.mean()), "h06_aux_std": float(h_aux.std()), "h06_mix": mix(lam),
            "aux_share_max": float(sa.max()), "aux_share_min": float(sa.min()), "n_capped": int((sa >= cap - 1e-12).sum()),
            "ess_aux": float(1.0 / ((sa / sa.sum()) ** 2).sum()), "n_tracks": len(tracks)}
    return out, info


def episode_table(share, total, mirror, rng):
    """{track or track@m: episodes}: expected total * share (split over the mirror twins), stochastic rounding (unbiased)."""
    out = {}
    for t, s in share.items():
        names = [t, t + "@m"] if mirror else [t]
        for n in names:
            e = total * s / len(names)
            k = int(np.floor(e))
            if rng.random() < e - k:
                k += 1
            if k:
                out[n] = k
    return out
