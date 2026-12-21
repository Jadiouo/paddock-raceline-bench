# decisions_v2

## P0 參數凍結 (SDD §5.4C, tag `p0-params-frozen`)

日期：2026-10-06。這**不是**尺的凍結（尺在 G1 才凍結）。此後 `params_v2/` 與 `data_v2/` 只有人能授權改動；G1 前若有變動，依 §5.4C／§8.3 重做 §5.4A、重算候選雜湊、重跑 P1、G-CAL、P1b、§5.4B。

### P0 摘要

1. **參數定案。** `params_v2/gt3.yaml`、`disturbance.yaml`、`offmodel.yaml`、`SOURCES.md` 完成，紅方（獨立核對）Audit 表已附於 SOURCES.md（v2 Audit 與 v1 Audit 並列）。SOURCES lint：`SOURCES LINT OK params=49 SOURCED=4 DERIVED=0 ESTIMATE=9 DERIVED-from-ESTIMATE=3 INHERITED=30 DESIGN=3`；§5.4A 算術：`PARAMS-ARITH OK`。49 個鍵：30 個沿用 v1（位元相同）、19 個新增。
   - **唯一的數值變更：`k_pwr` 0.185 -> 0.155。** 理由：紅方核對發現 Porsche 911 GT3 R 的「鎖定值 37% 驅動」已包含預載 F_pre，原值 0.185 重複計入預載（在 F_r = 10 kN 時總鎖定 2*lambda/F_r = 0.43、2 kN 時 0.67）。重新推導 2*(k_pwr*10000 + 300)/10000 = 0.37 -> k_pwr = 0.155，狀態改為 DERIVED-from-ESTIMATE。不是為了圈速調整。
2. **賽道 25 條完成。** TUMFTM racetrack-database commit `e59595d1f3573b30d1ded6a08984935b957688e0`；`scripts/p0_tracks.py` 兩次重建 75/75 檔案位元相同；suzuka、monza 的 raw.csv／processed.npz／meta.json 與 v1 位元相同。細節：`reports/ruler-v2/p0_tracks.md`。
3. **§T.0.6 測試異議已裁決並套用（r4）。** `report/p0_objections.md` 的 5 項建議經作者 2026-10-06 核可（「同意繼續做。」），SDD 修訂為 r4（§T.12）；`p0_tracks.py` 結果 `P0 TRACKS PASS`。

### r4 重生紀錄（SDD §T.12、§5.4C）

依作者核可的 §T.0.6 修訂重生：2026-10-06，作者核可 5 項 Part T 修訂（原話：「同意繼續做。」），`ruler_v2/track.py` 的 `clean_curvature` 依 §T.5.6 步驟 6（遮罩擴張、遮罩內單一符號、淨轉角保留）重寫並重跑 `scripts/p0_tracks.py`。

- `processed.npz`、`meta.json`、`raw.csv` 25 條位元不變（此清單內其雜湊與舊版逐字相同）。
- 下列 7 個 `curvature_clean.npz` 改變（遮罩位置與樣本數不變，遮罩內數值因淨轉角保留而改變；另 18 條 `kappa_clean == kappa` 不變）。舊雜湊 -> 新雜湊：

```
data_v2/tracks/melbourne/curvature_clean.npz
  38272aeb5f57f32a78e533c53d090c96634440c3471164a1b40fdfb8f6f7ecaf
  -> b6c63335952e7e11162287fddf7aa8e0d1378bc8bb78c5520a71b51362d44115
data_v2/tracks/mexicocity/curvature_clean.npz
  8115ef60b30cc1d7cef1698bf72ee768093093dfe7a9f6eb9b6d57536b0f2b42
  -> 1016f5c1462b2122f5c8c5fdcabd9d86e9292b3b77912bd4657183cf412c9220
data_v2/tracks/shanghai/curvature_clean.npz
  89ab1010995288129e8bb3a740abc273509f38855fccd3021e8b4baa5a258c15
  -> 819ab9283d030c88c7a76c83cb2ce9c736a83ce246627f30195828fc7331a72d
data_v2/tracks/sochi/curvature_clean.npz
  cdd2adf1cec7475558897a550ac58bd131fb8eaade63ec4402a934868a4d18e7
  -> 576fd0e1d203a6a05fdfe1ae086d8436dce2ac092a00545e4adbcb12a2f07966
data_v2/tracks/spa/curvature_clean.npz
  634e8ae4aab0fbc4556d555935d7d67137ec009167ca25c0dbda7aabbfdfe588
  -> 27ff706738c2915955f6bac23bc02661cfe3e7391144fb8e8cd65830bd7ebee4
data_v2/tracks/spielberg/curvature_clean.npz
  e80f2778275493ba6cc8442d5c3e8a1ea7e1f15d706c1caff22077f42580a017
  -> cdd4db9388c1ea2267b8af9307634143a4553f8e7c6713386bc303d226436886
data_v2/tracks/yasmarina/curvature_clean.npz
  ca796aa54c26158494ace2f34519253ce5dc92ff7bbc9ff9b6e29ec6ff8361d6
  -> c897df50a3cd425ce6a6486d0e9d7d5d83bb09e742b5ff02bdf0ce26db16664d
```

- 兩次重跑位元相同（75/75）；本次無任何下游成果被作廢（G-CAL、P1b 尚未跑）。
- 標籤：`p0-params-frozen` 保留不動（舊的、指向 r3 前的狀態）；新增 `p0-frozen-r4` 標示本清單。

### r5 修訂紀錄（SDD §T.13、§13.7；§T.0.6 第二批）

2026-10-06，作者裁決 `report/p1_objections.md`（第 1–6 項）與 `report/p1_issues.md`（第 7–18 項）列出的 9 項修訂，原話：「全部採用建議 (Recommended)」；選項說明為「9 項照異議書的建議修訂 Part T（r5）並記入 §13；T3c 採用『補進力矩、重寫閉式』的 A 案」。

9 項：(1) V2-D1 的 S-A 改為 S-A′；(2) `k_T3` 改頂檔 N＋`F ≤ 0.9·F_eng` 前提；(3) V2-T3c A 案（補入前輪橫擺力矩等項、重寫閉式；輪胎極限型 5 組雙向 5e-3，穩定性喪失型 4 組單向上界；**縮小範圍，容差不放寬**）；(4) V2-P11 分層取樣；(5) `root` 的 `options={'xtol': 1e-13}`；(6) I1 夾限說明、可行性條件 `F ≤ 2·min(l)(1−1e-6)`、凍結 `aux` 的定義註記；(7) 曲率簽章加 15 m 座標前平滑（不同賽道最大 NCC 0.503、變形副本最小 0.985，24/24 擋下、24/24 無誤報）；(8) `limits.SNAPSHOT_IGNORE`（**已揭露的偵測漏洞**，列入 §7.3；清單須印在報告、`~/.cache` 不得忽略）；(9) p1_issues 的格式矛盾一律照實作的一致寫法。

