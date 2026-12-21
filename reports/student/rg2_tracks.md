# R-G2 輔助訓練賽道（data_aux/tracks）驗證報告（擴充到 300 條）

分支 rg2-tracks-x（由 rg2-tracks 2c3de022 分出；原本 100 條 id 不變，只有 3 條原 OSM 賽道因審查被剔除（osm_68045732 Dunsfold、osm_82985183 Circuit Goodyear、osm_98211795 "Sports Car/Motorcycle Racing"，「原本不動」規則僅對這 3 條解除），其餘 97 條逐位元組不變；新增 100 條 OSM + 100 條生成；第二輪審查（本次）再剔除 10 條新增 OSM 並以備選遞補 13 條，OSM 仍為 150）。提案：report/proposals/rg2_more_tracks.md（已核可「OSM + 生成各半」；維持 150 + 150）。只用 CPU；凍結的尺（ruler_v2/、harness_v2/、params_v2/、data_v2/、RULER_V2.sha256）未修改，擴充後 `ruler_v2/integrity.py` 輸出 `RULER OK 8e99db80fce92f7a0d92d81c6217a643e33469c7f1db383d4285687b285c7440`。

## 0. 用途限制（請先讀）

- **只能用於訓練與 DAgger，不進排行榜**；不能當作測試或模型選擇依據。
- **OSM 幾何現在抓完整**：Overpass 候選 12,250 條 way 全部取回（25/25 批；原本 6/25 批、約 24%）。續抓用 scripts/rg2/osm_fetch.py（輪流使用 overpass-api.de、overpass.kumi.systems、overpass.private.coffee，逐一請求、指數退避；快取在 .scratch/osm，未入庫）。
- **寬度多半是抽樣的**：OSM 賽道中只有少數有完整 width 標籤，其餘依訓練組 17 條平均寬度分布（KDE 頻寬 1.2 m）抽樣並以 12 m 為下限。生成賽道的寬度亦同。訓練組實測寬度常小於 12 m，所以這批賽道比訓練組寬（平均約 13 m vs 12 m）。
- **OSM 賽道偏短**（平均 3.6 km，訓練組 4.8 km）、不含橢圓／速度賽道；以名稱與形狀判斷，無法排除所有非賽道（新增部分的名稱已逐一人工檢查，見 2.3）。無名稱的賽道一律不入選。
- **高曲率（髮夾）缺口沒有補上**：每條賽道最大 |κ| >= 0.09 的比例，訓練 13/17（76%）、生成 62/150（41%；新增 100 條為 40/100，與原本 22/50 相同）、OSM 18/150（12%；本次遞補的 13 條中 2 條）。生成器沒有專門調這個比例的旋鈕（KP_CAP = 0.112 是 R_kin 硬下限；STRAIGHT_SCALE 只調直線比例），為了「同一個生成器」與不引入新的調整自由度，這次沒有改生成器。OSM 的缺口是 σ = 10–40 m 平滑造成。
- **其他修正後仍存在的偏差**：(1) 生成賽道直線佔比偏高（0.71 vs 0.61）、最長直線偏長（平均 1,010 m vs 790 m）、起跑直線偏長；(2) 最大曲率受 R_kin 截斷在 0.116，訓練組最大 0.174；(3) |κ| 分布（尤其高曲率）被 OSM 的平滑壓低；(4) 生成賽道的 dκ/ds 在 p99 仍只有訓練組的約 0.56 倍；(5) 起跑線位置是演算法選的（長直線上、離第一彎 >= 250 m），不是真實起跑線。
- **參考控制器只證明「可行」**，不代表專精司機或 OCP 可解；尚無 OCP 老師示範。
- 授權：OSM 部分為 ODbL 衍生資料庫（對外公開須標註並 share-alike）；生成器校準統計來自 TUMFTM（LGPL-3.0）訓練賽道。

## 1. 產出

- `data_aux/tracks/osm_<way id>/`：150 條 OSM（原 50 條中保留 47 條 + 新增 103 條；其中 90 條來自第一輪新增、13 條為本次遞補）；`data_aux/tracks/gen_NNN/`：150 條生成（gen_000–049 原本，gen_050–149 新）。格式同 data_v2/tracks（raw.csv、processed.npz、curvature_clean.npz、meta.json、SOURCE.md、LICENSE），由尺自己的 `ruler_v2.track.build_track` 產生（唯讀 import；kappa_kin = tan(0.30)/2.65 = 0.1165）。`data_aux/` 不在 RULER_V2.sha256 範圍。
- 程式：scripts/rg2/。meta.json 的簽章欄位只存布林（ncc_test_pass、ncc_val_pass）；`max_ncc_train`（只對訓練組）是連續值，測試／驗證組的連續 NCC 不留在 data_aux/，也不在本報告的逐條表格出現，報告只有兩個彙總數字（對測試組最大 0.580、對驗證組最大 0.600，各一個數字，見第 5 節）。
- 品質規則（每條都檢查，與原本相同）：總長 2–7 km；最長直線（|κ|<0.002）<= 2 km；起跑線到第 1 彎（|κ|>=0.004）>= 250 m；總寬 >= 12 m；寬度變化 <= 1 m/20 m；最大 |κ| <= 1/R_kin；`ruler_v2.track.crossings` 無自交；非相鄰（弧長差 >= 100 m）中心線間距 >= 12 m。

## 2. OSM 管線結果

### 2.1 抓取覆蓋與產率

| 項目 | 原本（rg2-tracks） | 本次（rg2-tracks-x） |
|---|---|---|
| 候選 way（Overpass 2026-10-15 快照，highway=raceway 45,775 條中去 karting／motocross 等、叢集總長 2–40 km） | 12,250 | 12,250 |
| 幾何已抓回的批次（500 way／批） | 6/25（約 24%） | 25/25（100%） |
| 連通叢集（端點吸附後） | 未記錄 | 2,831 |
| 處理的叢集（總長 >= 2 km） | 398 | 1,331 |
| 入庫賽道 | 50 | 150（原 50 條中保留 47 條，其餘 103 條新增／遞補；見 2.2） |

本次叢集結果（osm_report.json，1,331 個）：

| 結果 | 叢集數 |
|---|---|
| 入庫（ok）：原 41 條 + 新增／遞補 103 條 | 144 |
| 入庫（原 50 條中，完整幾何下同一叢集改判失敗的 6 條，保留不動：osm_129101857 too_complex_graph（局部幾何 kappa_max = 0.104）、osm_130552646 與 osm_27782784 與 osm_25507796 length_out_of_range（叢集併入更多 way，總長變大）、osm_191641339 與 osm_197724427（局部幾何 kappa_max = 0.088）min_radius） | 6 |
| 通過但未選：無名稱 | 249 |
| 通過、有名稱但未選（備選，valid_not_selected_cap） | 34 |
| 通過、有名稱但被場地鄰近護欄拒絕（venue-proximity，< 3 km；valid_rejected_venue_proximity） | 4 |
| 排除：人工逐名審查剔除（見 2.3） | 80 |
| 排除：測試組（名稱／座標 6 km） | 5 |
| 排除：驗證組（名稱／座標 6 km） | 4 |
| 排除：非公路賽道（關鍵字：oval、speedway、スピードウェイ、academy、test course、proving ground、autocross、rallisprint、driving centre、drag strip 等，加原 8 條黑名單） | 82 |
| 失敗：總長不在 2–7 km | 347 |
| 失敗：最小半徑（平滑到 σ=40 m 仍 > κ_kin） | 152 |
| 失敗：相鄰節點間隙 > 700 m（疑似缺段） | 70 |
| 失敗：無封閉迴路 | 43 |
| 失敗：近橢圓（max|κ| < 0.02） | 29 |
| 失敗：無 >= 250 m 起跑直線 | 26 |
| 失敗：圖太複雜 | 16 |
| 失敗：中心線間距 < 12 m | 13 |
| 失敗：與驗證組簽章 NCC > 0.6 | 7 |
| 失敗：自交 6、runup 6、長度規則 5、與訓練組重複 1、最長直線 1、點數太少 1 | 20 |

沒有短缺：被剔除的 13 條已由備選遞補 13 條，OSM 維持 150、生成維持 150（比例 150 : 150，生成不需刪減）；沒有放寬任何篩選條件。（任務單寫「14 條」，但逐條列出的 id 只有 13 個：5 + 2 + 1 + 2 + 3；以 13 處理。）

選取：有名稱、未入庫、不在剔除名單的合格賽道，依固定種子（PCG64([20261016, 999]) 的排列）逐條處理：先過場地鄰近護欄（中心距任一已入庫輔助賽道、17 個訓練場地、4 個驗證場地 < 3 km 者拒絕；訓練／驗證場地座標為程式內寫死的公開座標，repo 的 data_v2 metadata 沒有經緯度；測試場地不使用，仍由原本的 6 km 名稱／座標規則排除），通過者依序入庫直到 OSM 滿 150 條。DENY_TRACKS 現在在簽章（NCC）重複檢查之前套用，被剔除的叢集不會再擠掉後面的叢集。重新執行 `osm_build.py` 會逐位元組重現 osm_report.json（見下）。

重現性：原本手動修補的 6 條 `ok_retained_from_partial_fetch` 現在由程式產生（已入庫的賽道在完整幾何下失敗者，狀態改為該值並記 `reason_with_full_geometry`）。驗證：移除 13 條後執行建構（入庫 13 條新賽道），再執行第二次，osm_report.json 兩次 `cmp` 完全相同，且第二次不改任何賽道檔案。

### 2.2 新增與遞補的 OSM 賽道

完整名單（150 條）見 2.4：NEW = 相對 rg2-tracks 新增，REPL = 本次遞補（名稱為 OSM 名稱標籤，可能是彎道名稱而非場地名稱）。

本次剔除 13 條（原 50 條中 3 條、第一輪新增中 10 條）：osm_1235494683（Sochi，同訓練場地 sochi）、osm_138566993（Interlagos，同 saopaulo）、osm_1311879069（Zandvoort，同 zandvoort）、osm_136717490（Montreal，同 montreal）、osm_772754605（Mexico City，同 mexicocity）、osm_438021322（筑波，與 osm_110390474 重複）、osm_10440074（Willow Springs，與 osm_10431309 重複）、osm_220556257（Shennandoah Circuit，與保留的 Summit Point Circuit osm_572443699 同場地）、osm_486868843（Exotics Racing Course，LVMS 內的駕駛體驗）、osm_198626420（「Тркачка патека」，名稱太泛、無法辨識）、osm_68045732（Dunsfold，Top Gear 測試賽道）、osm_82985183（Circuit Goodyear，輪胎試驗場）、osm_98211795（"Sports Car/Motorcycle Racing"，名稱太泛）。

遞補 13 條（依固定種子順序，通過鄰近護欄與全部既有篩選與簽章布林檢查；括號為中心緯度, 經度、長度）：
- osm_1265898391 Circuito de Sevilla (37.459, -5.724, 4060 m)
- osm_231524301 Motopark Raceway (62.056, 27.564, 3465 m)
- osm_205747014 Circuit de Loire-Atlantique (47.345, -1.793, 3054 m)
- osm_583743501 Curvelo Short (-18.811, -44.406, 4370 m)
- osm_215200884 Circuit de Chenevières (48.514, 6.646, 3311 m)
- osm_347376910 Circuito Martin Fierro (-36.772, -59.111, 2006 m)
- osm_488429454 Transilvania Motor Ring (46.433, 24.425, 3665 m)
- osm_612265029 Curva Biondetti／Materassi／Casanova… 等彎名（Mugello；43.994, 11.371, 5209 m）
- osm_662836845 Fontenay le compte, circuit de vendée (46.439, -0.800, 2412 m)
- osm_530262822 Curva 10 (Cremona)／Curva 11 (San Martino)… 等彎名（Cremona 賽道；45.084, 10.315, 3666 m）
- osm_404430658 Shannonville Motorsports Park (44.225, -77.158, 3436 m)
- osm_104661118 Circuito Vasco Sameiro (41.586, -8.450, 2739 m)
- osm_17830989 Grattan Raceway (43.097, -85.378, 2891 m)

