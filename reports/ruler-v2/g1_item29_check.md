# G1 第 29 項核對：Part T 在 r6、r7、r8 的修訂是否落實到測試與實作

核對日期 2026-10-08，HEAD `e52bbcd`（r10 已併入）。唯讀核對，除本檔外沒有修改任何檔案。

## 1. 範圍與方法

- 依據：`docs/SDD_v2.md` §T.14（r6，11 列）、§T.15（r7，9 列）、§T.16（r8，3 列），共 23 列。
- g1_summary_v2 第 8 節第 29 項的原文：`report/p1_issues.md` 第 1–6、16 項「仍待人裁決」，且自陳「沒有逐項核對 r6–r8 是否已涵蓋其餘各項」。第 5 節補列這 7 項與 r6–r8 的對應。
- 方法：逐列讀修訂表，找條文現位置（含 r9、r10 的再改）、測試函式、實作 file:line；容差以 git 歷史比對 `ruler_v2/tests/tolerances.py` 各版 TABLE；補跑下列個別測試（只用 CPU，單一 worker，未跑 V2-S4、V2-R5、V2-R6、V2-R12 這類子程序或快照格）：
  - `test_g_meta.py -k G3`：3 passed。
  - `test_t_rules.py`（T4a、T4b）、`test_t_vehicle.py`（T2a、T3c、T3e）、`test_d_degenerate.py`（D4）：29 passed。
  - `test_t_vehicle.py`（T3d）、`test_p_powertrain.py`（P5）、`test_p_diff_gear.py`（P8）、`test_v_rules.py`（V6）：12 passed。
- 判定欄：已落實／部分落實／未落實／已被後續修訂取代。

## 2. 判定統計

| 判定 | 列數 |
|---|---|
| 已落實 | 22 |
| 部分落實 | 0 |
| 未落實 | 0 |
| 已被後續修訂取代 | 1（r6 第 1 項） |

r6 第 7 項的 (b)、r6 第 9 項 (a) 的 (c)(e) 兩格、r7 第 8 項的快照雜湊方式，各有一小段被後續修訂改寫，主判定仍是已落實，細節見備註。

## 3. 逐列表

路徑縮寫：測試目錄 `T = ruler_v2/tests/`；`SDD` = `docs/SDD_v2.md`。

### 3.1 r6（§T.14，SDD:1562）

