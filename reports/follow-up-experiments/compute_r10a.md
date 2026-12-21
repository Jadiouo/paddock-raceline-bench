# R10a 多種子：種子雜訊的量級（運算線，branch compute）

測試組（suzuka、monza、spa、budapest）不讀、不評、不上傳。驗證組 B 只用來報告差距。**val4 的成績偏樂觀**：`--select alone` 在 val4 四條上選檢查點（每版 val_used＝評估 9 次、跑 108 次，四版皆同，見各自 `summary.json`），所以 val4 的數字只能當上界。尺 integrity：`RULER OK 8e99db80…`。

## 1. 設定

- V-w8 補 seed 1、2（`w8_s1`、`w8_s2`）：指令同 `run_w8.sh`，只換 `--seed`；ctrl8 補 seed 1、2（`ctrl8_s1`、`ctrl8_s2`）：指令同 `run_ctrl.sh` 的 ctrl8，只換 `--seed`。腳本 `studies/rg2_eval/run/cmds/run_r10a.sh`。與 `v_w8/config.json` 比對，args 只差 seed、out、manifest 路徑。
- 評估：`studies/rg2_eval/eval_students.py`，同一套（21 賽道×單獨／加 shield），輸出 `studies/rg2_eval/run/eval_r10a.json`，表 `tables_r10a.md/json`（`studies/rg2_eval/tables_compute.py`）。seed 0 的列取自既有 `eval_w8.json`，沒有重評。
- 牆鐘：w8_s1 4443 s、w8_s2 4683 s、ctrl8_s1 5468 s、ctrl8_s2 4743 s。記憶體：取樣的 MemAvailable 最低 11.8 GB，沒有觸發 4 GB 保護，無 OOM。
- 注意：seed 1、2 的 alone 與 shield 兩個檢查點是同一個（兩種選型分數挑到同一輪），所以兩欄結果相同；seed 0 兩者不同。

## 2. 結果（有效數＝有效／n，單獨 · 加 shield）

| 設定／seed | teacher8 | unseen9 | val4 |
|---|---|---|---|
| V-w8 s0 | 6/8 · 8/8 | 0/9 · 7/9 | 2/4 · 4/4 |
| V-w8 s1 | 6/8 · 7/8 | 0/9 · 6/9 | 2/4 · 4/4 |
| V-w8 s2 | 6/8 · 7/8 | 0/9 · 8/9 | 2/4 · 4/4 |
| ctrl8 s0 | 5/8 · 8/8 | 0/9 · 9/9 | 1/4 · 4/4 |
| ctrl8 s1 | 6/8 · 8/8 | 0/9 · 8/9 | 1/4 · 4/4 |
| ctrl8 s2 | 6/8 · 8/8 | 0/9 · 7/9 | 1/4 · 4/4 |

**val4 單獨有效格的對 B 差距（只列有效格；moscowraceway 的 B 是 OCP 預測值）：**

| 設定／seed | 有效格與差距 |
|---|---|
| V-w8 s0 | ims +6.9%、norisring +6.8% |
| V-w8 s1 | ims +6.1%、silverstone +6.6% |
| V-w8 s2 | **ims +4.3%**、norisring +5.8% |
| ctrl8 s0 | norisring +13.8% |
| ctrl8 s1 | ims +12.2% |
| ctrl8 s2 | norisring +16.0% |

val4 加 shield 的差距（4 條都有效）：V-w8 三顆 ims +27.2～+27.9%、norisring +27.5～+32.3%、silverstone +34.5～+35.5%、moscowraceway +27.0～+30.1%；ctrl8 三顆 ims +25.8～+30.4%、norisring +35.0～+36.4%、silverstone +30.7～+34.3%、moscowraceway +25.9～+28.3%。

## 3. 種子雜訊的量級（每個設定 3 顆）

事實：
1. **teacher8 單獨：** V-w8 6/6/6（範圍 0 條）；ctrl8 5/6/6（範圍 1 條）。teacher8 加 shield：V-w8 7–8、ctrl8 8，範圍 ≤1 條。
2. **unseen9 單獨：** 兩個設定都 0/0/0，沒有鑑別力。**unseen9 加 shield：** V-w8 6/7/8（範圍 2 條）；ctrl8 7/8/9（範圍 2 條）。
3. **val4 單獨有效數：** V-w8 2/2/2、ctrl8 1/1/1（範圍 0 條）；但**有效的是哪幾條會換**（V-w8：ims＋norisring、ims＋silverstone、ims＋norisring；ctrl8：只有一條，換了 norisring、ims、norisring）。
4. **有效格的差距：** V-w8 的 ims 單獨差距 +4.3%、+6.1%、+6.9%（範圍 2.6 個百分點）；norisring +5.8%、+6.8%（兩顆有效）。ctrl8 +12.2%～+16.0%（三個不同賽道的點，不能直接當同一格比較）。
5. **val4 加 shield 差距：** 同一格跨種子範圍約 1.5–5.3 個百分點（norisring V-w8 +27.5～+32.3% 最大）。
6. **V-w8 對 ctrl8：** teacher8 單獨 6/6/6 對 5/6/6，三顆下沒有差異（原本 seed 0 的「6/8 對 5/8」差一條落在雜訊內，與 addendum 的判斷一致）；val4 單獨 2/2/2 對 1/1/1 一致相差 1 條，三顆都同向；unseen9 加 shield V-w8（6–8）低於或等於 ctrl8（7–9），範圍有重疊。
7. **目標 (a) 未達成：** 三顆 V-w8 都只有 2/4 有效，沒有任何一顆 4 條都有效。單格最低 +4.3%（seed 2 的 ims，低於 5%）是個別點，同一顆的 norisring 是 +5.8%，silverstone、moscowraceway 無效；val4 又是選過檢查點的偏樂觀數字。

推論（標明未直接驗證）：
- 單種子下「差 ≤1 條」的比較（有效數）都在雜訊內；「差 ≥2 條且三顆同向」才有訊號。V-w8 比 ctrl8 在 val4 單獨多 1 條，三顆一致，是這批資料裡唯一看起來穩定的差，但只差 1 條、n=3，不是檢定。
- 差距的「最好格」會隨種子在 +4.3% 到 +6.9% 間跳 2.6 個百分點，所以先前把單一種子的 +4.8%（uni_s1）或 +6.9% 當作方向性證據都太強；要宣稱改善 ≥3 個百分點才在雜訊之上。
- 單獨模式在 unseen9 的 0/9 沒有因為補種子而改變，說明這不是種子問題。

## 4. 開跑前判準的結果
- 「V-w8 的 6/8 與 2/4 不可重現」的條件（val4 落差 ≥2 條或 teacher8 落差 ≥3 條）：**未觸發**，V-w8 的 teacher8 6/6/6、val4 2/2/2 可重現。
- 這一項沒有通過／失敗，只是量測。

## 5. 對後面項目的影響
R10b／R10c 的「進步」判準以三顆 V-w8 為基準（見 `compute_progress.md`）。

## 6. 檔案
`studies/rg2_eval/run/{eval_r10a.json,tables_r10a.md,tables_r10a.json,cmds/run_r10a.sh,v_w8_s1,v_w8_s2,v_ctrl8_s1,v_ctrl8_s2}`；`.scratch/rg2/*` 放 .pt 與 log（未入 git）。