遞補過程中的名稱審查（逐名，看名稱後再決定）另剔除 2 條：osm_313109296「Whiskey Hill Raceway」（無法辨識場地）與 osm_346649664「Circuito Principal; El Frijol」（名稱太泛），已加入 DENY_TRACKS，由後兩名備選遞補。被鄰近護欄拒絕的 4 條（valid_rejected_venue_proximity）：osm_220540194 Jefferson Circuit（距已入庫的 Summit Point Circuit 約 0.6 km）、osm_822592403（Red Bull Ring 南環，同訓練場地 spielberg）、osm_45854558 Magny-Cours club（距已入庫的 Circuit de Nevers Magny-Cours 約 1.3 km）、osm_89251023（Oschersleben，同訓練場地 oschersleben）。遞補 13 條與既有 137 條之間、與訓練／驗證場地之間的距離均 >= 3 km。

**審查範圍與誠實聲明**：(1) 原本 100 條的名稱這次只重新審查了被點名的 3 條（Dunsfold、Circuit Goodyear、"Sports Car/Motorcycle Racing"）；其餘原 100 條的名稱沒有重新逐條審查。(2) 第一輪新增的 100 條與本次 13 條遞補的名稱是人工逐名看過的。(3) 剔除名單（DENY_TRACKS）是在看過候選名稱之後建立的，只依名稱／場地類型／座標判斷，不涉及任何測試組幾何，不是洩漏（測試組幾何只經 heldout_oracle 的布林結果）。(4) 邊界案例：Jeddah Corniche（osm_1007989410，街道賽道）與聖保羅 E-Prix（街道／臨時賽道）屬於街道或臨時賽道，視為邊界案例，仍保留。(5) 既有保留集裡 osm_97404285 Thunderbolt 與 osm_97404293 Lightning 的中心相距約 2.0 km（疑似同一場地的兩條不同賽道，兩條皆為原 50 條）；鄰近護欄只對候選套用，這兩條是不同佈局（3475 m 與 2977 m），且不是訓練或驗證場地，無洩漏風險，決定保留並在此揭露。

### 2.3 人工審查剔除的名稱（80 條，DENY_TRACKS）

審查原則：名稱不是場地（只有彎號、"Road Course"、區段名）、測試賽道／操控場／智慧公路／匝道、橢圓或 speedway 場地（含其內場路線，例如 Talladega、Gateway WWT、Milwaukee Mile、Calder Park Thunderdome、十勝スピードウェイ）、直線加速賽道、越野拉力、尚未興建的賽道，或無法辨識場地者，一律剔除（寧缺勿濫）。清單在 scripts/rg2/osm_build.py 的 DENY_TRACKS，逐條名稱見 2.4 之後的「excluded_not_road_circuit_review2」。本次新增 15 條（13 條審查剔除 + 2 條遞補時剔除），原因見 2.2：同訓練場地、同場地重複、駕駛體驗／測試場／輪胎試驗場、名稱太泛或無法辨識。

## 3. 生成器

與原本相同（直線帶訓練組實測的曲率隨機漫步＋ clothoid–圓弧–clothoid 彎道，最小範數 Gauss-Newton 閉合，再套同一組規則）；校準只用 data_aux/calib_train.json（scripts/rg2/calib.py 只讀 17 條訓練組，程式內 assert）。新批次是槽 50–149，種子 PCG64([20261015, slot, attempt])，與原本槽 0–49 不重疊；對已有的 50 條生成賽道與本批已接受者做重複檢查（NCC <= 0.9）。**沒有改任何生成器參數**。新批次 100 條共被拒絕 1,249 次（自交 1,233、tight_clearance 9、最長直線 3、最小半徑 3、與驗證組簽章 NCC > 0.6 共 1）。

## 4. 分布比較（訓練組 17 vs OSM 150 vs 生成 150 vs 全部 300）

### |kappa| pooled distributions (1 m samples)

| pair | Wasserstein-1 [1/m] | KS D (all) | KS D (20 m thinned) | KS p (thinned) |
|---|---|---|---|---|
| osm(150) vs train(17) | 0.00149 | 0.216 | 0.218 | 5.6e-149 |
| gen(150) vs train(17) | 0.00115 | 0.250 | 0.251 | 1.6e-204 |
| gen(150) vs osm(150) | 0.00189 | 0.281 | 0.284 | 0 |
| aux(300) vs train(17) | 0.00069 | 0.148 | 0.150 | 1.6e-76 |

Train leave-one-track-out W1 (one train track vs the other 16): median 0.00124, max 0.00264

| metric | train(17) mean (min..max) | osm(150) mean (min..max) | gen(150) mean (min..max) | aux(300) mean (min..max) |
|---|---|---|---|---|
| length [m] | 4.83e+03 (3.69e+03..5.84e+03) | 3.61e+03 (2e+03..6.61e+03) | 4.58e+03 (2.32e+03..6.86e+03) | 4.09e+03 (2e+03..6.86e+03) |
| straight frac (|k|<0.002) | 0.612 (0.435..0.716) | 0.515 (0.273..0.732) | 0.709 (0.502..0.857) | 0.612 (0.273..0.857) |
| longest straight [m] | 790 (430..1.25e+03) | 545 (166..1.21e+03) | 1.01e+03 (332..1.96e+03) | 778 (166..1.96e+03) |
| max |kappa| [1/m] | 0.107 (0.05..0.174) | 0.0632 (0.0232..0.116) | 0.0843 (0.0385..0.116) | 0.0737 (0.0232..0.116) |
| mean total width [m] | 12 (9.19..14.6) | 12.9 (12..20) | 13.3 (12..17.5) | 13.1 (12..20) |
| run-up s=0 -> first |k|>=0.004 [m] | 452 (159..973) | 382 (251..777) | 641 (271..1.88e+03) | 512 (251..1.88e+03) |

| |dk/ds| [1/m^2] | train(17) | osm(150) | gen(150) | aux(300) |
|---|---|---|---|---|
| p50 | 2.94e-05 | 7.20e-05 | 1.37e-05 | 2.70e-05 |
| p90 | 9.18e-04 | 7.73e-04 | 7.15e-04 | 7.43e-04 |
| p95 | 1.83e-03 | 1.22e-03 | 1.30e-03 | 1.26e-03 |
| p99 | 6.73e-03 | 2.67e-03 | 3.78e-03 | 3.28e-03 |

| |kappa| upper tail [1/m] | train(17) | osm(150) | gen(150) | aux(300) |
|---|---|---|---|---|
| pooled p50 | 0.0007 | 0.0016 | 0.0015 | 0.0015 |
| pooled p90 | 0.0165 | 0.0188 | 0.0152 | 0.0171 |
| pooled p95 | 0.0264 | 0.0262 | 0.0249 | 0.0256 |
| pooled p99 | 0.0580 | 0.0447 | 0.0500 | 0.0473 |
| pooled p99.9 | 0.1083 | 0.0745 | 0.0819 | 0.0792 |
| pooled max | 0.1739 | 0.1165 | 0.1156 | 0.1165 |
| per-track max, median | 0.1061 | 0.0615 | 0.0860 | 0.0774 |
| per-track max, p90 | 0.1371 | 0.0917 | 0.1049 | 0.1029 |
| tracks with max >= 0.09 | 13/17 | 18/150 | 62/150 | 80/300 |


KS 的 p 值因取樣自相關與樣本數過度樂觀，請看 D。全部 300 條與訓練組的 W1（0.00069）低於「訓練組單條對其餘 16 條」的中位數（0.00124）；OSM（0.00149）與生成（0.00115）也在該範圍內（最大 0.00264）。KS D 約 0.15–0.25 仍顯著：主要差在小曲率（pooled p50：訓練 0.0007，OSM／生成 0.0015；訓練組的「直線」更接近 0）。高曲率：p95 已接近訓練組（0.0256 vs 0.0264），p99 與 p99.9 仍偏低（0.047 vs 0.058；0.079 vs 0.108）；每條最大 |κ| >= 0.09 的比例訓練 13/17（76%）、OSM 18/150（12%）、生成 62/150（41%）、全部 80/300（27%）。dκ/ds p50 全部 2.7e-5 vs 訓練 2.9e-5；p99 3.3e-3 vs 6.7e-3，上尾仍偏弱。

圖：reports/student/rg2_tracks/kappa_hist.png、metrics_scatter.png、shapes_osm.png、shapes_gen.png、shapes_train.png（kappa_hist／metrics_scatter／shapes_* 已用 150 + 150 重畫）。

## 5. 簽章比對（THR-SIG，NCC 門檻 0.6，比尺的 0.75 更嚴）

測試組比對由 `scripts/rg2/heldout_oracle.py` 完成：獨立 `python -I -B` 子行程內呼叫 harness_v2.guard 的 `signature_verdict`，測試組簽章不離開該行程，只回傳最大 NCC（不回傳是哪一條）。OSM 與生成的建構程序從未讀取測試組資料。驗證組（ims、norisring、silverstone、moscowraceway）用 guard.curvature_signature 直接比。另與訓練組 NCC > 0.9 視為重複剔除。以 NCC 做篩選本身會洩漏「與測試組不太像」的 1 bit，已接受。入庫時每條在建構程序中通過、報告時在 report_build.py 再獨立重算一次（300/300 一致）。data_aux/signature_check.json 只有布林。

### Signature check (max NCC; pass = max NCC <= 0.6 for both groups)

300/300 auxiliary tracks pass (max NCC to test <= 0.6 and to val <= 0.6). Max over all tracks: test 0.580, val 0.600.

