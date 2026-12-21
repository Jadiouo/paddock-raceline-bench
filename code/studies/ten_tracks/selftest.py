"""Code tests of studies/ten_tracks/ (run before the chain; no training, no evaluation of a track, no result is produced; a few seconds).

    TMPDIR=<a folder inside the project> CUDA_VISIBLE_DEVICES= .venv/bin/python -B studies/ten_tracks/selftest.py
(importing `ruler_v2` creates a numba cache folder in TMPDIR; it imports torch, so look at `free -h` first)

1. `build_plan_dir.py` builds the plan folder: 254 links to the original auxiliary plans, plus the two slimmed plans whose arrays equal their sources; `teach.available_plans` then lists the ten
   real teacher tracks.
2. The shares of the original recipe computed with the functions of `methods/G/aux_tracks.py` for both plan folders: 8 real teacher tracks at 6.25 percent each (original) and 10 at 5 percent each
   (ten tracks), the 234 auxiliary tracks at 0.5 / 234 each, the mirrored twins of catalunya and montreal present, and the number of episodes of a round unchanged up to the rounding of the table.
3. The argument list of `train_ten.py` is that of `studies/rg2_eval/run/cmds/run_w8.sh` except the seed, the workers, the output folder and the plan folder; the driver refuses a plan folder that
   lacks the two plans.
4. The evaluation groups: catalunya and montreal are in the unused group of `evalcore.py`, the eight heavily trained tracks are unchanged, no test track is in any group.
5. The validity checks detect a difference: check V on a copy of the stored original run (passes), and with one weight changed by 1e-12 (fails); check S on the stored original run; the version
   choice of `eval_rounds_ten.py` on the stored original run is the tag of the paper's network; `methods/G` has the `method_sha256` of the stored original run.
6. No file of this folder names a test track.
"""
import json
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "studies" / "consistent_rate"), str(ROOT / "methods" / "G"), str(ROOT)]
ok = True


def check(name, cond):
    global ok
    ok &= bool(cond)
    print(("ok   " if cond else "FAIL ") + name)


TMP = ROOT / ".scratch" / "ten_tracks_selftest"
shutil.rmtree(TMP, ignore_errors=True)
TMP.mkdir(parents=True)

# ---- 1. plan folder
r = subprocess.run([sys.executable, "-B", str(HERE / "build_plan_dir.py"), "--out", str(TMP / "plans10")], capture_output=True, text=True, cwd=str(ROOT))
check("build_plan_dir.py exits 0", r.returncode == 0)
man = json.loads((TMP / "plans10_manifest.json").read_text())
check("manifest: all checks passed", man["passed"] and all(man["checks"].values()) and len(man["checks"]) == 3)
check("254 links to the auxiliary plans, 2 new plan files",
      len([p for p in (TMP / "plans10").glob("*.npz") if p.is_symlink()]) == 254 and sorted(p.name for p in (TMP / "plans10").glob("*.npz") if not p.is_symlink()) == ["catalunya.npz", "montreal.npz"])
import teach
import aux_tracks as AX
p10, p8 = str(TMP / "plans10"), "data_aux/teacher_plans"
TRAIN = "austin,brandshatch,catalunya,hockenheim,melbourne,mexicocity,montreal,nuerburgring,oschersleben,sakhir,saopaulo,sepang,shanghai,sochi,spielberg,yasmarina,zandvoort".split(",")
HEAVY8 = {"brandshatch", "melbourne", "oschersleben", "sakhir", "saopaulo", "sepang", "spielberg", "zandvoort"}
av10, av8 = set(teach.available_plans(p10)), set(teach.available_plans(p8))
check("original plan folder: 8 of the 17 real tracks have a plan", {t for t in TRAIN if t in av8} == HEAVY8)
check("ten-track plan folder: 10 of the 17 real tracks have a plan, the 8 and catalunya, montreal", {t for t in TRAIN if t in av10} == HEAVY8 | {"catalunya", "montreal"})
L = teach.load_plan("catalunya", p10)
check("the plan of catalunya loads through teach.load_plan (length 4650.57 m)", abs(L["L"] - 4650.574207617193) < 1e-9)

# ---- 2. shares and episode tables
aux = json.loads((ROOT / "data_aux" / "teacher" / "train_set.json").read_text())["usable"]
for name, pdir, n in (("original", p8, 8), ("ten tracks", p10, 10)):
    av = set(teach.available_plans(pdir))
    real = [t for t in TRAIN if t in av]
    share, info = AX.shares(real, aux, "uniform", None, None, teacher_share=0.5)
    check(f"{name}: {n} real teacher tracks at {0.5 / n:.4f} each, {len(aux)} auxiliary at {0.5 / len(aux):.6f} each, shares sum to 1",
          len(real) == n and all(abs(share[t] - 0.5 / n) < 1e-12 for t in real) and all(abs(share[t] - 0.5 / len(aux)) < 1e-12 for t in aux) and abs(sum(share.values()) - 1) < 1e-9
          and info == {"mode": "uniform", "teacher_share": 0.5, "n_tracks": n + len(aux)})
    tot = []
    for seed in (0, 1, 2):
        rng = np.random.default_rng(10_000 + seed)
        tab = AX.episode_table(share, 2000, True, rng)
        tot.append(sum(tab.values()))
        if n == 10:
            check(f"{name}, seed {seed}: catalunya, catalunya@m, montreal, montreal@m all get episodes in a 2000-episode round ({[tab.get(k, 0) for k in ('catalunya', 'catalunya@m', 'montreal', 'montreal@m')]})",
                  all(tab.get(k, 0) > 0 for k in ("catalunya", "catalunya@m", "montreal", "montreal@m")))
    check(f"{name}: episodes of a 2000-episode round {tot} (nominal 2000, within 2 percent)", all(abs(x - 2000) <= 40 for x in tot))

