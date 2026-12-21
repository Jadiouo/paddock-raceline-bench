# R-G2（輔助賽道老師重訓學生）最終報告：要不要拿測試組評一次

分支 `rg2-train`（基底 commit `86bb07f3`），日期 2026-10-19。尺：`RULER OK 8e99db80fce92f7a0d92d81c6217a643e33469c7f1db383d4285687b285c7440`（寫完後重跑，見附錄 C）。**所有數字都是行程內模擬量測，不是 harness 官方評分；驗證組已用於選型，所以驗證數字不是獨立估計。沒有讀、用、評測試賽道（suzuka、monza、spa、budapest）的資料；本報告不含任何測試組數字（`rg_v2.md` 內有 R-G 舊版的測試組成績，本報告不引用）。所有結果「暫定，不排名」。** 數字來源：`reports/student/rg2_train_results.md`（下稱「結果草稿」）、`studies/rg2_eval/run/{eval.json,tables.md}`、`report/rg2_teacher_cost.md`、`report/rg2_progress.md`、`report/rg_phaseB_v2.md`（`rg_v2.md` 只用來確認 R-G 的方法描述，不引用其中任何測試組成績）、rg2-retry 分支的 `data_aux/val_B/*.json`。標「事實」＝可從檔案追到；標「推論」＝我們的解讀，沒有直接驗證；標「估計」＝外推。

## 0. 後續補充（2026-10-20，三份附錄的摘要；本文 §1–§8 維持 10-19 封版內容）

下面三份附錄都只跑了一個種子。其中 val4 的成績，是在「用 val4 選出來的檢查點」上量的，所以偏樂觀，只能當上界。

- **V-w8**（`reports/student/rg2_addendum_w8.md`）：保留 234 條，teacher8 的份額提到 50%。
  - teacher8 回到 6/8，val4 單獨 2/4（ims +6.9%、norisring +6.8%）。
  - 結論：teacher8 退步的主因是稀釋。
- **FT8、GA/OA**（`reports/student/rg2_addendum_ft_go.md`）：
  - FT8（先用輔助賽道預訓練，再用 8 條微調）：teacher8 8/8，但 unseen9 和 val4 都沒有改善。
  - GA/OA（60 條生成賽道對 60 條 OSM 賽道）：兩組的差異在種子雜訊範圍內，看不出哪一類好。
- **254 條**（`reports/student/rg2_addendum_254.md`）：老師示範加上重試救回的 20 條合法賽道，共 254 條。
  - V254：val4 單獨 2/4（ims +7.7%、silverstone +7.1%），和 V-w8 持平。
  - V254-hp（急彎加權）：val4 單獨 2/4（+9.1%、+7.2%），依判準是退步。但兩版的 teacher8 份額不同，這組消融有混淆，急彎加權的效果整體無法判斷。
- **更新後的結論**：
  - 目標 (a) 仍然沒有達成。最接近的仍是 §1 的 uni_s1 ims +4.8%（單點），254 條的最好成績是 +7.1%。
  - 再加輔助賽道、調抽樣份額，都沒有讓驗證組更接近 B。
  - 測試組的建議不變：**先不評**。下一步建議改學生端（模型容量、觀測）並多跑幾個種子，方向由作者決定。

## 1. 結論

1. **目標 (a)「學生單獨對 B ≤5%」沒有達成。**（事實）驗證組 4 條中，學生單獨有效的點：ims 4.8–16.7%、norisring 8.1–13.8%、silverstone 6.0–6.9%，moscowraceway 全部無效。
2. **唯一 <5% 的點是 uni_s1（alone 檢查點）的 ims +4.8%（57.45 s 對 54.838 s），不算達標。**（事實）同一檢查點在 norisring 無效（off_track）、silverstone +6.0%、moscowraceway 無效（off_track）；同一個 uni_s1 的另一個檢查點 ims 為 +8.9%；驗證組又已用於選型。
3. **輔助賽道沒有幫學生變好，反而讓 teacher8 上的單獨表現變差。** 事實：teacher8（有老師計畫的 8 條 R-G 賽道）單獨有效數，舊學生 6/8、ctrl8 5/8、加了輔助賽道的 V-uni 2/8、V-hp 3/8（shield 檢查點 1/8）、uni_s1 1/8；unseen9 單獨所有學生都是 0/9；val4 單獨 1–2/4（舊 1/4）。推論：ctrl8（只拿掉輔助賽道、其餘照 V-uni）在 teacher8 回到 5/8，差距（2–4 條）大於種子間差距（約 1 條），所以退步與「加入輔助賽道」同時出現。ctrl8 排除的是預算總量、ramp 與選型（ctrl8 與 V-uni 這三項相同）；「回合量被稀釋」本來就是加入輔助賽道的一部分（每條賽道只剩 R-G 的 6–8%），並帶來 1.0 m 邊距，這兩者分不開（§6）。依據只有單種子（種子差只由一對估出），這是方向一致的證據，不是因果檢定。
4. **急彎加權（V-hp 對 V-uni）無法判斷**（§4）。
5. **建議：先不要拿測試組評一次**（§7）。理由：現在的新學生在 teacher8 上比舊學生差，驗證組沒有明顯改善，評了只會用掉唯一一次機會，量到一個機制未解的模型：它在訓練賽道（teacher8）上明顯較弱，在驗證賽道上與舊學生在雜訊內持平，這個差別對沒看過的測試賽道是否成立，目前不知道。