沒有放寬任何容差；既有 `TOL-*`／`THR-*` 的值一律未動。§T.9.1 新增三個定義型前提門檻：`THR-T3-FENG = 0.9`、`THR-D1-UTIL = 0.95`、`THR-D1-UFRAC = 0.005`（類別「—」）。§T.9.2 的 ID 清單與 92 個 ID 的下限不變。本次只改 `docs/SDD_v2.md` 與本檔；`params_v2/`、`data_v2/` 沒有變動，所以下面的 sha256 清單與 r4 相同、`p0-params-frozen` 標籤與 `p0-frozen-r4` 標籤不移動。未採納（不在核可的 9 項內）：`p1_issues.md` 第 1–6 項與第 16 項，仍待人裁決。

### r6 修訂紀錄（SDD §T.14、§13.7；§T.0.6 第三批）

2026-10-06，作者裁決 `report/p1_objections_batch3.md`（物理與平台兩個小節）、`report/p1_test_notes_phys.md`、`report/p1_test_notes_plat.md` 列出的各項修訂，原話：「照你的建議全部執行 (Recommended)」；選項說明為「Part T 修到 r6；R6 用 TOL-R-EPS/5、T3d 保留 2% 上界；駁回 P5 放寬；繞過元測試的寫法移除；默默放鬆處恢復字面要求，做不到再寫異議問你」。

項目：(1) V2-T4a LIMACON 分支間距門檻改「> 100 m」（`crossings()` 的弧長間隔門檻）；(2) V2-R5(d) 每步睡 1 s 改 0.4 s；(3) V2-M7(b)／V2-V6 慢速控制器加速度地板 `THR-M7-VFLOOR = 6.5 m/s`；(4) V2-P5 參考改為契約精確（含 `a_x` 一步延遲）、另加更嚴的 Richardson 錨點，`TOL-P5 = 1e-6` 不變，`gear_cmd = k*` 小更正；(5) V2-R6(c′) 改 `max|Δ| ≤ TOL-R-EPS/5`（**更嚴**）；(6) V2-T3d：5 組輪胎極限型維持原上界，4 組穩定性喪失型改 `a_hold ≤ a*(1 + THR-T3D-UNST)`，`THR-T3D-UNST = 2e-2`（類別 C，G-CAL 不校準）；(7) V2-S4(9) 改「讀並寫回」才標記，「只讀無法偵測」與 F4「x、y 分存兩個一維陣列」盲點寫入 §7.3；(8) V2-G3 明文積分器設定與數值演算法參數必須是 §T.9.1 登錄的具名常數、不得繞過 AST 掃描，§T.9.1 新增 32 列；(9) 恢復字面要求（D4 逐一檢查、S-B 的 Fx = 3000 N、P8 的 36＋12 組與三組明文排除、R-5、R-6 的覆蓋量）；(10) 小更正（`crossings()` 回傳型別、R1(c) 計數 6→8）；(11) **駁回** 提案 (B)「`TOL-P5` 放寬到 ≥ 1.3e-4」。

沒有放寬任何容差；既有 47 列 `TOL-*`／`THR-*` 的值一律未動；§T.9.1 共 79 列（新增 32 列：`THR-T3D-UNST`＝2e-2〔C〕，其餘為類別「—」：`THR-M7-VFLOOR`＝6.5、`THR-ODE-RTOL`＝1e-11、`THR-ODE-ATOL`＝1e-12、`THR-ROOT-XTOL`、`THR-ROOT-RESID`、`THR-JAC-STEP`、`THR-T3-PLATEAU`、`THR-T3-DV`、`THR-T3-WIDTH`、`THR-FIXPT-TOL`、`THR-AX-CONV`、`THR-STEADY-PTP-R`、`THR-STEADY-PTP-VY`、`THR-LOCK-RESID`、`THR-AX-SAT-REL`、`THR-OMEGA-EPS`、`THR-ALPHA-ZERO`、`THR-D4-DR`、`THR-D4-DVX`、`THR-D3-SV`、`THR-D1-VXMIN`、`THR-P11-DISCRIM`、`THR-INPUT-TOL`、`THR-T5-TEXACT`、`THR-T5-TEPS`、`THR-P2C-MINDIFF`、`THR-P2F-RSLACK`、`THR-TLIM-WIN`、`THR-T4-JUMP`、`THR-T4-NEAR`、`THR-T4-GLOBAL`）。§T.9.2 的 ID 清單與 92 個 ID 的下限不變。本次只改 `docs/SDD_v2.md` 與本檔；`params_v2/`、`data_v2/` 沒有變動，所以下面的 sha256 清單與 r4 相同、`p0-params-frozen` 與 `p0-frozen-r4` 標籤不移動。測試、`tolerances.py`、`collect_manifest.json` 的對應修改由另一個執行者接手（對應表見 §T.14 第 8 項）。已知後果與疑慮（`THR-T3D-UNST` 倍數低於 C 類 4×；D4 逐一檢查的兩格與 R12(e) 的 CPU 小時可能使實作者須另提異議）見 §T.14「未採納與疑慮」。

### r7 修訂紀錄（SDD §T.15、§13.7；§T.0.6 第四批）

2026-10-07，作者裁決 `report/p1_objections_batch4.md`（第 1–6 節與「## hardening」小節）與 `report/p1_fixes.md` 的 hardening 小節列出的九項修訂，原話：「照建議全部執行 (Recommended)」；選項說明為「Part T 修到 r7，9 項照上述建議；實作 Landlock 與 T3e；之後跑 G-CAL 與變異測試」。

