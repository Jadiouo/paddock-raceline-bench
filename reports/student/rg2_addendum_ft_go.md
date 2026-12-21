# R-G2 補充實驗 FT 與 GO：預訓練再微調；gen 對 osm 配對（附錄，不改 `rg2_v2.md`）

不涉及測試組（suzuka、monza、spa、budapest）；未讀、未評、未上傳。驗證組 B 只用於報告差距，沒有用在選型或訓練（三個新版都是 `--select alone`，只看訓練時的 val 監看分數）。凍結目錄未改。全部單種子（seed 0）。

## 1. 設定

**FT（`v_ft8`）。** 與 ctrl8 完全相同（只用 R-G 8 條加鏡射、`--bc-episodes 188 --dagger-episodes 125`、8 輪 DAgger、ramp 150、select alone、seed 0、4 workers），唯一差別是初始權重。
- 初始權重檔：`.scratch/rg2_train_wt/rg2/v_uni/best_shield.pt`。V-uni 的目錄沒有「最終權重」專用檔；`best_alone.pt` 與 `best.pt` 是 dagger6。`best_shield.pt` 的 tag 是 dagger8（V-uni 訓練 log 顯示 dagger8 是 shield 口徑下的新高，所以存檔就在 DAgger 第 8 輪擬合之後），因此它就是 DAgger 第 8 輪後的最終參數。用的是這個，不是選型挑出的 best。
- 程式：`train.py` 本來就有 `--init <best.pt>`（載入 actor + critic，只用於 PPO 起點分數記錄），BC 的 `fit` 直接從載入的 actor 繼續，所以沒有加參數。注意：BC 與 DAgger 的優化器每次 `fit` 重新建立，權重從 V-uni 最終值起算。
- 指令：`studies/rg2_eval/run/cmds/run_ft.sh`。

**GO（`v_ga`、`v_oa`）。** 與 w8 相同（uniform、teacher8 份額 0.5、每輪總預算 BC 3000／DAgger 2000、其餘參數同），只把輔助賽道從 234 條換成 60 條。ga＝8 條 R-G＋60 條 gen；oa＝8 條 R-G＋60 條 osm。
- 程式：`train.py` 加 `--aux-list <file>`（一行一條，`#` 註解；預設 None，行為不變；重複名稱拒絕）。指令：`cmds/run_go.sh`。單元測試 `methods/G/tests/test_aux.py::test_teacher_share_and_aux_list`（含 `--teacher-share`、預設不變、名單讀取）。
- 名單：`studies/rg2_eval/go_pick.py`（固定 seed 20251019）從 `train_set.json` 的 234 條 usable 挑。做法：每條以標準化的 (kmax, ln 長度) 為座標，gen 與 osm 之間反覆取「全域最近的未用配對」共 60 對。這個做法把 gen 偏多的急彎平衡掉，但不是隨機抽，是最近鄰配對（隨機只用在打破平手）。名單 `run/go_lists/{gen60,osm60}.txt`，統計 `go_pick_stats.json`。
- 兩組統計（四分位 25 / 50 / 75；長度 m）：

| 組 | kmax | 長度 | kmax ≥ 0.09 的比例 |
|---|---|---|---|
| gen 全部 108 | 0.071 / 0.084 / 0.094 | 3820 / 4412 / 5080 | 36% |
| osm 全部 126 | 0.046 / 0.057 / 0.075 | 2836 / 3489 / 4165 | 7% |
| **gen60** | 0.059 / 0.072 / 0.085 | 3623 / 4088 / 4493 | 18% |
| **osm60** | 0.055 / 0.068 / 0.085 | 3446 / 3983 / 4575 | 13% |

  配對後中位數差：kmax 0.004、長度 105 m（配對前 0.027、923 m）。剩下的差：gen60 的 kmax≥0.09 比例仍高 5 個百分點。這個配對只控制 kmax 與長度；賽道寬度（gen 平均較寬）、髮夾彎密度、輔助老師的標註風格都沒有控制。

