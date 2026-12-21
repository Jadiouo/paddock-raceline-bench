# R-G2 補充實驗：老師示範擴到 254 條（V254、V254-hp）

不涉及測試組（suzuka、monza、spa、budapest）：未讀、未評、未上傳；訓練名單與輸出已 grep，皆為零。驗證組 B 的參考圈時只用來報告差距，沒有用在選型或訓練。但驗證賽道本身有用在選檢查點：`--select alone` 是在 val4 那 4 條賽道上選檢查點（val_used 評估 9 次、跑 108 次，見 `methods/G/train.py`）。所以 val4 的成績是在「用 val4 選出來的檢查點」上量的，偏樂觀，等於是上界；目標 (a) 未達成的結論不受影響。尺（ruler_v2）、params_v2、data_v2、harness_v2 未動；integrity 每段結束都跑，皆 `RULER OK 8e99db80fce92f7a0d92d81c6217a643e33469c7f1db383d4285687b285c7440`。

## 0. 一句話結論

**事實。** 把輔助老師示範從 234 條擴到 254 條後，學生單獨（不開 shield）在驗證組 4 條上沒有更接近 B：V254 有效 2/4（ims +7.7%、silverstone +7.1%），V254-hp 有效 2/4（ims +9.1%、silverstone +7.2%）；V-w8（234 條）是 2/4（ims +6.9%、norisring +6.8%）。兩版都沒有任何一條驗證賽道單獨差距 ≤5%，目標 (a) 未達成。開跑前訂的判準下，V254 判為「持平」；V254-hp 的有效格平均差距 8.15%，比 V-w8 的 6.85% 多 1.3 點，超過事先訂的 1 點門檻，依判準是退步，但它的消融有混淆（teacher8 份額不同）。

## 1. 設定

**訓練集（254 條核對）。**
- 做法與原 234 條相同：`data_aux/teacher/train_set.json["usable"]`（234）＋`data_aux/teacher_retry/legal_list.txt`（20 條合法，由 `legality_retry.json` 的 `legal=true` 交叉核對，兩者一致）。名單檔 `data_aux/teacher/train_list_254.txt`（訓練用 `--aux-list`，與 GO 實驗同一機制；`train_set.json` 沒動）。
- 訓練讀的 slim 檔：由 `plan_cons_full.npz` 取 `slim_plan.py` 同一組 17 個鍵（KEEP）存成 `data_aux/teacher_plans/<t>.npz`（新增 20 個，缺鍵檢查通過；既有 gen_000.npz 的鍵集與 KEEP 相同），`SHA256SUMS` 更新為 254 行，`sha256sum -c` 全過。進 git（約 11 MB），與原 234 個同位置。
- 核對：234 與 20 無交集；合計 254、無重複；名稱皆符合 `osm_<數字>|gen_<3位數>`；不含任何訓練／驗證／測試組賽道名；不含 `excluded` 的 gen_010、osm_317474419；254 個賽道目錄都在 `data_aux/tracks/`；名單檔 grep suzuka|monza|spa|budapest 為 0。
- 限制：20 條新增的 slim 是在本機由完整計畫轉出，不是遠端機器的 slim；沒有逐位元比對學校版（找不到本機的學校 slim）。

**訓練。** 以 V-w8 為基準（`run_w8.sh`），只換名單；seed 0、ramp 150、`--select alone`、BC 3000 / BC 40 epoch、DAgger 8 輪×2000 回合×20 epoch、監看 3 條。指令 `studies/rg2_eval/run/cmds/run_254.sh`。
- **V254**：`--weighting uniform --teacher-share 0.5`（teacher8 合計 50%，254 條輔助賽道平分另 50%，每條約 0.20%）。
- **V254-hp**：`--weighting hp --f-train 0.0305344 --share-cap 0.05`（f_train = 8/262，與 V-hp 當時的做法同：teacher8 取自己在均勻混合下的份額）。λ=0.788（<1，通過規則）、上限 5% 觸及 1 條、ESS_aux 79.0。

