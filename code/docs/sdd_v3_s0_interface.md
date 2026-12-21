# SDD v3 附錄 S0：介面凍結

branch `v3-impl`。依據 `docs/sdd_v3_draft.md`（commit 0ebeb72f，兩輪閉門審查通過；D3、D4、D12 已由使用者決定）。本檔是 S0 的輸出；封存雜湊見 `docs/V3_S0.sha256`。
**封存後任何改動等同改尺（T.0.6），且必須在看到任何圈速之前（D15）。**

## 1. 符號慣例（已核對）

採用規格 §3.3 的定義：`R = Rz(θ)·Ry(−μ)·Rx(−φ)`；μ > 0 爬坡；φ > 0 左緣較低（左轉彎的正 banking）；
`Ω_z = κ_g cosφ − κ_v sinφ`，`κ_n = κ_v cosφ + κ_g sinφ`，`Ω_x = (dφ/ds)cosμ − κ_g tanμ`（κ_g = κ_h cos²μ）。

核對（`scripts/v3/s0_sign_check.py`，輸出 `report/v3_s0_sign_check.txt`）：
- **文獻核對（做到了）：** 取得 Perantoni & Limebeer, "Optimal Control of a Formula One Car on a Three-Dimensional Track, Part 1" 的 Oxford ORA 作者稿 PDF（6 頁抽取文字有全文，1069 行；來源 `https://ora.ox.ac.uk/objects/uuid:3a7cfbe2-facf-479f-9208-089b1b22b2ae/files/m5feeaf402b8fd560735c9b24a344dca5`，取用 2026-10-20；**這是作者稿，不是期刊排版版**，頁碼與式號以稿為準）。論文用 `R = Rz(θ)Ry(μ_p)Rx(φ_p)`（式 19），`Ω_B = J[φ̇_p, μ̇_p, θ̇]ᵀ`（式 22、25），並稱 Ω_x＝relative torsion、Ω_y＝normal curvature、Ω_z＝geodesic curvature。論文的 μ_p、φ_p 正向與本規格**相反**（`R₃₁ = −sinμ_p`：μ_p > 0 為下坡；`R₃₂ = cosμ_p sinφ_p`：φ_p > 0 為左緣較高），故 `μ_p = −μ`、`φ_p = −φ`。
- **符號運算結果（sympy，恆等式化簡為 0）：** `Ω_z,paper = Ω_z(spec)`；`Ω_y,paper = −κ_n(spec)`；`Ω_x,paper = −Ω_x(spec)`；`κ_n² + Ω_z² = κ_v² + κ_g²`。→ 規格三式與論文逐項相符，差異僅是 μ、φ 的正向約定（Ω_y 與 Ω_x 差一個負號，是 φ、μ 反向的後果）。**規格 §3.3 與 §10 所述「未取得論文全文、待核對」的疑慮解除；規格的 r1 修正（`Ω_x` 無額外 cosμ）與論文式 25 一致：`Ω_x,paper = φ̇_p − θ̇ sinμ_p`。**
- **解析例（螺旋面，φ = 0，半徑 a，爬坡角 μ）手算對照：** 螺旋線曲率 `cos²μ/a`、撓率 `sinμ cosμ/a`（標準結果）→ `Ω_z = cos²μ/a`、`κ_n = 0`、`Ω_x = −κ_g tanμ = −sinμ cosμ/a`。以 a = 50 m、μ = 0.12 rad 做數值微分（`RᵀdR/dℓ`，中央差 h = 1e-6）：`Ω_z = 0.019713380`（手算 0.019713380）、`Ω_x = −0.002377026`（手算 −0.002377026）、`κ_n = 1.4e-14`。
- 未做的部分：論文對 banking 與 μ 的**符號慣例**用的是上述反向約定，本專案不採；P2 實作者不得直接套論文式子，須用本規格形式。期刊排版版（JDSMC 137(5)）未取得，式號若有出入以期刊為準【未核對】。

## 2. `elevation.npz` 欄位（`data_v3/tracks/<name>/elevation.npz`）

索引 `s` 與同目錄 `processed.npz` 的 `s` 完全相同（N、ds 同 v2，`meta.json` 的 `N`）。全部 float64 除註明者。

