# Generalist evaluation report

Generated 2026-10-30T01:51:04+00:00 | ruler 8e99db80fce9 (FROZEN)

| method | status | evals | offmodel_cpu_h | predicted_gap (s, information only) |
|---|---|---|---|---|
| reference | flagged:cross_run_state | n/a | 0.7777 | n/a |
| Gw8_alone | unaudited | evals = 1（版本數 1） | 0.4392 | n/a |

共享暫存快照忽略清單：`harness_v2/limits.SNAPSHOT_IGNORE` 允許快照比對忽略共用開發主機上「已知外來寫入者」的路徑（fnmatch 樣式；符合者只計入 `ignored_foreign`，不標記 `cross_run_state`）。這在構造上是偵測漏洞：控制器也能把跨 run 的狀態寫進清單內的路徑而不被標記。官方評分清單（`SNAPSHOT_IGNORE`，v2.1 起必為空）：（空）；開發主機（僅非官方評分）清單（`SNAPSHOT_IGNORE_DEV`）原文：/tmp/claude-*, /tmp/*copilot-tool-output*, /home/*/.codex/*, /home/*/.claude/*, /home/*/.claude.json*, /home/*/.copilot/*, /tmp/pytest-of-*, /tmp/paddock-logs-*, /tmp/paddock-numba-*, /tmp/paddock-train-*, /tmp/paddock-sbx-*, /tmp/r7sig/*。本次 ignored_foreign 合計 = 0。

隔離層級（§4.3.4，r7）：`isolation=landlock` 表示訓練期（`train_audited`）以 Landlock 在核心層禁止讀取測試組賽道資料、v1 封存資料夾、`.git/`、`results_v2/`、`report/`，且評分期控制器以 Landlock 禁止寫入私有 cwd 與私有 `TMPDIR` 以外的位置、（v2.1）禁止讀取 `.git/`、`results_v2/`、`report/`、`data/`、v1 封存、其他測試賽道、他人的方法與研究目錄、評分器私有暫存（目錄仍可列出）；`isolation=detect-only` 表示核心不支援或 ABI 低於 3（或測試以注入 ABI 關閉），改以快照比對、評分前後雜湊、稽核 hook 與產物掃描「事後偵測」，上列八項殘留風險與忽略清單漏洞全部維持原樣。Landlock 不限制網路與行程間通訊，`.git/` 以外的 git 歷史副本與網域外的同 uid 行程不受限（§7.3 (i)）。

本榜 isolation=landlock。

牆鐘類容差暫定與官方牆鐘結果的註記（§7.3 (l)，r11；r12 更新）：`TOL-S-RATIO`、`TOL-S-ABS`、`TOL-S-CL`、`TOL-S-COLD` 4 個牆鐘類容差原在日常（共用）工作站上量得而標為暫定；r12（使用者 2026-10-10 核可）已在 sandbox 帳號依 §T.0.9 重測並收緊為 4.0、0.5 s、10 s、20 s（量測見 reports/ruler-v2/gcal_v2_1_walltime.md）。該次重測時主機仍有桌面程式在跑（load average 約 4–6），因此排行榜上任何牆鐘類的官方結果（V2-S5 的耗時、V2-R12(e)、V2-R5 牆鐘）仍必須附註「未於專用主機量測」，直到在無桌面負載的專用主機再量一次。

ignored paths: none

Speed ranking: -
Robustness ranking: -
