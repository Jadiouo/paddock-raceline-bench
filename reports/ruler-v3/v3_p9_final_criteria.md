# P9 最終重跑的事前登錄判準（第 5 輪修訂；在任何新量測之前寫定，與腳本同一個 commit；commit 後不改）

適用腳本：`scripts/v3/p9_final_rerun.sh`（與本檔同一個 commit P；腳本開跑前驗自己的 `git hash-object` 等於 `HEAD:scripts/v3/p9_final_rerun.sh`，本檔同理，summary 印出 HEAD、兩個 blob）。
背景與診斷：2026-11-05 的重跑作廢（file mode 被 chmod 改動使 RULER MODIFIED、tests_v3 的 NUMBA_CACHE_DIR 不合規、st_v3mut 的 rc 被覆蓋；見 `.scratch/p9_diag/report.md`）。紅方審查（`.scratch/p9_diag/redteam.md`、`redteam2.md`）M1–M10 與 N1 採納；第 4 輪（`.scratch/p9_diag/fix_round4.md`）補上「主機雜訊造成的假擊殺」與「s4retry 等不到安靜」兩點。第 5 輪（紅方第 4 輪審查 `.scratch/p9_diag/redteam4.md`，修改說明 `.scratch/p9_diag/fix_round5.md`）：私有 mount namespace（M2，作者 2026-11-06 選修法 A）、可信擊殺要在新的變異樹上重現（M1）、開跑前拒絕會重跑已完成階段的 STAGES（M3），並把第 5 節的揭露補齊。本檔把修正後的判準事前登錄。
依據：`reports/ruler-v3/v3_p8_report.md` 第 8 節 (a)-11、(b)-4、(b)-5；先例 `reports/ruler-v2/mutation_v2_1.md`、`reports/ruler-v2/pytest_v2_1.md`、`reports/ruler-v3/v3_p8_tol_s_abs_prereg.md`。

**登錄後若看了結果才想改任何一條：必須新增 commit，並整輪重跑；不得在原結果上追認。**

## 1. 受測物與帳號

1. 受測的樹是 `git archive FROZEN`，`FROZEN = 0d448d160dac8afa4a375391f75e7e029fd426a6`（`RULER_V3.sha256 a43491db…bdbe9a`，`RULER_V2.sha256 8e99db80…c7440`）。腳本與本檔在雜湊範圍之外，是 FROZEN 的子 commit P。**判定用的變異 runner（`scripts/v3/run_mutants_v2set.py`）來自子 commit P，不是 FROZEN**：FROZEN 的版本沒有 `repro`，無法做可信擊殺的重現。腳本每次啟動都把 HEAD 的 blob 裝到 `/tmp/v3final_aux/p9_runner.py` 供 paddock 使用，<user> 直接用 worktree 的同一個檔；受測樹 `/tmp/v3final` 不被改動。與 FROZEN 版的差異只有三項：加入 `repro` 模式、每次寫 junit 前先刪舊檔、抽出 `mutant_tasks`（`git diff` 實測）。
2. 開跑前檢查（任一不成立就不跑）：FROZEN 是 HEAD 的祖先；HEAD 與 FROZEN 在 `ruler_v3 params_v3 data_v3 harness_v3 ruler_v2 RULER_V3.sha256 RULER_V2.sha256 report/freeze_record_v3.txt` 沒有差異；腳本、本檔與 runner 的 blob 等於 HEAD 的 blob（blob 寫入 `SELF.txt` 與 summary）。
3. 主sandbox 帳號（v2 先例），序列化的 confirm，樹的頂層目錄 700，**不改任何檔案 mode**（mode 是雜湊的一部分）。
4. 需要讀 `<HOME>` 的格子與變異（`V1_ARCHIVE`，paddock 讀不到，v2.1 同樣 4 格 PermissionError）改用 `<user>` 帳號，在 <user> 擁有的 `git archive FROZEN` 副本上重跑，副本必須先是 `RULER OK a43491db…`。這一條只適用於下列 ENV_CELLS 與 lexmut，其他一律不放行。
5. 執行時所有重工作都在 root 的 systemd scope 內（`MemoryMax=12G`、無 swap）、`nice 10`、單一階段上限 `STAGE_TIMEOUT`（`timeout` 後接 `setsid --wait`，指令沒有控制終端，在跑的 tmux pane 按鍵不會讓 sudo 停住；代價：Ctrl-C 與關閉終端的 SIGHUP 也到不了測試，要中止請先結束腳本，再用 `sudo systemctl list-units --type=scope` 找 `run-*.scope` 後 stop）。日誌、rc、summary、判定程式放 root 擁有的 `/tmp/v3final_root`（700）；paddock 只寫 `_out/` 下的 junit 與 json，判定時以不跟隨 symlink 的方式讀取。
6. **私有 mount namespace（第 5 輪，M2 修法 A）**：paddock 與 <user> 的每一次執行（`PX`、`LX`、`LC` 與候選副本雜湊檢查，凡經 `RUNAS` 者）都先進入新的 mount namespace（`unshare --mount --propagation private`，在 systemd scope 的記憶體上限、`nice`、`timeout` 之內），其中 `/tmp`、`/var/tmp`、`/dev/shm` 是本次呼叫專用的全新 tmpfs（`ISO_TMPFS_SIZE`，預設 2g，操作參數）；本輪自己的目錄（受測樹 `/tmp/v3final`、`/tmp/v3final_aux`、`/tmp/v3final_tmp`、`/tmp/v3final_lextmp`，以及放在 `/tmp` 下的 python venv）用 bind mount 放回**原路徑**，所以階段之間的狀態（受測樹、候選副本、NUMBA 快取）與 `tests_v3` 要求的 `<gettempdir>/paddock-numba-*` 都不變；root 的 `/tmp/v3final_root` 不放回，測試看不到。外部程式的寫入進不來，本輪的寫入也出不去。**fail-closed**：隔離沒建立或任一檢查不過，`setup.sh` 以 97 結束、指令根本不啟動，`RUNAS` 也不會退回無隔離執行；沒有任何關閉隔離的開關。每次呼叫在 namespace 內檢查：主機上預先放的標記檔（`/tmp`、`/var/tmp`、`/dev/shm` 各一個）看不到（並先經由主機端的握把確認它們確實存在，否則檢查不算數）、三個目錄是私有 tmpfs、整棵掛載樹沒有 shared／slave 傳播；結果寫入 `iso.log`，每個階段與開跑前的自我測試（namespace 內寫的檔在主機看不到）摘要寫入 timeline。不在 `RUNAS` 內的只有不跑測試的操作（解壓、`git archive`、複製、`check_ruler` 的雜湊檢查在 <user> 樹上）。

