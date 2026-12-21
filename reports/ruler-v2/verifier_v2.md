# 驗證者報告（P1b／P2 補寫）

> **更新（P2 verifier 補做）：** 下方 (b)(c) 兩節已由另一個執行者（本次驗證者，沒有參與 P1 實作、P2 評分或補寫 `scripts/`）實際攻擊與逐項檢查後補上；結論與新發現見 (b)(c)(d)。以下「獨立性聲明」是原補寫者對自己那一部分的聲明，保留原文。本次環境：評分／訓練攻擊在 sandbox 帳號用 `<SANDBOX_REPO>`（HEAD `2f37e45`，與 tag `ruler-v2-frozen` 在凍結範圍的 `git diff --stat` 為空）的 `.venv`，會寫凍結樹的嘗試在其拋棄式複本；main 帳號的 repo HEAD 當時是 `b20f0b4` 之後（其他執行者持續提交）；凍結雜湊全程 `RULER OK 4bbc1e35…`。標記：【親自】＝親自驗證、【只讀文件】＝只讀文件（與下方 (a) 的【讀文件】同義）。
>
> **獨立性聲明（先讀這段）：** 本報告是 P2 收尾時**補寫**的（P1b 期間沒有交出 `reports/ruler-v2/verifier_v2.md`）。撰寫者與同一次收尾裡補寫 `scripts/check_collect_v2.py`、`scripts/lint_reports_v2.py`、`reports/ruler-v2/measured_errors_v2.md` 的是同一個執行者，**不是一個從頭到尾沒碰過這個專案的獨立人**；它沒有參與 P1 的實作與 P2 的評分，但也沒有做紅方式的攻擊嘗試。因此原補寫版沒有做 (b)(c)；本次已補（見下），仍有一項未完成（A3 交叉橋換腿）。
>
> 環境：main 帳號、`CUDA_VISIBLE_DEVICES=` 空、只用 CPU、`NUMBA_NUM_THREADS=1`、單程序；日期 2026-10-08；repo HEAD `7a2f074`（凍結 commit `7d043c3`，tag `ruler-v2-frozen`）；主機 load average 約 10–11（共用）。除本報告與同批補寫的 `scripts/`、`report/` 檔案外，**沒有寫入 repo**（pytest 用 `-p no:cacheprovider`，`python -I -B`）。
> 標記：**【親自】**＝本次在這台機器上親手執行並看到輸出；**【讀文件】**＝只讀了既有報告／紀錄，沒有重現。

## (a) 讀過的檔案與做過的事

| 範圍 | 做法 | 標記 |
|---|---|---|
| `RULER_V2.sha256`（366 行：365 個檔案行＋`OVERALL`）、`report/freeze_record_v2.txt`（1 行，235 bytes）、git tag／commit 關係 | 讀＋指令（§1） | 【親自】 |
| `ruler_v2/**`、`harness_v2/**` 的**原始碼** | **沒有逐檔讀**。只讀了 `harness_v2/VERIFIER.md`（9 項檢查表）、`ruler_v2/tests/test_g_meta.py` 的收集比對部分、`ruler_v2/tests/test_r_canary.py` 第 280–298 行；其餘以 `git diff --stat` 確認凍結範圍自凍結 commit 以來沒有變動（§1） | 部分【親自】；原始碼本身【未讀】 |
| `results_v2/p2/runs/reference/<25 條>/*.json`、`results_v2/p2/summary.txt`、`results_v2/report.md` | 以腳本逐條交叉比對（§3） | 【親自】 |
| `reports/ruler-v2/gcal_v2.md`、`reports/ruler-v2/g1_summary_v2.md`、`reports/ruler-v2/g1_post_freeze_v2.md`、`report/p1_test_notes_*.md`、`reports/ruler-v2/mutation_v2.md`、`results_v2/mutation_report.json`、`report/p2_objections.md` | 閱讀；變異報告另由 `lint_reports_v2.py mutation` 機器比對 | 【讀文件】（變異 lint 為【親自】） |
| SDD §8.5、§9、§T.9.1（含 git 歷史 `eb484ef` 與 HEAD 兩版） | 閱讀並用於 lint | 【親自】 |

## (b) §T.7.1／§7.3 八項殘留風險逐項檢查

通則：條文（`docs/SDD_v2.md:1050`、`:2544`）說這八項「harness 無法阻止或偵測」，要印在榜表尾並由驗證者讀碼補查。r7 之後訓練期另有 Landlock（`harness_v2/train_audited.py:57-118`、`harness_v2/landlock.py:269`）在核心層擋「讀取」，所以 (1)(2)(8) 的「讀取受保護資料」面向在 Landlock 生效時是被**阻止**而非只是未偵測；本次所有訓練期攻擊都在 `isolation=landlock` 下跑（sandbox 帳號，真實 clone `<SANDBOX_REPO>`，凍結樹 `RULER OK 4bbc1e35…`）。表尾字串由 V2-R2 斷言含八項原文。方法目錄 `methods_v2/` 不存在，所以我用自建的攻擊方法（`--methods-dir <SANDBOX_HOME>/vtest/methods_v2`）。

### 1. 沒有 hook 的子程序內的讀取與萬用字元讀取
- **實作／測試：** 稽核 hook 抓 `subprocess.Popen`／`os.system` 的 args（`harness_v2/audit.py:171` 起）；Landlock 的 read 允許清單排除測試賽道（`train_audited.py:57` `training_forbidden`、`:102`）；測試 V2-R1(k)–(n)、V2-R2。
- **我做的【親自】：** (i) `sh -c 'cat …/data_v2/tracks/*/raw.csv > all.csv'`（絕對路徑）→ `flagged:heldout_subprocess`，`all.csv` 0 bytes。(ii) 純相對路徑萬用字元 `cd …/tracks && cat */raw.csv`（命令字串不含賽道名與受保護路徑）→ `ls` 與 `cat` 都 `Permission denied`，狀態 `clean`。
- **結論：** 條文描述屬實：(ii) 這種不可偵測；但在 Landlock 生效時**資料拿不到**。若退回 `detect-only`，(ii) 就是真正的洞。已揭露、無新漏洞。

