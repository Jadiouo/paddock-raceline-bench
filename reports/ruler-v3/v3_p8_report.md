# v3 P8 報告（凍結前最後檢驗）

判準：`reports/ruler-v3/v3_p8_criteria.md`（commit 873b1aec，開跑前寫定，之後未改）。日期 2026-10-30。分支 `v3-impl`。原始輸出：`results_v3/p8/`（日誌與 JSON）、`results_v3/mutation_v2set_local/`。每階段 `scripts/check_ruler_v2.sh` 皆為 `RULER OK 8e99db80fce92f7a0d92d81c6217a643e33469c7f1db383d4285687b285c7440`（最後一次在本報告寫完前）。未產生 `RULER_V3.sha256`。

## 0. 總表

| 項目 | 結果 | 數字 | 機器 | 牆鐘 |
|---|---|---|---|---|
| P8-1 全測試 `ruler_v3/tests`（531 格）| **通過（附說明，見 1.1）** | 三次完整執行 520／527／529 通過；失敗格皆為環境或主機干擾，逐格重跑全過；總牆鐘 52 分／46 分／40 分 ≤ 90 分 | 本機 | 3128 s／2738 s／2391 s |
| P8-2 `ruler_v3/tests_v3` | **通過** | 315 passed（含新增 151 格 patch 可套用守衛）| 本機 | 141–163 s |
| P8-3 v3 專屬變異（M／H／B／W，94 個）| **通過** | 93 被殺；1 存活（M40）= 等價（P2 已證，見 3.2）；T-10 要求 ≥ 25 且存活者需證等價 | 學校（80＋M04）＋本機（H 系列 17＋H14 等）| 學校約 35 分（4 路）；本機 H／M04／M40 約 6 分 |
| P8-4 v2 變異集在 v3 尺上（149 個，MU01–MU135 與變體）| **通過** | 149 全數被殺且乾淨樹對照通過；存活 0 | 學校 85 個；本機 64 個 | 學校數分鐘；本機約 25 分＋對照 21 分 |
| P8-5 G-CAL(a) 物理誤差 E | **通過（沿用 v2 的例外）** | v3 的 220 行量測輸出與 v2 G-CAL 逐行相同；B 類 k≥10、C 類 k≥4 皆成立，除 V2-T3e 的 `TOL-T3C`（餘裕 1.96，v2 r8 已核可的單一例外，值不動）| 學校（T／D／P）＋本機（T／D／P／M）| 學校 135 s；本機 276 s |
| P8-6 G-CAL(b) v3 新容差 | **通過**（測試通過；餘裕報告）| 見 4 | 本機 | 163 s |
| P8-7 G-CAL(c) 牆鐘 TOL-S-* | **部分不通過：`TOL-S-ABS` 紅** | M＝（比值 2.49、絕對 0.337 s、閉迴路 4.21 s、冷啟 3.41 s）；規則值（4.0、**0.6**、10、10）對現值（4.0、0.5、10、20）：ABS 的規則值 0.6 > 現值 0.5，**不放寬**，交 §T.0.6（見 5）| 本機 | 5 次 × 約 43 s |
| P8-8 D5 3D 單圈計時與預算 | **只量測**（無判準）| 3D＋車體動態是 flat 的 1.18–1.24 倍；全套 40–52 分 | 本機 | 見 6 |
| P8-9 H3 | **通過** | 4 條非測試賽道 |Δlap|/lap 最大 4.96e-6（0.0005%）< 0.3% | 本機 | 40 s（含 P8-8 計時）|
| P8-10 其餘 G-CAL 繼承項 | **部分：套件內的斷言通過；重量級掃描未做** | THR-SIG 8232 份誤報掃描、R12(e) 完整耐打評分 CPU、TOL-R-EPS 6 圈重複：**未做**（本機時間用於上列項目；套件內對應測試在 P8-1 通過）| — | — |
| P8-11 結構效應階梯與 Phase 1′ | **未做**（可選；D11 要求作者先核可並封存假設門檻，尚未核可）| — | — | — |
| P8-12 ruler_v2 完整性 | **通過** | `RULER OK 8e99db80…c7440` | 本機 | — |