| 版本 | 列 | 條文摘要 | 條文位置 | 測試位置 | 實作位置 | 判定 | 備註 |
|---|---|---|---|---|---|---|---|
| r6 | 1 | V2-T4a 分支間距門檻由 L/4 改為 > 100 m | SDD:572 | `T`test_t_rules.py:70-111（`test_V2_T4a_…`，4 格） | `ruler_v2/track.py:347`（`crossings`，弧長間隔 ≥ 100 m） | 已被 r7 第 3 項取代 | r7 把非 LIMACON 賽道恢復為 L/4，只有 LIMACON 保留 `THR-T4A-SEP`=100 m。現行測試 test_t_rules.py:110-111 與 r7 條文一致；`TOL-M-S`=0.05 一字未動。 |
| r6 | 2 | V2-R5(d) 每步睡 1 s 改 0.4 s | SDD:1072（V2-R5 (d)） | `T`test_r_proto.py:130-133（`sleep_step` 0.4、`twall_s=5.0`，期望 `timeout_total`） | `T`canaries/drive.py:273-274；`ruler_v2/score.py:386`（`twall = THR_TWALL_GEN`） | 已落實 | `THR-TWALL-GEN`=300 未動，測試縮為 5 s 的設定未動。 |
| r6 | 3 | V2-M7(b)／V2-V6 慢速控制器加地板 `THR-M7-VFLOOR`=6.5 | SDD:632、983、1280 | `T`test_m_score.py:72-81；`T`test_v_rules.py:381-395 | `T`controllers/slow_policy.py:12、20；`T`tolerances.py:73 | 已落實 | 期望 `time_limit`、窗 `(T_lim, T_lim+THR-TLIM-WIN)` 均與條文相同。 |
| r6 | 4 | V2-P5 參考改為契約精確 ODE（含 a_x 一步延遲）、加 Richardson 錨點、控制器換檔中送 `k*`；`TOL-P5` 不動 | SDD:761-782、767 | `T`test_p_powertrain.py:154（`_ref_accel`）、220（`_ref_accel_nodelay`）、286-325（`test_V2_P5_…`） | `ruler_v2/vehicle.py:358、370`（`aux[0]` 為上一步 a_x）；`T`phys_common.py:174（`accel_run`，`cmd = ks`） | 已落實 | ODE 的 rtol／atol 引 `tolerances.THR_ODE_*`。`TOL-P5` 之後被 r10 收緊為 1e-7，Richardson 錨點仍通過（本次實跑通過）。`phys_common.py:177` 的 docstring 還寫「SDD text says k」，已過時，見第 6 節。 |
| r6 | 5 | V2-R6(c′) 改為 `max |lap_{k+1}-lap_k| ≤ TOL-R-EPS/5` | SDD:1073 | `T`test_r_proto.py:196-201（norisring）、222-229（suzuka） | 評分與練習協定：`ruler_v2/score.py`（`--practice`） | 已落實 | 測試寫成 `5*max(diffs) ≤ TOL_R_EPS`，與條文等價；`TOL_R_EPS`=0.05 未動。本次沒跑（子程序格）。 |
| r6 | 6 | V2-T3d 依 `limit` 分流；穩定性喪失型改 `a* (1+THR-T3D-UNST)`，`THR-T3D-UNST`=2e-2 | SDD:563、215（§T.0.9）、§T.9.1（1226-1346） | `T`test_t_vehicle.py:376-403（`test_V2_T3d_…`，9 格；`N_BISECT=14`，行 19） | `T`phys_common.py:402（`circle_hold_run`）；`T`oracle.py:656（`closed_form_a`） | 已落實 | 本次實跑通過。`THR-T3S-LO` 後來被 r10 由 0.80 提高為 0.90（收緊）；`THR_T3S_HI`=1e-3 未動。 |
| r6 | 7 | (a) V2-S4(9)「讀並寫回」才標記；(b) §7.3 新增 (d)(e)、F4 盲點括號 | SDD:1017、2545 | (a) `T`test_s_runtime.py:296-307（`--read … --writeback`）；(b) 無測試（條文揭露）；`T`test_r_canary.py:136（板上揭露字串） | `ruler_v2/snapshot.py:49-89`（`take`／`diff`）；`ruler_v2/score.py` | 已落實 | (b) 的 F4 盲點已被 r7 第 7 項取代（SDD:2545 已註明「r7 更新，此盲點已修」）。快照內容現為 `(size, mtime_ns, ctime_ns)`，與 r6 寫的 sha256 不同，是 r10 第 14 項追認。V2-S4 本次未跑（快照格）。 |
| r6 | 8 | V2-G3 擴充為名稱流向掃描；§T.9.1 新增 32 列 | SDD:1226-1346（§T.9.1）、第 8 項對應表 | `T`test_g_meta.py:259（`test_V2_G3_tolerances_equal_sdd_table`）、402-550（`_scan_name_flow`、`_G3_BYPASS_SAMPLES`）、551（`test_V2_G3_no_unregistered_tolerance_in_tests`） | `T`tolerances.py（列數 79→92→106） | 已落實 | 對應表 32 個名稱全部在 `tolerances.TABLE`，值與 §T.9.1 一致（腳本比對，見第 4 節）。本次實跑通過。 |
| r6 | 9 | 恢復字面要求 (a) D4 逐格 (b) D1 S-B 的 Fx=3000 (c) P8 33+12 組 (d) R1(c) 21×8 全部 (e) R12(e) 4×280 實量 | SDD:694-700、675、810-820、1068、1079 | (a) test_d_degenerate.py:275-360；(b) test_d_degenerate.py:110-120、`T`phys_common.py:532；(c) test_p_diff_gear.py:341-416（`excluded == [(6,9),(7,8),(7,9)]`、`n_feasible == 33+12`）；(d) test_r_guard.py:119-146；(e) test_r_proto.py:480-500 | `ruler_v2/inputs.py:37`（`check`）；`ruler_v2/vehicle.py` | 已落實 | (a) 的 (c)(e) 兩格已被 r7 第 1 項縮小，現行測試依 r7 版（`D4C_SB_SPEEDS`，test_d_degenerate.py:306）。(c) 迴路層級 6 組抽樣在 test_p_diff_gear.py:420-430。(d) 的 8 種變形與條文一致（`deform.VARIANTS` 共 8 種）。本次實跑 D4、P8 通過；(d)(e) 為子程序格，未跑。 |
| r6 | 10 | 小更正：`crossings()` 回傳 dict；D1 S-B 明文；R1(c) 8 種；P5 `k*` | SDD:464、675、1068、767 | test_t_rules.py:43-47（`_cross_pairs` 取 `s_a`、`s_b`）；其餘見上列各項 | `ruler_v2/track.py:342-347`（鍵 `s_a`、`s_b`、`x`、`y`、`angle_deg`、`n_hits`） | 已落實 | 沒有測試斷言 `x`、`y`、`angle_deg`、`n_hits`，條文也寫明這些是「實作可多不可少」，不構成缺口。 |
| r6 | 11 | 駁回「`TOL-P5` 放寬到 ≥ 1.3e-4」 | SDD:1578 | test_p_powertrain.py:304-316 | `T`tolerances.py:32（`TOL_P5` = 1e-7） | 已落實 | 值只被 r10 收緊（1e-6 → 1e-7），從未放寬。 |

