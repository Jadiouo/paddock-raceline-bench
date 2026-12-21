# S0 附錄 2：局部定位殘差遮罩（2026-10-20；在看到修正後的任何結果之前寫定）

**起因：**banking 抽查（`report/v3_banking_audit.md`）發現 zandvoort 在 s = 846–958 m（Hugenholzbocht）TUMFTM 中心線與 OSM 賽道線的距離最大 19.8 m（全線 RMS 2.56 m，所以通過了附錄 1 的整體 3 m 門檻）；該區段的橫斷線落在賽道外（資料有 NaN、單點 2.5 m 的高度階躍），banking 估計 −28.8° 是假象。整體 RMS 掩蓋了局部錯位。

**規則（對所有使用高解析度 DEM 的賽道相同，測試組同；門檻沿用附錄 1 的 3 m，不看結果調整）：**
1. 逐點定位殘差 `r_i`＝配準後的中心線點到 OSM 賽道線（或退回的道路網）的最近距離，由 `scripts/v3/georef.py` 的 `point_residual()` 計算，存成 `data_v3/_georef/<track>_resid.npy`（測試組在 `.scratch/protected_logs/`）。只存距離，不存 OSM 幾何。
2. `r_i > 3.0 m` 的點，高解析度資料視為無效：`z` 以線性內插填補（與原本的 NaN 遮罩同機制）、橫斷線不計算、該處 `phi` 填 0、`valid[i] = False`。`kappa_v` 由填補後的 `z` 算出（平滑窗內含填補段）。
3. 無效比例（含原本的 NaN）> 25% 仍然整條降 C（既有規則）。`bank_known` 與 `kv_known` 維持賽道層級的旗標；**局部無效處 `phi = 0` 不是「量測到平路」，以 `valid = False` 標示**，使用者與 harness 必須一起讀。
4. 只套用於 `georef quality = hires_ok` 且用了高解析度來源的賽道；GLO-30 的 30 m 格距對 3–20 m 的局部錯位不敏感（半格 15 m），不套用。
5. 修正後重新執行 T-3（合成，不變）與新增的遮罩合成測試（錯位弧段的 `phi` 必為 0 且 `valid` 為假、弧段外恢復 8°），並重跑 D13 的 (3)。
