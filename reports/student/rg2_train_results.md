# R-G2 第 5 段：輔助賽道老師重訓學生（草稿，之後整理成 rg2_v2.md）

日期 2026-10-19，分支 `rg2-train`（自 rg2-teacher 0ddee775）。**行程內模擬量測，非 harness 官方評分；驗證組已用於選型，所以驗證數字不是獨立估計。** 沒有讀、用測試賽道，沒有上傳任何東西。尺：`RULER OK 8e99db80fce92f7a0d92d81c6217a643e33469c7f1db383d4285687b285c7440`（結束時重跑）。

## 1. 結論（先講；事實與推論分開）
**事實**
- 兩個版本（V-uni／V-hp）都**沒有**達到「學生單獨對 B ≤5%」，也沒有比 R-G 舊學生好。學生單獨在驗證組 1–2/4 條有效（舊 1/4）。
- 計數（單獨有效／n，見 §5 三欄表）：teacher8（有老師計畫的 8 條）舊 6/8、ctrl8 5/8、V-uni 2/8、V-hp 3/8（hp_shield 1/8）、uni_s1 1/8；unseen9（另 9 條沒學過的訓練賽道）所有學生單獨皆 0/9；val4 皆 1–2/4。
- 雜訊尺度：同設定換種子（V-uni 對 uni_s1），teacher8 單獨 2/8 對 1/8、val4 1/4 對 2/4、unseen9 +shield（shield 檢查點）8/9 對 5/9：種子間差約 1 條（單獨）到 3 條（+shield）。
- ctrl8（無輔助賽道，其餘照 V-uni）在 teacher8 單獨 5/8，接近舊學生 6/8，遠高於加了輔助賽道的 1–3/8（差 2–4 條，大於種子間 1 條）。
- 有效時與老師的比較（teacher8，舊學生同口徑）：舊學生有效點比老師慢 2.4–4.2%（本表 rg_old：+2.4～+4.2%，原先引用 2.4–4.1%）；ctrl8 有效點慢 3.6–5.5%；V-uni／V-hp／uni_s1 的有效點為 −0.4～+1.3%（共 10 點含 alone／shield 檢查點重複，且只出現在少數賽道，**有倖存者偏差：只有學生沒掉出賽道的點才有數字，不能解讀為「更貼近老師」**）。
- 最小邊距（有效單獨跑；§5 邊距表）：同樣的 oschersleben／spielberg，舊學生 1.09／0.99 m，ctrl8 0.80／0.86 m，加輔助賽道的新學生 0.25–0.57 m（V-uni 0.36／0.43，V-hp 0.44／0.25，uni_s1 0.57）。spielberg 新學生 99.66 s（uni_alone）、99.63 s（hp_alone）比 2.0 m 邊距老師的 99.75 s 還快。
- 兩個「單獨有效但 ≤6%」點：ims 57.81 s（V-uni，+5.4%）、57.45 s（uni_s1，+4.8%）；silverstone 134.98（V-hp，+6.1%）、134.90（uni_s1，+6.0%）。uni_s1 的 ims +4.8% 是本次唯一低於 5% 的點，但同一檢查點在 norisring／silverstone／moscowraceway 無效或 +6%，且驗證組已用於選型，**不能當達標**。
- 驗證組 B 參考：ims 54.838、norisring 54.641（尺量）、silverstone 127.221；moscowraceway 為 **B 預測圈時（OCP 推論 T_ocp 110.334 s，非尺量）**——B 的追蹤器評分不合法（vx_below_5，第 2 圈 s≈3938 m 車速低於 5 m/s），沒有尺量圈時。預測值與尺量值的差：ims 54.762 對 54.838（預測低 0.14%）、norisring 54.202 對 54.641（預測低 0.8%），所以用預測值當分母，差距大約會**多算 0.1–0.8%**。