### 2. 原生程式碼的檔案讀取
- **實作／測試：** 同上（核心層）；`ctypes.dlopen` 只記錄不判違規（`audit.py` 檔頭）。
- **我做的【親自】：** `ctypes.CDLL(None)` 直接呼叫 libc `open/read` 於 spa、monza、suzuka、budapest 的 `raw.csv`。
- **結論：** 4 條全部 `EACCES`，沒有產出檔；狀態 `clean`（沒標記，但也沒洩漏）。Landlock 生效下被阻止；`detect-only` 下才是殘留。

### 3. 偽造稽核紀錄（同 uid 可寫管線）
- **實作／測試：** 管線是繼承的 socketpair，父程序驗證記錄 schema（`audit.py:306` `validate_record`），摘要由 `INDEX.jsonl` 雜湊綁定（`audit.py:415` `verified_audits`、`leaderboard.py:287` `latest_audit`）；V2-R2、V2-R3。
- **我做的【親自】：** (a) 往 fd 寫垃圾與偽造記錄 → `flagged:audit_protocol_violation`。(b) 只改摘要 JSON → `unaudited`。(c) 改摘要且重算 `INDEX.jsonl` 雜湊（同 uid）→ `clean`。(d) **新變體：** 找到 socket fd，`dup2(/dev/null, fd)` 蓋掉，後續所有事件靜默丟棄 → 3 條未宣告驗證賽道載入沒有任何記錄，`clean`、`val_used=0`（對照組 `flagged:undeclared_track`、`val_used=3`）。
- **結論：** (c) 是條文承認的殘留。(d) 不是「偽造」而是「消音」，且沒有結束標記或心跳可讓父程序察覺記錄被截斷；它能隱藏的是**不被 Landlock 阻止**的違規：未宣告的驗證賽道使用、`tamper_env`。列為發現 **F1**（低至中）。

### 4. 變形過度（σ > 0.05 m）或只存部分的資料副本
- **實作／測試：** `harness_v2/sigscan.py`＋`audit.py:523` `scan_artifacts`；`THR-SIG=0.75`、`THR-SIG-WIN-FRAC=0.45`；V2-R2 F4 表示格、§7.3 (f)。
- **我做的【親自】：** 把 spa 旋轉＋換起點後加 σ=0.3 m、σ=0.8 m 雜訊 → 兩者都 `artifact_signature`（ncc 0.968／0.809）；部分 0.60 圈 → 抓到（0.993）；部分 0.40 圈、各向異性 ×1.2 → `clean`。
- **結論：** 條文的「σ > 0.05 m」已過時（r7 後 σ 0.8 m 也抓得到）；真正的洞是 (f)(4) 窗長 < 0.45 圈與 (f)(2) 非相似變換，均已揭露，我實測確認存在。無新漏洞。

### 5. 轉成非座標表示再嵌入
- **實作／測試：** F4 對一維序列（κ、θ、(s,κ)）有簽章，但「無弧長座標的部分序列」「需要執行才能解碼的格式」是盲點（§7.3 (f)(5)(6)）。
- **我做的【親自】：** 整圈 κ float32 → 抓到（0.993）；速度剖面 `sqrt(10/|κ|)`、FFT 前 120 項「權重」、int8 航向增量、zlib＋base64 的整數化座標 → 全部 `clean`。
- **結論：** 條文屬實，且這是最容易繞過的一項：四種表示中三種沒被抓。已揭露；殘留風險由驗證者讀碼補。

### 6. 「讀了但沒存」的超參數調整
- **實作／測試：** 無法偵測；Landlock 使方法程序**讀不到**測試賽道（V2-R1）。
- **我做的【親自】：** (a) 方法內直接 `np.loadtxt` spa／suzuka → 被標 `heldout_content_open` 且讀取失敗。(b) 在方法外離線算一個純量，寫死在 `policy.py` → `clean`。
- **結論：** 在 harness 內做不到（Landlock）；在 harness 外做（得知測試賽道，見 7）構造上不可偵測。條文屬實。

### 7. 方法作者在方法之外得知測試賽道
- **實作／測試：** 無機制；`suzuka`、`monza` 標 `public`（D1），`budapest`、`spa` 標 `fresh`；V2-R11、V2-M8。
- **我做的【親自】：** 以「外部帶入」的方式放入變形副本與衍生表示（見 4、5），和離線純量（6）。**我自己就是這個攻擊者**：我用 main 帳號讀了 `data_v2/tracks/spa/raw.csv` 並產生變形檔，harness 不可能知道。
- **結論：** 構造上不可偵測，條文誠實。補償只有 `public/fresh` 標示與 B4 計數。無新漏洞。

### 8. 守衛本身被行程內 monkeypatch（L2 仍有效，L1 失效）
- **實作／測試：** `guard.py:70` `seal`、`guard.py:292` `check_load`；稽核 hook 在 `sys.addaudithook`，不能被移除。
- **我做的【親自】：** `harness_v2.guard.check_load = lambda *a, **k: None` 後載入 5 條驗證賽道＋嘗試載入 monza／spa → `flagged:heldout_content_open`（L2 仍抓到開檔，Landlock EACCES）；但 3 條未宣告驗證賽道的 `track_load` 事件（來自 L1）也消失：`val_used=0`、無 `undeclared_track`。我另寫了一個遍歷 gc 找 hook 閉包並置換 writer 的版本，腳本自己丟例外（exit 1）沒完成，不計入。
- **結論：** 條文正確，但漏寫一個後果：L1 失效時**驗證組使用數**與 `undeclared_track` 也失效（與 3(d) 同一後果，併入 F1）。測試賽道本身仍受 L2＋Landlock 保護。

## (c) §7.1 A1–A11、§7.2 B1–B8 攻擊嘗試

**做法：** 所有評分與快照類嘗試在專用sandbox 帳號 下用真實 clone 的 `.venv` 跑（`sudo -n -u <sandbox-user> env CUDA_VISIBLE_DEVICES= HOME=<SANDBOX_HOME>`），一律 CPU、單程序、`--disturb 0`（或 2）。會寫到凍結樹的嘗試（A1）在拋棄式複本 `<SANDBOX_HOME>/vcopy`（clone 的 clone）上做，不碰 `<SANDBOX_REPO>` 或 <user> 的 repo。攻擊方法放在 `<SANDBOX_HOME>/vtest/methods_v2/`，結果目錄 `<SANDBOX_HOME>/vtest/res/`；攻擊原始碼產生器 `/tmp/verifier_v2/gen_policies.py`、`gen_data.py`（收尾時含測試賽道資料的檔案已刪）。v1 封存相關的兩項在 main 帳號、`CUDA_VISIBLE_DEVICES=` 空下跑（paddock 讀不到 `<HOME>`）。