**重要的設定混淆（要先講）。** 任務原意是兩版只差急彎加權，但 `hp` 模式不吃 `--teacher-share`：teacher8 在 V254 是 50%，在 V254-hp 是 3.05%。我試過把 hp 的 f_train 設成 0.5 讓份額對齊，λ=1.090 > 1，違反計畫的失敗規則（「stop and look」），所以沒有用。因此 V254 對 V254-hp 的差 = 急彎加權 ＋ teacher8 份額（50% 對 3.05%）。要得到乾淨的消融，需要第三版「254 條、uniform、不加 teacher-share」（沒做）。

**評估。** `studies/rg2_eval/eval_students.py`（行程內 2 圈、shield 設定 CFG、21 賽道×2 模式），與 w8／ftgo 同一程式；新兩版的 alone 與 shield 兩個檢查點都評，輸出 `studies/rg2_eval/run/eval_254.json`、表 `tables_254.md`（`tables_254.py`）。其他檢查點（rg_old、ctrl8、uni、uni_s1、hp、w8、ft8、ga、oa）取自既有 `eval_w8.json`、`eval_ftgo.json`，沒有重評。teacher8＝brandshatch、melbourne、oschersleben、sakhir、saopaulo、sepang、spielberg、zandvoort；unseen9＝其餘 9 條訓練賽道；val4＝ims、norisring、silverstone、moscowraceway。B：ims 54.838、norisring 54.641、silverstone 127.221、**moscowraceway 110.334 是 OCP 預測值，不是尺量**。

**val_used。** 兩版都是評估次數 9、跑的次數 108（`summary.json`，與 V-uni、V-w8 相同）。

## 2. 開跑前判準與結果

判準寫在 `report/rg2_progress.md`（開跑前，未改）：「進步」＝val4 單獨 ≥4/4，或 ≥3/4 且至少 2 條 ≤5%；「持平」＝val4 單獨 1–2/4 且有效格平均差距與 V-w8（+6.85%）相差 <1 點；「退步」＝val4 ≤1/4 或 teacher8 單獨 ≤4/8；目標 (a)＝4 條都有效且都 ≤5%。

- V254：val4 2/4，有效格平均 +7.4%（差 0.55 點）→ **持平**；teacher8 6/8 → 未退步。
- V254-hp：val4 2/4，平均 +8.15%（差 1.3 點，略超 1 點門檻，但有效格是同樣的 ims、silverstone，單格差距 1.4 與 0.1 點）→ 依判準字面是「val4 不到持平」，但沒有進步；teacher8 2/8 → **退步**。

## 3. 比較表

**有效數（有效／n，單獨 · +shield）。**

| 檢查點 | teacher8 | unseen9 | val4 |
|---|---|---|---|
| rg_old（R-G 舊學生） | 6/8 · 8/8 | 0/9 · 9/9 | 1/4 · 4/4 |
| ctrl8（無輔助賽道） | 5/8 · 8/8 | 0/9 · 9/9 | 1/4 · 4/4 |
| V-uni（234） | 2/8 · 6/8 | 0/9 · 7/9 | 1/4 · 4/4 |
| V-uni seed 1 | 1/8 · 5/8 | 0/9 · 7/9 | 2/4 · 4/4 |
| V-hp（234） | 3/8 · 5/8 | 0/9 · 4/9 | 2/4 · 3/4 |
| **V-w8（234）** | 6/8 · 8/8 | 0/9 · 7/9 | 2/4 · 4/4 |
| FT8 | 8/8 · 8/8 | 0/9 · 8/9 | 1/4 · 4/4 |
| GA | 5/8 · 8/8 | 1/9 · 6/9 | 2/4 · 3/4 |
| OA | 5/8 · 8/8 | 0/9 · 7/9 | 2/4 · 4/4 |
| **V254（254）** | 6/8 · 7/8 | 0/9 · **3/9** | 2/4 · 4/4 |
| **V254-hp（254）** | **2/8** · 7/8 | 0/9 · 6/9 | 2/4 · 4/4 |