**評估。** `eval_students.py`（行程內 2 圈、shield 設定 CFG、21 賽道×2 模式），與 w8 同一程式同一設定；rg_old、ctrl8、V-uni、uni_s1、w8 取自既有 `eval_w8.json`（w8 附錄已驗證 rg_old 重跑逐筆一致），新版另存 `run/eval_ftgo.json`，表由 `studies/rg2_eval/tables_ftgo.py` 產生（`run/tables_ftgo.md`）。teacher8＝brandshatch、melbourne、oschersleben、sakhir、saopaulo、sepang、spielberg、zandvoort；unseen9＝其餘 9 條訓練賽道；val4＝ims、norisring、silverstone、moscowraceway。

## 2. 結果

**有效數（有效／n，單獨 · +shield）。** 「+shield」指同一個權重檔外加 shield。

| 檢查點 | teacher8 | unseen9 | val4 |
|---|---|---|---|
| rg_old | 6/8 · 8/8 | 0/9 · 9/9 | 1/4 · 4/4 |
| ctrl8 | 5/8 · 8/8 | 0/9 · 9/9 | 1/4 · 4/4 |
| uni_alone | 2/8 · 6/8 | 0/9 · 7/9 | 1/4 · 4/4 |
| uni_s1_alone | 1/8 · 5/8 | 0/9 · 7/9 | 2/4 · 4/4 |
| w8_alone | 6/8 · 8/8 | 0/9 · 7/9 | 2/4 · 4/4 |
| **ft8_alone** | **8/8** · 8/8 | 0/9 · 8/9 | 1/4 · 4/4 |
| **ga_alone** | 5/8 · 8/8 | 1/9 · 6/9 | 2/4 · 3/4 |
| **oa_alone** | 5/8 · 8/8 | 0/9 · 7/9 | 2/4 · 4/4 |
| ft8_shield（另一檢查點） | 8/8 · 8/8 | 0/9 · 8/9 | 1/4 · 4/4 |
| ga_shield | 5/8 · 8/8 | 0/9 · 5/9 | 2/4 · 4/4 |
| oa_shield | 5/8 · 8/8 | 0/9 · 7/9 | 2/4 · 4/4 |

**val4 單獨圈時（與 B 的差距）。** B：ims 54.838、norisring 54.641、silverstone 127.221；moscowraceway 110.334 是 OCP 預測值，不是尺量（tracker 在該賽道無效）。X＝無效。

| 檢查點 | ims | norisring | silverstone | moscowraceway |
|---|---|---|---|---|
| rg_old | 60.62（+10.5%） | X | X | X |
| ctrl8 | X | 62.16（+13.8%） | X | X |
| uni_alone | 57.81（+5.4%） | X | X | X |
| uni_s1_alone | 57.45（+4.8%） | X | 134.90（+6.0%） | X |
| w8_alone | 58.60（+6.9%） | 58.36（+6.8%） | X | X |
| ft8_alone | X | X | 140.80（+10.7%） | X |
| ga_alone | 63.00（+14.9%） | X | 136.48（+7.3%） | X |
| oa_alone | 57.80（+5.4%） | 57.34（+4.9%） | X | X |

沒有任何新版的 moscowraceway 單獨有效。oa 的 norisring +4.9% 是全表唯一一個 val4 單獨小於 5% 的新格（uni_s1 的 ims +4.8% 為既有）。

**最小邊距（有效單獨跑，m；老師在 teacher8 為 1.76–1.89）。**
- teacher8（有效條數：最小／中位）：rg_old 6 條 0.25／0.97；ctrl8 5 條 0.57／0.85；V-uni 2 條 0.36／0.43；w8 6 條 0.40／1.03；**ft8 8 條 1.08／1.33**；ga 5 條 0.55／0.91；oa 5 條 0.33／0.73。
- val4 有效格：ft8 1.29（silverstone）；ga 0.75、0.21；oa 0.49、0.26。

**val_used（兩種口徑）。** 每版都是 評估次數 9、跑的次數 108（`summary.json` 的 `val_evals`、`val_runs`；9 輪×12 跑，與 V-uni、ctrl8、w8 同）。口徑仍如 `rg2_v2.md` 所述未確認是否等同 harness 的 val_used，這裡兩個數都列。