## 2. 驗證組差距表

**欄位與口徑。** 「學生單獨」＝不帶 shield 的行程內 2 圈 lap2；「學生＋shield」＝同一檢查點加 R-G 的 shield 設定；差距＝(lap2 ÷ B − 1)。X(原因)＝無效圈，沒有圈速，差距寫「-」。「alone／shield 檢查點」＝訓練時依兩種選型分數各留的檢查點（ctrl8 兩者是同一個檔，結果相同）。R-G 舊學生＝`methods/G/artifacts/policy.npz`（sha256 開頭 5c0b3bf2，R-G 凍結版），用與新檢查點相同的評估程式重跑；其 5 個舊檢查點數字與 `eval_v1.json` 一致（結果草稿 §5）。每格單種子（uni_s1 除外為第二顆種子）。

**B 的來源與口徑（四條不同，請逐條看）：**
- ims 54.838 s、norisring 54.641 s：**尺量 lap2**（rg2-retry 分支 `data_aux/val_B/ims.json`、`norisring.json`；管線＝R-B2 W3 計畫＋policy_e0 追蹤器，尺 v2.1 8e99db80；norisring 入庫 commit 20a751ab）。
- silverstone 127.221 s：**尺量 lap2，v2.1 E0**（固定計畫的 R-B2 追蹤器；`data_aux/val_B/silverstone.json`@rg2-retry；同檔註記 R-B3 E2 為 127.422 s，本報告未使用）。來源依結果草稿「silverstone 127.221（v2.1 E0）」。
- moscowraceway 110.334 s：**OCP 預測圈時 T_ocp，不是尺量**（`data_aux/val_B/moscowraceway.json`）。B 追蹤器評分失敗（`valid=false`，`vx_below_5`，t=116.519 s、s=3937.7 m），沒有尺量圈時。預測值與尺量值的差（同一批 B 檔）：ims 預測 54.762 對尺量 54.838（預測低 0.14%）、norisring 54.202 對 54.641（預測低 0.80%）。所以 moscowraceway 用預測值當分母，差距**大約多算 0.1–0.8%**（推論：假設 moscowraceway 的預測偏差與前兩條同量級）。moscowraceway 的學生單獨全部無效，所以此偏差只影響「＋shield」欄。
- B 是專精方法（看得到目標賽道、離線求解），不是通才，只作參考，不排名。**B 不用於訓練、老師或檢查點選型**（查 `methods/G/train.py` 確認：選型分數是 `1 + T_ref/lap2`，T_ref 是參考控制器的 lap 2，程式不讀 `val_B`）；B 只出現在這份報告的差距表。


**ims**　B ＝ 54.838 s；尺量 lap2（`data_aux/val_B/ims.json`@rg2-retry）

| 檢查點 | 學生單獨 | 單獨對 B | 學生＋shield | +shield 對 B | B |
|---|---|---|---|---|---|
| R-G 舊學生（凍結） | 60.62 | +10.5% | 70.37 | +28.3% | 54.838 |
| V-uni（alone 檢查點） | 57.81 | +5.4% | 69.95 | +27.6% | 54.838 |
| V-uni（shield 檢查點） | 57.82 | +5.4% | 69.63 | +27.0% | 54.838 |
| V-hp（alone 檢查點） | 64.01 | +16.7% | 70.59 | +28.7% | 54.838 |
| V-hp（shield 檢查點） | X(off_track) | - | 69.87 | +27.4% | 54.838 |
| ctrl8（alone＝shield 同一檢查點） | X(off_track) | - | 68.98 | +25.8% | 54.838 |
| uni_s1（alone 檢查點） | 57.45 | +4.8% | 69.98 | +27.6% | 54.838 |
| uni_s1（shield 檢查點） | 59.72 | +8.9% | 70.25 | +28.1% | 54.838 |

**norisring**　B ＝ 54.641 s；尺量 lap2（`data_aux/val_B/norisring.json`@rg2-retry）

| 檢查點 | 學生單獨 | 單獨對 B | 學生＋shield | +shield 對 B | B |
|---|---|---|---|---|---|
| R-G 舊學生（凍結） | X(off_track) | - | 72.42 | +32.5% | 54.641 |
| V-uni（alone 檢查點） | X(vx_below_5) | - | 72.25 | +32.2% | 54.641 |
| V-uni（shield 檢查點） | X(vx_below_5) | - | 71.61 | +31.1% | 54.641 |
| V-hp（alone 檢查點） | X(off_track) | - | 77.10 | +41.1% | 54.641 |
| V-hp（shield 檢查點） | X(off_track) | - | 72.44 | +32.6% | 54.641 |
| ctrl8（alone＝shield 同一檢查點） | 62.16 | +13.8% | 73.78 | +35.0% | 54.641 |
| uni_s1（alone 檢查點） | X(off_track) | - | 71.40 | +30.7% | 54.641 |
| uni_s1（shield 檢查點） | 59.05 | +8.1% | 71.74 | +31.3% | 54.641 |