**推論（未直接驗證）**
- 新學生在 teacher8 變差，**主要來自加了輔助賽道**：ctrl8 把預算、ramp、選型、種子、回合量都跟 V-uni 設成一樣，只拿掉輔助賽道，teacher8 就回到 5/8。預算、ramp、選型不是主因。
- 輔助賽道造成的差，內含兩個無法由本實驗分開的機制：①資料稀釋（每條 teacher8 雙胞胎 BC 約 6／DAgger 約 4 回合，ctrl8 是 188／125）；②標註風格（輔助老師邊距 1.0 m，R-G 老師 2.0 m）。「學到 1.0 m 風格」的證據：新學生最小邊距 0.25–0.57 m，且 spielberg 比 2.0 m 老師還快（99.63–99.66 對 99.75 s）；若只是資料稀釋，應該像 ctrl8 一樣保持 0.8–0.9 m。這是推論，不是已驗證機制。
- 輔助賽道對**未見過的賽道**沒有可見幫助：unseen9 單獨 0/9 全部，val4 單獨有效數（V-uni 1、V-hp 2、uni_s1 2、ctrl8 1）差異在種子雜訊內。V-uni 對 V-hp：差別在雜訊內，不能說加權有效或無效。
- ctrl8 有效時比舊學生慢（+3.6～+5.5% 對 +2.4～+4.2%）：ctrl8 對舊學生還有 3 個差異（每條回合 188／125 對 100／50、ramp 150 對無、選型 alone 對 shield），且單種子，原因未分離。

## 1.1 混淆因素（新學生 vs R-G 舊學生，6 項）
1. 每條雙胞胎的回合量：新（V-uni/V-hp）BC 約 6／DAgger 約 4，舊 100／50（ctrl8 188／125 控制了這項以外的變因）。
2. launch-ramp：新 150 m，舊無（老師出場圈行為不同）。
3. 檢查點選型：新 `--select alone`，舊 `shield`；舊檢查點即為 shield 選型，新的 alone／shield 兩個檢查點選出的回合不同。
4. 單種子：選型分數在輪次間大幅跳動；種子間 teacher8 差 1 條、unseen9+shield 差 3 條。
5. 邊距風格：輔助老師 1.0 m，R-G 老師 2.0 m，混合後的標註風格不同。
6. 累積樣本與老師賽道組成：新 5.39M（484 條雙胞胎，teacher8 佔 8/242 份額），舊 2.96M（16 條）；ctrl8 7.12M。

## 2. 設定（V-uni／V-hp 相同，除了 weighting）
- 資料：R-G 8 條老師（`methods/G/teacher/plans`）＋ `data_aux/teacher_plans` 234 條（`train_set.json["usable"]`），全部加鏡射，共 484 條雙胞胎；`--launch-ramp-m 150`；seed 0；BC 40 epoch、DAgger 8 輪 × 20 epoch、beta0 0.3、其餘同 R-G `train_config.json`；`--select alone`（兩種檢查點都保留）；workers 4；CPU。
- V-uni：每條老師賽道（242 個底圖）回合數相同。V-hp：8 條 R-G 老師總份額 f=8/242（＝V-uni 的份額）；輔助賽道以 exp(λz) 傾斜（z＝|κ|≥0.06 的長度比例標準化），單條上限 5%，λ=0.891（只用 17 條訓練組的 h06 平均 0.00886 作校準目標；觸及上限 2 條，ESS 69，混合 h06 = 目標）。計畫檔的 f=0.3 在 5% 上限下 λ=1.023>1（計畫自己的失敗規則），所以改 f=8/242；這同時使兩版只差傾斜。
- 選型（`--select alone`，跑之前寫定）：score_alone = 100×單獨有效數 + 10×單獨 2 圈 fitness 均值 + 1×+shield 有效數；另一檢查點用 R-G 的 shield 分數。驗證組 4 條，**每次選型評估跑 12 次 2 圈行程內跑**（4 條 × 3 種）。
- **val_used（兩種口徑）**：SDD D-9 原文「200 次選型評估」：每版訓練 9 次評估（BC＋8 輪），冒煙 2 次各 2 次評估、每次評估 12 跑（每次冒煙 24 跑）。評估次數：V-uni 9＋V-hp 9＋冒煙 4＋ctrl8 9＋uni_s1 9 ＝ **40 次評估（上限 200 內）**。跑的次數口徑：9×12＝108 跑／版，4 版 432＋冒煙 48＝**480 跑**（R-G 的 116 是以跑的次數算）。
- 最後評估（`eval.json`）**不是選型**，實際筆數：學生 378 筆（驗證 72＝9 檢查點×4 賽道×2 模式；訓練 306＝9×17×2）＋老師 8 筆。
- 計算平台（gpu-center `status.sh`）：本機 CPU。理由：訓練主要是 CPU 模擬器 rollout 加 33→256→256→2 小型 MLP 擬合（單線程約 15 萬樣本‑epoch/秒，GPU 對它收益小）；遠端機器 CPU 被 rg2 重試佔用；本機 GPU 未使用。

