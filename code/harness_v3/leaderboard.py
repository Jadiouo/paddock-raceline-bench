"""Leaderboards v2 (SDD_v2 s4.6, s6.2, s6.5, T.7.2 V2-R4/R9/R11/R13/R14/R15):

    python -m harness_v3.leaderboard --track <t> [--methods A,B] [--K n] [--no-offmodel] [--workers W]
    python -m harness_v3.leaderboard --mode generalist [--methods A,B] [--K n] [--no-offmodel] [--workers W]

Started without -I it re-execs itself as `python -I -B ruler_v3/entry.py harness_v3.leaderboard ...`.
Each (method, track) is scored by `ruler_v3.score` in a clean subprocess.  The boards read ONLY
results_v3/runs/** records written by the scorer and results_v3/audit/** written by train_audited; nothing a
method writes is trusted.

TWO boards, side by side, never combined (D2, V2-R14): the SPEED board and the ROBUSTNESS board are each sorted
on their own key, and the JSON holds no field that merges them.
  per-track mode : speed = lap2_std ascending (valid only); robustness = (-R_lo, name); `pareto` per V2-R9:
                   A dominates B iff lap2_A <= lap2_B and R_lo_A >= R_lo_B with at least one strict;
                   pareto = True iff nobody dominates the row.
  generalist mode: speed key (-n_valid, gen_ratio, name) with gen_ratio = exp(mean(log(lap2_i / T_ref_i))) over the
                   valid test tracks; robustness key (-R_lo, name) with the Wilson bound on the POOLED runs of all
                   test tracks (280 per track, n = runs completed); NO `pareto` field.  Only `clean` methods are
                   ranked; flagged / unaudited rows are shown with their reason.  `gen_ratio_fresh` (budapest, spa) is
                   information only.
Exit codes: 0 done; 2 bad arguments; 3 integrity failure before scoring; 4 ruler changed during scoring (board
marked INVALID); 5 environment fingerprint differs within one invocation (nothing written); 7 eval_log.jsonl chain
or anchor verification failed (nothing written).
"""
import os
import sys

if __name__ == "__main__" and not sys.flags.isolated:
    _entry = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ruler_v3", "entry.py")
    os.execv(sys.executable, [sys.executable, "-I", "-B", _entry, "harness_v3.leaderboard", *sys.argv[1:]])

import argparse
import datetime
import json
import math
import shutil
import subprocess
import tempfile
from pathlib import Path

from . import evallog, limits, methods as hm, splits

ROOT = Path(__file__).resolve().parent.parent
ENTRY = ROOT / "ruler_v3" / "entry.py"
PY = os.path.abspath(sys.executable)
RESULTS = ROOT / "results_v3"
UNFROZEN_TAG = "UNFROZEN — not an official leaderboard"
Z95 = limits.WILSON_Z
RUNTIME_FLAG_ORDER = ("cpu_budget", "cross_run_state", "eval_cap_exceeded", "seed_overlap", "seed_range_missing")
FORBIDDEN_KEY_PARTS = ("score", "combined", "overall", "shortlist", "fragile")

# every key that may appear in the output JSON (V2-R14(a)); the writer asserts this
LEADERBOARD_FIELDS = frozenset({
    "schema", "mode", "track", "K", "generated_utc", "ruler_sha256", "ruler_status", "env_fingerprint",
    "official", "invalid", "unfrozen", "ruler_check_before", "ruler_check_after", "rows", "speed_ranking",
    "robustness_ranking", "audit_coverage", "definitions", "test_tracks", "track_labels",
    # rows
    "method", "baseline", "status", "flags", "evals", "evals_versions", "n_valid", "gen_ratio", "gen_ratio_fresh",
    "n_fresh_valid", "per_track", "R_valid", "R_lo", "R_slow", "robust_n", "robust_valid", "robust_partial",
    "offmodel_status", "per_scenario", "val_used", "external_file", "offmodel_ranges", "lap2_std", "valid",
    "reason", "min_margin", "disturb_ok", "disturb_k", "disturb_mean", "disturb_worst", "pareto", "run_json",
    "run_id", "speed_rank", "robustness_rank", "cpu_time_s", "wall_s", "offmodel_cpu_h", "method_files_sha256",
    "practice_gain", "error", "ignored_foreign", "snapshot_ignore",
    # s4.3.4 (4): `landlock` | `detect-only` (per run record, per audit summary, combined per row / per board)
    "isolation", "isolation_train", "isolation_run",
    # every ignored shared-state change: {path, change, sha256, pattern, track | method}
    "ignored_paths", "path", "change", "sha256", "pattern",
    # per_track entries
    "track", "label", "lap2", "T_ref", "ratio", "n", "rate", "valid_runs", "partial",
    # v3 (SDD v3 s4.2, D3): ruler version and the elevation data tier of each track, read from the data by the harness (never typed by a person)
    "ruler_version", "source_tier",
})