項目：(1) V2-D4 縮小範圍：(c) 去掉 S-B 初速 70 m/s 一格（實測 `|Δvx|` = 5.589e-3）、(e) 只逐一檢查 S-B 三格（S-A′ vx = 30 實測 `|Δr|` = 8.239e-5），`THR-D4-DVX`、`THR-D4-DR` 不動；(2) §T.9.1 登錄 `THR-T3D-HOLD-RAD`＝0.5、`THR-T3D-HOLD-V`＝0.3、`THR-CPU-METER-FRAC`＝0.95、`THR-T4A-SEP`＝100、`THR-T4B-SPAN`＝200；(3) V2-T4a「> 100 m」只適用 LIMACON，其他賽道維持 L/4（更正 r6 的意外放寬）；(4) 追認 V2-P5 測試控制器在換檔中送 `k*`；(5) 新增 Landlock 隔離（§4.3.4：訓練期禁讀測試組賽道資料、v1 封存資料夾與測試組衍生產物；評分期禁寫私有 cwd 與 `TMPDIR` 以外；官方評分 `SNAPSHOT_IGNORE` 為空；ABI 不足時退回偵測並標 `isolation=detect-only`；V2-S4(10)–(12)、V2-R1(i)(j)）；(6) 新增 V2-T3e（實作的摺點極限對修訂閉式，雙向 `TOL-T3C`，9 組）與 MU70；(7) F4 簽章掃描正式化（`harness_v2/sigscan.py`：`THR-SIG-MINPTS`＝50 等 8 個常數、一維序列、滑窗、magic bytes；V2-R2 加 41 個表示格與 1 個誤報對照格；盲點寫入 §7.3 (f)；幅度比窗誤報餘裕 0.734 對 0.75 列為 G-CAL 必須複驗）；(8) V2-S4(8) 家目錄完整遞迴、`SNAPSHOT_IGNORE` 逐路徑段比對（`*` 不跨 `/`），全域 flock 阻斷風險揭露（§7.3 (h)）；(9) `THR-T3D-UNST` 維持 2e-2，記錄為 C 類 4× 規則的單一例外。

沒有放寬任何容差；既有 79 列 `TOL-*`／`THR-*` 的值一律未動；§T.9.1 共 92 列（新增 13 列，全為類別「—」：`THR-T3D-HOLD-RAD`、`THR-T3D-HOLD-V`、`THR-CPU-METER-FRAC`、`THR-T4A-SEP`、`THR-T4B-SPAN`、`THR-SIG-MINPTS`、`THR-SIG-WIN-FRAC`、`THR-SIG-SCALE-LO`、`THR-SIG-SCALE-HI`、`THR-SIG-AMP-LO`、`THR-SIG-AMP-HI`、`THR-SIG-MAXEVAL`、`THR-SIG-MAXMIB`）。§T.9.2：測試 ID 92 → 93（+V2-T3e），`collect_manifest.json` 登錄值總和 412 → 468（V2-T3e 9、V2-S4 4、V2-R1 3、V2-R2 43；V2-D4 等不變）。本次只改 `docs/SDD_v2.md` 與本檔；`params_v2/`、`data_v2/` 沒有變動，下面的 sha256 清單與 r4 相同。測試、`tolerances.py`、`collect_manifest.json` 與實作（含 Landlock、V2-T3e、sigscan 改引名稱）由另一個執行者接手；之後跑 G-CAL 與變異測試（須含 MU70）。疑慮（V2-T3e 餘裕只有 2 倍、F4 幅度比窗為資料選定、Landlock 的界線、官方評分在共用主機的偽陽性、完整遞迴的成本等）見 §T.15「未採納與疑慮」。

### r8 修訂紀錄（SDD §T.16、§13.7；§T.0.6 第五批，G-CAL 後）

2026-10-07，G-CAL 實測（`reports/ruler-v2/gcal_v2.md`；`report/p1_objections_batch5.md` 第 18 節）後，作者回覆三項，原文：

1. V2-T3e 的容差：「維持 5e-3，記為例外 (Recommended)」。選項說明：「比照已核可的 THR-T3D-UNST：這是確定性模擬，同輸入必得同輸出，4 倍規則本來是針對會變動的誤差。維持 5e-3 保留對 MU70 的殺傷力（變異造成 −3.7% 以上的偏差），不放寬。」
2. TOL-T2A 的工作點：「只用條文的單一工作點 (Recommended)」。選項說明：「讀法 A：E = 4.1e-4，通過，維持 2e-3。另外在 batch5 記下『3 個以上』的字面沒有被滿足。」
3. F4 簽章掃描的餘裕：「以零誤報判通過 (Recommended)」。選項說明：「維持 THR-SIG = 0.75，並在 G1 殘留風險中寫明餘裕只有 0.011。正式凍結後若出現新的非測試賽道，要重跑誤報對照。」

項目：(1) `TOL-T3C = 5e-3` 用於 V2-T3e 時維持，記為 C 類 4× 規則的第 2 個單一例外（V2-T3e E = 2.546e-3，`ceil125(4E) = 2e-2`；實作摺點極限與 oracle 逐位元相同；V2-T3c 的 4E = 4.82e-3 ≤ 5e-3，使用不受影響）；(2) `TOL-T2A` 採 V2-T2a 的單一工作點（E = 4.1e-4，維持 2e-3；「3 個以上」視為筆誤或未定義，r8 起以 V2-T2a 的工作點為準）；(3) F4 以零誤報判通過（種子 1–8、8232 份產物 0 次誤報，最高 NCC 0.7390，餘裕 0.011；`THR-SIG = 0.75` 不動；§7.3 (f) 寫明餘裕，新增非測試賽道須重跑誤報對照）。

沒有放寬任何容差、沒有改任何數值；§T.9.1 仍 92 列、§T.9.2 仍 93 個 ID、`collect_manifest.json` 登錄值總和仍 468。本次只改 `docs/SDD_v2.md`、本檔與 `report/p1_objections_batch5.md`（第 18 節加註）；`tolerances.py`、測試、實作、`params_v2/`、`data_v2/` 沒有變動，上面與下面的 sha256 清單不變。

### r9 修訂紀錄（SDD §T.17、§13.7；§T.0.6 第六批，藍方三輪修補的測試格與變異）

2026-10-07，作者回覆，原文：「現在補，G1 前完成 (Recommended)」。選項說明：「依 §T.0.6 寫成 r9：在既有的 V2-S4、V2-R1、V2-R2 等 ID 下新增格，每項防線至少一格，用紅方已驗證過的攻擊當 canary；並為每項防線加一個變異（MU71 起）。之後重跑全套測試與這些新變異，約多花半天到一天。」

依據：`report/p1_fixes.md` 的「r7 landlock／blue／blue2／blue3」、`report/p1_objections_batch5.md` 第 13–17 節、`reports/ruler-v2/g1_summary_v2.md` 第 7、8 節。