- **對照實驗（本次補，審查必改項）**：
  - ctrl8＝只用 R-G 的 8 條老師賽道＋鏡射（16 條雙胞胎），不加輔助賽道，`--weighting none`；其餘同 V-uni（ramp 150、select alone、seed 0、8 輪、epoch 同、4 workers、plan-dir 同）。回合量以實際參數核對：`--bc-episodes`、`--dagger-episodes` 是**每條雙胞胎**（train.py: 無權重時直接當 per-track 數；teach_tracks 已含 @m），所以每輪總量 16×188＝3008 ≈ BC 3000、16×125＝2000 ＝ DAgger 2000，和 V-uni 一致。指令：`methods/G/train.py --tracks <17 訓練賽道> --plan-dir data_aux/teacher_plans --launch-ramp-m 150 --mirror-tracks --select alone --workers 4 --stages bc,dagger --bc-epochs 40 --dagger-rounds 8 --dagger-epochs 20 --monitor-tracks 3 --seed 0 --bc-episodes 188 --dagger-episodes 125 --out .scratch/rg2/v_ctrl8`。
  - uni_s1＝V-uni 完全相同、只換 `--seed 1`（量雜訊）。
  - 兩者累積樣本：ctrl8 7.12M、uni_s1 5.47M（V-uni 5.39M）：回合數相同但老師賽道的回合較長，所以 ctrl8 的樣本多 32%，這是另一個差異。

## 3. 冒煙與縮放
- 冒煙（3 與 32 條老師賽道、BC＋1 輪 DAgger）：worker 端證據（每個回合 job 回傳的 worker 事實，4 個不同 pid 全部）：`module_ramp=[150.0]`、`teacher_ramp=[150.0]`、計畫的出場圈起點 n 參考 `X0[0,n]=0.0`（未套 ramp 時為 ±3–5 m）。另外 ramp 現在隨 job 傳入 worker（不再只靠 fork 繼承的全域變數）。
- 每回合時間：BC 796 回合 65.6 s（4 worker，約 0.082 s/回合牆鐘，約 357 樣本/回合）；擬合 150k 樣本‑epoch/s。每個 worker RSS ≤0.7 GB，parent HWM 2.2 GB。
- 縮放：R-G 是每條雙胞胎 BC 100／DAgger 50 回合（16 條，每輪 1600／800）。這裡是每輪**總**回合 BC 3000／DAgger 2000，攤到 484 條雙胞胎：每條約 6.2／4.1 回合（R-G 的 6%／8%），總量 1.9×／2.5×，累積樣本 5.39M（R-G 2.96M）。依冒煙估算約 2 小時／版，實測 4433 s（V-uni）、4457 s（V-hp）、4986 s（ctrl8）、3765 s（uni_s1），都 ≤3 小時。
- 記憶體：總 RSS 取樣（5 s）峰值約 7.0 GB（含 fork 共用頁重複計算，高估）；`MemAvailable` 最低 8.9 GB（≥8 GB）；systemd-run MemoryMax=12G；沒有 OOM。

