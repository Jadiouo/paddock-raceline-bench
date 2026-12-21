# 尺 v2.1 修訂提案（SDD_v2 §T.0.6 第 9 批提案）

> **狀態：提案，待作者核可。** 本文件、`docs/SDD_v2.md` 內標「r12 提案」的字句（§T.20、§T.9.2、§T.8.1、§T.7.1 殘留風險第 4 項、L3 容器列表）與 branch `ruler-v2.1` 的程式變更，都只存在於 worktree `worktrees/ruler-v2-1`。主分支與凍結樹（h_f `4bbc1e357d615e47202c0d0de3af55b6b0ef2033ae06d37fc205cae7770ca975`、tag `ruler-v2-frozen`）一個位元組都沒動；本輪**不凍結、不打 tag、不 merge**。
>
> 撰寫日期 2026-10-09。證據標記：**【實測】**＝本次實際執行並看到輸出；**【讀文件】**＝讀既有報告；**【推論】**＝沒有直接證據的判斷；**找不到**＝找過沒有。

## 0. 摘要

| 項 | 主題 | 類型 | 本輪處理 | 改變圈速／評分？ |
|---|---|---|---|---|
| 1 | `SNAPSHOT_IGNORE` 非空，`--official` 一律拒絕 | 平台 | **已實作＋測試**（V2-N1，MU93–94） | 否 |
| 2 | 4 個 `TOL-S-*` 牆鐘容差需專用安靜主機重測 | 行動項 | **只提案**（要作者排時段） | 可能收緊容差數值（不改圈速） |
| 3 | 評分鎖檔跨帳號互卡、被刪除 | 平台 | **已實作＋測試**（V2-N2，MU95–98） | 否 |
| 4 | `ruler_v2/README.md` 缺檔 | 文件 | **已實作＋測試**（V2-N3，MU99） | 否 |
| 5 | F1：稽核通道可被 `dup2` 靜音 | 平台 | **已實作＋測試**（V2-N4，MU100–103） | 否 |
| 6 | F2：評分期可讀 v1 封存、先前輸出、其他測試賽道 | 平台 | **已實作＋測試**（V2-N5，MU104–110） | 否 |
| 7 | F3：stderr 日誌是跨 run 狀態通道 | 平台 | 與 6 同一機制（V2-N5，MU106） | 否 |
| 8 | F4：`PYTEST_PLUGINS` 可讓壞掉的尺通過測試 | 平台 | **已實作＋測試**（V2-N6，MU111–112） | 否 |
| 9 | F5：`evallog.verify` 接受鏈尾無錨點的偽造 waiver | 平台 | **已實作＋測試**（V2-N7，MU113–114） | 否 |
| 10 | 斷油轉速 8000 rpm 只有次級來源 | **物理（參數）** | **只提案** | 若改值：會（換檔邏輯、斷油、`i_f` 校準都依賴） |
| 11 | F4 簽章掃描盲點、條文「σ > 0.05 m」過時 | 平台 | **部分實作**（zlib 容器＋改字；V2-N8，MU115）；其餘盲點只提案 | 否 |
| 12 | 紅方第 4 輪（FIFO、鎖、排程持久化、競態）被中斷 | 驗證 | **只提案**（防守方自補測試；**不重派紅方**） | 否 |
| 13 | 車輛參數可能偏保守（μ、ClA、質量） | **物理（參數）** | **只提案**（證據不足） | 會 |
| 14 | TUMFTM 賽道寬度可能偏窄 | **物理（賽道資料）** | **只提案**（證據不足） | 會 |
| 15 | 訓練子行程失敗時稽核摘要仍可寫 `clean`；`--methods-dir` 相對路徑重複拼接（ENOENT） | 平台 | **已實作＋測試**（V2-N9，MU118–119） | 否 |
| 16 | GPU 裝置節點加進訓練期 Landlock 允許清單（作者 2026-10-09 決定） | 平台（稽核邊界） | **已實作＋測試**（V2-N10，MU116、117、120）；條文草稿待核可 | 否（不用 GPU 的評分與圈速不變） |

**物理變更 vs 平台變更：** 已實作的 1、3、4、5、6、7、8、9、11 全是平台層（評分流程、稽核、測試、文件）；沒有改 `vehicle.py`、`sim.py`、`track.py`、`params.py`、`params_v2/gt3.yaml`、`data_v2/**`、任何容差。**證明：** 參考控制器在 25 條賽道的標準評分文件（含 `lap2`、`valid`、`steps`、1 m 重取樣各通道）與 v2 凍結尺上的結果逐位元相同（見 §8，`scripts/verify_lap2_equiv_v2_1.py`）。10、13、14 若採行，會改變所有圈速，必須走完整的 P0／G-CAL／P1b／G1 流程並重跑所有成績；因此建議**不併入 v2.1**（見 §2、§10）。

### 0.1 紅方審查後的修訂（2026-10-10；修訂當時本機不可跑運算，所以先只改程式與文件；**之後已在本機時段全部實跑並通過，結果見 §8b**）

紅方結論：不建議現在凍結。逐項處理如下（狀態：已修／條文化／列為殘留）。

| # | 紅方意見 | 處理 | 狀態 |
|---|---|---|---|
| 1 | 測試被弱化（V2-R8 加 `or denied`；V2-G5 `== 92` 改 `>= 92`） | V2-R8 測試與獵人 canary 回復成 v2 原文，改在 `detect-only` 下跑（沿用 V2-S7／V2-T5 的既有機制）；Landlock 下的『被拒』由 V2-N5 以真實啟動器逐檔斷言 `EACCES`。V2-G5 改成**精確相等** `== 135`（比下限更嚴）。V2-R10 竄改格原案不動，另加三個『背書錨點』格。已寫成 §T.0.6 異議條文（SDD §T.20 末，待核可） | 已修＋條文化 |
| 1+ | 全面檢查其他被放寬的斷言 | 逐項見下方『既有測試更動清單』 | 已列出 |
| 2 | 條文同步 | SDD 草稿：§T.20（數字改為 103 個 ID／530 格／135 個變異）、§4.3.4 新增第 14–18 點、§7.3 (i)(5) 更新並新增 (m)–(q)、V2-S4(10) 註記；`mutation_v2_1.md` 已含 MU116–120，MU121–135 待跑；`AUDIT_COVERAGE`、`ISOLATION_TEXT`、`ruler_v2/README.md`、`VERIFIER.md` 同步 | 已修 |
| 3 | 讀取禁令要補 `studies/`、worktrees、他人方法目錄、`paddock-sbx-*`、`--workers>1` 互讀 | `scoring_forbidden_reads` 改回傳 `paths／globs／keep`：`studies`、`methods_v2`、`methods`、`.claude/worktrees` 下**除了含自己 policy 檔的那一個以外**全禁（B 讀自己的 `studies/B_study/plans*` 例外允許，別人的禁止）；`paddock-{logs,sbx,train,numba}-*` 在遍歷時逐路徑比對（無競態），自己的 cwd／TMPDIR 例外；同伴的 sandbox 因此不可互讀 | 已修（V2-N5 兩格新增；MU121–125） |
| 4 | F1：fork 子行程、每個 pid 要求結束、`_seq` 可被讀寫 | at-fork 換鎖＋`proc_start` 報到（早於方法程式碼）；未報到的 pid 違規；主行程 `audit_end`。**子行程的 `audit_end` 不強制**（`os._exit` 的 multiprocessing 工作行程會被誤標），改列 `audit_children_without_end`；`_seq` 可被同行程讀寫：**如實列為殘留**（SDD §4.3.4 第 15 點 (i)、§7.3 (m)、`AUDIT_COVERAGE`） | 已修＋殘留 |
| 5 | F5：錨點檔同 uid 可改寫；舊版程式在鎖外寫錨點留下的永久 ChainError | 錨點檔與 git 已提交版本比對（前綴），排行榜評分前執行；人工恢復工具 `evallog reanchor <N> "<原因>"`（只追加、N 必須等於未錨定行數）。同 uid 連 git 歷史一起重寫、`reanchor` 替偽造尾端背書：**殘留**（§7.3 (n)） | 已修＋殘留 |
| 6 | GPU 清單縮小、VRAM 殘留、測預設 `None`、`gpu_devices` 欄位 | 只允許 `nvidia<N>`、`nvidiactl`、`nvidia-uvm`；風險寫入 §4.3.4 第 16 點、§7.3 (o)；V2-N10 增 `apply_default_asks_for_devices`（把 `landlock.gpu_device_files` 換成假清單後走 `gpu_devices=None`）與 `summary_records_gpu_devices`；摘要與 landlock 記錄新增 `gpu_devices` | 已修（MU131–133） |
| 7 | `restrict_read_deny` 遇到只有 x 的目錄會丟例外，官方評分全部起不來 | 列舉失敗的目錄不再中止：只走向路上的子項，其餘子項保持不可讀（fail-closed），記於 `unlistable`；V2-N5 `unlistable_ancestor_does_not_abort` | 已修（MU126） |
| 8 | N5、N6 的範圍 | N5 改用含 worktrees／studies／他人方法目錄／同伴 sandbox 的迷你 repo；N6 增 `-c other.ini`、`-o` 兩格；entry-point 外掛與 `sitecustomize`：**列為殘留**，外掛名單印在 pytest 標頭（§7.3 (p)、`VERIFIER.md` 第 10 項） | 已修＋殘留 |
| 9 | 本機時段待跑清單 | 見 §0.2 | 已列 |