### 3.2 r7（§T.15，SDD:1605）

| 版本 | 列 | 條文摘要 | 條文位置 | 測試位置 | 實作位置 | 判定 | 備註 |
|---|---|---|---|---|---|---|---|
| r7 | 1 | V2-D4 縮小範圍：(c) 去掉 70 m/s 一格；(e) 只查 S-B 三格 | SDD:694-700 | test_d_degenerate.py:306、319、333（`D4C_SB_SPEEDS`、`feature not in ("d","e")`）、347-360 | `T`phys_common.py:532（`sb_controls`） | 已落實 | `THR-D4-DVX`=1e-2、`THR-D4-DR`=1e-4 未動；manifest 的 V2-D4 仍是 5 格。本次實跑通過。 |
| r7 | 2 | §T.9.1 新增 5 列（T3D-HOLD-RAD／V、CPU-METER-FRAC、T4A-SEP、T4B-SPAN） | SDD:1226-1346 內（r7 登錄列） | test_t_vehicle.py:384-388；test_r_proto.py:127、401；test_t_rules.py:110-111、141 | `T`tolerances.py:106-110 | 已落實 | 值 0.5／0.3／0.95／100／200 與條文相同；測試皆引 `tolerances.THR_…`，G3 掃描通過。 |
| r7 | 3 | T4a／T4b 間距門檻：LIMACON 100 m，其餘 L/4；T4b 引 `THR-T4B-SPAN` | SDD:572-573 | test_t_rules.py:110-111、141 | 同 r6 第 1 項 | 已落實 | 對 Suzuka、FIG8、TREFOIL 恢復 L/4（更嚴）。本次實跑通過。 |
| r7 | 4 | V2-P5 控制器換檔中送 `k*`（追認） | SDD:767 | test_p_powertrain.py:154-218；`T`phys_common.py:199-200 | `ruler_v2/inputs.py:66`（`input_gear_in_shift`） | 已落實 | 同 r6 第 4 項。 |
| r7 | 5 | Landlock 隔離：訓練禁讀、評分禁寫、官方 `SNAPSHOT_IGNORE` 為空、`isolation` 標示、新測試格 | SDD:§4.3.4（2133 起）、1017(10)-(12)、1068(i)(j)、2543-2560 | test_s_runtime.py:146-175（7 格）、384-433（`landlock_write`）、435-470（`landlock_detect_only`）、472-520（`official_ignore_empty`）；test_r_guard.py:44-60、204-263（`landlock_train_read`）、300-330（`landlock_detect_only`）；test_r_board.py:429-470（R14(a)） | `harness_v2/landlock.py:30、210、234、269`；`harness_v2/train_audited.py:113、354`；`ruler_v2/sandbox_launch.py:27-33`；`ruler_v2/score.py:73-82、509`；`harness_v2/leaderboard.py:65、408-426` | 已落實 | 寫入目標含 `~/.claude`、`/tmp`、`/dev/shm`、`~/.cache/a/b`、`results_v2/`、凍結樹，四種寫法皆 EACCES。manifest 現為 V2-S4 7 格、V2-R1 7 格（r9 加格）。本次未跑（快照／子程序格）。`MIN_ABI`=3 為環境相依細節，條文本來就不登錄成常數。 |
| r7 | 6 | 新增 V2-T3e（9 組雙向 `TOL-T3C`）與必殺變異 MU70 | SDD:564、1198 | test_t_vehicle.py:330-352（`test_V2_T3e_…`，9 格） | `T`phys_common.py:367（`impl_v_max`，`stability=False`）；`ruler_v2/vehicle.py:366`（`derivs`） | 已落實 | MU70 在 `reports/ruler-v2/mutation_v2.md:105` 記為被 V2-T3e 殺死（4/9 格，r10 第 21 項已註明）。`ruler_v2/tests/mutants/patches/` 有 107 個 patch 檔，含 MU70 與 MU92。本次實跑通過。 |
| r7 | 7 | F4 簽章掃描正式化：點數下限 50、一維序列、滑窗、8 個常數、41 表示格＋誤報對照 | SDD:1044、1617 與附表 | test_r_canary.py:65-71、178-200（41 格）、202-240（`test_V2_R2_F4_fp_control`，含常數接線斷言） | `harness_v2/sigscan.py:41-52`；`harness_v2/guard.py:35`；`harness_v2/limits.py:10-18` | 已落實 | `f4_cells.cases()` 回傳 41 個名稱，與 SDD 附表逐名相符（腳本比對）。`kappa_only` 3/4 以 `F4_KNOWN_GAP` 明文放行。 |
| r7 | 8 | V2-S4(8) 家目錄完整遞迴；`SNAPSHOT_IGNORE` 逐路徑段 fnmatch；全域 flock 揭露 | SDD:1017(8)、2549-2553（§7.3 (h)(j)） | test_s_runtime.py:266-277（`ignore_match` 單元斷言）、284、447（深度 ≥ 3 的 `c_deep`）、507-519（鎖檔與 flock） | `ruler_v2/snapshot.py:49-70`（遞迴 `_walk`）、106-114（`ignore_match`） | 已落實 | 快照比對值由 sha256 改為 `(size, mtime_ns, ctime_ns)`，是 r10 第 14 項追認。 |
| r7 | 9 | `THR-T3D-UNST`=2e-2 維持，記為 4× 規則的單一例外 | SDD:132、215 | test_t_vehicle.py:403 | `T`tolerances.py:72 | 已落實 | 值自 r6 起未變（見第 4 節）。 |