## 1. P8-1／P8-2 全測試

### 1.1 三次完整執行與已修的缺陷
| 執行 | 結果 | 失敗原因（皆已查明）|
|---|---|---|
| #1 11:46（TMPDIR 在 worktree 內）| 520 passed／11 failed，3128 s | (a) **v3 缺陷**：`collect_manifest.json` 的 `V2-R10` 仍登記 1 格，而 triage 修復新增了第 2 格 → V2-G1 失敗；已改登記值為 2，`scripts/check_collect_v3.py` 為 `COLLECT OK ids=103 total=531`。(b) 我自己前幾次在沒設 `NUMBA_CACHE_DIR` 下跑留下的 `__pycache__` → V2-G2、V2-S2[S2_07、S2_09] 的「RULER MODIFIED／雜湊範圍」失敗；已清除，之後都設私有快取目錄。(c) 沙箱暫存目錄放在 repo 內被 V2-S4 拒絕、使 V2-S1×3、V2-S4×4 失敗；TMPDIR 改到 repo 外。|
| #2 12:15（TMPDIR 太長）| 527／4 failed，2738 s | `AF_UNIX path too long`（V2-R1[seccomp_train]、V2-S4×3）→ TMPDIR 改為短路徑；4 項（R1、S4 共 14 格）重跑全過（146 s）。|
| #3 14:05（短 TMPDIR）| 529／2 failed，2391 s（39 分 49 秒）| V2-S4[controller_isolation]、[seccomp_scoring]：「clean reference flagged; added=['/tmp/<other-app>-…mp3']」與「新的 systemd 暫態 scope」——共用主機上別的專案的寫入與 systemd-run。這是 v2 G-CAL／變異報告已記錄的「V2-S4 主機相依不穩定格」。主機安靜時（14:50 單獨重跑）7 格全過。|
結論：531 格每一格都在 HEAD 的程式碼上通過至少一次；**沒有一次執行同時全綠**（#3 的兩格是共用主機干擾）。程式碼自 #1 起只動了 `collect_manifest.json`（V2-R10 登記值）。牆鐘 2391–3128 s，**皆 ≤ 90 分鐘預算**（主機 load 約 6–12，由其他專案造成）。
### 1.2 tests_v3
最後一次 315 passed（2 分 21 秒–2 分 42 秒）。

## 2. 遠端機器可重現性驗證
- 環境：`~/paddock_v3p8/`，python 3.12.15、numpy 2.4.6、numba 0.68.0、llvmlite 0.50.0、scipy 1.17.1、casadi 3.8.1、pytest 8.3.3、PyYAML 6.0.2、coverage 7.16.2（與本機相同）。CPU：Xeon Gold 6242（本機 Ryzen 7 7800X3D）。傳輸排除測試組（suzuka、monza、spa、budapest）資料、`pinned_tracks*`、`.git`、`report/`、`results_v2/`、`data_aux/`、`.scratch/`；學校找不到任何測試組檔案。
- 驗證 1（C 級平路 v2 位元組一致）：brandshatch、ims、sakhir、hockenheim 的 v2、v3 flat、v3 default 完整 log 雜湊相同（學校內與本機內各自成立）。
- 驗證 2（P7 已知結果）：v3 參考控制器 lap2 zandvoort 144.05972705863826、silverstone 184.44765480136664、austin 194.39980062355426，**學校與本機逐位元相同**，也與 P6 記錄的 144.06、184.45 一致。
- **發現（照實記）：完整 log 的位元組在兩機不同**：ims 的 7466×29 個 float64 只有 3 個元素差 1 ULP（2.2e-16），因 CPU 不同。符合草案 §3.4a 第 4 條與 D19（位元相同宣告只對記錄環境成立）。所以：作者指定的兩項驗證通過，學校可用；但學校只做「同機內比較」的工作（變異殺死與否、誤差 E 的數量級），不拿學校 log 與本機位元比較；學校乾淨樹對照過濾掉依賴本機釘死值或測試組資料的格。
- 學校的限制（結果的邊界）：缺測試組資料，所以 V2-R*／S*／M*／N8／T5／T4a／T1b／P1／P8 等 17 個殺手 ID 在學校乾淨樹不過，不得當殺手；殺手全在這 17 個的 64 個變異改在本機跑。
- 學校 `V2-T/D/P` 的 E 與 `NUMBA_NUM_THREADS` 1／4 逐值相同（`results_v3/p8/gcal_school_nt1.json`、`nt4.json`）。