## 2. 集中參數（改動只改腳本頂部這一區，並同步改本節；判準檔與腳本一起 commit）

| 參數 | 值 | 意義 |
|---|---|---|
| `FROZEN` | `0d448d160dac8afa4a375391f75e7e029fd426a6` | 受測 commit |
| `EXPECT_SUITE` / `EXPECT_TV3` | 531 / 315 | 全套格數 / tests_v3 格數 |
| `EXPECT_V3MUT` / `ALLOW_V3_SURVIVORS` | 94 / `M40` | v3 專屬變異數 / 允許存活者（已證明等價，`reports/ruler-v3/v3_mutation_p2.md`、`v3_p8_report.md` 3.2）|
| `EXPECT_V2MUT_MIN` | 149 | v2 變異集至少 149 次（135 + 14；MU48b 排除）|
| `JOBS` / `CONFIRM_JOBS` / `LEXMUT_JOBS` | **1** / **1** / 1 | v2 變異並行度固定為 1（序列）/ confirm 固定序列 / <user> 變異序列。理由：並行時兄弟 worker 會寫 /tmp，讓只靠 V2-S4 擊殺的 MU71／MU75／MU79 在變異樹上因外來寫入失敗，而乾淨副本序列重跑通過，變成假的「可信擊殺」；先例 V2-R10／R13／R12／R8 也只在並行時失敗（`mutation_v2_1.md`）。v3 專屬變異（`run_mutants.py`）本來就是序列。 |
| `LOAD_MAX` / `QUIET_MAX_MIN` | 2 / 60 | 1 分鐘 load 低於 2 才量牆鐘與重跑 S4（先例 `v3_p8_tol_s_abs_prereg.md`）；最多等 60 分鐘。**只有 `wall` 與 `s4retry` 兩個階段看 load**；牆鐘本身的量測條件（只量一次、load < 2）沒有放寬 |
| `S4_MAX_RETRY` | 2 | V2-S4 格子最多重跑 2 次；**跨多次執行累計**（`s4retry` 前次 rc=7 後補跑，已開始的嘗試都計入，總數不得超過 2）|
| `FOREIGN_PATHS` | `/dev/shm/torch_*`、`/tmp/.com.google.Chrome*` | 唯一可放行 V2-S4 失敗的外來路徑（fnmatch）|
| `ENV_CELLS` | `test_V2_R2_canary_methods_status_codes_and_board_disclosure`、`test_V2_R1_api_guard_phase_seal_open_hash_and_hook_integrity[api_guard]`、`…[landlock_train_read]`、`test_V2_S9_results_dir_and_v1_archive` | 需要讀 `<HOME>` 的 4 格（與 v2.1 相同）|
| `REQUIRED_STAGES` | `tests_v3 suite wall v3mut cand v2mut confirm lexmut lexcells s4retry check` | M3：缺任何一個就不是 VALID |
| `STAGE_TIMEOUT` | 6h | 單一階段逾時視為失敗（rc 124）|

