# R-G2 補充實驗 V-w8：提高 teacher8 份額（附錄性質，不改 `rg2_v2.md`）

不涉及測試組（suzuka、monza、spa、budapest）；未讀、未評、未上傳。驗證組 B 只用於報告差距，沒有用在選型或訓練（`--select alone` 只用訓練時的 val 監看分數，與 B 無關，同 V-uni）。

## 1. 設定

**事實。** V-w8 與 V-uni 的差別只有回合份額：
- 資料：8 條 R-G 老師賽道＋234 條輔助賽道，全部鏡射（484 條雙胞胎）；launch ramp 150 m；`--select alone`；seed 0；每輪總預算相同（BC 3000、DAgger 2000）；BC 40 epoch、DAgger 8 輪×20 epoch。
- 份額：teacher8 的雙胞胎合計 50%（每條 6.25%，約為 V-uni 的 8/242=3.3% 的 1.9 倍），234 條輔助賽道平分另外 50%（每條約 0.21%）。
- 程式：`train.py` 既有參數做不到（`uniform` 全部等分；`hp` 會用 exp(λz) 傾斜輔助賽道，不是平分）。加了一個參數 `--teacher-share`（預設 None，`uniform` 模式下才生效；未給時走原路徑，行為不變）。改動只有 `methods/G/aux_tracks.py` 的 `shares()` 多一個 `teacher_share` 參數與一個分支、`methods/G/train.py` 多一個 argparse 選項並傳入。指令腳本：`studies/rg2_eval/run/cmds/run_w8.sh`。
- 評估：`studies/rg2_eval/eval_students.py`，與先前同一程式、同一設定（行程內 2 圈 lap2、shield 設定 CFG、21 賽道×2 模式）。V-w8 的 alone 與 shield 兩個檢查點都評；rg_old 同批重跑，與先前 `eval.json` 逐筆一致（有效與否、圈速相同，0 筆不同），所以其他 8 個檢查點的列直接取自既有 `eval.json`，沒有重評。老師欄也取自既有結果。合併檔 `studies/rg2_eval/run/eval_w8.json`，表 `tables_w8.md`（`tables.py` 只改了名稱清單，加入 w8 兩欄；對舊 `eval.json` 重產的表與 `tables.md` 一致）。
- val_used：評估次數 9、跑的次數 108（`summary.json`；9 輪×12 跑，與 V-uni 同）。

## 2. 結果

**有效數（有效／n，單獨 · +shield）。** teacher8＝brandshatch、melbourne、oschersleben、sakhir、saopaulo、sepang、spielberg、zandvoort；unseen9＝其餘 9 條訓練賽道；val4＝ims、norisring、silverstone、moscowraceway。

| 檢查點 | teacher8 | unseen9 | val4 |
|---|---|---|---|
| rg_old（R-G 舊學生） | 6/8 · 8/8 | 0/9 · 9/9 | 1/4 · 4/4 |
| uni_alone（V-uni） | 2/8 · 6/8 | 0/9 · 7/9 | 1/4 · 4/4 |
| uni_s1_alone（V-uni seed 1） | 1/8 · 5/8 | 0/9 · 7/9 | 2/4 · 4/4 |
| ctrl8（無輔助賽道） | 5/8 · 8/8 | 0/9 · 9/9 | 1/4 · 4/4 |
| **w8_alone（V-w8）** | **6/8 · 8/8** | 0/9 · 7/9 | **2/4 · 4/4** |
| w8_shield（V-w8 另一檢查點） | 4/8 · 7/8 | 0/9 · 8/9 | 2/4 · 4/4 |

**val4 學生單獨圈時與對 B 的差距。** B：ims 54.838、norisring 54.641、silverstone 127.221、moscowraceway 110.334（最後一個是 OCP 預測值，不是尺量）。

| 檢查點 | ims | norisring | silverstone | moscowraceway |
|---|---|---|---|---|
| rg_old | 60.62（+10.5%） | X(off_track) | X(off_track) | X(vx_below_5) |
| uni_alone | 57.81（+5.4%） | X | X | X |
| uni_s1_alone | 57.45（+4.8%） | X | 134.90（+6.0%） | X |
| ctrl8 | X | 62.16（+13.8%） | X | X |
| **w8_alone** | **58.60（+6.9%）** | **58.36（+6.8%）** | X(off_track) | X(off_track) |

V-w8 alone 在 val4 的 +shield：ims 69.94（+27.5%）、norisring 69.69（+27.5%）、silverstone 171.79（+35.0%）、moscowraceway 143.52（+30.1%），與其他學生同量級（+25.8%～+41.1%）。