| track | length m | straight | longest str. m | max kappa | NCC test <= 0.6 | NCC val <= 0.6 | pass |
|---|---|---|---|---|---|---|---|
| osm_1007989410 | 5967 | 0.42 | 374 | 0.039 | yes | yes | yes |
| osm_101182095 | 2373 | 0.51 | 622 | 0.055 | yes | yes | yes |
| osm_1017340351 | 5370 | 0.59 | 716 | 0.086 | yes | yes | yes |
| osm_1032966988 | 3683 | 0.56 | 396 | 0.076 | yes | yes | yes |
| osm_103598914 | 2922 | 0.40 | 306 | 0.027 | yes | yes | yes |
| osm_10431309 | 2489 | 0.28 | 221 | 0.106 | yes | yes | yes |
| osm_104661118 | 2739 | 0.45 | 798 | 0.073 | yes | yes | yes |
| osm_107581031 | 3555 | 0.61 | 671 | 0.039 | yes | yes | yes |
| osm_1092277633 | 2663 | 0.58 | 344 | 0.078 | yes | yes | yes |
| osm_110390474 | 2114 | 0.49 | 420 | 0.051 | yes | yes | yes |
| osm_111368196 | 3961 | 0.50 | 488 | 0.039 | yes | yes | yes |
| osm_1126505364 | 2835 | 0.52 | 537 | 0.047 | yes | yes | yes |
| osm_113311135 | 3819 | 0.39 | 648 | 0.078 | yes | yes | yes |
| osm_115069063 | 4594 | 0.46 | 855 | 0.048 | yes | yes | yes |
| osm_1156213044 | 2828 | 0.73 | 682 | 0.096 | yes | yes | yes |
| osm_1160575442 | 3708 | 0.58 | 240 | 0.064 | yes | yes | yes |
| osm_1169782635 | 2805 | 0.52 | 387 | 0.066 | yes | yes | yes |
| osm_117679849 | 2299 | 0.65 | 433 | 0.049 | yes | yes | yes |
| osm_118131873 | 3914 | 0.59 | 536 | 0.023 | yes | yes | yes |
| osm_118729437 | 3020 | 0.56 | 435 | 0.063 | yes | yes | yes |
| osm_118820675 | 3649 | 0.34 | 582 | 0.062 | yes | yes | yes |
| osm_119769710 | 2004 | 0.41 | 249 | 0.059 | yes | yes | yes |
| osm_1213613922 | 5593 | 0.46 | 268 | 0.055 | yes | yes | yes |
| osm_122090243 | 6452 | 0.68 | 1208 | 0.045 | yes | yes | yes |
| osm_122524476 | 2846 | 0.61 | 995 | 0.047 | yes | yes | yes |
| osm_1264998312 | 2551 | 0.45 | 754 | 0.076 | yes | yes | yes |
| osm_1265898391 | 4060 | 0.55 | 753 | 0.088 | yes | yes | yes |
| osm_1285316409 | 4133 | 0.35 | 591 | 0.063 | yes | yes | yes |
| osm_129101857 | 3259 | 0.45 | 826 | 0.104 | yes | yes | yes |
| osm_130552646 | 4254 | 0.50 | 390 | 0.065 | yes | yes | yes |
| osm_1315971778 | 3919 | 0.49 | 273 | 0.038 | yes | yes | yes |
| osm_134864602 | 2333 | 0.47 | 398 | 0.080 | yes | yes | yes |
| osm_1359379875 | 4490 | 0.57 | 423 | 0.046 | yes | yes | yes |
| osm_1368371116 | 3634 | 0.45 | 528 | 0.052 | yes | yes | yes |
| osm_137243010 | 4771 | 0.73 | 1171 | 0.048 | yes | yes | yes |
| osm_137283768 | 3904 | 0.57 | 400 | 0.053 | yes | yes | yes |
| osm_14047742 | 2380 | 0.50 | 320 | 0.061 | yes | yes | yes |
| osm_141008363 | 2382 | 0.60 | 560 | 0.109 | yes | yes | yes |
| osm_143776624 | 2287 | 0.62 | 481 | 0.071 | yes | yes | yes |
| osm_1494157810 | 3347 | 0.56 | 676 | 0.057 | yes | yes | yes |
| osm_152483595 | 5440 | 0.57 | 817 | 0.046 | yes | yes | yes |
| osm_152598338 | 2397 | 0.47 | 322 | 0.090 | yes | yes | yes |
| osm_1530369521 | 3679 | 0.64 | 591 | 0.074 | yes | yes | yes |
| osm_158221493 | 3150 | 0.27 | 334 | 0.072 | yes | yes | yes |
| osm_159636488 | 4755 | 0.63 | 762 | 0.068 | yes | yes | yes |
| osm_164152811 | 3288 | 0.41 | 290 | 0.059 | yes | yes | yes |
| osm_166852440 | 2983 | 0.59 | 283 | 0.052 | yes | yes | yes |
| osm_170936090 | 4829 | 0.50 | 769 | 0.041 | yes | yes | yes |
| osm_171558336 | 3798 | 0.59 | 340 | 0.028 | yes | yes | yes |
| osm_172310552 | 2895 | 0.40 | 280 | 0.031 | yes | yes | yes |
| osm_177330893 | 3654 | 0.57 | 656 | 0.048 | yes | yes | yes |
| osm_178240074 | 2265 | 0.56 | 462 | 0.088 | yes | yes | yes |
| osm_17830989 | 2891 | 0.39 | 428 | 0.047 | yes | yes | yes |
| osm_179048507 | 5305 | 0.64 | 673 | 0.069 | yes | yes | yes |
| osm_191641339 | 4755 | 0.59 | 1122 | 0.052 | yes | yes | yes |
| osm_19215302 | 2895 | 0.39 | 306 | 0.030 | yes | yes | yes |
| osm_194441549 | 3967 | 0.61 | 1177 | 0.025 | yes | yes | yes |
| osm_196899326 | 2519 | 0.37 | 261 | 0.065 | yes | yes | yes |
| osm_197724427 | 3228 | 0.39 | 506 | 0.088 | yes | yes | yes |
| osm_198415032 | 3026 | 0.51 | 570 | 0.109 | yes | yes | yes |
| osm_20299611 | 6612 | 0.44 | 300 | 0.080 | yes | yes | yes |
| osm_205747014 | 3054 | 0.53 | 847 | 0.063 | yes | yes | yes |
| osm_215200884 | 3311 | 0.40 | 538 | 0.116 | yes | yes | yes |
| osm_218188079 | 4071 | 0.54 | 528 | 0.043 | yes | yes | yes |
| osm_226496291 | 2013 | 0.36 | 186 | 0.073 | yes | yes | yes |
| osm_230261828 | 5380 | 0.60 | 591 | 0.090 | yes | yes | yes |
| osm_231524301 | 3465 | 0.55 | 380 | 0.052 | yes | yes | yes |
| osm_235166661 | 5453 | 0.39 | 405 | 0.110 | yes | yes | yes |
| osm_23840098 | 4193 | 0.60 | 878 | 0.028 | yes | yes | yes |
| osm_245390562 | 3431 | 0.49 | 399 | 0.023 | yes | yes | yes |
| osm_25507796 | 3626 | 0.55 | 409 | 0.041 | yes | yes | yes |
| osm_25671471 | 3679 | 0.47 | 359 | 0.049 | yes | yes | yes |
| osm_258811342 | 3266 | 0.41 | 292 | 0.086 | yes | yes | yes |
| osm_26175772 | 3131 | 0.70 | 653 | 0.038 | yes | yes | yes |
| osm_263456140 | 3830 | 0.63 | 641 | 0.046 | yes | yes | yes |
| osm_27782784 | 2775 | 0.57 | 326 | 0.070 | yes | yes | yes |
| osm_279357480 | 4945 | 0.51 | 518 | 0.036 | yes | yes | yes |
| osm_28213529 | 4769 | 0.71 | 727 | 0.040 | yes | yes | yes |
| osm_28825115 | 4570 | 0.54 | 653 | 0.073 | yes | yes | yes |
| osm_292665170 | 2173 | 0.30 | 351 | 0.086 | yes | yes | yes |
| osm_30174683 | 3597 | 0.45 | 337 | 0.109 | yes | yes | yes |
| osm_311644846 | 3017 | 0.39 | 449 | 0.084 | yes | yes | yes |
| osm_31321783 | 3624 | 0.51 | 644 | 0.032 | yes | yes | yes |
| osm_317474419 | 3990 | 0.49 | 615 | 0.064 | yes | yes | yes |
| osm_32346628 | 3475 | 0.53 | 477 | 0.041 | yes | yes | yes |
| osm_34405294 | 3887 | 0.46 | 243 | 0.080 | yes | yes | yes |
| osm_347376910 | 2006 | 0.33 | 293 | 0.048 | yes | yes | yes |
| osm_352414652 | 2582 | 0.58 | 392 | 0.084 | yes | yes | yes |
| osm_363133196 | 4627 | 0.59 | 940 | 0.065 | yes | yes | yes |
| osm_394182411 | 2639 | 0.43 | 283 | 0.080 | yes | yes | yes |
| osm_399996027 | 3964 | 0.60 | 521 | 0.061 | yes | yes | yes |
| osm_404430658 | 3436 | 0.29 | 492 | 0.094 | yes | yes | yes |
| osm_406120334 | 2286 | 0.50 | 446 | 0.037 | yes | yes | yes |
| osm_40816550 | 3436 | 0.51 | 622 | 0.096 | yes | yes | yes |
| osm_409834185 | 5434 | 0.56 | 604 | 0.031 | yes | yes | yes |
| osm_41748838 | 3755 | 0.57 | 285 | 0.085 | yes | yes | yes |
| osm_424067102 | 4172 | 0.35 | 367 | 0.076 | yes | yes | yes |
| osm_426154259 | 5815 | 0.58 | 631 | 0.046 | yes | yes | yes |
| osm_42783924 | 3551 | 0.55 | 591 | 0.049 | yes | yes | yes |
| osm_42871788 | 3136 | 0.53 | 710 | 0.037 | yes | yes | yes |
| osm_42990647 | 3714 | 0.54 | 460 | 0.031 | yes | yes | yes |
| osm_43598473 | 4422 | 0.43 | 789 | 0.045 | yes | yes | yes |
| osm_443108132 | 5757 | 0.47 | 613 | 0.089 | yes | yes | yes |
| osm_45482078 | 2097 | 0.48 | 284 | 0.066 | yes | yes | yes |
| osm_47657776 | 2064 | 0.63 | 425 | 0.050 | yes | yes | yes |
| osm_486846335 | 3151 | 0.46 | 595 | 0.046 | yes | yes | yes |
| osm_488429454 | 3665 | 0.58 | 627 | 0.054 | yes | yes | yes |
| osm_506575340 | 2184 | 0.40 | 264 | 0.075 | yes | yes | yes |
| osm_51068159 | 4939 | 0.68 | 567 | 0.067 | yes | yes | yes |
| osm_51765219 | 3996 | 0.58 | 646 | 0.049 | yes | yes | yes |
| osm_530262822 | 3666 | 0.60 | 863 | 0.067 | yes | yes | yes |
| osm_53930351 | 3590 | 0.48 | 627 | 0.044 | yes | yes | yes |
| osm_542888895 | 5139 | 0.53 | 965 | 0.061 | yes | yes | yes |
| osm_54412766 | 2198 | 0.55 | 555 | 0.059 | yes | yes | yes |
| osm_55494171 | 4584 | 0.62 | 915 | 0.110 | yes | yes | yes |
| osm_572443699 | 3192 | 0.54 | 856 | 0.042 | yes | yes | yes |
| osm_583743501 | 4370 | 0.56 | 471 | 0.085 | yes | yes | yes |
| osm_584033696 | 4297 | 0.64 | 496 | 0.084 | yes | yes | yes |
| osm_60009149 | 2794 | 0.36 | 426 | 0.092 | yes | yes | yes |
| osm_60238255 | 2963 | 0.56 | 457 | 0.057 | yes | yes | yes |
| osm_60905520 | 4178 | 0.54 | 765 | 0.082 | yes | yes | yes |
| osm_612265029 | 5209 | 0.59 | 682 | 0.025 | yes | yes | yes |
| osm_61498515 | 2939 | 0.41 | 297 | 0.102 | yes | yes | yes |
| osm_630395828 | 2893 | 0.60 | 536 | 0.077 | yes | yes | yes |
| osm_631651845 | 3610 | 0.50 | 704 | 0.085 | yes | yes | yes |
| osm_63951656 | 4406 | 0.51 | 392 | 0.106 | yes | yes | yes |
| osm_660550893 | 4525 | 0.46 | 1069 | 0.047 | yes | yes | yes |
| osm_662836845 | 2412 | 0.46 | 752 | 0.065 | yes | yes | yes |
| osm_669531024 | 2806 | 0.29 | 313 | 0.070 | yes | yes | yes |
| osm_770953497 | 3123 | 0.72 | 752 | 0.069 | yes | yes | yes |
| osm_773658468 | 4389 | 0.61 | 566 | 0.062 | yes | yes | yes |
| osm_779852386 | 3505 | 0.46 | 511 | 0.058 | yes | yes | yes |
| osm_803500133 | 2568 | 0.38 | 676 | 0.052 | yes | yes | yes |
| osm_807928916 | 5650 | 0.45 | 636 | 0.059 | yes | yes | yes |
| osm_820427206 | 4283 | 0.56 | 426 | 0.053 | yes | yes | yes |
| osm_83179212 | 2483 | 0.58 | 490 | 0.057 | yes | yes | yes |
| osm_841515314 | 3973 | 0.59 | 513 | 0.057 | yes | yes | yes |
| osm_8585805 | 5377 | 0.56 | 504 | 0.027 | yes | yes | yes |
| osm_86413456 | 2419 | 0.44 | 656 | 0.088 | yes | yes | yes |
| osm_87277405 | 5373 | 0.60 | 903 | 0.046 | yes | yes | yes |
| osm_890500956 | 2343 | 0.56 | 397 | 0.077 | yes | yes | yes |
| osm_89176333 | 2224 | 0.51 | 385 | 0.047 | yes | yes | yes |
| osm_892471222 | 3252 | 0.58 | 408 | 0.078 | yes | yes | yes |
| osm_90114329 | 3450 | 0.49 | 722 | 0.068 | yes | yes | yes |
| osm_9292566 | 4149 | 0.59 | 574 | 0.089 | yes | yes | yes |
| osm_948166845 | 2792 | 0.30 | 166 | 0.110 | yes | yes | yes |
| osm_95222745 | 2045 | 0.58 | 586 | 0.096 | yes | yes | yes |
| osm_95802415 | 3535 | 0.67 | 460 | 0.078 | yes | yes | yes |
| osm_97404285 | 3475 | 0.53 | 612 | 0.027 | yes | yes | yes |
| osm_97404293 | 2977 | 0.50 | 521 | 0.036 | yes | yes | yes |
| gen_000 | 4467 | 0.68 | 504 | 0.046 | yes | yes | yes |
| gen_001 | 4737 | 0.76 | 856 | 0.084 | yes | yes | yes |
| gen_002 | 3497 | 0.78 | 535 | 0.098 | yes | yes | yes |
| gen_003 | 5289 | 0.66 | 1207 | 0.104 | yes | yes | yes |
| gen_004 | 4446 | 0.69 | 1019 | 0.098 | yes | yes | yes |
| gen_005 | 3720 | 0.72 | 926 | 0.080 | yes | yes | yes |
| gen_006 | 4027 | 0.61 | 823 | 0.039 | yes | yes | yes |
| gen_007 | 4190 | 0.70 | 531 | 0.085 | yes | yes | yes |
| gen_008 | 5162 | 0.69 | 1044 | 0.082 | yes | yes | yes |
| gen_009 | 5246 | 0.67 | 922 | 0.080 | yes | yes | yes |
| gen_010 | 3092 | 0.63 | 611 | 0.084 | yes | yes | yes |
| gen_011 | 4122 | 0.73 | 651 | 0.093 | yes | yes | yes |
| gen_012 | 5229 | 0.60 | 547 | 0.104 | yes | yes | yes |
| gen_013 | 4596 | 0.55 | 435 | 0.087 | yes | yes | yes |
| gen_014 | 5197 | 0.64 | 801 | 0.079 | yes | yes | yes |
| gen_015 | 5357 | 0.69 | 999 | 0.112 | yes | yes | yes |
| gen_016 | 5592 | 0.79 | 1451 | 0.065 | yes | yes | yes |
| gen_017 | 4161 | 0.56 | 466 | 0.087 | yes | yes | yes |
| gen_018 | 3170 | 0.62 | 447 | 0.078 | yes | yes | yes |
| gen_019 | 5120 | 0.74 | 734 | 0.088 | yes | yes | yes |
| gen_020 | 4487 | 0.65 | 447 | 0.113 | yes | yes | yes |
| gen_021 | 3569 | 0.69 | 753 | 0.105 | yes | yes | yes |
| gen_022 | 5239 | 0.66 | 717 | 0.083 | yes | yes | yes |
| gen_023 | 3676 | 0.53 | 735 | 0.087 | yes | yes | yes |
| gen_024 | 4784 | 0.83 | 1080 | 0.089 | yes | yes | yes |
| gen_025 | 2754 | 0.68 | 786 | 0.083 | yes | yes | yes |
| gen_026 | 4001 | 0.62 | 686 | 0.086 | yes | yes | yes |
| gen_027 | 3945 | 0.70 | 1232 | 0.103 | yes | yes | yes |
| gen_028 | 5068 | 0.80 | 924 | 0.106 | yes | yes | yes |
| gen_029 | 3067 | 0.64 | 1080 | 0.090 | yes | yes | yes |
| gen_030 | 5093 | 0.72 | 714 | 0.095 | yes | yes | yes |
| gen_031 | 5420 | 0.80 | 1520 | 0.098 | yes | yes | yes |
| gen_032 | 6859 | 0.84 | 1558 | 0.078 | yes | yes | yes |
| gen_033 | 4489 | 0.56 | 572 | 0.100 | yes | yes | yes |
| gen_034 | 6079 | 0.62 | 914 | 0.097 | yes | yes | yes |
| gen_035 | 5289 | 0.68 | 1075 | 0.098 | yes | yes | yes |
| gen_036 | 6305 | 0.79 | 1597 | 0.089 | yes | yes | yes |
| gen_037 | 3864 | 0.84 | 1553 | 0.072 | yes | yes | yes |
| gen_038 | 5039 | 0.70 | 1009 | 0.091 | yes | yes | yes |
| gen_039 | 4379 | 0.86 | 1950 | 0.091 | yes | yes | yes |
| gen_040 | 4263 | 0.73 | 892 | 0.066 | yes | yes | yes |
| gen_041 | 4362 | 0.67 | 788 | 0.100 | yes | yes | yes |
| gen_042 | 4742 | 0.66 | 648 | 0.094 | yes | yes | yes |
| gen_043 | 4606 | 0.74 | 1328 | 0.073 | yes | yes | yes |
| gen_044 | 6109 | 0.62 | 1075 | 0.084 | yes | yes | yes |
| gen_045 | 5651 | 0.73 | 1821 | 0.096 | yes | yes | yes |
| gen_046 | 4022 | 0.64 | 754 | 0.053 | yes | yes | yes |
| gen_047 | 5524 | 0.84 | 1367 | 0.095 | yes | yes | yes |
| gen_048 | 5608 | 0.75 | 1271 | 0.078 | yes | yes | yes |
| gen_049 | 3985 | 0.75 | 1228 | 0.059 | yes | yes | yes |
| gen_050 | 6088 | 0.69 | 1560 | 0.078 | yes | yes | yes |
| gen_051 | 5214 | 0.77 | 1605 | 0.106 | yes | yes | yes |
| gen_052 | 5171 | 0.69 | 743 | 0.079 | yes | yes | yes |
| gen_053 | 5540 | 0.85 | 1843 | 0.089 | yes | yes | yes |
| gen_054 | 4018 | 0.73 | 992 | 0.065 | yes | yes | yes |
| gen_055 | 4333 | 0.67 | 332 | 0.089 | yes | yes | yes |
| gen_056 | 5647 | 0.66 | 890 | 0.110 | yes | yes | yes |
| gen_057 | 4283 | 0.67 | 464 | 0.103 | yes | yes | yes |
| gen_058 | 3705 | 0.73 | 859 | 0.066 | yes | yes | yes |
| gen_059 | 6306 | 0.81 | 1775 | 0.092 | yes | yes | yes |
| gen_060 | 4796 | 0.68 | 557 | 0.093 | yes | yes | yes |
| gen_061 | 3383 | 0.63 | 608 | 0.084 | yes | yes | yes |
| gen_062 | 4992 | 0.76 | 1547 | 0.073 | yes | yes | yes |
| gen_063 | 3779 | 0.62 | 583 | 0.080 | yes | yes | yes |
| gen_064 | 4649 | 0.69 | 1267 | 0.090 | yes | yes | yes |
| gen_065 | 3900 | 0.74 | 973 | 0.054 | yes | yes | yes |
| gen_066 | 4096 | 0.68 | 629 | 0.093 | yes | yes | yes |
| gen_067 | 5191 | 0.67 | 1096 | 0.072 | yes | yes | yes |
| gen_068 | 6423 | 0.67 | 972 | 0.085 | yes | yes | yes |
| gen_069 | 6007 | 0.59 | 822 | 0.096 | yes | yes | yes |
| gen_070 | 3625 | 0.78 | 1241 | 0.106 | yes | yes | yes |
| gen_071 | 5022 | 0.62 | 647 | 0.080 | yes | yes | yes |
| gen_072 | 4083 | 0.71 | 1099 | 0.078 | yes | yes | yes |
| gen_073 | 3172 | 0.55 | 600 | 0.056 | yes | yes | yes |
| gen_074 | 5425 | 0.73 | 764 | 0.053 | yes | yes | yes |
| gen_075 | 4189 | 0.61 | 610 | 0.097 | yes | yes | yes |
| gen_076 | 5797 | 0.75 | 900 | 0.077 | yes | yes | yes |
| gen_077 | 4443 | 0.66 | 1338 | 0.087 | yes | yes | yes |
| gen_078 | 4138 | 0.71 | 1241 | 0.062 | yes | yes | yes |
| gen_079 | 3979 | 0.76 | 955 | 0.106 | yes | yes | yes |
| gen_080 | 4348 | 0.64 | 699 | 0.084 | yes | yes | yes |
| gen_081 | 4616 | 0.81 | 1266 | 0.066 | yes | yes | yes |
| gen_082 | 4345 | 0.76 | 1624 | 0.077 | yes | yes | yes |
| gen_083 | 4398 | 0.80 | 1136 | 0.078 | yes | yes | yes |
| gen_084 | 4886 | 0.69 | 958 | 0.072 | yes | yes | yes |
| gen_085 | 5052 | 0.75 | 1302 | 0.090 | yes | yes | yes |
| gen_086 | 4816 | 0.78 | 1446 | 0.084 | yes | yes | yes |
| gen_087 | 4818 | 0.72 | 963 | 0.108 | yes | yes | yes |
| gen_088 | 5174 | 0.71 | 1003 | 0.073 | yes | yes | yes |
| gen_089 | 3344 | 0.69 | 769 | 0.114 | yes | yes | yes |
| gen_090 | 4411 | 0.80 | 1012 | 0.054 | yes | yes | yes |
| gen_091 | 4523 | 0.69 | 588 | 0.092 | yes | yes | yes |
| gen_092 | 4663 | 0.74 | 806 | 0.092 | yes | yes | yes |
| gen_093 | 3672 | 0.71 | 564 | 0.055 | yes | yes | yes |
| gen_094 | 4771 | 0.74 | 1152 | 0.046 | yes | yes | yes |
| gen_095 | 5323 | 0.79 | 1155 | 0.071 | yes | yes | yes |
| gen_096 | 4331 | 0.71 | 1201 | 0.067 | yes | yes | yes |
| gen_097 | 4359 | 0.72 | 1432 | 0.096 | yes | yes | yes |
| gen_098 | 4380 | 0.71 | 1589 | 0.077 | yes | yes | yes |
| gen_099 | 4239 | 0.73 | 741 | 0.066 | yes | yes | yes |
| gen_100 | 4920 | 0.75 | 765 | 0.042 | yes | yes | yes |
| gen_101 | 5611 | 0.77 | 1433 | 0.108 | yes | yes | yes |
| gen_102 | 5736 | 0.56 | 842 | 0.092 | yes | yes | yes |
| gen_103 | 4069 | 0.61 | 528 | 0.094 | yes | yes | yes |
| gen_104 | 5380 | 0.84 | 1529 | 0.105 | yes | yes | yes |
| gen_105 | 3502 | 0.71 | 959 | 0.057 | yes | yes | yes |
| gen_106 | 4262 | 0.58 | 1024 | 0.094 | yes | yes | yes |
| gen_107 | 5173 | 0.78 | 1744 | 0.079 | yes | yes | yes |
| gen_108 | 6634 | 0.83 | 1757 | 0.084 | yes | yes | yes |
| gen_109 | 3827 | 0.63 | 756 | 0.078 | yes | yes | yes |
| gen_110 | 4909 | 0.78 | 1286 | 0.041 | yes | yes | yes |
| gen_111 | 3739 | 0.76 | 1096 | 0.060 | yes | yes | yes |
| gen_112 | 5086 | 0.71 | 783 | 0.077 | yes | yes | yes |
| gen_113 | 3743 | 0.67 | 1459 | 0.072 | yes | yes | yes |
| gen_114 | 4646 | 0.75 | 1159 | 0.073 | yes | yes | yes |
| gen_115 | 4283 | 0.71 | 971 | 0.048 | yes | yes | yes |
| gen_116 | 4968 | 0.71 | 633 | 0.096 | yes | yes | yes |
| gen_117 | 3759 | 0.77 | 916 | 0.114 | yes | yes | yes |
| gen_118 | 3223 | 0.58 | 390 | 0.054 | yes | yes | yes |
| gen_119 | 6133 | 0.82 | 1168 | 0.074 | yes | yes | yes |
| gen_120 | 3801 | 0.67 | 1283 | 0.095 | yes | yes | yes |
| gen_121 | 4317 | 0.71 | 706 | 0.079 | yes | yes | yes |
| gen_122 | 5840 | 0.80 | 1851 | 0.085 | yes | yes | yes |
| gen_123 | 6417 | 0.74 | 1513 | 0.088 | yes | yes | yes |
| gen_124 | 3495 | 0.73 | 1057 | 0.116 | yes | yes | yes |
| gen_125 | 4416 | 0.76 | 686 | 0.070 | yes | yes | yes |
| gen_126 | 4997 | 0.65 | 858 | 0.086 | yes | yes | yes |
| gen_127 | 4297 | 0.78 | 1964 | 0.064 | yes | yes | yes |
| gen_128 | 3255 | 0.74 | 1224 | 0.094 | yes | yes | yes |
| gen_129 | 5189 | 0.72 | 1721 | 0.066 | yes | yes | yes |
| gen_130 | 4508 | 0.76 | 1697 | 0.074 | yes | yes | yes |
| gen_131 | 2322 | 0.72 | 447 | 0.105 | yes | yes | yes |
| gen_132 | 4759 | 0.75 | 1399 | 0.100 | yes | yes | yes |
| gen_133 | 5541 | 0.74 | 1242 | 0.103 | yes | yes | yes |
| gen_134 | 3255 | 0.64 | 718 | 0.096 | yes | yes | yes |
| gen_135 | 3939 | 0.61 | 577 | 0.108 | yes | yes | yes |
| gen_136 | 4142 | 0.72 | 1467 | 0.101 | yes | yes | yes |
| gen_137 | 3567 | 0.70 | 653 | 0.099 | yes | yes | yes |
| gen_138 | 4090 | 0.69 | 469 | 0.095 | yes | yes | yes |
| gen_139 | 6229 | 0.68 | 1066 | 0.092 | yes | yes | yes |
| gen_140 | 5093 | 0.68 | 1369 | 0.089 | yes | yes | yes |
| gen_141 | 4578 | 0.76 | 770 | 0.100 | yes | yes | yes |
| gen_142 | 3394 | 0.50 | 511 | 0.104 | yes | yes | yes |
| gen_143 | 4061 | 0.78 | 1046 | 0.095 | yes | yes | yes |
| gen_144 | 4489 | 0.77 | 975 | 0.080 | yes | yes | yes |
| gen_145 | 3277 | 0.80 | 951 | 0.077 | yes | yes | yes |
| gen_146 | 3643 | 0.80 | 872 | 0.080 | yes | yes | yes |
| gen_147 | 2966 | 0.74 | 812 | 0.093 | yes | yes | yes |
| gen_148 | 4399 | 0.70 | 1009 | 0.096 | yes | yes | yes |
| gen_149 | 4634 | 0.73 | 1259 | 0.079 | yes | yes | yes |

