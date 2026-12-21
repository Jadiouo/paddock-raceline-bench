# G-CAL 容差校準報告（SDD_v2 r7 §T.0.9）

> **r9 之後的註記（P1 final r9）：** r9 之後候選雜湊為 `0ac1775e3f743e59eab8c37d135eecbbdeda4afc6811fafeae34497954ed7655`；物理檔未變，G-CAL 物理量測仍有效。查證：`git diff --stat 7282bdc HEAD -- ruler_v2/vehicle.py ruler_v2/sim.py ruler_v2/track.py ruler_v2/params.py ruler_v2/inputs.py`（量測開始時的 commit），以及對 `5f17e75`（本報告記錄的 HEAD）到 HEAD（`fcca704`）的同一組檔案，diff 皆為空；五個檔案都沒有變動。另外，`c23f132` 的 `cpu_budget` 修正（`ruler_v2/loop.py`：只有最後一個樣本超出預算時也設 `cpu_exceeded`，run 事後判為無效）只影響超出 CPU 預算的 run；V2-R12(e) 的量測（總 CPU 0.734 小時，未超出預算）不受影響。牆鐘類項目（V2-S5、R12(e) 牆鐘）仍待安靜主機的官方模式重測，這點不變。

**狀態：只量測、只報告。** 沒有修改 `tolerances.py`、SDD、測試、實作、`params_v2/`、`data_v2/`、v1 目錄或 `<V1_ARCHIVE>`；「建議值」欄是 §T.0.9 公式的結果，**全部未套用**（套用需作者核可＝§T.0.6 授權，並依 §T.0.9(5) 另產生補丁）。檔名依任務指定為 `reports/ruler-v2/gcal_v2.md`（條文寫 `calibration_v2.md`，補丁檔 `calibration_v2.patch` 未產生）。

## 0. 環境與版本

| 項目 | 內容 |
|---|---|
| 日期 | 2026-10-07（量測 05:55–07:00 +08:00） |
| git HEAD | `5f17e753bd05838c857489b4a357b5bc5906bc8c`（量測開始時為 `7282bdc`，期間另一個執行者提交了 `5f17e75`：只改 `ruler_v2/tests/mutants/patches/*.patch`，`ruler_v2/` 實作、`harness_v2/`、`params_v2/`、`data_v2/` 無差異；`git diff --stat 7282bdc 5f17e75 -- ruler_v2 harness_v2 params_v2 data_v2` 只列出 mutants 補丁） |
| 候選雜湊（§T.0.10：`python -I -B ruler_v2/entry.py integrity --candidate`） | 開始時 `45b4665daf50bc8b69d9c33a4c9c6e060983dc412fdfd30e86b483848d0fe172`；結束時 `39616b34e715d67e1f8e4ae5c8223ef887110371faf68ca664838d67f70301d9`。評分輸出的 `unfrozen:39616b34e715` 對應後者的前 12 碼。雜湊在期間改變只因變異測試執行者的補丁檔改動（上列），被測實作位元組不變 |
| `scripts/check_ruler_v2.sh` | `RULER UNFROZEN (no RULER_V2.sha256)`，退出碼 2（凍結前預期狀態） |
| 機器 | AMD Ryzen 7 7800X3D（16 執行緒）、30 GiB；Linux 7.0.0-34；`.venv/bin/python` |
| 機器負載 | **共用開發主機，負載偏高**：量測期間 load average 5.3–15.8（另一個執行者跑變異測試，另有 `<other-project>` 的多程序）。物理類誤差（E）是確定性數值，不受負載影響；牆鐘類（V2-S5、V2-R12(e) 牆鐘）受影響，已逐項標註 |
| worker 數 | 自己最多 4 個：pytest 單程序（`NUMBA_NUM_THREADS = 1`、`4` 各一次）、F4 掃描 2 個程序、V2-R12(e) 4 個 worker（`--workers 4`，與其他執行者的評分共用全域鎖 `/tmp/paddock-score.lock` 而串行，沒有另外錯開時段）、其餘 1 個 |
| 官方評分？ | **否。** 開發主機的 `limits.SNAPSHOT_IGNORE` 非空，CLI 評分（R12(e)、R6 練習圈、M6）皆為非官方評分（`official: false`）。§T.0.9 附註要求 G-CAL 的評分用官方模式（清單為空）；正式凍結前須在安靜主機上重跑牆鐘類項目（V2-S5、R12(e) 牆鐘），CPU 時間與物理誤差不受影響 |

## 1. 摘要

* 結果判定共 37 列（含 3 列 TOL-T2A 讀法對照與 1 列 V2-T3e 條款）。**條文公式規定「收緊」的有 18 列**（B 類幾乎全部：實測誤差遠小於暫定值，新值落在 FLOOR）；其餘維持暫定值或不校準。
* **【紅】需走 §T.0.6（不得放寬）：**
  1. **V2-T3e / `TOL-T3C`：** `E_T3e = 2.55e-03`（R=200 m, ρ_f=0.55）；`ceil125(4·E_T3e) = 2e-2 > 5e-3`。餘裕只有 1.96 倍，與條文預期相符；實作已查，沒有錯（見 §3.2）。寫入 `report/p1_objections_batch5.md`。
  2. **（待作者裁決的歧義）`TOL-T2A`：** 若「3 個以上工作點」要照字面取多點，`ceil125(4E)` = 5e-3 > 2e-3；若只取條文 V2-T2a 的唯一工作點則通過。見 §4 第 1 項與 batch5。
