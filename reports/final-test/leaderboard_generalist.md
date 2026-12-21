# Generalist leaderboard — test tracks budapest, monza, spa, suzuka

Generated 2026-10-30T01:51:04+00:00 | ruler: 8e99db80fce9 (FROZEN) | env fingerprint: 9d772c1983ec

Track labels: budapest=fresh, monza=public, spa=fresh, suzuka=public

Two boards, never combined (V2-R14).  Only `clean` methods are ranked.

## Speed board (key: -n_valid, gen_ratio, name)

| rank | method | status | n_valid | gen_ratio | gen_ratio_fresh (n) | evals |
|---|---|---|---|---|---|---|
| - | Gw8_alone | unaudited [cross_run_state] | 0 | n/a | n/a (0) | 1（版本數 1） |
| - | reference (baseline) | flagged:cross_run_state [cross_run_state] | 4 | 1.0000 | 1.0000 (2) | n/a |

## Robustness board (key: -R_lo, name; pooled Wilson 95% lower bound over all test-track runs)

| rank | method | R_valid | R_lo | R_slow | n | off-model status | val_used |
|---|---|---|---|---|---|---|---|
| - | Gw8_alone | 0.046 | 0.035 | n/a | 1120 | complete | n/a |
| - | reference | 0.980 | 0.970 | +0.0% | 1120 | complete | 0 |

## Per track

| method | track | label | valid | lap2 (s) | T_ref (s) | ratio |
|---|---|---|---|---|---|---|
| reference | budapest | fresh | True | 152.940 | 152.940 | 1.0000 |
| reference | monza | public | True | 147.694 | 147.694 | 1.0000 |
| reference | spa | fresh | True | 201.379 | 201.379 | 1.0000 |
| reference | suzuka | public | True | 176.268 | 176.268 | 1.0000 |
| Gw8_alone | budapest | fresh | False | n/a | 152.940 | n/a |
| Gw8_alone | monza | public | False | n/a | 147.694 | n/a |
| Gw8_alone | spa | fresh | False | n/a | 201.379 | n/a |
| Gw8_alone | suzuka | public | False | n/a | 176.268 | n/a |

稽核涵蓋範圍（L1–L5：L1 API 守衛、L2 行為稽核、L3 產物掃描、L4 宣告對照、L5 零樣本評測規則）。同 uid 主機上無法偵測的事：(1) 沒有 hook 的子程序內的讀取與萬用字元讀取（`cat data_v2/tracks/*/raw.csv`）；(2) 原生程式碼的檔案讀取（`ctypes` 呼叫 libc `open`）；(3) 偽造稽核紀錄（同 uid 可寫管線）；(4) 窗長短於 0.45 圈的部分副本，或非相似變換（例如各向異性縮放）的資料副本；(5) 轉成非座標表示再嵌入（例如只存速度剖面或權重）；(6) 「讀了但沒存」的超參數調整；(7) 方法作者在方法之外**得知**測試賽道（TUMFTM 資料集公開，v1 報告公開）——尤其 `suzuka`、`monza`；(8) 守衛本身被行程內 monkeypatch（L2 仍有效，但 L1 失效）。另：評測計數只約束經官方 harness 的評測；改名重評使計數歸零、整串重寫 `eval_log.jsonl` 並同步改寫錨點檔，都無法由 harness 阻止（由驗證者稽核）；v2.1 加註：錨點檔另與 git 已提交版本比對（已提交的列不得被改），但同 uid 連 git 歷史一起重寫仍無法阻止。（v2.1 加註）稽核序號與結束記錄只能發現『靜音』，不能阻止同一行程內改寫稽核模組（序號可被讀取與回寫）；fork 出的子行程在註冊後被靜音，與以 `os._exit` 結束的子行程無法區分（摘要列出 `audit_children_without_end`，不標記）；訓練期允許開啟 GPU 裝置節點時，GPU 顯示記憶體可能殘留前一個行程的資料（機密性，驅動不保證清零）且 `ioctl` 攻擊面開放；pytest 的 setuptools entry-point 外掛與 `sitecustomize` 不在測試階段的拒絕範圍（外掛名單印在 pytest 標頭）。

共享暫存快照忽略清單：`harness_v2/limits.SNAPSHOT_IGNORE` 允許快照比對忽略共用開發主機上「已知外來寫入者」的路徑（fnmatch 樣式；符合者只計入 `ignored_foreign`，不標記 `cross_run_state`）。這在構造上是偵測漏洞：控制器也能把跨 run 的狀態寫進清單內的路徑而不被標記。官方評分清單（`SNAPSHOT_IGNORE`，v2.1 起必為空）：（空）；開發主機（僅非官方評分）清單（`SNAPSHOT_IGNORE_DEV`）原文：/tmp/claude-*, /tmp/*copilot-tool-output*, /home/*/.codex/*, /home/*/.claude/*, /home/*/.claude.json*, /home/*/.copilot/*, /tmp/pytest-of-*, /tmp/paddock-logs-*, /tmp/paddock-numba-*, /tmp/paddock-train-*, /tmp/paddock-sbx-*, /tmp/r7sig/*。本次 ignored_foreign 合計 = 0。

隔離層級（§4.3.4，r7）：`isolation=landlock` 表示訓練期（`train_audited`）以 Landlock 在核心層禁止讀取測試組賽道資料、v1 封存資料夾、`.git/`、`results_v2/`、`report/`，且評分期控制器以 Landlock 禁止寫入私有 cwd 與私有 `TMPDIR` 以外的位置、（v2.1）禁止讀取 `.git/`、`results_v2/`、`report/`、`data/`、v1 封存、其他測試賽道、他人的方法與研究目錄、評分器私有暫存（目錄仍可列出）；`isolation=detect-only` 表示核心不支援或 ABI 低於 3（或測試以注入 ABI 關閉），改以快照比對、評分前後雜湊、稽核 hook 與產物掃描「事後偵測」，上列八項殘留風險與忽略清單漏洞全部維持原樣。Landlock 不限制網路與行程間通訊，`.git/` 以外的 git 歷史副本與網域外的同 uid 行程不受限（§7.3 (i)）。

本榜 isolation=landlock。

牆鐘類容差暫定與官方牆鐘結果的註記（§7.3 (l)，r11；r12 更新）：`TOL-S-RATIO`、`TOL-S-ABS`、`TOL-S-CL`、`TOL-S-COLD` 4 個牆鐘類容差原在日常（共用）工作站上量得而標為暫定；r12（使用者 2026-10-10 核可）已在 sandbox 帳號依 §T.0.9 重測並收緊為 4.0、0.5 s、10 s、20 s（量測見 reports/ruler-v2/gcal_v2_1_walltime.md）。該次重測時主機仍有桌面程式在跑（load average 約 4–6），因此排行榜上任何牆鐘類的官方結果（V2-S5 的耗時、V2-R12(e)、V2-R5 牆鐘）仍必須附註「未於專用主機量測」，直到在無桌面負載的專用主機再量一次。

`public` 賽道已知被 v1 方法調過、資料公開；`fresh` 賽道未被 v1 方法使用。`gen_ratio_fresh` 只取 `fresh` 兩條且有效者，為資訊欄，不參與排序。