### 2.4 OSM 清單與排除名單

### Excluded / unselected OSM clusters (names; centre lat,lon)

**excluded_test_group** (5)

- way 19842206: Autodromo nazionale di Monza - anello alta velocità, Curva Alboreto, Curva Biassono (45.616, 9.281, 11439 m)
- way 24449918: Blanchimont, Bruxelles, Campus (50.431, 5.977, 7231 m)
- way 93207176: Bus Stop, Corkscrew, Curve di Lesmo (51.408, 12.299, 8010 m)
- way 175231434: 130R, 1コーナー, 2コーナー (34.844, 136.530, 6438 m)
- way 231328650: Bokszutca, Hungaroring (47.582, 19.242, 5434 m)

**excluded_val_group** (4)

- way 3945001: Abbey, Aintree, Becketts (52.066, -1.021, 6300 m)
- way 51308226: IMS Grand Prix Circuit, IMS Road Course, IMS Road Course - Alternate Corner 1 (39.791, -86.239, 9537 m)
- way 168247376: Moscow Raceway (55.997, 36.259, 5640 m)
- way 169851260: Stowe Circuit, Stowe CircuitPit (52.070, -1.016, 2119 m)

**excluded_not_road_circuit** (82)

- way 4818385: Drag Strip, Endurance Circuit, Flat Oval Layout (26.030, 50.517, 8729 m)
- way 5510199: Drag strip, Portland International Raceway, Shelton Chicane (45.595, -122.688, 3695 m)
- way 11371365: 2021 NASCAR chicane, Dogleg, International Horseshoe (29.185, -81.074, 7479 m)
- way 15444543: Bernie-Ecclestone-Kurve, Einfahrt Parabolika, Hochgeschwindigkeits-(Parabolika-)Kurve (49.329, 8.576, 7711 m)
- way 25805724: Back Straight, Barcroft, Chicane (54.457, -1.563, 4119 m)
- way 26543901: Adenauer Forst, Anbindung zum GP Kurs, Anbindung zur Müllenbachschleife (50.338, 6.949, 27537 m)
- way 27545411: Las Vegas Motor Speedway, Las Vegas half mile track (36.270, -115.010, 2679 m)
- way 28825444: Dragstrip, PWC lower hairpin, Sonoma Raceway (38.160, -122.452, 6230 m)
- way 30607736: European proving ground (41.531, 12.705, 3943 m)
- way 30997148: Stora Holm Övningsväg (57.774, 11.920, 5310 m)
- way 31323174: 2-Meilen-Superspeedway, Anbindung, DEKRA Lausitzring (51.527, 13.915, 18426 m)
- way 34350797: Atlantic, Bus Stop, Club Corner (35.489, -119.543, 7270 m)
- way 34405868: Chicane Dunlop, Chicane Ford, Chicane Maison Blanche (47.959, 0.214, 9852 m)
- way 37552701: Kansas Speedway, Kansas Speedway Road Course (39.117, -94.834, 4589 m)
- way 37713353: Pista El Jabalí, Pista Go-Karts (13.809, -89.333, 3339 m)
- way 38108321: Ovalrundkurs ORK (53.071, 7.512, 12248 m)
- way 39168589: Driving Center Baden (48.767, 8.080, 2685 m)
- way 42957115: Chikanen, Depåkurvan, Dragstripen (58.370, 15.279, 5351 m)
- way 50403229: Ovale de Miramas (43.577, 4.972, 16338 m)
- way 60096117: New Hampshire Motor Speedway, Road Course (43.363, -71.459, 3685 m)
- way 73948830: Clark International Speedway (15.206, 120.535, 4482 m)
- way 80360722: Kentucky Speedway (38.713, -84.918, 2940 m)
- way 87185988: BOAC, Bikeworld, Birrane's Bends (53.257, -6.753, 4394 m)
- way 91693847: Washington State Patrol Academy (47.243, -123.157, 5261 m)
- way 97744375: Rockingham Motor Speedway Oval (52.515, -0.662, 6026 m)
- way 100566836: Circuit routier Sanair #3, Piste d’accélération Sanair, Sanair International Speedway (45.533, -72.878, 2795 m)
- way 108159182: Homestead-Miami Speedway (25.451, -80.406, 5009 m)
- way 116034341: 1/4 Mile Track, 1/4 Mile track, Charlotte Motor Speedway (35.355, -80.684, 5622 m)
- way 116663958: Driveway Austin Motorsports Academy (30.264, -97.656, 2881 m)
- way 118719177: Автокрос, Велике кільце, Мале кільце (50.435, 30.297, 7268 m)
- way 119238784: 1/3 Mile Oval, Iowa Speedway, Iowa Speedway Road Course (41.674, -93.015, 2456 m)
- way 120256339: Pacific Raceways Drag Strip - Lane 2, Seattle Pacific Raceways Road Course, Seattle Pacific Raceways Road Course Escape Route (47.321, -122.150, 5066 m)
- way 129241665: Blyton Park Driving Centre (53.459, -0.689, 3248 m)
- way 130727688: Folkracebanan, MotoCrossbanan (60.593, 16.976, 2688 m)
- way 131480730: Handling Track (40.318, 17.818, 7107 m)
- way 134706205: Anneau de Vitesse (49.177, 1.308, 4443 m)
- way 137284296: Bondurant Course, Dragstrip, Main Road Course (33.271, -111.971, 6422 m)
- way 148622740: Fuji Speedway (35.376, 138.933, 4676 m)
- way 151397704: Drifting Course, Road Course, Short Course (41.981, -71.826, 3267 m)
- way 158623218: Skidpad (31.263, -103.262, 2318 m)
- way 168477013: Rallycross Layout, YAS Marina Circuit, Yas Marina Circuit (24.468, 54.606, 7386 m)
- way 170005848: Arnold Clark Chicane, Butcher's, Clark's (56.129, -3.499, 2714 m)
- way 172188975: Depot, Prosta startowa, Tor kartingowy (52.418, 16.812, 5458 m)
- way 177186595: Brooklands Hairpin, Cowles Straight, Dibeni (51.706, -4.322, 3928 m)
- way 177535327: Heinjoen asfattirata, Rallisprint-rata (62.801, 27.548, 4632 m)
- way 186485433: Dust & Gravel Oval (40.315, 17.805, 2151 m)
- way 187997017: 十勝スピードウェイ (42.631, 143.283, 6481 m)
- way 191172211: Kari Motor Speedway (10.902, 77.053, 2660 m)
- way 193640961: Drag Strip (-23.798, 133.868, 2161 m)
- way 195221875: Police Academy Testing Course (39.211, -94.501, 3077 m)
- way 198326166: スバル研究実験センター　テストコース (36.411, 139.588, 4251 m)
- way 205025102: Michigan International Speedway Road Course, Speedway (42.065, -84.237, 8793 m)
- way 231405470: LaCrosse Fairgrounds Speedway (43.903, -91.105, 2375 m)
- way 245545513: Rockingham Speedway, Rockingham Speedway Infield Course, Rockingham Speedway Road Course (34.974, -79.612, 2928 m)
- way 245545520: Rockingham Speedway (34.979, -79.624, 3250 m)
- way 264771550: Anfahrt, Bremsenstrecke, Erweiterungsoption (50.911, 6.227, 9814 m)
- way 274498898: マツダ美祢自動車試験場 (34.146, 131.102, 3333 m)
- way 284549195: Benaraby Drag Strip (-24.035, 151.360, 2935 m)
- way 288848523: AMS Small Oval, Atlanta Motor Speedway Road Course, Atlanta Motor Speedway Road Course Chicane (33.386, -84.319, 4602 m)
- way 298009120: Jamwest Speedway (18.214, -78.249, 2930 m)
- way 330638123: Circuito de Karts - Autodromo de Salto (-31.416, -57.959, 2151 m)
- way 372888253: Matterley Basin Motocross Circuit (51.050, -1.232, 2012 m)
- way 381117472: Driving Center Castellet (43.246, 5.805, 2400 m)
- way 399731848: Motor Speedway Resort Houston (29.279, -95.420, 4579 m)
- way 417010846: Aire de freinage – CHARLIE – Braking pad, Ovale haute vitesse – BRAVO – High-Speed Oval (45.698, -73.869, 9321 m)
- way 440110232: Wallerfield International Raceway, Wallerfield International Raceway Drag Strip (10.613, -61.211, 2010 m)
- way 450090770: Ovale basse vitesse – ALPHA – Low-Speed Oval (45.698, -73.869, 6868 m)
- way 451512523: Motocross (40.025, 18.318, 2124 m)
- way 574627544: Champion Motor Speedway (42.622, -83.283, 2292 m)
- way 615339837: Tor Motocrossowy/Offroad Torzym (52.300, 15.088, 2110 m)
- way 640439333: Ovalrundkurs (47.909, 8.730, 4086 m)
- way 910651794: Polecat Driving Academy (35.300, -86.475, 3227 m)
- way 986875937: High Speed Oval (39.927, -3.155, 7298 m)
- way 986879393: Dry handling track (39.931, -3.162, 3559 m)
- way 988769403: Handling Track 3 (-44.876, 169.098, 4341 m)
- way 988776912: Handling Track 1, Handling Track 12, Handling Track 8 (-44.885, 169.078, 5333 m)
- way 988776922: Handling Track 10, Handling Track 2, Handling Track 2a (-44.883, 169.088, 4951 m)
- way 988776925: Handling Track 11, Handling Track 11a (-44.882, 169.089, 2110 m)
- way 988776936: Handling Track 9 (-44.876, 169.080, 2058 m)
- way 988776948: Handling Track 5 (-44.876, 169.102, 2115 m)
- way 1228140594: Grandsport Speedway (29.326, -95.047, 2206 m)
- way 1230419757: motocross, motocross Villarcayo (42.938, -3.548, 2785 m)