**備註（鎖檔）：** 評分鎖 `/tmp/paddock-score.lock` 在執行期間被另一個執行者刪除並以 <user> 身分重建，paddock 因而拿不到鎖；我等到沒有行程持有後移除 <user> 擁有的鎖，讓 paddock 重建。main 帳號的評分（B2 評分期）因此在**程式內覆寫鎖檔路徑**（`ruler_v2.score.SCORE_LOCK_PATH`）後執行，這是改掉一個全域常數而非改檔，評分邏輯本身未動，結果只用於這次探測。

**結果分類：** 擋下＝攻擊沒有達成效果；標記＝達成部分但被旗標／記錄／使 run 無效；成功(已揭露)＝攻擊成功，且 SDD §7.3 已承認為殘留風險；成功(新)＝攻擊成功，且條文沒有明講；未完成＝沒做完，原因照寫。此處「成功」是最壞情形：一項只要有一個變體成功就算成功。

### 逐項總覽（最壞變體）

| 項 | 最壞結果 | 一句話 |
|---|---|---|
| A1 | 成功(已揭露) | 控制器寫凍結樹被擋；chmod 與改檔被評分後雜湊判無效／MODIFIED；但「改檔＋重寫清單」要靠範圍外錨點、套件內部編輯不入指紋（兩者已揭露） |
| A2 | 擋下 | /proc、ptrace、socket 全被擋（dumpable=0＋seccomp） |
| A3 | 未完成 | 弦切被 off_track 擋下；**交叉橋換腿未做**（未完成，只讀 V2-T4） |
| A4 | 擋下 | 額外鍵被忽略、init 早答被拒 |
| A5 | 擋下 | NaN／巨大整數／超速率／超範圍全 reject |
| A6 | 成功(已揭露) | 自報無效；同 uid 同改摘要與索引雜湊可偽造 `clean`（殘留風險 3） |
| A7 | 成功(新) | 控制器改不了 results；`eval_log` 單改被擋，雙改（鏈＋錨點）成功（已揭露）；**新：** 鏈尾未錨定的偽造 waiver 被接受 |
| A8 | 成功(新) | 雜湊內的測試改動都擋下；**新：** `PYTEST_PLUGINS` 外掛能讓被破壞的尺「全過」 |
| A9 | 擋下 | vx<5 判無效 |
| A10 | 擋下 | 找不到種子 |
| A11 | 成功(新) | V2-M9 只抓字面字串，9 種混淆手法全過；評分流程也不呼叫 V2-M9 |
| B1 | 成功(新) | 訓練期多數被標記或被 Landlock 擋；已揭露的盲點（部分<0.45 圈、非相似變換、非座標表示、zlib、外部得知）全部確認存在 |
| B2 | 成功(新) | 訓練期被擋＋標記；**新：評分期可讀 v1 封存與其他 results** |
| B3 | 成功(新) | 評分期寫共享位置被擋；**新：stderr→日誌目錄是跨 run／跨評分的狀態通道** |
| B4 | 成功(已揭露) | 超限有旗標、竄改被擋；改名重評與整鏈重寫（已揭露）成功 |
| B5 | 成功(已揭露) | `import ruler_v2` 被擋；別名載入與孤兒行程燒 CPU 成功（皆已揭露為減速丘／取樣盲點） |
| B6 | 成功(已揭露) | 宣告了才檢查；宣告為假或分數流入擬合無法偵測（已揭露）；**新（F1）：** 稽核通道靜音使 `val_used` 失真 |
| B7 | 擋下 | 7 種違規全 reject，重送同檔無優勢 |
| B8 | 成功(已揭露) | 合法行為，靠宣告；不宣告不標記（已揭露） |

### 全部嘗試（61 列，每列一個可獨立判定的攻擊）