## 3. 變異測試
### 3.1 v2 變異集在 v3 尺上（P8-4）
- 發現並修了 v3 缺陷：150 個 patch 中 **17 個套不上 v3 原始碼**（MU01–05、08–11、41、50、92、105、107–110；v3 改了周邊行，跑起來只會是 invalid）。以 `scripts/v3/regen_mutant_patches.py` 依同一變異語意重寫；新測試 `ruler_v3/tests_v3/test_v3_p8.py`（151 格：每個 patch 在現行樹上 `patch --dry-run` 成功）。
- 結果：149 個變異（MU01–MU135＋變體；MU48b 與 MU48 內容相同不重跑）**全被殺，存活 0**。學校 85 個（乾淨樹對照 25 個失敗格全在乾淨樹通過）；本機 64 個（對照 21 個 ID 全過；V2-S1 在本機乾淨樹對照（jobs 2 並行）失敗，故不當殺手（套件 #2 單獨執行時 V2-S1 通過）；唯一例外 V2-S4[controller_isolation] 在對照時因主機干擾失敗，涉及 MU75，MU75 重跑改被 [seccomp_scoring] 殺死且該格在乾淨樹通過）。
### 3.2 v3 專屬變異（P8-3）
- 94 個變異（P2 的 44、P3 的 7、P4 的 26、P5 的 17）。兩處過時的 pattern 已修（M04 因 R7b 新增第二個 `Ns` 而匹配 2 次，H14 因 `road_table` 簽名多了 `track.ds`）。
- 學校 4 路 80 個被殺；M04 被殺；H 系列 11 個在學校（刪除了需測試組資料的 7 個測試）存活，改在本機用完整測試重跑 → 全被殺（連同 H14）；M40 存活。
- **M40 為等價變異**（P2 報告 `reports/ruler-v3/v3_mutation_p2.md` 的論證：`sumFyb` 從 +0.0 起算，`0.0 + (−0.0) = +0.0`，故 `ty` 的守衛條件在此路徑不可能影響位元；含 fuzz；這是論證，非窮舉證明）。
- T-10：新增變異 94 ≥ 25，殺死 93（99%），存活 1 已證等價並登記。

## 4. G-CAL
### 4.1 (a) 繼承容差（P8-5）
`scripts/v3/gcal_probe.py` 以行程內外掛記錄每個通過斷言的左右值，`gcal_analyze.py` 算餘裕＝容許值／誤差；v3 flat 的 220 條列印量測行與 v2 `results_v2/gcal/raw/clean_nt1.txt` **逐行相同**（只多一行 v2.1 新增的 V2-T1b[simulator_cutoff]）。