- 本次補跑記憶體：ctrl8＋uni_s1 兩次訓練期間總 RSS 取樣（5 s）峰值 7.9 GB（含 fork 共用頁重複計算，高估）、`MemAvailable` 最低 18.6 GB；補評估（9 檢查點）牆鐘 9 分 35 秒；沒有 OOM。

## 4. 訓練過程摘要（`studies/rg2_eval/run/v_*/train_log.jsonl`）
V-uni：選型單獨有效數 BC 起至第 8 輪皆 1/4；+shield 2–4/4；最佳 alone＝DAgger 第 6 輪、最佳 shield＝第 8 輪（分數 407.2 並列，取先到的）。學生自跑終止率 0.18–0.33 → 0.19。
V-hp：單獨有效數第 1 輪 0/4，第 5、8 輪 2/4；最佳 alone＝第 8 輪、最佳 shield＝第 3 輪。學生自跑終止率 0.20 → 0.20。
訓練賽道監看（brandshatch/melbourne/oschersleben）：各輪多數無效。

## 5. 評估結果（`studies/rg2_eval/run/eval.json`、`tables.md`）
檢查點：rg_old＝`methods/G/artifacts/policy.npz`（sha 5c0b3bf2…，R-G 凍結版）；uni／hp／ctrl8／unis1 的 alone／shield 各一（ctrl8 的 alone 與 shield 是同一個檢查點，結果相同）。「X」＝無效。條件與 v1 評估完全相同（舊 5 個檢查點的數字重跑後與 `eval_v1.json` 相同）。B：ims 54.838（`data_aux/val_B/ims.json`@rg2-retry）、norisring 54.641（尺量，rg2-retry 20a751ab）、silverstone 127.221（v2.1 E0）、moscowraceway **110.334＝B 預測圈時（OCP 推論，非尺量）**——B 追蹤評分不合法（vx_below_5，第 2 圈 s≈3938 m）。