| 欄位 | 形狀 | 單位 | 意義 |
|---|---|---|---|
| `s` | (N,) | m | 平面弧長，與 `processed.npz['s']` 位元組相同（檢查項） |
| `z` | (N,) | m | 中心線高程（相對值，`z[0]=0` 平移；EGM2008 絕對值不保留） |
| `mu` | (N,) | rad | 縱坡角 `atan(dz/ds)`；爬坡為正 |
| `kappa_v` | (N,) | 1/m | 垂直曲率（§3.3）；`kv_known=False` 時全 0 |
| `phi` | (N,) | rad | banking，φ > 0 左緣較低；`bank_known=False` 時全 0 |
| `wL3`, `wR3` | (N,) | m | 左右寬度（預設 = `processed.npz` 的 `wL`,`wR` 位元組相同） |
| `mu_common` | (N,) | rad | 全 25 條共有的 GLO-30 平滑坡度（200 m 局部線性），D3 輔助報告用 |
| `mu_sigma` | (N,) | rad | 【S0 新增】`mu` 的 1σ 估計不確定度（純雜訊傳遞，不含系統誤差） |
| `valid` | (N,) bool | | 【S0 新增】False = 該處資料被遮罩（橋、離群、DEM 空洞）後內插 |
| `kv_known`, `bank_known` | 純量 bool | | 缺資料標記；False 的量填 0，**不得當作量測到平路** |
| `source_tier` | 純量 str（`'A'｜'B'｜'C'`） | | 見 §3 |
| `closure_z_m`, `closure_g1` | 純量 | m, – | 閉合前 `z(L)−z(0)` 與 `∮g1 ds`（品質指標） |

不變量（V3-G9）：存檔後 `|z[-1]−z[0]|`（含最後一步回到起點）與 `|∮g1 ds|` ≤ 1e-9；`phi` 週期；`L3 = ∮√(1+g1²)ds ≥ L`。

## 3. 資料等級 `source_tier`

- **A：** 開放 ≥1 m LiDAR，授權原文已查，可再散布，T-4 通過（μ、κ_v、banking 皆可）。
- **B：** 有 >1 m（如 5 m）高解析度資料；μ、粗略 κ_v 可取，banking 不可靠（`bank_known=False`）。
- **C：** 只有 GLO-30（`kv_known=False`、`bank_known=False`，μ 為 200 m 平滑）。
- 等級只由資料自身指標決定（解析度、授權、T-4、閉合差、遮罩比例），不得使用任何圈速（§4.3 M12）。降級優先於維持。

## 4. 平滑、遮罩、閉合（D15，T-15）

1. 取樣：把中心線（已地理定位，見 §6）沿 `s` 每 1 m 的點取 DEM 值（GLO-30 用雙線性）；LiDAR 用 1 m 格雙線性。
2. 遮罩：離群（`|z − 移動中位數(滑窗 91 m)| > 6 m`，GLO-30）→ `valid=False` 後線性內插；Suzuka 立體交叉（T.5.1 的 `s_a`,`s_b`）兩側 ±60 m 強制遮罩（唯一的人工規則，由賽道幾何〔交叉位置〕決定，不看任何成績）；DEM 空洞同樣遮罩。遮罩比例 > 25% → 降級。
3. μ：GLO-30 以 200 m 窗局部線性擬合 `z(s)` 的斜率；LiDAR 賽道 μ 取 `z` 的 100 m 窗局部二次擬合一階導數；`κ_v`：100 m 窗局部二次擬合二階導數（`/(1+g1²)^{3/2}`）。邊界用周期延拓（圈閉合）。
4. 閉合：先記錄閉合差，再以線性斜坡分配到整圈 `g1`（最小範數：每點減 `closure_g1/L`，使 `∮g1 ds = 0`），再積分得 `z`；`φ` 取周期延拓平均使首尾連續。
5. 高程平移 `z ← z − z[0]`。

## 5. `PROVENANCE.json` 格式

```
{ "track": str, "tier": "A|B|C", "tier_reason": str,
  "sources": [ { "name": str, "product": str, "url": str, "retrieved": "YYYY-MM-DD",
                 "license_name": str, "license_url": str, "license_text_quote": str|null,
                 "license_verified": "primary|secondary|none", "redistributable": bool,
                 "attribution": str, "resolution_m": float, "vertical_accuracy": str|null,
                 "data_year": int|null, "files": [ {"name","bytes","sha256","tile_id"} ] } ],
  "track_modified_year": int|null, "vintage_mismatch": bool|null,
  "georef": { "method": str, "crs_note": str, "params": {...}, "residual_rms_m": float, "residual_p95_m": float },
  "processing": { "script": str, "script_sha256": str, "thresholds_sha256": str, "params": {window_m,...} },
  "quality": { "closure_z_m","closure_g1","masked_fraction","L3_over_L","agree_glo30_climb_diff_m", "T4": {...} },
  "raw_in_git": bool, "raw_fetch": "取得方式（網址、查詢參數）" }
```
測試組四條：`PROVENANCE.json`、`elevation.npz`、原始檔與 log 不進 git，只進 `data_v3/PROTECTED.sha256`（見 §8）。