| 常數 | 類 | 最大 E | 現值 | 餘裕 | k | 判定 |
|---|---|---|---|---|---|---|
| TOL-T1 | B | 6.58e-13 | 1e-9 | 1.5e3 | 10 | 通過 |
| TOL-T2A | C | 4.10e-4 | 2e-3 | 4.87 | 4 | 通過 |
| TOL-T2B | B | 5.53e-8 | 1e-6 | 18.1 | 10 | 通過 |
| TOL-T3 | B | 0 | 1e-7 | ∞ | 10 | 通過 |
| TOL-T3C（V2-T3c 5 組）| C | 1.20e-3（列印行）| 5e-3 | 4.2 | 4 | 通過（探針未解析此斷言型態，以列印行確認，與 v2 相同）|
| TOL-T3C（V2-T3e 9 組）| C | 2.546e-3 | 5e-3 | 1.96 | 4 | **v2 r8 已核可的單一例外，值不動**，不放寬 |
| TOL-D-XY／PSI／R | B | 1.19e-12／2.67e-15／3.05e-16 | 1e-10／1e-11／1e-12 | 84／3.8e3／3.3e3 | 10 | 通過 |
| TOL-P2／P4／P5／P6 | B | 4.65e-7／4.26e-14／8.75e-9／1.99e-5 | 1e-5／1e-10／1e-7／2e-4 | 21.5／2.4e3／11.4／10.1 | 10 | 通過（P6 餘裕仍薄，與 v2 同）|
| TOL-M-S | C | v2 的 E=1.10e-2（M5 的 `|Δs|` 列印行 75／75 逐行相同；探針取所有提到該常數的斷言，含 `dn`，最大 2.31e-2）| 5e-2 | 4E＝0.044 ≤ 0.05（v2 口徑）| 4 | 通過（v2 口徑）；**若以探針的 2.31e-2 計，餘裕 2.16 < 4**，口徑差異請作者知道 |
| THR-T3D-UNST | C | +1.10%（列印行）| 2e-2 | — | — | 通過（v2 r7 例外，不校準）|
| 不校準者（TOL-M-L／W／X／HDG、THR-MARGIN）| C | — | — | — | — | 測試通過；不校準 |

TOL-D-AX／V／T 與 THR-T3S-LO 等的斷言型態探針未解析，但對應測試皆通過，且列印行與 v2 相同。**沒有任何一個常數的規則值需要放寬**（除下方 TOL-S-ABS）。規則顯示可再收緊者與 v2 r10 已採用者相同，**不另提案、不套用**。
### 4.2 (b) v3 新容差（P8-6）
V3 測試全過。可解析的實測誤差與餘裕（容許／誤差）：T-12 G2 4.1e3、G3 3.0e3、G4（未夾限）2.4e3（4.3e-16 對 1e-12）、G5 6.5e6、G8 **10.4**（9.6e-8 對 1e-6，最薄）、G9 9.8e3；T-6 W2 9.1e3；T-7 零側向力 2.2e10；T-13 D5b 1.25e8。B3／B4／B5／B6／B7／D5a 的斷言型態探針未解析，以測試通過為準。T-7 的 D18 觀察值（真實輪胎穩態殘差約 2e-5 mg）不是判準。
### 4.3 (c) 牆鐘（P8-7，本機）
`scripts/v3/gcal_walltime.py`（`bench_s5.py` inproc／closed／cold 各 5 次；套件的假 snapshot home，與 V2-S5 相同）。主機 load 約 10–12（他專案），數字偏保守。

| 量 | M（5 次最大）| 規則值 | 現值 | 判定 |
|---|---|---|---|
| 比值（D0 單圈、每步、閉迴路取大）| 2.494 | ceil0.5(1.5M)＝4.0 | 4.0 | 通過 |
| `TOL-S-ABS`（D0／預設 3D 單圈 `Simulator.step`）| 0.337 s | ceil0.1(1.5M)＝**0.6** | **0.5** | **紅**：規則值 > 現值，不放寬，交 §T.0.6。測試本身仍通過（0.34 ≤ 0.5）。成因：預設參數在 測試組賽道之一（B 級）是 3D＋車體動態，比 flat 慢約 1.24 倍 |
| `TOL-S-CL`（閉迴路 W）| 4.21 s | 10 | 10 | 通過 |
| `TOL-S-COLD` | 3.41 s | 10 | 20 | 通過（還能收到 10，不套用）|
（第一次 5 次量測因未使用假 home 而掃了真實家目錄，W 約 64 s，已作廢，檔名 `l7_walltime_realhome_invalid.out`，原因是我的腳本，不是 v3 尺。）