任何上列參數被環境變數改成非預設值，summary 判 INVALID。

另有兩個固定在判定程式（`p9lib.py`，不是參數、不能用環境變數改）的東西：樣式 `TIMEOUT_RE = TimeoutExpired|timed out after|timeout_step|timeout_total`（第 3 節第 9 點），以及重現比對的遮罩 `pmask`（路徑與 `0x…` 位址換成佔位符，數字換成 `#`、長十六進位換成 `<hex>`，空白正規化；第 3 節第 9 點的「訊息相同」就是遮罩後相同）。隔離沒有參數：不能關。

## 3. RESULT: VALID 的完整定義（全部成立才是 VALID）

1. **必要階段**：`REQUIRED_STAGES` 每一個都已完成，且 rc 檔屬於同一個 HEAD 與同一份腳本（缺任何一個，或來自別的 HEAD／腳本，印 `RESULT: PARTIAL`，不得印 VALID）。
2. **前置檢查**：跑任何階段之前，v3 與 v2 的 `check_ruler` 皆為 `RULER OK` 且雜湊等於上表值；`bit-identity` 環境（`params_v3/ENV_BITIDENT.json`：CPU 型號、numba、llvmlite、numpy）與 paddock 的 python 相符（`integrity.bitident_status()` 為真）。不符則整輪不跑（INVALID，原因寫明）。跑完後 post-run 的兩個檢查也必須是原雜湊（`check` 可以重跑，因為它什麼都不量；但先前一次若不是 `RULER OK`，那份結果保留在 `check_ruler.fail.log`，之後的 OK 不會洗掉它，summary 判 INVALID）。**隔離（第 5 輪）**：在任何階段之前建立並驗證私有 mount namespace（第 1 節第 6 點）：標記檔看不到、三個目錄是私有 tmpfs、傳播 private、namespace 內寫的檔主機看不到；任一不成立整輪不跑（INVALID，無退路）。之後 `iso.log` 不得有任何 `ISO_FAIL`，且至少一筆 `ISO_OK`（沒有紀錄＝沒有證據＝INVALID）。
3. **tests_v3**：恰好 315 格、全過、pytest 有最終摘要行。
4. **全套 531 格**：恰好 531 格。每一格必須「通過」，或屬於下列兩種放行之一（放行都標在 RESULT 行，例如 `VALID (3 notes)`）：
   - **ENV_CELLS 放行**：該格列在 `ENV_CELLS`，sandbox 帳號失敗，main 帳號在 `RULER OK` 的 <user> 副本上通過。**不要求 paddock 失敗的原因是 `PermissionError`**（程式只比對格名與 <user> 是否通過，不讀 paddock 的失敗訊息）；也就是說，這 4 格若在 paddock 因別的原因失敗，只要 <user> 通過就放行。這是第 5 節第 9 點揭露的放寬範圍。
   - **S4 外來寫入放行（M5；第 5 輪起是第二道防線）**：有私有 namespace 之後，外來路徑原則上不會再出現在 V2-S4 的快照，此放行與 `s4retry` 為留著備用而保留，不是主要手段。僅限 `test_V2_S4_controller_isolation[...]`。放行的條件全部成立：(a) 套件中的失敗訊息（遮罩後）是 `AssertionError`，且訊息裡列出的**每一個**路徑都符合 `FOREIGN_PATHS`，至少一個路徑；(b) 重跑（paddock，負載閘門通過後，最多 `S4_MAX_RETRY` 次）通過；(c) 每次重跑若再失敗，其訊息也必須全是外來路徑，否則停止並判 INVALID。理由不是路徑（或訊息無法解析、長度達 1000 字元疑似被截斷）一律判 INVALID，不放行。判定讀的是遮罩後、最長 1000 字元的訊息（僅 root 可讀、不公開）；summary 顯示仍是遮罩後 160 字元。
   - 其餘任何未通過的格子：INVALID。pytest 的 rc 在有失敗格時必須是 1，其他 rc 視為崩潰。
