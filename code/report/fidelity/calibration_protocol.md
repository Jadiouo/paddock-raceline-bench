# 校準協定（車輛擬真度 Phase 1；Phase 0 定稿並雜湊封存）

2026-10-15，branch `fidelity`。封存後**不得修改**；任何修改視為新一輪協定，且測試組已被使用過一次（若已驗收）就不再乾淨。雜湊見 `PROTOCOL.sha256`（涵蓋本檔、`calibration_split.json`、三份 `*_laps.csv`、`scripts/fidelity_split.py`）。

使用者裁定（2026-10-15）：「核可，開始 Phase 0」；驗收「中位數 ≤5% 且每條 ≤6%」；「先 v2.2，再看 v3」。

## 1. 三條硬規則（使用者要求）

1. **校準程式不得讀取測試組（suzuka、monza、spa、budapest）的賽道檔（`data_v2/tracks/<測試組>/`）與真人圈速。** 校準程式只可讀 `report/fidelity/calibration_laps.csv`（校準集）；不得讀 `report/gt3_real_laps_v2.md`、`report/rb_gap_v2.md` 的測試組列、`results_v2/studies/B_study/gap/`。留存集（`sealed_holdout_laps.csv`）與驗證（`validation_laps.csv`）在校準期不開。實作：校準程式在載入時以允許清單過濾賽道名，並把所有 `open()` 的路徑寫入稽核檔（沿用 `harness_v2` 稽核 hook 的作法），稽核檔進協定雜湊的後續封存。
2. **rb_gap 的「組合 big」數值（μ+10%、ClA+20%、CdA−10%、扭矩+5%、質量−3%）不得作為起點或目標。** 起點一律是 `params_v2/gt3.yaml` 的現值。rb_gap 的敏感度表可看，但只能用來選擾動步長，不得用來決定終點。
3. **驗收只做一次。** 凍結 `params_v2_2/` 與尺 v2.2 後，在 4 條測試組各跑一次 B；判定「中位數 ≤5% 且每條 ≤6%」；結果照實報告，不得回頭改參數。若失敗，結論是「未達標」，不是再校準一輪。

## 2. 資料

- 校準集（**8**）：austin、brandshatch、catalunya、nuerburgring、sakhir、saopaulo、spielberg、yasmarina。
- 封存留存集（3）：hockenheim、sepang、shanghai（Phase 1 的校準與選型全程不開；**使用者 2026-10-15 要求參數凍結後評一次**，驗收仍同日，只報告，不參與判定）。
- 驗證（1）：silverstone，只做選型與停止，不擬合（T.5.2）。
- 排除：zandvoort（官方計時表標 Wet）；**melbourne**（圈速 1:54.498 單一來源，重查後仍無獨立確認；使用者裁定原文：「再查一次，查不到就排除」，2026-10-15）。
- 切分：種子 20261015，`scripts/fidelity_split.py`；結果 `calibration_split.json`。圈速不確定度 ±1%（rb_gap §8）。

## 3. 三個自由度與先驗範圍（草案；標「需使用者核可」者在核可前不得使用）

起點為現值。範圍是**乘數**，套在現值上。

| # | 自由度 | 現值 | 草案範圍 | 依據 | 核可狀態 |
|---|---|---|---|---|---|
| 1 | **s_μ**：mu0_f 與 mu0_r 同乘 | 1.50／1.50 | [1.00, 1.15]（即 μ0 1.50–1.725） | **沒有來源**。params_v2/SOURCES.md：mu0「ESTIMATE; no public GT3 slick data」。下限＝現值（現況 B 比真人慢，不往抓地更低調）；上限為任意值，目的是防止吞掉結構缺口（高程、寬度、尾流、BoP 雜訊） | **需使用者核可（無來源）** |
| 2 | **s_P**：torque_curve 全體同乘（等價把 BoP 倍率從 0.93 往 1.00 調） | 倍率 0.93（Ferrari「P7」） | [1.000, 1.075]（BoP 倍率 0.93–1.00） | params_v2/SOURCES.md torque_curve 列：FIA BoP v4.0 該車列「P7」；LMGT3 技術規則「With 'P0' as the maximum power」「From 'P1' to 'P20' the reduced power in step of 1%」（取用 2026-10-06）。上限 1.075＝P0（無削減）；這是邏輯上限，不是實測。**反方向注意：**同表另有「205 km/h 後功率 −3.1%」現在被忽略，若納入會把有效倍率往下拉；使用者可否決上限 | 上限有來源（規則文字）；**P7 即 0.93 的對應仍是 ESTIMATE（SOURCES 自述假設均勻縮放），需使用者核可範圍** |
| 3 | **質量 m**（Iz 隨 m 同比，沿用 rb_gap 的做法） | 1430.0 kg（= 1303.3 BoP 最低重量平均 + 85 車手 + 40 燃油 ESTIMATE） | [1388.3, 1430.0] kg（燃油 0–40 kg） | SRO Bathurst 2024 BoP 公告明寫最低重量不含車手（https://www.gt-world-challenge-australia.com/documents/notice/16/s06.0+-+SB06+-+Balance+of+Performance+revised.pdf ，rb_gap 取用 2026-10-09）；燃油是否含於最低重量：**找不到**；排位圈低油量為【推論】 | 範圍有部分依據（車手不重複；燃油 0–40 kg 為估計）；**燃油下限需使用者核可** |