**silverstone**　B ＝ 127.221 s；尺量 lap2，v2.1 E0（固定計畫的 R-B2 追蹤器；`data_aux/val_B/silverstone.json`@rg2-retry；同檔註記 R-B3 E2 為 127.422 s，未用）

| 檢查點 | 學生單獨 | 單獨對 B | 學生＋shield | +shield 對 B | B |
|---|---|---|---|---|---|
| R-G 舊學生（凍結） | X(off_track) | - | 168.00 | +32.1% | 127.221 |
| V-uni（alone 檢查點） | X(vx_below_5) | - | 174.34 | +37.0% | 127.221 |
| V-uni（shield 檢查點） | X(vx_below_5) | - | 172.75 | +35.8% | 127.221 |
| V-hp（alone 檢查點） | 134.98 | +6.1% | 171.40 | +34.7% | 127.221 |
| V-hp（shield 檢查點） | 135.98 | +6.9% | 170.66 | +34.1% | 127.221 |
| ctrl8（alone＝shield 同一檢查點） | X(off_track) | - | 168.41 | +32.4% | 127.221 |
| uni_s1（alone 檢查點） | 134.90 | +6.0% | 173.39 | +36.3% | 127.221 |
| uni_s1（shield 檢查點） | X(off_track) | - | 174.54 | +37.2% | 127.221 |

**moscowraceway**　B ＝ 110.334 s；**OCP 預測圈時 T_ocp，非尺量**（`data_aux/val_B/moscowraceway.json`@rg2-retry）

| 檢查點 | 學生單獨 | 單獨對 B | 學生＋shield | +shield 對 B | B |
|---|---|---|---|---|---|
| R-G 舊學生（凍結） | X(vx_below_5) | - | 139.21 | +26.2% | 110.334 |
| V-uni（alone 檢查點） | X(off_track) | - | 141.82 | +28.5% | 110.334 |
| V-uni（shield 檢查點） | X(off_track) | - | 144.41 | +30.9% | 110.334 |
| V-hp（alone 檢查點） | X(off_track) | - | X(vx_below_5) | - | 110.334 |
| V-hp（shield 檢查點） | X(off_track) | - | 139.93 | +26.8% | 110.334 |
| ctrl8（alone＝shield 同一檢查點） | X(off_track) | - | 140.93 | +27.7% | 110.334 |
| uni_s1（alone 檢查點） | X(off_track) | - | 143.68 | +30.2% | 110.334 |
| uni_s1（shield 檢查點） | X(off_track) | - | 143.51 | +30.1% | 110.334 |


**摘要（事實）：** 學生單獨有效格數（四條 × 8 個檢查點＝32 格，ctrl8 計一次）：舊學生 1/4 條（ims）；V-uni 兩個檢查點各 1/4；V-hp alone 2/4、shield 檢查點 1/4；ctrl8 1/4；uni_s1 alone 2/4、shield 2/4。學生＋shield 全部 4/4 有效（V-hp alone 的 moscowraceway 無效，3/4），差距 +25.8% 至 +41.1%（moscowraceway 為對預測分母）；新檢查點的 +shield 沒有比舊學生（+26.2% 至 +32.5%）好；+shield 備援占比（訓練 17 條平均，`tables.md`）舊學生 0.140、ctrl8 0.124、新學生 0.219–0.249，新學生較依賴備援。

### 差距三段拆解

| 段 | 能否量到 | 數字（事實） | 備註 |
|---|---|---|---|
| ① 學生對老師 | 只在 teacher8（有老師）；**驗證賽道量不到**（驗證賽道沒有老師，老師只解了 8 條 R-G 訓練賽道＋輔助賽道） | 學生單獨有效點對老師（老師同樣用 launch ramp 150）：舊學生 +2.4～+4.2%（6 點）；ctrl8 +3.6～+5.5%（5 點）；V-uni／V-hp／uni_s1 −0.4～+1.3%（10 點，含 alone／shield 兩檢查點重複） | 新學生的 10 點有**倖存者偏差**：只有沒出軌的點才有數字（teacher8 單獨有效僅 1–3/8），不能解讀為「更貼近老師」，也沒有證據說已接近老師上限 |
| ② 老師對 B | 只在少數訓練賽道，**引用既有報告，非本次量測**（`report/rg_phaseB_v2.md` §2）；驗證賽道量不到（沒有老師） | sakhir +3.9%、oschersleben +7.3%、brandshatch +6.0%（邊距 2.0 m 老師對名義 OCP 追蹤 B） | 其他 teacher8 賽道該報告寫「找不到」 |
| ③ 學生對 B | 驗證組有效點 | ims +4.8～+16.7%、norisring +8.1～+13.8%、silverstone +6.0～+6.9%、moscowraceway 無有效點 | 三段來自不同賽道集合，**不能相加成一條鏈** |