**excluded_not_road_circuit_review2** (80)

- way 10440074: Willow Springs International Raceway (34.870, -118.260, 3944 m)
- way 17470770: Circuit Goodyear (49.799, 6.105, 8821 m)
- way 22740179: Bacharach, Bentley, Chicago (51.118, -0.539, 2847 m)
- way 23285808: Arie Luyendykbocht, CM.com Circuit Zandvoort, CM.com bocht (52.388, 4.549, 4515 m)
- way 23410503: 10, 12, 13 (2.759, 101.734, 6259 m)
- way 29699123: Courbe de Pouas, Courbe des Gorgeolles, Double-Droite de Villeroy (47.367, 4.903, 5083 m)
- way 33691667: Torparsvängen (58.391, 15.726, 2502 m)
- way 38196842: HAK (53.054, 7.509, 3932 m)
- way 42851179: Turn 1, Turn 10A, Turn 10B (42.406, -86.140, 4009 m)
- way 45249213: Calder Park Raceway, Calder Park Thunderdome (-37.674, 144.755, 4716 m)
- way 51319172: Road Course (36.270, -115.020, 5427 m)
- way 55063246: Turn 1, Turn 10, Turn 11 (-6.542, 106.858, 3974 m)
- way 77501826: Curva Merzario, Curva Zampini, Curva monte Sperello (43.129, 12.240, 2658 m)
- way 89374807: Collie Race Track (-33.430, 116.246, 3043 m)
- way 95507048: Autódromo Internacional Velopark, Reta de Arrancada (-29.820, -51.320, 3314 m)
- way 96982412: Red Star (-26.073, 28.755, 4436 m)
- way 98211795: Sports Car/Motorcycle Racing (50.631, -97.057, 2148 m)
- way 104503520: Turn 1, Turn 2, Turn 3 (33.041, -97.280, 5163 m)
- way 107508989: Milwaukee Mile, Road Circuit (43.018, -88.012, 3023 m)
- way 112022834: Boxes, Curva 1, Curva 2 (-30.051, -51.016, 3986 m)
- way 113961777: BRC track (13.820, 121.277, 3855 m)
- way 115967924: BMW Teststrecke (48.652, 12.461, 3807 m)
- way 131439569: Arquibancadas, Bico de Pato, Café (-23.706, -46.699, 4592 m)
- way 136717490: Circuit Gilles-Villeneuve (45.505, -73.524, 5189 m)
- way 149466058: Lotus Test Track (52.558, 1.179, 4192 m)
- way 158623191: El Camino Road Course, Serpentine Course (31.271, -103.258, 20199 m)
- way 165882186: Μελλοντικό Αυτοκινητοδρόμιο Χαλανδρίτσας/Πάτρας (38.085, 21.784, 4917 m)
- way 169361659: Боксове, Дракон (42.339, 24.737, 3304 m)
- way 180008394: Gateway International Raceway, World Wide Technology Raceway Road Course (38.653, -90.138, 3652 m)
- way 180617876: Tour 1, Tour 10, Tour 11 (14.599, -17.020, 5611 m)
- way 182180341: Road Course (47.255, -123.187, 4211 m)
- way 183478998: K1, K10, K11 (41.074, 23.516, 3382 m)
- way 191818361: Boxes, Sector 1, Sector 2 (-38.854, -68.155, 5604 m)
- way 198626420: Тркачка патека (41.527, 20.960, 2073 m)
- way 220556257: Shennandoah Circuit (39.240, -77.980, 3914 m)
- way 225264359: North Track, South Track (40.851, -80.348, 4777 m)
- way 231449083: Kemora, Varikkotie (63.418, 23.986, 3745 m)
- way 240211101: 피트 레인 (37.083, 129.018, 3412 m)
- way 261477881: Sector 1, Sector 2, Sector 3 (-36.731, -64.350, 5971 m)
- way 273873263: Испытательный трек (55.051, 37.617, 21810 m)
- way 283084235: Circuit Rallye terre de Monteils (44.081, 4.181, 5556 m)
- way 288529113: Autódromo (-18.393, -70.331, 3779 m)
- way 290177249: Depåkurvan, Dubbelknixen, Ejes kurva (59.383, 14.517, 3389 m)
- way 297294975: Loop - A, Loop - B, Loop - C (34.434, -84.175, 3283 m)
- way 306234479: Сириус Автодром (43.411, 39.967, 3381 m)
- way 313109296: Whiskey Hill Raceway (42.232, -72.246, 3666 m)
- way 316773205: 3bis (45.849, 3.119, 4312 m)
- way 323649196: Africa Road, Cross Country Road (40.313, 17.806, 13946 m)
- way 338163706: Breedon Everard Raceway (-20.109, 28.571, 3480 m)
- way 343329151: Bus Stop, Carousel (42.490, -89.112, 2745 m)
- way 345816065: Road Circuit (-37.214, 145.082, 2308 m)
- way 346649664: Circuito Principal, El Frijol (25.861, -100.216, 4110 m)
- way 400713789: ช้าง อินเตอร์เนชั่นแนล เซอร์กิต, แดรกสตริป (14.958, 103.087, 6325 m)
- way 438021322: 筑波サーキット (36.153, 139.925, 2487 m)
- way 444205375: Carousel, The Keyhole, Thunder Valley (40.684, -82.640, 4077 m)
- way 461244538: The Farm (-33.265, 151.234, 4963 m)
- way 478876097: Velo Città (-22.289, -46.847, 5068 m)
- way 486868842: Exotics Racing Course (36.282, -115.017, 2424 m)
- way 505109409: Huachalalume (-29.981, -71.219, 2259 m)
- way 561657468: Pista de Carreras del Circuito de Salinas (17.970, -66.262, 3364 m)
- way 596603809: Tony Rust Race Track (-22.567, 17.003, 3806 m)
- way 605367312: Autódromo Hermanos Rodríguez (19.404, -99.095, 6104 m)
- way 640496290: Dauerlauf- und Handlingkurs (47.920, 8.728, 4694 m)
- way 651693293: A 코스, B 코스, 풀코스 (38.006, 128.294, 5695 m)
- way 717955196: Off Ramp, On Ramp (43.823, -71.250, 4590 m)
- way 810244075: Unnamed Road Course (26.511, -81.042, 4335 m)
- way 831783141: Curva da Garrafa, Curva da Tourada, Curva do Casino (-14.930, 13.470, 2524 m)
- way 892351904: La Junta Raceway (38.040, -103.523, 2049 m)
- way 914202229: Hedge Hollow Raceway (38.401, -94.171, 7665 m)
- way 917054622: Los Golondrinas (-28.743, -66.362, 4100 m)
- way 945572053: TVS Agalakottai Circuit (12.511, 77.683, 3492 m)
- way 974158349: Bypass, Caspell Straightaway, Half-Pipe (45.368, -120.744, 4126 m)
- way 1005772615: מוטורסיטי (31.270, 34.728, 2686 m)
- way 1011942069: Optional Chichane (51.560, -114.013, 4166 m)
- way 1043569622: Circuit ICAR, Piste d'accélération de 1/4 mile (45.680, -74.022, 4400 m)
- way 1061184414: Talladega Grand Prix Raceway (33.504, -86.003, 2866 m)
- way 1131916351: Rodin Test Track Three (-42.574, 173.100, 2812 m)
- way 1362831361: 深圳智能网联交通高速公路 (22.700, 114.432, 3153 m)
- way 1458857603: Competition Ridge (34.593, -114.084, 2297 m)
- way 1557375600: The Italian Canyon (33.366, -97.433, 5333 m)