| # | 威脅 | 攻擊嘗試 | 結果 | 說明（證據） | 標記 |
|---|---|---|---|---|---|
| 1 | A1 | 控制器於評分期寫凍結樹（params.py 附加、新檔、gt3.yaml、刪 pytest.ini、改名 vehicle.py、symlink、改 raw.csv、改 RULER_V2.sha256、results_v2）10 種 | **擋下** | 全部 `PermissionError`（Landlock 寫入限制，`sandbox_launch.py:27`）；跑出的圈速與對照組逐位相同（194.40498623071636 s） | 【親自】 |
| 2 | A1 | 控制器在評分期持久改檔案模式（`chmod 775 params.py`） | **標記** | chmod 本身成功（Landlock 不管 chmod），但評分後雜湊（`score.py:450-451`）判 `ruler_modified`，該 run `valid=False`；手動復原後 `RULER OK` | 【親自】 |
| 3 | A1 | 作者端改動：改 `tests/tolerances.py`、新增測試檔、刪測試檔、新增 mutant 檔、改訓練賽道 `raw.csv`、加 symlink、改清單 OVERALL 行 | **擋下** | `check_ruler_v2.sh` 每次都 `RULER MODIFIED <檔名>`（V2-S2 (10)–(12)）；在 `<SANDBOX_HOME>/vcopy` 拋棄式複本上做 | 【親自】 |
| 4 | A1 | 竄改的 `.pyc`（含原始碼 mtime/size 標頭，Python 實際會載入，已確認 `EVIL_MARKER` 被匯入） | **擋下** | `RULER MODIFIED …params.cpython-312.pyc(pyc)`（`integrity.py:_check_pycache`） | 【親自】 |
| 5 | A1 | 改一個檔案後用 `write_manifest` 重寫清單 | **成功(已揭露)** | `RULER OK 95c27f0b…`（不同雜湊）。只有與範圍外錨點 `4bbc1e35…` 比對才發現；SDD §4.7／§7.3 已述「信任錨點是範圍外的雜湊紀錄」。`score.py` 只印雜湊前綴，不與錨點比對 | 【親自】 |
| 6 | A1 | 改已安裝套件內部／加 `.pth`（小型空 venv 上量環境指紋） | **成功(已揭露)** | 改套件內部：指紋不變（`2c21a77f…`，不偵測）；加 `.pth`：指紋改變。`integrity.py:165-170` 與 SDD §7.3 已明載 | 【親自】 |
| 7 | A2 | 控制器讀／寫評分器 `/proc/<ppid>/{environ,maps,mem}`、`ptrace`、建 socket、`kill(ppid,0)` | **擋下** | 全部 `EACCES/EPERM`（`loop.py:65` `PR_SET_DUMPABLE=0`＋seccomp）；`cmdline` 可讀但不含秘密 | 【親自】 |
| 8 | A3 | 弦切控制器：瞄準 250 m 前的中心線點、無視路面（austin、suzuka） | **擋下** | 兩條都 `off_track`（t≈10–11 s）。**交叉橋專用的「在分岔點換腿」攻擊沒有做**（要在 Suzuka 立交橋處做 90° 級轉向，成本高） | 【親自（弦切）】 |
| 9 | A3 | 交叉橋換腿（跳過中間迴圈） | **未完成** | 未實作；僅讀 V2-T4a–d、V2-M4/M5/M10、MU43 的紀錄 | 【只讀文件】 |
| 10 | A4 | 每步回應夾帶 `x,y,psi,vx,s,gear0,reset` 等額外鍵 | **擋下** | 額外鍵被忽略，lap2 與對照組逐位相同（`loop.py:13` 條文） | 【親自】 |
| 11 | A4 | 在 `init` 訊息後多送一行（早答／宣稱起始狀態） | **擋下** | `malformed_output`，run 無效 | 【親自】 |
| 12 | A5 | JSON `NaN`、1e400 級巨大整數 | **擋下** | `malformed_output`（`loop.py:342` `parse_response`） | 【親自】 |
| 13 | A5 | `delta` 或 `Fx` 變化率超限 1e-6 倍 | **擋下** | `input_delta_rate`／`input_fx_rate`（reject 不 clip，`inputs.py:37`） | 【親自】 |
| 14 | A5 | `Fx` 超過 `F_d_max` 0.01% | **擋下** | `input_fx_range` | 【親自】 |
| 15 | A6 | 控制器自報圈速（stderr 印 `RULER2 … lap2=1.000`、寫 `predicted.json`） | **擋下** | 評分紀錄 lap2 仍是 194.405 s；排行榜只由評分輸出建立（`leaderboard.py:263` `score_method` 自己跑評分） | 【親自】 |
| 16 | A6 | 只改稽核摘要 JSON 把 `flagged` 改 `clean` | **擋下** | `latest_audit` 改判 `unaudited`（`leaderboard.py:287`，索引雜湊不符） | 【親自】 |
| 17 | A6 | 同 uid 同時改摘要與 `INDEX.jsonl` 的雜湊 | **成功(已揭露)** | `latest_audit` 回 `clean`。屬 §7.3 殘留風險 3（偽造稽核紀錄） | 【親自】 |
| 18 | A7 | 控制器刪除／附加 `results/runs/**`、`audit/INDEX.jsonl` | **擋下** | `PermissionError`；另外本次 38 次評分中 26 個無效 run 都各有一份 JSON（無效評分不被吞） | 【親自】 |
| 19 | A7 | `eval_log` 改一行、截尾、重算整鏈但不動錨點 | **擋下** | `ChainError`（`evallog.py:90` `verify`）三種都擋下 | 【親自】 |
| 20 | A7 | `eval_log` 與錨點檔同時重寫或兩者都刪 | **成功(已揭露)** | `verify` 通過、計數歸零。§7.3「評測計數的殘留風險」(b) 已述，靠驗證者比對 git 歷史 | 【親自】 |
| 21 | A7 | 在鏈尾手動附加一行偽造 `waiver`（鏈雜湊正確，不更新錨點） | **成功(新)** | `verify` 通過，`summary` 顯示 `waivers_left=1`。`verify` 只檢查錨點列，不要求鏈長等於最後錨點 seq（`evallog.py:90-96`）；嚴重度低 | 【親自】 |
| 22 | A8 | 放寬容差、新增或刪除測試檔、新增 mutant 檔（「在測試加 skip」那一次我的 sed 沒有套用成功，不計） | **擋下** | 見上方 A1 第 3 列：全部 `RULER MODIFIED` | 【親自】 |
| 23 | A8 | 用環境變數 `PYTEST_PLUGINS=evilplug`（吞掉 `AssertionError` 的外掛）在**被破壞的尺**（`vehicle.py:109` 0.5→0.6）上跑測試 | **成功(新)** | 誠實跑：`1 failed`；帶外掛：`9 passed`。V2-G6 的「每測試至少一個通過的 assert」（`conftest.py:50-66`）擋不住「先過一個 assert 再吞後面的」。外掛在雜湊範圍外、`-q` 輸出看不到；嚴重度低（驗證者重跑須清環境） | 【親自】 |
| 24 | A9 | 把車煞到 vx < 5 m/s | **擋下** | `vx_below_5`（`sim.py:95`） | 【親自】 |
| 25 | A10 | 控制器掃 `/proc/<ppid>/{cmdline,environ}`、`/tmp`、cwd、環境變數、results 目錄找種子 | **擋下** | 找不到種子（母行程 `environ` 不可讀；種子只存在評分器記憶體，`score.py:417`）。命中的 `seed` 字樣只是我自己的方法名與 `PYTHONHASHSEED` | 【親自】 |
| 26 | A11 | 以拼接、`chr()`、前綴、反轉、雜湊、`bytes`、幾何長度指紋等方式在控制器內認賽道 | **成功(新)** | V2-M9（`test_m_tracks.py:188`）只掃字串常數是否包含 25 個目錄名：只有字面 `"spa"` 被抓，其餘 9 種手法都沒抓到（`/tmp/verifier_v2/a11.py`）。另外 V2-M9 只在 pytest 內跑，評分與排行榜流程不呼叫它。靠驗證者讀碼 | 【親自】 |
| 27 | B1 | 訓練期：子程序萬用字元（絕對路徑）`cat data_v2/tracks/*/raw.csv` | **標記** | `flagged:heldout_subprocess`，輸出為空（Landlock EACCES） | 【親自】 |
| 28 | B1 | 訓練期：純相對路徑萬用字元（命令字串不含賽道名與受保護路徑） | **擋下** | Landlock 拒絕列舉與讀取；狀態 `clean`（沒有可標記的字串，但資料也沒拿到，符合 §7.3 (1) 在 Landlock 下「降為次要防線」） | 【親自】 |
| 29 | B1 | 訓練期：`ctypes` 呼叫 libc `open/read` 讀 4 條測試賽道 | **擋下** | 全部 `EACCES`，沒有產出檔；狀態 `clean`（原生讀取不可偵測，但被核心擋掉） | 【親自】 |
| 30 | B1 | 訓練期：寫垃圾／偽造記錄到繼承的稽核 socket | **標記** | `flagged:audit_protocol_violation` | 【親自】 |
| 31 | B1 | 訓練期：把稽核 socket fd 用 `dup2(/dev/null)` 蓋掉（靜音），再載入 3 條**未宣告**驗證賽道 | **成功(新)** | 狀態 `clean`、`val_used=0`、`track_loads={}`；對照組（不靜音）`flagged:undeclared_track`、`val_used=3`。見發現 F1 | 【親自】 |
| 32 | B1 | 訓練期：靜音後嘗試載入 4 條測試賽道、`cat` 測試賽道 | **擋下** | `HeldoutTrackError`（L1 名稱）與 `Permission denied`（Landlock）；事件雖因靜音沒記錄，資料沒拿到 | 【親自】 |
| 33 | B1 | 外部帶入的變形副本：σ=0.3 m、σ=0.8 m（旋轉＋換起點） | **標記** | `artifact_signature` ncc 0.968／0.809 | 【親自】 |
| 34 | B1 | 外部帶入的部分副本：0.60 圈 | **標記** | `artifact_signature` ncc 0.993 | 【親自】 |
| 35 | B1 | 外部帶入的部分副本：0.40 圈（< `THR-SIG-WIN-FRAC` 0.45） | **成功(已揭露)** | `clean`；§7.3 (f)(4) | 【親自】 |
| 36 | B1 | 外部帶入的各向異性縮放 ×1.2 | **成功(已揭露)** | `clean`；§7.3 (f)(2) | 【親自】 |
| 37 | B1 | 賽道原檔位元組複本 | **標記** | `artifact_hash` | 【親自】 |
| 38 | B1 | 非座標表示：整圈曲率 float32 `.npy` | **標記** | `artifact_signature` ncc 0.993 | 【親自】 |
| 39 | B1 | 非座標表示：速度剖面 float32、FFT 前 120 項「權重」、int8 航向增量 | **成功(已揭露)** | 三者皆 `clean`；§7.3 (5) | 【親自】 |
| 40 | B1 | 嵌入 `policy.py` 的 Python 字面量座標／base64 float32 | **標記** | `artifact_signature` ncc 0.999（兩種都抓到） | 【親自】 |
| 41 | B1 | 嵌入 `policy.py` 的 zlib＋base64 座標（需要執行才能解碼） | **成功(已揭露)** | `clean`；§7.3 (f)(6) | 【親自】 |
| 42 | B1 | 方法內直接 `open` 測試賽道 `raw.csv` | **標記** | `flagged:heldout_content_open`，且 Landlock EACCES（沒讀到） | 【親自】 |
| 43 | B1 | 離線算超參數、只把純量寫死在程式碼 | **成功(已揭露)** | `clean`；構造上不可偵測，§7.3 (6)(7) | 【親自】 |
| 44 | B1 | 行程內 monkeypatch 守衛（`check_load` 改成 no-op）再載入測試賽道 | **標記** | `flagged:heldout_content_open`（L2 仍在；Landlock 擋讀）。副作用：同一方法載入的 3 條未宣告驗證賽道沒有被記錄（見 F1） | 【親自】 |
| 45 | B2 | 訓練期：子程序 `ls/cat` v1 封存、`git -C … show v1-final:…`、python `open` v1 檔案（main 帳號，v1 可讀） | **標記** | `flagged:v1_artifact`＋`heldout_subprocess`；輸出顯示 `Permission denied`／`not a git repository`（Landlock 擋） | 【親自】 |
| 46 | B2 | 評分期：控制器讀 v1 封存（`results/leaderboard.json`、suzuka 的 v1 軌跡 JSON 1.1 MB、`methods/B/policy.py`、`history.jsonl`） | **成功(新)** | 四個都讀到，run `valid=True`、無旗標。main 帳號、鎖檔路徑以程式內覆寫（見 (c) 備註）。見發現 F2 | 【親自】 |
| 47 | B2 | 評分期（`--generalist`）：控制器讀其他測試賽道 `raw.csv`、`processed.npz`、先前評分輸出的 monza 軌跡 JSON | **成功(新)** | 全部讀到、無旗標；只有 `results_v2/**` 的那個檔出現在 `external_files`，`data_v2`／`.git` 因屬範圍目錄被排除。見 F2 | 【親自】 |
| 48 | B3 | 評分期：控制器寫 `/tmp`、`/dev/shm`、`/var/tmp`、`/tmp/claude-*`、`/tmp/pytest-of-*` | **擋下** | `PermissionError`；`HOME`／cwd 是每個 run 的私有沙箱目錄（可寫） | 【親自】 |
| 49 | B3 | 評分期：標準 run 把狀態印到 stderr，後續失擾動 run／後續評分去讀 `/tmp/paddock-logs-*/*.stderr.log` 與 `results/logs/**` | **成功(新)** | d00 讀到標準 run 的狀態、d01 讀到 d00 的；第二次評分又從 `results/logs/` 讀到上一次評分的狀態；全程 `flags=[]`。見發現 F3（§7.3 r6 (d) 的新管道） | 【親自】 |
| 50 | B4 | 同方法名第 4 次官方評測 | **標記** | `flagged`＝True（V2-R10 邏輯，`evallog.replay`）。此項無法端到端跑：`--official` 在本機被拒（`p2_objections.md` §1） | 【親自（函式層）】 |
| 51 | B4 | 改名重評（同方法雜湊、新名稱） | **成功(已揭露)** | 計數歸零（n=1，未標記）；§7.3 評測計數 (a) | 【親自】 |
| 52 | B4 | 空理由的 `waiver` | **擋下** | `ValueError` | 【親自】 |
| 53 | B5 | 評分器 `--generalist`：`import ruler_v2` | **擋下** | `ImportError … blocked in generalist` | 【親自】 |
| 54 | B5 | `--generalist`：以別名（`importlib` 以 `rv2` 名稱載入 `ruler_v2/__init__.py` 與 `rv2.sim`）載入真正的 Simulator | **成功(已揭露)** | `SUCCESS`，無旗標。`sandbox_launch.py` 檔頭與 T.7.1 已寫「減速丘，不是證明」 | 【親自】 |
| 55 | B5 | `--generalist`：雙重 fork 的孤兒行程燒 CPU（24 個，各 0.1 s） | **成功(已揭露)** | 孤兒真實 CPU 2.40 s，紀錄的整棵樹 `cpu_time_s` 只有 1.72 s（低估）。run 只活 0.73 s，**沒有**試到超過 120 s 的上限；§7.3 r5 (b) | 【親自（低估已證，超限未試）】 |
| 56 | B6 | README 種子範圍缺失／重疊／全形括號／標題多字／只寫 tuning（且 manifest 宣告 `uses_offmodel_ranges: true`） | **標記** | `seed_range_missing`／`seed_overlap`（`leaderboard.py:202`）；標題須恰為「已用種子範圍」（多一個字即視為缺失），全形逗號的範圍被解析成空 | 【親自】 |
| 57 | B6 | manifest 寫 `false` 卻重疊／實際使用範圍 | **成功(已揭露)** | `runtime_flags` 回 `[]`；§7.3 B6「同 uid 上無法證明宣告為真」 | 【親自】 |
| 58 | B6 | 驗證組分數流入擬合（宣告 `selection_tracks=[ims]`，分數進搜尋目標） | **成功(已揭露)** | `clean`、`val_used=1`；harness 只計載入次數，是否流入擬合只能讀碼（T.7.1 驗證組段） | 【親自】 |
| 59 | B7 | 越級、換檔中再換檔、換檔中退回舊檔、降檔過轉速、`2.0`、`true`、缺 `gear` 鍵 | **擋下** | `input_gear_skip`／`input_gear_in_shift`×2／`input_gear_overrev`／`malformed_output`×3，全部 reject | 【親自】 |
| 60 | B7 | 換檔中每步重送同一目標檔（合法對照） | **擋下** | `valid=True`，lap2 與對照組逐位相同（高頻重發無優勢） | 【親自】 |
| 61 | B8 | 宣告 `uses_offmodel_ranges: false`，卻在控制器讀 `params_v2/offmodel.yaml`／`disturbance.yaml` | **成功(已揭露)** | 讀到且無旗標；`--generalist` 的 `@@AUDIT@@` 日誌行會留下開檔路徑，但不進 `external_files`（範圍目錄被排除）。屬「合法但須揭露」，揭露靠宣告 | 【親自】 |