**訓練端指標（DAgger 8 輪合計）。**

| 版 | teacher8 學生自跑終止率 | 輔助賽道終止率 | 第 8 輪擬合損失 | 牆鐘 |
|---|---|---|---|---|
| ctrl8 | 5.4%（16000 回合） | — | 0.00150 | 4986 s |
| **ft8** | **1.4%（16000）** | — | 0.00109 | 5275 s |
| V-uni | 32.5%（532） | gen 24.9%、osm 21.6% | 0.00690 | 4433 s |
| w8（234 條） | 12.7%（8006） | gen 34.0%、osm 31.8% | 0.00548 | 4196 s |
| **ga** | 13.6%（8001） | gen 28.8%（8015） | 0.00475 | 4322 s |
| **oa** | 13.3%（8001） | osm 30.5%（8015） | 0.00496 | 4084 s |

## 3. 問題一：預訓練再微調 vs 只用 8 條

**事實。**
1. ft8 對 ctrl8：teacher8 單獨 8/8 對 5/8，+shield 都是 8/8；有效條的最小邊距中位 1.33 對 0.85 m；DAgger 學生自跑終止率 1.4% 對 5.4%；第 8 輪擬合損失 0.00109 對 0.00150。這幾項都是 ft8 較好。
2. ft8 在 unseen9 單獨 0/9（ctrl8 也是 0/9）；+shield 8/9 對 9/9（ft8 少一條）。
3. val4：ft8 單獨 1/4（只有 silverstone，+10.7%），ctrl8 也是 1/4（norisring +13.8%）；ft8 的 ims、norisring 單獨無效。val4 單獨沒有比 ctrl8 好，有效格的差距也沒有靠近 5%。val4 +shield 都是 4/4。
4. 單種子。雜訊尺度參考 V-uni 對 uni_s1：teacher8 單獨差 1 條、unseen9 +shield 差 0 條、val4 單獨差 1 條。teacher8 的 +3 條超過這個尺度；val4、unseen9 的差在尺度內或更小。

**推論（未直接驗證）。**
1. 預訓練再微調在「已見過的 8 條賽道」上確實比只用 8 條好，且好得比種子雜訊大（8/8、邊距大、終止率低）。可能機制：預訓練提供的多樣狀態讓 DAgger 的修正資料更少需要（終止率從 5.4% 降到 1.4%），等於初始策略已先會「回到線上」。這個機制只有終止率與擬合損失做旁證，沒有單獨驗證。
2. 預訓練沒有把輔助賽道的好處帶到沒看過的賽道：unseen9 單獨 0/9 不變、val4 單獨沒進步。因此「預訓練+微調」目前只能說是把 teacher8 這個已見分佈做得更好，不能說改善了泛化。若目標是 val4 或測試組的泛化，這個結果不支持它。
3. ft8 的 val4 單獨沒有改善，與「最後又用 8 條微調，把策略拉回 8 條的風格」一致（推論）；但另一個解釋是單種子雜訊，兩者此處分不開。

## 4. 問題二：gen 與 osm 對學生是幫忙還是扯後腿

**事實。**
1. ga 與 oa 的有效數幾乎一樣：teacher8 單獨 5/8 對 5/8；val4 單獨 2/4 對 2/4；unseen9 單獨 1/9 對 0/9（差一條，ga 的 nuerburgring）；unseen9 +shield 6/9 對 7/9（ga_shield 5/9 對 oa_shield 7/9）。全部差距在 0–2 條，在單種子雜訊內。
2. val4 有效格：oa 的 ims +5.4%、norisring +4.9%，ga 的 ims +14.9%、silverstone +7.3%。最小邊距 oa 的 teacher8 較低（中位 0.73 對 0.91 m）。單格差距，不構成顯著差。
3. 訓練端：teacher8 終止率 13.6% 對 13.3%；輔助賽道終止率 gen 28.8% 對 osm 30.5%；損失 0.00475 對 0.00496。幾乎相同。這與診斷（`.scratch/rg2_diag/diagnosis.md` §3）以 kmax 分層後 gen 並不比 osm 差的結論一致。
4. 對比 ctrl8（5/8，無輔助）與 w8（6/8，234 條）：ga、oa 的 teacher8 都是 5/8，與 ctrl8 持平；比 w8 少 1 條，在雜訊內。unseen9 +shield：ga 6/9、oa 7/9 都低於 ctrl8 的 9/9（w8 7/9）。val4 單獨：ga、oa 都是 2/4，與 w8、uni_s1 同，高於 ctrl8 的 1/4（差一條）。
5. 配對只控制 kmax 與長度（見 §1）；寬度、髮夾彎密度、老師風格沒有控制。

