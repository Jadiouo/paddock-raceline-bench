"""Tables and the reading for studies/train_coverage/results.md.

    python -B studies/train_coverage/summarize.py [--run-dir DIR] > studies/train_coverage/run/summary_stdout.md      (not into a file outside run/: a new file in the plan's folder fails check V4)
    python -B studies/train_coverage/summarize.py --selftest      tests the rule, the bins, the thirds, the intervals and the correlation on invented numbers and checks the texts
                                                                   against PLAN.md (no file of a run is read)
    python -B studies/train_coverage/summarize.py --print-texts    prints the sentences of "What the paper may say" as they stand in PLAN.md (placeholders in angle brackets)

Reads the bin counts of the three replays (`run/replay_s<seed>/bin_counts.npz`, written by `replay.py`), the stored completion rows of the chosen versions
(`studies/aux_eval/run/eval_aux_alone.json`) and the smallest corner radius of every track (`studies/difficulty/tables/track_level.csv`).  Every number of the rule is an exact
fraction (integer counts), so a value on a threshold is decided without rounding.  The rule at the end is the one fixed in PLAN.md ("Reading rule").
"""
import argparse
import csv
import json
import math
import sys
from fractions import Fraction
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import coverage_lib as CL

Z = 1.959964
SEEDS = CL.SEEDS
# PLAN.md, "Reading rule": the numbers have no derivation and are fixed before any run
C_MEDIAN = Fraction(95, 100)        # outcome C: the median of Coverage_1 over the 234 tracks is at least this in every seed ...
C_P10 = Fraction(80, 100)           # ... and the 10th percentile is at least this in every seed
S_MEDIAN = Fraction(50, 100)        # outcome S: the median of Coverage_1 is below this ...
S_SEEDS = 2                         # ... in at least this many seeds
K1, K5 = 1, 5                       # a bin is covered by at least this many samples (Coverage_1, Coverage_5)

# The sentences below are copied verbatim into PLAN.md ("What the paper may say, by outcome"); `--selftest` checks that every one of them is there.  {name} is filled in from the runs.
TEXTS = {
    "common": "In outcomes C and P the paper may report, for each run, the share of 10 m bins of the centre line with at least one and with at least five training samples (a track and its mirrored twin together; median and tenth percentile over the 234 lightly trained tracks), the same for behaviour cloning and for the DAgger rounds separately, the number of tracks completed by the chosen version in each third of the tracks ordered by the share of bins with at least five samples (with Wilson 95 percent intervals), and the Spearman correlation between that share and the minimum corner radius. It may also give the median share of bins with at least one sample in the data of the whole run (behaviour cloning and all eight rounds): {all_med_list}; the chosen versions were fitted on part of these data only. These numbers are descriptions, with no threshold and no part in the reading. The paper may not say that coverage is a reason for the failures of the network, or that it is not (the thirds also differ in geometry, length and origin of the track, and the replay says nothing about the states the network reaches when it drives alone); may not say that the samples in a bin hold the situations in which the network meets that stretch at evaluation; may not say anything about the eight heavily trained tracks, the unused real tracks, the validation tracks or the test tracks (not replayed); and may not generalise beyond three runs of this recipe.",
    "C": "Outcome C. The training data of the chosen versions are not sparse along the lightly trained tracks at the level of one sample per 10 m bin: in the data that the chosen version of each run was fitted on (behaviour cloning and the DAgger rounds 1 to 5, 1 to 8 and 1 to 2 in runs 0, 1 and 2), with a track and its mirrored twin together and one sample enough for a bin to count, the median over the 234 tracks of the share of 10 m bins with at least one training sample is {med_list} in runs 0, 1 and 2 (at least 0.95 in all three), and the tenth percentile is {p10_list} (at least 0.80 in all three). The paper may say: for the median lightly trained track at least 95 percent of the 10 m bins hold a training sample, and the tenth percentile of the tracks reaches at least 80 percent. It may add the share of bins with at least five samples (median {c5_med_list}). The paper may not say that every track or all tracks are covered (the rule lets a tenth of the tracks fall below 0.80), that coverage explains the failures of the network on these tracks or that it does not, or that the training data hold the situations (speed, lateral position, heading, previous commands) that the network meets when it drives alone, and may not say more than this statement about positions along the centre line.",
    "S": "Outcome S. The training data of the chosen versions are sparse along the lightly trained tracks: in {n_sparse} of the 3 runs the median over the 234 tracks of the share of 10 m bins with at least one training sample is below 0.50 ({med_list} in runs 0, 1 and 2). The rule draws no conclusion on whether the paper keeps the words trained on and lightly trained, or the title; that is the author's decision, and nothing about them is changed in the paper until the author has decided. The numbers are in the results file. The paper may not, on the strength of this reading, say that the tracks were not trained on, that sparse coverage explains the failures of the network, or that it does not.",
    "P": "Outcome P. The coverage in the data of the chosen versions is partial: the median over the 234 tracks of the share of 10 m bins with at least one training sample (a track and its mirrored twin together, one sample enough for a bin to count) is {med_list} in runs 0, 1 and 2, and the tenth percentile is {p10_list}; this is neither at least 0.95 and 0.80 in all three runs nor below 0.50 in two of them. The paper may report these shares and may say that the training data cover part of the centre lines of the lightly trained tracks. It may not say that the tracks are covered, that they are barely covered, that coverage explains the failures of the network, or that it does not.",
    "none": "No reading. A validity check failed or was not run, a run is missing, or an evaluation row is an error row, so the rule is not applied. The results of the replay are not reported in the paper as a result; the failed check and its output are reported in the results file, and nothing is concluded.",
}