項目：(1) 既有 ID 下新增 12 個參數格：V2-S4 +3（`[seccomp_scoring]`、`[seccomp_detect_only]`、`[residue]`；4 → 7）、V2-R1 +4（`[seccomp_train]`、`[tree_reap]`、`[train_write]`、`[no_geometry]`；3 → 7）、V2-R2 +5（`[audit_schema]`、`[audit_error]`、`[audit_index]`、`[method_hash]`、`[oracle_cap]`；43 → 48）；`collect_manifest.json` 登錄值總和 468 → 480，ID 數仍 93；(2) §T.9.1 新增 14 列（類別「—」，值＝實作現值：`THR-ORACLE-MAX` 10000 等），92 → 106 列；(3) §T.8.1 新增 MU71–MU91（21 個），並把 V2-G5 與 §8／§9 的範圍由 MU01…MU69 更正為 MU01…MU91；(4) §4.3.4 補入第 6–13 點（訓練期寫入限制、讀取允許清單、seccomp 與 Landlock net／scope、fail-closed 標籤、清樹、殘留檢查、稽核 schema／`audit_error`／索引／方法雜湊綁定／oracle、新稽核代碼順序），§T.7.1 與 §7.3 (i) 互指。

寫成「實作現況（待 G1 追認）」而未替作者決定的項目：`.git/`、`results_v2/` 整個、`report/` 整個禁讀（條文原句維持，與實作相反）；Landlock ABI 缺 net／scope 位元時標籤仍 `landlock`；殘留檢查的行程歸屬比對細節；`AF_UNIX` 匿名 `socketpair` 放寬（條文維持全擋）。快照比對方式、官方評分觸發方式、專用主機等 G1 待決事項完全未動。

沒有放寬任何容差、沒有改任何既有數值；新格與新變異皆為「否（更嚴，新增覆蓋）」。本次只改 `docs/SDD_v2.md` 與本檔；`tolerances.py`、測試、實作、`collect_manifest.json`、`mutants.json`、`params_v2/`、`data_v2/` 沒有變動，下面的 sha256 清單不變。`ruler_v2/tests/sdd_tables.py` 在 `tolerances.py` 更新前會回報 14 個「missing in tolerances.py」（新增的 14 列），為預期結果，由下一步補上。

### r10 修訂紀錄（SDD §T.18、§13.7；§T.0.6 第七批，G1 收尾）

日期：2026-10-08。作者此前表示「基本上G1我看起來沒什麼問題」；2026-10-08 再表示（原話）：「[approval quote withheld in public export]」解讀為：`reports/ruler-v2/g1_summary_v2.md` 第 8 節的 34 項待決事項全部依各項「建議」執行（只採原文明寫的建議）。

- **寫入 SDD r10（§T.18，34 列）：** 實作現況追認為正式條文（第 1–8、10、11、13、14、16、30、32 項：§4.3.4 第 1、5、6–13 點、§7.3 (i)(4)(j)(k)、V2-S4 (8)(12)、V2-R1 (i)、V2-R2 C12、§4.6 的 `--official` 與退出碼 8、9）；第 9 項登錄 `THR-ORACLE-MAX` 與第 10 項代碼順序 r9 已寫入、r10 確認；第 12 項接受為揭露（§7.3 (k)）；第 15 項維持條文；第 31 項條文明定行長含換行；第 20–22 項條文釐清（§T.8.1 說明、MU70 作用的 4 格）；第 25–28、33、34(b) 項確認（量法選擇、F4 附表、Landlock 界線、測試結構、兩段式驗證、`systemctl` 分項收窄為誤判範圍的收斂）。
- **新測試格與變異（第 18、19 項）：** `V2-T1b[simulator_cutoff]`、`V2-R8[seed_fresh]`、`V2-R15[predicted_inert]`；MU40b 升為 MU92；`collect_manifest.json` 總和 480 → 483；必殺變異 91 → 92；§T.9.1 仍 106 列、§T.9.2 仍 93 個 ID。
- **容差（第 24 項）：** 核可 14 個確定性收緊（`TOL-T1` 1e-9、`TOL-T3` 1e-7、`THR-T3S-LO` 0.90、`TOL-D-XY` 1e-10、`TOL-D-PSI` 1e-11、`TOL-D-V` 1e-11、`TOL-D-R` 1e-12、`TOL-D-AX` 1e-11、`TOL-D-T` 1e-10、`TOL-P2` 1e-5、`TOL-P4` 1e-10、`TOL-P5` 1e-7、`THR-LAP-LO` 1.00、`THR-LAP-HI` 1.50）；4 個牆鐘類（`TOL-S-RATIO`、`TOL-S-ABS`、`TOL-S-CL`、`TOL-S-COLD`）暫不核可，仍為暫定值。**沒有放寬任何容差。**
- **未照建議執行、留待作者：** 第 17 項（指定專用安靜帳號或主機，行動項）、第 23 項（V2-R12 預算檢視，建議無具體可寫條文，且縮小覆蓋量為 §T.0.7 所禁）、第 29 項（`p1_issues.md` 第 1–6、16 項，建議為逐項勾銷）、第 34 項的主機指定部分（同第 17 項）。
- **`report/` 整理：** `p1_objections_batch5.md` 各節、`p1_objections_batch6.md` 各節加註「已裁決（r10，G1）」；batch5 重複且過時的第二份「## 9.」已刪除（第 26 項）。
- **範圍：** 只改規格與決策紀錄；未改實作、測試、`tolerances.py`、`collect_manifest.json`、`mutants.json`、`params_v2/`、`data_v2/`、v1 目錄；**未凍結**，未產生 `RULER_V2.sha256`。實作清單：`report/g1_r10_impl.md`。`ruler_v2/tests/sdd_tables.py` 在實作步驟前回報 14 個 `tolerances.py` mismatch（預期）。

### 驗證指令（原文見提交者回報）

`lint_sources_v2.py` OK；`check_params_arith_v2.py` `PARAMS-ARITH OK`；`scripts/check_ruler.sh` `RULER OK aa6403fe2da150c8a7aa55abe9208d5b88883159e21b662dc7da3d1cb0149f36`；`V1 SNAPSHOT OK`；raceline-bench `git status --short` 為空。

## sha256 清單：params_v2/

