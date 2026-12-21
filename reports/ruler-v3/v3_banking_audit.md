# banking 抽查（A 級資料；作者 2026-10-20 裁示）

## 結論（事實）
1. **zandvoort s≈896 m、−28.8° 是假象。**原因不是橫斷線超出 TUMFTM 寬度，而是**局部定位錯位**：在 s = 846–958 m（Hugenholzbocht）TUMFTM 中心線與 OSM 賽道線的距離最大 **19.8 m**（全線 RMS 只有 2.56 m，所以通過了整體 3 m 門檻）。橫斷線整條落在賽道外：s = 860、940 m 的 DEM 全是 NaN，s = 900 m 的橫斷線上相鄰兩點（n = −1 與 +1 m）高度差 2.5 m（階躍），擬合出的 −28° 斜率是那個階躍。
2. **A 級三條賽道 |φ| > 20° 的區段只有這一處**（austin 最大 4.3°、silverstone 最大 1.8°）。
3. 修正（`docs/sdd_v3_s0_addendum2.md`，規則在看修正結果之前寫定、門檻沿用附錄 1 的 3 m）：逐點定位殘差 > 3 m 的點，高解析度資料視為無效（`valid = False`）、`phi = 0`（不是量測到的平路）、`z` 線性內插。zandvoort 因此有 3.6% 的點無效（s = 837–967 m 等），**Hugenholzbocht 的 banking 在 v3 資料裡是「未知」**；silverstone 3.7%（局部殘差最大 7.2 m）、austin 0.3%（3.2 m）。
4. 修正後 zandvoort 最大 |φ| = **16.8°，在 s = 3843 m（Arie Luyendijkbocht，區段 3753–4008 m）**；p99 = 16.5°。

## 與公開資料對照（取用 2026-10-20）
- **官方（賽道或 FIA）頁面：找不到。**
- 媒體／論壇的說法（只讀搜尋摘要，沒有開全文；均為二手）：兩個 banking 彎道約 **18°**，部分來源稱 Hugenholzbocht 19°、Arie Luyendijkbocht 15–18°；論壇引用賽道總監「32% 坡度」換算約 18°，上下高低差 4.5 m。網址：https://www.mercedesamgf1.com/news/explained-how-the-zandvoort-corners-got-their-names 、https://motorsportweek.com/?p=29706 、https://www.f1technical.net/forum/viewtopic.php?p=876331 、https://boxthislap.org/rfactor-2-zandvoort-released/ 。
- 比較：修正後的 16.8°（Arie Luyendijkbocht）比公開的 ~18° 低約 7%，方向合理（40 m 縱向平均與橫斷線包含路緣會略微低估；沒有做量化）。Hugenholzbocht 的值現在是「未知」，無法對照。**公開數字本身未經一手核實，不可當作驗證。**

## 修正前後（A 級三條）
| 賽道 | 舊 max｜φ｜ | 新 max｜φ｜（位置） | 無效比例 | 局部殘差最大 |
|---|---|---|---|---|
| zandvoort | 28.8° | 16.8°（s = 3843） | 3.6% | 19.8 m |
| austin | 4.3° | 4.3°（s = 679） | 0.3% | 3.2 m |
| silverstone | 1.8° | 1.8°（s = 1027） | 3.7% | 7.2 m |
其他賽道的等級沒有因此改變（ims、brandshatch、montreal 仍為 C；suzuka 仍為 B）。

## 重跑
- **T-3（合成）：**不變，仍通過（RMSE 最大 0.416°、最大誤差 1.397°；門檻 0.5°／1.5°）。新增遮罩合成測試（`scripts/v3/p0_banking_test.py`）：錯位弧段內 φ 必為 0、弧段外恢復 8.000°、有效比例不含被遮罩段 → 通過。
- **D13 (3)：**同一個 v2 基準、新資料重跑同倫（4 步全部收斂）：

| 資料 | T_OCP(λ = 0.25 … 1) (s) | OCP 3D − 平路 | QSS 3D − 平路 | 同倫迭代 | 同倫 CPU |
|---|---|---|---|---|---|
| 修正前 | 108.688 → 107.600 → 106.802 → 106.334 | -3.563 s (-3.24%) | -3.963 s | 805 | 478 s |
| 修正後 | 108.330 → 106.826 → 105.540 → 104.476 | -5.421 s (-4.93%) | -5.294 s | 546 | 310 s |

  **結論沒有改變**：OCP 與 QSS 方向一致（皆為 3D 較快），且修正後兩者量級更接近（比值 1.02，修正前 0.90）。(2) 也仍成立（迭代與 CPU 都更少）。
- 推論（未驗證）：修正後 3D 增益變大（−3.6 → −5.4 s），因為修正前 s = 846–958 m 的假階躍與假坡度、假 κ_v 在 OCP 與 QSS 裡都在拖慢速度；沒有做分解實驗。
## 限制
- 整體 RMS 門檻掩蓋局部錯位，這次靠 `point_residual` 逐點抓到；**只有 OSM 賽道線存在的賽道**可以這樣檢查（街道賽以道路網退回，檢查較不可靠；那些本來就只用 GLO-30）。
- 錯位的原因（TUMFTM 的幾何比 OSM 舊，Hugenholzbocht 在 2020 年改建為 banking 彎）是推論，沒有查證改建年份（D16 的 `track_modified_year` 仍為 null）。
- 局部遮罩只能丟掉資料，不能補正；若要保留 Hugenholzbocht 的 banking，需要對該段重新配準或用 OSM 位置取樣——這是另一個決定，現在沒有做。