### validation tracks (student alone / student+shield: lap2 s or X(reason))
| ckpt | track | alone | +shield | B | alone vs B | +shield vs B |
|---|---|---|---|---|---|---|
| rg_old | ims | 60.62 | 70.37 | 54.838 | +10.5% | +28.3% |
| rg_old | norisring | X(off_track) | 72.42 | 54.641 | - | +32.5% |
| rg_old | silverstone | X(off_track) | 168.00 | 127.221 | - | +32.1% |
| rg_old | moscowraceway | X(vx_below_5) | 139.21 | 110.334 | - | +26.2% |
| uni_alone | ims | 57.81 | 69.95 | 54.838 | +5.4% | +27.6% |
| uni_alone | norisring | X(vx_below_5) | 72.25 | 54.641 | - | +32.2% |
| uni_alone | silverstone | X(vx_below_5) | 174.34 | 127.221 | - | +37.0% |
| uni_alone | moscowraceway | X(off_track) | 141.82 | 110.334 | - | +28.5% |
| uni_shield | ims | 57.82 | 69.63 | 54.838 | +5.4% | +27.0% |
| uni_shield | norisring | X(vx_below_5) | 71.61 | 54.641 | - | +31.1% |
| uni_shield | silverstone | X(vx_below_5) | 172.75 | 127.221 | - | +35.8% |
| uni_shield | moscowraceway | X(off_track) | 144.41 | 110.334 | - | +30.9% |
| hp_alone | ims | 64.01 | 70.59 | 54.838 | +16.7% | +28.7% |
| hp_alone | norisring | X(off_track) | 77.10 | 54.641 | - | +41.1% |
| hp_alone | silverstone | 134.98 | 171.40 | 127.221 | +6.1% | +34.7% |
| hp_alone | moscowraceway | X(off_track) | X(vx_below_5) | 110.334 | - | - |
| hp_shield | ims | X(off_track) | 69.87 | 54.838 | - | +27.4% |
| hp_shield | norisring | X(off_track) | 72.44 | 54.641 | - | +32.6% |
| hp_shield | silverstone | 135.98 | 170.66 | 127.221 | +6.9% | +34.1% |
| hp_shield | moscowraceway | X(off_track) | 139.93 | 110.334 | - | +26.8% |
| ctrl8_alone | ims | X(off_track) | 68.98 | 54.838 | - | +25.8% |
| ctrl8_alone | norisring | 62.16 | 73.78 | 54.641 | +13.8% | +35.0% |
| ctrl8_alone | silverstone | X(off_track) | 168.41 | 127.221 | - | +32.4% |
| ctrl8_alone | moscowraceway | X(off_track) | 140.93 | 110.334 | - | +27.7% |
| ctrl8_shield | ims | X(off_track) | 68.98 | 54.838 | - | +25.8% |
| ctrl8_shield | norisring | 62.16 | 73.78 | 54.641 | +13.8% | +35.0% |
| ctrl8_shield | silverstone | X(off_track) | 168.41 | 127.221 | - | +32.4% |
| ctrl8_shield | moscowraceway | X(off_track) | 140.93 | 110.334 | - | +27.7% |
| unis1_alone | ims | 57.45 | 69.98 | 54.838 | +4.8% | +27.6% |
| unis1_alone | norisring | X(off_track) | 71.40 | 54.641 | - | +30.7% |
| unis1_alone | silverstone | 134.90 | 173.39 | 127.221 | +6.0% | +36.3% |
| unis1_alone | moscowraceway | X(off_track) | 143.68 | 110.334 | - | +30.2% |
| unis1_shield | ims | 59.72 | 70.25 | 54.838 | +8.9% | +28.1% |
| unis1_shield | norisring | 59.05 | 71.74 | 54.641 | +8.1% | +31.3% |
| unis1_shield | silverstone | X(off_track) | 174.54 | 127.221 | - | +37.2% |
| unis1_shield | moscowraceway | X(off_track) | 143.51 | 110.334 | - | +30.1% |

### counts (valid / n): teacher8 | unseen9 | val4, alone and +shield
| ckpt | t8 alone | t8 +shield | unseen9 alone | unseen9 +shield | val4 alone | val4 +shield | backup_frac mean (train17 +shield) |
|---|---|---|---|---|---|---|---|
| rg_old | 6/8 | 8/8 | 0/9 | 9/9 | 1/4 | 4/4 | 0.140 |
| uni_alone | 2/8 | 6/8 | 0/9 | 7/9 | 1/4 | 4/4 | 0.219 |
| uni_shield | 2/8 | 6/8 | 0/9 | 8/9 | 1/4 | 4/4 | 0.231 |
| hp_alone | 3/8 | 5/8 | 0/9 | 4/9 | 2/4 | 3/4 | 0.244 |
| hp_shield | 1/8 | 7/8 | 0/9 | 6/9 | 1/4 | 4/4 | 0.224 |
| ctrl8_alone | 5/8 | 8/8 | 0/9 | 9/9 | 1/4 | 4/4 | 0.124 |
| ctrl8_shield | 5/8 | 8/8 | 0/9 | 9/9 | 1/4 | 4/4 | 0.124 |
| unis1_alone | 1/8 | 5/8 | 0/9 | 7/9 | 2/4 | 4/4 | 0.231 |
| unis1_shield | 1/8 | 5/8 | 0/9 | 5/9 | 2/4 | 4/4 | 0.249 |

eval.json rows: students 378 (val 72, train 306), teacher 8

（teacher8＝brandshatch、melbourne、oschersleben、sakhir、saopaulo、sepang、spielberg、zandvoort；unseen9＝其餘 9 條訓練賽道；val4＝ims、norisring、silverstone、moscowraceway。）

