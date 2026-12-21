"""P0 track preprocessing: ONE command regenerates everything and verifies bit reproducibility.

    <REPO>/.venv/bin/python -B scripts/p0_tracks.py [--workers 6]

Reads   data_v2/tracks/<name>/raw.csv   (fetched once by scripts/p0_fetch_tracks.py)
Writes  data_v2/tracks/<name>/{processed.npz, meta.json, curvature_clean.npz}
        report/p0_tracks.md, report/p0_manifest.sha256
Steps: build in place -> build again in a temp dir (fresh processes) -> compare sha256 of every
output, and suzuka/monza raw/processed/meta against v1 data/tracks -> run V2-M1..M5, M8..M11
checks that need no P1 code -> write the report.  Exit code 1 on any failure.
CPU only; at most 6 workers.
"""
import argparse
import hashlib
import multiprocessing as mp
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.dont_write_bytecode = True

import numpy as np  # noqa: E402
import yaml  # noqa: E402

import p0_checks as C  # noqa: E402
from ruler_v2 import track as T2  # noqa: E402
from harness_v2 import splits  # noqa: E402

DATA = ROOT / "data_v2" / "tracks"
OUTS = ("processed.npz", "meta.json", "curvature_clean.npz")


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def kappa_kin():
    """kappa_kin = tan(delta_max)/L (T.5.6 step 2).  v2 value from params_v2/gt3.yaml when it
    exists, else the v1 params/gt3.yaml (SDD: 'v2 takes its parameter value'; same by s5.2)."""
    for p in (ROOT / "params_v2" / "gt3.yaml", ROOT / "params" / "gt3.yaml"):
        if p.exists():
            y = yaml.safe_load(p.read_text())
            L = float(y["lf"]) + float(y["lr"])
            return T2.kappa_kin_from_params(float(y["delta_max"]), L), str(p.relative_to(ROOT)), \
                float(y["delta_max"]), L
    raise SystemExit("no gt3.yaml")