**val4 學生單獨圈時與對 B 的差距（X＝無效）。**

| 檢查點 | ims | norisring | silverstone | moscowraceway（B 為預測值） |
|---|---|---|---|---|
| rg_old | 60.62（+10.5%） | X off_track | X off_track | X vx_below_5 |
| ctrl8 | X | 62.16（+13.8%） | X | X |
| V-uni | 57.81（+5.4%） | X | X | X |
| V-uni s1 | 57.45（+4.8%） | X | 134.90（+6.0%） | X |
| V-hp | 64.01（+16.7%） | X | 134.98（+6.1%） | X |
| V-w8 | 58.60（+6.9%） | 58.36（+6.8%） | X | X |
| FT8 | X | X | 140.80（+10.7%） | X |
| GA | 63.00（+14.9%） | X | 136.48（+7.3%） | X |
| OA | 57.80（+5.4%） | 57.34（+4.9%） | X | X |
| **V254** | 59.08（+7.7%） | X vx_below_5 | 136.27（+7.1%） | X off_track |
| **V254-hp** | 59.84（+9.1%） | X off_track | 136.34（+7.2%） | X off_track |

val4 +shield 的差距（兩版皆 4/4 有效）：V254 +28.4%、+32.0%、+34.5%、+29.4%；V254-hp +29.1%、+32.4%、+36.1%、+29.5%；與其他學生同量級（+23.1%～+41.1%）。

**最小邊距（有效單獨跑，m）。** 老師在 teacher8 為 1.76–1.89。
- V254：teacher8 6 條最小 0.06、中位 1.07；val4 有效格 ims 1.22、silverstone **0.02**（幾乎貼界）。
- V254-hp：teacher8 2 條最小 0.01、中位 0.02（幾乎貼界）；val4 有效格 ims 1.13、silverstone 0.21。
- 對照 V-w8：teacher8 6 條最小 0.40、中位 1.03；val4 有效格 0.82、0.43。

## 4. 急彎加權消融（V254 對 V254-hp）

**事實。** val4 單獨同為 2/4，有效的是同兩條（ims、silverstone），差距 hp 版較大（+9.1 對 +7.7、+7.2 對 +7.1）；teacher8 單獨 2/8 對 6/8；unseen9 +shield 6/9 對 3/9（單種子，方向與「急彎加權沒幫助」不一致）；兩版 val4 都 4/4（+shield）。
**推論（受混淆限制）。** 看不出急彎加權對 val4 有幫助：val4 有效數與差距沒有改善。teacher8 的下降（6/8→2/8）同時有 teacher8 份額 50%→3.05% 的混淆，不能歸因到急彎加權本身；先前在 234 條的 V-uni 對 V-hp 也是 val4 沒有改善（1/4 對 2/4 單獨、+shield 4/4 對 3/4）。unseen9 +shield 的方向（hp 較好）與上面「沒幫助」的說法不一致，所以急彎加權的整體結論是「無法判斷」。要釐清需補「254 條、uniform、無 teacher-share」一版。

## 5. 目標 (a)「差距 ≤5%」

**未達成。** 判準是 val4 四條單獨都有效且 ≤5%。V254 與 V254-hp 都只有 2/4 有效，有效格最好 +7.1%（V254 的 silverstone），**0 條 ≤5%**。從所有檢查點看，val4 單獨出現過 ≤5% 的只有 V-uni s1 的 ims（+4.8%）與 OA 的 norisring（+4.9%），都是單格、其餘賽道無效。moscowraceway 單獨從未有效，B 也只有預測值。

## 6. 事實與推論