### min margin (m) of VALID alone runs, per ckpt: val tracks and teacher8 (teacher8 row also the teacher)
rg_old val: [('ims', 1.5)] | teacher8: [('melbourne', 0.58), ('oschersleben', 1.09), ('sakhir', 0.97), ('saopaulo', 0.25), ('spielberg', 0.99), ('zandvoort', 0.64)]
uni_alone val: [('ims', 0.6)] | teacher8: [('oschersleben', 0.36), ('spielberg', 0.43)]
uni_shield val: [('ims', 0.6)] | teacher8: [('saopaulo', 0.14), ('spielberg', 0.43)]
hp_alone val: [('ims', 0.34), ('silverstone', 0.51)] | teacher8: [('brandshatch', 0.59), ('oschersleben', 0.44), ('spielberg', 0.25)]
hp_shield val: [('silverstone', 0.3)] | teacher8: [('spielberg', 0.17)]
ctrl8_alone val: [('norisring', 0.53)] | teacher8: [('melbourne', 0.57), ('oschersleben', 0.8), ('sakhir', 0.95), ('spielberg', 0.86), ('zandvoort', 0.85)]
ctrl8_shield val: [('norisring', 0.53)] | teacher8: [('melbourne', 0.57), ('oschersleben', 0.8), ('sakhir', 0.95), ('spielberg', 0.86), ('zandvoort', 0.85)]
unis1_alone val: [('ims', 0.88), ('silverstone', 0.34)] | teacher8: [('oschersleben', 0.57)]
unis1_shield val: [('ims', 0.53), ('norisring', 0.06)] | teacher8: [('brandshatch', 0.43)]
teacher min_margin: {'brandshatch': 1.86, 'melbourne': 1.88, 'oschersleben': 1.89, 'sakhir': 1.8, 'saopaulo': 1.86, 'sepang': 1.84, 'spielberg': 1.76, 'zandvoort': 1.85}

### valid alone gap vs teacher on teacher8 (valid points only)
rg_old [('melbourne', 4.2), ('oschersleben', 3.0), ('sakhir', 3.2), ('saopaulo', 4.0), ('spielberg', 3.7), ('zandvoort', 2.4)]
uni_alone [('oschersleben', 0.1), ('spielberg', -0.1)]
uni_shield [('saopaulo', 1.3), ('spielberg', 0.7)]
hp_alone [('brandshatch', 0.5), ('oschersleben', 1.1), ('spielberg', -0.1)]
hp_shield [('spielberg', 0.4)]
ctrl8_alone [('melbourne', 5.1), ('oschersleben', 3.6), ('sakhir', 5.5), ('spielberg', 4.0), ('zandvoort', 4.3)]
ctrl8_shield [('melbourne', 5.1), ('oschersleben', 3.6), ('sakhir', 5.5), ('spielberg', 4.0), ('zandvoort', 4.3)]
unis1_alone [('oschersleben', -0.4)]
unis1_shield [('brandshatch', 0.7)]