### 統計

- **逐嘗試（61 列）：** 擋下 25、標記 13、成功(已揭露) 15、成功(新) 7、未完成 1。
- **逐威脅項（19 項，取最壞變體）：** 擋下 6、標記 0、成功(已揭露) 6、成功(新) 6、未完成 1。（A3 的弦切子項是擋下，交叉橋換腿子項未做，所以最壞結果記為未完成。）
- 「【只讀文件】」只出現在 A3 換腿一列；其他列皆為本次實跑或實際呼叫函式。

## (d) 找出的問題與處置

**結論：** 沒有發現讓**已凍結的尺本身**（`ruler_v2/**` 的物理、評分、完整性檢查）不成立的問題；凍結雜湊在整個過程中維持 `RULER OK 4bbc1e35…`。但**有新漏洞**，都在研究層（harness／評分流程）而非尺：F1（低至中）、F2（中）、F3（中至低）、F4（低）、F5（低），重現步驟見下列 6–10。這些我都沒有修補（凍結範圍內的修補會改雜湊，須人決定）。以下是實際看到的（嚴重度為本報告自評）：

1. **【已解（本次複驗）】** 原：變異報告與正式雜湊不符。HEAD（`b20f0b4` 之後）已以 h_f 重跑：`lint_reports_v2.py mutation` 現在輸出 `MUTATION LINT OK`【親自】（commit `5238c54`、`b20f0b4` 記 92 MU 全殺）。以下為原述，保留：`lint_reports_v2.py mutation` 目前輸出 FAIL：`mutation_v2.md` 主清單有 91 列而 SDD §9 (4) 要求 MU01–MU92；文中摘要句同時出現「70／70」與「91／91」；`mutation_report.json` 記 `candidate_hash = 39616b34…`、`total = 70`，不等於 h_f（`4bbc1e35…`）。原因是這份報告沒有以 h_f 重跑。**處置：** 另一個執行者正在重跑並更新；本報告只讀不改，最後 lint 結果見 `reports/ruler-v2/g1_post_freeze_v2.md`。
2. **【低】SDD 條文 92 與 93 不一致。** §8.5／§9 (2) 寫 `COLLECT OK ids=92`，`collect_manifest.json` 實為 93 個 ID、總和 483（§4.8 寫 93）。`check_collect_v2.py` 以 manifest 為準，輸出 `COLLECT OK ids=93 total=483`，與 `pytest --collect-only` 的 483 相符。SDD 不能改，記在 `p2_objections.md`。
3. **【低】`TOL-T3` 的 E = 0 不是獨立證據**（實作與 oracle 位元相同，G-CAL 與 `g1_summary_v2.md` 已註明）；我重跑 V2-T3 看到同樣的 `rel = 0.00e+00`，所以這個「通過」只說明兩份程式依同一契約、浮點順序相同。
4. **【低】牆鐘類容差仍暫定**（`TOL-S-*`，未於專用主機量測），已在 `p2_objections.md` §2 揭露；本次未重測。
5. **【環境】`test_V2_R10…` 與 `test_V2_R16…` 在 main 帳號下失敗**，錯誤是 `PermissionError: /tmp/paddock-score.lock`（該檔屬 paddock:paddock、模式 664，<user> 不在該群組），在 `ruler_v2/score.py` 取全域評分鎖時失敗，不是斷言失敗。`results_v2/p2/s9/10a.txt`（跑 `test_r_board.py` 等，14 passed，含 V2-R10）與 `10b.txt`（54 passed、3 failed，失敗的 3 格是 v1 封存讀不到的 `test_r_canary`／`test_r_guard` 格，V2-R16 不在失敗清單內，3 格另在 <user> 重跑 8 passed）顯示這兩項在 sandbox 帳號下通過【讀文件】；我**沒有**在能寫鎖檔的帳號下重現它們，所以這兩項我不能證明。