# ---------------------------------------------------------------------------------------------- exact statistics
def percentile(values, num, den):
    """Linear interpolation between order statistics (the default of numpy.percentile), exact for Fractions: position (n - 1) * num / den."""
    v = sorted(values)
    pos = Fraction((len(v) - 1) * num, den)
    lo = pos.numerator // pos.denominator
    hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (pos - lo)


def median(values):
    return percentile(values, 50, 100)


def classify(med, p10):
    """med, p10: seed -> Fraction (median and 10th percentile of Coverage_1 over the 234 tracks).  C, S or P.  Exact."""
    if all(med[s] >= C_MEDIAN and p10[s] >= C_P10 for s in med):
        return "C"
    if sum(1 for s in med if med[s] < S_MEDIAN) >= S_SEEDS:
        return "S"
    return "P"


def reading(letter, gate):
    """Order: No reading (a failed or missing check), then the letter.  Returns (letter shown, with the text `common`)."""
    if gate or letter is None:
        return "none", False
    return letter, letter in ("C", "P")


def render(text, **kw):
    for k, v in kw.items():
        text = text.replace("{" + k + "}", str(v))
    return text


def wilson(k, n):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + Z * Z / n
    c = (p + Z * Z / (2 * n)) / d
    h = Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def ci(k, n):
    lo, hi = wilson(k, n)
    return f"{k} / {n} ({100 * lo:.1f} to {100 * hi:.1f} %)"


def avg_ranks(values):
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for t in range(i, j + 1):
            ranks[order[t]] = (i + j) / 2.0 + 1.0
        i = j + 1
    return ranks


def spearman(x, y):
    """Pearson correlation of the average ranks (ties share the mean rank); nan if one variable is constant."""
    rx, ry = np.array(avg_ranks(list(x))), np.array(avg_ranks(list(y)))
    if rx.std() == 0 or ry.std() == 0:
        return float("nan")
    return float(np.corrcoef(rx, ry)[0, 1])


def thirds(tracks, key):
    """The tracks ordered by key (ascending), ties by track name, cut into three equal parts."""
    order = sorted(tracks, key=lambda t: (key[t], t))
    assert len(order) % 3 == 0
    m = len(order) // 3
    return [order[:m], order[m:2 * m], order[2 * m:]]