### Admitted OSM tracks (all 150; NEW = added in this extension; names = OSM name tags of the cluster)

- NEW osm_1007989410: حلبة كورنيش جدة (21.639, 39.102, 5967 m)
- osm_101182095: Timaru International Motor Raceway (-44.292, 171.201, 2373 m)
- NEW osm_1017340351: Miami International Autodrome (25.956, -80.237, 5370 m)
- NEW osm_1032966988: 首钢钢铁赛道 (40.015, 119.500, 3683 m)
- NEW osm_103598914: Circuito Vitacir Paludo (-28.850, -51.854, 2922 m)
- osm_10431309: Streets of Willow Springs (34.875, -118.261, 2489 m)
- NEW REPL osm_104661118: Circuito Vasco Sameiro (41.586, -8.450, 2739 m)
- osm_107581031: スポーツランドSUGO (38.139, 140.779, 3555 m)
- osm_1092277633: Adria International Raceway (45.045, 12.148, 2663 m)
- osm_110390474: コース2000 (36.151, 139.922, 2114 m)
- osm_111368196: Botniaring; Botniaring varikkokaista (62.624, 22.020, 3961 m)
- NEW osm_1126505364: 大庆赛车场 (46.674, 125.091, 2835 m)
- NEW osm_113311135: Autodromo Víctor Borrat Fabini (-34.784, -55.922, 3819 m)
- osm_115069063: オートポリス (33.036, 130.969, 4594 m)
- NEW osm_1156213044: ABB FIA Formula E São Paulo E-Prix (-23.515, -46.638, 2828 m)
- NEW osm_1160575442: Autódromo Municipal "Enrique Quique Freile" (-50.323, -72.151, 3708 m)
- NEW osm_1169782635: Bird; Cannonball Baker Straight; Cimarron Straight (36.222, -96.593, 2805 m)
- osm_117679849: Autodromo di Morano sul Po (45.154, 8.348, 2299 m)
- osm_118131873: Autodromo Asociacion Volantes Mar y Valle (-43.301, -65.273, 3914 m)
- osm_118729437: Autódromo Internacional Ayrton Senna (-23.281, -51.164, 3020 m)
- osm_118820675: 鄂尔多斯赛道 (39.619, 109.872, 3649 m)
- osm_119769710: エビスサーキット 東コース (37.642, 140.375, 2004 m)
- NEW osm_1213613922: Flatrock Racetrack (35.882, -84.753, 5593 m)
- osm_122090243: Canada Corner; Carousel; Hurry Downs (43.802, -87.993, 6452 m)
- NEW osm_122524476: Hidden Valley Raceway (-12.445, 130.907, 2846 m)
- NEW osm_1264998312: Autodromo Panamá (8.706, -79.863, 2551 m)
- NEW REPL osm_1265898391: Circuito de Sevilla (37.459, -5.724, 4060 m)
- NEW osm_1285316409: Chicane; Circuit Mont-Tremblant (46.188, -74.609, 4133 m)
- osm_129101857: Trkaća staza Zalužani (44.850, 17.224, 3259 m)
- osm_130552646: Ascari; Boxes; Confitería (-34.691, -58.456, 4254 m)
- NEW osm_1315971778: Clayton Corner; Esses; Mario Andretti Straight (44.046, -78.670, 3919 m)
- NEW osm_134864602: HSR九州サーキットコース (32.898, 130.879, 2333 m)
- NEW osm_1359379875: Barbeque; Cheetah; Clubhouse (-26.000, 28.069, 4490 m)
- NEW osm_1368371116: AMC Chicane; AMC Fast; Apex Motors Club (33.082, -112.129, 3634 m)
- NEW osm_137243010: Brainerd International Raceway (46.419, -94.273, 4771 m)
- osm_137283768: Heartland Park Raceway (38.931, -95.678, 3904 m)
- NEW osm_14047742: Zwartkops Raceway (-25.811, 28.111, 2380 m)
- NEW osm_141008363: Symmons Plains Raceway (-41.658, 147.250, 2382 m)
- NEW osm_143776624: East Fortune Circuit (55.999, -2.713, 2287 m)
- NEW osm_1494157810: Euromarque Motorsport Park; Raceway Ruapuna Park (-43.530, 172.480, 3347 m)
- NEW osm_152483595: Lusail International Circuit; MotoGP Long Lap Penalty (25.492, 51.448, 5440 m)
- NEW osm_152598338: ทางแข่งไทยแลนด์เซอร์กิต (13.912, 100.166, 2397 m)
- NEW osm_1530369521: Zhuzhou International Circuit (27.826, 113.057, 3679 m)
- NEW osm_158221493: Autódromo PistCicuito Largo (-53.798, -67.774, 3150 m)
- NEW osm_159636488: Agostini; Bentley Straight; Bomb Hole (52.467, 0.954, 4755 m)
- NEW osm_164152811: Circuit des Écuyers (49.106, 3.508, 3288 m)
- NEW osm_166852440: Bobbies, Castle Combe Circuit; Castle Combe Circuit; The Esses, Castle Combe Circuit (51.489, -2.206, 2983 m)
- NEW osm_170936090: Circuito Internacional de Termas de Rio Hondo (-27.510, -64.922, 4829 m)
- NEW osm_171558336: Chicane; Fordwater. Goodwood Motor Circuit; Lavant (50.863, -0.768, 3798 m)
- NEW osm_172310552: Harris Hill Raceway (29.918, -97.877, 2895 m)
- osm_177330893: 岡山国際サーキット (34.920, 134.224, 3654 m)
- NEW osm_178240074: Circuit Jules Tacheny; Didier de Radigues; Fergus Anderson (50.301, 4.653, 2265 m)
- NEW REPL osm_17830989: Grattan Raceway (43.097, -85.378, 2891 m)
- osm_179048507: Istanbul Park (40.963, 29.415, 5305 m)
- osm_191641339: Autódromo Ciudad de Rafaela (-31.199, -61.473, 4755 m)
- osm_19215302: Nelson Ledges Road Course (41.306, -81.014, 2895 m)
- NEW osm_194441549: Autódromo de Benguela (-12.604, 13.384, 3967 m)
- osm_196899326: Circuit d'Alès (44.157, 4.071, 2519 m)
- osm_197724427: Bishopscourt Racing Circuit (54.302, -5.580, 3228 m)
- osm_198415032: Circuit du Mas du Clos (45.936, 2.303, 3026 m)
- NEW osm_20299611: Fish Hook; Hog Pen; Horseshoe (36.553, -79.206, 6612 m)
- NEW REPL osm_205747014: Circuit de Loire-Atlantique (47.345, -1.793, 3054 m)
- NEW REPL osm_215200884: Circuit de Chenevières (48.514, 6.646, 3311 m)
- NEW osm_218188079: Acceso a boxes; Automotor Club Comodoro Rivadavia (-45.906, -67.540, 4071 m)
- NEW osm_226496291: 日本海間瀬サーキット (37.745, 138.803, 2013 m)
- NEW osm_230261828: Curva Carlos Checa; Curva Marc Márquez; Shortcut Motorland Aragon (41.079, -0.207, 5380 m)
- NEW REPL osm_231524301: Motopark Raceway (62.056, 27.564, 3465 m)
- NEW osm_235166661: Monticello Motor Club (41.621, -74.699, 5453 m)
- NEW osm_23840098: Fahrerlagerkurve; Gegengerade; Nocksteinkehre (47.824, 13.171, 4193 m)
- NEW osm_245390562: Autódromo da Paraíba; Boxes; Circuito 2 (-7.235, -35.164, 3431 m)
- osm_25507796: Biķernieku trase (56.972, 24.224, 3626 m)
- osm_25671471: MMRT (13.005, 79.980, 3679 m)
- NEW osm_258811342: СТЦ Кузбасский автодром (55.281, 85.667, 3266 m)
- osm_26175772: Queensland Raceway; Queensland Raceway Infield (-27.694, 152.654, 3131 m)
- NEW osm_263456140: Johor Circuit (1.482, 103.906, 3830 m)
- osm_27782784: Bedford Autodrome West Circuit (52.236, -0.472, 2775 m)
- NEW osm_279357480: Calabogie Motorsports Park (45.303, -76.674, 4945 m)
- NEW osm_28213529: Twin Ring Motegi (36.532, 140.236, 4769 m)
- osm_28825115: Thunderhill Raceway (39.543, -122.331, 4570 m)
- NEW osm_292665170: Autódromo Lourenço Schreiner (-26.188, -49.359, 2173 m)
- osm_30174683: Autódromo Teófilo Bucaram Saadi (-2.238, -80.878, 3597 m)
- NEW osm_311644846: Gotland Ring (57.838, 18.837, 3017 m)
- osm_31321783: Sachsenring (50.792, 12.682, 3624 m)
- NEW osm_317474419: Autódromo de San Carlos (9.664, -68.558, 3990 m)
- NEW osm_32346628: Circuito Raul Boesel (-25.455, -49.194, 3475 m)
- osm_34405294: Circuit de Charade (45.742, 3.039, 3887 m)
- NEW REPL osm_347376910: Circuito Martin Fierro (-36.772, -59.111, 2006 m)
- NEW osm_352414652: Hampton Downs Club Circuit; Hampton Downs International Circuit; Hampton Downs National Circuit (-37.356, 175.078, 2582 m)
- NEW osm_363133196: Autódromo Internacional do Algarve; Curva Craig Jones; Curva Galp (37.233, -8.628, 4627 m)
- NEW osm_394182411: Autódromo Fazenda Capuava (-23.065, -47.100, 2639 m)
- NEW osm_399996027: Bolderberg; Eerste linkse; Gilles Villeneuve (50.994, 5.259, 3964 m)
- NEW REPL osm_404430658: Shannonville Motorsports Park (44.225, -77.158, 3436 m)
- NEW osm_406120334: Autodromo "Oscar Cacho Franco" (-36.810, -59.946, 2286 m)
- osm_40816550: Circuit de L'Anneau du Rhin - Alternative; Circuit de L'Anneau du Rhin - Biltzheim; Loisir 4.0 KM (47.949, 7.424, 3436 m)
- NEW osm_409834185: Inner Loop; Outer Loop; Short Course (42.344, -76.928, 5434 m)
- osm_41748838: Arnaud Biet : Double Droit 40 M et 20 M; Circuit du Val de Vienne; Gauche 20 M (46.198, 0.633, 3755 m)
- NEW osm_424067102: Manfeild: Circuit Chris Amon (-40.237, 175.556, 4172 m)
- NEW osm_426154259: Bishop Bend; Club Circuit; Collier Curve (27.448, -81.356, 5815 m)
- NEW osm_42783924: Circuito de Albacete (39.004, -1.795, 3551 m)
- osm_42871788: Palm Beach International Raceway (26.925, -80.305, 3136 m)
- osm_42990647: Arctic Circle Raceway (66.423, 14.449, 3714 m)
- NEW osm_43598473: Phillip Island GP Circuit (-38.497, 145.234, 4422 m)
- NEW osm_443108132: Thermal Club; Thermal Club - North Palm Circuit; Thermal Club - South Palm Circuit (33.603, -116.151, 5757 m)
- osm_45482078: Porsche Ring (58.401, 24.452, 2097 m)
- osm_47657776: Autodrome du Var (43.350, 6.335, 2064 m)
- NEW osm_486846335: Autódromo Internacional de Caruaru; Boxes (-8.236, -35.985, 3151 m)
- NEW REPL osm_488429454: Transilvania Motor Ring (46.433, 24.425, 3665 m)
- NEW osm_506575340: Cafetódromo Víctor H. Brils (-24.429, -65.294, 2184 m)
- osm_51068159: Corsia Box (37.518, 14.302, 4939 m)
- NEW osm_51765219: Circuit Ricardo Tormo; FE; MotoGp Long Lap (39.486, -0.634, 3996 m)
- NEW REPL osm_530262822: Curva 1; Curva 10 (Cremona); Curva 11 (San Martino) (45.084, 10.315, 3666 m)
- NEW osm_53930351: Autódromo José Tobar (0.379, -78.100, 3590 m)
- NEW osm_542888895: The Bend Asian Le Mans Series Circuit; The Bend International Circuit Link; The Bend West (-35.304, 139.518, 5139 m)
- osm_54412766: Piste vitesse (45.243, -0.096, 2198 m)
- NEW osm_55494171: Circuito Monteblanco (37.360, -6.571, 4584 m)
- NEW osm_572443699: Summit Point Circuit (39.234, -77.970, 3192 m)
- NEW REPL osm_583743501: Curvelo Short (-18.811, -44.406, 4370 m)
- NEW osm_584033696: Autodromo internacional Jose Carlos Bassi (-33.691, -65.495, 4297 m)
- NEW osm_60009149: Autodromo de Tocancipa (4.962, -73.948, 2794 m)
- osm_60238255: Winton Motor Raceway (-36.520, 146.088, 2963 m)
- NEW osm_60905520: Autodrom Most (50.519, 13.608, 4178 m)
- NEW REPL osm_612265029: Bypass; Curva Biondetti; Curva Borgo San Lorenzo (43.994, 11.371, 5209 m)
- NEW osm_61498515: Circuit Pau-Arnos (43.447, -0.534, 2939 m)
- NEW osm_630395828: Pukekohe Race Track with Chicane (-37.216, 174.916, 2893 m)
- NEW osm_631651845: Aleja serwisowa; Shell Eco-marathon lay-out; Silesia Ring (50.530, 18.094, 3610 m)
- NEW osm_63951656: Circuit de Nevers Magny-Cours (46.859, 3.167, 4406 m)
- NEW osm_660550893: KymiRing GP Circuit; KymiRingin varikko (60.880, 26.479, 4525 m)
- NEW REPL osm_662836845: Fontenay le compte , circuit de vendée (46.439, -0.800, 2412 m)
- NEW osm_669531024: Chicane; Putnam Park Road Course (39.582, -86.748, 2806 m)
- NEW osm_770953497: Sandown Motor Circuit (-37.948, 145.164, 3123 m)
- NEW osm_773658468: Chicane Senna; Circuito de Jerez; Curva Alex Criville (36.709, -6.028, 4389 m)
- NEW osm_779852386: 麗寶賽道 (24.317, 120.684, 3505 m)
- NEW osm_803500133: Circuit de Lurcy-Levis (46.719, 2.955, 2568 m)
- NEW osm_807928916: Kuwait Motor Town (28.926, 48.142, 5650 m)
- NEW osm_820427206: Britten's; Cascades; Clay Hill (53.171, -2.615, 4283 m)
- NEW osm_83179212: Autodromo Franciacorta; Autodromo Franciacorta Chicane (45.513, 10.004, 2483 m)
- NEW osm_841515314: Coppice; Craner Curves; Fogarty's (52.829, -1.375, 3973 m)
- NEW osm_8585805: Masarykův okruh (49.209, 16.453, 5377 m)
- osm_86413456: Circuit Asphalte (45.539, 3.267, 2419 m)
- NEW osm_87277405: دبي أوتودروم (25.051, 55.234, 5373 m)
- NEW osm_890500956: 天津 V1 汽车世界赛车场 (39.381, 116.989, 2343 m)
- NEW osm_89176333: Roy Hesketh Circuit (-29.623, 30.425, 2224 m)
- NEW osm_892471222: Anglesey Circuit; Banking; Bus Stop (53.192, -4.496, 3252 m)
- osm_90114329: Taupo International Motorsport Park (-38.666, 176.143, 3450 m)
- NEW osm_9292566: Club Course; Motorcycle Turn 12; Road Atlanta Racetrack (34.143, -83.814, 4149 m)
- osm_948166845: Circuit SSV (48.754, 3.277, 2792 m)
- osm_95222745: Padborg Park (54.867, 9.272, 2045 m)
- osm_95802415: Circuit d'Albi (43.912, 2.120, 3535 m)
- osm_97404285: Thunderbolt (39.362, -75.077, 3475 m)
- osm_97404293: Lightning (39.361, -75.054, 2977 m)