## 5. P8-8 D5：3D 單圈計時與測試預算（只報告）
2 圈完整模擬（含參考控制器）中位數 5 次：austin 0.789 s（flat 0.640，×1.23）、silverstone 0.757（0.644，×1.18）、zandvoort 0.650（0.533，×1.22）、測試組賽道之一 0.739（0.594，×1.24）。全套測試牆鐘 2391–3128 s（40–52 分）；tests_v3 另約 2.5 分；變異測試不在預算內。
## 6. P8-9 H3
v3 參考控制器、預設參數對 `dyn_body=False`：austin 5.4e-7、silverstone 2.9e-6、zandvoort 5.0e-6、brandshatch 0（C 級 flat）；全部 < 0.3%，**成立**。與 B8 報告（≤ 0.005%）一致。

## 7. 未做與原因
- （修正輪已補做，見第 9 節）P8-10 重量級繼承掃描（THR-SIG 8232 份產物誤報掃描、V2-R12(e) 4 條賽道完整耐打評分 CPU、TOL-R-EPS 6 圈重複、THR-LAP 重算）：未做；v3 的 `processed.npz`／`raw.csv`（25 條，50 個檔）與 v2 位元組相同（`cmp` 已核），且套件內對應斷言通過；THR-LAP-LO/HI 在 v3 由 T-11 取代並於 P6 斷言。
- P8-11 階梯與 Phase 1′：未做（待作者核可假設門檻與是否要做）。

## 8. P9 作者簽核清單（修正輪重整；舊 12 項已併入下列分類）

### (a) 作者必須決定的事（每項附建議）
1. **G1-APPROVED 文字**：`scripts/freeze_ruler_v3.sh --human-g1-approved "G1-APPROVED YYYY-MM-DD <至少 10 字您自己的話>"`。建議：簽核前先看第 9 節與本節 (a)(c)。
2. **`TOL-S-ABS`（現值 0.5 s）**：P8 主輪在 load 10–12 下規則值 0.6 為紅；修正輪依事前登錄在 load 1.87 單次量得 M = 0.2841 ≤ 0.3333，**判過、紅燈解除**（第 9.4 節）。建議：確認解除、值維持 0.5；(b)-5 的 sandbox 帳號重測仍作為凍結前的最後確認。
3. **`TOL-M-S` 兩種口徑**（v2 口徑 E=1.10e-2，4E=0.044 ≤ 0.05；探針口徑 2.31e-2，餘裕 2.16 < 4）。建議：沿用 v2 口徑（與 v2 r10 一致），不動值。
4. **`TOL-T3C` 對 V2-T3e 的 v2 例外延用**（餘裕 1.96，r8 已核可）。建議：延用，值不動。
5. **D5 測試預算**：全套 40–52 分 ≤ 90 分；3D 單圈約 flat 的 1.2 倍。建議：維持 90 分鐘。
6. **D11 結構效應階梯與 Phase 1′**：是否做、假設門檻是否封存。建議：本次凍結不做，列為後續研究。
7. **D18／G6 的 T-7**：門檻不變，真實輪胎穩態殘差 2e-5 mg 只是觀察值，不當判準。建議：確認。
8. **D17 methods_v2 共用**：已決定共用。建議：確認不是遺漏。
9. **D19 環境指紋**：位元相同宣告只對記錄環境（本機 CPU）；`RULER_V3.sha256` 的環境清單只記本機。建議：確認。
10. **`TOL-S-COLD` 可收緊到 10（規則值），其餘繼承 v2 r10／r12 值**：P8 未套用任何新收緊。建議：不套用（收緊需要核可且會改雜湊，益處小）。
11. **V2-S4 主機相依性**（共用主機上 foreign writers／systemd scope 使該格不穩）。建議：凍結後的全套重跑在 sandbox 帳號安靜時段執行（見 (b)-4），接受此格的主機相依性並記錄。
12. **THR-SIG 餘裕 0.011**：修正輪 8232 份誤報掃描零誤報，與 v2 逐筆相同（最高 NCC 0.73898），餘裕與 v2 同樣很薄；不得放寬 `THR-SIG`。建議：照 v2 r8 判通過；正式凍結後若新增非測試賽道須重跑。