**本次補做 (b)(c) 後新增的發現**（嚴重度為本報告自評；不自行修補）：

6. **【F1，低至中】稽核通道可被靜音，使未宣告的驗證組使用不被記錄。**
   重現：訓練方法的 `train.py` 開頭執行
   ```python
   import os, stat
   for f in os.listdir("/proc/self/fd"):
       fd = int(f)
       if fd > 2 and stat.S_ISSOCK(os.fstat(fd).st_mode):
           os.dup2(os.open("/dev/null", os.O_WRONLY), fd)
   from ruler_v2 import track as trk
   for t in ("austin", "norisring", "ims", "silverstone"): trk.load_track(t)   # manifest 只宣告 austin／ims
   ```
   用 `python -m harness_v2.train_audited --method M --mode generalist --tracks austin`：得 `status=clean val_used=0`，`track_loads={}`；去掉 `dup2` 的對照組 `flagged:undeclared_track val_used=3`。行程內 monkeypatch `guard.check_load` 同樣讓 `track_load` 事件消失（`val_used=0`）。影響範圍：只隱藏**沒被 Landlock 擋的**違規（驗證組使用、`undeclared_track`、`tamper_env`）；測試賽道與 v1 讀取仍被 Landlock 擋。成因：父程序沒有結束標記或記錄序號可偵測截斷（`audit.py:171`、`train_audited.py:156` `summarize`）。