**既有測試更動清單（全面檢查；皆已回復原案或加強）：** (a) `test_g_meta` V2-G5：`== 92` → `== 135`（精確）；(b) `test_r_proto` V2-R8 與 `evil_seed_hunter.py`：**回復成 v2 原文**；`conftest.py` 的 `DETECT_ONLY_PREFIXES` 加入該測試（斷言不變，改在 `detect-only` 下跑）；(c) `test_r_board` V2-R10：原案不動＋新增 3 格；(d) `test_r_canary`／`test_s_runtime`：清單引用改為官方清單（空）＋開發清單，『canary 路徑不得符合』對兩份都檢查，`snapshot_ignore_used` 期望值為兩者相加；(e) `sdd_tables`：變異編號正規式容許三位數；(f) `conftest.py`：新增拒絕外掛／設定檔的 `pytest_configure` 與標頭，不略過任何測試。**沒有任何容差被改。**

**新的『待作者核可』異議清單（§T.0.6）：** ① V2-G5 精確數量 135；② V2-R8 改在 `detect-only` 下執行（斷言不變）；③ V2-R10 增加 3 個背書錨點格；④ V2-R2／V2-S4 的清單引用改為兩份清單；⑤ `sdd_tables` 三位數變異編號；⑥ 新 ID V2-N1–N10 與 MU93–MU135；⑦ 條文：§4.3.4 第 14–18 點、§7.3 (i)(5) 更新與 (m)–(q) 新增、V2-S4(10) 註記；⑧ 訓練失敗標 `flagged:training_failed` 會使既有『退出碼 ≠ 0 但稽核乾淨』的方法在榜上改為 flagged；⑨ GPU 節點縮小清單與其風險揭露。

### 0.3 牆鐘容差收緊（作者 2026-10-10 核可）

D6 重測後作者決定照紅方建議收緊：`TOL-S-ABS` 1.5 → 0.5 s、`TOL-S-RATIO` 7.0 → 4.0、`TOL-S-CL` 30 → 10 s、`TOL-S-COLD` 120 → 20 s（皆比公式新值 0.4／3.0／5／10 寬一些，但比暫定值緊；實測 0.2205 s、1.83、1.93 s、1.55 s 均有 ≥ 2× 餘裕）。已更新 §T.9.1 四列、`tolerances.py`、§7.3 (l) 與 `leaderboard.WALLCLOCK_TEXT`（一字同步），記於 SDD §T.20。注意：重測時桌面程式仍在跑，故『未於專用主機量測』的註記保留。

**`collect_manifest.json` 登錄：** V2-N1…N10 = 3、5、1、9、5、7、6、3、2、6 = 47 格，總和 483 + 47 = 530，共 103 個 ID。

**凍結紀錄須明寫：** V2-R8 改在 `detect-only` 下執行（`conftest.DETECT_ONLY_PREFIXES`，斷言與 v2 原文一字不差），評分期 Landlock 對舊結果檔的拒絕改由 V2-N5 以真實啟動器驗證。

### 0.2 本機時段待跑清單（**已於 2026-10-10 本機時段跑完，結果見 §8b**；以下是當時的清單）

1. `python -I -B ruler_v2/entry.py integrity --candidate` 重算候選雜湊；`scripts/check_collect_v2.py` 應為 `COLLECT OK ids=103 total=530`；四項 lint；`mutation21` lint（先重跑變異報告）。
2. **在 `paddock` 帳號**（安靜環境，序列）跑完整 pytest（530 格）；共用主機偶發失敗的格個別重跑並記錄。重點先看：V2-N4（9 格，含 fork 子行程）、V2-N5（5 格，含 `unlistable`）、V2-N6（7 格）、V2-N7（6 格，含 `git init`）、V2-N10（6 格）、V2-R8（`detect-only`）、V2-R10（新增 3 格）、V2-G5／V2-G1（135／530）。這些測試**本輪從未執行**，可能有測試本身的錯字或假設錯誤。
3. **全部變異體**（`scripts/run_mutants_v2_1.py mutants`，MU01–MU135 與 14 個變體，再 `confirm`；序列重跑 R10／R13 這類受『殘留方法行程』影響的 ID）。新變異 MU121–MU135 的 patch 只用 `git apply --check` 驗過可套用，尚未判定是否被殺。
4. 25 條賽道 lap2 逐位比對（`scripts/verify_lap2_equiv_v2_1.py`）；**另加**：一次 `K>0` 擾動比對（`--disturb 2` 的標準文件與 v2 的 `*.standard.json` 以及 `disturbance.runs` 的 lap2 比對；種子不同，比對的是『同種子檔重跑』`--seeds-file` 的結果）、一次 `--generalist` 比對（`--generalist` 標準文件與 v2 同賽道逐位）。這兩項需要新增或擴充 `verify_lap2_equiv_v2_1.py` 的選項（本輪未寫）。
5. D6：安靜主機的牆鐘容差重測（V2-S5、V2-R12(e)、V2-R5），並量讀取禁令的啟動成本。
6. 一次官方評分（`--official`）確認 `cross_run_state` 在安靜主機為 false。

## 1. 版本策略

### 選項

| 選項 | 內容 | 優點 | 缺點 |
|---|---|---|---|
| **A（建議）：原地修改 `ruler_v2/`、`params_v2/`、`data_v2/`、`harness_v2/`，以 git tag 保留 v2** | 在 branch `ruler-v2.1` 審完後 fast-forward 到 main，重新凍結（新的 `RULER_V2.sha256`），打 tag `ruler-v2.1-frozen`；v2 以 tag `ruler-v2-frozen`（h_f `4bbc1e35…`）永遠可還原 | 套件名、匯入路徑、方法目錄、腳本、測試中硬寫的 `ruler_v2`／`harness_v2` 全部不變；雜湊範圍不變；v2.1 與 v2 的物理位元相同，沒有理由複製 11 千個檔案；只有一把「現行」的尺 | 目錄名仍叫 `_v2`，需要靠 tag 與記錄分辨 v2／v2.1；任何讀取 HEAD 的 `RULER_V2.sha256` 的工具看到的是新雜湊；v2 的舊結果引用的雜湊只在 git 歷史裡 |
| B：新目錄 `ruler_v2_1/`、`harness_v2_1/`… | 兩把尺並存 | 可同時用兩把尺評分；舊成績的雜湊在 HEAD 仍可驗 | 要改所有匯入、`entry.py` 白名單、測試中的路徑與變異 patch 路徑（九十幾個 patch 都寫 `ruler_v2/…`）；`data_v2` 複製或共用的決定；兩份程式碼容易分岔。只有在「物理也變」時才值得（那時應是新世代，如 v3） |
| C：不發 v2.1，等物理變更一起發 | 把 1–9、11 與 10、13、14 合併成下一版 | 只重跑一次全套 | 研究層排名（通才榜）在第 5–7 項修好之前不該開（backlog 自己寫的）；官方評分被擋住的狀態（項 1）要拖更久；物理變更的證據不足（見 §2），會讓平台修補陪著等 |

**建議 A，理由：** (1) v2.1 不改物理，這點可被證明（§8），所以沒有「兩把尺要並存比較」的需求；(2) 所有 25 條賽道的參考控制器成績、B 的 R-B2／R-B3 在物理上原封有效（§9）；(3) 避免對 90 多個變異 patch 與全部測試路徑做機械性改名，這類改名本身就是風險；(4) 平台修補（官方評分、讀取禁令、稽核封閉）有急迫性，物理變更沒有證據。**要做的防護：** 凍結時 `report/freeze_record_v2.txt` 追加 `v2.1 h_f1=… (parent v2 h_f=4bbc1e35…)`；`results_v2/` 新結果的 `ruler_sha256` 欄位本來就綁雜湊，不會與 v2 混淆；DEMO、報告一律寫「ruler v2.1（h_f1 …）」；v2 的結果目錄不動。**併入 main 的時機：** 要等 main 上正在評分的執行者收尾、`/tmp/paddock-score.lock` 空閒之後（合併會改變他腳下的樹）。

### 凍結流程（提案，本輪不執行）

1. 作者核可 §T.20（可部分核可）。2. 在專用安靜主機做項 2 的重測（若要收緊 `TOL-S-*`，要在凍結前併入，因為數值在雜湊內）。3. `scripts/check_collect_v2.py`、`lint_reports_v2.py`、全套測試（sandbox 帳號、序列）、全部變異（MU01–MU115）全過。4. `freeze_ruler_v2.sh --human-g1-approved "<引文>"`；`RULER OK <h_f1>`。5. 打 tag `ruler-v2.1-frozen`。6. 凍結後以 h_f1 重跑測試與變異一次（§8.2）。

## 2. 既有成績在 v2.1 下要不要、怎麼重跑

| 成績 | 要重跑嗎？ | 怎麼做 | 理由 |
|---|---|---|---|
| 參考控制器 25 條標準評分（lap2 等） | **數值不必重跑**（已證明逐位相同）；**官方標記要重跑** | 在專用安靜主機以 `--official` 重跑：25 條標準評分＋4 條測試賽道 K=10 耐打＋4×280 off-model（P2 的 25 條評分牆鐘合計約 1,016 s≈17 分鐘【讀文件：`results_v2/p2/summary.txt` 的 wall_s 欄加總】（25 條 K=10 耐打，4 條測試賽道另含 280-run off-model））；結果存 `results_v2_1/` 或新的 run 目錄 | v2 的成績全是非官方（`official: false`，項 1）。物理相同，但「官方」與「綁 h_f1」只能由重跑取得；重跑結果的 lap2 應與 v2 逐位相同，這本身是額外的回歸檢查 |
| 通才榜 / 排行榜（`leaderboard_*`） | 要（凍結後第一次官方跑就是新的） | 凍結後的第一次 `harness_v2.leaderboard` | 榜綁尺雜湊 |
| B 的 R-B2、R-B3（E1/E2/E3）：專精研究，不排名 | **不需要**；建議做一次輕量煙霧檢查 | 在**非測試賽道**（`sakhir`、`silverstone` 有 plan）用 `studies/B_study/policy.py` 做 `--disturb 0` 標準評分，確認 lap2 與 v2 同賽道舊值逐位相同、`flags=[]`、沒有被讀取禁令擋到。**不要**在 4 條測試賽道重跑（`rb3_score.sh` 把每次測試賽道評分記入 `test_track_log.txt`，重跑算再用一次） | 物理逐位相同 → 圈速有效；B 的 policy 只讀 `studies/B_study/plans*/` 與 `params_v2/`（【讀文件：`studies/B_study/policy.py:23-117`】），不在新禁令（`.git`、`results_v2`、`report`、`data/`、v1、其他測試賽道、`paddock-logs-*`）內【推論，需煙霧檢查證實】 |
| `rb_gap_v2` 的 OCP 敏感度 | 不需要 | — | 在記憶體覆寫參數，與評分流程無關 |
| 變異報告（`mutation_v2.md`） | 要（v2.1 版另存 `*_v2_1`） | 見 §8 | 雜湊變了 |
| G-CAL | **只在受影響時**：見 §7 | — | B/C 數值容差沒受影響；牆鐘類在項 2 重測 |