另一個口徑差（事實，請勿誤讀）：`rg_phaseB_v2.md` §2 寫「學生對老師在訓練賽道約 +0.2–0.4%」，那是 phase B 的 DAgger 最佳檢查點在 3 條監看賽道的結果（96.5 對 96.1 等），不是凍結的 R-G 學生；本表的舊學生 +2.4～+4.2% 是凍結檢查點單獨有效點。兩者檢查點與賽道不同，沒有互相矛盾，但不要混用。

## 3. 和 R-G 舊學生的對照

**有效數（有效／n；單獨 ／ 加 shield；事實，`eval.json`，結果草稿 §5）。** teacher8＝brandshatch、melbourne、oschersleben、sakhir、saopaulo、sepang、spielberg、zandvoort；unseen9＝其餘 9 條訓練賽道；val4＝ims、norisring、silverstone、moscowraceway。

| 檢查點 | teacher8 單獨 | teacher8 +shield | unseen9 單獨 | unseen9 +shield | val4 單獨 | val4 +shield |
|---|---|---|---|---|---|---|
| R-G 舊學生 | 6/8 | 8/8 | 0/9 | 9/9 | 1/4 | 4/4 |
| V-uni alone | 2/8 | 6/8 | 0/9 | 7/9 | 1/4 | 4/4 |
| V-uni shield | 2/8 | 6/8 | 0/9 | 8/9 | 1/4 | 4/4 |
| V-hp alone | 3/8 | 5/8 | 0/9 | 4/9 | 2/4 | 3/4 |
| V-hp shield | 1/8 | 7/8 | 0/9 | 6/9 | 1/4 | 4/4 |
| ctrl8（兩檢查點同檔） | 5/8 | 8/8 | 0/9 | 9/9 | 1/4 | 4/4 |
| uni_s1 alone | 1/8 | 5/8 | 0/9 | 7/9 | 2/4 | 4/4 |
| uni_s1 shield | 1/8 | 5/8 | 0/9 | 5/9 | 2/4 | 4/4 |

**最小邊距（有效單獨跑的最小離邊距離，m；事實，`tables.md`）。** 同樣兩條賽道 oschersleben／spielberg：

| 檢查點 | oschersleben | spielberg |
|---|---|---|
| 老師（邊距 2.0 m 計畫） | 1.89 | 1.76 |
| R-G 舊學生 | 1.09 | 0.99 |
| ctrl8 | 0.80 | 0.86 |
| V-uni alone | 0.36 | 0.43 |
| V-hp alone | 0.44 | 0.25 |
| uni_s1 alone | 0.57 | 無效（無數字） |

所有加了輔助賽道的新檢查點在 teacher8 的有效單獨跑，最小邊距全域範圍 0.14–0.59 m（uni_shield 的 saopaulo 0.14 為最小）；舊學生 0.25–1.09 m、ctrl8 0.57–0.95 m。另外 spielberg 上 V-uni alone 99.66 s、V-hp alone 99.63 s，比 2.0 m 邊距老師的 99.75 s 還快。

解讀（**推論，未直接驗證**）：新學生學到較貼邊的風格（輔助老師邊距 1.0 m），而 ctrl8 保持 0.8–0.9 m，所以「貼邊」與輔助賽道同時出現；ctrl8 沒有輔助賽道（也就沒有稀釋）時邊距維持 0.8–0.9 m；加了輔助賽道後降到 0.14–0.59 m。稀釋或 1.0 m 邊距風格都可以解釋這個差，本實驗分不開（§6）。

**雜訊尺度（事實）：** 同設定換種子（V-uni 對 uni_s1）：teacher8 單獨 2/8 對 1/8；val4 單獨 1/4 對 2/4；unseen9 +shield 8/9（uni_shield）對 5/9（uni_s1 shield）、7/9 對 7/9（兩個 alone 檢查點）。種子間差：單獨約 1 條，+shield 0–3 條（只有一對種子，這只能排除大差距，不能當成雜訊分布）。

## 4. 急彎加權消融（V-hp 對 V-uni）

**設定差別（事實，結果草稿 §2）。** 兩版資料與參數相同（8 條 R-G 老師＋234 條輔助老師，全部加鏡射，共 484 條雙胞胎；launch ramp 150 m；seed 0；BC 40 epoch、DAgger 8 輪×20 epoch；`--select alone`），只差回合分配：V-uni 每條老師賽道回合數相同；V-hp 把輔助賽道依 exp(λz) 傾斜（z＝|κ|≥0.06 的長度比例標準化），單條份額上限 5%。