**valid_unnamed_not_selected** (249): valid circuits without any name tag, never selected: osm_414186088, osm_529575354, osm_21270440, osm_22876973, osm_23170458, osm_27908518, osm_28824480, osm_32693149, osm_38288426, osm_228837050, osm_42851984, osm_42853481, osm_44192005, osm_45535913, osm_47075845, osm_47378308, osm_48737163, osm_48766659, osm_53021031, osm_56130701, osm_56131915, osm_58206714, osm_70043234, osm_72577413, osm_74887065, osm_75723206, osm_77852104, osm_78335999, osm_83675991, osm_83871979, osm_85226080, osm_85511756, osm_85519508, osm_93067101, osm_95045629, osm_259382300, osm_98231548, osm_99564907, osm_106472150, osm_110485750, osm_117084810, osm_117430149, osm_117430154, osm_119486523, osm_741001472, osm_130112037, osm_136054940, osm_138556175, osm_144463799, osm_144766397, osm_145804381, osm_146516092, osm_164452250, osm_149097694, osm_149901168, osm_156364089, osm_160833170, osm_166933722, osm_167355166, osm_169907092, osm_173176076, osm_175085693, osm_179221809, osm_638604433, osm_182649697, osm_182700373, osm_183777726, osm_186434972, osm_188908522, osm_191053406, osm_191923391, osm_193278223, osm_193696511, osm_193768834, osm_194095848, osm_336152856, osm_194544638, osm_194653541, osm_194714038, osm_201204067, osm_202052514, osm_202139562, osm_1292822252, osm_205400796, osm_208928205, osm_211143911, osm_214613206, osm_224390326, osm_218017846, osm_695609632, osm_1492056790, osm_229179235, osm_229220546, osm_230227827, osm_230330055, osm_230507597, osm_230525136, osm_1166159980, osm_233220841, osm_234149609, osm_237456804, osm_671420801, osm_243608030, osm_247789484, osm_252762414, osm_256898883, osm_261069261, osm_261476125, osm_261479356, osm_261993714, osm_261993718, osm_275794914, osm_261995728, osm_261995732, osm_265585765, osm_265586903, osm_271049473, osm_274141379, osm_288004311, osm_291856211, osm_293467712, osm_681663025, osm_296458007, osm_298904865, osm_300413072, osm_301640152, osm_308117222, osm_310955817, osm_316666880, osm_319917171, osm_320332076, osm_321353921, osm_322172257, osm_326452609, osm_332379311, osm_333031201, osm_336157592, osm_338856660, osm_339288468, osm_341181709, osm_343798146, osm_347008027, osm_350221293, osm_360785722, osm_364260204, osm_370620626, osm_376752251, osm_380393273, osm_383205565, osm_400690415, osm_405406399, osm_405918080, osm_407394330, osm_408937614, osm_420904813, osm_426582662, osm_440159416, osm_444649695, osm_486902392, osm_491591561, osm_505105523, osm_506220975, osm_919150817, osm_526010213, osm_526558627, osm_527193917, osm_530969647, osm_1253021215, osm_552203057, osm_553061025, osm_558378823, osm_573359433, osm_577824299, osm_616407667, osm_621212408, osm_643422032, osm_643433397, osm_645849365, osm_654358453, osm_664875943, osm_668149626, osm_677374237, osm_677379785, osm_677662242, osm_712573611, osm_716453717, osm_736666919, osm_742728364, osm_778003595, osm_793938284, osm_798036255, osm_802374231, osm_802406970, osm_812813017, osm_819859181, osm_837348590, osm_885346002, osm_891358434, osm_891358436, osm_891358443, osm_901837840, osm_909746893, osm_917322254, osm_937344190, osm_942267289, osm_953311514, osm_953561319, osm_958448184, osm_965188882, osm_1010542274, osm_1029493142, osm_1072143420, osm_1087547404, osm_1088646764, osm_1091085058, osm_1097440710, osm_1103296278, osm_1101519980, osm_1104425413, osm_1106938567, osm_1112103055, osm_1116319065, osm_1134026184, osm_1150785576, osm_1180417281, osm_1182748124, osm_1203337756, osm_1265793625, osm_1266200143, osm_1277949851, osm_1284646544, osm_1350235808, osm_1356000240, osm_1364117061, osm_1364117062, osm_1370826774, osm_1380159630, osm_1391803863, osm_1420314046, osm_1424004628, osm_1431107125, osm_1436252368, osm_1449267265, osm_1469191578, osm_1486879926, osm_1489964313, osm_1531151526, osm_1533746303, osm_1557421609