5. **牆鐘（TOL-S-\*）**：`scripts/v3/gcal_walltime.py … 5` **只量一次**，在 1 分鐘 load 低於 `LOAD_MAX` 之後才量；四個規則值（SDD_v2 §T.0.9）皆 ≤ 現值（`TOL_S_RATIO 4.0`、`TOL_S_ABS 0.5`、`TOL_S_CL 10.0`、`TOL_S_COLD 20.0`）。等 `QUIET_MAX_MIN` 分鐘仍不安靜：**不量測、不硬量**，判 INVALID（可事後單獨 `STAGES=wall` 補量，僅限前次 rc=7（負載閘門未過、什麼都沒量）的情況，仍算同一輪）。**量測一旦開始就不得重量**：timeline 已有 `QUIET ok before wall`（閘門已過、量測已開始）卻沒有 `END wall`（中途中止），不能再跑 `wall`，這一輪無法完成，須整輪重跑；只有在還等閘門時中止（`BEGIN wall` 之後沒有 `QUIET ok`）才可重來。不因結果不好而重量，不放寬容差。
6. **v3 專屬變異**：結果恰好 94 筆；存活者只可能是 `M40`；沒有 `ERROR`；每個 KILLED 的最後一行必須是 pytest 摘要 `N failed…`（否則視為「只是 rc 非 0」，OOM／磁碟／環境壞掉也會如此，判 INVALID；若最後一行是 stderr 蓋掉但仍含 failed 字樣，記為 note 交人判斷）；階段結尾再跑一次 baseline（未突變副本）必須 rc 0。
7. **v2 變異集**：至少 149 次，**每一次**狀態皆為 `failed`（殺手格在變異樹上失敗）。
8. **confirm（M2、M4）**：對每個在變異樹上失敗的格子，在乾淨副本（無 `RULER_V3.sha256` 的候選副本，雜湊必須是 `RULER CANDIDATE a43491db…`）序列重跑。每個 confirm 群組的狀態必須是 `passed` 或 `failed`，跑的格數必須等於應跑的格數（群組崩潰、被 OOM 砍、節點 ID 對不上、無 junit 都判 INVALID）。
9. **可信擊殺**：一個變異算被殺死，當且僅當它的某個失敗格 (i) 在乾淨副本上通過，且 (ii) 失敗原因不是主機雜訊。判定讀的是該格在變異樹上的 junit 訊息（遮罩後、最長 1000 字元，不開 symlink）；(iii)（第 5 輪，M1）**在新的變異樹上重現**：乾淨副本通過之後，同一格回到一棵全新的同一變異樹（`run_mutants_v2set.py repro`，只跑這些格）重跑一次，必須再失敗，且遮罩路徑後的訊息與第一次相同。下列失敗格**不算**可信擊殺的依據：
   - **外來寫入**：`test_V2_S4_*` 格，訊息是 `AssertionError`、列出的每個路徑都符合 `FOREIGN_PATHS`、至少一個路徑、未被截斷（與第 4 點的 S4 放行同一條件 `foreign_ok`）。訊息另有任何不符外來清單的路徑，不屬此類，照常計入。
   - **逾時**：訊息含 `TIMEOUT_RE` 的樣式（子行程逾時、迴圈單步逾時 `timeout_step`、總逾時 `timeout_total`）。
   - **原因無法驗證**：該格的 junit 不存在、不可讀（含 symlink）或沒有該格的原因行。
   - **沒有重現**（`norepro`，第 5 輪）：重跑時該格通過、重跑沒有產生 junit（崩潰、被殺、沒跑）、或再失敗但遮罩後的訊息不同。真正的殺手是確定性的，一次性的外來寫入或瞬間負載幾乎不會連中兩次。
   一個變異的失敗格全是上述四類（或在乾淨副本也失敗）時，它沒有可信擊殺，稱為 lost（例如殺手只有 R1／R2／R8，而第一個失敗格是需要讀 `<HOME>` 的環境格；或殺手格被外來寫入擋在 `-x` 之前，真正的殺手格根本沒跑到）。
10. **lexmut（M1）**：每個 lost 變異改以 main 帳號在 <user> 擁有的候選副本（同樣無 `RULER_V3.sha256`、雜湊必須是 `RULER CANDIDATE a43491db…`）序列重跑，並序列 confirm。該變異的可信擊殺必須成立：**<user> 變異樹上某格失敗，且 <user> 乾淨副本上同一格通過**（<user> 的 confirm 同樣套用第 8 點的格數與狀態檢查）。**可信擊殺的定義同第 9 點**：<user> 變異樹上失敗格的原因若是外來寫入、逾時或無法驗證，一樣不算（讀原因在刪除 raw 目錄之前完成）；<user> 的 confirm 之後同樣在 <user> 的新變異樹上跑一次 `repro`，**<user> 的擊殺不重現就不算**，該變異無可信擊殺，整輪 INVALID。lost 變異有任何一個沒有可信擊殺：INVALID。只有 lost 的變異改用 <user>，其餘維持 paddock。<user> 重跑成功的變異以 note 記錄，**分開列兩種原因**：「需要讀 `<HOME>`」（所有失敗格在 paddock 乾淨副本也失敗）與「主機雜訊或沒有重現」（paddock 的擊殺是外來／逾時／無法驗證／沒重現，note 內列出每個變異的類別）。
11. **summary 內容**：只有計數、格子名稱、遮罩過的原因；不含任何測試組賽道的成績數值。