**若作者後來核可 10、13、14 的任何一項（物理變更）：** 以上全部作廢，等同新世代：重做 P0（參數／賽道）、G-CAL、P1b、G1，所有成績與 B 的研究重跑。這是建議把它們放到獨立下一版的主要原因。

## 3. 逐項提案

> **2026-10-10 注意：** 本節各項是紅方審查前的描述；項 5、6/7、8、9、16 已依 §0.1 修訂（讀取禁令範圍、fork 報到、錨點與 git 比對／reanchor、pytest 設定檔拒絕、GPU 清單縮小），格數與變異以 §4 與 §0.1 為準。

> 格式：問題／修法（選項）／要改的檔案／測試與變異／是否改圈速（物理 vs 平台）／§T.0.6 條文草稿。

### 項 1：官方評分被 `SNAPSHOT_IGNORE` 擋住

- **問題：** `harness_v2/limits.SNAPSHOT_IGNORE` 有 12 個樣式（為共用開發主機的外來寫入者而設），V2-S4(12) 要求官方評分時它必須為空 → `--official` 退出碼 8。清單在雜湊範圍內，凍結後不能改，所以 v2 的所有評分都是非官方【讀文件：`report/p2_objections.md` §1】。
- **修法：**
  - **A（建議，已實作）：拆成兩個常數。** `SNAPSHOT_IGNORE = ()`（官方清單，必為空）與 `SNAPSHOT_IGNORE_DEV = (…原 12 個…)`（只供非官方評分）。`score.snapshot_ignore_for(official)`：官方 → `()`，非官方 → 兩者相加。官方評分的行為本來就「不使用任何忽略清單」（`score.py` 原本即如此），所以官方結果與 v2 一致；排行榜表尾印兩份清單原文。
  - B：把開發清單搬出雜湊範圍（環境變數或 `scripts/` 的檔案）。缺點：開發主機的非官方評分行為不再被雜湊固定，且 `test_r_canary` 等要求清單在雜湊內的條文要整批改。不建議。
  - C：維持現況、只在專用主機評分。缺點：專用主機上要嘛改雜湊（就回到本項），要嘛永遠不能 `--official`。
- **後果（要知道）：** 在這台共用主機上跑官方評分，會因外來寫入者而回報 `cross_run_state`（P1 紀錄：15 秒內家目錄差 313 個檔案）。官方評分本來就該在專用安靜主機（項 2）。
- **檔案：** `harness_v2/limits.py`、`ruler_v2/score.py`（`snapshot_ignore_for`）、`harness_v2/leaderboard.py`（`snapshot_notice`、`snapshot_ignore` 欄）；既有測試的 3＋3 處引用改指 `SNAPSHOT_IGNORE_DEV`（`test_r_canary.py`、`test_s_runtime.py`；這是改名，不是放寬）。
- **測試／變異：** 新 **V2-N1**（3 格：`limits_split`、`official_gate`、`ignore_for`）；**MU93**（官方清單又被填回）、**MU94**（官方評分用到開發清單）。
- **圈速：** 否（平台）。
- **§T.0.6 條文草稿（待作者核可）：**「V2-S4(8)(12)、§4.3.4 第 3 點、§7.3 (a) 中的 `limits.SNAPSHOT_IGNORE` 改為兩個常數：`SNAPSHOT_IGNORE`（官方評分清單，**必須為空**，非空 → `OfficialRefused`／退出碼 8）與 `SNAPSHOT_IGNORE_DEV`（開發主機上已知外來寫入者的 fnmatch 樣式，僅供非官方評分；官方評分不使用任何忽略清單）。排行榜表尾與 `report.md` 印出兩份清單原文與 `ignored_foreign` 計數。canary 路徑不得符合 `SNAPSHOT_IGNORE_DEV` 的任何樣式。」

### 項 2：牆鐘類容差在專用安靜主機重測 — **需要作者安排時段**

- **問題：** `TOL-S-RATIO`（7.0）、`TOL-S-ABS`（1.5 s）、`TOL-S-CL`（30 s）、`TOL-S-COLD`（120 s）、V2-R12(e) 與 V2-R5 的牆鐘上限是暫定值；P2 的計時在 load average 9–10 的主機上取得【讀文件：`p2_objections.md` §2】。
- **修法（程序，本輪不執行）：** 在專用主機或 `paddock` 帳號、**沒有其他執行者／瀏覽器／編譯在跑**的時段（建議連續 ≥ 90 分鐘；全套在安靜時約 36 分鐘【讀文件：`results_v2/final_freeze/pytest_post_freeze.out`，2187.88 s】，加 V2-S5 五次重複、V2-R12(e)、V2-R5 的牆鐘量測）：1. 記錄 `uptime`、`ps`、`/tmp` 筆數；2. `sudo -n -u <sandbox-user> env CUDA_VISIBLE_DEVICES= HOME=<SANDBOX_HOME> …` 依序跑全套（序列）；3. 依 §T.0.9 公式（`新值 = ceil(1.5·M)`，**只能更緊**）算新值；4. **若要收緊，必須在凍結前併入 v2.1 候選**（數值在雜湊內，凍結後再改 = 再發一版）；5. 結果寫 `report/gcal_v2_1.md`。
- **v2.1 新增成本要一併量：** 讀取禁令（項 6、7）在 Landlock 下每次啟動控制器要列舉 `/`、`/tmp` 等祖先目錄並加規則。【實測】本機（`/tmp` 有 44,398 項）每次啟動約 **0.6 s**（45,442 條規則）；安靜主機 `/tmp` 項目少，預期近乎 0（【推論】）。off-model 每條賽道 280 個 run，本機會多約 170 s；專用主機不受影響。這是建議在安靜主機量牆鐘的又一個理由。
- **選項：** (a) 作者排時段（建議）；(b) 另一台機器；(c) 繼續暫定、榜上標「未於專用主機量測」（官方狀態永遠不完整，不建議）。
- **圈速：** 否；可能只收緊容差數值。**條文草稿：** 無新條文；僅 §T.9.1 四列改值（只能更緊）與 §7.3 (l) 的註記移除。

### 項 3：評分鎖檔跨帳號互卡、被刪除

- **問題：** `/tmp/paddock-score.lock` 由誰先建立歸誰（目前 `<user>:<user> 664`）。【實測】核心 `fs.protected_regular = 2`：在 sticky 的 `/tmp`，以 `O_CREAT` 開啟**他人擁有**的既有常規檔會 `EACCES`，即使 mode 允許。原實作一律 `O_CREAT`，所以 sandbox 帳號打不開 <user> 的鎖（verifier 報告也記錄了 `PermissionError`）。另外，多個執行者收尾時刪除鎖檔：等待者仍拿著舊 inode 的鎖，新來者建立新檔，兩個評分同時進行。
- **修法：**
  - **A（建議，已實作）：** (1) 先不帶 `O_CREAT` 開啟；(2) 不存在才 `O_CREAT|O_EXCL` 建立並 `fchmod 0666`（不受 umask 限縮）；(3) 唯讀可開但讀寫不行時，用唯讀描述符（flock 不需寫入權）；(4) 取得 flock 後比對描述符與路徑的 inode，不一致（被刪除或替換）就關掉重新排隊。
  - B：鎖移到共用 group 的 setgid 目錄（如 `/var/lib/paddock/`）。需要 root 設定（作者做），較徹底；留作選項。
  - **殘留（無法由程式防）：** 鎖的**持有者**腳下的檔案被刪除，新來者會鎖新檔而同時評分。靠規則：任何執行者不得刪除 `/tmp/paddock-score.lock`（已寫入 `ruler_v2/README.md` 與本文件）。
- **檔案：** `ruler_v2/score.py`（`_open_score_lock`、`_lock_is_current`、`_score_lock`）。
- **測試／變異：** 新 **V2-N2**（5 格：`mode_0666_under_umask`、`existing_file_opened_without_create`、`read_only_fallback`、`stale_inode_requeue`〔真的用 3 個行程重現「等待者拿著被刪除的舊檔」〕、`mutual_exclusion`〔3 行程×6 次讀改寫，無遺失更新〕）；**MU95–MU98**。
- **圈速：** 否（平台）。
- **條文草稿：**「§7.3 (h)／V2-S4(12) 鎖檔段：全域評分鎖 `/tmp/paddock-score.lock` 以不帶 `O_CREAT` 的方式開啟；不存在時 `O_CREAT|O_EXCL` 建立並設為 0666；無法讀寫開啟時以唯讀描述符加鎖；取得 flock 後須確認描述符仍是路徑上的檔案，否則重新排隊。鎖檔被刪除時，持有者無法被保護（殘留風險）。」

### 項 4：`ruler_v2/README.md` 缺檔