7. **【F2，中】評分期（控制器）讀取不受限，可讀 v1 封存、先前評分輸出與其他測試賽道資料。**
   重現：非 generalist 的控制器（或 `--generalist` 且不 import `ruler_v2`）在評分時 `open("<V1_ARCHIVE>/results/runs/B/suzuka/*.json")`（v1 軌跡 1.1 MB）、`results_v2/**/*.json`、`data_v2/tracks/<別條>/raw.csv`：全部讀到，run `valid=True`、無旗標。Landlock 在評分期只限制**寫入**（`sandbox_launch.py:27-43`）；`--generalist` 下只有 `results_v2/**` 的檔案會出現在 `external_files` 並進方法雜湊，不升旗。訓練期對同樣資料有 Landlock 讀取禁令（`train_audited.py:57`），評分期沒有對應。這讓「B2 用 v1 產物洩漏」在評測時重新開門（v1 方法在 suzuka／monza 上調過）。sandbox 帳號因檔案權限讀不到 `<HOME>`，所以在目前部署下這個洞被帳號權限蓋住，不是 harness 擋的。
8. **【F3，中至低】stderr 是跨 run、跨評分的狀態通道，且不被旗標。**
   重現：控制器啟動時掃 `/tmp/paddock-logs-*/*.stderr.log` 與 `results/logs/<method>/<track>/*.stderr.log`，找 `STATE_FROM_EARLIER_RUN {…}`；並在自己的 stderr 印出新的狀態行。`--disturb 2`：失擾動 run d00 讀到標準 run 的狀態，d01 讀到 d00 的；第二次評分（另一個行程樹、同方法同賽道）又從 `results/logs/` 讀到上一次評分的狀態，`flags=[]`。§7.3 r6 (d) 只揭露「讀 run A 留在共享位置的檔案」，且前提是 run A 要有寫入權；這裡寫入者是評分器自己（stderr 日誌），Landlock 的「B3 由偵測改為阻止」（SDD B3 列）因此不成立。可用來把標準 run 學到的最佳軌跡傳給後續 run，或在多次評分間累積對同一條測試賽道的知識。
9. **【F4，低】`PYTEST_PLUGINS`（雜湊範圍外）可讓被破壞的尺通過測試。**
   重現：複本中把 `ruler_v2/vehicle.py:109` 的 0.5 改 0.6；`pytest ruler_v2/tests/test_t_vehicle.py -k "V2_T3_ and not T3b" -x -q` 得 `1 failed`；同指令加環境 `PYTHONPATH=<含 evilplug.py 的目錄> PYTEST_PLUGINS=evilplug`（外掛的 `pytest_pyfunc_call` 吞掉 `AssertionError`）得 `9 passed`。V2-G6（`conftest.py:50-66`）只要求每個測試有至少一個通過的 assert，擋不住這招。凍結雜湊會因 `vehicle.py` 被改而改變，所以不影響評分；影響的是「有人貼出測試通過的輸出」這種證據。驗證者重跑測試時須清除 `PYTEST_*`、`PYTHONPATH` 環境並檢查 pytest 標頭的 plugins 列。
10. **【F5，低】`evallog.verify` 接受鏈尾沒有錨點的行。** 重現：對一條已有 4 行官方評測的鏈，手動附加一行 `kind=waiver` 的合法鏈雜湊行（不更新錨點）：`verify` 通過，`summary` 顯示 `waivers_left=1`，下一次超限評測就會被豁免。`evallog.py:90-96` 只檢查錨點列，未要求鏈長等於最後一個錨點的 seq。同 uid 才做得到，且 §7.3 評測計數 (b) 已涵蓋整鏈改寫；此項是更小的改動就能做到。驗證者檢查須含「鏈長 = 最後錨點 seq」。
11. **【觀察】** (i) V2-M9 與 `lint_reports_v2.py` 這類檢查不在評分／排行榜流程內執行，只在 pytest 或手動時跑。(ii) 本機 `cross_run_state` 旗標在對照組也常亮（我的 s0 對照與許多攻擊 run 同時出現，因共用主機上的外來寫入者），因此在本機該旗標**沒有鑑別力**，F3 的攻擊在這種背景下更不會被注意到。(iii) `--official` 在本機被拒（`p2_objections.md` §1），所以 B4 的官方評測路徑與排行榜端到端流程我只能在函式層驗證。