## 4. 結果標籤

- 階段重跑：同一輪內，已有完成紀錄（timeline 有 END）的階段再次執行，會蓋掉前次 rc，summary 判 INVALID（原因寫明，須整輪重跑）。**第 5 輪起，腳本在開跑前就用同一條規則掃 timeline：`STAGES` 含會被判 run-again 的階段（或同一階段列兩次），或 `rc.*` 屬於別的 HEAD／腳本，立刻拒絕執行（exit 5，不跑任何東西），並印出尚未完成的階段清單與 `FORCE=1` 用法；新 commit 後必須 `FORCE=1`，開新的一輪。**放行：`wall` 前次 rc=7；`s4retry` 前次 rc=7（第 4 輪新增，見第 5 節第 5 點）；`check`（什麼都不量，可重跑；自動在晚到的 `wall`／`s4retry` 補跑之後再驗一次，第 5 節第 11 點）；前次只有 BEGIN 沒有 END（中途中止）的階段，**但 `wall` 若量測已開始（見第 3 節第 5 點）不放行**。`s4retry` 補跑時，已開始的嘗試（含前次執行、含中止的）都計入 `S4_MAX_RETRY`；用完就不再跑，summary 另檢查已判定的嘗試數不超過上限。其他階段（含 `s4retry` 前次已正常完成，即 rc 為 0 或 1）再跑一律 INVALID。
- `RESULT: VALID`／`RESULT: VALID (n notes)`：第 3 節全部成立（n = 放行與 <user> 補跑的筆數）。
- `RESULT: INVALID`：第 3 節有任一條不成立；逐條列出原因。**不得放寬容差、不得把 INVALID 解讀成通過。**INVALID 後怎麼辦由作者決定：(a) 原因指向雜湊範圍內的檔案或規則 → 回到凍結流程；(b) 純主機因素（負載、OOM）→ 新 commit 後整輪重跑。
- `RESULT: PARTIAL`：必要階段沒跑完或來自別的 HEAD／腳本。
- `RESULT: INCOMPLETE`：記憶體不足 30 分鐘而提前停止（腳本印出算好的剩餘階段 `STAGES="…"` 接續；不要抄舊範例）。
- `SMOKE: OK|FAIL <原因>`：煙霧測試（`STAGES=smoke`）只做 prep、前置檢查、**私有 namespace 的建立與驗證**、bit-identity、paddock 序列跑 V2-R8 群組於乾淨候選副本、**在 namespace 內** paddock 跑 `V2-S4[controller_isolation]` 與 `V2-S4[landlock_write]` 兩格（兩格都必須通過；第 5 輪起外來路徑失敗**不再**是 NOTE，而是 FAIL）、V2-S4 快照探針（在三個私有目錄寫檔，快照必須看到 3/3，且不含主機標記檔）、一個只有 V2-S4 殺得死的既有變異 MU75 在 namespace 內走完 變異→乾淨副本→新變異樹重現 的全鏈必須是可信擊殺（證明 V2-S4 沒有因為隔離而看不到東西）、<user> 路徑的副本與雜湊檢查、持久化。namespace 沒建立、標記檔看得到、任一格不過、探針看不到、MU75 不是可信擊殺：一律 `SMOKE: FAIL`。**絕不印 RESULT:，不構成任何驗收證據**。

## 5. 事前揭露：哪些規則是看到舊結果之後才訂的

誠實起見，下列規則都是看到 2026-11-05／11-06 的失敗現象與紅方審查之後才寫成事前登錄的。分類：**放寬**＝第 1、5、7、9、11 點；**收緊**＝第 6 點（含第 5 輪的「要重現」）；**例外範圍擴大**＝第 8 點（<user> 例外）；**環境改變**＝第 10、12 點；**先例的明文化**＝只有第 3、4 點；第 2 點**不是**先例的明文化，是對 (b)-4 的偏離（作者知情後選擇）。（第 4 輪的導言寫「第 2–4 點為先例的明文化」，與第 2 點自己的內容矛盾，已改正。）