- **問題：** SDD §9 第 13 項要求 `ruler_v2/README.md`（實作決定、對 SDD 的偏離、殘留風險；格式同 v1 `ruler/README.md`），位於凍結範圍，凍結時沒有。
- **修法：** 新增 `ruler_v2/README.md`（已實作；英文，格式同 v1：啟動隔離、完整性、權威與指紋、實作決定與偏離、殘留風險；明確標記為 v2.1 草稿，並列出 v2.1 的行為更動）。
- **測試／變異：** 新 **V2-N3**（1 格：存在、非符號連結、必備章節標題與關鍵字、≥ 60 行）；**MU99**（README 被刪）。V2-G2 自動涵蓋「在雜湊清單內」。
- **圈速：** 否。**條文草稿：** 無（§9 (13) 的實體化）。

### 項 5：F1 — 稽核通道可被 `dup2` 靜音

- **問題：** 方法的 `train.py` 開頭把稽核 socket 的 fd `dup2` 成 `/dev/null`，之後載入 3 條**未宣告**驗證賽道：結果 `status=clean val_used=0 track_loads={}`；對照組是 `flagged:undeclared_track val_used=3`【讀文件：`verifier_v2.md` F1，【實測】本次以 canary `f1_silence` 重現】。成因：父行程沒有結束標記或序號可偵測截斷。
- **修法：**
  - **A（建議，已實作）：** 每筆記錄帶**每行程連續**的 `seq`（在送出的同一把鎖內分配，寫失敗或寫去 `/dev/null` 也會用掉號碼；fork 出的子行程從 0 重新開始）。訓練行程以 `atexit` 送最後一筆 `audit_end{n}`（`n`＝自己送出的筆數＝該筆的 `seq`）。父行程記 `audit_protocol_violation` 的情形：`seq` 缺口、主行程缺 `audit_end`、`audit_end.seq ≠ n`；沒有 `seq` 的偽造記錄不計入也不能充當結束。摘要多兩欄 `audit_end`、`audit_seq_gaps`。
  - B：父行程每隔數秒送心跳，子行程回應。複雜、不能防「靜音後恢復」。不採。
  - **殘留：** (i) 同 uid 的方法若在行程內改寫 `audit` 模組（自己維護一致的 `seq`、偽造 `audit_end`）仍能偽造（既有殘留「偽造稽核紀錄」、「守衛被 monkeypatch」）；(ii) fork 出的子行程若在自己的第一筆記錄前就被靜音，父行程看不到它的存在；(iii) 以 `os._exit`／被 SIGKILL 結束的訓練會被標記（保守：fail-closed）。
- **檔案：** `harness_v2/audit.py`（`Channel.emit/end`、schema 加 `seq`、`audit_end`）、`harness_v2/train_audited.py`（`child_main` 註冊 `atexit`；父行程 `handle` 檢查序號、收尾檢查結束記錄）、`harness_v2/VERIFIER.md`（檢查表加 10–12）。
- **測試／變異：** 新 **V2-N4**（6 格：`clean_stream`、`dup2_silence`〔原 F1 重現〕、`silence_then_restore`、`hard_exit`、`forged_end_without_seq`、`forged_end_wrong_n`）；canary `f1_silence`／`f1_restore`／`f1_hard_exit`／`f1_forge_end`／`f1_forge_end_n`；**MU100–MU103**。
- **圈速：** 否（平台）。**條文草稿：**「§4.3.4 第 11 點（稽核記錄協定）補：(e) 每筆記錄含該行程連續的 `seq`；(f) 訓練行程的最後一筆為 `audit_end`，`n` 等於其送出筆數且 `seq == n`；父行程遇到 `seq` 缺口、缺少 `audit_end` 或 `seq ≠ n` 記 `audit_protocol_violation`（狀態 `flagged`）。§T.7.1 殘留風險 (3)『偽造稽核紀錄』補註：序號與結束記錄使『靜音』可被偵測，同 uid 行程內改寫 `audit` 模組仍能偽造。」

### 項 6、7：F2、F3 — 評分期讀取不受限（v1 封存、先前輸出、其他測試賽道；stderr 日誌）

- **問題：** 評分期 Landlock 只限制**寫入**。控制器可讀 v1 封存、`results_v2/**`、其他測試賽道的 `raw.csv`／`processed.npz`、`.git`（含所有提交裡的測試賽道），也可讀評分器自己的 `/tmp/paddock-logs-*/*.stderr.log`（標準 run 的 stderr 傳給失擾動 run，第二次評分又從 `results/logs/` 讀到上一次的狀態，`flags=[]`）【讀文件：`verifier_v2.md` F2、F3】。sandbox 帳號讀不到 `<HOME>` 只是帳號權限巧合。
- **修法：**
  - **A（建議，已實作）：** 再疊一層 Landlock，**禁止開啟讀取**：`<root>/.git`、`<root>/results_v2`、`<root>/report`、`<root>/data`（行內 v1 資料）、v1 封存資料夾（`limits.V1_ARCHIVE`）、**除了正在評分的賽道以外的其他測試賽道**資料（`data_v2/tracks/<t>`，由命令列 `--track` 決定；沒有 `--track` 就四條全禁；**不寫死賽道**）、評分器的 `paddock-logs-*`（`/tmp` 與控制器 cwd 的父目錄下）。**目錄仍可列出**（名稱可見、內容不可讀），理由：祖先目錄若不可列出，Python 的匯入系統無法列出 repo 根而 `import ruler_v2` 失敗（訓練期因此要預先匯入）；允許 `READ_DIR`、禁止 `READ_FILE` 可保持匯入運作。啟動器套用失敗 → 退出 98，控制器不啟動（沿用 fail-closed）。
  - B：把評分器私有日誌搬進 `results_v2/`（已在禁令內，免去列舉 `/tmp`）。可降低每次啟動 0.6 s（在 `/tmp` 巨大的主機上）；但要動 `score.py` 多處與 `SNAPSHOT_IGNORE_DEV` 的樣式，留作選項。
  - C：stderr 日誌改成「開啟後立即 unlink 的匿名檔」。可根除 F3，但 `audit_paths`、`cross_run_state` 等多處依賴路徑，改動大。
  - **殘留：** `detect-only`（Landlock 或 seccomp 不可用）時沒有禁令（標籤已是 `detect-only`）；訓練賽道與驗證賽道的資料仍可讀（刻意，不屬於測試集）；禁令用列舉達成，禁令生效後才新建在祖先目錄下的檔案讀不到（評分器在啟動器之前就建好控制器的 cwd／TMPDIR，所以無礙）；成本見項 2。
- **檔案：** `harness_v2/landlock.py`（`restrict_read_deny`）、`ruler_v2/sandbox_launch.py`（`scoring_forbidden_reads`、`_apply_landlock(cmd)`）。
- **測試／變異：** 新 **V2-N5**（3 格：`forbidden_list`〔禁止清單的內容與「正在評分的賽道除外」〕、`read_ban_enforced`〔以真的啟動器＋Landlock 在迷你 repo 中逐一讀 7 個該擋的路徑得 `EACCES`、6 個該通的路徑得 `ok`、目錄可列出〕、`current_track_from_command`〔改 `--track monza`，結果翻轉，證明沒寫死〕）；canary `controllers/read_probe.py`；**MU104–MU110**（不套用、漏掉 `results_v2`／`paddock-logs-*`／其他測試賽道／`.git`／v1、連正在評分的賽道也禁）。
- **圈速：** 否（平台）；25 條 lap2 逐位相同（§8）。
- **條文草稿：**「§4.3.4 第 2 點補：`isolation = landlock` 下，評分期控制器另受讀取限制：不得開啟讀取 repo 的 `.git`、`results_v2`、`report`、`data`，v1 封存資料夾，除命令列 `--track` 指定者外的測試賽道資料，以及評分器的 `paddock-logs-*`；目錄列舉不受限。§7.3／§T.7.1：刪去『評分期讀取不受限』的殘留項（`detect-only` 除外）。V2-S4(10) 補：讀取禁令的 canary 逐項 `EACCES`，且正在評分的賽道與訓練／驗證賽道、`params_v2`、方法目錄仍可讀。」

### 項 8：F4 — `PYTEST_PLUGINS` 讓壞掉的尺通過測試

- **問題：** 環境變數 `PYTEST_PLUGINS`（在雜湊範圍外）載入的外掛可吞掉 `AssertionError`；改壞 `vehicle.py` 的測試從 `1 failed` 變 `9 passed`；V2-G6 只數「通過的 assert」擋不住【讀文件：`verifier_v2.md` F4】。
- **修法：** **A（建議，已實作）：** `conftest.py` 的 `pytest_configure`：`PYTEST_PLUGINS`／`PYTEST_ADDOPTS` 非空，或命令列 `-p <外掛>`（不以 `no:` 開頭）→ `pytest.exit(returncode=4)`。pytest.ini 自己的 `-p no:…` 不受影響。B：偵測已載入外掛名單（本機系統 site 有許多 ROS／colcon 外掛會自動載入，白名單不可行）。**殘留：** 驗證者仍要看 pytest 標頭的外掛列（已寫入 `VERIFIER.md` 第 10 項）；外掛若比 conftest 更早取代 `pytest.exit` 也能繞過（同 uid 行程內，已知）。
- **檔案：** `ruler_v2/tests/conftest.py`；**測試／變異：** 新 **V2-N6**（5 格：對照組的壞測試確實失敗、`PYTEST_PLUGINS`、`PYTEST_ADDOPTS`、`-p evilplug`、`-p no:…` 放行）；**MU111–MU112**。**圈速：** 否。
- **條文草稿：**「V2-G6 補：pytest 工作階段在環境變數 `PYTEST_PLUGINS`、`PYTEST_ADDOPTS` 非空，或命令列以 `-p` 要求非 `no:` 外掛時拒絕啟動（退出碼 4）；驗證者重跑測試須清除 `PYTEST_*` 環境並檢查標頭。」

### 項 9：F5 — `evallog.verify` 接受鏈尾沒有錨點的行