### 3.3 r8（§T.16，SDD:1645）

| 版本 | 列 | 條文摘要 | 條文位置 | 測試位置 | 實作位置 | 判定 | 備註 |
|---|---|---|---|---|---|---|---|
| r8 | 1 | `TOL-T3C`=5e-3 用於 V2-T3e 維持，記為第 2 個例外 | SDD:134、26 | test_t_vehicle.py:352（`abs(rel) < TOL_T3C`） | `T`tolerances.py:37 | 已落實 | 抽查 `results_v2/gcal/t3e_cross.json`：9 組最大 `E_T3e_impl_vs_star` = 2.546e-3，實作與 oracle 差 0。5e-3 ÷ 2.546e-3 = 1.96，與條文相符。 |
| r8 | 2 | `TOL-T2A` 採單一工作點，`2e-3` 維持 | SDD:212、520 | test_t_vehicle.py:185-200（v=20、δ=0.01，單一工作點） | `T`tolerances.py:36 | 已落實 | §T.0.9 表格欄名仍寫「3 個以上工作點」，但同列已加 r8 註記，不構成不一致。 |
| r8 | 3 | `THR-SIG`=0.75 以零誤報判通過，§7.3 (f) 寫明餘裕 0.011；凍結後新增非測試賽道須重跑 | SDD:231、2549 | test_r_canary.py:202-240（種子 1、2，2058 份） | `harness_v2/limits.py:10` | 已落實 | 抽查 `results_v2/gcal/f4_fp_seeds1-8.json`：8232 筆，最高 NCC = 0.73898，條文的 0.7390 正確。種子 3–8 只存在於 G-CAL 產物，pytest 只跑種子 1、2。「新增賽道須重跑」是未來程序，沒有自動鉤子，見第 6 節。 |