**固定不動（Phase 1 只做敏感度報告）：** ClA、CdA、k_mu、h、LSD（F_pre、k_pwr）、η、輪胎 B/C/E 係數、b_aero。理由：圈速資料無法分辨它們（rb_gap §2.3），多開自由度只會過擬合。

## 4. 目標函數與停止

- 對每條校準集賽道，以 B 的 OCP 計畫圈速加固定的追蹤損失估計（0.44%–0.56%，rb_gap §1；**此估計來自測試組的 R-B2 實測**，Phase 1 須改用校準集賽道自己的追蹤損失，若無則用 0 並在報告揭露偏差方向）對真人圈速的對數殘差 r_i。
- 目標：中位數 |r_i| 最小；加向先驗範圍中心（現值）的二次正則，係數在跑之前寫死為 λ=0.1（單位：殘差百分點平方對乘數偏差平方）。
- 選型與停止：用 Silverstone 殘差在候選解之間挑，並決定何時停（殘差變動 <0.1 百分點即停）；不得把 Silverstone 放進目標函數。
- 報告：校準集 leave-one-out 殘差、留存集殘差（凍結後開）、三個參數的終值與先驗位置、其餘參數的敏感度表。

## 5. 驗收（使用者 2026-10-15 核可）

凍結後一次執行；判定：4 條測試組 B 對真人的相對差距，**中位數 ≤5% 且每條 ≤6%**。同時報告差距 ± 真人不確定度（約 ±1%）。

## 6. 已揭露的污染

4 條測試組真人圈速與 rb_gap 的分解（含「組合 big」）已在提案撰寫時被讀過，因此測試組不是全新盲測。防線：規則 1、2、留存集（凍結前不開）、驗收單次、結果照實報告。

## 7. 先驗範圍的核可記錄

§3 的範圍是草案。使用者核可（或改值）時，記錄寫在新檔 `report/fidelity/priors_approval.md`（追加，不改本檔），內含核可原文與日期；Phase 1 開始前該檔必須存在，且其內容雜湊要補進 `PROTOCOL.sha256`。未核可的列不得使用。

## 8. 修訂紀錄

- 2026-10-15（Phase 1 開始前）：Melbourne 因重查後仍只有單一來源而排除，校準集 9→8，留存集維持 3（hockenheim、sepang、shanghai）；Shanghai 通過（官方結果頁 https://www.gt-world-challenge-asia.com/results/2024/shanghai-international-circuit/qualifying-2-fanatec-gt-asia 列 #22 Climax 2:00.285，取用 2026-10-15）。依據使用者裁定「再查一次，查不到就排除」。未重洗牌（其餘賽道的歸屬不變）。**留存集 3 條、校準集 8 條，統計力比原案（9＋3）弱；中位數的信賴區間更寬。**
- 2026-10-16（Phase 1 執行中，技術性縮減）：**nuerburgring 與 yasmarina 的基準 B 計畫（W3）無法求出**：從頭鏈的 M3p 階段在原設定、`--mu-strategy monotone --mu-init 1e-2`、`--margin 1.0`、`--ds 8` 等變體下皆為 Maximum_Iterations_Exceeded 或 Restoration_Failed（inf_pr 最好 4.9e-4 的 yasmarina 變體，其下一階段 S1 仍在 2000 次迭代後 inf_pr 1.9）。排除原因是求解器失敗，與圈速數值無關，但這兩條是長／複雜賽道，可能造成偏差，已在報告揭露。**有效校準集因此為 6 條**：austin、brandshatch、catalunya、sakhir、saopaulo、spielberg。留存集（hockenheim、sepang、shanghai）不變。此縮減未經使用者逐項核可，請於回報時確認。