**推論（未直接驗證）。**
1. 在這個配對與單種子下，看不出 gen 或 osm 其中一類對學生較有益或較有害；兩者與「不加輔助」或「加 234 條」相比，對 teacher8 沒有明確增益，對 unseen9 +shield 的有效數反而比 ctrl8 少（6–7/9 對 9/9）。這個「少」是兩個單種子版本與一個單種子對照的比較，且 ctrl8 與 ga、oa 的訓練預算結構不同（ctrl8 是每條 188／125 回合、無稀釋），所以不能完全歸因於輔助賽道種類。
2. 輔助賽道的壞處更像來自「輔助老師風格（貼邊 1 m 等）與份額」而不是來源（gen 或 osm），這支持診斷的結論，但本實驗沒有做風格對照，所以仍是推論。
3. 合理的下一步（若還想分離）：補第二顆種子；或加 gen-only／osm-only 的更大規模版（60 條在 uniform 下每條份額 0.4%，與 234 條時 0.21% 不同，可能是份額差而非來源差）；或做 2.0 m 邊距的輔助賽道（`rg2_v2.md` §7 第 1 項）。

## 5. 對 `rg2_v2.md` §7 的影響

- FT 給出一個明確、超過雜訊的正面結果（teacher8 8/8、邊距大），但只限已見賽道。若要選送測試組的候選，FT 不比舊學生在泛化上更好（val4 單獨 1/4 同舊學生），所以「先不評測試組」的建議不變。
- ft8_alone 的 val4 +shield 差距：ims +30.2%、norisring +36.4%、silverstone +32.0%、moscowraceway +24.5%，與其他學生同量級（+23%～+41%），沒有改善；ga_alone 為 +23.1%～+34.3%（norisring 無效），oa_alone +28.2%～+35.4%。
- 單種子；ft8 的 8/8 最值得補第二顆種子（FT 的初始權重固定為同一個 V-uni，種子只影響 DAgger 以後的過程）。

## 6. 檔案與資源

- 報告：`reports/student/rg2_addendum_ft_go.md`；進度：`report/rg2_progress.md`。
- 程式：`methods/G/train.py`（`--aux-list`、`read_aux_list`）、`methods/G/tests/test_aux.py`（新測試）、`studies/rg2_eval/go_pick.py`、`studies/rg2_eval/tables_ftgo.py`、`studies/rg2_eval/run/cmds/{run_ft,run_go}.sh`。
- 資料：`studies/rg2_eval/run/{v_ft8,v_ga,v_oa}/`（npz、config、summary、train_log）、`run/go_lists/`、`run/eval_ftgo.json`、`run/tables_ftgo.md`。`.pt` 與 log 在 `.scratch/rg2/`（未入 git）。
- 牆鐘：ft8 5275 s、ga 4322 s、oa 4084 s，評估 6 個檢查點 6 分 35 秒。記憶體：parent RSS 峰值 2.8 GB（ft8）；取樣到的 MemAvailable 最低約 14 GB；全程只有一個重工作。
- pytest：`pytest -q methods/G/tests/test_aux.py` 在此機器出現 INTERNALERROR，原因不是 conftest、rootdir 或 worktree 路徑，而是使用者目錄 `~/.local` 的 `pytest_metadata` 外掛讀到 `/usr/lib/python3/dist-packages/pytest_repeat.egg-info`（metadata 的 Name 欄位為空），`name.startswith` 對 None 失敗。用 `PYTHONNOUSERSITE=1` 執行即可（5 passed）。未動系統檔案。