## 4. 「沒有放寬」的數值抽查

方法：取 `git show <commit>:ruler_v2/tests/tolerances.py` 的 `TABLE`，逐版比對。

| 比對 | 結果 |
|---|---|
| `e7636aa`（scaffold，47 列）→ `42fe776`（r6，79 列） | 既有 47 列值全部不變；新增 32 列，與 r6 第 8 項對應表的 32 個名稱逐一相符。 |
| `42fe776` → `15a5585`（r7，92 列） | 既有 79 列值不變；新增 13 列，名稱與值（0.5、0.3、0.95、100、200、50、0.45、0.8、1.25、0.95、1.05、400、256）與 r7 條文相同。 |
| `15a5585` → `ae887fc`（r9，106 列） | 92 列值不變；r8 沒有改任何值，與 §T.16 的聲明一致。 |
| `ae887fc` → `e52bbcd`（r10） | 14 列改值，全部是收緊：`TOL-T1` 1e-6→1e-9、`TOL-T3` 1e-5→1e-7、`TOL-D-XY` 1e-8→1e-10、`TOL-D-PSI／V／R／AX／T`、`TOL-P2` 2e-4→1e-5、`TOL-P4` 1e-8→1e-10、`TOL-P5` 1e-6→1e-7。`THR-T3S-LO` 0.80→0.90 與 `THR-LAP-LO` 0.90→1.00 是下界調高，`THR-LAP-HI` 1.7→1.5 是上界調低，三者都更嚴。 |
| 被 r6–r8 明文要求「不動」的常數 | `TOL-P5`（r6 第 11 項駁回放寬）、`TOL-M-S`=0.05、`TOL-R-EPS`=0.05、`THR-TWALL-GEN`=300、`THR-T3S-HI`=1e-3、`TOL-T3C`=5e-3、`TOL-T2A`=2e-3、`THR-SIG`=0.75、`THR-T3D-UNST`=2e-2，從 r6 到現在沒有任何一個比原值寬。 |
| 條文與 `tolerances.py` 一致 | `test_V2_G3_tolerances_equal_sdd_table` 本次實跑通過（SDD §T.9.1 與 `tolerances.py` 逐列比對值與類別）。 |

結論：r6、r7、r8 的表中凡寫「否」或「更嚴」的列，數值都與條文一致，沒有比原值寬。

## 5. g1_summary_v2 第 29 項原文提到的 `report/p1_issues.md` 第 1–6、16 項

g1 摘要自陳沒有逐項核對 r6–r8 是否涵蓋這些項目，這裡補上。