- **問題：** 手動附加一行合法鏈雜湊的 `kind=waiver`（不更新錨點），`verify` 通過，下一次超限評測被豁免【讀文件：`verifier_v2.md` F5】。
- **修法：** **A（建議，已實作）：** `verify` 另要求「鏈長 ＝ 最後錨點的 seq」（無錨點檔而鏈非空也算 `unanchored tail`）；同時修一個競態：`_append` 原本在釋放 log 鎖**之後**才寫錨點列，嚴格檢查下另一個並行的 `verify` 會把「寫到一半」誤判為偽造 → 錨點列改在鎖內寫（並 `fsync`），`verify` 取共享鎖讀。**殘留：** 同 uid 能整串改寫 log＋錨點檔（既有揭露，由驗證者以 git 歷史比對）。
- **檔案：** `harness_v2/evallog.py`；**測試／變異：** 新 **V2-N7**（4 格：`forged_tail_line`、`chain_without_anchor_file`、`honest_append_verifies`、`anchor_written_inside_lock`〔確定性：在 `open(anchor)` 處暫停，另一個描述符取 `LOCK_SH|LOCK_NB` 必須 `BlockingIOError`〕）；**MU113–MU114**；既有 MU61 的 patch 因上下文位移重寫（語意不變）。**圈速：** 否。
- **條文草稿：**「V2-R10 (h)：`verify` 通過的條件為 (a) 鏈連續、(b) 每個錨點列與鏈在該 seq 的雜湊相等、(c) 鏈長等於最後錨點列的 seq（無尾端未錨定的行）。`_append` 在持有 log 鎖期間寫入錨點列。」

### 項 10：斷油轉速 8000 rpm — **物理（參數），需要作者決定**

- **問題：** `params_v2/SOURCES.md` 的 `omega_max`＝8000 rpm 來自 Wikipedia 引擎表（次級來源），比賽時受 BoP 限制的實際值**找不到**。作者 2026-10-08 提問。
- **證據：** 【讀文件：`rb_gap_v2.md` §0.5、§3、§6.7】在 CdA 與 `i_f` 聯合校準於 280–290 km/h 極速、且 B 的極速 267 km/h 碰不到斷油的條件下，8000→8500 rpm 對四條賽道圈速的影響 ≤ 0.003 s。但 `i_f`＝3.17 本身是由斷油目標反推的 ESTIMATE（`SOURCES.md` i_f 列），`ω_max` 還進入換檔上限（`THR-UPFRAC = 0.97`）、斷油判定、V2-G4 前提；若真值不同，CdA／`i_f` 的校準也要重做。所以**這是動力鏈的參數，不是孤立常數**。
- **選項：** (a)（建議）v2.1 不動數值；若同意，把『受 BoP 限制的實際值未知、敏感度 ≤ 0.003 s／四條賽道』加註在 `SOURCES.md`（非物理，但在雜湊範圍內，會併入 v2.1 候選）；之後有一手來源（FIA／SRO 的 BoP 技術表、廠商技術規格）再單獨處理。(b) 改 8500：無新來源，等於調參。(c) 改成找到的官方 BoP 值：需要先找到來源，並重做 `i_f`／CdA 校準（物理變更 → 新世代）。
- **圈速：** 數值若改，會（換檔點、頂檔斷油）；僅加註則否。**條文草稿：** 僅在選 (a) 加註時：無 Part T 條文，`params_v2/SOURCES.md` omega_max 列補一句。

### 項 11：F4 簽章掃描的盲點與過時條文

- **問題：** 【讀文件：`verifier_v2.md` (b)(4)(5)】已揭露但仍存在的盲點：窗長 < 0.45 圈的部分副本、各向異性縮放、速度剖面、FFT、int8 增量、zlib 嵌入；條文『σ > 0.05 m』已過時（驗證者【實測】σ = 0.3 m、0.8 m 的旋轉＋換起點副本仍被抓，NCC 0.968／0.809）。
- **修法：**
  - **已實作（零誤報風險）：** (1) 容器層加**裸 zlib 串流**（`78 01/5E/9C/DA` 標頭）解壓後走同一條擷取路徑，涵蓋『zlib 嵌入』（含 base64／十六進位包裝的 zlib）；候選與比對層完全不動，所以 `THR-SIG`、誤報掃描（V2-R2 `[F4-fp-control]`）不受影響。(2) 條文改字：T.7.1 殘留風險第 4 項、§7.3 列表、`leaderboard.AUDIT_COVERAGE`、`audit.py`／`sigscan.py` 註解、`VERIFIER.md`：『變形過度（σ > 0.05 m）或部分的資料副本』→『窗長短於 0.45 圈的部分副本，或非相似變換（例如各向異性縮放）的資料副本』。
  - **只提案（會改偵測行為，必須重跑 F4 的誤報對照與 G-CAL 的 F4 區塊）：** (a) 非相似變換：在比對層加 `(sx, sy)` 各向異性縮放格（候選數乘以約 19，受 `THR-SIG-MAXEVAL` 時間上限；誤報餘裕目前只有 0.011，r8 記錄）；(b) 窗長 < 0.45 圈：降低 `THR-SIG-WIN-FRAC`（誤報上升）；(c) 速度剖面、FFT 係數、int8 增量位元組：新增解碼器（每種都是新的『表示』格，要新增 V2-R2 F4 格與誤報對照）。**建議不做**：這些是『殘留風險已揭露』的取捨，而且每增加一種偵測就增加對『資料公開的 TUMFTM 賽道』誤報的風險；通才榜的防線主要是 Landlock 讀取禁令（項 6）與驗證者。若要做，應獨立一版並重跑 G-CAL。
- **檔案：** `harness_v2/sigscan.py`、`harness_v2/leaderboard.py`、`harness_v2/audit.py`、`harness_v2/VERIFIER.md`、SDD 兩處。
- **測試／變異：** 新 **V2-N8**（3 格：`zlib_stream_of_npy`、`zlib_stream_in_base64_json`、`zlib_of_other_track_is_clean`〔非測試賽道的 zlib 副本不誤報〕，每格 4 條測試賽道）；**MU115**；V2-R2 對表尾字串的比對（引用 SDD 原文）隨改字一起改。
- **圈速：** 否。**條文草稿：**「§T.7.1 L3 容器列表加『裸 zlib 串流』；殘留風險第 4 項、§7.3 第 4 項改為『窗長短於 0.45 圈的部分副本，或非相似變換（例如各向異性縮放）的資料副本』。」

### 項 12：紅方第 4 輪中途中斷 — **改由防守方自補測試**

- **問題：** 第 4 輪紅方（FIFO／鎖／inotify 側通道、排程持久化、清樹與掃描之間的競態）中途中斷；這些方向**未驗證**，不能當成已排除【讀文件：`g1_summary_v2.md` §7.2 第 2 點】。
- **原則：** 本提案**不重派紅方、不撰寫針對這些方向的攻擊程式、不嘗試繞過該中斷**。改由防守方（尺的實作者）針對**自己系統的不變量**補回歸測試——測試檢查的是「防線應有的行為」，不是攻擊手法。
- **建議的防守方測試（提案，未實作；每項都是對自己系統的斷言）：**
  1. **跨 run 檔案系統狀態（FIFO）：** 同一個測試控制器在 run A 於自己的 cwd／`TMPDIR` 建立的任何檔案系統物件（含具名管線），run B 的 cwd 看不到（V2-S4(6) 已涵蓋一般檔案，補『具名管線』一格）；Landlock 下在 cwd 以外建立具名管線得 `EACCES`（`MAKE_FIFO` 在寫入禁令內）。
  2. **鎖：** 評分結束後，全域評分鎖必須可被下一個評分取得（逾時內）；測試控制器以唯讀方式持有鎖之後，評分器收尾（`kill_tree`）須使其釋放；`residue` 在鎖被孤兒持有時拒絕下一次評分並指出 pid。（把 §7.3 (h) 的『阻斷風險』變成有時限的回歸測試。）
  3. **排程持久化：** `isolation = landlock` 下，訓練期與評分期嘗試在 `~/.config/systemd/user/`、`~/.config/autostart/`、`/var/spool/cron` 對應位置建檔皆 `EACCES`（用**測試自己的**假 `HOME`，不碰真實家目錄）；`detect-only` 時檔案出現在假家目錄 → `cross_run_state` 被標記。
  4. **清樹與掃描之間的競態：** 對 `train_audited` 的順序做確定性測試（注入鉤子在 `kill_tree` 之後、`scan_artifacts` 之前寫入方法目錄，期望 `descendant_survived` 或方法雜湊不符 → `flagged:audit_error`）；這測的是已有的 `audit_error` 重新雜湊機制。
  5. **競態與並行：** 項 3、項 9 已補的競態測試（等待者重新排隊、錨點列在鎖內寫入）屬於同一類。
- **選項：** (a)（建議）上述防守方測試作為下一批 §T.0.6 提案，新增 ID `V2-N9`…，併入 v2.1 或 v2.2；(b) 不補測試，將四個方向寫成 §7.3 新增的『已揭露、未驗證』殘留風險 (m)；(c) 由作者自己或第三方人工審查這四個方向。
- **圈速：** 否。**條文草稿：** 僅選 (b) 時：『§7.3 (m)：FIFO／鎖／inotify 側通道、排程持久化、清樹與掃描之間的競態未經紅方驗證（第 4 輪中途中斷）。』

### 項 13：車輛參數可能偏保守 — **物理（參數），需要作者決定；建議不併入 v2.1**

