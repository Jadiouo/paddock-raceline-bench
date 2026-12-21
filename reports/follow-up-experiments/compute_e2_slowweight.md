# E2 慢彎加權 DAgger（運算線，branch compute）
判準先登錄於 `compute_e_cheap_criteria.md`（commit `f0615517`），結果出來後沒有改。測試組未碰。程式：`methods/G/{dagger,train}.py` 的 `--slow-weight 3`（預設 1.0＝行為不變）、`studies/rg2_diag/run_e.sh`、`e_table.py e2`（輸出 `run/e2_table.json`）。CPU 訓練，與 V-w8 同裝置。

## 設定
V-w8 指令不變，只加 `--slow-weight 3`：落在慢彎（R<50 m，|κ|>1/400 區段間隙 <30 m 併段）及其前後 60 m 的樣本，BC 與每輪 DAgger 重訓的逐樣本損失乘 3（未正規化）。此區域約佔賽道 47%（以 brandshatch、sakhir 實測），所以「慢彎及前後 60 m」其實涵蓋近半圈，權重效果被稀釋。seed 0、1；對照 V-w8 seed0（`eval_w8.json`）、seed1（`eval_r10a.json`）。

## 結果（alone 檢查點；有效數，單獨 · 加 shield）
| 設定 | teacher8 | val4 | unseen9 | val4 單獨有效格差距 |
|---|---|---|---|---|
| E2 seed0 | 5/8 · 8/8 | 2/4 · 4/4 | 0/9 · 6/9 | ims +8.9、norisring +4.6 |
| E2 seed1 | 7/8 · 8/8 | 2/4 · 3/4 | 1/9 · 6/9 | ims +9.1、norisring +8.1 |
| V-w8 seed0 | 6/8 · 8/8 | 2/4 · 4/4 | 0/9 · 7/9 | ims +6.9、norisring +6.8 |
| V-w8 seed1 | 6/8 · 7/8 | 2/4 · 4/4 | 0/9 · 6/9 | ims +6.1、silverstone +6.6 |

（表中 `e_table.py` 輸出的 u9 數字格式為（單獨, shield），對 E2 s1 為 (1, 6)。）

## 判準結論：**無效**
- 條件 1：(val4+teacher8) 單獨平均 E2 = 8.0，V-w8 = 8.0，差 0.0，需要 ≥ +2 → 不成立。
- 條件 2（shield 欄不低於 V-w8 超過 1）：val4 3.5 vs 4.0、teacher8 8.0 vs 7.5、unseen9 6.0 vs 6.5 → 成立，但條件 1 已失敗。
事實：兩個 seed 之間 teacher8 單獨 5 與 7 差 2 條，與 R10a 的種子雜訊（0–2 條）同量級；平均完全持平。val4 單獨仍恆為 2/4，唯一超出的是 s1 的 unseen9 1/9。訓練損失（加權）約 0.0105，不能與 V-w8（未加權 0.0055）直接比較。
推論（未直接驗證）：在目前設定下，單純加大慢彎樣本損失權重不足以修補慢彎出軌；與 D1/E0/E1 合起來看，瓶頸不像是動作飽和或樣本權重（慢彎區域範圍大，權重 3 可能太弱或太鈍；沒有試更大權重或只加權慢彎本體，這些都不在登錄的判準內）。2 seeds 的解析度最小約 ±2，只能排除大效應。

wall time：e2_s0 訓練約 2 h 39 m（CPU 較擠）＋評估 7 m；e2_s1 訓練約 2 h 36 m＋評估 4 m。integrity：`RULER OK 8e99db80fce92f7a0d92d81c6217a643e33469c7f1db383d4285687b285c7440`。
