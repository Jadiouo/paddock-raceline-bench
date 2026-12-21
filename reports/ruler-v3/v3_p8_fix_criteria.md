# P8 修正輪判準（紅方審查後補做；在跑任何項目之前寫定並 commit，之後不改）

來源：`reports/ruler-v3/v3_p8_criteria.md`（P8-10 的補做）、SDD_v2 §T.0.6／§T.0.7／§T.0.9／§V2-R6／§V2-R12(e)／§T.7.1、`reports/ruler-v2/gcal_v2.md` 的量法。不放寬任何判準；不改 `ruler_v2/ params_v2/ data_v2/ harness_v2/`、`docs/v3_thresholds.json`、`docs/V3_S0.sha256`、`tolerances.py`；不產生 `RULER_V3.sha256`。每階段後 `scripts/check_ruler_v2.sh` 必須輸出 `RULER OK 8e99db80fce92f7a0d92d81c6217a643e33469c7f1db383d4285687b285c7440`。測試組（suzuka、monza、spa、budapest）的圈速與成績不讀、不評、不寫入報告或 commit；原始輸出只放在被 git 排除的 `.scratch/`，由程式只抽取下列「導出量」。

| 編號 | 項目 | 量法（沿 v2 協定）| 判準 |
|---|---|---|---|
| F1 | TOL-R-EPS（P8-10 補做）| `python -m ruler_v3.score --method reference --track T --practice 4`（6 圈）於 4 條測試賽道（本機）；`E_T = 5 × max_{k≥3}|lap_k − lap_{k−1}|`（`lap_times[2..6]` 的 4 個相鄰差）；`E = max_T E_T`；`新值 = ceil125(E)`；程式只輸出各賽道 E 與 E，不輸出圈速 | `E ≤ 0.05 s` → 通過，登錄值 0.05 不動（規則值若更小只列為提案，不套用）；`E > 0.05 s` → **停下並記錄走 §T.0.6，不放寬**。v2 參考：E = 0.02444 s（餘裕 2.05）|
| F2 | V2-R12(e) 完整耐打評分（P8-10 補做）| `score --method reference --track T --offmodel --disturb 0 --workers 4`，4 條測試賽道 × 280 run，本機；`offmodel_cpu_h` 取 JSON 的 CPU 欄，4 條相加；只讀 CPU 欄位，不讀評分數字；預算上限 3 CPU-h（超過即中止、記錄）| 總 CPU `< THR-OFF-CPU-H/4`＝3 CPU 小時 → 通過。v2 參考：0.734 CPU 小時 |
| F3 | THR-SIG 誤報掃描（P8-10 補做）| §T.0.9 `THR-SIG` 列與 `reports/ruler-v2/gcal_v2.md` 3.1 節：21 條非測試賽道 × 7 變形 × 7 表示 × 種子 1–8 ＝ 8232 份，`harness_v3.sigscan.scan_arrays`（門檻 9.0 取最佳 NCC），沿 `ruler_v3/tests/f4_cells.fp_work`（只改 `SEEDS` 為 1…8）；≤ 4 程序。預估 CPU：v2 為 131 s 牆鐘（≤ 0.2 CPU-h）；預估 > 3 CPU-h 才改書面豁免 | 命中（NCC ≥ 0.75）＝ 0 → 通過，並報告最高 NCC 與餘裕；有命中 → 不通過，**不放寬 `THR-SIG`**，走 §T.0.6。另報告與 v2 最高值（0.73898）是否逐筆相同（資料位元組相同且 `sigscan.py` 與 v2 diff 為空，預期相同）|
| F4 | TOL-S-ABS 紅燈 | 見 `reports/ruler-v3/v3_p8_tol_s_abs_prereg.md`（已事前登錄）| 依該檔 |
| F5 | `results_v3/mutation_v2set_local/` 洩漏檢查 | 程式判斷已追蹤檔案內是否出現以測試組賽道為列、帶小數數值欄的成績表列或圈速欄位；報告只說有／無與檔案數 | 有 → `git rm --cached` 那些檔（檔案留磁碟），並把路徑加入共用 `.git/info/exclude`；無 → 不動 |
| F6 | `scripts/v3/regen_mutant_patches.py` 檔頭 | 「18」→「17」（實際重生的補丁數）| 以程式碼內重生清單的數量核對 |
| F7 | 勘誤 | 在 `v3_p8_criteria.md` 末尾追加，不改原文：P8-10 的「時間允許時」比 SDD 原文（v2 G-CAL 協定全做）寬，屬口徑漂移 | 追加完成 |
| F8 | 報告與 P9 清單 | 更新 `v3_p8_report.md`（新增「修正輪」）與 `v3_progress.md`；P9 待簽核清單重整為 (a) 作者必須決定（附建議）、(b) 簽核後凍結步驟、(c) R10 新測試格確認 | — |
