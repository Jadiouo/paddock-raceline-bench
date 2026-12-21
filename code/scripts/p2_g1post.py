#!/usr/bin/env python
"""Assemble report/g1_post_freeze_v2.md from the verbatim s9 outputs in results_v2/p2/s9/ (SDD_v2 s8.2 step 4)."""
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
S = ROOT / "results_v2" / "p2" / "s9"


def blk(f, maxl=None):
    t = (S / f).read_text(encoding="utf-8").rstrip("\n").splitlines()
    if maxl and len(t) > maxl:
        t = t[:maxl // 2] + ["... (omitted %d lines; full output in results_v2/p2/s9/%s)" % (len(t) - maxl, f)] + t[-maxl // 2:]
    return "```\n" + "\n".join(t) + "\n```\n"


post = (ROOT / "results_v2/final_freeze/pytest_post_freeze.out").read_text(encoding="utf-8", errors="replace").splitlines()
postsel = [l for l in post if "passed" in l or "Exit status" in l or "Elapsed" in l or "User time" in l or "Maximum resident" in l]
o = []
w = o.append
w("# G1 後重跑：§9 完成的定義逐項輸出（凍結後，h_f = 4bbc1e35…）\n")
w("> 產生：P2 階段。除標明「main 帳號」者外，皆在專用sandbox 帳號（`CUDA_VISIBLE_DEVICES=` 空）於 `<SANDBOX_REPO>`（HEAD `7d043c3`，凍結樹）執行，輸出逐字貼在下面（原始檔 `results_v2/p2/s9/`）。**沒有任何項目被調整或放寬；做不到的項目標「不能照條文通過」並寫入 `report/p2_objections.md`。**")
w("> 主機負載：執行時 load average 約 4–11（共用主機，有其他專案在跑）；牆鐘類數字（第 9 項）因此是保守估計，不是官方量測。\n")
w("## 摘要\n")
w("| §9 項 | 結果 |\n|---|---|")
rows = [
    ("1 雜湊", "**通過**：`RULER OK 4bbc1e35…`；`grep -c` = 1；v1 檢查器 `RULER OK aa6403fe…`"),
    ("2 全套測試與收集", "**部分**：凍結後 `483 passed`（0 skip、0 xfail、36:28）；收集 483 = 登錄值和 483（93 個 ID）；V2-G1…G6 的 `test_g_meta.py` 15 passed。**`scripts/check_collect_v2.py` 不存在**，無法貼出 `COLLECT OK ids=92 …`（以 `collect_manifest.json` 加總與 `--collect-only` 代替；條文自己寫 92 與 93 兩個數字，實為 93）"),
    ("3 校準報告", "**不能照條文通過**：報告檔名是 `report/gcal_v2.md`，不是 `calibration_v2.md`；`scripts/lint_reports_v2.py` 不存在"),
    ("4 變異與實測誤差報告", "**不能照條文通過**：`mutation_v2.md`／`mutation_report.json` 綁的候選雜湊是 `0ac1775e…`（r9），不等於 h_f（r10／r11 之後 `ruler_v2/`、`harness_v2/` 有變動；MU92 於凍結前後另以單項重跑）；`report/measured_errors_v2.md` 與 lint 腳本不存在"),
    ("5 SOURCES／算術", "**通過**：`SOURCES LINT OK params=49 …`；`PARAMS-ARITH OK`"),
    ("6 賽道與 M 系列", "**通過**：25 條；`test_m_tracks/spikes/cross` 136 passed（V2-M1…M11 在全套 483 內亦全過）"),
    ("7 參考控制器評分", "**通過**：見 `results_v2/report.md`：25/25 valid、ratio 1.0982–1.4207、min_margin ≥ 1.75 m；測試組擾動 10/10；測試組耐打已跑完 4×280 run（1098/1120 有效）"),
    ("8 退化對照", "**通過**：`test_d_degenerate.py` 20 passed，實測誤差如下"),
    ("9 計算時間", "**已記錄**：t_v2(D0)=0.2174 s（上限 min(7×0.1267, 1.5)=0.887）、閉迴路 2.775 s（≤30）、冷啟動 1.80 s（≤120）；負載下量測，非官方"),
    ("10 研究層 canary", "**通過**（paddock 14 + 54 passed；3 格因 paddock 讀不到 v1 封存改在 main 帳號重跑，8 passed）；`leaderboard --mode generalist` 的人工資料輸出見下"),
    ("11 驗證者報告", "**不能照條文通過**：`harness_v2/VERIFIER.md` 存在，`report/verifier_v2.md` 不存在，lint 腳本不存在"),
    ("12 v1 未被動到", "**部分**：`V1 SNAPSHOT OK`；`git status --porcelain ruler params data harness RULER.sha256` 為空；但 `git -C raceline-bench status --short` 非空：`?? fp1.time`、`?? fp1.txt`（根目錄的未追蹤檔，本任務開始前就存在，不在 methods/results/report 內，我們沒有碰）"),
    ("13 報告與 README", "`results_v2/report.md` 已產生（含 §10 圖與 §11 對照）；**`ruler_v2/README.md` 不存在**（它在凍結範圍內，不能新增）"),
    ("14 §13 決定", "`grep` 結果見下；命中的都是 r9／r10 修訂紀錄的歷史敘述，§13 內沒有「狀態為待決」的項目"),
]
for a, b in rows:
    w(f"| {a} | {b} |")


def sec(t):
    w("\n## " + t + "\n")


sec("1. 雜湊")
for f in ("01a", "01b", "01c", "01d"):
    w(blk(f + ".txt"))
sec("2. 全套測試、收集、元測試")
w("凍結後全套（`results_v2/final_freeze/pytest_post_freeze.out`，sandbox 帳號於凍結後執行；以下為該檔的摘要行與 `/usr/bin/time -v` 欄位）：\n")
w("```\n" + "\n".join(postsel) + "\n```\n")
for f in ("02a", "02c", "02d", "02b"):
    w(blk(f + ".txt"))
sec("3. 校準報告")
w("`report/calibration_v2.md` 不存在（實際檔名 `report/gcal_v2.md`，存在；另有 `results_v2/gcal/gcal_table.json`）。`scripts/lint_reports_v2.py` 不存在（見第 2 項最後一個 `ls` 輸出）。`tolerances.py` 與 §T.9.1 逐項相等是 V2-G3，包含在 `test_g_meta.py` 與全套測試內（通過）。\n")
sec("4. 變異報告")
w(blk("04a.txt"))
w(blk("04b.txt"))
w("凍結前後的單項變異重跑（`results_v2/final_freeze/mutant_*.out`，各節錄最後 4 行；測試失敗＝變異被殺）：\n")
for m in ("MU48", "MU67", "MU92"):
    t = (ROOT / f"results_v2/final_freeze/mutant_{m}.out").read_text(encoding="utf-8", errors="replace").rstrip().splitlines()[-4:]
    w(f"`{m}`：\n```\n" + "\n".join(l[:200] for l in t) + "\n```\n")
sec("5. SOURCES lint 與參數算術")
w(blk("05a.txt"))
w(blk("05b.txt", 200))
sec("6. 賽道與 M 系列")
w(blk("06b.txt"))
w(blk("06a.txt"))
sec("7. 參考控制器評分")
w("25 條標準評分、擾動與測試組耐打的完整結果見 `results_v2/p2/summary.txt` 與 `results_v2/report.md`。摘要行（原樣）：\n")
w("```\n" + "\n".join(l for l in (ROOT / "results_v2/p2/summary.txt").read_text(encoding="utf-8").splitlines() if l.startswith("RULER2")) + "\n```\n")
sec("8. 退化對照 V2-D0…D5")
w(blk("08.txt"))
sec("9. 計算時間 V2-S5（`NUMBA_NUM_THREADS=1`，`python -I -B -m pytest`）")
w(blk("09.txt"))
sec("10. 研究層 canary 與 leaderboard")
w("sandbox 帳號（`test_r_board.py`、`test_r_offmodel.py`、`test_r_proto.py`；含 `leaderboard --mode generalist` 以人工資料產生的榜）：\n")
w(blk("10a.txt", 140))
w("sandbox 帳號（`test_r_audit.py`、`test_r_canary.py`、`test_r_guard.py`）：3 格因 paddock 讀不到 `<V1_ARCHIVE>`（PermissionError）失敗，**不是尺的問題**；這 3 格（`test_V2_R2_canary_methods…`、`test_V2_R1_api_guard…[api_guard]`、`[landlock_train_read]`）改在 main 帳號重跑，整個參數化測試 8 passed：\n")
w(blk("10b.txt", 40))
w(blk("10c_lex.txt"))
sec("11. 驗證者報告")
w("`harness_v2/VERIFIER.md` 存在；`report/verifier_v2.md` 不存在。\n")
sec("12. v1 未被動到（main 帳號）")
w(blk("12.txt"))
sec("13. 報告")
w("`results_v2/report.md`、`results_v2/figures/f01…f10`（P2 產出）。`ruler_v2/README.md` 不存在。\n")
sec("14. §13 的決定")
w(blk("14.txt"))
(ROOT / "report" / "g1_post_freeze_v2.md").write_text("\n".join(o), encoding="utf-8")
print("G1POST OK lines=%d" % len(o))