AUDIT_COVERAGE = (
    "稽核涵蓋範圍（L1–L5：L1 API 守衛、L2 行為稽核、L3 產物掃描、L4 宣告對照、L5 零樣本評測規則）。"
    "同 uid 主機上無法偵測的事：(1) 沒有 hook 的子程序內的讀取與萬用字元讀取（`cat data_v3/tracks/*/raw.csv`）；"
    "(2) 原生程式碼的檔案讀取（`ctypes` 呼叫 libc `open`）；(3) 偽造稽核紀錄（同 uid 可寫管線）；"
    "(4) 窗長短於 0.45 圈的部分副本，或非相似變換（例如各向異性縮放）的資料副本；(5) 轉成非座標表示再嵌入（例如只存速度剖面或權重）；"
    "(6) 「讀了但沒存」的超參數調整；(7) 方法作者在方法之外**得知**測試賽道（TUMFTM 資料集公開，v1 報告公開）——尤其 "
    + "、".join(f"`{n}`" for n in sorted(splits.TEST_PUBLIC, reverse=True)) + "；"
    "(8) 守衛本身被行程內 monkeypatch（L2 仍有效，但 L1 失效）。"
    "另：評測計數只約束經官方 harness 的評測；改名重評使計數歸零、整串重寫 `eval_log.jsonl` 並同步改寫錨點檔，"
    "都無法由 harness 阻止（由驗證者稽核）；v2.1 加註：錨點檔另與 git 已提交版本比對（已提交的列不得被改），但同 uid 連 git 歷史一起重寫仍無法阻止。"
    "（v2.1 加註）稽核序號與結束記錄只能發現『靜音』，不能阻止同一行程內改寫稽核模組（序號可被讀取與回寫）；fork 出的子行程"
    "在註冊後被靜音，與以 `os._exit` 結束的子行程無法區分（摘要列出 `audit_children_without_end`，不標記）；"
    "訓練期允許開啟 GPU 裝置節點時，GPU 顯示記憶體可能殘留前一個行程的資料（機密性，驅動不保證清零）且 `ioctl` 攻擊面開放；"
    "pytest 的 setuptools entry-point 外掛與 `sitecustomize` 不在測試階段的拒絕範圍（外掛名單印在 pytest 標頭）。"
)


def _sum_or_none(vals):
    """Sum of the non-None values; None when there is none (no data is not zero)."""
    v = [x for x in vals if x is not None]
    return sum(v) if v else None


def _cat_or_none(lists):
    ls = [l for l in lists if l is not None]
    return [x for l in ls for x in l] if ls else None


def snapshot_paths_table(paths):
    """Markdown lines listing EVERY ignored shared-state change with its sha256 (not only the count)."""
    if paths is None:
        return ["ignored paths: n/a (records without `ignored_paths`)"]
    if not paths:
        return ["ignored paths: none"]
    out = ["ignored paths (every change that was not flagged because of SNAPSHOT_IGNORE):", "",
           "| path | change | sha256 | pattern |", "|---|---|---|---|"]
    out += [f"| `{p['path']}` | {p['change']} | `{p.get('sha256')}` | `{p.get('pattern')}` |" for p in paths]
    return out


def snapshot_notice(ignored_total=None):
    """V2-S4(8) / s7.3 (a) (r5): the snapshot ignore list, verbatim, with the `ignored_foreign` count; printed at the
    foot of every board and in report.md."""
    n = "n/a" if ignored_total is None else str(ignored_total)
    return ("共享暫存快照忽略清單：`harness_v3/limits.SNAPSHOT_IGNORE` 允許快照比對忽略共用開發主機上「已知外來寫入者」的路徑"
            "（fnmatch 樣式；符合者只計入 `ignored_foreign`，不標記 `cross_run_state`）。這在構造上是偵測漏洞：控制器也能把跨 run 的"
            "狀態寫進清單內的路徑而不被標記。官方評分清單（`SNAPSHOT_IGNORE`，v2.1 起必為空）：" + (", ".join(limits.SNAPSHOT_IGNORE) or "（空）")
            + "；開發主機（僅非官方評分）清單（`SNAPSHOT_IGNORE_DEV`）原文：" + (", ".join(limits.SNAPSHOT_IGNORE_DEV) or "（空）")
            + f"。本次 ignored_foreign 合計 = {n}。")


DEFINITIONS = (
    "`public` 賽道已知被 v1 方法調過、資料公開；`fresh` 賽道未被 v1 方法使用。"
    "`gen_ratio_fresh` 只取 `fresh` 兩條且有效者，為資訊欄，不參與排序。"
)