**λ 與 f 的改動理由。** 計畫的 f（R-G 8 條的總份額）＝0.3；在 5% 單條上限下，為讓混合後的 h06（高曲率長度比例）達到訓練組 17 條平均目標 0.00886，需要 λ＝1.023；λ>1 觸發計畫自己寫的失敗規則。所以改成 f＝8/242（＝V-uni 的 R-G 份額，同時讓兩版只差「傾斜」），得 λ＝0.891（觸及上限 2 條，輔助有效樣本數 ESS 69，混合 h06＝目標；`v_hp/config.json` 記 f_train＝0.0330579、lambda＝0.8907）。**這是偏離計畫的改動**，已在進度檔記錄；它讓 V-hp 對 V-uni 的比較乾淨，但不再是計畫原本的 f＝0.3 版本。

**結果（事實）：** teacher8 單獨 V-uni 2/8（兩檢查點）、V-hp 3/8 與 1/8；val4 單獨 1/4 對 2/4 與 1/4；unseen9 +shield V-uni 7/9、8/9，V-hp 4/9、6/9。ims 單獨 V-uni 57.81 s、V-hp 64.01 s。以 uni 對 uni_s1 的差距當雜訊尺度（teacher8 單獨 1 條、val4 單獨 1 條、unseen9 +shield 0–3 條），V-hp 與 V-uni 的差異都沒有超出這個尺度（unseen9 +shield 的 4/9 對 7/9 剛好等於種子差上限，是邊緣）。

**結論：無法判斷**加權有效或無效。限制：單種子（只有 V-uni 有第二顆種子）、雜訊尺度本身只由一對種子估出、選型分數在輪次間大幅跳動。

## 5. 老師示範統計

**第一輪（300 條輔助賽道，Modal＋遠端機器；`data_aux/teacher/status.json`，`report/rg2_teacher_cost.md` 第 1 段，進度檔）：** 236/300 解出（Modal 88/102、學校 148/198）。加 launch ramp（只動出場圈參考的 n 與航向誤差，R-G 預設逐位元不變）後，閉環 2 圈檢查 234/236 合法；排除 gen_010、osm_317474419（出場圈暖身混合參考在髮夾急擺，不是起步問題），`train_set.json` 為 234 條。未加 ramp 時為 210/236 合法（26 條不合法，多在出場圈起點 0.9–2.2 s 內終止）。

| 分組 | 成功 | 失敗 |
|---|---|---|
| osm（150） | 127 | 23 |
| gen（150） | 109 | 41 |
| <3 km | 45 | 7 |
| 3–4.5 km | 119 | 27 |
| 4.5–5.5 km | 51 | 21 |
| >5.5 km | 21 | 9 |
| osm <3 / 3–4.5 / 4.5–5.5 / >5.5 km | 42 / 63 / 16 / 6 | 7 / 9 / 6 / 1 |
| gen <3 / 3–4.5 / 4.5–5.5 / >5.5 km | 3 / 56 / 35 / 15 | 0 / 18 / 15 / 8 |

事實：長度越長失敗率越高（<3 km 13%，>5.5 km 30%），gen 失敗率（27%）高於 osm（15%）。

**失敗階段（64 條，事實）：** Fn1_ds3_m0.3_nolsd 51（學校 41、Modal 10；占 80%）、C1.0_lsd0.3 3、C1.0_lsd0.6 2、modal_error:FunctionTimeoutError 2、W3_nolsd 1、WSf1_nolsd 1、C1.0_nolsd 1、C1.0_lsd0.9 1、C0.7_nolsd 1、C1.0_lsd1.0 1。八成卡在 ds3 精細化的第一步。

**老師品質（事實）：** 回復率抽樣 20 條（ramp 150）：random 123/960（12.8%；R-G 13/96，13.5%）、plan 22/960（2.3%；R-G 1.0%）、line 0/960。邊距：輔助計畫 1.0 m，R-G 8 條 2.0 m（實測 0.99999–1.00001 對 2.0）。跨平台重現：2 條學校成功賽道本機重現，圈速差 ≤0.001%、路線差 ≤6 cm。**輔助老師沒有做 `teacher_eval` 整套驗收**（只做上述抽樣）。

**遠端機器重試（64 條失敗，截至 2026-10-19 晚；數字由專案負責人從遠端機器取得，本報告未獨立查證，來源在遠端機器 `~/rg2-teacher/retry/*/status.txt`）：** 64 條中 52 條已跑完，36 條成功、16 條失敗，其餘仍在跑。**救回來的賽道沒有放進這次訓練**（訓練用的是 234 條）。重試設定見 rg2-retry 分支 `report/rg2_teacher_RESUME.md`（單次重試，熱啟動，階梯式邊距）。

## 6. 失敗與限制

