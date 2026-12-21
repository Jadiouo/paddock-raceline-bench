# P8 判準（凍結前最後檢驗；在跑任何 P8 項目之前寫定並 commit，之後不改）

來源：`docs/sdd_v3_draft.md` §7 P8 列（「預寫協定全部執行並照實報告」）、§6.5、§6.6、D5、D11；`docs/sdd_v3_s0_addendum3.md`；`report/v3_progress.md`；`report/v3_suite_triage.md`；SDD_v2 §T.0.7、§T.0.9、§T.8（V2-X1）。
草案**已有**數值門檻的項目沿用原文；草案**沒寫**門檻的項目，門檻在本檔「新寫定」欄，先於任何結果寫下。**不放寬任何判準**；不改 `ruler_v2/ params_v2/ data_v2/ harness_v2/`、`docs/v3_thresholds.json`；不產生 `RULER_V3.sha256`。每階段後 `scripts/check_ruler_v2.sh` 必須輸出 `RULER OK 8e99db80fce92f7a0d92d81c6217a643e33469c7f1db383d4285687b285c7440`。

## 機器分工（作者 2026-10-30 方針）
| 類別 | 機器 |
|---|---|
| 可重現數值工作：變異測試、G-CAL 的物理誤差 E（T/D/P 類）| 遠端機器 `~/paddock_v3p8/`（8 CPU，≤6 workers）；學校不放測試組（suzuka、monza、spa、budapest）的任何資料或成績，需要它們的測試改在本機 |
| 牆鐘相關：G-CAL 牆鐘類（TOL-S-*）、單圈 3D 計時、T.0.7 的 90 分鐘預算 | 只在本機（容差由本機定義） |
| 需要測試組資料的測試與變異 | 本機 |
| 學校使用前提 | 先過可重現性驗證：C 級平路 v2 位元組一致（同機 v2 對 v3）＋ P7 已知單圈結果（zandvoort／silverstone）與本機一致；不一致就停用學校、全部改本機並記錄原因。學校的變異結果還需「乾淨樹對照」：某殺手 ID 在學校乾淨樹上不過（缺資料）就不得當殺手用，該變異改本機 |