- **問題：** B 比真人 GT3 排位圈慢 7–11%；不含假設性寬度時 Monza／Budapest 仍有約 4% 未解釋【讀文件：`rb_gap_v2.md` §0】。
- **證據逐項（【讀文件：`rb_gap_v2.md` §3、§3.3、§3.4`】）：**

| 參數 | 敏感度（Monza／Budapest） | 來源狀態 | 證據是否足以改 |
|---|---|---|---|
| μ₀＝1.5、k_mu＝−0.15 | μ +10%：−2.3／−3.4 s；k_mu −0.15→−0.10：−0.57／−0.84 s | **無來源**（找不到公開的 GT3 輪胎 μ） | **不足**：沒有錨點就改值＝用圈速擬合參數（【推論】違反尺不得被成績調整的原則） |
| ClA＝2.8 | +10%：−0.3／−0.4 s；+60% 也只 −1.8／−2.3 s | 與其來源範例相同（2.8）；三則『未驗證網頁摘要』暗示 200 km/h 時可能低估 20–85% | **不足**：摘要未重新開啟驗證；即使屬實，也只補 Monza 差距約 19% |
| 質量 m＝1303.3＋85＋40 | −3%：約 −0.6 s | SRO 公告**明寫**最低重量不含車手，85 kg 不重複；燃油 40 kg 是否已含在最低重量**找不到** | **不足**：若已含，高估約 0.5 s（Monza 約 −0.57 s） |
| 傳動效率 η＝0.90、BoP 0.93 | η 0.95：−1.0／−0.5 s | 無 GT3 文件支持（SOURCES 自述） | 不足 |
| LSD（F_pre 300 N、k_pwr 0.155） | 關閉：−0.9／−1.7 s | 無來源 | 不足 |

- **結論（建議）：** 所有可能的修正加總（含各項無來源者）仍留 4% 未解釋，且真人表本身有 ±1% 的賽道間不確定度（§8）。**沒有任何一項有足以改值的來源**。改任何一項，都是在 P0 之後重新擬合，並要重做 G-CAL、P1b、G1、所有成績。
- **選項：** (a)（建議）v2.1 不改任何車輛參數；先把『找來源』當成獨立任務：μ（輪胎廠或賽車模擬器的公開數據、物理上限）、ClA／CdA（廠商風洞或 SRO 空力數據）、質量（含不含燃油的定義）、η、LSD；有一手來源後，一次集中作為下一個物理世代（v2.2／v3）；(b) 只改『有來源支持』的單項（目前**零項**）；(c) 先在 `SOURCES.md` 補敏感度表而不改值（同項 10 (a)）。
- **圈速：** 會（所有）。**條文草稿：** 無（不改）；若選 (c)：`params_v2/SOURCES.md` 補敏感度欄。

### 項 14：TUMFTM 賽道寬度可能偏窄 — **物理（賽道資料），需要作者決定；建議不併入 v2.1**

- **問題：** 只有 Suzuka 有官方寬度佐證（官方『Width: 10–16 m』，TUMFTM 平均 9.8 m）；每側 +1.0 m 約 −2 s（Monza −2.156、Budapest −1.997）【讀文件：`rb_gap_v2.md` §2.2、§3、§4.1`】。凍結尺的 `margin < 0` 是出軌（`sim.py:105-110`），所以加寬項在現行規則下是假設性的。
- **選項：**
  - (a)（建議）不改。先蒐集 4 條測試賽道（Suzuka、Monza、Spa、Budapest）與 21 條非測試賽道的官方寬度，逐條與 TUMFTM 比對；有系統性偏差證據後再決定。
  - (b) 全部賽道統一加 δ（每側 0.5／1.0 m）：改 `data_v2/**`（25 條 `processed.npz` 等）→ 重做 P0 賽道前處理、`pinned_tracks.py` 釘值與 V2-M 系列、G-CAL、P1b、所有成績。且 δ 沒有逐條依據，等於全域擬合。
  - (c) 只改 Suzuka（有官方佐證）：賽道資料來源不一致（其餘仍 TUMFTM），且 Suzuka 是 `TEST_PUBLIC`（v1 方法調過）。不建議。
  - (d) 改規則：允許路肩／紅白路緣（`margin < 0` 不判出軌）：這是物理規則變更，要有 T.5 的新定義與測試；不建議在沒有寬度證據前做。
- **圈速：** 會（所有）。**條文草稿：** 無（不改）。

### 項 15：訓練失敗時稽核摘要仍是 `clean`；`--methods-dir` 相對路徑

- **問題：** 【讀文件：`report/rg_smoke_v2.md` §5、§10（main db2ad95）】`train_audited` 的 `--methods-dir`／`--results-dir` 用相對路徑時，方法目錄是子行程 cwd，路徑被重複拼接，Landlock 以 `ENOENT` 失敗，子行程死亡，但摘要仍寫 `clean`（只有 `exit_code=1` 看得出來）。一般的訓練崩潰（例外、被殺、逾時）也一樣：狀態只看稽核記錄，不看訓練是否成功。
- **修法（已實作）：** (1) 子行程退出碼 ≠ 0 → 加代碼 `training_failed`，狀態 `flagged:training_failed`（排在 PRIORITY 末位，其他違規代碼優先顯示；不改變既有違規的主要代碼）；摘要的 `exit_code` 原本就記錄。(2) 兩個路徑參數先 `resolve()` 成絕對路徑，相對路徑不再出錯。**評估結論：**路徑修正應做——它只是把使用者輸入正規化，不放寬任何限制，且避免『失敗卻看起來乾淨』。選項：只做 (1)（相對路徑仍會失敗，但失敗不再是 clean）；或只報錯拒絕相對路徑（`reject("relative_path")`）。建議採實作的兩者並用。
- **檔案：** `harness_v2/train_audited.py`。**測試／變異：** 新 **V2-N9**（2 格：`failed_training_is_not_clean`〔canary `f15_crash` 例外退出 → `flagged:training_failed`、退出碼 4；對照組成功訓練仍 `clean`〕、`relative_methods_dir`〔相對路徑 `methods_v2` 成功且 `clean`〕）；**MU118**、**MU119**。
- **圈速：** 否。**條文草稿：**「§T.7.1 狀態與主要代碼順序末尾加 `training_failed`：訓練子行程退出碼 ≠ 0 時，無論稽核記錄是否乾淨，狀態為 `flagged:training_failed`。`train_audited` 的 `--methods-dir`、`--results-dir` 於進入前轉為絕對路徑。」（影響：有 `exit_code≠0` 的既有方法在榜上會從 `clean` 變 `flagged`；不影響成功的訓練。）

### 項 16：GPU 裝置節點進訓練期 Landlock 允許清單（作者 2026-10-09 決定）

- **背景：** 訓練期 Landlock 只允許寫 `/dev/null`，`/dev/nvidia0`、`/dev/nvidiactl` 以 `O_RDWR` 開啟得 `EACCES`【讀文件：`rg_smoke_v2.md` §4】；GPU 訓練目前只能在稽核外跑，結果標 `unaudited`、不排名（過渡期，v2.1 之前）。
- **實作：** `landlock.gpu_device_files()`：`/dev` 直接下層、名稱符合 `nvidia[0-9]+`、`nvidiactl`、`nvidia-uvm` 的**字元裝置**（紅方審查後縮小：不含 `nvidia-uvm-tools`、`nvidia-modeset`）；`apply_training_landlock` 把它們加進 `restrict_training` 的 `write_files`（讀＋寫＋截斷，且只限這幾個檔，不是整個 `/dev`）。`nvidia-caps` 目錄、其他裝置、`/dev/shm`、家目錄、`results_v2`、測試賽道等限制**完全不變**。摘要的 landlock 資訊多一欄 `gpu_devices`。主機沒有這些裝置則清單為空，行為與 v2 相同。
- **條文草稿（待核可）：**「§4.3.4 第 6 點（訓練期寫入允許清單）補：除 `/dev/null` 外，另允許以讀寫開啟 `/dev` 直接下層的 NVIDIA 字元裝置節點（僅 `nvidia<N>`、`nvidiactl`、`nvidia-uvm`）；不得因此放寬任何其他讀寫限制；評分期（`sandbox_launch`）不含此例外。摘要記錄實際開放的節點（`gpu_devices`）。GPU 訓練仍須經 `gpujob` 序列化（專案規則，非尺的條文）。」
- **測試設計（只做 open 探針，不呼叫 CUDA，不使用 GPU）：** 新 **V2-N10**（4 格）：`device_list`（假 `/dev` 目錄裡的 `nvidia0`、`nvidiactl`、`nvidia-uvm`、`nvidia-uvm-tools`，另有 `other` 檔與 `nvidia-caps` 目錄 → 只回傳四個節點）；`real_dev_only_nvidia`（真實 `/dev`：回傳的每個路徑都是 `/dev/nvidia*` 字元裝置，本格不開啟它們）；`restrict_training_open_probe`（子行程套 `restrict_training` 後：三個節點 `O_RDWR` 成功；同目錄 `other` 的讀與寫、`nvidia-caps` 目錄、在該目錄新建檔、方法目錄外寫入皆 `EACCES`；工作目錄與 `/dev/null` 可寫）；`apply_training_wires_gpu`（走真正的 `apply_training_landlock` 路徑做同樣探針，證明接線）。探針用**假裝置檔**（一般檔案）代替真實節點，所以測試機器沒有 GPU 也跑得動，不碰 GPU。**MU116**（清單恆空）、**MU117**（樣式放寬成 `*`）、**MU120**（接線漏掉）。
- **新風險評估（結論列入 §9 風險）：**
  1. **GPU 記憶體跨 run 殘留 — 有新的狀態通道，列為低至中、已揭露、未封閉。** 訓練 A 寫進 GPU 記憶體的資料，驅動是否在配置時清零不是尺能保證的【推論；找不到本機驅動的明確保證】；後一個開啟 GPU 的訓練（不同方法或同一方法的下一次）理論上可讀到殘留內容，成為 run 之間的狀態（包含 A 的訓練期資料，但**不會是測試賽道資料**，因為測試賽道受 Landlock 讀取禁令保護）。緩解：(a) `gpujob` 序列化，一次只一個 GPU 工作；(b) 評分期（`sandbox_launch`）**不**開放這些節點，所以控制器評分時碰不到 GPU 殘留；(c) 方法之間可讓 GPU 程序完全退出（`kill_tree` 已清樹）；(d) 無法重置顯示用的 GPU（同時負責顯示），所以不能靠 GPU reset。
  2. **驅動 `ioctl` 攻擊面：** 開放 `nvidiactl`／`nvidia0` 等於讓不受信任的訓練程式碼對核心驅動發 `ioctl`；seccomp 不限制 `ioctl`，Landlock 對裝置 `ioctl` 的限制（ABI ≥ 5 `IOCTL_DEV`）此處未啟用。驅動漏洞可繞過 Landlock（提權到核心）。這是 GPU 訓練本質上的代價；緩解只能是『只在使用者自己的機器、自己的方法上開放』，不提供給不信任的第三方方法。
  3. **資訊側通道：** 驅動可查詢同機其他 GPU 程序（PID、記憶體）；GPU 時序可互相影響（訓練與桌面顯示共用同一張卡）。影響低（`/proc` 本來就可讀）。
  4. **CUDA 是否真的能在稽核內運作未驗證**【推論】：除了裝置節點，CUDA 還可能需要 `/dev/shm`（訓練期不可寫）、`/dev/nvidia-caps`、`/proc/driver/nvidia`、持久化模式等；本輪只證明『開啟這些節點的限制已解除』，**沒有**證明 CUDA 可初始化。實際 GPU 煙霧測試需作者安排（經 `gpujob`），另列。
  5. **稽核盲點：** GPU 計算內部的檔案讀寫都由原生驅動完成，L2 hook 看不到；但這與既有『原生程式碼的檔案讀取』殘留風險同類。