**6 項混淆（新學生對 R-G 舊學生，事實，結果草稿 §1.1）：**
1. 每條雙胞胎回合量：新學生 BC 約 6.2／DAgger 約 4.1（每輪總量 3000／2000 攤到 484 條），舊 100／50（只有 R-G 的 6%／8%）；ctrl8 為 188／125。
2. launch ramp：新 150 m，舊無。
3. 檢查點選型：新用 `--select alone`（兩種檢查點都留），舊用 shield 分數。
4. 單種子：只加了 uni_s1 一次。
5. 邊距風格：輔助老師 1.0 m，R-G 老師 2.0 m。
6. 累積樣本與組成：新 5.39M（484 條雙胞胎，teacher8 占 16/484），舊 2.96M（16 條）；ctrl8 7.12M、uni_s1 5.47M。

**其他限制：**
- **無法分開「稀釋」與「邊距」**：輔助老師邊距 1.0 m（R-G 2.0 m），ctrl8 拿掉整批輔助賽道，稀釋與 1.0 m 邊距一起消失，所以只能說退步與輔助賽道同時出現；而且沒有「輔助賽道＋teacher8 回合加大」或「輔助賽道 2.0 m 邊距」的對照，所以不知道退步來自稀釋還是邊距。
- ctrl8 對舊學生仍有 3 個差異（回合量 188／125 對 100／50、ramp 150 對無、選型 alone 對 shield），ctrl8 有效點慢 +3.6～+5.5%（舊 +2.4～+4.2%）原因未分離，且單種子。
- **每條賽道的回合數只有 R-G 的 6–8%**（見混淆 1）。
- **val_used 兩種口徑（事實）：** SDD D-9 原文是「以訓練迭代上限（例如 200 次選型評估）自我約束」，200 是「例如」，不是明文硬上限。每版訓練 9 次評估（BC＋8 輪），每次評估跑 12 次 2 圈（4 條×3 種）；冒煙 2 次各 2 次評估。**評估次數：9＋9＋4＋9＋9＝40（對照 D-9 範例的 200）。跑的次數：9×12＝108／版、4 版 432＋冒煙 48＝480。** **口徑未確認：** R-G 的 `val_used=116` 由 `train_audited`／harness 依 `track_load` 記錄（`harness_v2/train_audited.py` 的 `summarize` 加總驗證賽道的載入次數；`rg_phaseB_v2.md` 只寫數字，未寫口徑），116 不是 12 的倍數；本次 R-G2 訓練直接跑 `methods/G/train.py`，沒有走 `train_audited`，沒有 harness 記錄的 `val_used`，上面 40 與 480 是 `train.py` 自己計的 `val_evals`／`val_runs`，計法不同，不能直接與 116 比較。最終評估（`eval.json`）不是選型：學生 378 筆（驗證 72、訓練 306）＋老師 8 筆。
- 驗證組已用於選型，驗證數字不是獨立估計；選型分數在輪次間大幅跳動且有並列；moscowraceway 的 B 是預測值；輔助老師未做完整 `teacher_eval` 驗收。
- **所有結果「暫定，不排名」**，非 harness 官方評分。
- 學生單獨 0/9（unseen9）：單獨模式下所有學生（含舊學生）unseen9 都是 0/9，沒有鑑別力；+shield 模式新學生 4–8/9 對舊學生與 ctrl8 的 9/9，偏負面（事實，單種子）；V-uni 對 V-hp 在雜訊內。


## 7. 建議：要不要拿測試組評一次（交給作者決定）

**建議：先不要評。**

理由（事實為主）：
1. 新學生在 teacher8 上比舊學生差（單獨有效 1–3/8 對 6/8），驗證組單獨有效 1–2/4 對 1/4、+shield 3–4/4 對 4/4（V-hp alone 為 3/4），沒有明顯改善；目標 (a) 未達成。
2. 驗證組 +shield 的差距沒有比舊學生好（+25.8%～+41.1% 對 +26.2%～+32.5%）。
3. 測試組只能評一次（依作者說明）。現在評，量到的是一個在 teacher8 上比舊學生弱、在驗證組與舊學生在雜訊內持平、且 6 項混淆未解開的模型；結果無論好壞都無法說明原因，這一次機會就沒了。
4. 驗證組使用量不高（40 次評估；D-9 的 200 是「例如」，不是硬上限），還有空間再做 3–4 個對照實驗（每個訓練 9 次評估）；但每多選型一次，驗證數字就更不獨立。

**值得用掉那一次之前，應該先做的實驗（本機 CPU；時間為估計，依據：V-uni 4433 s、V-hp 4457 s、ctrl8 4986 s、uni_s1 3765 s；老師平均 39 分鐘／條單核，`rg2_teacher_cost.md` 外推；同一時間只跑一個重工作、4 個 worker、RSS 峰值先前 7.9 GB、MemoryMax=12G）：**