# ---------------------------------------------------------------------------------------------- coverage of one track
def covered(counts, k):
    return Fraction(int((np.asarray(counts) >= k).sum()), len(counts))


def track_metrics(orig, twin, chosen_tag):
    """orig, twin: stage -> count array (10 m bins) of the original track and of its mirrored twin (every stage of CL.STAGES present).  The twin is mapped back onto the original
    track: the same position s, the same direction (mirror.py), so the samples of the two are added bin by bin.  Returns exact fractions."""
    def total(stages, which):
        out = 0
        for s in stages:
            out = out + (orig[s] if which in ("union", "orig") else 0) + (twin[s] if which in ("union", "twin") else 0)
        return np.asarray(out)
    k = int(chosen_tag.replace("dagger", ""))
    chosen = ["bc0", "bc1"] + [f"dagger{r}" for r in range(1, k + 1)]
    dag = [f"dagger{r}" for r in range(1, k + 1)]
    allst = CL.STAGES
    # c1, c5 and the splits are of the data the chosen version was fitted on (behaviour cloning and the rounds 1 to k): the primary quantity; *_all is the data of the whole run
    return {"n_bins": len(orig["bc0"]), "c1": covered(total(chosen, "union"), K1), "c5": covered(total(chosen, "union"), K5),
            "c1_bc": covered(total(["bc0", "bc1"], "union"), K1), "c1_dagger": covered(total(dag, "union"), K1),
            "c1_orig": covered(total(chosen, "orig"), K1), "c1_twin": covered(total(chosen, "twin"), K1),
            "c1_all": covered(total(allst, "union"), K1), "c5_all": covered(total(allst, "union"), K5)}


def load_seed(run, s):
    d = Path(run) / f"replay_s{s}"
    if not (d / "bin_counts.npz").exists():
        return None
    z = np.load(d / "bin_counts.npz")
    meta = json.loads((d / "meta.json").read_text())
    names = sorted({k.split("|")[1] for k in z.files if not k.split("|")[1].endswith("@m")})
    out = {}
    for t in names:
        nb = CL.n_bins(meta["lengths"][t])
        get = lambda st, name: z[f"{st}|{name}"] if f"{st}|{name}" in z.files else np.zeros(nb, dtype=np.int64)
        out[t] = track_metrics({st: get(st, t) for st in CL.STAGES}, {st: get(st, t + "@m") for st in CL.STAGES}, CL.CHOSEN[s])
    return out


def distribution(vals):
    v = sorted(vals)
    return [v[0], percentile(v, 10, 100), percentile(v, 25, 100), median(v), percentile(v, 75, 100), percentile(v, 90, 100), v[-1]]


# ---------------------------------------------------------------------------------------------- helpers
def f4(x):
    return f"{float(x):.6f}"


def lst(xs):
    xs = [f4(x) for x in xs]
    return ", ".join(xs[:-1]) + " and " + xs[-1]


def table(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "|".join("---" for _ in head) + "|"]
    out += ["| " + " | ".join(str(x) for x in r) + " |" for r in rows]
    return "\n".join(out)