- **選項：** (a)（建議）如實作，含上述揭露；(b) 只在 `train_audited --gpu` 明確旗標時開放（預設關閉）：使不需要 GPU 的訓練維持最小權限，需要多一個旗標與多一格測試；(c) 維持現況（GPU 訓練在稽核外、`unaudited`）。作者已決定 v2.1 要開放，故實作 (a)，(b) 列為可選的收緊。
- **圈速：** 否（不用 GPU 的訓練／評分不受影響）。

## 4. 新增的測試與變異總表

| ID | 項 | 格 | 格名 |
|---|---|---|---|
| V2-N1 | 1 | 3 | `limits_split`、`official_gate`、`ignore_for` |
| V2-N2 | 3 | 5 | `mode_0666_under_umask`、`existing_file_opened_without_create`、`read_only_fallback`、`stale_inode_requeue`、`mutual_exclusion` |
| V2-N3 | 4 | 1 | `ruler_readme_present` |
| V2-N4 | 5 | 9 | `clean_stream`、`dup2_silence`、`silence_then_restore`、`hard_exit`、`forged_end_without_seq`、`forged_end_wrong_n`、`fork_child_registered`、`fork_child_silenced_is_visible`、`unregistered_pid` |
| V2-N5 | 6、7 | 5 | `forbidden_list`、`read_ban_enforced`、`current_track_from_command`、`own_study_dir_allowed_others_denied`、`unlistable_ancestor_does_not_abort` |
| V2-N6 | 8 | 7 | `control_fails_honestly`、`env_pytest_plugins`、`env_pytest_addopts`、`cli_p_plugin`、`disable_flags_allowed`、`other_config_file`、`override_ini` |
| V2-N7 | 9 | 6 | `forged_tail_line`、`chain_without_anchor_file`、`honest_append_verifies`、`anchor_written_inside_lock`、`anchor_rewrite_vs_git`、`reanchor_tool` |
| V2-N8 | 11 | 3 | `zlib_stream_of_npy`、`zlib_stream_in_base64_json`、`zlib_of_other_track_is_clean` |
| V2-N9 | 15 | 2 | `failed_training_is_not_clean`、`relative_methods_dir` |
| V2-N10 | 16 | 6 | `device_list`、`real_dev_only_nvidia`、`restrict_training_open_probe`、`apply_training_wires_gpu`、`apply_default_asks_for_devices`、`summary_records_gpu_devices` |

合計 10 個新 ID、47 個新格：ID 93 → **103**，格 483 → **530**（`collect_manifest.json`）。變異 MU93–MU135（43 個）；既有 MU61、MU71、MU81、MU85 的 patch 因上下文位移重寫（語意不變）。

**既有測試的修改（皆不放寬）：** (1) V2-R2、V2-S4 對 `limits.SNAPSHOT_IGNORE` 的 3＋3 處引用（含一處 `snapshot_ignore_used` 的期望值）改指 `SNAPSHOT_IGNORE_DEV`；(2) V2-G5 的 `len(sdd) == 92` 改 `>= 92`（MU01–MU92 不得移除或改號）；(3) `sdd_tables.parse_t81` 的變異編號正規式容許三位數；(4) 為 F5 改的 `verify` 對『鏈非空但沒有錨點檔』變嚴（所有既有測試以 `record_official` 建鏈，都有錨點，不受影響）。

## 5. 需要作者決定的清單

> 每項附建議（Recommended）與替代選項。

| # | 要決定的事 | 建議（Recommended） | 替代 |
|---|---|---|---|
| D1 | **版本策略** | **A：原地修改＋tag**（§1） | B 新目錄 `ruler_v2_1/`；C 與物理變更合併再發 |
| D2 | **核可 r12 提案條文（§T.20）** | 核可項 1、3、4、5、6/7、8、9、11、15、16（皆平台變更、圈速逐位相同） | 逐項核可；退回某項則還原該項 patch 並移除其 V2-N／MU |
| D3 | **項 13：車輛參數改不改、改多少** | **不改**；證據不足（μ 無來源、ClA 摘要未驗證、燃油是否已含找不到；全部修正加總仍留 ~4% 未解釋）。先做『找一手來源』任務，之後集中成獨立的物理世代 | (b) 只改有來源的單項（目前零項）；(c) 只在 SOURCES.md 補敏感度；(d)（不建議）依 OCP 敏感度調 μ／質量 |
| D4 | **項 14：賽道寬度改不改** | **不改**；只有 Suzuka 有官方佐證。先蒐集 25 條的官方寬度 | 全域加 δ；只改 Suzuka；改規則允許路肩 |
| D5 | **項 10：斷油轉速** | **不改數值**；在 SOURCES.md 加註『受 BoP 限制的實際值未知；8000→8500 對四條賽道圈速 ≤ 0.003 s』（可併入 v2.1，非物理） | 改 8500（無新來源）；找到官方 BoP 值後改（需重做 `i_f`／CdA 校準＝新世代） |
| D6 | **項 2：安靜主機重測 — 請排時段** | 在凍結 v2.1 **之前**，於 `paddock` 帳號、機器閒置 ≥ 90 分鐘的時段重測（需要你告訴我哪天幾點，並請其他執行者／瀏覽器停手）；若要收緊 `TOL-S-*`，併入候選再凍結 | 另一台機器；先凍結、之後再發 v2.2 收緊；繼續暫定（不建議） | **【已決定 2026-10-10：收緊為 TOL-S-ABS 0.5 s、RATIO 4.0、CL 10 s、COLD 20 s，見 §0.3】**
| D7 | **項 12：紅方第 4 輪** | **不重派紅方**；防守方自補測試（V2-N9…：具名管線、鎖釋放、排程檔、清樹競態），下一批提案 | 寫成 §7.3 (m) 已揭露的未驗證風險；你自己或第三方人工審查 |
| D8 | 評分期讀取禁令的範圍 | 如實作（`.git`、`results_v2`、`report`、`data`、v1、其他測試賽道、`paddock-logs-*`） | 縮小（不含 `report`／`data`）；擴大到所有非當前賽道（含訓練／驗證，會擋合理的多賽道評分工具） |
| D9 | 讀取禁令的成本（本機約 0.6 s／次啟動） | 接受；專用主機近 0。若在共用主機上要頻繁評分，再做『私有日誌搬到 `results_v2/`』 | 現在就搬（動 `score.py` 多處）；匿名檔日誌 |
| D10 | 項 11 其餘盲點（各向異性縮放、短窗、速度剖面、FFT、int8） | **不做**（只列為已揭露）；通才榜靠讀取禁令與驗證者 | 獨立一版做 (a)–(c)，並重跑 F4 誤報對照與 G-CAL |
| D11 | 凍結後的排行榜在共用主機上是否要有 `--unofficial` 旗標 | 先不加；官方榜本來就該在專用主機 | 加旗標（排行榜凍結時一律官方，開發主機會被 `cross_run_state` 弄髒） |
| D12 | 鎖檔改放共用 group 的 setgid 目錄（`/var/lib/paddock/`，需 root） | 先不做；已用規則（不得刪鎖檔）＋重新排隊 | 做（較徹底，持有者被刪檔也受保護） |
| D13 | 項 16：GPU 節點只在明確旗標下開放？ | 先照實作（有 GPU 節點就開放）；若要給不受信任方法用再改成 `--gpu` 旗標 | `--gpu` 旗標預設關閉；維持現況（稽核外、`unaudited`） |
| D14 | 項 16：是否安排一次 `gpujob` 的 CUDA 煙霧測試（驗證 CUDA 在稽核內真的能初始化） | 是，由你排時段（本輪未做，也不能做：規則要求 GPU 工作走 gpujob 且本輪只用 CPU） | 先不做，維持 GPU 訓練 `unaudited` 直到驗證 |

## 6. 不改物理的證明方法（摘要）

`scripts/verify_lap2_equiv_v2_1.py`：對 25 條賽道各跑一次參考控制器標準評分（`--disturb 0`，非官方），與 `results_v2/p2/runs/reference/<t>/*.standard.json`（v2 凍結尺 h_f 上的結果）**逐位元比對整份標準文件**（不只 `lap2`）。結果見 §8。