**最小邊距（有效單獨跑，m）。** 老師在 teacher8 為 1.76–1.89。
- rg_old teacher8：0.25–1.09（6 條）；ctrl8：0.57–0.95（5 條）；V-uni：0.36、0.43（2 條）。
- **w8_alone teacher8：brandshatch 1.5、oschersleben 1.18、saopaulo 1.03、spielberg 0.91、sepang 0.59、zandvoort 0.40（6 條）**；val：ims 0.82、norisring 0.43。
- 有效單獨跑對老師圈速的差距（teacher8，6 條）：+0.7%～+1.2%（舊學生 +2.4%～+4.2%，同口徑）。

**teacher8 無效的 2 條（w8_alone）：** melbourne（off_track）、sakhir（off_track）。

## 3. 事實與推論

**事實。**
1. teacher8 單獨有效數 6/8，等於舊學生，高於 ctrl8（5/8）、V-uni（2/8）、uni_s1（1/8）。
2. val4 單獨有效 2/4（ims、norisring），差距 +6.9%、+6.8%，未達 ≤5%；V-uni 與 uni_s1 的 ims 單獨分別為 +5.4%、+4.8%（較好），但那兩顆在 norisring 無效。有效格的最小差距沒有被 V-w8 刷新。
3. silverstone 與 moscowraceway 單獨仍無效；unseen9 單獨仍是 0/9。
4. V-w8 的 teacher8 有效跑的邊距（0.40–1.5 m，其中 4 條 ≥0.9 m）大於 V-uni（0.36、0.43）。
5. 單種子。種子差先前由 V-uni 與 uni_s1 一對估出（teacher8 約 1 條）。

**推論（未直接驗證）。**
1. teacher8 的退步與回合份額被稀釋有關：份額從 3.3% 提到 6.25%/條、同時保留全部輔助賽道，teacher8 就從 2/8 回到 6/8，高於 ctrl8。這支持 `rg2_v2.md` §6 第一條的「稀釋」一半；但 V-w8 沒有改邊距風格，所以也間接說明 1.0 m 邊距輔助賽道本身並不會把 teacher8 壓低到 2/8，只要份額夠。這是單種子的方向性證據，6/8 對 5/8 的一條差距在種子雜訊內。
2. 驗證組方面，V-w8 只與 V-uni、uni_s1 持平（2/4，+4.8%～+7%），沒有看到 teacher8 的改善外溢到 val4。目標 (a)（學生單獨距 B ≤5%）仍未達成。
3. 以 val4 為目標時，teacher8 份額不是主要槓桿；val4 的失敗（off_track、vx_below_5）更像是缺乏對沒看過賽道的泛化，與 unseen9 單獨 0/9 一致。

## 4. 對 `rg2_v2.md` §7 建議的影響

- **§7 第 1 點**（新學生在 teacher8 上比舊學生差）：對 V-w8 不再成立；V-w8 在 teacher8 與舊學生持平（6/8），邊距比 V-uni 大。這個理由可以弱化為「V-uni／uni_s1 這個設定較弱，V-w8 補回」。
- **§7 第 2 點**（驗證組 +shield 差距沒有比舊學生好）：仍成立，V-w8 +27.5%～+35.0% 在原範圍內。
- **§7 第 3 點**（現在評測試組會量到機制未解的模型）：削弱一半（teacher8 退步的機制有了一個單種子支持的解釋）；但 val4 沒有改善，所以「先不要評」的結論仍維持，理由改以 val4 沒有達 (a)、unseen9 單獨 0/9 為主。
- **實驗優先序**：第 2 項（提高 R-G 8 條權重）已做一版，結果為 teacher8 回復但 val4 不變。因此第 1 項（2.0 m 邊距輔助賽道）對 teacher8 的必要性降低；若目標是 val4 與 unseen，應優先第 4 項（對 V-w8 與 ctrl8 補種子，確認 6/8 與 2/4 是否可重現）與第 3 項（加大預算）。建議每項先寫好判準：例如「val4 單獨 ≥3/4 且其中至少 2 條 ≤5%，且兩顆種子都出現」。
- 作者若要選一個候選送測試組，V-w8 alone 在 teacher8 不輸舊學生、邊距較大，但 val4 單獨與舊學生差距在雜訊內；單種子下我不建議因此改變「先不評」。決定權在作者。

## 5. 檔案

`reports/student/rg2_addendum_w8.md`；`studies/rg2_eval/run/v_w8/`（`policy_alone.npz`、`policy_shield.npz`、config、summary、train_log）；`studies/rg2_eval/run/{eval_w8.json,tables_w8.md}`；`studies/rg2_eval/run/cmds/run_w8.sh`。`.pt` 與 log 在 `.scratch/`（未入 git）。牆鐘：訓練 4196 s，評估 3 分 24 秒。記憶體：訓練期間總 RSS 峰值約 6.7 GB（parent 峰值 2.3 GB），MemAvailable 最低 11.2 GB。
