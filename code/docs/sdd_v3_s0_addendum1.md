# S0 附錄 1（地理定位品質等級；2026-10-20，早於任何高程資料處理，也沒有讀任何圈速）

`docs/sdd_v3_s0_interface.md` §6 寫「定位殘差 RMS > 10 m 即失敗」。實際執行第一輪（25 條）後發現街道賽與部分賽道在 OSM 的幾何不同於 TUMFTM（改建、多配置），把單一門檻改為三級（只影響「該條可用哪種 DEM」，不影響任何已封存的 §6.6 數值）：
- RMS ≤ 3 m：可使用高解析度 DEM 與 banking 橫斷線（`hires_ok`）。
- 3 m < RMS ≤ 15 m：只使用 GLO-30（30 m 格距，200 m 平滑；半格以內的位置誤差對 200 m 尺度坡度影響可忽略）（`glo30_only`）。
- RMS > 15 m：定位失敗，該賽道記為 `tier=C`、無高程資料（`elevation.npz` 不產生）並記錄原因。
定位的目標幾何一律是 OSM `highway=raceway`；沒有時退到一般道路網（街道賽，如 Norisring、Albert Park），並以殘差等級同上判定；搜尋範圍預設以 OSM 點的質心為中心，失敗者改以約略座標為中心（`GEOREF_CENTER=approx`）。規則對 25 條相同，測試組同。