1. **S4 外來寫入放行（第 3 節第 4 點；放寬）**：舊現象（main 帳號、負載高）是 `/dev/shm/torch_*` 與 Chrome 的暫存檔出現在 V2-S4 比對的目錄。放行條件限定在這兩類路徑，其他路徑一律不放行。相對於 P8 的「全部通過」**是放寬**；作者已於 2026-11-06 知情後選擇此做法（對應 `v3_p8_report.md` (a)-11「接受此格主機相依性並記錄」，完整引用見第 7 點）。第 5 輪起有私有 namespace，此放行為第二道防線。
2. **ENV_CELLS 與 lexmut 用 main 帳號（偏離 (b)-4）**：v2.1 先例是 4 格以 <user> 補跑；變異集的 <user> 補跑**沒有**先例的明文（`mutation_v2_1.md` 寫變異集的執行帳號是 <user>，`v3_p8_report.md` (b)-4 寫 paddock）。本輪採「只有 lost 的變異改用 <user>」；替代方案「整個變異集都用 <user>」更簡單但與 (b)-4 不符。**已決定**：作者於 2026-11-06 選擇「只有 lost 的變異改用 <user>」，這是對 (b)-4 清單的例外偏離，由作者知情後選擇。這個例外的範圍後來被擴大，見第 8 點。
3. **confirm 固定序列**：先例 `mutation_v2_1.md`。
4. **負載閘門 `LOAD_MAX = 2`**：先例 `v3_p8_tol_s_abs_prereg.md` 的 `< 2`。
5. **`s4retry` 前次 rc=7 可補跑（第 4 輪；放寬）**：先前版本只放行 `wall` 前次 rc=7，`s4retry` 等不到安靜就只能整輪重跑。作者 2026-11-06 表示機器不可能一直保持安靜，所以改為 `s4retry` 前次 rc=7（負載閘門未過、該次嘗試沒有跑）也可補跑。限制：總嘗試次數不因補跑超過 `S4_MAX_RETRY`（已跑過的嘗試要計入，跨執行累計）；`LOAD_MAX` 與牆鐘的量測條件不變；`wall` 與 `s4retry` 之外沒有任何階段因此多一次機會。
6. **可信擊殺要求原因不是主機雜訊，且要重現（第 4 輪起；收緊）**：先前版本只看「變異樹失敗、乾淨副本通過」。現象與依據：V2-S4 比對 `/dev/shm`、`/tmp` 等目錄（`test_s_runtime.py` 284–285 行），別的程式寫入會讓它在變異樹失敗，乾淨副本重跑若沒碰上就通過，被算成可信擊殺；`run_mutants_v2set.py` 用 `-x` 且只記格名不記原因，所以外來失敗還會擋住真正的殺手格。第 4 輪加上「看原因」；紅方第 4 輪（M1）實測看原因擋不住這台主機的雜訊（不在清單的外來路徑、沒有訊息的斷言、被殺的子行程等都會被當成真原因），所以第 5 輪再加上「同一格在新的變異樹上重現，訊息遮罩後相同」。方向是更嚴；代價是主機吵時有變異會落到 lexmut，lexmut 仍遇到同類原因或不重現則 INVALID（須整輪重跑）。
7. **不再要求安靜時段（相對 P8 (a)-11 的偏離；放寬）**：`v3_p8_report.md` 第 106 行 (a)-11 的完整原文是：「**V2-S4 主機相依性**（共用主機上 foreign writers／systemd scope 使該格不穩）。建議：凍結後的全套重跑在 sandbox 帳號安靜時段執行（見 (b)-4），接受此格的主機相依性並記錄。」前幾版的第 5 節只引了「接受此格主機相依性並記錄」，**省略了同一句前半的「在 sandbox 帳號安靜時段執行」**。本輪不再要求安靜時段：作者 2026-11-06 表示機器不可能一直保持安靜，並明確選擇私有 /tmp 與 /dev/shm（修法 A）取代之，所以這**不被視為對 (a)-11 的遵守**，而是作者知情後選擇的偏離。現況：只有 `wall` 與 `s4retry` 還要等 load 低於 `LOAD_MAX`；其他階段只看記憶體。私有 namespace 取代的只是對 /tmp、/var/tmp、/dev/shm 外來寫入的防護，不取代 CPU 與記憶體上的安靜（見 5b）。
8. **lost 的定義擴大＝<user> 例外的擴大（第 4、5 輪；範圍擴大）**：第 2 點作者選擇的是「只有 lost 的變異改用 <user>」，當時的 lost 指**殺手格在 paddock 的乾淨副本也失敗**，也就是需要讀 `<HOME>` 的格子。第 4 輪起 lost 還包含「失敗原因是主機雜訊或無法驗證」，第 5 輪再加上「沒有在新變異樹上重現」。因此現在改用 <user> 的變異不只是需要 `<HOME>` 的那些。**文件中找不到作者對這個擴大的明確選擇紀錄**；本節把它明文列為對同一例外的擴大。緩解：<user> 的擊殺套同一條嚴格規則（看原因、要重現），仍不成立則 INVALID；summary 的 note 分開列兩種原因（需要 `<HOME>` ／ 主機雜訊或沒重現）。
9. **ENV_CELLS 放行不要求原因是 `PermissionError`（放寬範圍的揭露）**：第 3 節第 4 點的 ENV_CELLS 放行只比對格名與 <user> 是否通過，不讀 paddock 的失敗訊息；v2.1 先例的 4 格確實是 `PermissionError`，但程式不檢查。紅方第 2 輪建議 2 要求揭露，至第 4 輪仍未做，此處補上。
10. **私有 mount namespace（第 5 輪；環境改變，不是放寬也不是收緊）**：P8 與 v2 先例的全套都在共用的 `/tmp`、`/dev/shm` 上跑；本輪每一次執行都在私有 tmpfs 上跑（第 1 節第 6 點）。影響：(a) 外來寫入看不到，這正是目的；(b) `/tmp`、`/var/tmp`、`/dev/shm` 是容量有限的 tmpfs（預設各 2g；推論：佔用算在 systemd scope 的 12G 記憶體上限內，且 `MemorySwapMax=0` 不能換出）；(c) **評分器的全域鎖檔 `/tmp/paddock-score.lock` 每次呼叫私有**：本輪的評分不與主機上其他 session 的評分互相序列化，也不會被它們卡住（讀碼：`score.py` 314–392 行先以不帶 `O_CREAT` 開啟，不存在時 `O_EXCL` 建立並設 0666；`test_s_runtime.py` 512–522 行只要求鎖檔被評分器建立、對控制器寫入開啟 `EACCES`，沒有任何測試依賴主機上既有的鎖檔；本輪的一次呼叫內，評分仍是序列的）；(d) 行程表、CPU、記憶體不隔離。(e) 這條在 root 路徑**尚未實測**（寫修改時只有墊片乾跑），煙霧測試是第一次實測。
11. **`check` 可重跑與自動再驗（第 5 輪；放寬極小）**：`wall`／`s4retry` 補跑發生在第一次 `check` 之後時，原本的 post-run 檢查沒涵蓋它們，而再跑 `check` 又被判 INVALID。現在 `check`（它不量測）可以重跑，晚到的 `wall`／`s4retry` 補跑之後腳本會自動再跑一次；先前一次若不是 `RULER OK`，那份結果保留在 `check_ruler.fail.log`，summary 判 INVALID，後來的 OK 不會洗掉它。
12. **變異 runner 取自子 commit，不是 FROZEN（第 6 輪；環境改變，不是放寬）**：第 1 節第 1、2 點。FROZEN 裡的 runner 沒有 `repro`（實測：`invalid choice: 'repro'`，rc=2），照原樣跑 smoke 必定 FAIL。現在判定用的 runner 是 HEAD 的 blob，與 FROZEN 版的差異只有 `repro`、刪舊 junit、抽出 `mutant_tasks`；它不在雜湊範圍內，受測樹的雜湊不受影響。runner 的 blob 由 `selfcheck` 比對 HEAD，不符就拒跑。paddock 對 `/tmp/v3final_aux` 有寫入權，理論上能在兩次安裝之間替換該檔，這與 `$AUX/cand` 同級，本輪沒有額外防護。