def build_one(a):
    out, name, kin = a
    out = Path(out)
    if out != DATA:
        (out / name).mkdir(parents=True, exist_ok=True)
        shutil.copyfile(DATA / name / "raw.csv", out / name / "raw.csv")
    T2.build_track(name, out, kin)
    return name, {f: sha(out / name / f) for f in OUTS}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    nw = max(1, min(6, args.workers))
    ctx = mp.get_context("spawn")
    exp = C.parse_t51()
    names = sorted(p.name for p in DATA.iterdir() if p.is_dir())
    assert len(names) == 25 and set(names) == set(exp), "track set != T.5.1"
    kin, kin_src, dmax, wb = kappa_kin()
    print(f"kappa_kin={kin:.6f} (R_kin={1/kin:.3f} m) from {kin_src}: delta_max={dmax}, L={wb:.3f}")
    fails = []
    log = []

    with ctx.Pool(nw) as pool:
        r1 = dict(pool.map(build_one, [(str(DATA), n, kin) for n in names]))
    tmp = Path(tempfile.mkdtemp(prefix="p0_rebuild_"))
    try:
        with ctx.Pool(nw) as pool:
            r2 = dict(pool.map(build_one, [(str(tmp), n, kin) for n in names]))
        nd = 0
        for n in names:
            for f in OUTS:
                if r1[n][f] != r2[n][f]:
                    nd += 1
                    fails.append(f"repro {n}/{f}")
        # also compare against files on disk before this run? (git diff covers); report:
        total = len(names) * len(OUTS)
        repro_line = f"BIT-REPRO run1 vs run2: {total - nd}/{total} files identical (sha256)"
        print(repro_line)
        log.append(repro_line)
        agg1 = hashlib.sha256("".join(f"{n}/{f}:{r1[n][f]}\n" for n in names for f in OUTS).encode()).hexdigest()
        agg2 = hashlib.sha256("".join(f"{n}/{f}:{r2[n][f]}\n" for n in names for f in OUTS).encode()).hexdigest()
        print(f"aggregate sha256 run1={agg1}\naggregate sha256 run2={agg2}")
        log.append(f"aggregate sha256 (all 75 outputs) run1 = `{agg1}`")
        log.append(f"aggregate sha256 (all 75 outputs) run2 = `{agg2}`")
        if agg1 != agg2:
            fails.append("aggregate")
        # V2-M3 vs v1
        v1 = ROOT / "data" / "tracks"
        for n in ("suzuka", "monza"):
            for f in ("raw.csv", "processed.npz", "meta.json"):
                same = sha(v1 / n / f) == sha(DATA / n / f)
                line = f"V2-M3 {n}/{f} == v1 data/tracks: {'identical' if same else 'DIFFERENT'}"
                print(line)
                log.append(line)
                if not same:
                    fails.append(line)

        # analysis
        with ctx.Pool(nw) as pool:
            res = pool.map(C.analyse_track, [(str(DATA), n, exp[n], kin) for n in names])
        res = {r["name"]: r for r in res}
        synth_tmp = tmp / "synth"
        synth_lines, synth_fails = C.synth_checks(synth_tmp, kin)
        fails += synth_fails
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # M8 groups
    grp = {n: exp[n]["group"] for n in names}
    sets = dict(train={n for n in names if grp[n] == "train"}, val={n for n in names if grp[n] == "val"},
                test={n for n in names if grp[n] == "test"})
    m8 = []
    m8.append(("(a) splits == T.5.1 group column", splits.TRAIN == sets["train"] and splits.VAL == sets["val"]
               and splits.TEST == sets["test"]))
    m8.append(("(b) disjoint, union == 25 dirs", splits.ALL == set(names)))
    m8.append(("(c) 17/4/4", (len(splits.TRAIN), len(splits.VAL), len(splits.TEST)) == (17, 4, 4)))
    m8.append(("(d) suzuka, monza in TEST", {"suzuka", "monza"} <= splits.TEST))
    m8.append(("(f) TEST_PUBLIC/TEST_FRESH disjoint, union == TEST",
               splits.TEST_PUBLIC | splits.TEST_FRESH == splits.TEST and not splits.TEST_PUBLIC & splits.TEST_FRESH))
    te = splits.TEST
    m8.append(("(e) test diversity", any(res[n]["ncross"] >= 1 for n in te) and any(exp[n]["vavg"] >= 50 for n in te)
               and any(exp[n]["minw"] <= 7.7 for n in te) and any(exp[n]["L"] >= 6500 for n in te)
               and any(exp[n]["L"] <= 4400 and exp[n]["vavg"] <= 36 for n in te)))
    for k, ok in m8:
        if not ok:
            fails.append("M8 " + k)
    # M9
    files, hits = C.m9_scan(names)
    if hits:
        fails.append(f"M9 hits {hits}")
    # M10, M11 set
    ov = sorted(n for n in names if res[n]["overlap_pairs"] > 0)
    if ov != ["suzuka"]:
        fails.append(f"M10 {ov}")
    spk = sorted(n for n in names if res[n]["n_spike"] > 0)
    if set(spk) != C.EXPECT_SPIKE:
        fails.append(f"M11(a) {spk}")
    for n in names:
        for f in res[n]["fails"]:
            fails.append(f"{n}: {f}")

    # ---------------- report
    L = []
    L.append("# P0 tracks summary (generated by scripts/p0_tracks.py; do not edit by hand)\n")
    L.append("Source: TUMFTM racetrack-database commit `e59595d1f3573b30d1ded6a08984935b957688e0` (SDD s4.1.1; "
             "fetched by scripts/p0_fetch_tracks.py, blob sha1 verified against the GitHub tree API), LGPL-3.0.\n")
    L.append(f"Spike detection (SDD T.5.6): kappa_kin = tan(delta_max)/L = {kin:.5f} 1/m (R_kin = {1/kin:.2f} m; "
             f"delta_max={dmax}, L={wb:.3f} m from `{kin_src}`).\n")
    L.append("Spacing = Euclidean distance between consecutive resampled points (incl. last -> first). "
             "Spike columns: runs = |kappa| >= kappa_kin merged into regions; `spike regions` = len <= 6 m and "
             "peak/env > 1.2; R_min = 1/max|kappa| before (kappa, processed.npz) / after (kappa_clean). "
             "`real hairpin` = a region that is NOT a spike (kept untouched), listed as (len m, p/env).\n")
    L.append("| # | track | group | L (m) | max gap (m) | mean gap (m) | min width (m) | crossings (T.5.1) | "
             "regions | spikes | R_min before | R_min after | real hairpin (kept) |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for i, n in enumerate(names, 1):
        r, e = res[n], exp[n]
        hp = "; ".join(f"({a}, {b})" for a, b, sp in r["regions"] if not sp) or "-"
        spk_s = "; ".join(f"({a}, {b})" for a, b, sp in r["regions"] if sp)
        cmark = f"{r['ncross']} ({e['ncross']})" + ("" if r["ncross"] == e["ncross"] else " MISMATCH")
        L.append(f"| {i} | {n} | {grp[n]} | {r['L']:.2f} | {r['max_gap']:.6f} | {r['mean_gap']:.6f} | {r['minw']:.3f} | "
                 f"{cmark} | {r['n_regions']} | {r['n_spike']}" + (f" [{spk_s}]" if spk_s else "") +
                 f" | {r['rmin_raw']:.2f} | {r['rmin_clean']:.2f} | {hp} |")
    L.append("")
    sz = res["suzuka"]["cross"][0]
    L.append(f"Suzuka crossing: s_a = {sz[0]:.2f} m, s_b = {sz[1]:.2f} m, angle = {sz[2]:.1f} deg "
             f"(T.5.1: 2545.8 / 4923.5 / 119.9).\n")
    L.append("## Splits (harness_v2/splits.py)\n")
    L.append("- test (4): " + ", ".join(sorted(splits.TEST)) + f"  (public: {', '.join(sorted(splits.TEST_PUBLIC))}; "
             f"fresh: {', '.join(sorted(splits.TEST_FRESH))})")
    L.append("- val (4): " + ", ".join(sorted(splits.VAL)))
    L.append("- train (17): " + ", ".join(sorted(splits.TRAIN)) + "\n")
    L.append("## Checks runnable in P0 (script, not pytest)\n")
    L.append("| check | result |\n|---|---|")
    mx = lambda k: max(res[n][k] for n in names)  # noqa: E731
    L.append(f"| V2-M1 raw sha256 prefix = T.5.1, == meta.raw_sha256, SOURCE.md has commit+sha, LICENSE present | "
             f"{'OK' if not any(f.startswith('M1 ') or f.startswith('M1(') for n in names for f in res[n]['fails']) else 'FAIL'} (25 tracks) |")
    L.append(f"| V2-M2 (i) max spacing <= 1 m | max over tracks = {mx('max_gap'):.9f} |")
    L.append(f"| V2-M2 (ii)-(vii) |L-N ds|<1e-9, L vs table <= 0.05, min width vs table <= 0.005, w>2, "
             f"(vi) r4 exact integral: (a) max |dtheta - int kappa ds|/ds = {mx('m2vi'):.2e} (< 5e-3), "
             f"(b) stored kappa vs spline {mx('m2vi_bk'):.2e}, theta {mx('m2vi_bth'):.2e} (<= 1e-9), finite | "
             f"{'OK' if not any(f.startswith('M2') for n in names for f in res[n]['fails']) else 'FAIL'} |")
    L.append(f"| T.5.1 R_min (uncleaned) vs table <= 0.05 | "
             f"{'OK' if not any('T51' in f for n in names for f in res[n]['fails']) else 'FAIL'} |")
    L.append(f"| V2-M3 rerun bit-identical (processed/meta/curvature_clean, 2 runs); suzuka/monza == v1 | see below |")
    L.append(f"| V2-M4 (a) counts vs T.5.1, (b) independent brute force, (c) suzuka positions | "
             f"{'OK' if not any('M4' in f for n in names for f in res[n]['fails']) else 'FAIL'}; "
             f"suzuka |ds_a|,|ds_b| = {res['suzuka']['suzuka_err'][0]:.3f}, {res['suzuka']['suzuka_err'][1]:.3f} m |")
    L.append(f"| V2-M5 (a) 2 laps, step 0.5 m, n in {{-1,0,1}}, stand-in = v1 windowed projection | "
             f"max |ds| = {mx('m5_s'):.2e} m, max |dn| = {mx('m5_n'):.2e} m, edge flags = {sum(res[n]['m5_edge'] for n in names)} |")
    L.append(f"| V2-M8 splits | " + "; ".join(f"{k} {'OK' if ok else 'FAIL'}" for k, ok in m8) + " |")
    L.append(f"| V2-M9 AST scan ({len(files)} files) | {'no hits' if not hits else hits} |")
    L.append(f"| V2-M10 band overlap set | {ov} |")
    L.append(f"| V2-M11 spike set (r4, 7 tracks) | {spk} (expected {sorted(C.EXPECT_SPIKE)}); regions match T.5.1 finding-2 table; "
             f"true hairpins kept (shanghai 12 m, yasmarina 2 m, sakhir 1 m): "
             f"{not any('M11(a)' in f for n in names for f in res[n]['fails'])} |")
    L.append(f"| V2-M11(b)/(b') clean: other 18 tracks kappa_clean == kappa; outside mask bit-identical; "
             f"in-mask |kappa_clean| <= 1.1 env (max ratio {max(res[n]['max_clean_ratio'] for n in names):.3f}); "
             f"sign flips inside masks = {sum(res[n]['mask_sign_flips'] for n in names)} | "
             f"{'OK' if not any('M11(b' in f for n in names for f in res[n]['fails']) else 'FAIL'} |")
    L.append(f"| net-turn preservation: max over all masks |sum(kappa_clean - kappa) ds| = "
             f"{max(res[n]['net_dev'] for n in names):.2e} rad (< 1e-9) | "
             f"{'OK' if not any('net turn' in f for n in names for f in res[n]['fails']) else 'FAIL'} |")
    L.append("")
    L.append("## T.5.6 step 6 masks (spike tracks): (samples, expansions)\n")
    for n in names:
        if res[n].get("mask_info"):
            L.append(f"- {n}: {res[n]['mask_info']}  regions(len m, p/env, spike)={res[n]['regions']}")
    L.append("")
    L.append("## Revisions applied (SDD T.11-after: T.12, r4, T.0.6 user-approved 2026-10-06)\n")
    L.append("- V2-M2(vi) now compares theta differences with the exact integral of kappa (and stored kappa/theta with the "
             "spline); 5e-3 unchanged, registered as TOL-M-HDG.")
    L.append("- V2-M11(a) expects 7 spike tracks and checks every region against the T.5.1 table; true hairpins must stay.")
    L.append("- T.5.6 step 6: mask expansion, one sign per mask (net heading change), net turn preserved; overlap raises.")
    L.append("- V2-M11(c)(i): 2 regions with 6 m < len <= pi R; (ii) both displacement directions; R=200 extra case.")
    L.append("")
    L.append("## Synthetic tracks (V2-M4(d)(e), M5(b), M11(c)); built in a temp dir, not stored in data_v2\n")
    L += [f"- {l}" for l in synth_lines]
    L.append("\n## Reproducibility\n")
    L += [f"- {l}" for l in log]
    L.append("\n## Result\n")
    L.append("P0 TRACKS " + ("PASS" if not fails else "FAIL: " + "; ".join(fails)))
    out = "\n".join(L) + "\n"
    (ROOT / "report").mkdir(exist_ok=True)
    (ROOT / "report" / "p0_tracks.md").write_text(out)
    man = "".join(f"{sha(p)}  {p.relative_to(ROOT)}\n" for p in sorted((ROOT / "data_v2").rglob("*")) if p.is_file())
    (ROOT / "report" / "p0_manifest.sha256").write_text(man)
    print(out)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