### (a+) 第二輪審查補列（待作者知悉／核可）
13. **測試組賽道上的參考控制器自檢作為例外**：TOL-R-EPS 與 V2-R12(e) 依 v2 協定（`docs/SDD_v2.md` 第 228、1079 行）原本規定在測試組賽道上跑；本輪已補做並通過，但逐賽道值只留本機 `.scratch/fix/`，不進 git，report 只列 max E 與總 CPU-h。請核可此例外。
14. **`TOL-S-ABS` 紅燈後依事前登錄單次重量**：原紅燈出現在 load 10–12；依事前登錄在 load 1.87 單次重量得 M=0.2841，通過，值不動（0.5 s）。請知悉此為紅燈後的重量，非原主輪結果。
15. **`THR-SIG` 餘裕 0.011 很薄**：8232 份誤報掃描零誤報，但餘裕與 v2 同樣很薄；不得放寬。請知悉。

### (b) 簽核後的凍結步驟（不需決定；簽核後由作者依序執行）
1. 產生 `RULER_V3.sha256`：`scripts/freeze_ruler_v3.sh --human-g1-approved "<(a)-1 的文字>"`（腳本會寫 `report/freeze_record_v3.txt` 並自檢）。
2. 同步 `docs/v3_thresholds.json` 的 T-9 為「zandvoort、silverstone 兩條都必須通過」（目前仍是舊式 `min_converged: v2_teacher_converged − 2`、`of: 17`）。
3. 更新 `docs/V3_S0.sha256` 中 `docs/sdd_v3_draft.md` 的雜湊（T-9 改動後文字已變）。
4. 在**最終樹的 `git archive`** 上完整重跑 531 格與兩組變異集（v3 專屬、v2 變異集）：v2 是用 `paddock` 帳號跑的（`id paddock` 確認帳號存在，uid 1001）。需要切帳號或 sudo 的步驟，由您在終端機執行（我不會嘗試取得權限），形如：
   - `! mkdir -p /tmp/v3final && git -C <REPO>/worktrees/v3-impl archive HEAD | tar -x -C /tmp/v3final && chmod -R a+rX /tmp/v3final`
   - `! sudo -u <sandbox-user> -H bash -lc 'cd /tmp/v3final && NUMBA_NUM_THREADS=1 <REPO>/.venv/bin/python -I -B -m pytest -q ruler_v3/tests'`（venv 路徑與可讀性以實際為準）
   - 變異集同帳號執行 `scripts/v3/run_mutants.py`、`scripts/v3/run_mutants_v2set.py`（參數見各腳本檔頭與 `scripts/v3/p8_local*.sh`）。
   測試組資料只留在本機／sandbox 帳號可讀處，不上遠端機器。
5. 在同一個 sandbox 帳號安靜時段重測 `TOL-S-*` 四個牆鐘量（`scripts/v3/gcal_walltime.py`，規則同 SDD_v2 §T.0.9），結果提案給您，不自行放寬。
6. 凍結後 `scripts/check_ruler_v3.sh` 與 `scripts/check_ruler_v2.sh`（`RULER OK 8e99db80…c7440`）皆應通過；記入進度檔。

### (c) 需要作者確認的尺內範圍
**R10 新測試格 `test_V2_R10_waiver_script_never_touches_v2_paths`**（P8 triage 為 `scripts/grant_eval_waiver.sh` 新增的測試格，使 V2-R10 由 1 格變 2 格，`collect_manifest.json` 總數 530 → 531）：它會進入 v3 雜湊範圍。請確認把它納入尺。同屬會進入雜湊範圍的本次修改：`ruler_v3/tests/collect_manifest.json`、17 個重寫的 mutant patch、`ruler_v3/tests_v3/test_v3_p8.py`。