## 7. G-CAL 是否受影響

- **B、C 類數值容差（`TOL-T*`、`TOL-P*`、`TOL-D-*`、`THR-LAP-*`、`THR-SIG`…）：不受影響**。沒有改物理、參數、賽道資料；`THR-SIG` 及 F4 誤報對照不受影響（zlib 只增加容器，不增加候選或比對）。不重跑 G-CAL。
- **牆鐘類（`TOL-S-*`、V2-R12(e)、V2-R5 牆鐘）：會受影響**（讀取禁令的啟動成本、稽核序號），但它們本來就暫定、等項 2 的安靜主機重測；那次重測就是這些容差的 G-CAL。
- 未新增或修改任何 §T.9.1 列。

## 8. 驗證結果（**過時：審查前候選 26f0c7c1…；以 §8b 為準**）

> **注意（2026-10-10）：** 本節的數字是**紅方審查前**的候選 `26f0c7c1…` 上取得的。審查後的修訂（§0.1）已改了程式與測試，**尚未實跑**；新的候選雜湊要在本機時段用 `integrity --candidate` 重算，下列驗證全部要在新雜湊上重做（見 §0.2 待跑清單）。

（以下為審查前候選 `26f0c7c101fa884bd8557fa20779deeef357d2a1fd99e114ecd706d9620e8019` 的結果）

- **候選雜湊：** `python -I -B ruler_v2/entry.py integrity --candidate` → `RULER CANDIDATE 26f0c7c1…`（worktree 與未凍結副本相同）。主 repo 的凍結尺全程 `RULER OK 4bbc1e357d615e47202c0d0de3af55b6b0ef2033ae06d37fc205cae7770ca975`【實測】。
- **25 條 lap2 逐位相同：** `scripts/verify_lap2_equiv_v2_1.py` → `LAP2 IDENTICAL 25/25`（整份標準文件位元組相同，逐條數值見 `report/lap2_equiv_v2_1.md`）【實測】。另以 `--official` 在候選上評分 suzuka：`official: True`、`snapshot_ignore_used: []`、lap2 176.26797872381852（與 v2 相同）；在這台共用主機上 `cross_run_state` 如預期為 True（項 1 的後果）【實測】。
- **全套測試：** 未完成：最終候選上的全套重跑被中斷（約 55%）；較早一輪（雜湊 b7f27aac…，修 V2-R8／V2-R10 測試之前）517 passed、2 failed，兩者修正後單獨重跑通過。**需在安靜時段重跑全套**。
- **collect／lint：** `COLLECT OK ids=103 total=519`（紅方審查前的候選；修訂後應為 total=530，待重跑）；`CALIBRATION LINT OK rows=34 tightened_only=True floors_ok=True`；`MEASURED LINT OK rows=34`；`VERIFIER LINT OK sections=9`；新增子命令 `MUTATION21 LINT OK`【實測】。
- **變異：** MU01–MU120 **全部殺死（120/120）**，倖存 0，invalid 0；14 個變體（MU*b／alt）全部失敗＝被殺。判定須同一格在未變異副本通過（`confirm`）：全部通過，V2-R10、V2-R13 兩個 ID 的 confirm 在 3 並行時因 `RESIDUAL METHOD PROCESSES`（自己並行的殘留行程）失敗，改序列重跑後通過。報告：`report/mutation_v2_1.md`、`results_v2/mutation_report_v2_1.json`（v2 的凍結報告未動）。
- **重要發現（已修）：** 第一輪全部變異中 **MU56、MU56b 倖存**。原因：項 9 讓『鏈非空而錨點檔為空』本身就是錯誤（`unanchored tail`），V2-R10 的 `*_no_anchor` 竄改格原本靠『空錨點檔』只讓鏈的 `seq/prev` 檢查單獨出手，現在被新檢查蓋住，測試失去對 `read_chain` 的鑑別力。修法（強化而非放寬）：這些格改為提供「逐行為被竄改文字背書」的錨點，使只有 `seq/prev` 檢查能擋；之後 MU56、MU56b、MU60–62 皆被殺。
- **既有測試的調整（皆不放寬）：** V2-R8 的種子獵人在 Landlock 下讀不到 `results_v2`（項 6、7 的預期後果），『獵捕不是空轉』改為『讀到或被拒絕的檔案數 > 0』，『舊種子可讀』改為『可讀或被拒絕』；仍斷言本次評分的種子找不到。V2-S4 `[landlock_write]` 在一次全套中因外來寫入者觸發 `cross_run_state`（已知的共用主機不穩定格），單獨重跑通過。
- **G-CAL：** 未重跑（見 §7）。

## 8b. 本機時段結果（2026-10-10；候選雜湊 `5331fe358ce6226cee48c9a309d12e867aaa91ac0d2927cb81d54eaee1b68d68`，尚未凍結；取代 §8 的審查前數字）

> **紀錄：** 以下全部在 commit f99cb8a 的樹上跑（f99cb8a 相對 f898f9f 只新增報告與腳本，雜湊範圍內檔案相同）；paddock 的 `git archive` 匯出副本與 <user> 工作樹的 `integrity --candidate` 雜湊相同（`5331fe35…`），main 帳號重跑那 9 格用的 `.scratch/cand_final` 副本亦同。**其後作者核可的 4 個牆鐘容差收緊（§0.3）改了 `tolerances.py`、`leaderboard.py`，候選雜湊因此會再變；凍結前要在新雜湊上重跑受影響的測試（階段二）。**

- `check_collect`：`COLLECT OK ids=103 total=530`；lint：calibration／measured／verifier／mutation21 全 OK。
- **全套 pytest：530/530 通過**——sandbox 帳號序列 526 passed、4 failed（全是 `PermissionError`，paddock 讀不到 v1 封存），這 4 個 ID 的 9 格在 main 帳號重跑 9 passed（`report/pytest_v2_1.md`）。沒有為了通過而修改任何測試或斷言；測試更動僅限 §0.1『既有測試更動清單』（皆回復原案或加強，已經作者核可）。
- **變異：MU01–MU135 全部殺死（135/135），14 個變體全被殺，倖存 0**；confirm 全過（V2-R10／R13 在 3 並行時因殘留方法行程失敗，序列重跑通過）（`report/mutation_v2_1.md`）。
- **lap2：** 25 條標準文件逐位相同（25/25）；K=10 同種子擾動（ims、austin、suzuka）runs 與標準文件逐位相同；`--generalist`（drive.py，v2 凍結樹對候選，ims／austin／suzuka）標準文件逐位相同（`report/lap2_equiv_v2_1.md`）。
- **`--official`**（sandbox 帳號，suzuka，K=2）：`official True`、`isolation landlock`、`snapshot_ignore_used []`、`cross_run_state detected False`、`flags []`、lap2 176.26797872381852。
- **D6 牆鐘重測：** `report/gcal_v2_1_walltime.md`（t_v2 0.2205 s、比 1.83、W_v2 1.927 s、冷啟動 1.55 s；公式新值 0.4 s／3.0／5 s／10 s，均遠緊於暫定 1.5 s／7.0／30 s／120 s，**未套用**，待決定 D6）。

## 9. 風險與殘留

見各項『殘留』。另外：(1) 本輪在 `.scratch/cand/`（worktree 內，不入 git）的**未凍結副本**上跑全套測試與變異，因為 worktree 帶有 v2 的 `RULER_V2.sha256`，在其上修改過的樹會被評分器判 `MODIFIED`；移除該檔的指令被平台權限擋下（未規避），副本不含 `.git` 與該檔，其餘位元組與 worktree 相同（兩邊 `integrity --candidate` 雜湊相同）。(2) 變異執行器是 `results_v2/mutation_frozen/run_frozen.py` 的修改版 `scripts/run_mutants_v2_1.py`；變異樹是候選副本的複本，放 worktree 內 `.scratch/mu/`（不用 `/tmp`、不建 git worktree）。(3) 審查前的那輪全部在 main 帳號、共用主機上完成；審查後的最終候選則依作者指示在 `paddock` 帳號（git bundle 經 stdin 取得、`git archive` 排除 v2 的 manifest 成未凍結副本）序列跑完整 pytest，paddock 讀不到 v1 封存的 4 個 ID（9 格）改在 main 帳號重跑（見 §8b）。(4) 項 16 的 GPU 煙霧測試沒做（規則：GPU 工作走 gpujob；本輪只用 CPU）。

## 10. 建議的下一步順序

1. 作者回覆 D1–D12。2. （若 D6 同意）排安靜時段，重測項 2。3. 依回覆還原／保留各項，重算候選雜湊。4. 在 sandbox 帳號序列跑全套＋全部變異。5. 凍結、tag。6. 官方重跑參考控制器（25 條＋測試賽道耐打＋off-model）。7. 另開任務：找一手來源（μ、ClA、質量定義、η、LSD、斷油、官方寬度），之後集中發下一個物理世代。

## 作者決定紀錄（2026-10-10）

- D1–D14：作者選「全部照建議」，各項採用 §5 所列的建議。
- 凍結前的兩件本機工作（最終候選上的完整 pytest 重跑，以及 D6 安靜主機的牆鐘容差重測）：等作者通知本機空閒後再一起跑。在那之前不在本機跑任何運算。
- 2026-10-10（第二次）：紅方審查後提出的 §T.0.6 異議（V2-R8 改在 detect-only 下執行並由 V2-N5 逐檔斷言 EACCES、V2-G5 精確 135、V2-R10 增 3 格、R2/S4 引用兩份清單、`sdd_tables` 容許三位數變異編號、新 ID V2-N1–N10 與 MU93–MU135、§4.3.4 第 14–18 點與 §7.3 (m)–(q)、`flagged:training_failed`、GPU 縮小清單與風險揭露），作者全部核可。凍結前仍須跑完本機時段待跑清單（§0.2），並再做一次紅方複查。
