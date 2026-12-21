# E0 動作飽和診斷（運算線，branch compute）
判準先登錄於 `compute_e_cheap_criteria.md`（commit `f0615517`），結果出來後沒有改。測試組未碰。程式 `studies/rg2_diag/e0_saturation.py`，分析輸出 `studies/rg2_diag/run/e0_analysis.json`，逐步軌跡 `.scratch/rg2diag/e0/`（未入 git）。

## 做法
V-w8 seed0 的 alone、shield 兩個檢查點 × teacher8＋val4（12 條）× 單獨閉環，共 24 個 run；記錄每步網路動作 a（夾在 [-1,1]）與最終指令。**24/24 的有效性與圈時與 `eval_w8.json` 完全一致**才分析。出軌 10 次，位置去重 7 處（與 D1 重分析相同）。

## 結果
全圈基線（同檢查點全 12 條賽道所有控制步，命中 |a|≥0.98 的比例）：alone 檢查點 0.40%（轉向 0.14%），shield 檢查點 0.25%。學生幾乎從不推到上下限（連全油門都很少達 0.98）。

| 出軌位置 | 檢查點 | 出軌前 150 m 飽和比例（主指標） | 基線 | 達標（≥3× 且 ≥20%） |
|---|---|---|---|---|
| melbourne 4189 | alone、shield | 0.0% | 0.3% | 否 |
| sakhir 1993 | alone | **13.3%**（全是轉向） | 0.4% | 否（比例遠超 3×，但未到 20%） |
| sakhir 1635 | shield | 3.5% | 0.3% | 否 |
| sepang 1642 | shield | 2.6% | 0.3% | 否 |
| spielberg 484 | shield | 2.0% | 0.3% | 否 |
| silverstone 941 | alone、shield | 0.0% | 0.3% | 否 |
| moscowraceway 388 | alone、shield | 0.0% | 0.3% | 否 |

達標位置 0/7（要 ≥4/7）。次要指標（只轉向、轉向或煞車、最終指令到 SAFE 上限）也都是 0/7。

## 判準結論：**飽和不是主因**
事實：7 處出軌中 3 處（melbourne、silverstone、moscowraceway）出軌前 150 m 完全沒有任何一步命中上下限；其餘 4 處 2～13%，最高是 sakhir 1993（13.3%，轉向），都低於 20%。事前訂的「基線 >33% 使 3 倍不可能」的限制沒有發生（基線 <1%）。
推論（未直接驗證）：出軌不是因為動作被夾在上下限，更像是網路輸出本身不夠（轉得不夠多）；這不能排除「指令未到上限但被速率限制（rate limit）」——本診斷只看上下限，沒有算速率限制命中。sakhir 1993 有 13% 轉向飽和，是唯一像飽和的點，單一事件。
限制：單 seed（V-w8 seed0）、7 個位置、val4 的檢查點是用 val4 選的。

wall time：閉環 run 約 10 秒（4 workers，記憶體 available 17 GB），分析數秒。integrity：`RULER OK 8e99db80fce92f7a0d92d81c6217a643e33469c7f1db383d4285687b285c7440`。