# ---- 3. argument list and guard
import train_ten as TT
import train_consistent as TC
check("TRAIN_TRACKS equals that of train_consistent.py", TT.TRAIN_TRACKS == TC.TRAIN_TRACKS)
sh = shlex.split((ROOT / "studies" / "rg2_eval" / "run" / "cmds" / "run_w8.sh").read_text().split("methods/G/train.py")[1].split(">")[0].replace("\\\n", " "))
def pairs(args):
    d, i = {}, 0
    while i < len(args):
        if args[i].startswith("--"):
            if i + 1 < len(args) and not args[i + 1].startswith("--"):
                d[args[i]] = args[i + 1]
                i += 2
                continue
            d[args[i]] = True
        i += 1
    return d
class A:  # the arguments of a run
    plan_dir, seed, workers, bc_episodes, bc_epochs, dagger_rounds, dagger_episodes, dagger_epochs, monitor_tracks = "X", 0, 3, 3000, 40, 8, 2000, 20, 3
mine, ref = pairs(TT.argv_of(A, "OUT")), pairs(sh)
diff = sorted(k for k in set(mine) | set(ref) if mine.get(k) != ref.get(k))
check(f"argument list = run_w8.sh except {diff}", diff == ["--out", "--plan-dir", "--workers"])
try:
    TT.main(["--plan-dir", str(TMP / "noplans"), "--seed", "0", "--out", str(TMP / "refused")])
    refused = False
except SystemExit as e:
    refused = "does not hold the plans" in str(e)
check("train_ten.py refuses a plan folder without catalunya and montreal (before anything is trained)", refused)

# ---- 4. evaluation groups
import evalcore as EC
g = EC.groups(True)
check("catalunya and montreal are in the unused group; the eight heavy tracks are unchanged", {"catalunya", "montreal"} <= set(g["POOL-UNTAUGHT"]) and set(g["HEAVY"]) == HEAVY8 and len(g["POOL-UNTAUGHT"]) == 9)
check("275 tracks in the groups, none duplicated", sum(len(v) for v in g.values()) == 275 and len({t for v in g.values() for t in v}) == 275)
check("no test track in any group", not ({"suzuka", "monza", "spa", "budapest"} & {t for v in g.values() for t in v}))

# ---- 5. validity checks
import validity_check as VC
cr = ROOT / "studies" / "consistent_rate" / "run"
fake = TMP / "run"
v = fake / "V_s0"
v.mkdir(parents=True)
src = cr / "armA_s0"
(v / "train_log.jsonl").write_text("".join(json.dumps(r) + "\n" for r in VC.jl(src / "train_log.jsonl")[:2]))
for t in ("bc", "dagger1"):
    shutil.copy(src / f"ckpt_{t}.npz", v / f"ckpt_{t}.npz")
cfg = json.loads((src / "config.json").read_text())
cfg["args"]["dagger_rounds"] = 1
cfg["args"]["workers"] = 3
(v / "config.json").write_text(json.dumps(cfg))
shutil.copy(src / "driver_meta.json", v / "driver_meta.json")
(v / "exit.txt").write_text("exit 0\n")
rows, passed = VC.check_V(fake, cr)
check("check V passes on a copy of the stored original run", passed is True)
z = dict(np.load(v / "ckpt_dagger1.npz", allow_pickle=True))
z["W0"] = z["W0"].copy()
z["W0"][0, 0] += 1e-12
np.savez(v / "ckpt_dagger1.npz", **z)
rows, passed = VC.check_V(fake, cr)
check("check V fails when one weight differs by 1e-12", passed is False and any("DIFFERENT" in r[1] for r in rows))
bad = VC.selection_differences(VC.jl(src / "train_log.jsonl"), json.loads((cr / "evalrounds_A_s0.json").read_text())["rows"])
check("check S: the hold-1 evaluation of the stored original run equals its selection evaluation (9 versions x 4 tracks)", bad == [])
rows_mod = json.loads((cr / "evalrounds_A_s0.json").read_text())["rows"]
for r_ in rows_mod:
    if r_["tag"] == "dagger3" and r_["hold"] == 1 and r_["track"] == "ims":
        r_["lap2"] = (r_["lap2"] or 0) + 1e-9
check("check S: a change of 1e-9 s in one lap time is found", VC.selection_differences(VC.jl(src / "train_log.jsonl"), rows_mod) == ["dagger3/ims"])
import eval_rounds_ten as ER
tag, meta_tag, same, best = ER.chosen_tag(src)
check(f"version choice on the stored original run: tag {tag} = policy_alone meta tag {meta_tag}, weights equal; the paper's network of seed 0 is dagger5", tag == meta_tag == "dagger5" and same is True)
import train as TR
mo = json.loads((src / "driver_meta.json").read_text())["method_sha256"]
check(f"methods/G has the method_sha256 of the stored original run ({TR.PROV['method_sha256'][:16]})", TR.PROV["method_sha256"] == mo)

# ---- 6. no test track named in this folder
pat = re.compile(r"\b(suzuka|monza|spa|budapest)\b", re.I)
hits = [f.name for f in HERE.iterdir() if f.is_file() and f.suffix in (".py", ".sh", ".md") and pat.search(f.read_text()) and f.name != "selftest.py"]
check(f"no file of this folder names a test track {hits}", not hits)
shutil.rmtree(TMP, ignore_errors=True)
print("ALL PASSED" if ok else "SOME TESTS FAILED")
sys.exit(0 if ok else 1)