| 優先 | 實驗 | 要回答什麼 | 本機 CPU 成本（估計） |
|---|---|---|---|
| 1 | 輔助賽道改用 **2.0 m 邊距**重新解（先取 50 條子集） | 退步是「邊距風格」還是「稀釋」 | 老師：50 條×約 39 分鐘≈32 核小時，4 worker 約 8 小時牆鐘（2.0 m 邊距鏈沒量過，成功率未知；R-G 的 2.0 m 鏈在 sochi 失敗）；重訓約 1.2 小時＋評估 10 分鐘。全部 234 條約 152 核小時≈38 小時牆鐘 |
| 2 | **R-G 8 條提高權重**（輔助賽道不變，teacher8 回合加大，例如份額提到約 50%） | 退步是否來自稀釋 | 總回合約 2 倍，估 2–2.5 小時／版＋評估 10 分鐘；不需要重解老師 |
| 3 | **加大預算**（每條雙胞胎回合 ×3） | 回合只有 R-G 的 6–8% 是否是主因 | 估 3.5–4 小時／版（V-uni 4433 s 線性外推），RSS 預期與先前同量級（未量） |
| 4 | **多種子**（對最佳設定與 ctrl8 各補 2 顆種子） | 把雜訊尺度從 1 對種子擴成可用的信賴範圍 | 每顆約 1.0–1.4 小時，4 顆約 4–6 小時＋評估 |
| 5 | 把學校重試救回的賽道併入（若 1 的結論是邊距，這些又是 1.0 m，僅在 1 之後才有意義） | 更多賽道是否有幫助 | 本機不需要重解；訓練同 3 |

優先序理由（推論）：1 與 2 直接拆開 §6 第一條未分離的兩個機制，且 2 不需要老師運算；3、4 是補強，在 1、2 還沒有方向之前不急。每個實驗都應預先寫好判準再跑，且判準要對照現有結果：ctrl8 的 teacher8 單獨已是 5/8、uni_s1 的 val4 單獨已是 2/4，所以「≥5/8 且 ≥2/4」不足以區分；建議改成「相對 ctrl8 或舊學生多出的條數，且至少兩顆種子都出現」。

**若要用掉 R-G2 這一次測試評分（整體建議仍是目前先不評）：** 7 個新檢查點在驗證組的差異都在雜訊內，驗證又已用於選型，沒有可靠依據挑「最佳」，所以不要再看成績挑。事先指定送 V-uni 的 alone 檢查點（seed 0）、單獨模式。理由：目標 (a) 要的是學生單獨；V-uni 是計畫原版（V-hp 偏離了計畫的 f），事先指定就不會變成挑成績；+shield 的有效由備援撐住，不建議當主要成績。R-G 舊學生已在 `rg_v2.md` 評過測試組，同一檢查點不必也不能再評；與它的對照直接看 `rg_v2.md`（本報告不引用其中任何測試組數字）。

**反方理由（支持現在就評）：**
- 驗證組已用於選型，測試組是唯一不受選型影響的估計；若專案要在這個階段有一個「新學生」的獨立數字，只有測試組能給。
- 驗證組 +shield 與舊學生同為 4/4（V-hp alone 為 3/4；有效由備援撐住），若最終交付的是「學生＋shield」，新學生未必在測試組比舊學生差（teacher8 單獨變差不代表測試賽道 +shield 變差；推論，未驗證）。
- 若作者判斷後續不會再有算力或時間做上述實驗，等待沒有價值；先評可以結案。
- 回應：第二點可能成立（teacher8 變差不一定等於測試賽道變差，且 +shield 的有效由備援撐住），但即使成立，現在評也只得到一個無法解釋原因的數字；而且評完後不能再用同一個測試組評修好的版本。

## 8. 待作者確認（我們沒有自己決定）

（附註）目標 (a) 的出處已查到，不必再請作者確認：main 分支 `report/devlog/2026-10-16.md` 第 12 行寫「(a) 通才（學生單獨）距專精 B 5% 以內」（作者 10-15 的決定），已指定為學生單獨，本報告據此判定。
1. **D-9 的 200 是不是硬上限。** SDD D-9 原文為「以訓練迭代上限（例如 200 次選型評估）自我約束」；我們當作範例，不當硬上限。請確認。
2. **116 的口徑。** R-G 的 `val_used=116`（harness 依 `track_load` 記錄）與本次 480 次跑／40 次評估（`train.py` 自計，未走 `train_audited`）是否同口徑，我們沒查到，請確認；在此之前不要把兩者相比。

## 附錄