* **【黃】需要作者知道（未違反條文，但餘裕很薄）：** F4 誤報掃描（種子 1–8）零誤報，但最高 NCC = 0.739，距 `THR-SIG` 0.75 只有 0.011（比 r7 條文記的 0.734 更高；最高者出在 (s, κ) 整段剖面路徑，不是幅度比窗保護的滑窗路徑）；`TOL-P6` 的 `10E` 只比 2e-4 低 0.5%；`TOL-T3C` 的 `4E` 比 5e-3 低 3.7%。
* 通過且有餘裕：`THR-T3D-UNST`（最大 +1.10%，≤ 2e-2）、`V2-R12(e)`（完整耐打評分總 CPU 0.734 小時 < 3 小時，即 `THR-OFF-CPU-H/4`）、`THR-SIG`（區間內）、`TOL-R-COV`／`TOL-R-CORR`、`TOL-R-EPS`（維持 0.05）。

## 2. 主表（每個 B、C 類常數一列）

規則回顧（§T.0.9(3)）：新值 = min(暫定值, max(ceil125(k·E), FLOOR))；E 取所有測點最大值，再取 `NUMBA_NUM_THREADS ∈ {1, 4}` 兩次較大者（本次 1 與 4 的所有輸出逐行相同，`diff` 無差異，見 `raw/clean_nt1.txt` 與 `raw/clean_nt4.txt`）。E 未列單位者為相對差。證據路徑相對於 `results_v2/gcal/`。