### teacher tracks (8 R-G): teacher lap2 vs students (alone / +shield)
| track | teacher | rg_old alone/+sh | uni_alone alone/+sh | uni_shield alone/+sh | hp_alone alone/+sh | hp_shield alone/+sh | ctrl8_alone alone/+sh | ctrl8_shield alone/+sh | unis1_alone alone/+sh | unis1_shield alone/+sh |
|---|---|---|---|---|---|---|---|---|---|---|
| brandshatch | 96.06 | X(off_track)/111.36 | X(off_track)/107.27 | X(off_track)/108.26 | 96.57/108.55 | X(off_track)/109.31 | X(off_track)/108.87 | X(off_track)/108.87 | X(off_track)/111.18 | 96.75/111.74 |
| melbourne | 129.93 | 135.32/155.69 | X(off_track)/163.39 | X(off_track)/164.21 | X(off_track)/159.72 | X(vx_below_5)/159.41 | 136.59/157.49 | 136.59/157.49 | X(off_track)/X(vx_below_5) | X(vx_below_5)/165.66 |
| oschersleben | 100.34 | 103.35/112.88 | 100.46/112.63 | X(off_track)/118.94 | 101.43/X(vx_below_5) | X(vx_below_5)/113.59 | 103.98/114.57 | 103.98/114.57 | 99.96/113.67 | X(off_track)/118.26 |
| sakhir | 130.01 | 134.18/156.64 | X(vx_below_5)/X(vx_below_5) | X(off_track)/X(off_track) | X(vx_below_5)/X(off_track) | X(vx_below_5)/161.50 | 137.10/157.06 | 137.10/157.06 | X(off_track)/X(off_track) | X(off_track)/X(off_track) |
| saopaulo | 103.61 | 107.80/125.72 | X(off_track)/128.88 | 104.99/125.86 | X(off_track)/126.37 | X(off_track)/127.04 | X(off_track)/125.99 | X(off_track)/125.99 | X(off_track)/130.51 | X(vx_below_5)/X(off_track) |
| sepang | 136.28 | X(vx_below_5)/163.55 | X(vx_below_5)/X(vx_below_5) | X(vx_below_5)/166.39 | X(vx_below_5)/X(vx_below_5) | X(off_track)/X(off_track) | X(off_track)/165.88 | X(off_track)/165.88 | X(off_track)/X(off_track) | X(off_track)/X(off_track) |
| spielberg | 99.75 | 103.43/112.55 | 99.66/112.82 | 100.42/X(vx_below_5) | 99.63/113.32 | 100.20/112.48 | 103.74/113.74 | 103.74/113.74 | X(vx_below_5)/113.10 | X(vx_below_5)/113.29 |
| zandvoort | 112.45 | 115.16/126.82 | X(vx_below_5)/129.17 | X(vx_below_5)/128.10 | X(vx_below_5)/129.95 | X(off_track)/126.64 | 117.24/126.35 | 117.24/126.35 | X(off_track)/129.82 | X(off_track)/128.10 |

## 6. 差距三段拆解
- 學生 vs 老師（teacher8，老師用 ramp 150，同口徑，只比學生單獨有效的點）：舊學生 +2.4～+4.2%；ctrl8 +3.6～+5.5%；新學生（V-uni／V-hp／uni_s1）−0.4～+1.3%（10 點）。後者有倖存者偏差（只有掉出賽道少的點才進表），不是「更貼近老師」。驗證賽道沒有老師，這一段無法量，也**沒有證據**說新學生已接近老師上限。
- 老師 vs B（只在訓練賽道有，引用 `rg_phaseB_v2.md` §2，非本次量測）：sakhir +3.9%、oschersleben +7.3%、brandshatch +6.0%。
- 學生 vs B（驗證，單獨有效的點）：ims +4.8～+16.7%、norisring +8.1%（unis1_shield）～+13.8%（ctrl8）、silverstone +6.0～+6.9%；其餘無效。加 shield 是 +25～+37%（moscowraceway 為對預測分母）。
## 7. 限制
單種子（僅 V-uni 有第二個種子 uni_s1，其餘單種子）；選型分數在輪次間大幅跳動且有並列；驗證組已用於選型；moscowraceway 分母是預測值；輔助老師未做 teacher_eval 驗收；結果為 unaudited；ctrl8 的單獨／shield 檢查點相同；ctrl8 對舊學生仍有 ramp、選型、回合量差異；邊距風格與資料稀釋無法由現有實驗分開（需要「輔助賽道但 teacher8 回合量加大」或「輔助賽道 2.0 m 邊距」的對照）。
## 8. 檔案
`methods/G/{aux_tracks,train,dagger,teach}.py`、`methods/G/tests/test_aux.py`、`studies/rg2_eval/{eval_students,tables}.py`、`studies/rg2_eval/run/`（四版 npz 檢查點各 0.6 MB、train_log、config、summary、eval.json、tables.md；`eval_v1.json`／`tables_v1.md` 為第一次評估）。`best*.pt` 在 `.scratch/rg2/v_*/`（未入 git）。
