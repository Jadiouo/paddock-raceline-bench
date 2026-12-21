#!/usr/bin/env python3
"""Generate report/experiments_index.md (experiment index of the student models).

Only the Python standard library. Imports nothing from the project.
Run from the repo root:  python3 -B scripts/make_experiments_index.py
Deterministic: fixed ordering, no run time written. Every cell comes from a file
(json / git); what cannot be read is written as the literal text "無紀錄".
"""
import datetime
import glob
import hashlib
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "report", "experiments_index.md")
NA = "無紀錄"
EV = "studies/rg2_eval/run"
DG = "studies/rg2_diag/run"


def rel(*p):
    return os.path.join(*p)


def ab(p):
    return os.path.join(ROOT, p)


def jload(p):
    try:
        with open(ab(p), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def git(*args, binary=False):
    r = subprocess.run(["git", "-C", ROOT] + list(args), capture_output=True)
    return r.stdout if binary else r.stdout.decode("utf-8", "replace")


TRACKED = set(git("ls-files").splitlines())


def first_commit(path):
    out = git("log", "--diff-filter=A", "--format=%h %ad", "--date=short", "--", path).strip().splitlines()
    return out[-1] if out else None


def blob_sha8(path):
    return hashlib.sha256(git("show", "HEAD:" + path, binary=True)).hexdigest()[:8]


def disk_sha8(path):
    h = hashlib.sha256()
    with open(ab(path), "rb") as f:
        for ch in iter(lambda: f.read(1 << 20), b""):
            h.update(ch)
    return h.hexdigest()[:8]


def weights_cell(dirpath):
    """Weight files (npz/pt) of a run directory: in git with sha8, or not in git."""
    if not dirpath or not os.path.isdir(ab(dirpath)):
        return "不在 git（磁碟上也無此目錄）"
    on_disk = sorted(f for f in os.listdir(ab(dirpath)) if f.endswith((".npz", ".pt")))
    in_git = [f for f in on_disk if rel(dirpath, f) in TRACKED]
    off = [f for f in on_disk if f not in in_git]
    parts = ["%s %s" % (f, blob_sha8(rel(dirpath, f))) for f in in_git]
    if not on_disk:
        return "不在 git（目錄內無權重檔）"
    if off:
        parts.append("不在 git：" + ", ".join(off))
    return "；".join(parts)


def read_reports(aliases):
    names = sorted(
        os.path.relpath(p, ab("report"))
        for p in glob.glob(ab("report/**/*.md"), recursive=True)
        if os.path.basename(p) != "experiments_index.md"
    )
    hits = []
    for n in names:
        try:
            txt = open(ab(os.path.join("report", n)), encoding="utf-8").read()
        except OSError:
            continue
        for a in aliases:
            if re.search(r"(?<![A-Za-z0-9_])" + re.escape(a) + r"(?![A-Za-z0-9_])", txt, re.I):
                hits.append(n)
                break
    return hits


# ---------------------------------------------------------------- eval files
EVAL_FILES = sorted(glob.glob(ab(EV + "/eval*.json"))) + sorted(glob.glob(ab(DG + "/eval*.json")))
EVAL_ROWS = {}   # kind -> {(track, mode): row}
EVAL_SRC = {}    # kind -> [file names]
for fp in EVAL_FILES:
    try:
        d = json.load(open(fp, encoding="utf-8"))
    except (OSError, ValueError):
        continue
    for s in d.get("students", []):
        EVAL_ROWS.setdefault(s["kind"], {})[(s["track"], s["mode"])] = s
        lst = EVAL_SRC.setdefault(s["kind"], [])
        b = os.path.basename(fp)
        if b not in lst:
            lst.append(b)

BASE_CFG = jload(EV + "/v_w8/config.json") or {}
T8 = (BASE_CFG.get("teacher_tracks") or [])[: BASE_CFG.get("n_train_teachers", 8)]
TRAIN = BASE_CFG.get("train_tracks") or []
VAL4 = BASE_CFG.get("selection_tracks") or []
U9 = [t for t in TRAIN if t not in T8]
GROUPS = [("t8", T8), ("u9", U9), ("val4", VAL4)]


def group_cells(kind):
    """valid count 'alone·+shield' per group for one checkpoint kind."""
    rows = EVAL_ROWS.get(kind)
    if not rows:
        return [NA, NA, NA]
    out = []
    for _, ts in GROUPS:
        try:
            a = sum(bool(rows[(t, "student")]["valid"]) for t in ts)
            s = sum(bool(rows[(t, "shield")]["valid"]) for t in ts)
            out.append("%d/%d·%d/%d" % (a, len(ts), s, len(ts)))
        except KeyError:
            out.append(NA)
    return out


def table_group_cells(entry):
    out = []
    for g, ts in GROUPS:
        v = entry.get(g)
        out.append("%d/%d·%d/%d" % (v[0], len(ts), v[1], len(ts)) if isinstance(v, list) and len(v) == 2 else NA)
    return out


# ---------------------------------------------------------------- row definitions
# (dir, eval kind prefix, aliases for the report grep)
TRAIN_RUNS = [
    ("v_uni", "uni", ["v_uni", "V-uni", "uni_alone", "uni_shield"]),
    ("v_uni_s1", "unis1", ["v_uni_s1", "unis1", "uni_s1"]),
    ("v_hp", "hp", ["v_hp", "V-hp", "hp_alone", "hp_shield"]),
    ("v_ctrl8", "ctrl8", ["v_ctrl8", "V-ctrl8", "ctrl8", "ctrl8_alone"]),
    ("v_ctrl8_s1", "c8s1", ["v_ctrl8_s1", "ctrl8_s1", "c8s1"]),
    ("v_ctrl8_s2", "c8s2", ["v_ctrl8_s2", "ctrl8_s2", "c8s2"]),
    ("v_w8", "w8", ["v_w8", "V-w8", "w8_alone"]),
    ("v_w8_s1", "w8s1", ["v_w8_s1", "w8_s1", "w8s1"]),
    ("v_w8_s2", "w8s2", ["v_w8_s2", "w8_s2", "w8s2"]),
    ("v_254", "a254", ["v_254", "a254", "V-254"]),
    ("v_254hp", "a254hp", ["v_254hp", "a254hp", "V-254hp"]),
    ("v_ft8", "ft8", ["v_ft8", "ft8", "V-ft8"]),
    ("v_ga", "ga", ["v_ga", "ga_alone", "V-ga"]),
    ("v_oa", "oa", ["v_oa", "oa_alone", "V-oa"]),
    ("v_r10b", "r10b", ["v_r10b", "r10b", "R10b"]),
    ("v_r10c", "r10c", ["v_r10c", "r10c", "R10c"]),
]
DIAG_D2 = [
    ("d2_60_s0", ["d2_60_s0", "60_s0", "D2 賽道數消融"]),
    ("d2_60_s1", ["d2_60_s1", "60_s1", "D2 賽道數消融"]),
    ("d2_120_s0", ["d2_120_s0", "120_s0", "D2 賽道數消融"]),
    ("d2_120_s1", ["d2_120_s1", "120_s1", "D2 賽道數消融"]),
]
DIAG_E = [
    ("e1_s0", "e1_table.json", ["e1_s0", "E1 seed0", "E1 seed 0"]),
    ("e1_s1", "e1_table.json", ["e1_s1", "E1 seed1", "E1 seed 1"]),
    ("e2_s0", "e2_table.json", ["e2_s0", "E2 seed0", "E2 seed 0"]),
    ("e2_s1", "e2_table.json", ["e2_s1", "E2 seed1", "E2 seed 1"]),
]
DIAG_AN = [
    ("d1_analysis", "d1_analysis.json", ["d1_analysis"]),
    ("d1_reanalysis", "d1_reanalysis.json", ["d1_reanalysis"]),
    ("e0_analysis", "e0_analysis.json", ["e0_analysis"]),
]

rows = []   # list of dicts


def cfg_cells(cfg):
    """Setting cells from a config.json dict (only keys that exist)."""
    a = cfg.get("args", {}) or {}
    ppo = cfg.get("ppo", {}) or {}
    net = "%s×%s" % (a.get("hidden", NA), ppo.get("n_layers", NA)) if "hidden" in a else NA
    n_aux = str(cfg["n_aux"]) if "n_aux" in cfg else NA
    si = cfg.get("share_info")
    if isinstance(si, dict) and "teacher_share" in si:
        share = "teacher_share=%s" % si["teacher_share"]
    elif isinstance(si, dict) and si.get("mode") == "hp":
        share = "hp：f_train=%s, λ=%.4f" % (a.get("f_train", NA), si.get("lambda", float("nan")))
    elif isinstance(si, dict):
        share = "mode=%s（無 teacher_share 鍵）" % si.get("mode")
    else:
        share = "無 share_info 鍵"
    dag = "BC %s ep；DAgger %s 輪×%s ep" % (a.get("bc_episodes", NA), a.get("dagger_rounds", NA), a.get("dagger_episodes", NA))
    other = []
    for k in ("weighting", "init", "mirror_tracks", "select"):
        if k in a:
            v = a[k]
            if k == "init" and v:
                v = os.path.basename(str(v))
            other.append("%s=%s" % (k, v))
    prov = cfg.get("provenance") or {}
    pc = prov.get("commit", NA)
    return dict(seed=str(a.get("seed", NA)), net=net, n_aux=n_aux, share=share, dag=dag,
                other="；".join(other) if other else NA, prov=pc[:8] if pc != NA else NA)


def summary_cells(s):
    if not s:
        return NA
    parts = []
    if "best_alone" in s:
        parts.append("best_alone=%.1f" % s["best_alone"])
    if "best_shield" in s:
        parts.append("best_shield=%.1f" % s["best_shield"])
    if "best_sel_score" in s and "best_alone" not in s:
        parts.append("best_sel_score=%.1f" % s["best_sel_score"])
    if "wall_s" in s:
        parts.append("wall=%.2f h" % (s["wall_s"] / 3600.0))
    if "val_runs" in s:
        parts.append("val_runs=%s/val_evals=%s" % (s["val_runs"], s.get("val_evals", NA)))
    return "；".join(parts) if parts else NA


# --- training runs
for d, kind, al in TRAIN_RUNS:
    dp = rel(EV, d)
    cfgp = rel(dp, "config.json")
    cfg = jload(cfgp)
    summ = jload(rel(dp, "summary.json"))
    r = dict(name=d, typ="訓練", aliases=al, key_file=cfgp if cfg else (rel(EV, "eval_%s.json" % kind) if kind == "r10c" else cfgp),
             wdir=dp, src=[])
    r["cfg"] = cfg_cells(cfg) if cfg else None
    r["summ"] = summary_cells(summ)
    r["kind"] = kind
    r["g_alone"] = group_cells(kind + "_alone")
    r["g_shield"] = group_cells(kind + "_shield")
    r["eval_files"] = EVAL_SRC.get(kind + "_alone", [])
    rows.append(r)

# --- old generation (methods/G/artifacts)
cfg = jload("methods/G/artifacts/config.json")
rows.append(dict(name="methods/G/artifacts（rg_old）", typ="訓練", aliases=["rg_old", "methods/G/artifacts"],
                 key_file="methods/G/artifacts/config.json", wdir="methods/G/artifacts",
                 cfg=cfg_cells(cfg) if cfg else None, summ=summary_cells(jload("methods/G/artifacts/summary.json")),
                 kind="rg_old", g_alone=group_cells("rg_old"), g_shield=["同左（只有一個檢查點）"] * 3,
                 eval_files=EVAL_SRC.get("rg_old", [])))

# --- diagnostics: D2 (summary + eval, no config)
for name, al in DIAG_D2:
    sp = rel(DG, "summary_%s.json" % name)
    summ = jload(sp)
    tt = (summ or {}).get("teacher_tracks") or []
    nb = sum(1 for t in tt if not t.endswith("@m"))
    cfg = dict(seed="%s（名稱含 %s；檔內無 seed 鍵）" % (NA, name.split("_")[-1]), net=NA,
               n_aux=NA + "（summary.teacher_tracks 非鏡射 %d 項）" % nb if tt else NA,
               share=NA, dag=NA, other=NA, prov=NA)
    rows.append(dict(name=name, typ="診斷", aliases=al, key_file=sp, wdir=None, cfg=cfg,
                     summ=summary_cells(summ), kind=name,
                     g_alone=group_cells(name + "_alone"), g_shield=group_cells(name + "_shield"),
                     eval_files=EVAL_SRC.get(name + "_alone", [])))

# --- diagnostics: E1/E2 (table only)
for name, tf, al in DIAG_E:
    tp = rel(DG, tf)
    t = jload(tp) or {}
    ent = t.get(name)
    cfg = dict(seed=NA + "（名稱含 %s）" % name.split("_")[-1], net=NA, n_aux=NA, share=NA, dag=NA, other=NA, prov=NA)
    rows.append(dict(name=name, typ="診斷", aliases=al, key_file=tp, wdir=None, cfg=cfg,
                     summ=NA + "（無 summary 檔）", kind=name,
                     g_alone=table_group_cells(ent) if ent else [NA] * 3,
                     g_shield=[NA + "（表內只有一組）"] * 3, eval_files=[tf + "（表）"],
                     extra=("gaps=%s" % json.dumps(ent.get("gaps"), ensure_ascii=False, sort_keys=True)) if ent else None))

# --- diagnostics: analysis files
for name, f, al in DIAG_AN:
    p = rel(DG, f)
    d = jload(p) or {}
    if name == "d1_analysis":
        summ = "run_summary %d 筆；alone_fail %d；shield_events %d；env_segments %d" % (
            len(d.get("run_summary", [])), len(d.get("alone_fail", [])), len(d.get("shield_events", [])), len(d.get("env_segments", [])))
    elif name == "d1_reanalysis":
        summ = "n_events=%s；n_positions=%s" % (d.get("n_events", NA), d.get("n_positions", NA))
    else:
        summ = "n_positions=%s；n_meet_any=%s；verdict_primary=%s" % (d.get("n_positions", NA), d.get("n_meet_any", NA), d.get("verdict_primary", NA))
    na = dict(seed="不適用", net="不適用", n_aux="不適用", share="不適用", dag="不適用", other="不適用（分析檔）", prov=NA)
    rows.append(dict(name=name, typ="診斷", aliases=al, key_file=p, wdir=None, cfg=na, summ=summ, kind=None,
                     g_alone=["不適用"] * 3, g_shield=["不適用"] * 3, eval_files=[]))

# --- official scoring
lb = jload("results_v2/leaderboard_generalist.json") or {}
log_lines = []
try:
    log_lines = [json.loads(x) for x in open(ab("results_v2/eval_log.jsonl"), encoding="utf-8") if x.strip()]
except OSError:
    pass
OFFICIAL = []
for lr in lb.get("rows", []):
    if lr.get("baseline"):
        continue
    OFFICIAL.append(lr)
for lr in OFFICIAL:
    m = lr.get("method")
    pt = lr.get("per_track") or []
    s_ = "n_valid=%s/%d；R_valid=%.3f；R_lo=%.3f；逐賽道 valid：%s" % (
        lr.get("n_valid"), len(pt), lr.get("R_valid"), lr.get("R_lo"),
        ", ".join("%s=%s" % (x["track"], x["valid"]) for x in pt))
    mf = "methods_v2/%s" % m
    w_new = ab(rel(mf, "artifacts", "policy.npz"))
    same = None
    if os.path.exists(w_new) and os.path.exists(ab(EV + "/v_w8/policy_alone.npz")):
        same = disk_sha8(rel(mf, "artifacts", "policy.npz")) == disk_sha8(EV + "/v_w8/policy_alone.npz")
    seed_txt = ("同 v_w8 policy_alone 的內容（sha8 相同），seed=%s" % (jload(EV + "/v_w8/config.json") or {}).get("args", {}).get("seed", NA)
                if same else NA)
    seqs = [x for x in log_lines if x.get("method") == m]
    cfg = dict(seed=seed_txt, net=NA, n_aux=NA, share=NA, dag=NA,
               other="MANIFEST.json 的 mode=%s；kind=%s；seq=%s" % ((jload(rel(mf, "MANIFEST.json")) or {}).get("mode", NA),
                                                                     seqs[0].get("kind") if seqs else NA, seqs[0].get("seq") if seqs else NA),
               prov=NA)
    date = NA
    if seqs and "time" in seqs[0]:
        date = datetime.datetime.fromtimestamp(seqs[0]["time"], datetime.timezone.utc).strftime("%Y-%m-%d")
    rows.append(dict(name="%s（正式評分）" % m, typ="正式評分", aliases=[m], key_file="results_v2/eval_log.jsonl",
                     wdir=rel(mf, "artifacts"), cfg=cfg,
                     summ=s_ + "；eval_log 時間(UTC 日期)=%s；flags=%s；official=%s" % (date, lr.get("flags"), lb.get("official")),
                     kind=None, g_alone=["不適用"] * 3, g_shield=["不適用"] * 3, eval_files=["leaderboard_generalist.json", "eval_log.jsonl"]))

# ---------------------------------------------------------------- compute per-row provenance of files
for r in rows:
    kf = r["key_file"]
    fc = first_commit(kf) if kf else None
    r["git_first"] = ("%s（%s）" % (fc, os.path.basename(kf))) if fc else "不在 git（%s）" % os.path.basename(kf)
    r["weights"] = weights_cell(r["wdir"]) if r["wdir"] else "不在 git（磁碟上找不到權重目錄）"
    r["reports"] = read_reports(r["aliases"])

# ---------------------------------------------------------------- markdown
L = []
w = L.append
n_tr = sum(1 for r in rows if r["typ"] == "訓練")
n_dg = sum(1 for r in rows if r["typ"] == "診斷")
n_of = sum(1 for r in rows if r["typ"] == "正式評分")
n_w = 0
for r in rows:
    if r["wdir"] and os.path.isdir(ab(r["wdir"])):
        n_w += sum(1 for f in os.listdir(ab(r["wdir"])) if f.endswith((".npz", ".pt")) and rel(r["wdir"], f) in TRACKED)

w("# 實驗索引：學生模型的每一次訓練與評測")
w("")
w("本檔由 `scripts/make_experiments_index.py` 產生，不要手改。重跑：`python3 -B scripts/make_experiments_index.py`（從 repo 根目錄）。"
  "只彙整既有檔案，沒有重跑任何實驗。表中每一格由腳本從 json 或 git 讀出，讀不到的寫「%s」。" % NA)
w("")
w("共 %d 列：訓練 %d、診斷 %d、正式評分 %d。權重檔在 git 裡的共 %d 個（檔案層級，npz 與 pt 合計）。" % (len(rows), n_tr, n_dg, n_of, n_w))
w("")
w("## 表 A：設定（來自 config.json 的 args、ppo、share_info、provenance）")
w("")
w("| 識別名 | 類型 | seed | 網路（hidden×層數） | 輔助賽道數（n_aux） | 教過賽道的份額 | BC／DAgger | 其他 args | config 記的 commit |")
w("|---|---|---|---|---|---|---|---|---|")
for r in rows:
    c = r["cfg"]
    if c is None:
        c = dict(seed=NA, net=NA, n_aux=NA, share=NA, dag=NA, other=NA + "（config 不在磁碟與 git）", prov=NA)
    w("| %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (r["name"], r["typ"], c["seed"], c["net"], c["n_aux"], c["share"], c["dag"], c["other"], c["prov"]))
w("")
w("## 表 B：結果（summary.json、eval 檔、分析檔裡實際有的量）")
w("")
w("有效賽道數寫成「單獨·加 shield」，各組：t8＝老師教過的 8 條，u9＝其餘 9 條訓練賽道，val4＝驗證 4 條（同時用來選檢查點，偏樂觀）。"
  "alone 檢查點與 shield 檢查點分開列。")
w("")
w("| 識別名 | 訓練摘要（summary） | alone 檢查點 t8 | u9 | val4 | shield 檢查點 t8 | u9 | val4 | 結果來源檔 |")
w("|---|---|---|---|---|---|---|---|---|")
for r in rows:
    summ = r["summ"] + ("；" + r["extra"] if r.get("extra") else "")
    w("| %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
        r["name"], summ, r["g_alone"][0], r["g_alone"][1], r["g_alone"][2], r["g_shield"][0], r["g_shield"][1], r["g_shield"][2],
        "、".join(r["eval_files"]) if r["eval_files"] else NA))
w("")
w("## 表 C：出處（git、權重、報告）")
w("")
w("| 識別名 | 檔案最早進 git 的 commit 與日期（檔案） | 權重檔（檔名 sha256 前 8 碼） | 提到它的報告 |")
w("|---|---|---|---|")
for r in rows:
    w("| %s | %s | %s | %s |" % (r["name"], r["git_first"], r["weights"], "、".join(r["reports"]) if r["reports"] else "無"))
w("")

# ---- 讀法
w("## 讀法")
w("")
w("- **識別名**：訓練列用 `%s/` 底下的目錄名；診斷列用 `summary_<名>.json`、`eval_<名>.json` 或表檔裡的鍵；正式評分列用 `leaderboard_generalist.json` 的 `method`。" % EV)
w("- **類型**：腳本依來源分。`%s/v_*` 與 `methods/G/artifacts` 為訓練；`%s/` 底下的 d2、e1、e2、d1、e0 為診斷；`results_v2/leaderboard_generalist.json` 的非 baseline 列為正式評分。" % (EV, DG))
w("- **seed**：`config.json` 的 `args.seed`。診斷列沒有 config，只有名稱帶 s0、s1，所以寫「無紀錄」並註明名稱。")
w("- **網路**：`args.hidden` 與 `ppo.n_layers`。**輔助賽道數**：頂層 `n_aux`。**教過賽道的份額**：`share_info.teacher_share`；hp 版用 `args.f_train` 與 `share_info.lambda`；沒有該鍵就照實寫。")
w("- **BC／DAgger**：`args.bc_episodes`、`args.dagger_rounds`、`args.dagger_episodes`。**其他 args**：`weighting`、`init`、`mirror_tracks`、`select`（有才列）。**config 記的 commit**：`provenance.commit` 前 8 碼。")
w("- **訓練摘要**：`summary.json` 的 `best_alone`、`best_shield`（訓練中驗證 4 條的行程內量測分數）、`wall_s`（換成小時）、`val_runs`、`val_evals`。methods/G 的 summary 只有 `best_sel_score`。")
w("- **有效賽道數**：eval 檔 `students[]` 每筆 `valid`，依 `kind`、`track`、`mode`（student＝單獨、shield＝加 shield）統計。"
  "`kind` 到訓練目錄的對照寫在腳本的 TRAIN_RUNS，依據是 `%s/cmds/*.sh` 與 `%s/run_d2.sh` 的 `--weights 名=路徑`。"
  "分組由 `v_w8/config.json` 決定：t8＝`teacher_tracks` 前 `n_train_teachers` 條，u9＝其餘 `train_tracks`，val4＝`selection_tracks`；診斷列沿用同一分組。" % (EV, DG))
w("- 同一個 `kind` 出現在多個 eval 檔時，腳本檢查過逐賽道的 valid 與 lap2 一致（目前無衝突）；表 B 列出所有來源檔。")
w("- e1、e2 列沒有 eval 檔，只有 `e1_table.json`、`e2_table.json` 的 `t8`、`u9`、`val4`（單獨、shield 兩個計數，依 `report/compute_e2_slowweight.md` 的說明），分母用同一分組的賽道數。")
w("- d1、d1_reanalysis、e0 是對既有 run 的分析，不是新訓練，結果欄只列檔內的計數或判定鍵。")
w("- **檔案最早進 git**：`git log --diff-filter=A --format='%h %ad' --date=short -- <檔案>` 取最後一行，括號內是用的檔案。"
  "訓練列用 `config.json`；d2 列用 `summary_<名>.json`；e1、e2 列用表檔；正式評分列用 `results_v2/eval_log.jsonl`。")
w("- **權重檔**：該 run 目錄裡的 `*.npz`、`*.pt`；在 `git ls-files` 內的列檔名與 `git show HEAD:<檔>` 內容的 sha256 前 8 碼；不在 git 的寫「不在 git」。")
w("- **對應報告**：在 `report/**/*.md`（不含本檔）用不分大小寫的字面比對，前後不能緊接字母、數字、底線。比對的別名見腳本（例如 v_w8 會找 `v_w8`、`V-w8`、`w8_alone`）。"
  "找到只代表報告提到這個名字，不代表那份報告專講這一次；`V-w8` 這類寫法不分 seed，所以 seed 1、2 的列不會被它帶到，seed 0 的列可能多帶到一些。")
w("")

# ---- 缺口
w("## 缺口")
w("")
w("下列實驗是報告說做過，但磁碟與 git 裡找不到對應的 config 或 summary（或其中之一）。「狀態」欄是腳本重跑時實際檢查的結果。")
w("")


def exists(p):
    return os.path.exists(ab(p))


def tracked(p):
    return p in TRACKED or any(t.startswith(p.rstrip("/") + "/") for t in TRACKED)


def ever(p):
    return bool(git("log", "--all", "--name-only", "--format=", "--", p).strip())


def status(paths):
    out = []
    for p in paths:
        out.append("`%s`：%s；git 現況 %s；git 歷史（所有分支）%s" % (
            p, "磁碟上有" if exists(p) else "磁碟上沒有", "有" if tracked(p) else "沒有", "有" if ever(p) else "沒有"))
    return "<br>".join(out)


GAPS = [
    ("R2 熱啟動 OCP 老師試點", "report/compute_r2.md",
     "「原始輸出在 `.scratch/r2/`（未入 git）：`eval/out_{model,nn,scratch}.json`，完成紀錄 `progress_run2.log`」",
     [".scratch/r2", ".scratch/r2/eval", ".scratch/r2/progress_run2.log"],
     "報告的數字（12/30、10/30 等）沒有任何檔可對。它是老師求解實驗，不是學生訓練。"),
    ("R10c（3 層×512 的學生，seed 0）", "report/compute_r10c.md",
     "訓練牆鐘 20581 s、`--hidden 512 --n-layers 3`，檔案寫在 `studies/rg2_eval/run/{eval_r10c.json,tables_r10c.json}`；訓練輸出在 `.scratch/rg2/r10c`（`run_r10bc.sh c`）",
     [EV + "/v_r10c", EV + "/v_r10c/config.json", EV + "/v_r10c/summary.json", ".scratch/rg2/r10c", EV + "/eval_r10c.json", EV + "/tables_r10c.json"],
     "只有評估結果在 git，設定、summary、權重都沒有。設定只能從報告與 `cmds/run_r10bc.sh` 的指令讀到。"),
    ("R10b 的權重", "report/compute_r10b.md",
     "檔案：`studies/rg2_eval/run/{eval_r10b.json,tables_r10b.json,v_r10b/}`",
     [EV + "/v_r10b/config.json", EV + "/v_r10b/summary.json", EV + "/v_r10b/policy_alone.npz", EV + "/v_r10b/policy_shield.npz"],
     "config、summary 在；權重檔不在 `v_r10b/`，磁碟與 git 都沒有。"),
    ("E1 容量／訓練測試（e1_s0、e1_s1）", "report/compute_e1_overfit.md",
     "訓練與評估由 `studies/rg2_diag/run_e.sh` 跑，輸出到 `.scratch/rg2diag/e1_s{0,1}`；表 `run/e1_table.json`",
     [".scratch/rg2diag", ".scratch/rg2diag/e1_s0", ".scratch/rg2diag/e1_s1", DG + "/e1_table.json"],
     "只有表檔在 git。沒有 config、summary、eval、權重，也沒有 `eval_e1_*.json`。"),
    ("E2 慢彎加權 DAgger（e2_s0、e2_s1）", "report/compute_e2_slowweight.md",
     "輸出同 E1，`--slow-weight 3`；表 `run/e2_table.json`",
     [".scratch/rg2diag/e2_s0", ".scratch/rg2diag/e2_s1", DG + "/e2_table.json"],
     "同 E1：只有表檔。`slow-weight 3` 這個設定只在報告與 `run_e.sh` 裡，沒有 config 可核對。"),
    ("D2 賽道數消融（d2_60、d2_120，各 seed 0、1）", "report/compute_d2_tracks.md",
     "輸出到 `.scratch/rg2diag/d2_<n>_s<k>`，清單在 `studies/rg2_diag/d2_lists/`",
     [".scratch/rg2diag/d2_60_s0", DG + "/summary_d2_60_s0.json", DG + "/eval_d2_60_s0.json", "studies/rg2_diag/d2_lists/aux60.txt"],
     "summary 與 eval 在 git；沒有 config.json、train_log、權重。輔助賽道清單在 `d2_lists/`，但哪一份對哪次訓練只能靠名稱。"),
    ("D1／E0 的逐步原始紀錄", "report/compute_d1_shield.md、compute_d1_reanalysis.md、compute_e0_saturation.md",
     "原始輸出在 `.scratch/rg2diag/d1/`、`.scratch/rg2diag/e0/`",
     [".scratch/rg2diag/d1", ".scratch/rg2diag/e0", DG + "/d1_analysis.json", DG + "/e0_analysis.json"],
     "分析結果檔在 git，逐步原始紀錄沒有。這兩項是對既有 V-w8 的分析，不是新訓練。"),
    ("`.scratch/rg2/` 下的 `best*.pt` 與 log（R-G2 各版）", "report/rg2_v2.md、rg2_train_results.md、rg2_addendum_254.md、rg2_addendum_ft_go.md、compute_r10a.md",
     "「`best*.pt` 與 log 在 `.scratch/rg2/`（未入 git）」",
     [".scratch/rg2", ".scratch/rg2_train_wt/rg2/v_uni/best_shield.pt", ".scratch/rg2_254_wt/rg2/v_254/best.pt"],
     "`.scratch/rg2/` 已不存在。`.scratch/rg2_train_wt/`、`.scratch/rg2_254_wt/` 還有部分 `.pt`（v_uni、v_hp、v_ctrl8、v_uni_s1、v_254、v_254hp），"
     "但屬於 ignore 的暫存區，不算進表 C 的「在 git」，也沒有 v_w8、v_ft8、v_ga、v_oa 等版本的 `.pt`。"),
]
w("| 實驗 | 報告與說法 | 找過的位置與狀態 | 補充 |")
w("|---|---|---|---|")
for nm, rp, claim, paths, note in GAPS:
    w("| %s | `%s`：%s | %s | %s |" % (nm, rp, claim, status(paths), note))
w("")
w("另外，下列兩類不在本索引範圍，因為不是學生訓練：老師計畫的重試（`report/rg2_retry_results.md`，輸出在 `.scratch/rg2_retry_wt`）與老師求解成本（`report/rg2_teacher_cost.md`）。"
  "`results_v2/rg/` 底下的 R-G 早期 phaseB／finetune 權重也未逐一列入，只列了 `methods/G/artifacts` 這一版（rg_v2.md 的學生）。")
w("")

# ---- 限制
w("## 限制")
w("")
CFGS = [jload(os.path.relpath(q, ROOT)) or {} for q in sorted(glob.glob(ab(EV + "/v_*/config.json")))]
provs = sorted({c.get("provenance", {}).get("commit", NA) for c in CFGS})
audited = sorted({str(c.get("provenance", {}).get("audited", NA)) for c in CFGS})
sels = sorted({str(c.get("args", {}).get("select", NA)) for c in CFGS})
w("1. **config 沒有記執行當下的程式碼 commit。** `provenance.commit` 在所有 `v_*/config.json` 只有 %d 種值（%s），而且就是 `methods/G/BUILD_COMMIT.txt` 的值（%s），"
  "是方法目錄的建置 commit，不是各次訓練時的 HEAD。`provenance.audited` 的值：%s。所以訓練時的程式版本只能靠「檔案最早進 git 的 commit」與報告推。" % (
      len(provs), ", ".join(p[:8] for p in provs), (open(ab("methods/G/BUILD_COMMIT.txt")).read().strip()[:8] if exists("methods/G/BUILD_COMMIT.txt") else NA), ", ".join(audited)))
w("2. **「最早進 git」是檔案進 git 的時間，不是訓練時間。** 多數 run 是用 worktree 在 `.scratch` 訓練、事後整批搬進 `%s`。" % EV)
w("3. **驗證組（val4）的結果是行程內量測，不是正式評分。** 所有 v_* 的 `args.select` 為 %s，檢查點在 val4 上選，`val_runs`／`val_evals` 記錄選了幾次；"
  "表 B 的 val4 與 `best_alone`、`best_shield` 偏樂觀，只能當上界。eval 檔由 `studies/rg2_eval/eval_students.py` 在行程內跑，不經 `harness_v2.leaderboard`。" % ", ".join(sels))
w("4. **正式評分只有 %d 筆。** `results_v2/eval_log.jsonl` 共 %d 行、`leaderboard_generalist.json` 非 baseline 列 %d 筆（%s）。"
  "該列帶旗標 `%s`，`official`＝%s；其權重與 `v_w8/policy_alone.npz` 內容相同，所以 v_w8 的「驗證組成績」與「測試組正式成績」是同一組權重的兩種量法，不要混成兩個模型。" % (
      len(OFFICIAL), len(log_lines), len(OFFICIAL), ", ".join(str(x.get("method")) for x in OFFICIAL),
      OFFICIAL[0].get("flags") if OFFICIAL else NA, lb.get("official", NA)))
w("5. **eval 檔的 kind 對照是我依指令檔建立的**（見讀法），eval 檔本身沒有記權重的 sha256，所以「這份 eval 量的就是此目錄的權重」靠指令檔與命名，沒有雜湊可核。"
  "`rg_old` 對應 `methods/G/artifacts/policy.npz` 的依據是 `report/rg2_train_results.md` 的說明。")
w("6. **診斷列（d2、e1、e2）沒有 config**，設定欄是「無紀錄」，不是從報告補的。報告寫的設定（例如 `--slow-weight 3`）請看對應報告與 `run_e.sh`、`run_d2.sh`。")
w("7. **報告比對只是字面比對**，漏掉改寫過的寫法，也會多抓到只順帶提到名字的報告。`closure_report.md`、`rulers_summary.md` 若在別處被改動，表 C 的報告欄會跟著變。")
w("8. 分組（t8、u9、val4）取自 `v_w8/config.json`，對其他 run 以同一份賽道清單統計；各 run 的 config 內 `train_tracks`、`selection_tracks` 是否一致，腳本沒有逐一比對。")
w("")

text = "\n".join(L) + "\n"
with open(OUT, "w", encoding="utf-8") as f:
    f.write(text)
print("wrote %s (%d rows: 訓練 %d、診斷 %d、正式評分 %d; weights in git %d)" % (OUT, len(rows), n_tr, n_dg, n_of, n_w))