## 5b. 已知限制與殘留風險（第 4 輪登記、第 5 輪改寫；不是放行條件，只是說明做不到的事。**不得讀成「主機雜訊的問題已解決」**）

私有 namespace 擋掉的只有「別的程式寫進 `/tmp`、`/var/tmp`、`/dev/shm`」這一類。下列都沒有擋住：

1. **CPU、記憶體壓力造成的逾時與不穩**：別的專案同時訓練會讓測試變慢，造成 `TimeoutExpired`、迴圈單步逾時（`loop.py` 的 `STEP_TIMEOUT_S = 1.0`）、`wait_for` 逾時等。隔離不涵蓋這一類。對策只有三層，都不完整：`TIMEOUT_RE` 能認出訊息裡看得到的逾時並降成 lost；重現要求讓一次性的逾時不成為擊殺依據；`wall` 與 `s4retry` 的 load 閘門。殘留：(a) 逾時若沒出現在失敗訊息第一行（`test_n_v21.py` 116–123 行 `wait_for` 逾時回傳 `None`；`test_s_runtime.py` 414、432 行的斷言沒有訊息）看不出來；(b) 持續的高負載可能讓同一格連續兩次都逾時、訊息又相同，仍被當成可信擊殺（假擊殺，推論）；(c) 反方向，變異本身造成的真實逾時會被降成 lost，lexmut 仍如此則 INVALID。
2. **行程表不隔離**：`V2-S4[residue]` 與 `seccomp_scoring` 看的是主機的行程與 systemd；別的專案若有命令列像 `methods_v2/*/policy.py` 的行程，仍可能干擾（推論，未見實例）。P8 第 29 行記的「新的 systemd 暫態 scope」雜訊：紅方第 4 輪實測 RUNAS 的環境沒有 `XDG_RUNTIME_DIR`、該分支被跳過，所以多半不適用（`env -i` 實測；sudo 路徑讀碼），但隔離本身並不涵蓋它。
3. **真實家目錄與其他路徑**：V2-S4 的快照另含真實家目錄（測試用假家目錄，`PADDOCK_SNAPSHOT_HOME`）；不在這三個目錄也不在家目錄的路徑不在快照範圍，隔離也不管。
4. **重現只能分辨一次性的雜訊**：持續存在的外來原因（兩次都在）擋不住。隔離之後 /tmp 類的外來原因本來就看不到，所以主要殘留是第 1 點。
5. **隔離的驗證有限**：標記檔檢查證明「主機上那一刻已存在的檔案」在 namespace 內看不到，並以主機端握把確認標記檔確實存在、以自我測試確認 namespace 內寫的檔主機看不到；「之後主機才寫入的檔」看不到是 mount namespace 的性質（推論），沒有逐一驗證。**root 路徑尚未實測**，煙霧測試是第一次（見第 5 節第 10 點）。
6. **S4 的偵測力在隔離內仍成立是推論加煙霧測試**：評分器與受測程式在同一個 namespace 內，快照與寫入看到的是同一組私有目錄，所以受測程式自己的外洩寫入仍會被比對出來（讀碼：`snapshot.py` 的 `ROOTS_FLAT`、`take`）；煙霧測試用快照探針與既有變異 MU75 實際驗證，但只涵蓋這兩項。
7. **只認得訊息裡看得到的原因**（原第 1、2 點）：S4 的外來寫入只認有列出路徑的訊息（`test_s_runtime.py` 285、417 行有列出數量上限 `[:8]`、`[:6]`）；沒有路徑的斷言不屬此類。
8. **方向保守**：變異本身造成的真實逾時或掛住（訊息也含 `TimeoutExpired`）會被當成主機雜訊而降成 lost；若 lexmut 的結果仍是逾時，就判 INVALID，即使變異其實是真的被殺。訊息碰巧含有 `timeout_step` 字樣的真失敗（例如 `test_V2_V10` 的 `(mode, reason)` 元組）同樣被降級。這是寧可誤判 INVALID 也不放行的取捨。
9. 還沒有證據顯示 V2-R10／R12／R13／R8、V2-S1 在並行時的失敗（`mutation_v2_1.md` 第 8 行、`v3_p8_report.md` 第 30 行）是哪一類原因；`JOBS=1` 是對它們的唯一防線，找不到它們的原因文字。