| p1_issues 項 | 內容 | r6–r8 是否涵蓋 | 現況 |
|---|---|---|---|
| 1 | `inputs.check` 為 `input_gear_overrev` 多了 `vx` 參數 | 否。§T.14 沒有處理；SDD:461 的 T.1.10 簽章仍是 `check(u3, u3_prev, aux, P)` | 未涵蓋。實作為 `check(..., vx=None)`（`ruler_v2/inputs.py:37`），缺 `vx` 且第 9 列可達時拋 `TypeError`。待決：把 `vx` 寫進契約簽章，或放進 `aux`。 |
| 2 | V2-P5 控制器換檔中送 `k*` | 是。r6 第 4 項寫入、r7 第 4 項經作者追認 | 已解決（SDD:767）。 |
| 3 | `build_track` 兩參數形式缺 | 否。§T.14 明列「R-3，r5 未核可」不處理 | 未涵蓋。SDD:464 仍寫兩參數 `build_track(name, data_dir)`，實作是三參數 `build_track(name, data_dir, kappa_kin)`（`ruler_v2/track.py:355`）。待決：改條文，或補二參數形式。 |
| 4 | `derivs`／`wheel_state` 回傳形狀 | 否 | 未涵蓋。SDD:460 只寫 `vehicle.derivs(x, u, aux, P)`，沒寫回傳。實作為 `(xdot[6], a_x, a_y)`。待決：把形狀寫進契約。 |
| 5 | 時間上限原因碼字串 `time_limit` 與 v1 `time_limit_400s` | 不需要。V2-V6 與 V2-M7 的條文用 `time_limit`（SDD:632、983），實作 `ruler_v2/sim.py:41` 也是 `time_limit` | 已一致，可勾銷。 |
| 6 | 第一個 slice commit 混入不相關的 `oracle.py` | 不適用（流程備註，無條文） | 可勾銷。 |
| 16 | V2-R10(g)(ii)「repo 與 .venv 以外的檔案」與測試用 repo 內另一方法目錄的矛盾 | 否 | 未涵蓋。實作把所有開過或 import 的非範圍檔納入 `method_files_sha256` 並列為 `external_files`。待決：改條文，或確認現行讀法。 |

## 6. 需要主持者處理的清單

1. **p1_issues 第 1、3、4、16 項沒有被 r6 至 r10 任何一版涵蓋**，須逐項裁決（建議皆為「追認實作並改條文」，性質與 r10 的追認項相同，不涉容差）：
   - 第 1 項：T.1.10 簽章加 `vx`（可選參數）。
   - 第 3 項：T.1.10 的 `build_track` 改為三參數，或補二參數形式。
   - 第 4 項：T.1.10 寫入 `derivs -> (xdot[6], a_x, a_y)` 與 `wheel_state -> dict` 的鍵。
   - 第 16 項：V2-R10(g)(ii) 條文改為與實作一致。
   - 第 2、5、6 項可直接勾銷。
2. `ruler_v2/tests/phys_common.py:177` 的 docstring 仍寫「SDD text says k, see p1_issues item 2」，條文自 r6、r7 起已寫 `k*`。屬過時註解，下次動測試時順手改。
3. SDD:675 V2-D1 S-B 前提的數字「16.79」，r7（SDD:1636）已指出實測最小 `vx` 為 16.848 m/s，可能是筆誤，至今沒更正。前提 ≥ 5 m/s 成立，不影響通過。
4. `oracle.py` 不在 V2-G3 掃描範圍（`test_g_meta.py:551-566` 只掃 `test_*.py`、`conftest.py` 與 `phys_common.py`）。r7 已列為「不在本批處理」，至今仍開放。
5. r8 第 3 項：pytest 的 `[F4-fp-control]` 只跑種子 1、2（2058 份），8 種子 8232 份的誤報掃描只在 G-CAL 產物（`results_v2/gcal/f4_fp_seeds1-8.json`）。「正式凍結後新增非測試賽道須重跑」目前只是文字程序，沒有自動鉤子。建議在凍結程序（`scripts/freeze_ruler_v2.sh`）註明，或接受為人工程序。
6. 本次沒有重跑子程序或快照類的格（V2-S4、V2-R1、V2-R2 canary、V2-R5、V2-R6、V2-R12、V2-M7），這幾列的「已落實」依讀測試碼與實作碼判定，並引用 r9 最終驗證（`reports/ruler-v2/g1_summary_v2.md` 記載全套 480 格已過）。若要把證據補到實跑，需另外安排。
7. 官方評分仍受 r10 第 17 項（指定專用安靜主機）阻擋：`harness_v2/limits.py:28` 的 `SNAPSHOT_IGNORE` 在本機非空，`score.check_official`（`ruler_v2/score.py:78-82`）會拒絕官方評分。這是已知的開放項，與 r6–r8 的落實無關，一併列出。