### A. 指令（皆在 worktree `worktrees/rg2-train` 內，`PY=<REPO>/.venv/bin/python`，前綴 `CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=1 PYTHONHASHSEED=0 PYTHONNOUSERSITE=1 systemd-run --user --scope -q -p MemoryMax=12G -p MemorySwapMax=0`；腳本 `run_both.sh`、`run_ctrl.sh`、`run_hp.sh` 已存於 `studies/rg2_eval/run/cmds/`）
- 17 訓練賽道 `TR`＝austin,brandshatch,catalunya,hockenheim,melbourne,mexicocity,montreal,nuerburgring,oschersleben,sakhir,saopaulo,sepang,shanghai,sochi,spielberg,yasmarina,zandvoort。
- V-uni／V-hp：`$PY -B methods/G/train.py --tracks $TR --aux-tracks data_aux/teacher/train_set.json --aux-dir data_aux/tracks --plan-dir data_aux/teacher_plans --launch-ramp-m 150 --weighting {uniform|hp} --f-train 0.3 --share-cap 0.05 --mirror-tracks --select alone --seed 0 --workers 4 --stages bc,dagger --bc-episodes 3000 --bc-epochs 40 --dagger-rounds 8 --dagger-episodes 2000 --dagger-epochs 20 --monitor-tracks 3 --out .scratch/rg2/v_{uni|hp}`（V-hp 的 `config.json` 實際 f_train＝0.0330579，由程式依 8/242 改寫；實際 f 以 `config.json` 為準）。
- ctrl8：`$PY -B methods/G/train.py --tracks $TR --plan-dir data_aux/teacher_plans --launch-ramp-m 150 --mirror-tracks --select alone --workers 4 --stages bc,dagger --bc-epochs 40 --dagger-rounds 8 --dagger-epochs 20 --monitor-tracks 3 --seed 0 --bc-episodes 188 --dagger-episodes 125 --out .scratch/rg2/v_ctrl8`。
- uni_s1：同 V-uni，只改 `--seed 1`、`--out .scratch/rg2/v_uni_s1`。
- 評估：`$PY -B studies/rg2_eval/eval_students.py --weights name=path.npz ... --teacher --workers 4 --out studies/rg2_eval/run/eval.json`（9 檢查點，牆鐘 9 分 35 秒；完整參數字串沒有存檔，以腳本 docstring 為準；訓練腳本已補存進 `studies/rg2_eval/run/cmds/`，9 個檢查點名稱見 `eval.json` 的 `students` 鍵）；表由 `studies/rg2_eval/tables.py` 產生。
- 老師與驗證 B：見 rg2-retry 分支 `report/rg2_teacher_RESUME.md`；驗證 B 檔：`git -C <REPO> show rg2-retry:data_aux/val_B/{ims,norisring,moscowraceway,silverstone}.json`。
- 牆鐘：V-uni 4433 s、V-hp 4457 s、ctrl8 4986 s（16:54–18:17）、uni_s1 3765 s（18:17–19:20）。記憶體：總 RSS 取樣峰值 7.0 GB（第一批）、7.9 GB（ctrl8＋uni_s1），皆為含 fork 共用頁的高估；`MemAvailable` 最低 8.9 GB／18.6 GB；沒有 OOM。

### B. commit 與檔案位置
- branch `rg2-train`（自 rg2-teacher 0ddee775 分出）：72e32b9d（訓練管線與評估腳本）、163c0c99（V-uni／V-hp 結果草稿）、d17b7cd1（修輪數）、86bb07f3（ctrl8、uni_s1，草稿依白方審查修正）；本報告為其後的 commit。
- 程式：`methods/G/{aux_tracks,train,dagger,teach}.py`、`methods/G/tests/test_aux.py`（36 項過）、`studies/rg2_eval/{eval_students,tables}.py`。
- 結果：`studies/rg2_eval/run/{eval.json,tables.md,eval_v1.json,tables_v1.md}`、`run/v_{uni,hp,ctrl8,uni_s1}/{config.json,summary.json,train_log.jsonl,policy_*.npz}`；`best*.pt` 在 `.scratch/rg2/v_*/`（未入 git）。
- 老師資料：`data_aux/teacher_plans/`（234 檔＋SHA256SUMS）、`data_aux/teacher/{status.json,train_set.json,legality*.json,recovery_*.json}`。
- 進度與草稿：`report/rg2_progress.md`、`reports/student/rg2_train_results.md`、`report/rg2_teacher_cost.md`。

### C. 尺 integrity
寫完報告後執行 `CUDA_VISIBLE_DEVICES= <REPO>/.venv/bin/python -B ruler_v2/integrity.py`，輸出：`RULER OK 8e99db80fce92f7a0d92d81c6217a643e33469c7f1db383d4285687b285c7440`。未修改 `ruler_v2/`、`params_v2/`、`data_v2/`、`harness_v2/`；車輛模型為 v2.1（`params_v2`），v2.2 不發。未讀取、使用測試賽道資料。

### D. 草稿內部不一致（已列出，報告採用的取捨）
1. 結果草稿 §6 寫「加 shield 是 +25～+37%」，但同一份表的 hp_alone norisring 為 +41.1%（moscowraceway 對預測分母）。本報告採用表內重算的 **+25.8%～+41.1%**（新檢查點）。
2. 結果草稿 §1 最小邊距「新學生 0.25–0.57 m」僅涵蓋 oschersleben／spielberg 的 alone 檢查點；全部 teacher8 有效單獨跑為 0.14–0.59 m。兩者各自正確，本報告兩個範圍都標明。
3. `rg_phaseB_v2.md` 的「學生對老師 +0.2–0.4%」與本次舊學生「+2.4～+4.2%」是不同檢查點與賽道（§2 末段），未合併。