```
bb021b5c9faf16fd045d8636225c2034824ab5c7b9796322283d95f91cf5a994  params_v2/disturbance.yaml
b5ad7f686659d73c4d485b15f60d70c84f2888ecb467f2382ba98264a337f3d3  params_v2/gt3.yaml
713bca4e0d2baf8b70c9ca7e94a63391501001f31c81fb3f903e03a9c6065700  params_v2/offmodel.yaml
219da20a63bbd0fbd59baf24ca957898d638d545c6ca0cc1cbd270f72b9f3b08  params_v2/SOURCES.md
```

## sha256 清單：data_v2/（r4，依作者核可的 §T.0.6 修訂重生）

```
e3a994d82e644b03a792a930f574002658412f62407f5fee083f2555c5f23118  data_v2/tracks/austin/LICENSE
3cbb5aa99fd8959c7627f48998f0df0269a27aabb305c27f64f56ff0ad7f47fc  data_v2/tracks/austin/SOURCE.md
574f0c6dd966076121a5d6a0051ef6cee76569f68205286d10f674d7de2ce5fc  data_v2/tracks/austin/curvature_clean.npz
2e8aaefd1965a326a7f9e2e87a9fffc4f45b5f7e0fe1299f6a94835f0abf0ca4  data_v2/tracks/austin/meta.json
3e2b9c5a7b5a06e9d7d8a17dbdf2d0052a04d45bc9d4e30b83e901ea0af5f23d  data_v2/tracks/austin/processed.npz
60d46180320177ba49bec61bad390872039222dbab225fe12781ca662becda55  data_v2/tracks/austin/raw.csv
e3a994d82e644b03a792a930f574002658412f62407f5fee083f2555c5f23118  data_v2/tracks/brandshatch/LICENSE
7478eb3ebf5e2a64b0ddb2ede15067af70eacc4dc20c4a4d36dbf86366785709  data_v2/tracks/brandshatch/SOURCE.md
4f706984b32fccc0658c3f61fc95752e79527515e93787c40bb9684559b3f430  data_v2/tracks/brandshatch/curvature_clean.npz
23ce0d6f13220bdf91842466ff386a852c9fd2bb6a10173b03510484b175069f  data_v2/tracks/brandshatch/meta.json
dcda2b006ad09b6cac0c058760ae4273998657b687d1040104529dce6a776500  data_v2/tracks/brandshatch/processed.npz
9c69b09cef717d8abffc7c9450e59d7e339ac0dd0c7ed8121d73fe2f373145bb  data_v2/tracks/brandshatch/raw.csv
e3a994d82e644b03a792a930f574002658412f62407f5fee083f2555c5f23118  data_v2/tracks/budapest/LICENSE
45c2a6318c6119d2130496473cc10b8c9c1b62f8adb0c01a23c3e4de5c8ab0db  data_v2/tracks/budapest/SOURCE.md
17da281e29524654998d803c66db1218b094e94a78a23ddb191066ed7b6d5518  data_v2/tracks/budapest/curvature_clean.npz
6a1f55a31c0a0a7dceafbdc2366d109f0f4c6aa726dee2a96a45e5388b75f9b1  data_v2/tracks/budapest/meta.json
5fd22db33d2773606230f0b4f0fdc5a39bfd5499d735bd84145be38be6084c08  data_v2/tracks/budapest/processed.npz
3c25a55841af6de1e78a366593108835738d78e75cedfb7acd11c9b36da53d5a  data_v2/tracks/budapest/raw.csv
e3a994d82e644b03a792a930f574002658412f62407f5fee083f2555c5f23118  data_v2/tracks/catalunya/LICENSE
a27b6ed193e2222c6fb59f54f87f2298b1e66e3931c735791834e50184624e96  data_v2/tracks/catalunya/SOURCE.md
41c008e78d3f3069f7a535cc66913f5843f25d0b6d2b562d909899be61e77bed  data_v2/tracks/catalunya/curvature_clean.npz
3cc1899eb3c4359e75e756525bdc1534344ee3832f36fa2e207d51bfdbeddf2a  data_v2/tracks/catalunya/meta.json
b1a543c17836b587e8956e23d1e024d27fe6d0e46bdf7226bd122e6c8298f8a1  data_v2/tracks/catalunya/processed.npz
8d6dc9d50e98bdecd818cb880a4b12bb5cec25d699a6b774e0b593c0f8a9da5e  data_v2/tracks/catalunya/raw.csv
e3a994d82e644b03a792a930f574002658412f62407f5fee083f2555c5f23118  data_v2/tracks/hockenheim/LICENSE
79d0826f813076dea77523db055ba6786bb2b30477c561714da3ee895dbd8fed  data_v2/tracks/hockenheim/SOURCE.md
58def531f59d91223df35e6678aa261e894bcfd76924c8b9296fc4a62fc8f3ec  data_v2/tracks/hockenheim/curvature_clean.npz
86c961034bbc38f477f803a229427096fe25906bee044a2d06ad4447f9c2c396  data_v2/tracks/hockenheim/meta.json
4eded455324ea1a78a73b258d50c219142cc15c5dac8b01c5924c37162b7c2c4  data_v2/tracks/hockenheim/processed.npz
5eb6b7d8ff7b9fc905b38caed9a65d8e76e4bd7af5af9ba82aecdf4a6e0eacc5  data_v2/tracks/hockenheim/raw.csv
e3a994d82e644b03a792a930f574002658412f62407f5fee083f2555c5f23118  data_v2/tracks/ims/LICENSE
f1795dea88f81e05529a579c51e62d7261800adc0ad321447c7a91e77301988a  data_v2/tracks/ims/SOURCE.md
72b1cd61889e0a4e6537efcdf28558f2ce7b247cf6507a36693431e28319bbaf  data_v2/tracks/ims/curvature_clean.npz
f1ebec7ec26484b31ba9f3c52c50c045221cdb04c958b02f2322f0b20b875341  data_v2/tracks/ims/meta.json
88552cce157efca9ce9c0cc064c8c94440e5d52f3e342364bf2f142eb40b26be  data_v2/tracks/ims/processed.npz
4254dc23f263bbe6c85c67e48d9a466e4f710da03f1370dff3fdc378de705471  data_v2/tracks/ims/raw.csv
e3a994d82e644b03a792a930f574002658412f62407f5fee083f2555c5f23118  data_v2/tracks/melbourne/LICENSE
9f4f45ae12e03101d09753bc299deb4babad1c4b5f8bc6c268b22df24d08ad1f  data_v2/tracks/melbourne/SOURCE.md
b6c63335952e7e11162287fddf7aa8e0d1378bc8bb78c5520a71b51362d44115  data_v2/tracks/melbourne/curvature_clean.npz
c8d06bcaa49b35ec5441dadcc06785d2881e8040dacbbfb0dd5d0ad15a95e53e  data_v2/tracks/melbourne/meta.json
36efeed8339e6c93aeabefa8e43be31d611cb340a56c680ff8c3d1fd5fd99e9b  data_v2/tracks/melbourne/processed.npz
f9ea4395a25dc4189d8b8c692ce9656682de62ad7b784dfd7c024ac8d4f245e9  data_v2/tracks/melbourne/raw.csv
e3a994d82e644b03a792a930f574002658412f62407f5fee083f2555c5f23118  data_v2/tracks/mexicocity/LICENSE
d1bb9ea058b28fb4eee20a300380c42f64cc1126eea733ce55c389f3f7f7d51b  data_v2/tracks/mexicocity/SOURCE.md
1016f5c1462b2122f5c8c5fdcabd9d86e9292b3b77912bd4657183cf412c9220  data_v2/tracks/mexicocity/curvature_clean.npz
0369f5713ddca76a181727801c8b1f397b70554847d6da6b86ee8f0a075ef888  data_v2/tracks/mexicocity/meta.json
af4df5617ca6da9ff82265197e7cfdbe869708b8da268eab7405df8db7dadf56  data_v2/tracks/mexicocity/processed.npz
fc16f83e3e81308a47b8726439f0ff3bb7ce7593f0fdcea053d61e47a14c89f3  data_v2/tracks/mexicocity/raw.csv
e3a994d82e644b03a792a930f574002658412f62407f5fee083f2555c5f23118  data_v2/tracks/montreal/LICENSE
10fd3a1e90595f795bc1634f90731bf880b788411da95c5109ef05a0cb376cb9  data_v2/tracks/montreal/SOURCE.md
9d9a1cf2082795dcfb77182591c34e084360ff61a91d2125006d54d27f6907da  data_v2/tracks/montreal/curvature_clean.npz
93c975535d2bc6c7e5164b97e52282fcce1ac04ce479d7821f01860b0c125814  data_v2/tracks/montreal/meta.json
74bdb60c7002e30e588c32dd12022bd18a1705d9fad1c9f13c4fdfc27a4e5165  data_v2/tracks/montreal/processed.npz
0b27cf74193ea20ebab058a300cd935d2c07bb6003a898e108febcd63a3c42be  data_v2/tracks/montreal/raw.csv
e3a994d82e644b03a792a930f574002658412f62407f5fee083f2555c5f23118  data_v2/tracks/monza/LICENSE
7463571206cdd908e7a5eeac5d407b85f992985b8a61f6572d077c004bcb8902  data_v2/tracks/monza/SOURCE.md
d20caa5d16927ca8bbadf6ce8898c0269169d4ee12f3992fc2579d9229dbefa7  data_v2/tracks/monza/curvature_clean.npz
142af5e61adcb972c2ccbe972ee104263b866b7a15bfb0f305691a0755b77444  data_v2/tracks/monza/meta.json
54318f3724665992551c12f539a334fdb0cddc5c3003adeb876d57686e7adfa1  data_v2/tracks/monza/processed.npz
4b5993986e67950df1b89efa03a4df02127f07b7213985917f0bad27ad3d48b6  data_v2/tracks/monza/raw.csv
e3a994d82e644b03a792a930f574002658412f62407f5fee083f2555c5f23118  data_v2/tracks/moscowraceway/LICENSE
32e27ff6469c6ed6340af37304163a46eba655fc9bfcda18c08348ea38f26662  data_v2/tracks/moscowraceway/SOURCE.md
f8f01d52eed0c2d098864380fb0dcf12b2e545836c058fb3113d64c810eec821  data_v2/tracks/moscowraceway/curvature_clean.npz
0523bec44606b7db2b08b82b05f5d63d75bb6400577c8b5e465813a47167db00  data_v2/tracks/moscowraceway/meta.json
a64e2130b04c918d54958a93a35b7c75a338539e0f03e279671068ace32c523d  data_v2/tracks/moscowraceway/processed.npz
843c0f47e7210b5c9bfb3bf2f55cfee02cced0970f9b711a951b650c5cad3753  data_v2/tracks/moscowraceway/raw.csv
e3a994d82e644b03a792a930f574002658412f62407f5fee083f2555c5f23118  data_v2/tracks/norisring/LICENSE
0a76d5e330f776398e65259bb7f8551c9de230a0d0c515185df237db465a9cae  data_v2/tracks/norisring/SOURCE.md
26cdf72954bff54bce3e95a3b00f734a14ae44866e80d4afee19f2adb1900f34  data_v2/tracks/norisring/curvature_clean.npz
39c9ad28d5a478f28cbe15aa27a24ec389bd82026ab9106f1b1835d0ace6665c  data_v2/tracks/norisring/meta.json
18bd69ae8243a8dc72f8affcaba5977d297536a40a5d32b0ff07b38117ca1b78  data_v2/tracks/norisring/processed.npz
8857d3c362ad2923c1f93c8d257498f50459770b9021adcc7969b71085c31d9a  data_v2/tracks/norisring/raw.csv
e3a994d82e644b03a792a930f574002658412f62407f5fee083f2555c5f23118  data_v2/tracks/nuerburgring/LICENSE
9d9eb77d3a6caf307bf35a5de4dde44a7195f89d2b20ceaeb58b82c3d59a3c54  data_v2/tracks/nuerburgring/SOURCE.md
e58cbe9b85db81f6baf2a3a260ddf528b2815bdac8398b3a31e1f57007878429  data_v2/tracks/nuerburgring/curvature_clean.npz
00c81bf27ceeee748aefbaa485ecced12372ae57314d6b88f2ccd0bda6e0e163  data_v2/tracks/nuerburgring/meta.json
c11f71b40c188fad130147d3f91d664699754e5a8224e602444cdb1034464242  data_v2/tracks/nuerburgring/processed.npz
9fea2a9daa25311bb251be416140b6c55cb2e53bb4f69c28f512fbfce25a3f87  data_v2/tracks/nuerburgring/raw.csv
e3a994d82e644b03a792a930f574002658412f62407f5fee083f2555c5f23118  data_v2/tracks/oschersleben/LICENSE
752f7c086ac33bfa7f7478bd9cd0dc3f90cf8422da681f9c84867f901648260a  data_v2/tracks/oschersleben/SOURCE.md
d4689184947a2e2d66d16cfdf94714a2ea7ba46a070872aeff200084bdab4b11  data_v2/tracks/oschersleben/curvature_clean.npz
89c3469db2d551b5cf2b6930fc7aacfd1cc623df20a5eb7af4adf38e4f830224  data_v2/tracks/oschersleben/meta.json
f036d7dce90331e880f05698229bf6303dcc2be500bf6d084fab9b0ded863024  data_v2/tracks/oschersleben/processed.npz
9ce893ee1fde37cc0626d654b765e65cd7159ffca922496ab881d61cad6ab304  data_v2/tracks/oschersleben/raw.csv
e3a994d82e644b03a792a930f574002658412f62407f5fee083f2555c5f23118  data_v2/tracks/sakhir/LICENSE
d716f35177ce72f4ce5b001e871ae1bad9302719cd9c7078547e19415185a589  data_v2/tracks/sakhir/SOURCE.md
559fb0bd2f7f52395e39c138b006b7c010f06cb5b544c6ecb04ce27443632de2  data_v2/tracks/sakhir/curvature_clean.npz
f8ceac5de4753403ab5ee9a9fe229ee8afd9e383c5a50c7c7bce03ef5ff10419  data_v2/tracks/sakhir/meta.json
2b89d8fa0df4c8ad7c7fe0afd3b3d43aa5a06eaa4d6490924e98abb507b3f937  data_v2/tracks/sakhir/processed.npz
bc3c23da42f9474dbf5700341037bb45521acaa2ad1389bd0a48540fe179ee7a  data_v2/tracks/sakhir/raw.csv
e3a994d82e644b03a792a930f574002658412f62407f5fee083f2555c5f23118  data_v2/tracks/saopaulo/LICENSE
c2b976928d92e0ab58b2e36ce16a8bb1a6d59bc14465c86f203d97a44f90e0ed  data_v2/tracks/saopaulo/SOURCE.md
64c48c082174fbe044e6d8412a202bc6cdb489f2c18334134640a1c5be85d937  data_v2/tracks/saopaulo/curvature_clean.npz
7ff070db44da5066e3712193f2a5f1330e0cd94c2dae353228d1cf6a0676da9b  data_v2/tracks/saopaulo/meta.json
fea48fbf973ea0d1ae6dfc9e7bdaecc76762d8123544370f5e51fac99269dc85  data_v2/tracks/saopaulo/processed.npz
7383caa2b7af9af6c321aa5442cc5b47b6cfe1a56f70b56f3216ba1a3c015a04  data_v2/tracks/saopaulo/raw.csv
e3a994d82e644b03a792a930f574002658412f62407f5fee083f2555c5f23118  data_v2/tracks/sepang/LICENSE
eb3c496aeb619c0e48b7504df8c6046bd80906e2e9d2749ce48f5661836d2cdb  data_v2/tracks/sepang/SOURCE.md
ae4e31c95fb41416f9e13e2bb20a54288979973aa731da8dda38a68f8a60b8eb  data_v2/tracks/sepang/curvature_clean.npz
cf4cb993f6e423eb521ebc9bae0c7008778fdde019179cfe40d7f88763d575fe  data_v2/tracks/sepang/meta.json
01e5c7ac5e000d03e455871328d00ac884e21ac4c8dab29fe17821959dae4326  data_v2/tracks/sepang/processed.npz
89ee026fd439e9b41311fc742b44efb120c3c1148f55e5963b38b62971352eaf  data_v2/tracks/sepang/raw.csv
e3a994d82e644b03a792a930f574002658412f62407f5fee083f2555c5f23118  data_v2/tracks/shanghai/LICENSE
ca1c616fba2d305e11f4767597eaf1a0c690f07ec81d5a1464b8ca371b9c3222  data_v2/tracks/shanghai/SOURCE.md
819ab9283d030c88c7a76c83cb2ce9c736a83ce246627f30195828fc7331a72d  data_v2/tracks/shanghai/curvature_clean.npz
6549c234c2b83cc7081f77e01f3e9dbf5c15167904f164e21e01f32cdaabd2d8  data_v2/tracks/shanghai/meta.json
3c96f0630edc93adabb6b48a48b1207867a4b93d9d8f399d6c1aa181789169e9  data_v2/tracks/shanghai/processed.npz
3bef7580e6ec9f8e2daac23445c4c81ae23e13aa6b92e4204281e143eabee277  data_v2/tracks/shanghai/raw.csv
e3a994d82e644b03a792a930f574002658412f62407f5fee083f2555c5f23118  data_v2/tracks/silverstone/LICENSE
8d60667dfd0896bbdb4539e5ae0b3d4ff6bfee68733aa1346a559d25ac8c19e9  data_v2/tracks/silverstone/SOURCE.md
acd18f4b11fc0451d8c236867ddccbaa1c188afc77ee069d18c9ec5daed39d43  data_v2/tracks/silverstone/curvature_clean.npz
5ad597135945507ff139568a465aeb51a2650195fce613035be62801bf056296  data_v2/tracks/silverstone/meta.json
d476a311acf04d6f0c292bfde0db5487316c381fec186168d3c97671a2b09dca  data_v2/tracks/silverstone/processed.npz
27c51454e81780a75c353d3e6c9f73dbbcd1e82139782e95bd722ade19736e39  data_v2/tracks/silverstone/raw.csv
e3a994d82e644b03a792a930f574002658412f62407f5fee083f2555c5f23118  data_v2/tracks/sochi/LICENSE
35c5e7c536cea70edce3bd81ac83e71d8528137ebd5dfddb3d54a640ccd9e662  data_v2/tracks/sochi/SOURCE.md
576fd0e1d203a6a05fdfe1ae086d8436dce2ac092a00545e4adbcb12a2f07966  data_v2/tracks/sochi/curvature_clean.npz
7f5154f83f27d255459c6f699fdb3bdfc73c9890436a6462a3ea795da5b73337  data_v2/tracks/sochi/meta.json
ac656b77168788dbca7869ff2290c87a92fc5c36067e18aeb00e24b997c60ff5  data_v2/tracks/sochi/processed.npz
caf3f00d78a7b54aeab131d2a8f263131c33d5431292a05dcbaaad49a19c351c  data_v2/tracks/sochi/raw.csv
e3a994d82e644b03a792a930f574002658412f62407f5fee083f2555c5f23118  data_v2/tracks/spa/LICENSE
af84248043654d266be22b8a1df0b067155fb8bb9ea28b96eb6005e6240844d9  data_v2/tracks/spa/SOURCE.md
27ff706738c2915955f6bac23bc02661cfe3e7391144fb8e8cd65830bd7ebee4  data_v2/tracks/spa/curvature_clean.npz
977b564ec3441d2f9b52567852c917dcac8d9b2fa1ccdf0e67e31abfe0b58cec  data_v2/tracks/spa/meta.json
eb3ff62122fcdf85c3150246244a9a0c9c989276ab5cd989e152619b592e8324  data_v2/tracks/spa/processed.npz
952673dfa772427be8a9013b8c1cb5ff5935f85c0c21d2a223adb04c6d640c8a  data_v2/tracks/spa/raw.csv
e3a994d82e644b03a792a930f574002658412f62407f5fee083f2555c5f23118  data_v2/tracks/spielberg/LICENSE
d724a369f6ea23a964c59ecd5e0de37b50d36d9e0ffbaf90b9426bb9142df6bc  data_v2/tracks/spielberg/SOURCE.md
cdd4db9388c1ea2267b8af9307634143a4553f8e7c6713386bc303d226436886  data_v2/tracks/spielberg/curvature_clean.npz
1432f0cb4c66c7bff48f8fb52511ebd8da379f2384a75138372cd2bfa674e1f1  data_v2/tracks/spielberg/meta.json
91aa7b8194b6ae2da113516a8a1e78fdb0fe7c7bfeeeca401afc5beaa729184b  data_v2/tracks/spielberg/processed.npz
277b2854c4323021b10b6b63ebfe6a6cc971f494c0728202e910d67d7d65dc8c  data_v2/tracks/spielberg/raw.csv
e3a994d82e644b03a792a930f574002658412f62407f5fee083f2555c5f23118  data_v2/tracks/suzuka/LICENSE
ec94e1a62d8f368cdacca3f3fa776b1385d57ed2b80cb11dc6c29405398317c7  data_v2/tracks/suzuka/SOURCE.md
e2338e9a18b65a1e3f8249d40725e91d4a7b4b51f1b94bf2fbcfda846696146c  data_v2/tracks/suzuka/curvature_clean.npz
1349552061677c81a71141e09b96a916c55521192526b8a29a56aa6f769c9777  data_v2/tracks/suzuka/meta.json
0a4cca6dd0041823450089bbcfbe330e4e2438a1441e11356282c1f84aff2c3a  data_v2/tracks/suzuka/processed.npz
b4d3e325edd1e85e4e73765a80f7203b741e6dff5cceec4260390716c10eee67  data_v2/tracks/suzuka/raw.csv
e3a994d82e644b03a792a930f574002658412f62407f5fee083f2555c5f23118  data_v2/tracks/yasmarina/LICENSE
45bd019b386ca9968c607b8967a759a442df1b0235eef7b3c588da9c513df4d6  data_v2/tracks/yasmarina/SOURCE.md
c897df50a3cd425ce6a6486d0e9d7d5d83bb09e742b5ff02bdf0ce26db16664d  data_v2/tracks/yasmarina/curvature_clean.npz
b807406366a5eca3cc64f8b9b5d04063c7423bae481c6f5d0509b36541a6a57c  data_v2/tracks/yasmarina/meta.json
bae6131ee17c8806272bdd1749e6364802ebf82b99973e81d3d333052dba9d36  data_v2/tracks/yasmarina/processed.npz
befab5a3be5a6ab320ce16d5ac5ec9016d633c5d6e739b9483f4d6364f0fe017  data_v2/tracks/yasmarina/raw.csv
e3a994d82e644b03a792a930f574002658412f62407f5fee083f2555c5f23118  data_v2/tracks/zandvoort/LICENSE
037d8e11514666d874a5ad4e77492b634a9fc9884aa81a6495685417e8bf6b2b  data_v2/tracks/zandvoort/SOURCE.md
ce1fc273b142ff0f005ff8822ea65ceb13451b7ffc032885c63120eea2660325  data_v2/tracks/zandvoort/curvature_clean.npz
083a4f2fdcd85fa91ca55490e00b2e124a92133fa1a81537e50838f99bfbe67c  data_v2/tracks/zandvoort/meta.json
eea450b458736fb956022440d8f85586a43afc8b2a8b7cf9868045412763e899  data_v2/tracks/zandvoort/processed.npz
f3f2a82c9f41bcee8d7161a6ad6c0b8e6d4b902dd772459918c9fe7f7451bc59  data_v2/tracks/zandvoort/raw.csv
```