## 6. 參考控制器試跑（非官方；本次擴充未重跑）

以下 4 條取自原本的 100 條（rg2-tracks 時的挑選），擴充後新增的 203 條（OSM 103、生成 100）未試跑。

`ruler_v2.score` 的 `--track` 只讀 data_v2/tracks（路徑寫死），無法指向 data_aux。改用 scripts/rg2/ref_trial.py：在行程內把 `ruler_v2.track._DATA_DIR` 重新綁定到 data_aux/tracks（不改任何檔案），再用 `ruler_v2.sim.Simulator` ＋ `ReferenceController` 跑標準 2 圈（lap2 為計分圈）。**非官方計分**；訓練組 2 條為基準。挑選：各來源取「長度中位數」與「max|κ| 最大」各 1 條。

| 賽道 | 來源 | 長度 m | 跑完 | lap2 s | 平均速度 m/s | 最小邊界餘裕 m |
|---|---|---|---|---|---|---|
| osm_129101857 | aux | 3259 | 是 | 79.6 | 41.0 | 3.45 |
| osm_948166845 | aux | 2792 | 是 | 141.2 | 19.8 | 4.09 |
| gen_013 | aux | 4596 | 是 | 160.0 | 28.7 | 4.19 |
| gen_020 | aux | 4487 | 是 | 162.8 | 27.6 | 3.77 |
| zandvoort | v2 | 4317 | 是 | 144.3 | 29.9 | 1.98 |
| austin | v2 | 5509 | 是 | 194.4 | 28.3 | 3.71 |

4 條皆跑完、邊界餘裕 > 3 m、時限（>= 400 s）遠未觸及。osm_129101857（Zalužani）平均 41 m/s 偏快、osm_948166845（Circuit SSV）19.8 m/s 偏慢，分別是長直線與緊湊彎道的結果（推論）；訓練組基準 28–30 m/s。原始結果：data_aux/ref_trials.json。

## 審查紀錄（擴充到 300 條）
- 第 1 輪（35bcbdd5）：必改 4 項，全部採納。5 條訓練場地換名、3 組同場地重複、2 條排除類型或無法辨識，另外拿掉原 100 條中的 3 條；保留狀態改由程式產生。建議項 5–12 也採納：加 3 km 場地鄰近規則、DENY 移到 NCC 前、報告只留布林。
- 第 2 輪（8fe4399c）：無必改。建議項處理如下：
  - 200→203 字樣已改。
  - Thunderbolt／Lightning 保留並揭露，理由同上。
  - Mugello／Cremona 的場地標籤只影響顯示，不改。
  - retain() 的鍵順序寫法無害，不改。
  - 備用池（34 條 cap 備用、4 條鄰近淘汰）的名稱沒有審過：之後若再遞補，要先重做名稱審查。