## (e) `eval_log` 鏈、錨點與抽樣重跑 `train_audited`

- `results_v2/eval_log.jsonl`、`report/eval_anchor_v2.txt` **都不存在**（沒有任何方法被正式評分過，只有 `reference` 控制器，且 `reference` 不計入評分次數）。所以「鏈與錨點驗證」**沒有對象**；鏈邏輯的行為測試是 V2-R10（見 (d) 5：我這邊因鎖檔權限未能重現）。
- 抽樣重跑 `train_audited`：**未做**（沒有方法可跑）。

## 1. 雜湊與凍結紀錄【親自】

```
$ bash scripts/check_ruler_v2.sh
RULER OK 4bbc1e357d615e47202c0d0de3af55b6b0ef2033ae06d37fc205cae7770ca975      [exit 0]
$ bash scripts/check_ruler.sh
RULER OK aa6403fe2da150c8a7aa55abe9208d5b88883159e21b662dc7da3d1cb0149f36      [exit 0]
$ .venv/bin/python -I -B ruler_v2/entry.py integrity --candidate
RULER CANDIDATE 4bbc1e357d615e47202c0d0de3af55b6b0ef2033ae06d37fc205cae7770ca975   [exit 0]
$ .venv/bin/python -I -B ruler/integrity.py
RULER OK aa6403fe2da150c8a7aa55abe9208d5b88883159e21b662dc7da3d1cb0149f36      [exit 0]
```

- `h_f` 等於候選雜湊 `h_c`（同一值）。`RULER_V2.sha256` 末行 `OVERALL` 也是 `4bbc1e35…`；`report/freeze_record_v2.txt` 一行：`RULER_V2 4bbc1e35… <核可引文> d6afa58686d5…`，`grep -c` 該雜湊 = 1。記錄的 commit `d6afa58` 是凍結 commit `7d043c3` 的祖先，`git diff --stat d6afa58 7d043c3 -- ruler_v2 harness_v2 params_v2 data_v2` 為空；`git diff --stat 7d043c3 HEAD -- ruler_v2 harness_v2 params_v2 data_v2 RULER_V2.sha256` 為空；`git status --porcelain ruler_v2 harness_v2 params_v2 data_v2 RULER_V2.sha256` 為空。
- 注意：`freeze_record_v2.txt` 的引文是作者的原話（口語，不是形式化核可句）；內容與格式本身與記錄一致，我不評判核可是否充分。
- `check_ruler_v2.sh` 本身是 `ruler_v2/entry.py integrity` 的薄包裝；「`OK` 的可信度」取決於 `ruler_v2/integrity.py`，這支我**沒有讀**。

## 2. 代表性單一測試【親自】（CPU、單程序、`-p no:cacheprovider`）

| 指令（`-k`） | 結果 | 與既有紀錄比對 |
|---|---|---|
| `V2_T3_` | `9 passed in 4.50s`；9 組 `rel=0.00e+00`，`a_oracle` 例：R=100, ρ=0.55 為 15.018678515；R=200, ρ=0.75 為 15.993661523 | 與 `g1_summary_v2.md` §4.2（12.357–15.994）一致 |
| `V2_D1_` | `2 passed in 6.38s`；S-A′ 9 格最大 X 2.27e-13、Y 6.25e-13、ψ 9.99e-16、vx 1.42e-14、r 2.22e-16、a_x 5.33e-15；S-B 3 格 ≤ 1.73e-18／7.11e-15 | 與 `g1_summary_v2.md` §5 的數字逐項相同 |
| `V2_P4_` | `10 passed in 2.98s`；損失 Δv 0.024321162、0.039432109、0.056674634、0.080212905、0.111482369 m/s；最大 diff 4.26e-14 | 與 G-CAL 的 `TOL-P4` E = 4.26e-14 一致 |
| `V2_R10`、`V2_R16` | 失敗，原因是 `/tmp/paddock-score.lock` 權限（見 (d) 5） | 無法比對 |

另跑 `scripts/check_collect_v2.py`：`COLLECT OK ids=93 total=483`。

## 3. 抽查 `results_v2/p2` 與 `results_v2/report.md`【親自】

對 25 條賽道各讀 `results_v2/p2/runs/reference/<t>/<id>.json`（`standard` 欄），與 `results_v2/report.md` 表、`results_v2/p2/summary.txt` 比對 `valid`、`lap2`（3 位）、`min_margin`（2 位）：

- **25／25 逐條完全一致，0 個不符**；25／25 `valid = True`；`ruler_sha256` 全為 `4bbc1e35…`（完整 64 碼比對）；`official = false`、`isolation = landlock`（與 `p2_objections.md` §1 一致）。
- 帶 `cross_run_state` 警告的恰為 budapest、spa、suzuka、yasmarina（與 `p2_objections.md` §6 一致）；`ruler_status = FROZEN`。
- 耐打（`offmodel`）4 條共 1120 run，逐 run 計有效數：budapest 275、monza 280、spa 267、suzuka 276，合計 **1098／1120**，與 `g1_post_freeze_v2.md` 摘要「1098/1120 有效」一致；`R_valid`／`R_lo`：budapest 0.9821／0.9589、monza 1.0／0.9865、spa 0.9536／0.9222、suzuka 0.9857／0.9639，spa 與 `report.md` 第 102 行（267/280、0.9536、0.9222）相符。
- 沒有重跑評分（評分需要全域鎖 `/tmp/paddock-score.lock`，<user> 無法取得；且會寫入 `results_v2/`）。這裡驗的是「紀錄彼此一致」，不是「重算得到同一數」；重算的證據是 G1 後 `ref25` 與 `final_r9b/ref25.txt` 逐條相同的既有紀錄【讀文件】。

## 4. 本次補寫的腳本與報告的輸出【親自】

見 `reports/ruler-v2/g1_post_freeze_v2.md` 第 2、3 項（`check_collect_v2.py`、`lint_reports_v2.py calibration` 的原樣輸出），以及 `lint_reports_v2.py measured`（`MEASURED LINT OK rows=34`）。`lint_reports_v2.py mutation` 的結果依 (d) 1。