## P8 項目與判準
| 編號 | 項目 | 判準（通過條件） | 出處／新寫定 |
|---|---|---|---|
| P8-1 | 全測試 `pytest ruler_v3/tests -q`（v2 複製套件，收集 530 項）| 全數通過；總牆鐘 ≤ 90 分鐘（T.0.7；單程序）。超過 90 分鐘 → 本項記「通過但超預算」，**不縮小覆蓋量**，交 D5 給作者決定 | 出處：SDD_v2 T.0.7、P6 列、D5。「通過但超預算」的處理為新寫定 |
| P8-2 | `ruler_v3/tests_v3` 全數 | 全數通過 | 新寫定（P2–P6 各階段的驗收條件總和）|
| P8-3 | 變異（v3 專屬）`scripts/v3/run_mutants.py`（M／H／B／W 系列）| T-10：新增變異 ≥ 25，殺死率 100%，存活者須逐一證明等價並登記 | 草案 T-10 |
| P8-4 | 變異（v2 變異集在 v3 尺上）`scripts/v3/run_mutants_v2set.py`，MU 全清單與其 b／alt 變體 | 全數被殺（V2-X1 的 v2 判準：92/92，存活 0）；被殺的定義＝列名殺手格在變異樹失敗且同格在乾淨樹通過；存活者須證明等價，否則不通過 | 沿用 SDD_v2 T.8、`reports/ruler-v2/mutation_v2.md`；乾淨樹對照規則新寫定（沿 `scripts/run_mutants_v2_1.py`）|
| P8-5 | G-CAL（a）：繼承自 v2 的 B、C 類物理容差的誤差 E 重測（V2_T／D／P／M 類測試，`-s`，`NUMBA_NUM_THREADS` 1 與 4）| 規則同 SDD_v2 §T.0.9(3)：`新值 = min(目前值, max(ceil125(k·E), FLOOR))`（B 類 k=10，C 類 k=4）。**通過＝對每個常數，目前登錄值 ≥ k·E 的規則值**（即規則不要求放寬）；規則要求放寬者記【紅】，**不放寬**，交 §T.0.6。沿用 v2 兩個已核可的例外（`THR-T3D-UNST`、V2-T3e 用的 `TOL-T3C`）。規則顯示還能再收緊者只列為提案，**不套用**（套用需作者核可）| 草案 P8 列「G-CAL 重跑（B、C 類容差）」＋ SDD_v2 §T.0.9；「目前值」判讀為新寫定（因 v2 r10/r12 已把提案值寫進 `tolerances.py`）|
| P8-6 | G-CAL（b）：v3 新增容差（`docs/v3_thresholds.json` 的 T-6、T-7、T-12、T-13）| 草案已事前寫定數值，不校準。判準＝對應 V3 測試通過（E ≤ 門檻）；另**報告**每項的實測誤差與餘裕倍數（描述性；k 倍規則對這些門檻**不適用**，因草案沒有為它們寫 k）| 新寫定（說明適用範圍）|
| P8-7 | G-CAL（c）：牆鐘類 `TOL-S-RATIO／ABS／CL／COLD`（V2-S5，本機）| `bench_s5.py` 的 inproc、closed（等全域鎖之後才計時）、cold 各重複 5 次取最大 M；規則同 SDD_v2：RATIO＝ceil0.5(1.5M)、ABS＝ceil0.1(1.5M)、CL＝ceil5(1.5M)、COLD＝ceil10(1.5M)。**通過＝規則值 ≤ 目前登錄值**（4.0、0.5、10.0、20.0）；超過者記【紅】、不放寬、交 §T.0.6。主機負載需記錄；D0 重播用 `flat=True`（triage 修復）| SDD_v2 §T.0.9 TOL-S-* 列；「目前值」判讀新寫定 |
| P8-8 | D5：3D 單圈計時與 90 分鐘預算 | **只量測並報告，不設通過／失敗**（D5 原文「待 P6 量測後再議」，決定權在作者）：4 條 A/B 賽道（austin、silverstone、zandvoort、suzuka）3D＋dyn_body 開 vs `flat=True` 的 2 圈單步中位數（5 次）、倍數；全套測試總牆鐘 | 新寫定（草案無門檻）|
| P8-9 | H3：R7b 對圈速影響 `|lap(dyn_body=on) − lap(off)|/lap < 0.3%`，非測試賽道（austin、silverstone、zandvoort、brandshatch，v3 參考控制器）| < 0.3% 為成立；不成立照實報告 | 草案 §6.5 H3（判準），重跑 `scripts/v3/b8_sensitivity.py` 的 dyn_off→base |
| P8-10 | 其餘 G-CAL 繼承項：THR-SIG 區間與 F4 誤報掃描、TOL-R-EPS、TOL-R-COV／CORR、V2-R12(e) CPU、THR-LAP-LO/HI | 以全套測試（P8-1）中對應測試通過為準（它們各自斷言現行門檻）。v2 G-CAL 的重量級量法（8232 份產物誤報掃描、R12(e) 4 條賽道完整耐打評分、6 圈 EPS 重複）：**時間允許時**在本機補做，優先序在 P8-1…P8-9 之後；沒做就在報告記「未做」。THR-LAP-LO/HI 在 v3 被 T-11（`[0.85,1.6]×T_QSS,v3`，P6 已斷言）取代，不另測 | 新寫定（範圍界定）|
| P8-11 | 結構效應階梯（§6.5 第 2 點）與 Phase 1′ | **可選**，草案標「若要」且 D11 要求作者在 P8 之前核可並雜湊封存階梯的假設門檻；作者尚未核可 → 本次**預設不做**，列為待作者；只有在 P8-1…P8-10 都完成且時間仍夠時才做階梯的尺內配對量部分（`Δ_k`，不含真人差距），Phase 1′ 不做（校準由人類設計者進行）| 草案 §6.5、D11 |
| P8-12 | 每階段後 ruler_v2 完整性 | `RULER OK 8e99db80…c7440` | 作者規定 |

## 失敗處理
失敗的項目照實記。只修 v3 自己的程式缺陷（不改判準、不改 v2），每次修正附測試並記入 `report/v3_progress.md`。變異存活者的等價證明須寫在 `reports/ruler-v3/v3_p8_report.md`。需要作者取捨者，記進 `report/v3_progress.md` 標「待作者」，先做其他項目。

## 執行順序
1. 學校可重現性驗證（`scripts/v3/repro_check.py`）→ 學校乾淨樹對照 → 學校變異 P8-4 與 P8-5 的 T/D/P 部分。
2. 本機：等 `<REPO>/.scratch/closure/test_eval.done` 出現後才開重工作；一次一個：P8-1（含 P8-5 的 M 類與牆鐘）→ P8-2 → P8-3 → P8-7 → P8-8 → P8-9 → P8-10。

---

## 勘誤（P8 修正輪追加；上文不改）

P8-10 上文寫的「v2 G-CAL 的重量級量法……**時間允許時**在本機補做」比 SDD_v2 §T.0.9 原文寬：原文要求 G-CAL 把這些量法全做（THR-SIG 的 8232 份誤報掃描、V2-R12(e) 的完整耐打評分 CPU、TOL-R-EPS 的 6 圈重複），沒有「時間允許」的條件。這屬於口徑漂移（把必做項改成可選項）。P8 主輪因此把這三項記為「未做」；本修正輪已補做並照原協定列出結果，見 `reports/ruler-v3/v3_p8_fix_criteria.md`（F1–F3，開跑前寫定）與 `reports/ruler-v3/v3_p8_report.md` 的「修正輪」一節。