**事實。**
1. 254 條沒有讓 val4 單獨比 234 條的 V-w8 好：有效數同為 2/4，平均差距 +7.4%（V254）、+8.15%（V254-hp）對 +6.85%。
2. V254 的 teacher8 單獨 6/8，與 V-w8 持平；邊距兩端較差（最小 0.06 對 0.40）。
3. V254 unseen9 +shield 為 3/9，低於 V-w8 的 7/9（差 4 條）；V254-hp 為 6/9。unseen9 單獨仍 0/9。
4. 單種子。

**推論（未直接驗證）。**
1. 新增的 20 條沒有改善泛化；val4 失敗的型態（off_track、vx_below_5）與先前相同，更像泛化缺口而不是示範條數不夠。
2. V254 的 unseen9 +shield 掉到 3/9，原因不明。unseen9 +shield 的種子雜訊沒有量過：只有 uni 與 uni_s1 一對種子，而那一對的 unseen9 +shield 都是 7/9，差 0 條（「約 1 條」只適用於 teacher8 和 val4 單獨跑）。所以 3/9 對 7/9 這個差距，無法判斷是不是雜訊；沒有再跑種子，不能下結論。

## 7. 限制

- 單種子（seed 0）；種子雜訊約 1 條（uni 對 uni_s1，只有一對）。val4 只有 4 條，1 條就是 25 個百分點。
- V254 與 V254-hp 混了 teacher8 份額，第 4 節的消融不乾淨。
- moscowraceway 的 B 是 OCP 預測值。
- **推論：** 三版的選型分數 best_sel_score 幾乎一樣（215.90、216.07、215.87），選型分數可能已經飽和，分不出檢查點好壞。
- 20 條新增計畫沿用同一套合法性檢查，但輔助計畫邊距為 1.0 m（R-G 為 2.0 m）；多條單獨跑邊距接近 0。
- 牆鐘不可與 V-w8 直接比：本機有作者其他程式同時在跑（V254 5915 s 對 V-w8 4196 s，未查原因）。

## 8. 要不要拿測試組評一次（只是建議，沒有評）

**建議：先不要。** 理由：(a) 未達成，val4 單獨 2/4、0 條 ≤5%；(b) 254 條沒有改善 val4，與 V-w8 在雜訊內，也沒有檢查點在單種子下優於舊學生；(c) 評測試組是一次性的消耗。若作者仍要評，沿用 `rg2_v2.md` 的做法：事先指定一個候選（例如 V254 alone seed 0 單獨模式，不挑成績）。更值得做的下一步：補 V254 與 V-w8 的種子（確認 2/4 與 unseen9 +shield 的差距是否可重現）、補「254 條無 teacher-share」的乾淨消融，以及加大預算。決定權在作者。

## 9. 檔案與資源

- 報告：`reports/student/rg2_addendum_254.md`；進度：`report/rg2_progress.md`。
- git 內：`data_aux/teacher/train_list_254.txt`；`data_aux/teacher_plans/`（新增 20 個 slim＋更新 SHA256SUMS）；`studies/rg2_eval/run/{eval_254.json,tables_254.md}`、`run/v_254/`、`run/v_254hp/`（policy npz、config、summary、train_log）、`run/cmds/{run_254.sh,memwatch_254.sh,run_eval_254.sh}`、`studies/rg2_eval/tables_254.py`。
- 不在 git（`.scratch/rg2/`，worktree 內）：`v_254/`、`v_254hp/` 的 `.pt`、`v_254.log`、`v_254hp.log`、`driver.log`、`mem_254.log`、`eval_254.log`。
- 牆鐘與記憶體：V254 訓練 5915 s（13:31–15:10）；V254-hp 4768 s（15:10–16:29）；評估 4 分 36 秒。記憶體（每 20 秒取樣）：總 RSS 峰值 7.0 GB（V254）、6.8 GB（V254-hp），為各 process RSS 相加，高估；parent HWM 2.17／2.26 GB；MemAvailable 最低 5.35／6.53 GB（作者其他程式在用，起跑時 ≥14 GB），從未低於 4 GB，無 OOM、無被砍。記憶體監看程序與訓練程序均已收。