# ---------------------------------------------------------------------------------------------- selftest
def selftest():
    ok = True

    def chk(name, got, want):
        nonlocal ok
        ok &= got == want
        print(f"{'ok  ' if got == want else 'FAIL'} {name}: expected {want}, got {got}")

    F = Fraction
    # bins: floor(L / 10 m) bins, the remainder joins the last one
    chk("L = 95 m: 9 bins", CL.n_bins(95.0), 9)
    chk("L = 100 m: 10 bins", CL.n_bins(100.0), 10)
    chk("a position in the remainder (92 m of 95 m) is in the last bin, 8", int(CL.bin_index([92.0], 95.0)[0]), 8)
    chk("position 0 is bin 0, position 9.999 is bin 0, 10.0 is bin 1", [int(i) for i in CL.bin_index([0.0, 9.999, 10.0], 95.0)], [0, 0, 1])
    chk("wrapping: 95.0 + 12 m is bin 1; a small negative position wraps to the last bin", [int(i) for i in CL.bin_index([107.0, -0.5], 95.0)], [1, 8])
    chk("a negative position that rounds to L is in the last bin", int(CL.bin_index([-1e-18], 95.0)[0]), 8)
    c = CL.bin_counts([1.0, 2.0, 11.0, 94.0, 95.5, 189.0], 95.0)
    chk("bin_counts: 9 bins, 3 in bin 0 (1.0, 2.0, 95.5 wraps to 0.5), 1 in bin 1, 2 in the last (94.0, 189.0 wraps to 94)", [int(x) for x in c], [3, 1, 0, 0, 0, 0, 0, 0, 2])
    # metrics of a track: the twin is added bin by bin
    nb = 9
    z = np.zeros(nb, dtype=np.int64)
    orig = {s: z.copy() for s in CL.STAGES}
    twin = {s: z.copy() for s in CL.STAGES}
    orig["bc0"][:5] = 1                                   # bins 0-4 by the original in BC
    twin["bc1"][3:7] = 1                                  # bins 3-6 by the twin in BC: the union covers 0-6
    orig["dagger2"][7] = 5                                # bin 7 in round 2, five samples
    twin["dagger6"][8] = 4                                # bin 8 in round 6, four samples
    m = track_metrics(orig, twin, "dagger5")
    chk("Coverage_1 of the whole run, the union: 9 of 9 bins", m["c1_all"], F(9, 9))
    chk("Coverage_5 of the whole run: only bin 7 has 5 samples", m["c5_all"], F(1, 9))
    chk("BC only: bins 0-6", m["c1_bc"], F(7, 9))
    chk("DAgger rounds 1 to 5 only (the chosen version dagger5): bin 7", m["c1_dagger"], F(1, 9))
    chk("original only, data of dagger5: bins 0-4 and 7", m["c1_orig"], F(6, 9))
    chk("twin only, data of dagger5: bins 3-6 (round 6 is not in it)", m["c1_twin"], F(4, 9))
    chk("primary Coverage_1, data of the chosen version dagger5: round 6 is not in it, bin 8 is missing", m["c1"], F(8, 9))
    chk("primary Coverage_5, data of dagger5", m["c5"], F(1, 9))
    chk("a late round changes the whole run but not the primary: dagger8 includes bin 8", track_metrics(orig, twin, "dagger8")["c1"], F(9, 9))
    # exact percentiles
    v = [F(i, 234) for i in range(1, 235)]
    chk("10th percentile of 234 values: position 23.3, v[23] + 0.3 (v[24] - v[23])", percentile(v, 10, 100), F(24, 234) + F(3, 10) * F(1, 234))
    chk("median of 234 values: mean of the 117th and 118th", median(v), F(235, 2 * 234))
    chk("median of three values", median([F(1, 10), F(9, 10), F(5, 10)]), F(5, 10))
    # the rule: exact thresholds
    def sd(a, b, c):
        return {0: a, 1: b, 2: c}
    hi, lo = F(95, 100), F(80, 100)
    just = F(95, 100) - F(1, 10 ** 6)
    chk("C: all three seeds exactly on the thresholds", classify(sd(hi, hi, hi), sd(lo, lo, lo)), "C")
    chk("a median just below 0.95 in one seed gives P", classify(sd(hi, just, hi), sd(lo, lo, lo)), "P")
    chk("a 10th percentile just below 0.80 in one seed gives P", classify(sd(hi, hi, hi), sd(lo, lo - F(1, 10 ** 6), lo)), "P")
    h5 = F(50, 100)
    chk("S: two seeds with a median below 0.50", classify(sd(h5 - F(1, 1000), h5 - F(1, 1000), hi), sd(lo, lo, lo)), "S")
    chk("a median exactly 0.50 is not below 0.50: P", classify(sd(h5, h5, h5), sd(F(0), F(0), F(0))), "P")
    chk("S needs two seeds: one seed below 0.50 gives P", classify(sd(h5 - F(1, 1000), hi, hi), sd(lo, lo, lo)), "P")
    chk("all three below 0.50 gives S", classify(sd(F(1, 10), F(2, 10), F(3, 10)), sd(F(0), F(0), F(0))), "S")
    chk("C is not given when one 10th percentile is low even if the medians are 1", classify(sd(F(1), F(1), F(1)), sd(F(1), F(1), F(79, 100))), "P")
    chk("a failed gate gives No reading, also when the letter is C", reading("C", ["check V1 not passed"]), ("none", False))
    chk("no letter gives No reading", reading(None, []), ("none", False))
    chk("the text common is printed for C and P only", [reading(x, [])[1] for x in ("C", "P", "S")], [True, True, False])
    # thirds, ties by name
    names = [f"t{i:03d}" for i in range(234)]
    key = {n: F(i // 6, 40) for i, n in enumerate(names)}          # many ties
    th = thirds(names, key)
    chk("thirds: three parts of 78", [len(x) for x in th], [78, 78, 78])
    key2 = {n: F(1) for n in names}
    chk("thirds: all equal values are cut by track name", [x[0] for x in thirds(names[::-1], key2)], ["t000", "t078", "t156"])
    chk("thirds: ordered by value", max(key[t] for t in th[0]) <= min(key[t] for t in th[1]) <= max(key[t] for t in th[1]) <= min(key[t] for t in th[2]), True)
    # intervals and correlation
    lo9, hi9 = wilson(0, 9)
    chk("Wilson 95 % interval of 0 of 9 reaches 30 percent (paper: Section 5.2)", [round(lo9, 3), round(hi9, 3)], [0.0, 0.299])
    lo5, hi5 = wilson(5, 10)
    chk("Wilson interval of 5 of 10 is symmetric", abs((lo5 + hi5) / 2 - 0.5) < 1e-12, True)
    chk("Spearman: monotone increasing", spearman([1, 2, 3, 4], [10, 20, 30, 45]), 1.0)
    chk("Spearman: monotone decreasing", spearman([1, 2, 3, 4], [9, 7, 5, 1]), -1.0)
    chk("average ranks with ties", avg_ranks([3, 1, 3, 2]), [3.5, 1.0, 3.5, 2.0])
    chk("Spearman of a constant is nan", math.isnan(spearman([1, 1, 1], [1, 2, 3])), True)
    try:
        from scipy.stats import spearmanr
        xs, ys = [1, 2, 2, 3, 5, 5, 5, 8], [4, 1, 3, 3, 9, 2, 7, 7]
        chk("Spearman with ties equals scipy", round(spearman(xs, ys), 10), round(float(spearmanr(xs, ys)[0]), 10))
    except ImportError:
        print("skip scipy comparison (scipy not installed)")
    # the texts of the plan
    plan = (HERE / "PLAN.md").read_text()
    flat = " ".join(plan.split())
    ph = dict(all_med_list="<all_med_list>", med_list="<med_list>", p10_list="<p10_list>", c5_med_list="<c5_med_list>", n_sparse="<n_sparse>")
    for k, v in TEXTS.items():
        chk(f"text '{k}' is in PLAN.md verbatim", " ".join(render(v, **ph).split()) in flat, True)
    import validity_check as VC
    chk("validity_check.py --selftest", VC.selftest(), 0)
    return 0 if ok else 1


# ---------------------------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", default=str(HERE / "run"))
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--print-texts", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if a.print_texts:
        ph = dict(all_med_list="<all_med_list>", med_list="<med_list>", p10_list="<p10_list>", c5_med_list="<c5_med_list>", n_sparse="<n_sparse>")
        for k, v in TEXTS.items():
            print(f"[{k}]\n{render(v, **ph)}\n")
        return 0
    run = Path(a.run_dir)
    import validity_check as VC
    L = []
    w = L.append
    w("# Training coverage of the lightly trained tracks: results\n")
    w("Plan: `studies/train_coverage/PLAN.md`, committed before the replay was run. The networks are the three training runs of the paper (V-w8, seeds 0, 1, 2); the training samples are those "
      "of a deterministic replay of the episode collection (`replay.py`), counted in 10 m bins of the centre line of each of the 234 lightly trained tracks, a track and its mirrored twin together. "
      "Raw counts: `run/replay_s<seed>/bin_counts.npz`; per-track values: `run/coverage_tracks.csv`. This is a description of the training data; it is not an evaluation of any network, and no test track was touched.\n")

    # ---- validity
    w("## Validity checks\n")
    res = VC.all_checks(run)
    gate = []
    for k, (rows, ok) in res.items():
        w(f"**{k}**: " + ("passed" if ok else "not run" if ok is None else "NOT passed") + "\n")
        w(table(["check", "result"], rows) + "\n")
        if ok is not True:
            gate.append(f"validity check {k} {'not run' if ok is None else 'not passed'}")

    # ---- run record
    w("## Run record\n")
    rows = []
    for s in SEEDS:
        d = run / f"replay_s{s}"
        sm = json.loads((d / "summary.json").read_text()) if (d / "summary.json").exists() else {}
        mt = json.loads((d / "meta.json").read_text()) if (d / "meta.json").exists() else {}
        st = (d / "start.txt").read_text().splitlines() if (d / "start.txt").exists() else []
        rows.append((s, st[0] if st else "n/a", st[1] if len(st) > 1 else "n/a", (d / "exit.txt").read_text().strip() if (d / "exit.txt").exists() else "n/a",
                     f"{mt['wall_s']:.0f}" if mt else "n/a", f"{sm['parent_hwm_mb']:.0f}" if sm else "n/a", mt.get("method_sha256", "n/a")[:16],
                     f"{mt['positions_bytes'] / 1e6:.1f} MB, {'kept' if mt.get('positions_kept') else 'not kept (counts only)'}" if mt else "n/a"))
    w(table(["seed", "started", "ended", "exit", "wall s", "parent peak MB", "method_sha256", "positions file"], rows) + "\n")

    # ---- load
    data = {s: load_seed(run, s) for s in SEEDS}
    miss = [s for s in SEEDS if data[s] is None]
    if miss:
        gate.append(f"seeds {miss}: no bin counts")
    ev = json.loads((ROOT / "studies/aux_eval/run/eval_aux_alone.json").read_text())
    done = {s: {r["track"]: int(r["valid"]) for r in ev["students"] if r["kind"] == f"s{s}" and r["group"] == "AUX-TRAINED"} for s in SEEDS}
    n_err = sum(1 for r in ev["students"] if r.get("error"))
    if n_err:
        gate.append(f"{n_err} error rows in eval_aux_alone.json")
    rmin = {}
    with open(ROOT / "studies/difficulty/tables/track_level.csv") as f:
        for r in csv.DictReader(f):
            if r["group"] == "aux_train234":
                rmin[r["track"]] = float(r["r_min_smooth5_m"])

    ok_seeds = [s for s in SEEDS if data[s] is not None]
    names_ok = all(set(done[s]) == set(data[s]) == set(rmin) for s in ok_seeds)
    if not names_ok:
        gate.append("the track names of the replay, of eval_aux_alone.json and of track_level.csv are not the same")
    med, p10 = {}, {}
    for s in ok_seeds:
        v1 = [m["c1"] for m in data[s].values()]
        med[s], p10[s] = median(v1), percentile(v1, 10, 100)
    letter = classify(med, p10) if not miss else None
    code, with_common = reading(letter, gate)

    # ---- reading
    w("## Reading (rule of PLAN.md, applied literally)\n")
    all_med = [median([m["c1_all"] for m in data[s].values()]) for s in ok_seeds]       # description: the data of the whole run
    c5_med = [median([m["c5"] for m in data[s].values()]) for s in ok_seeds]
    if code == "none":
        w("**No reading: " + "; ".join(gate or ["a seed is missing"]) + ".**\n")
        w(TEXTS["none"] + "\n")
    else:
        n_sparse = sum(1 for s in SEEDS if med[s] < S_MEDIAN)
        w(f"Outcome letter: **{code}**\n\n" + render(TEXTS[code], med_list=lst([med[s] for s in SEEDS]), p10_list=lst([p10[s] for s in SEEDS]), c5_med_list=lst(c5_med),
                                                     n_sparse=n_sparse, all_med_list=lst(all_med)) + "\n")
        if with_common:
            w(render(TEXTS["common"], all_med_list=lst(all_med)) + "\n")

    if not ok_seeds:
        w("## Coverage\n\nNot available (no replay found).\n")
        print("\n".join(L))
        return 0

    # ---- primary
    w("## Primary quantity: Coverage_1 of the 234 tracks, data the chosen version was fitted on\n")
    w("Coverage_1 of a track = the share of its 10 m bins with at least one training sample, in the data that the chosen version of the run was fitted on (behaviour cloning and the rounds 1 to 5, 1 to 8 and 1 to 2 in runs 0, 1, 2; a track and its mirrored twin together). "
      "Rule: C if in all three seeds the median is at least 0.95 and the 10th percentile at least 0.80; S if in at least two seeds the median is below 0.50; P otherwise.\n")
    head = ["seed", "tracks", "min", "10th percentile", "25th", "median", "75th", "90th", "max", "tracks with Coverage_1 = 1"] + (["median >= 0.95 and 10th >= 0.80", "median < 0.50"] if code != "none" else [])
    rows = []
    for s in ok_seeds:
        v = [m["c1"] for m in data[s].values()]
        d = distribution(v)
        rows.append((s, len(v)) + tuple(f4(x) for x in d) + (sum(1 for x in v if x == 1),)
                    + (("yes" if med[s] >= C_MEDIAN and p10[s] >= C_P10 else "no", "yes" if med[s] < S_MEDIAN else "no") if code != "none" else ()))
    w(table(head, rows) + "\n")

    w("### Coverage_5 (at least five samples per bin; description)\n")
    rows = []
    for s in ok_seeds:
        d = distribution([m["c5"] for m in data[s].values()])
        rows.append((s,) + tuple(f4(x) for x in d))
    w(table(["seed", "min", "10th percentile", "25th", "median", "75th", "90th", "max"], rows) + "\n")

    w("### Behaviour cloning and DAgger rounds separately, original and twin separately (Coverage_1, data the chosen version was fitted on; description)\n")
    w("Behaviour cloning is the teacher driving with action noise; the DAgger rounds are the network driving, with the teacher's action in place of the network's with probability beta (0.3 in round 1, halved every round). "
      "The last two columns count each track without its mirrored twin and the twin alone (the twin is the same road driven as its mirror image, with mirrored observations, so it is a different input to the network).\n")
    rows = []
    for s in ok_seeds:
        cells = [s]
        for key in ("c1_bc", "c1_dagger", "c1_orig", "c1_twin"):
            v = [m[key] for m in data[s].values()]
            cells.append(f"{f4(median(v))} / {f4(percentile(v, 10, 100))}")
        rows.append(tuple(cells))
    w(table(["seed", "behaviour cloning: median / 10th percentile", "DAgger rounds up to the chosen one: median / 10th percentile", "original track alone: median / 10th", "mirrored twin alone: median / 10th"], rows) + "\n")

    w("### The data of the whole run (description)\n")
    w("The version saved as `policy_alone.npz` is dagger5, dagger8 and dagger2 in runs 0, 1 and 2 (appendix, Table G7). A network of round k was fitted on behaviour cloning and the rounds 1 to k only; the data of the whole run "
      "(behaviour cloning and all eight rounds) hold more than that network saw. The same quantities for the whole run:\n")
    rows = []
    for s in ok_seeds:
        v1 = [m["c1_all"] for m in data[s].values()]
        v5 = [m["c5_all"] for m in data[s].values()]
        rows.append((s, CL.CHOSEN[s], f"{f4(median(v1))} / {f4(percentile(v1, 10, 100))}", f"{f4(median(v5))} / {f4(percentile(v5, 10, 100))}"))
    w(table(["seed", "chosen version", "Coverage_1: median / 10th percentile", "Coverage_5: median / 10th percentile"], rows) + "\n")

    if not names_ok:
        w("## Coverage and completion\n\nNot available (the track names differ between the files).\n")
        print("\n".join(L))
        return 0

    # ---- completion
    w("## Coverage and completion (description; no threshold, not part of the reading)\n")
    w("Completion is that of the chosen version, driving alone, two laps from the start line, queried at every control step (`studies/aux_eval/run/eval_aux_alone.json`; 103, 108 and 75 of 234 in the paper's Table 2). "
      "The 234 tracks of each run are ordered by Coverage_5 (ascending, ties by track name) of the data the chosen version was fitted on, and cut into three parts of 78; the same with the Coverage_5 of the whole run is shown next to it. Intervals are Wilson 95 percent.\n")
    for title, key in (("Coverage_5 of the data the chosen version was fitted on", "c5"), ("Coverage_5 of the data of the whole run", "c5_all")):
        w(f"### Thirds by {title}\n")
        rows = []
        for s in ok_seeds:
            th = thirds(list(data[s]), {t: data[s][t][key] for t in data[s]})
            cells = [s]
            for part in th:
                cells.append(f"{ci(sum(done[s][t] for t in part), len(part))}; Coverage_5 {f4(min(data[s][t][key] for t in part))} to {f4(max(data[s][t][key] for t in part))}")
            cells.append(ci(sum(done[s].values()), len(done[s])))
            rows.append(tuple(cells))
        w(table(["seed", "lowest third", "middle third", "highest third", "all 234"], rows) + "\n")
    w("### Spearman correlation of Coverage_5 with the minimum corner radius (`r_min_smooth5_m`, `studies/difficulty/tables/track_level.csv`)\n")
    rows = []
    for s in ok_seeds:
        ts = sorted(data[s])
        x5 = [data[s][t]["c5"] for t in ts]
        x5c = [data[s][t]["c5_all"] for t in ts]
        r = [rmin[t] for t in ts]
        rows.append((s, len(ts), f"{spearman(x5, r):+.3f}", f"{spearman(x5c, r):+.3f}"))
    w(table(["seed", "tracks", "rho, data the chosen version was fitted on", "rho, data of the whole run"], rows) + "\n")
    w("Geometry and coverage can be entangled (a tight corner is slow, so it holds more samples per metre, but also makes the network leave the track); the correlation is shown so that the thirds can be read with it.\n")

    # ---- csv
    with open(run / "coverage_tracks.csv", "w", newline="") as f:
        cw = csv.writer(f)
        cw.writerow(["seed", "track", "n_bins", "coverage_1_chosen_data", "coverage_5_chosen_data", "coverage_1_bc", "coverage_1_dagger_to_chosen", "coverage_1_original", "coverage_1_twin",
                     "coverage_1_whole_run", "coverage_5_whole_run", "completed_chosen", "r_min_smooth5_m"])
        for s in ok_seeds:
            for t in sorted(data[s]):
                m = data[s][t]
                cw.writerow([s, t, m["n_bins"]] + [f"{float(m[k]):.6f}" for k in ("c1", "c5", "c1_bc", "c1_dagger", "c1_orig", "c1_twin", "c1_all", "c5_all")] + [done[s][t], rmin[t]])

    dev = run / "deviations.md"
    w("## Deviations from the plan (`run/deviations.md`)\n")
    w(dev.read_text().strip() if dev.exists() else "None recorded.")
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    sys.exit(main())