## 6. 地理定位（規格未涵蓋，S0 新增項，需使用者知悉）

TUMFTM 的 `x_m,y_m` 是無地理座標的局部座標（`raw.csv` 無經緯度；v2 的 SOURCE.md 亦無）。要取 DEM 必須先把中心線定位到地球上。方法（對 25 條同一規則，不為任一賽道調整）：以公開地圖上該賽道的賽道幾何（OpenStreetMap `highway=raceway`/`leisure=track` 線）為目標，求剛體變換（旋轉＋平移，可選一個全域縮放 ≈ 1）使 TUMFTM 中心線到 OSM 線的均方距離最小（粗搜旋轉 0–360°、ICP 精修），在局部切平面（UTM）內進行。只保存變換參數與殘差，不保存 OSM 幾何（ODbL 衍生資料問題因此不產生；此判斷為**推論**，未取得法律意見）。殘差 RMS > 10 m（暫定，寫死）→ 該賽道定位失敗，標 C 並記錄原因，不嘗試手調。測試組同規則，且只處理幾何。

## 7. `params_v3` 新鍵清單（`params_v3/gt3.yaml` 先複製 v2 的值）

| 鍵 | 預設 | 說明 |
|---|---|---|
| `flat` | `false` | 真則 `z≡0, φ≡0, dyn_body=off, width_source=tumftm`，必須與 v2 位元組相同（V3-D2） |
| `force_3d` | `false` | 測試旗標：走完整 3D 程式路徑（V3-D1） |
| `gravity`, `normal_curv`, `bank` | `true` | 新項開關（V3-D3；全關 = v2） |
| `dyn_body` | `true` | D4：主版預設開並凍結 |
| `gravity_roll` | `true` | §3.5 的 `h_φ N_s φ_b` 項（V3-D5a 關） |
| `roll_gradient_deg_per_g` | 1.2（範圍 0.8–1.8） | ESTIMATE，[RCVD] 量級，非 GT3 來源 |
| `roll_damping_ratio` | 0.7（0.5–1.0） | ESTIMATE |
| `roll_gyration_radius_m` | `sqrt(500/m)` 即由 `I_xs = 500` 反推（0.40–0.65 m） | ESTIMATE；`I_xs = m·r_gx²` |
| `aero_pitch_sens` | 0 | 介面預留，關閉 |
| `width_source` | `tumftm` | 另有 `override`（P0d 結果）；D2 規則不變 |
| 導出（非輸入） | `k_phi = m h_φ / G + m g h_φ`，`G = 梯度[°/g]·(π/180)/9.81`（rad per m/s²），`c_phi = 2ζ√(k_φ I_xs)` | 由上列導出，不獨立設定 |

每鍵一列寫入 `params_v3/SOURCES.md`（P1 建立；欄位：值、範圍、來源類別、估法、`ESTIMATE`）。

**T-11 的 S0 查核（規格要求）：** v2 的圈速合理範圍定義為 `1.00 ≤ lap2/(L/v̄_i) ≤ 1.50`（`THR-LAP-LO/HI`，SDD_v2 T.5.3），分母是 v1 式參考速度剖面均速 `v̄_i`（釘在 `pinned_tracks.py`），**不是 QSS 圈速比值**。因此「沿用 v2 的 QSS 比值」的條件不成立，T-11 取預設 `[0.85, 1.6] × T_QSS,v3`（`docs/v3_thresholds.json`）。兩者基準不同，不可直接比較【注意：v2 範圍較窄，v3 預設較寬，P6 實作時須確認這是意圖；若不是，需使用者裁決】。

## 8. 測試組資料的處理規則（本次執行）

- 4 條（suzuka、monza、spa、budapest）的 `data_v3/tracks/<name>/` 以 `data_v3/.gitignore` 排除於 git；git 只收 `data_v3/PROTECTED.sha256`（相對路徑＋sha256）。處理腳本的 log 對這四條只寫入被忽略的 `data_v3/_protected_logs/`，終端與報告只列等級。不上傳任何雲端。
- 下載：每個來源放進新的空資料夾，用 `python -I` 讀。授權不允許再散布者，原始檔不進 git，只記取得方式與 sha256。