| 常數 | 類 | 暫定值 | E 的量法 | 實測 E | 建議值 | 判定 | 證據檔 |
|---|---|---|---|---|---|---|---|
| TOL-T1 | B | 1e-6 | V2-T1 `\|v*_sim − v*\|/v*`（k=10, FLOOR 1e-9） | 6.58e-13 | 1e-09 | 通過；條文規定收緊至 1e-09（提案，未套用） | raw/phys_m_nt1.txt、raw/phys_m_nt4.txt |
| TOL-T2A | C | 2e-3 | V2-T2a 的 `\|r_sim − r_an\|/r_an`（k=4, FLOOR 5e-4）。**讀法 A**（條文 V2-T2a 唯一工作點 v=20, δ=0.01） | 4.10e-04 | ceil125(4E)=0.002 → 0.002 | **待裁決（歧義，見 §4 第 1 項）：** 讀法 A 通過、維持 2e-3；讀法 B（≥ 3 個工作點）E 較大，ceil125(4E)=5e-3 > 2e-3 → 【紅】需走 §T.0.6 | raw/phys_m_nt1.txt、raw/phys_m_nt4.txt、extra_measure_nt1/4.json |
| TOL-T2A（讀法 B：3 點） | C | 2e-3 | 同上，點取 (20,0.01)、(20,0.02)、(25,0.02)（T2a 本點加 T2b/P7 的兩個工作點） | 5.97e-04 | ceil125(4E)=0.005 | 【紅】（僅在讀法 B 下）建議值 > 暫定值 | extra_measure_nt1/4.json |
| TOL-T2A（讀法 B'：3×3 格） | C | 2e-3 | v∈{15,20,25}×δ∈{0.005,0.01,0.02} | 1.07e-03 | ceil125(4E)=0.005 | 【紅】（僅在讀法 B' 下）；最大在 v=25、δ=0.005，成因見 §4 第 1 項 | extra_measure_nt1/4.json |
| TOL-T2B | B | 1e-6 | V2-T2b(a) 6 點與 V2-P7(g) 的最大 `\|r_sim−r_or\|/r_or`（k=10, FLOOR 1e-7） | 5.53e-08 | ceil125(10E)=1e-06 → 1e-06 | 通過；維持暫定值（條文公式的結果 = 暫定值）；10E=5.53e-07（餘裕 1.8 倍） | extra_measure_nt1/4.json |
| TOL-T3 | B | 1e-5 | V2-T3(a) 9 組與 T3b 3 組 `\|a_meas − a_or\|/a_or`（k=10, FLOOR 1e-7） | 0（位元相同） | E=0 → FLOOR 1e-07 | 通過；條文規定收緊至 1e-07（提案，未套用）。註：實作與 oracle 的 9 組 `a_max` 位元相同，E=0 只代表兩份程式對同一契約的浮點順序相同，不是獨立證據 | raw/phys_m_nt1.txt、raw/phys_m_nt4.txt |
| TOL-T3C | C | 5e-3 | V2-T3c 5 組輪胎極限型 `\|a*−a_or\|/a_or` 最大值（k=4, FLOOR 1e-3） | 1.20e-03 | ceil125(4E)=0.005 → 0.005 | 通過；維持暫定值（條文公式的結果 = 暫定值）；4E=0.00482，只比 ceil125 邊界 5e-3 低 3.7% | t3e_cross.json、raw/phys_m_nt1.txt |
| TOL-T3C ← V2-T3e（§T.0.9 TOL-T3C 列的 r7 條款） | C | 5e-3 | V2-T3e 9 組 `\|a_fold_impl − a*\|/a*` 最大值 `E_T3e`；規則：ceil125(4·E_T3e) 不得 > 5e-3 | 2.55e-03 | ceil125(4E)=0.02（> 5e-3） | **【紅】建議值 > 暫定值，不得放寬，需走 §T.0.6**（餘裕 5e-3/E = 1.96 倍，條文預期的 2 倍；實作已查，見 §3.2） | t3e_cross.json、raw/phys_m_nt1.txt（V2-T3e 行） |
| THR-T3S-LO | C | 0.80 | V2-T3d 9 組 `a_hold/a_oracle` 的最小值 m；新值 = max(0.80, floor0.05(m−0.05)) | m = 0.95455 | 0.90 | 通過；條文規定收緊至 0.90（提案，未套用）（下界升高＝更緊） | raw/phys_m_nt1.txt、raw/phys_m_nt4.txt |
| THR-T3S-HI | C | 1e-3 | **不校準**（物理不可能性上界）；驗證：5 組輪胎極限型 `a_hold/a_oracle − 1` 全為負 | 5 組皆為負：最接近 0 者 −2.7e-3（R=100, ρ=0.55）；其餘 −7.2e-3、−5.0e-3、−4.3e-3、−4.5e-2 | — | 不校準；V2-T3d 通過 | raw/phys_m_nt1.txt、raw/phys_m_nt4.txt |
| THR-T3D-UNST | C | 2e-2 | **不校準**（r7 例外）；驗證：4 組 `a_hold/a* − 1 ≤ 2e-2` | 最大 +1.10%（R=60, ρ=0.35）；其餘 −1.20%、−2.60%、−1.27% | — | 通過（2e-2 為實測的 1.8 倍，r7 已記錄的單一例外） | raw/phys_m_nt1.txt、raw/phys_m_nt4.txt |
| TOL-D-XY | B | 1e-8 | V2-D1/D2 全部序列 `\|ΔX\|,\|ΔY\|,Δs_unw,Δn,Δmin_margin` 最大（k=10, FLOOR 1e-10） | 3.64e-12 | ceil125(10E)=5e-11 → 1e-10 | 通過；條文規定收緊至 1e-10（提案，未套用） | raw/phys_m_nt1.txt、raw/phys_m_nt4.txt |
| TOL-D-PSI | B | 1e-9 | V2-D1 `\|Δψ\|` 最大（k=10, FLOOR 1e-11） | 9.99e-16 | ceil125(10E)=1e-14 → 1e-11 | 通過；條文規定收緊至 1e-11（提案，未套用） | raw/phys_m_nt1.txt、raw/phys_m_nt4.txt |
| TOL-D-V | B | 1e-9 | V2-D1 `\|Δvx\|,\|Δvy\|` 最大（k=10, FLOOR 1e-11） | 1.42e-14 | ceil125(10E)=2e-13 → 1e-11 | 通過；條文規定收緊至 1e-11（提案，未套用） | raw/phys_m_nt1.txt、raw/phys_m_nt4.txt |
| TOL-D-R | B | 1e-10 | V2-D1 `\|Δr\|` 最大（k=10, FLOOR 1e-12） | 2.22e-16 | ceil125(10E)=5e-15 → 1e-12 | 通過；條文規定收緊至 1e-12（提案，未套用） | raw/phys_m_nt1.txt、raw/phys_m_nt4.txt |
| TOL-D-AX | B | 1e-9 | V2-D1 `\|Δa_x\|` 最大（k=10, FLOOR 1e-11） | 7.11e-15 | ceil125(10E)=1e-13 → 1e-11 | 通過；條文規定收緊至 1e-11（提案，未套用） | raw/phys_m_nt1.txt、raw/phys_m_nt4.txt |
| TOL-D-T | B | 1e-8 | V2-D2 `\|Δlap2\|,\|Δt_cross\|` 最大（k=10, FLOOR 1e-10） | 0 | ceil125(10E)=0 → 1e-10 | 通過；條文規定收緊至 1e-10（提案，未套用） | raw/phys_m_nt1.txt、raw/phys_m_nt4.txt |
| TOL-P2 | B | 2e-4 | V2-P2(f) 最大 `\|a_y − vx·r\|`（m/s²）（k=10, FLOOR 1e-05） | 4.65e-07 | ceil125(10E)=5e-06 → 1e-05 | 通過；條文規定收緊至 1e-05（提案，未套用） | raw/phys_m_nt1.txt、raw/phys_m_nt4.txt、extra_measure_nt1/4.json |
| TOL-P4 | B | 1e-8 | V2-P4 10 個換檔組合最大速度差（m/s）（k=10, FLOOR 1e-10） | 4.26e-14 | ceil125(10E)=5e-13 → 1e-10 | 通過；條文規定收緊至 1e-10（提案，未套用） | raw/phys_m_nt1.txt、raw/phys_m_nt4.txt |
| TOL-P5 | B | 1e-6 | V2-P5 `t_100`、`t_200` 最大相對差（k=10, FLOOR 1e-08） | 5.80e-09 | ceil125(10E)=1e-07 → 1e-07 | 通過；條文規定收緊至 1e-07（提案，未套用） | raw/phys_m_nt1.txt、raw/phys_m_nt4.txt |
| TOL-P6 | B | 2e-4 | V2-P6(a)(b) 全部 frac 的最大相對差（k=10, FLOOR 2e-5） | 1.99e-05 | ceil125(10E)=0.0002 → 0.0002 | 通過；維持暫定值（條文公式的結果 = 暫定值）；10E=0.000199，距 2e-4 僅 0.5%（餘裕 1.005 倍） | raw/phys_m_nt1.txt、raw/phys_m_nt4.txt |
| TOL-M-S | C | 0.05 | V2-M5 25 條走查（3 個 n 偏移）與 V2-T4a 的最大 `\|Δs\|`（m；k=4, FLOOR 2e-3） | 1.10e-02 | ceil125(4E)=0.05 → 0.05 | 通過；維持暫定值（條文公式的結果 = 暫定值）；4E=0.044（最大：spa，n=−1；sochi 1.08e-2） | raw/phys_m_nt1.txt、raw/phys_m_nt4.txt |
| TOL-M-L | C | 0.05 | **不校準**（§T.0.9 表） | — | — | 不校準；對應測試（V2-M2／M4／M6）在 HEAD 通過 | raw/phys_m_nt1.txt、raw/phys_m_nt4.txt |
| TOL-M-W | C | 0.005 | **不校準**（§T.0.9 表） | — | — | 不校準；對應測試（V2-M2／M4／M6）在 HEAD 通過 | raw/phys_m_nt1.txt、raw/phys_m_nt4.txt |
| TOL-M-X | C | 1.0 | **不校準**（§T.0.9 表） | — | — | 不校準；對應測試（V2-M2／M4／M6）在 HEAD 通過 | raw/phys_m_nt1.txt、raw/phys_m_nt4.txt |
| TOL-M-HDG | C | 5e-3 | **不校準**（§T.0.9 表） | — | — | 不校準；對應測試（V2-M2／M4／M6）在 HEAD 通過 | raw/phys_m_nt1.txt、raw/phys_m_nt4.txt |
| THR-MARGIN | C | 0.5 | **不校準**（§T.0.9 表） | — | — | 不校準；對應測試（V2-M2／M4／M6）在 HEAD 通過 | raw/phys_m_nt1.txt、raw/phys_m_nt4.txt |
| THR-LAP-LO | C | 0.9 | v2 參考控制器 25 條賽道 `lap2/(L/v̄)` 最小值 a；LO = max(0.9, floor0.05(0.95a)) | a = 1.0982（ims） | 1.00 | 通過；條文規定收緊至 1.00（提案，未套用） | m6_ratios.json |
| THR-LAP-HI | C | 1.7 | 同上最大值 b；HI = min(1.7, ceil0.05(1.05b)) | b = 1.4207（mexicocity） | 1.50 | 通過；條文規定收緊至 1.50（提案，未套用） | m6_ratios.json |
| TOL-S-RATIO | C | 7.0 | V2-S5 三個比值（D0 單圈、每步、閉迴路）× 5 次取最大 M（k=1.5, FLOOR 3） | M = 1.814 | 1.5M 進位 = 3 → 3 | 通過；條文規定收緊至 3（提案，未套用） | s5/s5_reps.json |
| TOL-S-ABS | C | 1.5 | V2-S5 `t_v2`（D0 與預設）× 5 次最大 M；ceil0.1(1.5M)（k=1.5, FLOOR 0.3） | M = 0.2312 | 1.5M 進位 = 0.4 → 0.4 | 通過；條文規定收緊至 0.4（提案，未套用） | s5/s5_reps.json |
| TOL-S-CL | C | 30.0 | V2-S5 閉迴路 `W_v2` × 5 次最大 M；ceil5(1.5M)（k=1.5, FLOOR 10） | M = 2.104 | 1.5M 進位 = 5 → 10 | 通過；條文規定收緊至 10（提案，未套用） | s5/s5_reps.json |
| TOL-S-COLD | C | 120.0 | V2-S5 冷啟動 × 5 次最大 M；ceil10(1.5M)（k=1.5, FLOOR 30） | M = 1.609 | 1.5M 進位 = 10 → 30 | 通過；條文規定收緊至 30（提案，未套用） | s5/s5_reps.json |
| TOL-R-EPS | C | 0.05 | 參考控制器 4 條測試賽道各 6 圈（`--practice 4`）：E = 5×max_{k≥3}\|lap_k − lap_{k−1}\|；新值 = ceil125(E)；E>0.05 則停 | 0.02444 s（Suzuka） | ceil125(E)=0.05 → 0.05 | 通過；維持暫定值（條文公式的結果 = 暫定值）；E 只有 0.05 的 49%（餘裕 2.05 倍） | reps/summary.json、reps/*.stdout |
| TOL-R-COV | C | 0.8 | **不校準**；驗證種子 0…399 的覆蓋率（7 情境、各因子） | 最小覆蓋 0.9936 | — | 通過（≥ 0.8） | r_cov_corr.json |
| TOL-R-CORR | C | 0.15 | **不校準**；驗證 O3 前後軸 μ 相關係數（400 樣本） | abs(ρ) = 0.0488 | — | 通過（< 0.15） | r_cov_corr.json |
| THR-SIG | C | 0.75 | Dmax（25 條賽道兩兩最大 NCC）與 Fmin（4 條測試賽道 × 8 種變形＋combo，含雜訊在重取樣前／後）；須落在 (Dmax+0.1, Fmin−0.1) | Dmax=0.5033（norisring/silverstone）；Fmin=0.985（monza/noise_after） | 區間 (0.6033, 0.885) | 通過：0.75 落在區間內，維持不動 | thrsig_interval.json |

註：`TOL-T3`、`TOL-D-*`、`TOL-P2`、`TOL-P4`、`TOL-T1` 的建議值落在 FLOOR（實測誤差在 1e-12–1e-16 量級，`10E` 遠低於 FLOOR），所以建議值是 FLOOR，不是 `10E`。`THR-T3S-LO`、`THR-LAP-LO/HI` 的「只能收緊」方向分別為升高下界／降低上界。不在主表的 A 類（`TOL-ALG`、`TOL-R-WILSON`）與設計常數不校準（§T.0.9）。

## 3. 必須複驗的項目

### 3.1 F4 幅度比窗與 `THR-SIG`（§T.7.1、§T.0.9 `THR-SIG` 列、§T.15 第 7 項）

**誤報掃描（P0 凍結資料）：** 21 條非測試賽道 × 7 種變形（plain、n005、n02、sc09、ds10、half、f90）× 7 種表示（xy2、split、kappa、theta、delta、kap_s、inter）× 種子 1–8 = **8232 個產物**（腳本以 `f4_cells.SEEDS = 1…8` 呼叫 `f4_cells.fp_work`，其餘與 `test_V2_R2_F4_fp_control` 相同；`harness_v2/sigscan.scan_arrays`，門檻設 9.0 以取得最佳 NCC）。

* **命中（NCC ≥ 0.75）：0 次。**
* **最高 NCC = 0.73898**（sakhir、變形 ds10、種子 3、表示 kap_s；比對路徑 `kappa_s`＝(s, κ) 剖面整段比對）；**距 `THR-SIG` = 0.75 為 0.01102**（1.5%）。r7 條文引用的是 0.734（種子 1、2）；種子 3、4、7 更高（逐種子最大值：1:0.7341, 2:0.7176, 3:0.7390, 4:0.7387, 5:0.6965, 6:0.7000, 7:0.7369, 8:0.7230）。
* 以比對路徑分：幅度比窗保護的**滑窗路徑**（標籤含 `window`）最高 0.7217（sakhir、f90、種子 3、xy2）；(s, κ) 剖面整段路徑（`kappa_s`）0.7390（sakhir、ds10、種子 3）；其餘路徑 ≤ 0.58。也就是說最薄的餘裕**不在** `THR-SIG-AMP-*` 這對常數所保護的路徑上；`THR-SIG-AMP-LO/HI`（0.95/1.05）本身的誤報餘裕是 0.75 − 0.7217 = 0.028。
* 判定：零誤報，條文沒有給「餘裕不足」的數值判準，所以不判紅；但**餘裕 0.011 很薄，且隨種子增加而逼近**（種子 1–2 為 0.734，種子 1–8 為 0.739），請作者決定是否需要走 §T.0.6（見 batch5 第 18.2 節）。**不得放寬 `THR-SIG`。**
* 證據：`f4_fp_summary.json`（含每個 變形/表示 的最高值）、`f4_fp_seeds1-8.json`（全部 8232 筆）、`raw/f4_fp.txt`。

**41 個表示格（4 條測試賽道）：** 以 `pytest test_r_canary.py -k F4` 的 `audit.scan_artifacts` 重跑：40 格 4/4 全被標記，`kappa_only` 3/4（Monza 漏掉，best NCC 0.601），與條文已知缺口相同（`raw/f4_pytest.txt`；`f4_cells_best_ncc.json` 是另一種逐檔量法〔`x_y_files_rot` 因 x、y 分檔不在單檔量測內而顯示 < 0.75〕，不作判定）。

**`THR-SIG` 區間：** 25 條賽道兩兩最大 NCC `Dmax` = 0.50327（norisring vs silverstone）；4 條測試賽道的變形副本（8 種變形＋combo，σ=0.05 m 雜訊兩種順序）最小 NCC `Fmin` = 0.98498（monza、noise_after）；區間 (0.6033, 0.885)，0.75 在內。與 r5 預演的 0.503／0.985 一致。

### 3.2 V2-T3e（`ceil125(4·E_T3e)` 對 `TOL-T3C`）

| R (m) | ρ_f | `a_fold_impl` | `a*` | 相對差 (a_fold_impl − a*)/a* 的絕對值 |
|---|---|---|---|---|
| 60 | 0.35 | 13.760205 | 13.772006 | 8.5693e-04 |
| 60 | 0.55 | 14.225094 | 14.233320 | 5.7796e-04 |
| 60 | 0.75 | 13.417263 | 13.420285 | 2.2515e-04 |
| 100 | 0.35 | 14.308531 | 14.327404 | 1.3172e-03 |
| 100 | 0.55 | 15.018679 | 15.036762 | 1.2027e-03 |
| 100 | 0.75 | 14.121708 | 14.127945 | 4.4145e-04 |
| 200 | 0.35 | 15.647784 | 15.683795 | 2.2961e-03 |
| 200 | 0.55 | 16.746043 | 16.788791 | 2.5462e-03 |
| 200 | 0.75 | 15.993662 | 16.010162 | 1.0306e-03 |

* `E_T3e` = **2.55e-03**；`4E` = 1.02e-02；`ceil125(4E)` = **2e-2 > 5e-3** → 依 §T.0.9 **不得放寬，先查實作**。
* **查實作：** 以 oracle 的 `v_max`（`oracle.steady_solve` 忽略 `unstable` 一項，其餘不動）重算 9 組摺點極限，與實作的 `a_fold_impl` 逐組比較：**差異全為 0（位元相同）**（`t3e_cross.json` 的 `impl_vs_oracle_rel`）。所以 5e-3 以外的偏差全部來自閉式 `a*` 與契約的精確摺點之間的近似誤差（r5 閉式補項後的殘差），不是實作對 oracle 的偏離。同一個 9 組在 NT=1 與 NT=4 的輸出逐字相同。
* 這個結論有一個限制，也寫在 batch5：實作與 oracle 位元相同，所以兩者同時誤讀契約時此比對看不出；V2-T3e 的設計目的（紅方變異 MU70 的 −3.9% 至 −4.4%）在此仍成立：若容差改為 2e-2，MU70 仍有 1.95–2.2 倍餘裕被抓，但不再是條文寫的 5e-3。這是作者要決定的事，我沒有動。
* 判定：**【紅】需走 §T.0.6。** 5 組輪胎極限型（`TOL-T3C` 的 E 取法）本身通過（E = 1.20e-03，`4E` = 4.82e-03 → ceil125 = 5e-3，維持）。

### 3.3 `THR-T3D-UNST`

4 組穩定性喪失型 `a_hold/a* − 1`：R=60/ρ=0.35：**+1.10%**（最大）；R=100/ρ=0.35：−1.20%；R=200/ρ=0.35：−2.60%；R=200/ρ=0.55：−1.27%。全部 ≤ 2e-2：**通過**（2e-2 是最大實測的 1.8 倍，低於 C 類 4× 通則，r7 已記錄為單一例外，值不動）。證據：`raw/phys_m_nt1.txt`（`V2-T3d (stability-loss cell)` 行；NT=4 相同）。

### 3.4 V2-R12(e)：參考控制器一次完整耐打評分的總 CPU

`score --method reference --track <t> --offmodel --disturb 0 --workers 4`，4 條測試賽道各 7 情境 × 40 = 280 run（非官方評分；真實家目錄快照啟用）。CPU 為 JSON 記錄的 `offmodel_cpu_h`（控制器行程樹＋尺端，逐 run 的 `cpu_time_s + scorer_cpu_s` 合計）。

| 賽道 | run 數 | 有效 | 控制器 CPU (h) | 尺端 CPU (h) | `offmodel_cpu_h` | 牆鐘 (s) | JSON |
|---|---|---|---|---|---|---|---|
| suzuka | 280 | 274 | 0.0745 | 0.1182 | 0.1926 | 208 | `results_v2/gcal/r12e/runs/runs/reference/suzuka/d5bdf139b4af0c95.json` |
| monza | 280 | 280 | 0.0664 | 0.0979 | 0.1643 | 241 | `results_v2/gcal/r12e/runs/runs/reference/monza/c2209609d0ee3b16.json` |
| budapest | 280 | 278 | 0.0669 | 0.1018 | 0.1687 | 243 | `results_v2/gcal/r12e/runs/runs/reference/budapest/5f703a265efc3223.json` |
| spa | 280 | 273 | 0.0790 | 0.1291 | 0.2081 | 253 | `results_v2/gcal/r12e/runs/runs/reference/spa/8e6d81cd924dbf7c.json` |
| **合計** | 1120 | 1105 | 0.2867 | 0.4470 | **0.7337** | 945（序列，含等全域鎖） | |

* **0.734 CPU 小時 < `THR-OFF-CPU-H/4` = 3 小時：通過**（餘裕 4.1 倍；對 12 小時預算 16.4 倍）。條文估算 1.6 CPU 小時（1120 run × 約 5 s），實測約其 0.46 倍。
* 牆鐘：4 條賽道依序執行，合計 945 s（約 15.8 分鐘，4 worker）；單條 208–253 s，**含等待全域評分鎖與每次評分的真實家目錄快照**（約 20 s），負載 12–16。起訖與負載見 `r12e/summary.txt`。時間 `time` 的 user/sys 欄位是 parent 與等待過的子行程累計，與 JSON 的 CPU 不同口徑，以 JSON 為準。
* 附帶觀察（不是 G-CAL 項目）：參考控制器的耐打有效 run 數為 274／280（Suzuka）、280／280（Monza）、278／280（Budapest）、273／280（Spa），`R_valid` ≈ 0.98。

### 3.5 其他條文寫明「G-CAL 實測」的項目（以 `grep -n "G-CAL" docs/SDD_v2.md` 找全）

| 條文位置 | 項目 | 結果 |
|---|---|---|
| §T.0.9 `TOL-R-COV`／`TOL-R-CORR` 列 | 種子 0…399 上成立 | 最小覆蓋 0.9936 ≥ 0.8；O3 abs(ρ) = 0.0488 < 0.15：通過 |
| §T.0.9 `TOL-R-EPS` 列、§V2-R6 | 參考控制器 4 條測試賽道 6 圈 | E = 0.02444 s ≤ 0.05：通過，維持 0.05（Suzuka 圈時差 4.03、4.43、4.84、4.89 ms 與 r6 條文所記完全一致；Monza 3.50、0.46、1.45、3.45 ms） |
| §T.0.9 `THR-LAP-*` 列、§V2-M6 | 25 條賽道 `lap2/(L/v̄)` | 範圍 [1.0982, 1.4207] ⊂ [0.9, 1.7]，不需改控制器；建議 [1.00, 1.50] |
| §T.0.9 `TOL-S-*` 列、§2017 | V2-S5 計時 | 見主表與 §3.6 |
| §5.4B | 參數一致性 | 見附錄 A |
| §T.0.9 `TOL-M-L`／`TOL-M-W` 備註 | 「若 25 條實測與 §T.5.1 表不符，更正的是表」 | V2-M2 25 格全過（`raw/phys_m_nt1.txt`，`330 passed`），無不符 |
| §V2-S4(12)、§T.0.9 附註 | G-CAL 的評分須為官方評分（`SNAPSHOT_IGNORE` 為空） | **未滿足**（開發主機清單非空，`--official` 會被拒）；見 §0 |

### 3.6 V2-S5 計時（`TOL-S-*`）

5 次重複（`results_v2/gcal/scripts/run_s5b.py`）：`bench_s5.py inproc`、`cold` 原樣；`closed` 以 `s5_closed_nolock.py` 取代，**計時區間在取得全域評分鎖之後才開始**（原 `bench_s5.py closed` 把等鎖時間算進 `W_v2`：本機另一個執行者持鎖時，測試內的 `W_v2` = 118 s，測試失敗；那是主機共用的假象，不是實作變慢）。所有子程序 `NUMBA_NUM_THREADS=1`，並如 `conftest.py` 設 `PADDOCK_SNAPSHOT_HOME` 為空的假家目錄（真實家目錄 1.7M 檔案的快照每次評分約加 20 s，那是 V2-S4 的成本，不屬於 S5 的計算時間；補充量測 `s5_realhome_supplement.json`：真家目錄下 `W_v2` 約 20.9 s、比值 13.2，仍低於 `TOL-S-CL` 30 s 但高於 `TOL-S-RATIO` 7）。

| 量 | 5 次最大 M | 暫定值 | 1.5M 進位 | 建議值 |
|---|---|---|---|---|
| 比值（max of D0 單圈 1.73、每步 1.81、閉迴路 1.48） | 1.814 | 7.0 | 3 | 3 |
| `t_v2`（s） | 0.2312 | 1.5 | 0.4 | 0.4 |
| `W_v2`（s，不含等鎖） | 2.104 | 30.0 | 5 | 10 |
| 冷啟動（s） | 1.609 | 120.0 | 10 | 30 |

各次重複前的 load average：5.31 8.67 11.58 4/3027 465522；4.64 7.06 10.54 5/3039 466673；5.60 6.71 9.80 4/2954 469037；6.96 6.77 9.51 5/2864 470144；4.96 6.27 9.13 5/2862 470778。牆鐘類量在負載下偏大，所以 M 是保守（偏大）估計；正式值須在安靜主機重測。

## 4. 條文量法的歧義與本報告採用的讀法

（同時追加到 `report/p1_objections_batch5.md`。）

1. **`TOL-T2A`「3 個以上工作點」。** §T.0.9 表寫「V2-T2a 的最大相對差（真實參數，3 個以上工作點）」，但 V2-T2a 本身只定義一個工作點（v_t = 20 m/s、δ = 0.01、檔位 `k_T2`）。**採用讀法 A**：E = V2-T2a 的唯一工作點（4.10e-04），ceil125(4E) = 2e-3，維持。**讀法 B**（把 T2b/P7(g) 的 (20, 0.02)、(25, 0.02) 一併算入）E = 5.97e-04，ceil125(4E) = 5e-3 > 2e-3 → 紅；**讀法 B'**（v∈{15,20,25}×δ∈{0.005,0.01,0.02} 的 3×3 格，這個格是我自選的）E = 1.07e-03（最大在 v = 25、δ = 0.005）→ 5e-3 > 2e-3 → 紅。偏差隨車速增加、隨 δ 減小時相對變大，與「閉式忽略驅動力使後輪橫向力下降（摩擦橢圓）」一致（PI 保持車速所需的 `F` 隨 v² 增加），不是實作錯；但我沒有做因果拆解。請作者指定工作點集合，或確認讀法 A。**未改任何值。**
2. **`TOL-T3C` 的 E 分母。** 條文寫 `|a* − a_oracle|/a_oracle`（V2-T3c (i)），測試印的是 `a_oracle/a* − 1`；採條文分母（`a_oracle`），E = 1.20e-03（測試印的分母版 1.2027e-3，差 0.1%，不影響 ceil125）。
3. **V2-S5 比值的選取。** 條文「`t_v2/t_v1`、`W_v2/W_v1`」未說 D0 單圈、每步、預設三種比值取哪個；取三者最大。S5 閉迴路計時排除等全域評分鎖的時間（見 §3.6），這是對 `bench_s5.py closed` 的偏離，原因是共用主機。
4. **`TOL-R-EPS` 的圈編號。** 「6 圈」＝`--practice 4`（N+2 = 6）；`lap_times[2..6]` 共 5 個值，`max_{k≥3}` 取 4 個相鄰差。`E = 5 × max`，新值 `ceil125(E)`。
5. **THR-SIG 的 `Fmin`。** 條文寫「6 種變形」，`deform.VARIANTS` 有 8 種（含 resample3／7）；我把 8 種加 `combo` 全算，`Fmin` 取最小（0.98498，monza/noise_after，與 6 種時相同）。
6. **F4 誤報「餘裕不足」無數值判準。** 條文（§T.0.9 `THR-SIG` 列）只說「餘裕不足走 §T.0.6」；本報告以「零誤報」作為通過條件，並如實列出餘裕 0.011，是否算不足交給作者。
7. **V2-R12(e) 與官方評分模式。** 見 §0；CPU 小時不受評分模式影響。

## 5. 原始量測資料（`results_v2/gcal/`）

| 路徑 | 內容 |
|---|---|
| `raw/phys_m_nt1.txt`、`raw/phys_m_nt4.txt` | `pytest ruler_v2/tests -c ruler_v2/tests/pytest.ini -s -q -k "V2_T or V2_D or V2_P or V2_M"` 的完整輸出（`NUMBA_NUM_THREADS = 1`、`4`；各 330 passed，耗時 1026 s／980 s）；`raw/clean_nt{1,4}.txt` 為去掉計時與鎖等待行後的版本，兩者 `diff` 為空 |
| `extra_measure_nt1.json`、`extra_measure_nt4.json`、`raw/extra_nt1.txt`、`raw/extra_nt4.txt` | 測試沒印出的量：P2(f) 的 abs(a_y − vx·r)、P7(g) 與 T2b 的完整精度相對差、T2a 3×3 工作點 |
| `t3e_cross.json` | V2-T3e 9 組：實作摺點、oracle 摺點、`a*`、`E_T3e`、`ceil125(4E)` |
| `f4_fp_summary.json`、`f4_fp_seeds1-8.json`、`raw/f4_fp.txt`、`raw/f4_pytest.txt`、`f4_cells_best_ncc.json`、`thrsig_interval.json` | F4 與 THR-SIG |
| `r12e/summary.txt`、`r12e/*.stdout`、`r12e/*.stderr`、`r12e/runs/…` | V2-R12(e)；每條賽道的完整 JSON 在 `runs/runs/reference/<track>/` |
| `reps/summary.json`、`reps/runs/…`、`reps/*.stdout` | TOL-R-EPS（`--practice 4`） |
| `m6_ratios.json` | M6 25 條賽道圈速比 |
| `s5/s5_reps.json`、`s5_realhome_supplement.json`、`raw/s5b.txt` | V2-S5 |
| `r_cov_corr.json` | TOL-R-COV／CORR |
| `limit_balance.json` | 附錄 A 第 3 項 |
| `gcal_table.json` | 主表的 E、k、FLOOR、公式值、建議值（由 `scripts/compute_table.py` 從上列檔案算出） |
| `scripts/` | 量測與建表腳本（唯讀地 import repo 程式碼，只寫 `results_v2/gcal/`）：`f4_recheck.py`、`measure_extra.py`、`t3e_oracle_cross.py`、`measure_rcov.py`、`measure_limit_balance.py`、`run_r12e.sh`、`run_reps.sh`、`run_s5b.py`、`s5_closed_nolock.py`、`run_s5.sh`（第一版，因等鎖時間被算進 `W_v2` 而中止，無採用）、`compute_table.py`、`build_report.py` |

重現主表：`.venv/bin/python -I -B results_v2/gcal/scripts/compute_table.py`。

## 附錄 A：§5.4B 參數可行性（P1 末／G-CAL 一併檢查）

1. **V2-T2b、V2-T3 可行性：** 三個 ρ_f 在兩個工作點都有穩定穩態解（V2-T2b(a) 6 格通過，含「同一分支」「穩態判準」斷言）。V2-T3 的 9 組：`δ` 最大 0.1041 rad（R=60, ρ=0.75）< `δ_max` = 0.3；`F/F_eng` 最大 0.776 ≤ 0.9（THR-T3-FENG）；`F/(2·min l)` 最大 0.536 < 1 − 1e-6；V2-T3c 前提 `F_r/2/min(lim)` 最大 0.726 < 1、`Φ(10) < 1 < Φ(19)` 全成立。極限型態：5 組輪胎極限（`no_root`）、4 組穩定性喪失（`unstable`），無 `δ_max`／`F_range`。
2. **V2-D4 效應下界（預設參數）：** D4(a)（≥ 1e-4）最小 1.29e-2；D4(b)（≥ 1e-4）最小 5.39e-2；D4(c)（≥ 1e-2）最小 1.35e-1；D4(d)（≥ 1e-2）最小 3.14e-1；D4(e)（≥ 1e-4）最小 1.71e-2。全部 ≥ 下界（餘裕 ≥ 13 倍；最薄為 D4(c) 的 S-B v0 = 60 的 0.135 對 0.01）。
3. **極限平衡報告（只報告）：** R=100 m：a_max(ρ_f=0.35/0.55/0.75) = 12.409／15.019／14.122 m/s²（非單調，預設 ρ_f 最佳）。粗估（Fy／(μ0·Fz) 軸利用率，不含載重敏感）在 9 組 V_max 處**前軸利用率皆高於後軸**（例如 R=100, ρ=0.55：前 0.913、後 0.820），即前軸先飽和，`limit_balance.json`。
4. **加速與極限合理性（只報告，不是測試）：** 0–100 km/h = 3.0145 s、0–200 km/h = 8.7912 s（V2-P5，含 `a_x` 一步延遲）；極速 V2-T1 = 78.45 m/s（282 km/h）；各檔升檔速度（0.9 ω_max）1→2…5→6：25.7、35.4、43.8、53.3、63.7 m/s（V2-P4）；穩態側向加速度極限 12.4–16.0 m/s²（R = 60–200 m，V2-T3，約 1.3–1.6 g）。對照 v1 SOURCES 的合理性檢查表須由人於 G1 判讀。