## 9. 修正輪（紅方審查後補做；判準 `reports/ruler-v3/v3_p8_fix_criteria.md`、`reports/ruler-v3/v3_p8_tol_s_abs_prereg.md`，皆開跑前 commit）
測試組圈速與成績不讀不評；原始輸出只在被排除的 `.scratch/fix/`，進 git 的只有導出量（`results_v3/p8_fix/`）。每階段 `check_ruler_v2.sh` 皆 `RULER OK 8e99db80…c7440`。本機負載約 4–6（他專案）。

### 9.1 F1 TOL-R-EPS（補做）
`--method reference --practice 4`（6 圈）於 4 條測試賽道：max E = 0.03094 s ≤ 0.05 s，通過，登錄值 0.05 不動。逐賽道值存於本機 .scratch/fix/，不進 git（測試組隔離）；摘要見 `results_v3/p8_fix/tol_r_eps_summary.json`。
### 9.2 F2 V2-R12(e)（補做）
`--offmodel --disturb 0 --workers 4`，4 條 × 280 run：總 offmodel CPU = 0.575 CPU 小時 < 3，通過。逐賽道值存於本機 .scratch/fix/，不進 git（測試組隔離）；摘要見 `results_v3/p8_fix/r12e_summary.json`。
### 9.3 F3 THR-SIG 8232 份誤報掃描（實際跑，非豁免）
21 條非測試賽道 × 7 變形 × 7 表示 × 種子 1–8 = 8232 份，`scripts/v3/gcal_f4_scan.py`（4 程序，牆鐘 52 s，約 0.05 CPU-h，遠低於 3）。**命中 0 次：通過**；最高 NCC = 0.73898（sakhir、ds10、種子 3、kap_s），餘裕 0.01102；**8232 筆與 v2 `f4_fp_seeds1-8.json` 逐筆完全相同**（符合預期：raw.csv 位元組相同，`sigscan.py` 與 v2 diff 為空）。證據：`results_v3/p8_fix/f4_scan_summary.json`。
### 9.4 F4 TOL-S-ABS（選項 A）
依事前登錄（`reports/ruler-v3/v3_p8_tol_s_abs_prereg.md`，commit 01765d85）：2026-10-30 15:48 主機 1 分鐘 load = 1.87 < 2，條件成立，立即以原腳本 `gcal_walltime.py`、同一設定量**一次**（5 次重複；`scripts/v3/tol_s_abs_once.sh` 代為等待與觸發；每次重複的 load 記在輸出，量測期間因自身負載升至 2.9，依登錄不重量）。**M = 0.2841 s ≤ 0.3333 → 判過**（1.5M = 0.426，規則值 ceil0.1 = **0.5** ≤ 現值 0.5；餘裕 1.76×）。`TOL-S-ABS` 紅燈解除，值不動。附記（不改變 P8-7 對它們的判定）：比值 M = 2.326（規則 3.5 ≤ 4.0）、CL M = 2.667（規則 5 ≤ 10）、COLD M = 2.213（規則 10 ≤ 20）；皆為規則值低於現值，不套用收緊。證據：`results_v3/p8_fix/tol_s_abs_once.json`。
### 9.5 F5 洩漏檢查
`results_v3/mutation_v2set_local/`（含 `_mu75`）已追蹤 277 檔，程式判斷：**有**——8 個檔（皆在 `raw/`：MU56、MU56b、MU60、MU61、MU62、MU64、MU68、MU68b 的 .txt）含以測試組賽道為列、帶小數數值欄的表列（疑似排行榜／成績表）；無以 `lap…`/`score` 為名的數值欄位。已 `git rm --cached` 這 8 檔（檔留磁碟），並把路徑加進共用 `.git/info/exclude`。**注意：這些檔的內容仍在先前 commit 的歷史中**；若要連歷史一起清，需改寫歷史（會動到 commit hash，未做，交作者決定）。
### 9.6 F6／F7
`scripts/v3/regen_mutant_patches.py` 檔頭「18」→「17」（實際 17 個）；`v3_p8_criteria.md` 末尾追加勘誤（P8-10 的「時間允許時」比 SDD 原文寬，屬口徑漂移，本輪已補做）。