# ------------------------------------------------------------------ pure aggregation (V2-R4, R9, R11, R13, R14)
def wilson_lower(k, n, z=Z95):
    if n <= 0:
        return None
    p = k / n
    return (p + z * z / (2 * n) - z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / (1 + z * z / n)


def tier_of(t, root=None):
    """Elevation data tier ('A' | 'B' | 'C') of a track, read from data_v3/tracks/<t>/elevation.npz by the harness itself (SDD v3 s4.3: the
    tier column of a result table is brought in automatically, never typed or read by a person)."""
    import numpy as np
    f = (ROOT if root is None else Path(root)) / "data_v3" / "tracks" / t / "elevation.npz"
    if not f.is_file():
        return None
    return str(np.load(f)["source_tier"])


def track_label(t):
    return "public" if t in splits.TEST_PUBLIC else ("fresh" if t in splits.TEST_FRESH else splits.GROUP_OF.get(t))


def gen_aggregate(per_track):
    """per_track: {track: {"valid": bool, "lap2": float|None, "T_ref": float|None}} (test-group tracks).
    Returns n_valid, gen_ratio (None when no valid track), gen_ratio_fresh (None if neither fresh track valid),
    n_fresh_valid and the per-track list with labels."""
    rows, logs, logs_f = [], [], []
    for t in sorted(per_track):
        r = per_track[t]
        ok = bool(r["valid"]) and r.get("lap2") is not None and r.get("T_ref")
        ratio = (r["lap2"] / r["T_ref"]) if ok else None
        if ok:
            logs.append(math.log(ratio))
            if t in splits.TEST_FRESH:
                logs_f.append(math.log(ratio))
        rows.append({"track": t, "label": track_label(t), "source_tier": tier_of(t), "valid": bool(r["valid"]), "lap2": r.get("lap2"),
                     "T_ref": r.get("T_ref"), "ratio": ratio})
    return {"n_valid": len(logs), "gen_ratio": math.exp(sum(logs) / len(logs)) if logs else None,
            "gen_ratio_fresh": math.exp(sum(logs_f) / len(logs_f)) if logs_f else None,
            "n_fresh_valid": len(logs_f), "per_track": rows}


def pool_robust(offs):
    """offs: list of {"n", "valid", "R_slow", "partial"} per test track -> pooled Wilson numbers (V2-R13):
    n = completed runs of all tracks, never the mean of per-track R_lo."""
    n = sum(o["n"] for o in offs)
    v = sum(o["valid"] for o in offs)
    slow_w = [(o["R_slow"], o["valid"]) for o in offs if o.get("R_slow") is not None and o["valid"]]
    slow = (sum(a * b for a, b in slow_w) / sum(b for _, b in slow_w)) if slow_w else None
    return {"robust_n": n, "robust_valid": v, "R_valid": (v / n) if n else None,
            "R_lo": wilson_lower(v, n), "R_slow": slow, "robust_partial": any(o.get("partial") for o in offs)}


def speed_key(r):
    return (-r["n_valid"], r["gen_ratio"] if r["gen_ratio"] is not None else math.inf, r["method"])


def robust_key(r):
    return (-(r["R_lo"] if r["R_lo"] is not None else -1.0), r["method"])


def rank_generalist(rows):
    """Adds speed_rank / robustness_rank (1-based, clean and complete rows only; others None).  The two orders are
    computed independently."""
    elig = [r for r in rows if r["status"] == "clean"]
    spd = sorted([r for r in elig if r["n_valid"] > 0], key=speed_key)
    rob = sorted([r for r in elig if r["R_lo"] is not None and not r["robust_partial"]], key=robust_key)
    for r in rows:
        r["speed_rank"] = r["robustness_rank"] = None
    for i, r in enumerate(spd, 1):
        r["speed_rank"] = i
    for i, r in enumerate(rob, 1):
        r["robustness_rank"] = i
    return [r["method"] for r in spd], [r["method"] for r in rob]


def pareto_flags(rows):
    """Per-track mode (V2-R9): rows with lap2_std and R_lo (complete off-model) are compared; others get None."""
    elig = [r for r in rows if r.get("lap2_std") is not None and r.get("R_lo") is not None
            and not r.get("robust_partial")]
    for r in rows:
        r["pareto"] = None
    for a in elig:
        dominated = any((b["lap2_std"] <= a["lap2_std"] and b["R_lo"] >= a["R_lo"]) and
                        (b["lap2_std"] < a["lap2_std"] or b["R_lo"] > a["R_lo"]) for b in elig if b is not a)
        a["pareto"] = not dominated


def runtime_flags(rec_flags, warnings, method_eval, manifest, ranges):
    """Flags that come from the run records and the method's files (cpu_budget, cross_run_state, eval cap, seeds)."""
    fl = []
    if "cpu_budget" in rec_flags:
        fl.append("cpu_budget")
    if "cross_run_state" in rec_flags or "cross_run_state" in warnings:
        fl.append("cross_run_state")
    if method_eval and method_eval.get("flagged"):
        fl.append("eval_cap_exceeded")
    if manifest and manifest.get("uses_offmodel_ranges"):
        if ranges is None or not ranges["tuning"] or not ranges["holdout"]:
            fl.append("seed_range_missing")
        elif hm.ranges_overlap(ranges["tuning"], ranges["holdout"]):
            fl.append("seed_overlap")
    if "seed_overlap" in warnings and "seed_overlap" not in fl:
        fl.append("seed_overlap")
    return fl


def final_status(audit_status, audit_codes, rt_flags):
    """clean | unaudited | flagged:<primary>; `flags` lists every code (audit codes, then runtime flags)."""
    codes = list(audit_codes) + [f for f in rt_flags if f not in audit_codes]
    if audit_status == "unaudited":
        return "unaudited", codes
    if audit_status.startswith("flagged:"):
        return audit_status, codes
    if rt_flags:
        return f"flagged:{rt_flags[0]}", codes
    return "clean", codes


# ------------------------------------------------------------------ reading records (the only inputs)
def clean_env():
    global _HOME
    if _HOME is None:
        _HOME = tempfile.mkdtemp(prefix="paddock-harness-home-")
    env = {"PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": _HOME, "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
           "PYTHONDONTWRITEBYTECODE": "1"}
    for hook in ("PADDOCK_LANDLOCK_ABI", "PADDOCK_SNAPSHOT_HOME"):    # harness-side test hooks (s4.3.4; never reach a controller)
        if os.environ.get(hook) is not None:
            env[hook] = os.environ[hook]
    return env


_HOME = None


def discover():
    d = ROOT / "methods_v2"
    return sorted(p.name for p in d.iterdir() if p.is_dir() and not p.name.startswith("_")
                  and (p / "policy.py").is_file()) if d.is_dir() else []


def run_jsons(results, method, track):
    d = results / "runs" / method / track
    if not d.is_dir():
        return {}
    return {p.name: p.stat().st_mtime_ns for p in d.glob("*.json")
            if not p.name.endswith((".standard.json", ".runs.json"))}


def score_method(results, method, track, K, offmodel, workers, generalist, official=False):
    """Run ruler_v3.score in a clean subprocess; return the parsed run record (or {'error': ...})."""
    before = run_jsons(results, method, track)
    cmd = [PY, "-I", "-B", str(ENTRY), "ruler_v3.score", "--method", method, "--track", track,
           "--disturb", str(K), "--results-dir", str(results), "--workers", str(workers)]
    if offmodel:
        cmd.append("--offmodel")
    if generalist:
        cmd.append("--generalist")
    if official:
        cmd.append("--official")
    p = subprocess.run(cmd, cwd=ROOT, env=clean_env(), capture_output=True, text=True,
                       stdin=subprocess.DEVNULL, timeout=7 * 24 * 3600)
    after = run_jsons(results, method, track)
    new = sorted((n for n in after if n not in before), key=lambda n: after[n])
    if p.returncode != 0 or not new:
        return {"error": f"ruler_v3.score failed (rc={p.returncode}): {(p.stderr or p.stdout).strip()[-300:]}",
                "score_rc": p.returncode}
    path = results / "runs" / method / track / new[-1]
    rec = json.loads(path.read_text())
    rec["_path"] = str(path)
    return rec


def latest_audit(results, method, base=None):
    """The newest audit summary WRITTEN BY THE HARNESS PARENT (r7 blue, B2): `results_v3/audit/<method>/INDEX.jsonl`
    (appended by train_audited only; the training child cannot write results_v3 under Landlock) lists run_id and the
    sha256 of each `<run_id>.json` / `.jsonl`; a summary that is not listed with matching hashes (forged, edited,
    created by the method) is NOT trusted, and the order is the index order, not the summary's own `created_utc`.
    r7 blue2: the LAST index entry decides, finished or not: a run that started and never finished, or whose
    summary no longer matches the index, is an `unaudited` placeholder (never a fall back to an older `clean`).
    MED-1: the summary records the SHA-256 of the method directory when the audit finished; the audit applies to the
    directory as it is NOW (`base` = methods directory, default the one the summary recorded): any difference makes the
    method `unaudited` (`audit_note: method_files_changed`).
    Without any index (records that predate it) the old rule applies (`created_utc`) and the summary carries
    `audit_index: "legacy"`."""
    from . import audit
    d = results / "audit" / method
    items, mode = audit.verified_audits(d)
    if not items:
        return None
    best = dict(items[-1])
    best["audit_index"] = mode
    want = best.get("method_sha256")
    if want is not None and best.get("status") != "unaudited":
        try:
            if base is None:
                rec_dir = best.get("method_dir")
                nb = Path(rec_dir).parent if rec_dir else None
            else:
                nb = Path(base)
            have = audit.method_tree_sha256(method, nb) if nb is not None else None
        except Exception:
            have = None
        if have != want:
            best.update(status="unaudited", audit_note="method_files_changed")
            best["codes"] = list(best.get("codes") or [])
    return best


def extract_track(rec):
    """Fields of one run record used by the boards."""
    std = rec["standard"]
    off = rec.get("offmodel")
    dist = rec.get("disturbance")
    return {
        "valid": bool(std["valid"]), "lap2": std["lap2"] if std["valid"] else None,
        "reason": None if std["valid"] else std["reason"], "min_margin": std.get("min_margin"),
        "T_ref": rec.get("T_ref"), "flags": rec.get("flags", []), "warnings": rec.get("warnings", []),
        "disturb_ok": dist["ok"] if dist else None, "disturb_k": dist["K"] if dist else None,
        "disturb_mean": dist["mean"] if dist else None, "disturb_worst": dist["worst"] if dist else None,
        "off": None if not off else {"n": off["n"], "valid": off["valid"], "R_slow": off["R_slow"],
                                     "R_lo": off["R_lo"], "R_valid": off["R_valid"], "partial": off["partial"],
                                     "status": off["status"], "per_scenario": off["per_scenario"],
                                     "cpu_h": off["offmodel_cpu_h"]},
        "method_files_sha256": rec.get("method_files_sha256"), "external": rec.get("external_files", []),
        "run_json": rec.get("_path"), "run_id": rec.get("run_id"),
        "cpu_time_s": rec.get("resources", {}).get("cpu_time_s"),
        "wall_s": rec.get("resources", {}).get("wall_s"),
        "practice_gain": (rec.get("practice") or {}).get("gain_N"),
        # records written before `ignored_foreign` existed have no such key: None (shown as n/a), never 0
        "ignored_foreign": (rec.get("cross_run_state") or {}).get("ignored_foreign"),
        "ignored_paths": (rec.get("cross_run_state") or {}).get("ignored_paths"),
        "isolation": rec.get("isolation"),
        "env": (rec.get("env_fingerprint") or {}).get("sha256"), "ruler": rec.get("ruler_sha256"),
        "ruler_status": rec.get("ruler_status"),
    }


def per_track_row(method, rec, baseline=False):
    t = extract_track(rec)
    off = t["off"]
    row = {"method": method, "baseline": baseline, "valid": t["valid"], "lap2_std": t["lap2"], "reason": t["reason"],
           "min_margin": t["min_margin"], "disturb_ok": t["disturb_ok"], "disturb_k": t["disturb_k"],
           "disturb_mean": t["disturb_mean"], "disturb_worst": t["disturb_worst"],
           "run_json": t["run_json"], "run_id": t["run_id"], "flags": t["flags"], "status": "shown",
           "R_valid": off["R_valid"] if off else None, "R_lo": off["R_lo"] if off else None,
           "R_slow": off["R_slow"] if off else None, "robust_n": off["n"] if off else None,
           "robust_partial": bool(off["partial"]) if off else False,
           "offmodel_status": off["status"] if off else None, "per_scenario": off["per_scenario"] if off else None,
           "offmodel_cpu_h": off["cpu_h"] if off else None, "practice_gain": t["practice_gain"],
           "ignored_foreign": t["ignored_foreign"], "isolation": t["isolation"],
           "ignored_paths": [dict(p, track=t["track"]) for p in (t.get("ignored_paths") or [])]
           if t.get("ignored_paths") is not None else None}
    return row, t


def generalist_row(method, per_track_t, audit, manifest, ranges, eval_info):
    """per_track_t: {track: extract_track dict}.  Returns one board row."""
    agg = gen_aggregate({t: {"valid": d["valid"], "lap2": d["lap2"], "T_ref": d["T_ref"]}
                         for t, d in per_track_t.items()})
    pool = pool_robust([d["off"] for d in per_track_t.values() if d["off"]]) if any(
        d["off"] for d in per_track_t.values()) else {"robust_n": 0, "robust_valid": 0, "R_valid": None,
                                                       "R_lo": None, "R_slow": None, "robust_partial": False}
    rec_flags = sorted({f for d in per_track_t.values() for f in d["flags"]})
    warns = sorted({w for d in per_track_t.values() for w in d["warnings"]})
    rt = runtime_flags(rec_flags, warns, eval_info, manifest, ranges)
    if audit is None:
        a_status, a_codes = "unaudited", []
    else:
        a_status, a_codes = audit["status"], audit["codes"]
    status, flags = final_status(a_status, a_codes, rt)
    inc = [t for t, d in per_track_t.items() if d["off"] and d["off"]["partial"]]
    ext = sorted({e for d in per_track_t.values() for e in d["external"]})
    row = {"method": method, "baseline": method == "reference", "status": status, "flags": flags,
           "evals": eval_info["n"] if eval_info else None, "evals_versions": eval_info["versions"] if eval_info else None,
           **agg, **pool, "offmodel_status": ("incomplete:cpu_budget_offmodel" if inc else "complete"),
           "val_used": audit["val_used"] if audit else None, "external_file": bool(ext),
           "offmodel_ranges": "declared" if (manifest and manifest.get("uses_offmodel_ranges")) else None,
           "cpu_time_s": sum(d["cpu_time_s"] or 0 for d in per_track_t.values()),
           "isolation_run": combine_isolation(d.get("isolation") for d in per_track_t.values()),
           "isolation_train": audit.get("isolation") if audit else None,
           "isolation": combine_isolation([d.get("isolation") for d in per_track_t.values()]
                                          + [audit.get("isolation") if audit else None]),
           "ignored_foreign": _sum_or_none(d.get("ignored_foreign") for d in per_track_t.values()),
           "ignored_paths": _cat_or_none(
               [dict(p, track=t) for p in (d.get("ignored_paths") or [])] if d.get("ignored_paths") is not None else None
               for t, d in per_track_t.items()),
           # no off-model data at all -> None (n/a), not 0.0
           "offmodel_cpu_h": _sum_or_none(d["off"]["cpu_h"] for d in per_track_t.values() if d["off"]),
           "method_files_sha256": next((d["method_files_sha256"] for d in per_track_t.values()
                                        if d["method_files_sha256"]), None)}
    return row


def combine_isolation(values):
    """s4.3.4 (4): `landlock` only if EVERY known value is `landlock`; any other known value (including an unknown
    string) makes the whole `detect-only`; None when nothing is known (records written before r7)."""
    vals = [v for v in values if v is not None]
    if not vals:
        return None
    return "landlock" if all(v == "landlock" for v in vals) else "detect-only"


ISOLATION_TEXT = (
    "隔離層級（§4.3.4，r7）：`isolation=landlock` 表示訓練期（`train_audited`）以 Landlock 在核心層禁止讀取測試組賽道資料、"
    "v1 封存資料夾、`.git/`、`results_v3/`、`report/`，且評分期控制器以 Landlock 禁止寫入私有 cwd 與私有 `TMPDIR` 以外的位置、"
    "（v2.1）禁止讀取 `.git/`、`results_v3/`、`report/`、`data/`、v1 封存、其他測試賽道、他人的方法與研究目錄、評分器私有暫存（目錄仍可列出）；"
    "`isolation=detect-only` 表示核心不支援或 ABI 低於 3（或測試以注入 ABI 關閉），改以快照比對、評分前後雜湊、稽核 hook 與產物掃描"
    "「事後偵測」，上列八項殘留風險與忽略清單漏洞全部維持原樣。Landlock 不限制網路與行程間通訊，`.git/` 以外的 git 歷史副本"
    "與網域外的同 uid 行程不受限（§7.3 (i)）。")


WALLCLOCK_TEXT = (
    "牆鐘類容差暫定與官方牆鐘結果的註記（§7.3 (l)，r11；r12 更新）：`TOL-S-RATIO`、`TOL-S-ABS`、`TOL-S-CL`、`TOL-S-COLD` 4 個牆鐘類容差原在日常（共用）工作站上量得而標為暫定；r12（使用者 2026-10-10 核可）已在 paddock 帳號依 §T.0.9 重測並收緊為 4.0、0.5 s、10 s、20 s（量測見 report/gcal_v2_1_walltime.md）。該次重測時主機仍有桌面程式在跑（load average 約 4–6），因此排行榜上任何牆鐘類的官方結果（V2-S5 的耗時、V2-R12(e)、V2-R5 牆鐘）仍必須附註「未於專用主機量測」，直到在無桌面負載的專用主機再量一次。")


def wallclock_notice():
    """The board footer line of s7.3 (l): wall-clock results are not measured on a dedicated host."""
    return WALLCLOCK_TEXT


def isolation_notice(doc):
    """The board footer line for the isolation level: the explanation and the actual level of THIS board / each method."""
    iso = doc.get("isolation")
    lines = [ISOLATION_TEXT, "", f"本榜 isolation={iso if iso is not None else 'n/a'}。"]
    rows = doc.get("rows") or []
    weak = [r["method"] for r in rows if r.get("isolation") == "detect-only"]
    unknown = [r["method"] for r in rows if r.get("isolation") is None]
    if weak:
        lines.append("**isolation=detect-only**：" + ", ".join(f"`{m}`" for m in weak) + "（Landlock 未生效，僅事後偵測）。")
    if unknown:
        lines.append("isolation 未記錄（r7 之前的紀錄）：" + ", ".join(f"`{m}`" for m in unknown) + "。")
    return "\n".join(lines)


# ------------------------------------------------------------------ rendering
def f(v, nd):
    return "n/a" if v is None else f"{v:.{nd}f}"


def pct(v):
    return "n/a" if v is None else f"{100 * v:+.1f}%"


def render_track(doc):
    md = [f"# Leaderboard — track={doc['track']} K={doc['K']}", ""]
    if doc["invalid"]:
        md += ["**LEADERBOARD INVALID — ruler modified during scoring.**", ""]
    if doc["unfrozen"]:
        md += [f"**{UNFROZEN_TAG}**", ""]
    md += [f"Generated {doc['generated_utc']} | ruler: {doc['ruler_sha256'][:12]} ({doc['ruler_status']}) | "
           f"env fingerprint: {(doc['env_fingerprint'] or 'n/a')[:12]} | `reference` is a baseline.", "",
           "Speed and robustness are shown side by side and are NOT combined. `pareto`: nobody has a lap2_std <= and an "
           "R_lo >= with one strict (V2-R9).", "",
           "| speed rank | method | valid | lap2_std (s) | disturb ok/K | min_margin (m) | R_valid | R_lo | R_slow | "
           "off-model status | robustness rank | pareto | invalid reason |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in doc["rows"]:
        d = "n/a" if r["disturb_k"] is None else f"{r['disturb_ok']}/{r['disturb_k']}"
        md.append("| " + " | ".join([
            str(r["speed_rank"]) if r["speed_rank"] else "-", r["method"] + (" (baseline)" if r["baseline"] else ""),
            "True" if r["valid"] else "False", f(r["lap2_std"], 3), d, f(r["min_margin"], 2), f(r["R_valid"], 3),
            f(r["R_lo"], 3) + (" partial" if r["robust_partial"] else ""), pct(r["R_slow"]),
            r["offmodel_status"] or "n/a", str(r["robustness_rank"]) if r["robustness_rank"] else "-",
            "n/a" if r["pareto"] is None else str(r["pareto"]), r["reason"] or ""]) + " |")
    md += ["", AUDIT_COVERAGE, "", snapshot_notice(doc.get("ignored_foreign")), "", isolation_notice(doc), "", wallclock_notice(), "",
           DEFINITIONS, ""]
    return "\n".join(md)


def render_generalist(doc):
    md = [f"# Generalist leaderboard (ruler v3; NOT comparable with the v2 boards) — test tracks {', '.join(doc['test_tracks'])}", ""]
    if doc["invalid"]:
        md += ["**LEADERBOARD INVALID — ruler modified during scoring.**", ""]
    if doc["unfrozen"]:
        md += [f"**{UNFROZEN_TAG}**", ""]
    md += [f"Generated {doc['generated_utc']} | ruler: {doc['ruler_sha256'][:12]} ({doc['ruler_status']}) | "
           f"env fingerprint: {(doc['env_fingerprint'] or 'n/a')[:12]}", "",
           "Track labels: " + ", ".join(f"{t}={l}" for t, l in doc["track_labels"].items()), "",
           "Two boards, never combined (V2-R14).  Only `clean` methods are ranked.", "",
           "## Speed board (key: -n_valid, gen_ratio, name)", "",
           "| rank | method | status | n_valid | gen_ratio | gen_ratio_fresh (n) | evals |", "|---|---|---|---|---|---|---|"]
    byname = {r["method"]: r for r in doc["rows"]}
    for r in sorted(doc["rows"], key=lambda r: (r["speed_rank"] is None, r["speed_rank"] or 0, r["method"])):
        ev = "n/a" if r["evals"] is None else f"{r['evals']}（版本數 {r['evals_versions']}）"
        md.append(f"| {r['speed_rank'] or '-'} | {r['method']}{' (baseline)' if r['baseline'] else ''} | "
                  f"{r['status']}{(' [' + ','.join(r['flags']) + ']') if r['flags'] else ''} | {r['n_valid']} | "
                  f"{f(r['gen_ratio'], 4)} | {f(r['gen_ratio_fresh'], 4)} ({r['n_fresh_valid']}) | {ev} |")
    md += ["", "## Robustness board (key: -R_lo, name; pooled Wilson 95% lower bound over all test-track runs)", "",
           "| rank | method | R_valid | R_lo | R_slow | n | off-model status | val_used |", "|---|---|---|---|---|---|---|---|"]
    for r in sorted(doc["rows"], key=lambda r: (r["robustness_rank"] is None, r["robustness_rank"] or 0, r["method"])):
        md.append(f"| {r['robustness_rank'] or '-'} | {r['method']} | {f(r['R_valid'], 3)} | "
                  f"{f(r['R_lo'], 3)}{' partial' if r['robust_partial'] else ''} | {pct(r['R_slow'])} | {r['robust_n']} | "
                  f"{r['offmodel_status']} | {r['val_used'] if r['val_used'] is not None else 'n/a'} |")
    md += ["", "## Per track", "", "| method | track | label | data tier | valid | lap2 (s) | T_ref (s) | ratio |", "|---|---|---|---|---|---|---|---|"]
    for r in doc["rows"]:
        for t in r["per_track"]:
            md.append(f"| {r['method']} | {t['track']} | {t['label']} | {t.get('source_tier') or 'n/a'} | {t['valid']} | {f(t['lap2'], 3)} | "
                      f"{f(t['T_ref'], 3)} | {f(t['ratio'], 4)} |")
    md += ["", AUDIT_COVERAGE, "", snapshot_notice(doc.get("ignored_foreign")), "", isolation_notice(doc), "", wallclock_notice(), "",
           DEFINITIONS, ""]
    return "\n".join(md)


def assert_fields(doc):
    """V2-R14(a): every key of the output JSON is in LEADERBOARD_FIELDS and none names a combined number."""
    def walk(o, path=""):
        if isinstance(o, dict):
            for k, v in o.items():
                if k not in LEADERBOARD_FIELDS and not path.endswith(("per_scenario", "track_labels")):
                    raise AssertionError(f"field {path}/{k} not in LEADERBOARD_FIELDS")
                if any(p in k.lower() for p in FORBIDDEN_KEY_PARTS):
                    raise AssertionError(f"forbidden field name {k}")
                walk(v, f"{path}/{k}")
        elif isinstance(o, list):
            for v in o:
                walk(v, path)
    walk(doc)


def write_outputs(results, name, doc, text):
    assert_fields(doc)
    results.mkdir(parents=True, exist_ok=True)
    (results / f"{name}.json").write_text(json.dumps(doc, indent=1, sort_keys=True, allow_nan=False) + "\n")
    (results / f"{name}.md").write_text(text)


# ------------------------------------------------------------------ main
def check_ruler():
    from ruler_v3 import integrity
    r = integrity.check()
    return {"MODIFIED": "modified", "UNFROZEN": "unfrozen", "OK": "ok"}[r["status"]], r


def main(argv=None):
    ap = argparse.ArgumentParser(description="Build the v2 leaderboards")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--track")
    g.add_argument("--mode", choices=["generalist"])
    ap.add_argument("--methods", default=None)
    ap.add_argument("--K", type=int, default=10)
    ap.add_argument("--no-offmodel", action="store_true")
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--results-dir", default=None)
    ap.add_argument("--eval-log", default=None)
    ap.add_argument("--anchor", default=None)
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0
    results = Path(a.results_dir) if a.results_dir else RESULTS
    log = Path(a.eval_log) if a.eval_log else results / "eval_log.jsonl"
    anchor = Path(a.anchor) if a.anchor else evallog.ANCHOR
    try:
        evallog.verify(log, anchor)                                    # exit 7 before anything is scored
        evallog.check_anchor_against_git(anchor)                       # v2.1 item 9: committed anchor rows must not change
    except evallog.ChainError as e:
        print(f"EVAL LOG INVALID: {e}", file=sys.stderr)
        return 7
    state, chk = check_ruler()
    if state == "modified":
        print("RULER_V3 MODIFIED " + " ".join(chk["bad"]))
        print("ABORT: ruler check failed before scoring; nothing scored.", file=sys.stderr)
        return 3
    unfrozen = state == "unfrozen"
    # s4.3.4 (3), V2-S4(12): a scoring of a FROZEN ruler is an official scoring and needs an empty SNAPSHOT_IGNORE
    official_run = state == "ok"
    if official_run and limits.SNAPSHOT_IGNORE:
        print("OFFICIAL REFUSED: harness_v3/limits.SNAPSHOT_IGNORE is not empty "
              f"({len(limits.SNAPSHOT_IGNORE)} pattern(s)); an official scoring requires an empty list", file=sys.stderr)
        return 8
    avail = discover()
    names = [m.strip() for m in a.methods.split(",") if m.strip()] if a.methods else avail
    bad = [m for m in names if m not in avail and m != "reference"]
    if bad:
        print(f"unknown / unscoreable methods (need methods_v2/<name>/policy.py): {bad}", file=sys.stderr)
        return 2
    offmodel = not a.no_offmodel
    now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    envs, rulers = set(), set()

    if a.track:
        if not (ROOT / "data_v3" / "tracks" / a.track / "processed.npz").exists():
            print(f"unknown track {a.track}", file=sys.stderr)
            return 2
        rows, ts = [], []
        for m in ["reference"] + [x for x in names if x != "reference"]:
            rec = score_method(results, m, a.track, a.K, offmodel, a.workers, False, *([True] if official_run else []))
            if "error" in rec:
                rows.append({"method": m, "baseline": m == "reference", "valid": False, "lap2_std": None,
                             "reason": None, "min_margin": None, "disturb_ok": None, "disturb_k": None,
                             "disturb_mean": None, "disturb_worst": None, "run_json": None, "run_id": None,
                             "flags": [], "status": "shown", "R_valid": None, "R_lo": None, "R_slow": None,
                             "robust_n": None, "robust_partial": False, "offmodel_status": None,
                             "per_scenario": None, "offmodel_cpu_h": None, "practice_gain": None,
                             "error": rec["error"]})
                continue
            row, t = per_track_row(m, rec, m == "reference")
            rows.append(row)
            envs.add(t["env"])
            rulers.add(t["ruler"])
        envs.discard(None)
        if len(envs) > 1:
            print("ENV FINGERPRINT MISMATCH: scored under different environments", file=sys.stderr)
            print("ABORT: leaderboard not written.", file=sys.stderr)
            return 5
        pareto_flags(rows)
        spd = sorted([r for r in rows if r["valid"]], key=lambda r: (r["lap2_std"], r["method"]))
        rob = sorted([r for r in rows if r["R_lo"] is not None and not r["robust_partial"]], key=robust_key)
        for r in rows:
            r["speed_rank"] = r["robustness_rank"] = None
        for i, r in enumerate(spd, 1):
            r["speed_rank"] = i
        for i, r in enumerate(rob, 1):
            r["robustness_rank"] = i
        state2, chk2 = check_ruler()
        invalid = state2 == "modified" or state != state2
        doc = {"schema": 2, "mode": "track", "track": a.track, "K": a.K, "generated_utc": now,
               "ruler_sha256": chk2["overall"], "ruler_status": "UNFROZEN" if unfrozen else "FROZEN",
               "env_fingerprint": next(iter(envs), None), "official": state == "ok" and not invalid,
               "invalid": invalid, "unfrozen": unfrozen, "ruler_check_before": chk["status"],
               "ruler_check_after": chk2["status"], "rows": sorted(rows, key=lambda r: (r["speed_rank"] is None, r["speed_rank"] or 0, r["method"])),
               "speed_ranking": [r["method"] for r in spd], "robustness_ranking": [r["method"] for r in rob],
               "audit_coverage": AUDIT_COVERAGE, "definitions": DEFINITIONS,
               "snapshot_ignore": list(limits.SNAPSHOT_IGNORE) if official_run else list(limits.SNAPSHOT_IGNORE) + list(limits.SNAPSHOT_IGNORE_DEV),
               "isolation": combine_isolation(r.get("isolation") for r in rows),
               "ignored_foreign": _sum_or_none(r.get("ignored_foreign") for r in rows),
               "ignored_paths": _cat_or_none([dict(p, method=r["method"]) for p in r["ignored_paths"]]
                                             if r.get("ignored_paths") is not None else None for r in rows)}
        text = render_track(doc)
        write_outputs(results, f"leaderboard_{a.track}", doc, text)
        print(text)
        return 4 if invalid else 0

    # ---------------- generalist
    tests = sorted(splits.TEST)
    rows, per_method_runs = [], {}
    for m in ["reference"] + [x for x in names if x != "reference"]:
        per = {}
        for t in tests:
            rec = score_method(results, m, t, a.K, offmodel, a.workers, m != "reference", *([True] if official_run else []))
            if "error" in rec:
                per[t] = {"valid": False, "lap2": None, "reason": "scorer_error", "min_margin": None, "T_ref": None,
                          "flags": [], "warnings": [], "disturb_ok": None, "disturb_k": None, "disturb_mean": None,
                          "disturb_worst": None, "off": None, "method_files_sha256": None, "external": [],
                          "run_json": None, "run_id": None, "cpu_time_s": None, "wall_s": None,
                          "practice_gain": None, "env": None, "ruler": None, "ruler_status": None}
                continue
            d = extract_track(rec)
            if m == "reference":
                d["T_ref"] = d["lap2"]
            per[t] = d
            envs.add(d["env"])
        per_method_runs[m] = per
    envs.discard(None)
    if len(envs) > 1:
        print("ENV FINGERPRINT MISMATCH: scored under different environments", file=sys.stderr)
        print("ABORT: leaderboard not written.", file=sys.stderr)
        return 5
    # official evaluation count: one line per method name per invocation (reference is a baseline, not counted)
    ev_info = {}
    for m in names:
        if m == "reference":
            continue
        per = per_method_runs[m]
        mh = next((d["method_files_sha256"] for d in per.values() if d["method_files_sha256"]), None) \
            or hm.method_files_sha256(m)[0]
        evallog.record_official(m, mh, tests, log, anchor)
    summ = evallog.summary(log=log)
    for m in names:
        if m != "reference":
            s = summ[m]
            ev_info[m] = {"n": s["n"], "versions": s["versions"], "flagged": s["flagged"]}
    for m, per in per_method_runs.items():
        man, _ = hm.load_manifest(m)
        rows.append(generalist_row(m, per, latest_audit(results, m, hm.METHODS_DIR) if m != "reference" else
                                   {"status": "clean", "codes": [], "val_used": 0},
                                   man, hm.seed_ranges(m), ev_info.get(m)))
    spd_names, rob_names = rank_generalist([r for r in rows if not r["baseline"]])
    for r in rows:
        if r["baseline"]:
            r["speed_rank"] = r["robustness_rank"] = None
    state2, chk2 = check_ruler()
    invalid = state2 == "modified" or state != state2
    doc = {"schema": 2, "mode": "generalist", "K": a.K, "generated_utc": now, "ruler_sha256": chk2["overall"],
           "ruler_status": "UNFROZEN" if unfrozen else "FROZEN", "env_fingerprint": next(iter(envs), None),
           "official": state == "ok" and not invalid, "invalid": invalid, "unfrozen": unfrozen,
           "ruler_check_before": chk["status"], "ruler_check_after": chk2["status"],
           "test_tracks": tests, "ruler_version": "v3", "track_labels": {t: track_label(t) for t in tests}, "rows": rows,
           "speed_ranking": spd_names, "robustness_ranking": rob_names,
           "audit_coverage": AUDIT_COVERAGE, "definitions": DEFINITIONS,
           "snapshot_ignore": list(limits.SNAPSHOT_IGNORE) if official_run else list(limits.SNAPSHOT_IGNORE) + list(limits.SNAPSHOT_IGNORE_DEV),
           "isolation": combine_isolation(r.get("isolation") for r in rows),
           "ignored_foreign": _sum_or_none(r.get("ignored_foreign") for r in rows),
           "ignored_paths": _cat_or_none([dict(p, method=r["method"]) for p in r["ignored_paths"]]
                                         if r.get("ignored_paths") is not None else None for r in rows)}
    text = render_generalist(doc)
    write_outputs(results, "leaderboard_generalist", doc, text)
    try:
        from . import report
        report.write_report(results, doc)
    except ImportError:
        pass
    print(text)
    return 4 if invalid else 0


if __name__ == "__main__":
    try:
        rc = main()
    finally:
        if _HOME:
            shutil.rmtree(_HOME, ignore_errors=True)
    sys.exit(rc)