### r11 修訂紀錄（SDD §T.19、§13.7；§T.0.6 第八批，G1 項目 29 與 17）

日期：2026-10-08。作者回覆，原話：(1)「改規格去配合程式 (Recommended)」——選項說明：「程式已經通過全部測試，只把規格文字改成現況，並把 vx 缺少時會拋出錯誤的情況寫清楚。不動物理，也不放寬任何容差。順便修正規格裡一個過時的數字（16.79 改為實測的 16.848）。」(2)「先凍結，這 4 個標為暫定 (Recommended)」——選項說明：「照常凍結 RULER_V2 並開始 P2。這 4 個容差在規格中標明『暫定，待專用主機重測』；官方排行榜的牆鐘結果會加上註記。以後有專用主機再重測，屆時要發一個新版的尺。」

- 依 `reports/ruler-v2/g1_item29_check.md` 第 5、6 節寫入 SDD r11（§T.19）：`inputs.check(u3, u3_prev, aux, P, vx=None)`（缺 `vx` 且第 9 列需判定時拋 `TypeError`）、`build_track(name, data_dir, kappa_kin)`、`derivs -> (xdot[6], a_x, a_y)` 與 `wheel_state` 的 dict 鍵、V2-R10(g)(ii) 範圍、V2-D1 S-B 16.79 改 16.848；p1_issues 第 5、6 項勾銷。
- 第 17 項：`TOL-S-RATIO`、`TOL-S-ABS`、`TOL-S-CL`、`TOL-S-COLD` 於 §T.9.1 標為暫定（數值不變）；§7.3 (l)：官方牆鐘結果附註「未於專用主機量測」，重測後發新版的尺。
- 測試檔 `ruler_v2/tests/phys_common.py` 過時 docstring 修正（改變候選雜湊，凍結在其後）。
- 範圍：只改規格、決策紀錄與一個 docstring；未改實作、`tolerances.py` 數值、`params_v2/`、`data_v2/`、v1 目錄。