## 6. 時間與資源（非判準，僅供安排；數字是推論，不是實測）

- **典型總時間約 4.2–6.5 小時**。算法（推論）：舊跑不含 v3 變異 1 小時 15 分；v3 變異 94 個每個至多約 66 秒；v2 變異序列化比並行（舊跑 jobs 2 約 22 分鐘）約多 20–25 分鐘；confirm 序列化約增加 15 分鐘；lexmut 視 lost 數量再加 20–50 分鐘（第 5 輪起 lost 可能更多）；**第 5 輪新增**：重現（`repro`）要在新的變異樹上重跑每個殺手格，約 +15–30 分鐘（paddock），lexmut 的重現約 +2–10 分鐘；namespace 每次呼叫的建立成本預期可忽略（秒以下，推論）。原來的 3.9–6.0 小時因此上調。
- **等待時間（最壞情況，不含在上面）**：負載等待——`wall` 最多 `QUIET_MAX_MIN` = 60 分鐘，`s4retry` 的每一次嘗試各最多 60 分鐘（`S4_MAX_RETRY` = 2，共 120 分鐘），所以負載等待最多 **180 分鐘**（先前版本只寫「最多 60 分鐘」，不實）。記憶體等待——每個階段開始前（`s4retry` 的每次嘗試前也要）最多 30 分鐘，不夠就停下來（`RESULT: INCOMPLETE`），這個等待不計入任何預算。
- 主機不必安靜：其他 session 與別的專案的訓練可以同時在跑（第 5 節第 7 點）。只有 `wall`、`s4retry` 兩個階段要等 1 分鐘 load 低於 `LOAD_MAX`（等不到 rc=7，可事後補跑，`s4retry` 的總嘗試次數仍受 `S4_MAX_RETRY` 限制）；其他每個階段開始前要 available 記憶體 ≥ 8 GB。**新 commit 之後必須 `FORCE=1`**；中止後接續請照腳本印出的 `STAGES="…"` 那一行。建議在 tmux 裡跑；煙霧測試約 13–22 分鐘（推論：舊的 7–14 分鐘 + 兩格 S4 + 快照探針 + MU75 全鏈約 6–8 分鐘）。
