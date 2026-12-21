# G1 人審摘要（草稿 v2）

> **狀態：草稿，給作者審查用。** 本文件只整理既有報告與程式碼，沒有改任何規格、測試、實作或容差。
> 原標示 **〔待最終驗證〕** 的數字已由 P1 final r9 最終驗證填入（HEAD `fcca704`，2026-10-07；輸出在 `results_v2/final_r9b/`）。
> 基準（本草稿初版）：git HEAD `dab96a3`（P1b 變異報告）；**2026-10-07 r9 收尾（P1 r9 wrap）已更新：HEAD 為 `c23f132`，§2／§3 行號已核對（見 §9.3），最終驗證現況見 §1「最終驗證現況」；**現行候選雜湊（P1 final r9）`0ac1775e3f743e59eab8c37d135eecbbdeda4afc6811fafeae34497954ed7655`**；下列 `39616b34…` 是 r9 之前的值，r9 之後 `harness_v2/`、`ruler_v2/` 有改動，已不是現行候選；**舊候選雜湊 `39616b34e715d67e1f8e4ae5c8223ef887110371faf68ca664838d67f70301d9`
> （2026-10-07 在本機以 `python -I -B ruler_v2/entry.py integrity --candidate` 重算，與 G-CAL、變異報告所記相同；
> `git diff --stat 5f17e75 HEAD -- ruler_v2 harness_v2 params_v2 data_v2` 為空）。
> 尺**尚未凍結**（`RULER_V2.sha256` 不存在，`check_ruler_v2.sh` 預期輸出 `RULER UNFROZEN`）。
> 數字來源標記：**[G]** 取自 G-CAL 原始輸出 `results_v2/gcal/raw/clean_nt1.txt`（與 `NUMBA_NUM_THREADS=4` 逐行相同）、**[M]** 本次在 CPU、單一 worker 實測、**[R]** 取自報告文字。

---

## 1. 一頁摘要

**P1 做了什麼。**

1. `ruler_v2/`：四輪平面車輛模型（§4.2）、20 ms 閉迴路 JSON-lines 協定含檔位（§4.3）、子程序隔離與計量、評分器（標準／擾動／耐打／練習）、完整性雜湊、賽道與投影。
2. `harness_v2/`：訓練期稽核（L1 守衛、L2 稽核 hook、L3 產物掃描含 F4 曲率簽章 `sigscan`）、`train_audited`、評測計數與雜湊鏈 `evallog`、排行榜與報告；r7 起加上 Landlock（`landlock.py`）與 seccomp-bpf（`seccomp.py`）隔離。
3. `ruler_v2/tests/`：Part T 全部測試（初版為 SDD r8：93 個 ID、468 格；r9 起登錄 480 格，見下表）、獨立 oracle、變異 patch：主清單 91 個（MU01–MU91）＋記錄用變體與 b 變體（`patches/` 共 107 個檔）。
4. 三輪紅方（r7 blue／blue2／blue3）找出的 BLOCKER、HIGH 皆已修補；**第 4 輪紅方中途中斷，未完成**（§7.2）。
5. G-CAL（容差校準）已量測；P1b 變異測試已跑完。

**目前狀態。**

| 項目 | 狀態 |
|---|---|
| 候選雜湊 | r9 之前為 `39616b34…01d9`；r9 之後原始碼已改（74027ec、c23f132 與 r9 各格），現行候選雜湊 **`0ac1775e3f743e59eab8c37d135eecbbdeda4afc6811fafeae34497954ed7655`**（`ruler_v2/entry.py integrity --candidate`）。`scripts/check_ruler.sh`：`RULER OK aa6403fe2da150c8a7aa55abe9208d5b88883159e21b662dc7da3d1cb0149f36`；`scripts/check_ruler_v2.sh`：`RULER UNFROZEN (no RULER_V2.sha256)` |
| 全套 `pytest ruler_v2/tests -q` | r9 之前：HEAD `18c0a18` 在安靜時段 468 passed（`results_v2/final/`）；r9 之後三次全套各 2、1、3 格失敗（見下「最終驗證現況」）；**最終（P1 final r9，HEAD `fcca704`）：`480 passed in 3380.68s (0:56:20)`，無 skip、xfail；`--collect-only -q` 收集 480 格 = `collect_manifest.json` 總和 480。** 注意：此次不是安靜主機——執行期間另一專案（`<other-project>` 的 `tools/v3_eval.py --procs 15`）在跑，load average 約 19–25，耗時因此偏長；一次通過、無需重跑（見「最終驗證現況」） |
| 參考控制器 25 條賽道標準評分 | **25／25 valid**（`isolation = landlock`、`official = False`；摘要行見 §4.4，`results_v2/final_r9b/ref25.txt`）；`lap2`、`min_margin` 與 r9 之前（`results_v2/final/ref25.txt`）逐條相同（G-CAL 另量：25 條 `lap2/(L/v̄)` 介於 1.0982（ims）與 1.4207（mexicocity）[R]） |
| V2-S／V2-R 系列最終實測值、牆鐘類項目官方模式重測 | 全套 480 格已過（見上）；但牆鐘類項目的**官方模式重測仍待專用安靜主機**（此次主機有外來負載、評分為非官方模式） |
| G-CAL | 37 列判定；**18 項為「收緊」提案（全部未套用）**；3 項已由作者裁決（r8，§6.2） |
| 變異測試 | **91 個（MU71–MU91 在 r9 新增，21／21 被殺）**；MU01–MU70 為 70／70 殺死；記錄用變體 MU40b **倖存**（條文缺口，§6.1）。碰到 `train_audited.py` 的 14 個 patch（MU54、MU69b、MU72、MU77、MU77b、MU78、MU81、MU81b、MU85、MU86、MU86b、MU87、MU91、MU91b；任務清單寫 16 個，以 `grep train_audited` 與 `mutants.json` 對得上的 14 個為準）已在最終候選上逐一重跑，**14／14 被殺**（`reports/ruler-v2/mutation_v2.md` 文末、`results_v2/final_r9b/mutation_rerun/`） |
| 本機隔離層級 | Landlock ABI 8 ＋ seccomp 可用，`isolation = landlock`（2026-10-07 [M]）；官方評分要求專用安靜主機（§7） |
| r7 blue／blue2／blue3 新增機制的 Part T 測試 | **沒有**（seccomp、訓練後清樹、殘留行程檢查、稽核記錄協定、索引、oracle 上限；見 §7.2 第 1 項） |

**最終驗證現況（r9 收尾時點，數字照 `results_v2/final/`、`results_v2/final_r9/` 的紀錄）。**

- **r9 之前：** HEAD `18c0a18` 在安靜時段跑過一次全套，**468 passed**（`results_v2/final/pytest_full.out`、`pytest_time.txt`、`uptime_start.txt`／`uptime_end.txt`）。
- **r9 之後：** r9 加入 12 格（480 格）並修正兩處實作後，同機另有其他專案在跑（寫 `/tmp`、家目錄、起 Docker），三次全套測試各有失敗（紀錄在 `results_v2/final_r9/`）：
  1. 第 1 次（`run1_failed/`）：**2 格失敗** — `[controller_isolation]`、`[landlock_write]`（V2-S4）。`cross_run_state` 偵測到外來寫入者修改 `/tmp/<other-project>/greedy/batch-2/` 下的 `games.jsonl` 與 `workers/worker-0N/engine-{a,b}.log`。
  2. 第 2 次（`run2_failed/`）：**1 格失敗** — `[seccomp_scoring]`。測試的 systemd 單元檢查把 Docker 的 `run-docker-netns-*.mount`、`var-lib-docker-rootfs-overlayfs-*.mount` 誤判為攻擊產物（誤報；c23f132 已收窄為只認 `systemd-run` 的暫態名稱，斷言不放寬）。
  3. 第 3 次（`final_r9/pytest_full.out`，3 failed、477 passed）：**3 格失敗** — `[controller_isolation]`、`[landlock_write]`（外來寫入者：`/tmp/<other-project>/lmr.stdout.log`、`lmr.exit`）與 **V2-R5**（`test_V2_R5_generalist_fresh_process_start_isolation_cpu_and_wall`，`test_r_proto.py:121`，`busy.standard.valid` 應為 False 卻為 True）。**V2-R5 這一格是真正的實作缺陷，不是外來干擾**，已在 `c23f132` 修正（見 §7.2 第 9 項）。
  - 其餘失敗在乾淨時段重跑會過（`results_v2/final_r9/rerun/` 的 V2-S4 與 `seccomp_scoring` 重跑各 3 次皆過），符合外來寫入造成的非決定性失敗；但這不能取代一次完整的安靜全套。
- **最終驗證（P1 final r9，HEAD `fcca704`，實作最後修正 `c23f132`；輸出 `results_v2/final_r9b/`）：**
  - 全套：`/usr/bin/time -v .venv/bin/python -I -B -m pytest ruler_v2/tests -q -p no:cacheprovider` → **`480 passed in 3380.68s (0:56:20)`**（wall 56:21.57，exit status 0，最大常駐 1.17 GB；`pytest_full.out`）。一次通過，沒有失敗、skip、xfail，沒有放寬任何斷言。上面 r9 後三次的失敗（外來寫入者造成的 V2-S4 兩格、誤報的 `seccomp_scoring`、真正缺陷 V2-R5）在 `c23f132` 之後皆消失。
  - 收集：`--collect-only -q` → `480 tests collected`，等於 `collect_manifest.json` 各項總和 480（`collect_only.txt`）。
  - **環境誠實記錄：** 開跑時主機剛重開、load 低，但跑到約 35 分鐘時，另一專案 `<other-project>` 的 `tools/v3_eval.py --procs 15` 開始跑（`foreign_load.txt`），load average 升到約 25。依任務指示照樣跑下去；全套仍一次通過，耗時 3380 s 因此比乾淨主機慢。這不是「安靜主機」的測量，牆鐘類項目仍需官方模式重測。
  - 雜湊：`integrity --candidate` → `RULER CANDIDATE 0ac1775e3f743e59eab8c37d135eecbbdeda4afc6811fafeae34497954ed7655`；`check_ruler.sh` → `RULER OK aa6403fe2da150c8a7aa55abe9208d5b88883159e21b662dc7da3d1cb0149f36`；`check_ruler_v2.sh` → `RULER UNFROZEN (no RULER_V2.sha256)`。
  - 25 條賽道：見 §4.4，25／25 valid。
  - 變異重跑：14／14 被殺（見變異測試列）。

**需要作者決定的事項：共 34 項**（§8；另有 3 項 r8 已裁決、2 項僅備查，不計入；第 30–34 項為 r9 batch6 新增）。分類：第 1–11、13、14、16 項是「實作比條文更嚴、相反或條文未定義」，建議**照實作追認並改條文**（其中第 1、3、4、5 項與現行條文字面相反）；第 9、15、17、24、29 項需要你**指定做法或勾銷**；第 18–23 項是測試與變異的補強建議；第 12、25–28 項是確認揭露與量法；第 30–34 項是 r9 實作時發現的條文與實作落差、歧義與環境注記（第 33、34 項需要你指定做法）。

**G1 要你一起審的清單**（SDD §8.1）：§4.2 方程式（並排 §T.1）→ 本文 §2；§4.3 協定 → §3；T1–T3 的 oracle 與解析解 → §4；參數與 Audit（`params_v2/SOURCES.md`，不在本文範圍）；G-CAL 提案值（核可＝§T.0.6 授權）→ §6.2、§8 第 24 項；變異報告 → §6.1；參考控制器在 25 條賽道的結果 → §4.4（25／25 valid）；最小可見切片 `report/demo_v2/`。**G1 通過後才凍結（§8.2）。**

---

## 2. §4.2 方程式與程式碼位置對照

行號全部由本次以 `grep -n`／逐行比對於目前樹（HEAD `dab96a3`）取得，**不是**抄自舊報告。測試 ID 對應 `ruler_v2/tests/test_p_*.py`、`test_t_*.py`、`test_d_degenerate.py`；`(a)(b)` 為子斷言。
符號與編號沿用 §T.1.1；`(I1)–(I4)` 為 §T.1.3 的恆等式，`A1–A11` 為 §T.1.2 的假設。

| # | 方程式（§4.2 小節 / §T.1 條） | 實作 `檔案:行號`（`ruler_v2/vehicle.py` 除非註明） | 驗證測試 |
|---|---|---|---|
| 1 | 運動學 `Ẋ, Ẏ, ψ̇`（§4.2.2 / T.1.5） | `ruler_v2/vehicle.py:298-300` | V2-P13(d)；V2-P11 |
| 2 | `m(v̇x − vy r) = ΣFxb − F_drag − F_roll,eff`（§4.2.2） | `ruler_v2/vehicle.py:302` | V2-P12(a)；V2-P11 |
| 3 | `m(v̇y + vx r) = ΣFyb`（§4.2.2） | `ruler_v2/vehicle.py:304` | V2-P12(b)；V2-P13(a)；V2-P11 |
| 4 | `Iz ṙ = Σ(x_i Fyb_i − y_i Fxb_i)`（§4.2.2） | `ruler_v2/vehicle.py:306`；力矩加總 `ruler_v2/vehicle.py:262` | V2-P12(c)；V2-P7(d)；V2-P11 |
| 5 | `a_x := (ΣFxb − F_drag − F_roll,eff)/m`、`a_y := ΣFyb/m`（§4.2.2） | `ruler_v2/vehicle.py:277-283` | V2-P12(d)；V2-P2(f)；V2-T3（`a_x = −vy r`） |
| 6 | 輪力轉車體 `Fxb = Fx cosδ − Fy sinδ`、`Fyb = Fx sinδ + Fy cosδ`（§4.2.2） | `ruler_v2/vehicle.py:254-255` | V2-P12；V2-P11（`no_Fy_sind`） |
| 7 | `F_down`、`F_drag`（§4.2.3、§4.2.7） | `ruler_v2/vehicle.py:108-109` | V2-P1（60 m/s 錨點）；V2-T1；V2-P4 |
| 8 | 軸載重 `F_zf, F_zr`（縱向轉移＋下壓力分配，夾限 ≥ 0）(I1)（§4.2.3） | `ruler_v2/vehicle.py:111-116` | V2-P1；V2-P2(a) |
| 9 | 側向載重轉移 `ΔF_f, ΔF_r`（`h_ra, h_φ, ρ_f`）(I2)(I3)（§4.2.3） | `ruler_v2/vehicle.py:121-126` | V2-P2(a)(b)(d)(e)；V2-P11（`no_dF`） |
| 10 | 每軸內外輪分配、抬輪（`Fz_in = max(0, F/2 − \|ΔF\|)`）(I4)（§4.2.3） | `ruler_v2/vehicle.py:128-151` | V2-P1（抬輪區 ≥ 1000 樣本）；V2-P2(c) |
| 11 | 輪位置 `(x_i, y_i)`（§4.2.1） | `ruler_v2/vehicle.py:154-163` | V2-P12；V2-P13(c) |
| 12 | `μ_w(Fz) = max(0, μ0(1 + k_mu(Fz−Fz0_w)/Fz0_w))`、`lim_w`（§4.2.4） | `ruler_v2/vehicle.py:166-177`；`μ ≥ 0` 夾限 `ruler_v2/vehicle.py:175-176` | V2-P10(a)(d)；V2-T3 |
| 13 | `Fx_w ← clip(Fx_w, ±lim_w)`（§4.2.4） | `ruler_v2/vehicle.py:234-237` | V2-P10(c)；V2-P6 |
| 14 | Magic Formula 純側滑形狀（A6）（§4.2.4） | `ruler_v2/vehicle.py:93-96` | V2-P10(a)；V2-T2a |
| 15 | 摩擦橢圓 `Fy = Fy0 √(1−(Fx/lim)²)`、`lim ≤ 1e-9 → 0`（§4.2.4） | `ruler_v2/vehicle.py:239-251` | V2-P10(b)；V2-P11（`no_ellipse`） |
| 16 | 輪速 `v_x,i, v_y,i` 與滑移角 `α_i`（分母 `max(·, 1.0)`）（§4.2.4、A10、A11） | `ruler_v2/vehicle.py:227-231`；常數 `ruler_v2/params.py:46-48` | V2-P10(e)；V2-P13(b)(c)；V2-P14(d) |
| 17 | 煞車分配 `β·Fx_cmd`／`(1−β)·Fx_cmd`，各軸左右平分（§4.2.4） | `ruler_v2/vehicle.py:197-200` | V2-P6；V2-P10(c)；V2-P11（`beta_swap`） |
| 18 | `ω_e = max(ω_idle, g_k i_f v⁺/R_w)`（§4.2.5） | `ruler_v2/vehicle.py:51-55` | V2-P9；V2-P14(b) |
| 19 | `T_e(ω)` 分段線性內插（表首以下取表首值）（§4.2.5） | `ruler_v2/vehicle.py:35-47` | V2-P9(i) |
| 20 | `F_eng = η T_e g_k i_f/R_w`；`ω_e > ω_max` 斷油（clip）（§4.2.5） | `ruler_v2/vehicle.py:59-67`；斷油 `ruler_v2/vehicle.py:65-66` | V2-P9(iii)(iv)；V2-T1；V2-T1b；V2-T5 `limiter_hold` |
| 21 | `const_power`（只供 D0）`P_max/max(vx,1)`（§4.2.5） | `ruler_v2/vehicle.py:61-63` | V2-P9(v)；V2-D1 |
| 22 | `F_r = τ_s > 0 ? 0 : min(Fx_cmd, F_eng)`（§4.2.5） | `ruler_v2/vehicle.py:190-194` | V2-P4；V2-P7(e) |
| 23 | 換檔狀態機：指令側 | `ruler_v2/inputs.py:79-88`；`ruler_v2/sim.py:254-258` | V2-P4；V2-P5；V2-P8 |
| 24 | 換檔狀態機：積分步側（`τ_s −= 1`，歸零時 `k := k*`） | `ruler_v2/vehicle.py:338-342` | V2-P4（中斷恰好 `t_shift/h` 步） |
| 25 | 差速器 `Δ = λ tanh(\|Δv\|/v_ε)`、步驟 1–3（r2 版）（§4.2.6）；`Δv = r t_r` | `ruler_v2/vehicle.py:71-89`；`λ` 夾限 `ruler_v2/vehicle.py:74-75`；呼叫處 `ruler_v2/vehicle.py:190-194` | V2-P7(a)–(g)；V2-P11（`no_lsd`） |
| 26 | `F_roll,eff = F_roll·min(1, max(vx,0)/v_roll)`（§4.2.8） | `ruler_v2/vehicle.py:272-275` | V2-P14(a)；V2-D1 |
| 27 | 每個 RK4 步末 `vx < 0 → 0`（§4.2.8） | `ruler_v2/vehicle.py:333-334` | V2-P14(c) |
| 28 | RK4、1 ms；`a_x, a_y` 步末取四階段加權平均（§4.4 / T.1.9） | `ruler_v2/vehicle.py:311-343`；加權 `ruler_v2/vehicle.py:330-331` | V2-D1／D2（逐步吻合 v1）；V2-P5（Richardson 錨點）；V2-P6 |
| 29 | 有效性 `vx ≥ 5`（Simulator）（§4.5） | `ruler_v2/sim.py:31` | V2-V5 |
| 30 | `Fz ≥ 0` 夾限（軸載重）（§4.3.2 clip 清單） | `ruler_v2/vehicle.py:113-116` | V2-P1（取樣範圍內不觸發）；V2-G4(5) |

**與舊文件不一致之處（已核對）：** `report/p1_infra.md` §1 的行號是 r7 前的版本，之後 `loop.py`、`sim.py`、`score.py`、`snapshot.py`、`sandbox_launch.py` 都有改動，例如 `Simulator.obs` 舊記 207-220、現為 `ruler_v2/sim.py:211-222`；`score_policy` 舊記 277-458、現為 `_score_policy` 起於 `ruler_v2/score.py:343`；`sandbox_launch.main` 舊記 94-110、現為 `ruler_v2/sandbox_launch.py:117-144`；`snapshot.py` 的「家目錄深度 2」已改為完整遞迴（`p1_fixes.md` hardening 第 3 項 (A) 仍寫 `HOME_DEPTH = 2`、`~/.cache/a/state` 不在範圍，已被 r7 landlock 第 6 項取代）；`p1_infra.md` §5 說「bwrap 不可用、沙箱沒有檔案系統隔離」，現在評分期有 Landlock；`p1_objections_batch5.md` §7 第 2 點「訓練期寫入不受限」與第 1 點「numba 快取寫在 `ruler_v2/__pycache__`」已被同檔 §13 第 1 項與 `p1_fixes.md` r7 blue B3 推翻（寫入限制已收緊、numba 快取改為私有暫存）。`vehicle.py`、`inputs.py` 的行號與舊記相符（`inputs.check` 仍為 37-76）。本文所有行號以本節為準。
另：`report/p1_test_notes_phys.md` §6 記載的 6 個已知失敗（V2-P5、V2-T3d 四格、V2-T4a LIMACON）已由 r5–r7 修訂處理；G-CAL 在候選雜湊 `39616b34…` 上 `V2_T or V2_D or V2_P or V2_M` 為 330 passed（`results_v2/gcal/raw/phys_m_nt1.txt` 末行）。

---

## 3. §4.3 介面實作位置

| 項目 | 條文 | 實作 `檔案:行號` | 驗證測試 |
|---|---|---|---|
| JSON-lines 協定：init／obs／reply／end | §4.3.1 | `ruler_v2/loop.py`：init `ruler_v2/loop.py:418`、obs `ruler_v2/loop.py:437`、讀回覆 `ruler_v2/loop.py:444`、end `ruler_v2/loop.py:323` | V2-T5、V2-T9、V2-S1 |
| 觀察欄位（含 `gear`、`gear_target`、`shift_left_ms`，皆 `int`；不含擾動值或種子） | §4.3.1 | `ruler_v2/sim.py:211-222` | V2-V3、V2-S4(7) |
| 回覆解析：三鍵必備、`gear` 須為 JSON 整數（`2.0`、`true`、字串、`null`、清單、`NaN` 皆 `malformed_output`）；重複鍵取後值、多餘鍵忽略 | §4.3.1、§4.3.2 第 1 列 | `ruler_v2/loop.py:342-368`；`gear` 型別檢查 `ruler_v2/loop.py:364` | V2-T5（`gear_float/bool/str/null/nan/missing`）、V2-V9 |
| 嚴格一問一答：回覆後多出的位元組、下一個 obs 前的未請求輸出、超過 1 MiB 的行 | §4.3.1 | `ruler_v2/loop.py`：`pending_unsolicited` `ruler_v2/loop.py:281-294`、迴圈內檢查 `ruler_v2/loop.py:433-434` 與 `ruler_v2/loop.py:462-463`、`MAX_LINE` `ruler_v2/loop.py:54`、超長判定 `ruler_v2/loop.py:304` | V2-T5（`extra_line`、`late_extra`、`oversize`） |
| gear 指令 reject：順序與原因碼（第 6–9 列）；多重違規回報順序最前者 | §4.3.2 | `ruler_v2/inputs.py`：順序 `ruler_v2/inputs.py:17-19`、`check` `ruler_v2/inputs.py:37-76`（gear 列 `ruler_v2/inputs.py:62-75`）；`ruler_v2/sim.py` 呼叫處 `ruler_v2/sim.py:232-235` | V2-P8（真值表＋多重違規）、V2-T5（`gear_range_*`、`gear_skip_*`、`gear_in_shift_*`、`gear_overrev`） |
| gear 指令套用（`k*`、`τ_s`；重複目標檔不重啟計時） | §4.2.5 | `ruler_v2/inputs.py:79-88`；`ruler_v2/sim.py:254-258` | V2-P4、V2-P5、V2-P8 |
| 第一步的變化率相對 `delta_prev = Fx_prev = 0`、檔位相對 `gear0` | §4.3.2 | `ruler_v2/sim.py:192`（初始化）、`ruler_v2/sim.py:232-235`（使用） | V2-V4 |
| reject 與 clip 分界：輪胎力、斷油、`Fz ≥ 0`、`μ ≥ 0`、差速器 `λ`、`vx < 0` 皆 clip，不 reject | §4.3.2 | 輪胎力 `ruler_v2/vehicle.py:234-237`、斷油 `ruler_v2/vehicle.py:65-66`、`Fz ≥ 0` `ruler_v2/vehicle.py:113-116`、`μ ≥ 0` `ruler_v2/vehicle.py:175-176`、差速器 `λ` `ruler_v2/vehicle.py:74-75`、`vx < 0` `ruler_v2/vehicle.py:333-334` | V2-T1b、V2-T5（`limiter_hold`、`fx_above_eng`）、V2-P7(f)、V2-P14(c)；**MU40b 倖存見 §6.1** |
| 時限：每步 1 s、啟動寬限 20 s、單次 1800 s、watchdog | §4.3.3 | `ruler_v2/loop.py`：常數 `ruler_v2/loop.py:51-53`、watchdog `ruler_v2/loop.py:408-414`、寫入逾時 `ruler_v2/loop.py:268-278`、總時限檢查 `ruler_v2/loop.py:424-425`、`timeout_step` `ruler_v2/loop.py:439` | V2-T5b、T5c、T5d、T5e、T5f |
| 通才上限 `THR-CPU-GEN` 120 s、`THR-TWALL-GEN` 300 s（練習 ×(N+2)/2） | §4.3.3 | `harness_v2/limits.py:5-6`；`ruler_v2/score.py:385-386`、`ruler_v2/score.py:390-395` | V2-R5(c)(d)、V2-R12 |
| 計量：行程樹 CPU（所有執行緒與子行程）、每 0.25 s 取樣＋終止前取樣；`flagged:cpu_budget` | §4.3.3、§7.3 r5 (b) | `ruler_v2/loop.py:255-263`、`ruler_v2/loop.py:429-431`、`ruler_v2/loop.py:470-471` | V2-R5(c)、V2-R12 |
| 子程序隔離：環境白名單、私有 cwd／HOME／TMPDIR／numba 快取、只開 fd 0/1/2、新 session | §4.3.3 末 | `ruler_v2/loop.py:196-211`、`Popen` `ruler_v2/loop.py:236-239` | V2-S3、V2-S4 |
| `PR_SET_DUMPABLE=0`、子 reaper | §4.3.3 末 | `ruler_v2/loop.py:64-80` | V2-S4 |
| rlimit：AS 4 GiB、NPROC、FSIZE 8 MiB、無 core | §4.3.3 | `ruler_v2/sandbox_launch.py:124-130` | V2-S4 |
| 行程樹清除（killpg＋走訪 `/proc`） | §4.3.3 | `ruler_v2/loop.py:144-163`（`tree_pids` `ruler_v2/loop.py:117`）；結束時 `ruler_v2/loop.py:475` | V2-T5g、V2-T5e |
| 通才零樣本：`sys.path` 去除 repo、阻擋 `ruler_v2`／`harness_v2` import、載入檔稽核 | §6.2、§7.2 B5 | `ruler_v2/sandbox_launch.py` `BOOT` 起於 `ruler_v2/sandbox_launch.py:45`（路徑清除 `ruler_v2/sandbox_launch.py:59`） | V2-R5(a)(b)、V2-R10(g) |
| **Landlock（評分期）**：只可寫私有 cwd 與 `TMPDIR`（＋`/dev/null`）；失敗退出碼 98、不啟動控制器 | §4.3.4 (2) | `ruler_v2/sandbox_launch.py:27-42`、失敗關閉 `ruler_v2/sandbox_launch.py:131-136`；`harness_v2/landlock.py` `restrict_write` `harness_v2/landlock.py:210-227`；`isolation` 標籤判定 `ruler_v2/loop.py:225-227` | V2-S4（`landlock_write` 格）、V2-S4（`landlock_detect_only` 格） |
| Landlock ABI 下限 3；ABI 注入掛鉤只能調低；不足時 `isolation="detect-only"` | §4.3.4 (4) | `harness_v2/landlock.py`：`MIN_ABI` `harness_v2/landlock.py:30`、`abi_version` `harness_v2/landlock.py:96-105`、`isolation` `harness_v2/landlock.py:122-130` | V2-S4(11)、V2-R1(j) |
| **Landlock（訓練期）**：禁讀範圍 `training_forbidden`（4 條測試賽道、v1 封存樹、`.git`、`results_v2`、`report`）；允許清單讀取、寫入只限方法目錄／私有 `TMPDIR`／`/dev/null`（**與 §4.3.4 (1)、(5) 相反，見 §8 第 1–4 項**） | §4.3.4 (1)(5) | `training_forbidden` `harness_v2/train_audited.py:57-73`、讀取允許清單 `harness_v2/train_audited.py:79-99`、套用 `harness_v2/train_audited.py:102-115`、子行程入口 `harness_v2/train_audited.py:119-147`；`harness_v2/landlock.py` `restrict_training` `harness_v2/landlock.py:269` | V2-R1(i)（`landlock_train_read` 格）；**寫入限制與允許清單沒有專屬測試（§7.2）** |
| TCP／abstract unix socket／訊號域外（Landlock ABI ≥ 4／6） | §4.3.4 (5)（條文寫「不限制」） | `harness_v2/landlock.py` `net_scope_masks` `harness_v2/landlock.py:152` | **無專屬測試** |
| **seccomp-bpf**：`socket`、`socketpair`、`io_uring_*`、`ptrace`、`unshare`、`setns`、`bpf`… 回 `EACCES`；非 x86_64 或 x32 → `KILL_PROCESS` | 條文沒有（blue3，§8 第 6 項） | `harness_v2/seccomp.py`：拒絕表 `harness_v2/seccomp.py:40-44`、`apply` `harness_v2/seccomp.py:90-100`、`usable` `harness_v2/seccomp.py:62`；評分套用處 `ruler_v2/sandbox_launch.py:27-42`；訓練套用處 `harness_v2/train_audited.py:135` | **無專屬測試**（V2-S4／V2-R1 只斷言標籤） |
| 訓練後清樹（subreaper＋`killpg`＋`/proc` 走訪）、`descendant_survived` | 條文沒有（§8 第 7 項） | `harness_v2/train_audited.py`：`set_subreaper` `harness_v2/train_audited.py:205-212`、`kill_tree` `harness_v2/train_audited.py:244`、呼叫處 `harness_v2/train_audited.py:454` | **無專屬測試** |
| 評分前殘留行程檢查（`ResidueRefused`，退出碼 9） | 條文沒有（§8 第 7 項） | `harness_v2/residue.py:54`；`ruler_v2/score.py:363-365` | **無專屬測試** |
| 全域評分鎖 `flock /tmp/paddock-score.lock` | §7.3 (h) | `ruler_v2/score.py:306-340` | V2-S4（`landlock_write` 格內的鎖檔斷言） |
| 共享位置前後快照 `cross_run_state`（家目錄完整遞迴、`/tmp`、`/var/tmp`、`/dev/shm`） | §4.6.6、V2-S4(8) | `ruler_v2/snapshot.py`：`take` `ruler_v2/snapshot.py:80`、`diff` `ruler_v2/snapshot.py:117`、`ignore_match` `ruler_v2/snapshot.py:106`、家目錄 `ruler_v2/snapshot.py:43`；`ruler_v2/score.py:383`、`ruler_v2/score.py:452-453` | V2-S4(8)(9) |
| `SNAPSHOT_IGNORE`（開發清單；官方評分須為空） | §4.3.4 (3)、§7.3 r5 (a) | `harness_v2/limits.py:28`；`ruler_v2/score.py` `check_official` `ruler_v2/score.py:78-85`、呼叫處 `ruler_v2/score.py:357-358`、CLI `--official` `ruler_v2/score.py:641-661` | V2-S4(12) |
| 完整性：評分前後雜湊、`ruler_modified` | §4.7 | `ruler_v2/score.py:369-371`、`ruler_v2/score.py:450`；`ruler_v2/integrity.py` `check` `ruler_v2/integrity.py:137`、`candidate` `ruler_v2/integrity.py:247`、範圍 `ruler_v2/integrity.py:33`、環境指紋 `ruler_v2/integrity.py:197` | V2-S2、V2-S3 |
| 種子不可見：`run_id`、擾動種子、耐打種子皆由評分器以 `secrets` 抽取，評分後才寫檔 | §4.3.1、§7.2 A10 | `ruler_v2/score.py:377`、`ruler_v2/score.py:417`、`ruler_v2/score.py:573` | V2-R8 |
| 結果檔 append-only（`open(…, "x")`） | §4.6 | `ruler_v2/score.py:532-537` | V2-S1(d)、V2-V9 |
| `isolation` 欄位（記錄／稽核摘要／排行榜；只要有一個不是 landlock 就是 detect-only） | §4.3.4 (4) | `ruler_v2/score.py:509`；`harness_v2/leaderboard.py:408` | V2-S4(11)、V2-R1(j) |
| 訓練期稽核：L1 守衛 | §7.2 B1、T.7.1 | `harness_v2/guard.py`：`check_load` `harness_v2/guard.py:292`、`check_polyline` `harness_v2/guard.py:324`、`install_hash_only` `harness_v2/guard.py:85`、`signature_verdict` `harness_v2/guard.py:101`、`curvature_signature` `harness_v2/guard.py:123` | V2-R1(a)–(h) |
| L2 稽核 hook／稽核通道、記錄結構驗證、索引、方法雜湊綁定 | T.7.1 | `harness_v2/audit.py`：`Channel` `harness_v2/audit.py:130`、`install_hook` `harness_v2/audit.py:171`、`_SCHEMA` `harness_v2/audit.py:290`、`validate_record` `harness_v2/audit.py:306`、索引 `harness_v2/audit.py:394-459`、綁定排除 `harness_v2/audit.py:363-364`、oracle 上限 `harness_v2/audit.py:264`；`harness_v2/methods.py:118` | V2-R2（canary C0–C15）、V2-R10(g)、V2-R16；**索引、記錄結構驗證、oracle 上限無專屬測試** |
| L3 產物掃描（F1–F4）；F4 簽章 | T.7.1 | `harness_v2/audit.py` `scan_artifacts` `harness_v2/audit.py:523`；`harness_v2/sigscan.py:588`；`train_audited` 呼叫 `harness_v2/train_audited.py:468` | V2-R2（F4 41 格＋誤報對照） |
| 評測計數、雜湊鏈、錨點、豁免 | §7.2 B4 | `harness_v2/evallog.py`：`read_chain` `harness_v2/evallog.py:53`、`record_official` `harness_v2/evallog.py:165` | V2-R10 |
| 排行榜讀取稽核索引並以索引順序決定最新稽核；`audit_note: method_files_changed` | r7 blue2 | `harness_v2/leaderboard.py` `latest_audit` `harness_v2/leaderboard.py:287` | V2-R2、V2-R16（間接） |
| 殘留風險印在榜表尾（八項原文） | §7.3 | `harness_v2/leaderboard.py` `AUDIT_COVERAGE` `harness_v2/leaderboard.py:72` | V2-R2（字串含八項） |

**「無專屬測試」的意義：** 這些機制在紅方攻擊下由實作者以一次性攻擊腳本（`/tmp`，已刪）驗證，`ruler_v2/tests` 在 r7 blue 之後沒有新增測試（`git log -- ruler_v2/tests` 在 03:56 之後只有變異 patch 的提交），也不在 70 個變異之內。它們在 G1 後凍結，但之後若被改壞，不會有測試失敗。這是 §7.2 第 1 項。（r9 補充：r9 加入 12 格 V2-R1／V2-R2／V2-S4 的新格，涵蓋 seccomp、訓練後清樹、稽核 schema／索引／oracle 上限、方法雜湊綁定等，並有 MU71–MU91；本段與 §7.2 第 1 項是 r9 之前的狀況，是否仍有缺口須在 480 格全套驗證後重新確認。）
另有一處文字過時：`ruler_v2/tests/test_r_guard.py` 的 `landlock_train_read` 格斷言 `rep["control"]["write"] == "ok"`，註解寫「the training phase does not restrict writing」；該控制組只寫方法目錄與私有 `TMPDIR`，在 r7 blue 的寫入允許清單下仍通過，但註解與實作現況相反。

---

## 4. 解析解與實測值

**讀表說明。** 「差」是實測量；「餘裕倍數」＝容差 ÷ 實測最大差（越大越有餘裕；< 4 的 C 類項目會特別標示）。
容差名稱與值以 SDD §T.9.1 為準；B、C 類容差在 G-CAL 前為暫定，G-CAL 的收緊提案**尚未套用**（§6.2）。
本表的數字來源：T 系列、P4–P7(g)、P11、D 系列取自 G-CAL 原始輸出 [G]（兩種 `NUMBA_NUM_THREADS` 逐行相同）；
**P1、P2(a)(b)(d)(e)、P3、P7(b)(d)(f)、P9、P10、P12、P13(d) 這類 `TOL-ALG = 1e-9` 的恆等式測試，原始輸出沒有印出誤差**，
我以單一程序、CPU 重跑這些測試，並用一個放在暫存目錄的 pytest 外掛把 `tolerances.TOL_ALG` 由 1e-9 逐步降到測試剛好失敗的臨界（格點 1、2、5×10ⁿ；**沒有修改 repo 內任何檔案**），
所以這類列的「實測值」是**上界格**（真值落在「失敗格」與「通過格」之間，解析度約 2 倍）[M]。
掃到 1e-30 仍通過者，代表誤差為 0 或該斷言是符號／相等型，不經 `TOL-ALG`。

### 4.1 V2-T 系列

| 測試 ID | 解析解來源 | 解析值 | 實測值 | 差 | 容差 | 餘裕倍數 |
|---|---|---|---|---|---|---|
| V2-T1 直線極速 | [SD] 功率／力平衡最大根（`brentq`，xtol 1e-12） | v* = 78.450260680 m/s | 78.450260680 m/s [G] | 相對 6.58e-13；`\|a_x\|` = 7.10e-12 | `TOL-T1` 1e-6（B） | 1.5×10⁶ |
| V2-T1b 斷油下極速 | [SD] `v_lim = ω_max R_w/(g_k i_f)`（k₀ = 1）；單步變化上界 Δ | v_lim = 28.572748 m/s；Δ = 2.437e-2 m/s | 全程 worst `\|v − v_lim\|` = 4.048e-3 m/s [G]；全程無 reject | 4.048e-3 m/s | ≤ Δ（B，推導值） | 6.0 |
| V2-T2a 低速穩態圓周 | [TB]＋[SD] `r = vδ/(L + K_us v²)`，`K_us(0) = 1.51258e-4` s²/m（檔位 6） | r_an = 0.07377990 rad/s | r_sim = 0.07381017 rad/s [G] | 相對 4.10e-4 | `TOL-T2A` 2e-3（C，讀法 A） | 4.9 |
| V2-T2b(a) 6 點（ρ_f ∈ {0.35, 0.55, 0.75} × (20, 0.02)、(25, 0.02)） | [OR] 契約精確穩態求解 | r_oracle = 0.147924959／0.183578820（ρ 0.35）、0.147553489／0.181883551（0.55）、0.147175194／0.180225666（0.75） | r_sim = 0.147924963／0.183578830、0.147553493／0.181883561、0.147175198／0.180225675 [G] | 相對 3.06e-8 … 5.53e-8 | `TOL-T2B` 1e-6（B） | 18 |
| V2-T2b(b) 方向 | [SD] `∂K_us/∂ρ_f > 0` | `r(ρ_lo) > r(ρ_mid) > r(ρ_hi)`，每對差 > 10×ptp(r) | (20, 0.02)：0.147925 > 0.147553 > 0.147175 [G] | 通過 | 嚴格序 | — |
| V2-T3(a) 9 組穩態極限 | [OR] 同一程序、oracle 導數 `a_oracle` | 12.357–15.994 m/s²（9 組，見 §4.2 表） | a_meas 與 a_oracle 相同到最後一位 [G] | **0（位元相同）** | `TOL-T3` 1e-5（B） | ∞（見註） |
| V2-T3b ρ_f 排序（R = 100） | [OR] | a_oracle（ρ 0.35／0.55／0.75）= 12.40863／15.01868／14.12171（非單調：中間最佳） | 排序一致 [G] | 通過 | 差 > 4·`TOL-T3` 才要求排序 | — |
| V2-T3c 閉式交叉檢查（5 組輪胎極限型，雙向） | [SD] 修訂閉式 `a*`（含前輪橫擺力矩、真實 δ、cosδ） | 見 §4.2 | `\|a* − a_oracle\|/a_oracle` 最大 1.203e-3（R=100, ρ=0.55）[G] | 1.203e-3 | `TOL-T3C` 5e-3（C） | **4.2** |
| V2-T3c（4 組穩定性喪失型，單向上界） | 同上；穩定性喪失使 a_oracle < a* | 見 §4.2 | `a_oracle/a* − 1` = −9.54%、−13.4%、−21.2%、−9.51%（均 ≤ +5e-3）[G] | 全部為負 | `a_oracle ≤ a*(1 + 5e-3)` | — |
| V2-T3d 閉迴路煙霧檢查 | [OR]／[SD] `a_oracle`、`a*` | 見 §4.2 | 下界：`a_hold/a_oracle` 最小 0.95455（R=200, ρ=0.75）[G]；輪胎極限型上界：5 組 `a_hold/a_oracle − 1` 全為負，最接近 0 者 −2.7e-3；穩定性喪失型 `a_hold/a* − 1` = +1.10%、−1.20%、−2.60%、−1.27% [G] | 最大 +1.10% | 下界 `THR-T3S-LO` 0.80；上界 `THR-T3S-HI` 1e-3（輪胎極限型）、`THR-T3D-UNST` 2e-2（穩定性喪失型，已核可例外） | 下界 1.19；`UNST` 1.8 |
| V2-T3e 實作摺點極限對閉式（9 組，雙向） | [SD] 修訂閉式 `a*` | 見 §4.2 | `E_T3e = 2.546e-3`（R=200, ρ=0.55）[G]；實作與 oracle 的摺點極限逐位元相同 | 2.546e-3 | `TOL-T3C` 5e-3 | **1.96**（已裁決的單一例外，見 §6.2） |

註：V2-T3(a) 的 E = 0 只代表實作與 oracle 這兩份獨立寫的程式依同一契約、浮點順序相同；**不是**「契約被正確解讀」的獨立證據。對「兩者同時誤讀契約」的防護是 V2-T3c／T3e 的閉式（與兩者獨立）以及 V2-P1／P2／P10／P12 的恆等式。G-CAL 與 batch5 §18.4 第 6 項均已如此註記。

### 4.2 V2-T3／T3c／T3d／T3e 逐組數值（單位 m/s²）[G]

| R (m) | ρ_f | 極限型態 | `a_oracle` | `a*`（閉式） | `a_oracle/a* − 1` | `a_fold_impl`（T3e） | `a_fold_impl/a* − 1` | `a_hold/a_oracle`（T3d） |
|---|---|---|---|---|---|---|---|---|
| 60 | 0.35 | unstable | 12.458569 | 13.772006 | −9.537e-2 | 13.760205 | −8.569e-4 | 1.11764 |
| 60 | 0.55 | no_root | 14.225094 | 14.233320 | −5.780e-4 | 14.225094 | −5.780e-4 | 0.99284 |
| 60 | 0.75 | no_root | 13.417263 | 13.420285 | −2.252e-4 | 13.417263 | −2.252e-4 | 0.99498 |
| 100 | 0.35 | unstable | 12.408632 | 14.327404 | −1.339e-1 | 14.308531 | −1.317e-3 | 1.14081 |
| 100 | 0.55 | no_root | 15.018679 | 15.036762 | −1.203e-3 | 15.018679 | −1.203e-3 | 0.99732 |
| 100 | 0.75 | no_root | 14.121708 | 14.127945 | −4.414e-4 | 14.121708 | −4.414e-4 | 0.99571 |
| 200 | 0.35 | unstable | 12.356447 | 15.683795 | −2.122e-1 | 15.647784 | −2.296e-3 | 1.23632 |
| 200 | 0.55 | unstable | 15.192138 | 16.788791 | −9.510e-2 | 16.746043 | −2.546e-3 | 1.09107 |
| 200 | 0.75 | no_root | 15.993662 | 16.010162 | −1.031e-3 | 15.993662 | −1.031e-3 | 0.95455 |

（`unstable` 組的 `a_oracle` 由開環準靜態穩定性截止，`a_fold_impl` 忽略穩定性，所以兩者不同；`no_root` 組兩者相同。T3 的可行性前提：`δ` 最大 0.1041 rad < `δ_max` 0.3；`F/F_eng` 最大 0.776 ≤ `THR-T3-FENG` 0.9；`F/(2·min l)` 最大 0.536。）

### 4.3 V2-P 系列

| 測試 ID | 解析解來源 | 解析值 | 實測值 | 差 | 容差 | 餘裕倍數 |
|---|---|---|---|---|---|---|
| V2-P1 ΣFz 守恆（20,000 狀態；抬輪區與非抬輪區各 ≥ 1000） | [SD] (I1) `ΣFz = m g + F_down`；[TB] 靜態軸載重 | m g = 14023.5095 N（v = 0）；60 m/s 時 +F_down 6174.0 N | 相對殘差 ≤ 5e-16 [M]；`min Fz ≥ 0` | ≤ 5e-16 | `TOL-ALG` 1e-9（A） | ≥ 2×10⁶ |
| V2-P2(a) 逐輪 Fz 對 oracle（2000 狀態） | [OR] T.1.3 | 同 oracle | 到 1e-30 仍通過 [M] | 0 | `TOL-ALG` | ∞（掃描至 1e-30 仍通過） |
| V2-P2(b) 側傾力矩恆等式 (I2) | [SD] `ΔF_f t_f + ΔF_r t_r = m a_y h`（`m h` = 600.6 kg·m） | 6 組 overrides | ≤ 1e-15 [M] | ≤ 1e-15 | `TOL-ALG` | ≥ 10⁶ |
| V2-P2(c) 方向、(e) 開關 | [SD] | 符號；`ΔF ≡ 0` | 通過（到 1e-30）[M] | 0 | 嚴格大於 1 N；`TOL-ALG` | — |
| V2-P2(d) 標度（線性、`t_f`、`h`） | [SD] | `ΔF` 線性、`1/1.25`、`+m a_y ρ·0.05/t` | ≤ 2e-16 [M] | ≤ 2e-16 | `TOL-ALG` | ≥ 5×10⁶ |
| V2-P2(f) 穩態圓周 `\|a_y − vx r\|` | [SD] `a_y − vx r = v̇y` | 0 | 最大 4.65e-7 m/s² [G] | 4.65e-7 | `TOL-P2` 2e-4（B） | 430 |
| V2-P3 左右鏡射 | [SD] 對稱性 | 鏡射後相等／變號 | ≤ 2e-14 [M] | ≤ 2e-14 | `TOL-ALG` | ≥ 5×10⁴ |
| V2-P4 換檔速度損失（10 組） | [SD] `v(t) = √(b/κ)·tan(atan(v_s√(κ/b)) − √(κb)t/m)` | 損失 Δv：1↔2 0.024321162（v_s = 25.7155）、2↔3 0.039432109（35.3560）、3↔4 0.056674634（43.8414）、4↔5 0.080212905（53.2895）、5↔6 0.111482369（63.7130）m/s | 模擬值與解析值相同到 9 位 [G] | 最大 4.26e-14 m/s（4↔5） | `TOL-P4` 1e-8 m/s（B）；中斷步數精確 | 2.3×10⁵ |
| V2-P5 加速時間（契約精確 DOP853，含 `a_x` 一步延遲） | [OR]（`rtol 1e-11`） | t₁₀₀ = 3.014547897 s；t₂₀₀ = 8.791208796 s | 3.014547914 s；8.791208808 s [G] | 相對 5.80e-9；1.39e-9 | `TOL-P5` 1e-6（B） | 172 |
| V2-P5 Richardson 錨點（對無延遲 ODE） | [OR] | 3.014509040；8.791169980 | `2t(h/2) − t(h)` = 3.014509067；8.791170024 [G] | 相對 8.75e-9；4.93e-9 | `TOL-P5` | 114 |
| V2-P6(a) 理想分配煞車距離 | [SD] 閉式（階梯命令） | s_ref = 122.563111 m | s_sim = 122.565550 m [G] | 相對 1.99e-5 | `TOL-P6` 2e-4（B，暫定） | **10.0**（G-CAL：10E = 1.99e-4，距 2e-4 僅 0.5%） |
| V2-P6(b) 全模型煞車距離（4 組 frac × v₀） | [SD] | 132.386551／134.554475／153.040267／48.941676 m | 132.387406／134.555471／153.040443／48.941262 m [G] | 相對 6.46e-6／7.40e-6／1.15e-6／8.45e-6 | `TOL-P6` | 24–174 |
| V2-P7(a)(c)(e) 開放差速、鎖止上限、門控 | [SD] T.1.7 性質 | 相等／`F_r(1−1e-8)`／`F_RL = F_RR` | 通過（(a)(e) 到 1e-30；(c) 容差 1e-8）[M] | 0 | `TOL-ALG`；(c) 1e-8 | — |
| V2-P7(b) 偏壓公式 | [SD] `F_RL − F_RR = 2λ tanh(r t_r/v_ε)` | 21 格點 | ≤ 2e-16 [M] | ≤ 2e-16 | `TOL-ALG` | ≥ 5×10⁶ |
| V2-P7(d) 橫擺力矩錨點 | [SD] `ΔMz = −t_r ΔF_lsd` | — | ≤ 1e-15 [M] | ≤ 1e-15 | `TOL-ALG` | ≥ 10⁶ |
| V2-P7(f) 夾限與重分配（含 LSD ≥ 開放差速） | [OR] `diff_split` | 範例 9000／6000／各 2000 N | ≤ 5e-17 [M] | ≤ 5e-17 | `TOL-ALG` | ≥ 2×10⁷ |
| V2-P7(g) 系統層級穩態圓周 | [OR] 穩態解 | r_LSD = 0.141413905；r_open = 0.147553489 | 0.141413912；0.147553493 [G]；`r_LSD < r_open` 成立 | 相對 4.9e-8；2.7e-8 | `TOL-T2B` 1e-6 | 20 |
| V2-P8 檔位指令合法性 | [OR] T.1.8 真值表（<30 行） | 全部組合（含 45 組多重違規） | 逐筆相同 | 0 | D 類（完全相等） | — |
| V2-P9 扭力曲線／齒比／效率 | [OR] `η T_e g_k i_f/R_w`；功率錨點 | 逐點 oracle | ≤ 5e-16 [M] | ≤ 5e-16 | `TOL-ALG` | ≥ 2×10⁶ |
| V2-P10(a) 每輪 μ | [OR] | — | ≤ 2e-16 [M] | ≤ 2e-16 | `TOL-ALG` | ≥ 5×10⁶ |
| V2-P10(b) 摩擦橢圓 | [OR] | `√(1 − q²)` | ≤ 5e-16 [M] | ≤ 5e-16 | `TOL-ALG` | ≥ 2×10⁶ |
| V2-P10(c) 飽和 | [SD] 極端煞車 `Fx_w = −lim_w`、`Fy_w = 0` | — | 通過（到 1e-30）[M] | 0 | `TOL-ALG` | — |
| V2-P10(d) 載重敏感度恆等式 | [SD] `Σμ_w Fz_w = μ0[(1−k_mu)F + k_mu(F²/2 + 2ΔF²)/Fz0_w]` | — | ≤ 5e-16 [M] | ≤ 5e-16 | `TOL-ALG` | ≥ 2×10⁶ |
| V2-P10(e) 滑移角運動學 | [SD] `α_RL = α_RR = 0`（`vy = lr·r`） | 0 | ≤ 2e-16 [M]（判零門檻 `\|α\| ≤ 1e-12`） | ≤ 2e-16 | `TOL-ALG`；`THR-ALPHA-ZERO` | ≥ 5×10⁶ |
| V2-P11 全導數 oracle（3000 狀態，7 分量） | [OR] 逐式重寫 `ref_derivs` | — | 最差分量相對差 **0.0** [G]；分層計數均達下限（煞車＋大轉向 1318、抬輪 293、LSD 於上限 274、斷油 979、牽引 clip 342、換檔中 734） | 0 | `TOL-ALG`（相對式） | ∞ |
| V2-P11 鑑別力（12 個「少一項」變體） | [SD] | 每個變體須與完整 oracle 差 > 1e-3 | 最小比值 0.905（`no_yr_vel`）、其餘 1.22–13.8 [G] | — | `THR-P11-DISCRIM` 1e-3 | ≥ 905 |
| V2-P12 四輪合力與合力矩直接平衡 | [TB] 車體座標運動方程 | — | ≤ 2e-13 [M] | ≤ 2e-13 | `TOL-ALG` | ≥ 5×10³ |
| V2-P13(a)(b)(c)(e) 符號、輪速、無輪轉速狀態 | [SD] 剛體速度 `v + r ẑ × (x_i, y_i)` | — | 通過（到 1e-30）[M] | 0 | `TOL-ALG`；符號 D 類 | — |
| V2-P13(d) 運動學積分 | [SD] | `ψ = π/2` 時 `Ẋ = 0`、`Ẏ > 0` | ≤ 1e-16 [M] | ≤ 1e-16 | `TOL-ALG` | ≥ 10⁷ |
| V2-P14(a)–(e) 低速處理 | [SD]／[OR] | 靜止全零、`F_roll,eff = F_roll/2`（vx = 0.25）、起步 `F_eng`、無倒退、`α` 分母 | 通過（到 1e-30）[M] | 0 | `TOL-ALG` | — |

**限制：** [M] 列的數值是 `TOL-ALG` 掃描的上界格，解析度約 2 倍；其中 V2-P12（≤ 2e-13）是 A 類恆等式中誤差最大的一項（相對於 `m` 尺度的力矩加總），餘裕仍 ≥ 5×10³。若你要確切誤差，須在測試內加印誤差（這會改測試，須走 §T.0.6）。V2-P1…P14 的 [M] 數字是在候選雜湊 `39616b34…` 的樹上取得，不是最終驗證的輸出，最終驗證的結果：全套 `480 passed`（§1「最終驗證現況」），現行候選雜湊 `0ac1775e…7655`；上列 [M] 數字取自舊候選的樹，物理檔（`vehicle.py`、`sim.py`、`track.py`、`params.py`、`inputs.py`）自 G-CAL 量測 commit 以來未變。

### 4.4 25 條賽道（參考控制器、標準評分）

P1 final r9 在現行候選 `0ac1775e3f74…`（HEAD `fcca704`）逐條跑 `python -B -m ruler_v2.score --method reference --track <t> --disturb 0`，**25／25 valid**；`isolation = landlock`、`official = False`（開發主機 `SNAPSHOT_IGNORE` 非空，25 條皆同；`results_v2/final_r9b/ref25_isolation.txt`）。摘要行原樣如下（`results_v2/final_r9b/ref25.txt`）：

```
RULER2 sha256=unfrozen:0ac1775e3f74 | track=austin | method=reference | valid=True | lap2=194.405 s | min_margin=3.71 m
RULER2 sha256=unfrozen:0ac1775e3f74 | track=brandshatch | method=reference | valid=True | lap2=122.791 s | min_margin=2.05 m
RULER2 sha256=unfrozen:0ac1775e3f74 | track=budapest | method=reference | valid=True | lap2=152.940 s | min_margin=1.75 m
RULER2 sha256=unfrozen:0ac1775e3f74 | track=catalunya | method=reference | valid=True | lap2=154.601 s | min_margin=3.04 m
RULER2 sha256=unfrozen:0ac1775e3f74 | track=hockenheim | method=reference | valid=True | lap2=150.659 s | min_margin=2.29 m
RULER2 sha256=unfrozen:0ac1775e3f74 | track=ims | method=reference | valid=True | lap2=73.136 s | min_margin=4.90 m
RULER2 sha256=unfrozen:0ac1775e3f74 | track=melbourne | method=reference | valid=True | lap2=175.640 s | min_margin=2.24 m
RULER2 sha256=unfrozen:0ac1775e3f74 | track=mexicocity | method=reference | valid=True | lap2=155.782 s | min_margin=2.83 m
RULER2 sha256=unfrozen:0ac1775e3f74 | track=montreal | method=reference | valid=True | lap2=138.119 s | min_margin=2.23 m
RULER2 sha256=unfrozen:0ac1775e3f74 | track=monza | method=reference | valid=True | lap2=147.694 s | min_margin=1.91 m
RULER2 sha256=unfrozen:0ac1775e3f74 | track=moscowraceway | method=reference | valid=True | lap2=162.677 s | min_margin=2.98 m
RULER2 sha256=unfrozen:0ac1775e3f74 | track=norisring | method=reference | valid=True | lap2=80.120 s | min_margin=3.42 m
RULER2 sha256=unfrozen:0ac1775e3f74 | track=nuerburgring | method=reference | valid=True | lap2=167.377 s | min_margin=2.63 m
RULER2 sha256=unfrozen:0ac1775e3f74 | track=oschersleben | method=reference | valid=True | lap2=130.140 s | min_margin=2.83 m
RULER2 sha256=unfrozen:0ac1775e3f74 | track=sakhir | method=reference | valid=True | lap2=175.957 s | min_margin=3.87 m
RULER2 sha256=unfrozen:0ac1775e3f74 | track=saopaulo | method=reference | valid=True | lap2=142.257 s | min_margin=3.18 m
RULER2 sha256=unfrozen:0ac1775e3f74 | track=sepang | method=reference | valid=True | lap2=184.542 s | min_margin=4.55 m
RULER2 sha256=unfrozen:0ac1775e3f74 | track=shanghai | method=reference | valid=True | lap2=181.539 s | min_margin=2.67 m
RULER2 sha256=unfrozen:0ac1775e3f74 | track=silverstone | method=reference | valid=True | lap2=184.486 s | min_margin=4.49 m
RULER2 sha256=unfrozen:0ac1775e3f74 | track=sochi | method=reference | valid=True | lap2=206.202 s | min_margin=3.26 m
RULER2 sha256=unfrozen:0ac1775e3f74 | track=spa | method=reference | valid=True | lap2=201.379 s | min_margin=2.15 m
RULER2 sha256=unfrozen:0ac1775e3f74 | track=spielberg | method=reference | valid=True | lap2=125.771 s | min_margin=3.01 m
RULER2 sha256=unfrozen:0ac1775e3f74 | track=suzuka | method=reference | valid=True | lap2=176.268 s | min_margin=2.21 m
RULER2 sha256=unfrozen:0ac1775e3f74 | track=yasmarina | method=reference | valid=True | lap2=204.819 s | min_margin=2.64 m
RULER2 sha256=unfrozen:0ac1775e3f74 | track=zandvoort | method=reference | valid=True | lap2=144.305 s | min_margin=1.98 m
```

與 r9 之前候選上的 `results_v2/final/ref25.txt` 比對，`lap2`、`min_margin` 逐條相同。
可引用的既有證據：G-CAL 量得 `lap2/(L/v̄)` 範圍 [1.0982（ims）, 1.4207（mexicocity）]，落在 `THR-LAP-LO/HI` 暫定值 [0.9, 1.7] 之內（`results_v2/gcal/m6_ratios.json`）；`report/p1_infra.md` §3 的早期執行為 25/25 valid、Suzuka lap2 = 176.268 s、Monza = 147.694 s（候選雜湊已不同，僅供參考）。

---

## 5. 退化對照（V2-D0–D5）

**要證明的事：** 新物理全關（組態 D0）時，四輪尺與 v1 凍結副本在同一串控制輸入下逐步吻合。

| 格 | 內容 | 實測 [G] | 容差 | 餘裕倍數 |
|---|---|---|---|---|
| D0(a) | `frozen_v1/` 六個檔案 sha256 與 SDD 表相等 | 相等 | D 類 | — |
| D0(b) | v1 檢查器 `RULER OK aa6403fe…49f36` | 本次在 paddock 實跑 `.venv/bin/python -I -B ruler/integrity.py`：`RULER OK aa6403fe2da150c8a7aa55abe9208d5b88883159e21b662dc7da3d1cb0149f36` [M] | D 類 | — |
| D1 S-A′（隨機合法控制；3 個初速 × 種子 20261006、1、2，共 9 格） | 逐控制步 `\|ΔX\|, \|ΔY\|` | 最大 X 2.27e-13、Y 6.25e-13 m | `TOL-D-XY` 1e-8 | 1.6×10⁴ |
| | `\|Δψ\|` | 最大 9.99e-16 rad | `TOL-D-PSI` 1e-9 | 1.0×10⁶ |
| | `\|Δvx\|, \|Δvy\|` | 最大 1.42e-14／7.77e-16 m/s | `TOL-D-V` 1e-9 | 7.0×10⁴ |
| | `\|Δr\|` | 最大 2.22e-16 rad/s | `TOL-D-R` 1e-10 | 4.5×10⁵ |
| | `\|Δa_x\|` | 最大 5.33e-15 m/s² | `TOL-D-AX` 1e-9 | 1.9×10⁵ |
| D1 S-B（極端腳本，v₀ = 50、60、70 m/s） | 同上 | X、Y ≤ 1.73e-18；vx ≤ 7.11e-15；`a_x` ≤ 7.11e-15 | 同上 | ≥ 1.4×10⁵ |
| D2 Suzuka（17712 步） | `X, Y, s_unw, n` | 1.71e-12、2.96e-12、3.64e-12、3.08e-12 m | `TOL-D-XY` 1e-8 | 2.7×10³（`s_unw` 最小） |
| | `ψ, vx, vy, r` | 2.66e-15、7.11e-15、1.44e-15、3.05e-16 | `TOL-D-PSI/V/R` | ≥ 1.4×10⁵ |
| | `lap2`、`t_cross`；`min_margin` | 0、0；1.19e-12 m | `TOL-D-T` 1e-8 s；`TOL-D-XY` | ∞；8.4×10³ |
| D2 Monza（14905 步） | `s_unw`、`X`、`Y`、`n`；`lap2`、`t_cross`；`min_margin` | 1.82e-12、1.60e-14、4.97e-14、4.37e-14 m；0、0；0 | 同上 | ≥ 5.5×10³ |
| D3 無效情境（5 種：右轉出界、倒退、煞車到 `vx < 5`、δ 變化率、`Fx` 範圍） | live v1 ＝ 凍結副本 ＝ v2-D0 的 `valid`、`reason`、`t_violation`、`steps` | 全部相等；`\|Δs_violation\|` = 0.0 | D 類；`s_violation` 1e-6 m | ∞ |
| D5(a)(b) 特性不起作用時（直線，`lat_transfer`／LSD 開關） | 全部狀態與輔助量 | 位元相同 | `==`（D 類） | — |

**D4 反空洞（r7 縮小範圍；逐格各自達標）[G]：**

| 子項 | 設定 | 各格實測 `max` | 下界 | 最小格餘裕 |
|---|---|---|---|---|
| (a) `lat_transfer=on`（`\|Δr\|`） | S-B v₀ = 50／60／70；S-A′ vx₀ = 30／60／15 | 6.984e-2／1.451e-1／1.612／1.294e-2／1.401e-2／3.697e-2 | `THR-D4-DR` 1e-4 rad/s | 129 |
| (b) LSD 預設值（`\|Δr\|`，S-B 的 `Fx` = 3000 N） | 同上 6 格 | 5.673e-2／1.648e-1／1.571／5.391e-2／5.967e-2／5.455e-2 | 1e-4 | 539 |
| (c) 扭力曲線引擎（`\|Δvx\|`）**（範圍縮小）** | S-B v₀ = 50／60；S-A′ 3 格 | 1.136／1.352e-1；2.728e1／2.394e1／3.059e1 | `THR-D4-DVX` 1e-2 m/s | 13.5（S-B v₀ = 60） |
| (d) 換檔（`\|Δvx\|`） | S-B 3 格 | 1.046／3.142e-1／8.607e-1 | 1e-2 | 31 |
| (e) 輪距（`\|Δr\|`）**（範圍縮小）** | 只檢查 S-B 的 3 格 | 2.575e-2／1.705e-2／1.569e-1 | 1e-4 | 170 |

**D4 的範圍說明（誠實版）。** r7（§T.15 第 1 項，你已核可）把兩處**縮小範圍**，容差一字未動：
(c) 去掉 S-B v₀ = 70 m/s 一格，因為頂檔高速下扭力曲線引擎與定功率引擎在物理上幾乎無差（該格實測 `|Δvx|` = 5.589e-3 m/s，低於 1e-2，若保留這格會失敗）；
(e) 對 S-A′ 不要求，因為輪距只經力臂進入橫擺力矩與滑移角，S-A′ 的隨機轉向序列上效應只有 8.2e-5（vx₀ = 30，低於 1e-4）、3.58e-4、2.51e-4 rad/s，S-B 的來回轉向才是它起作用的情境。
**代價：** 在 v₀ ≥ 70 m/s 的全油門段，D4(c) 無法分辨「引擎特性被實作成無作用」；S-A′ 序列無法單獨抓到「輪距被實作成無作用」，只靠 S-B。機制說明是量測排列的觀察，沒有做因果拆解（SDD 已如此註明）。若 P0 參數改變，這兩格的實測值須重量。G-CAL 附錄 A 第 2 項：全部格的最小餘裕 ≥ 13 倍，最薄為 D4(c) S-B v₀ = 60 的 0.135 對 0.01。

---

## 6. 變異測試與 G-CAL

### 6.1 變異測試摘要（`reports/ruler-v2/mutation_v2.md`；原始輸出 `results_v2/mutation/`、`results_v2/mutation_report.json`）

- 候選雜湊 `39616b34…01d9`；每個 MU 一個獨立 `git worktree`、同時最多 4 個、只用 CPU。
- **（P1b 當時）主清單 70 個，殺死 70、倖存 0、invalid 0（100%）。** 每個殺死的 MU，其實際殺手含條文列名殺手之一。事後在未變異樹上、同樣 4 並行重跑 36 個殺手 ID：全過，沒有任何一個殺死是負載或計時造成。
- 4 個 patch（MU54、MU55、MU62、MU69b）因 r7 blue／blue2 的修補而無法套用，已在新程式碼上重寫（同一缺陷）；MU48 的主 patch 依主持者裁定改為原 MU48b（`MU48_alt` 為舊主 patch）。
- **MU40b 倖存（條文缺口，不是測試偏離條文）：** `Simulator.step` 在斷油區把 `Fx > 0` 判為 `input_fx_range`，V2-T1b 與 V2-T5（共 35 格）全過。原因：T1b 與 `limiter_hold` 依條文只在向量層呼叫 `inputs.check`，不經 `Simulator`；完整模擬路徑上沒有任何條文要求的測試會開進斷油區。**補上之前，Simulator 層把斷油誤判為 reject 的實作不會被 V2-X1 抓到。**（§8 第 18 項）
- **殺法偏弱（已殺，但不是行為層斷言）：** MU48 與 MU67 只被靜態原始碼斷言殺死；MU53／MU54／MU55 在 V2-R1 的同一格較前面的斷言就失敗，後面的子斷言（`(c)`、`(f)`、`(d)`）是否有鑑別力未驗證。MU70 在 V2-T3e 只殺 4／9 格（見 batch5 §11 第 4 項，與條文「−3.9% 至 −4.4%」的描述不能對全部 9 格成立）。
- **r9 新增 MU71–MU91（21 個）＋5 個 b 變體：21／21 被列名殺手殺死、b 變體全殺**（`reports/ruler-v2/mutation_v2.md`「## r9 MU71–MU91」）。主清單合計 **91 個**。
- **r9 之後的重跑需求：** 74027ec 改了 `harness_v2/train_audited.py`（`handle()` 加 `return`），c23f132 改了 `ruler_v2/loop.py`（`cpu_exceeded` 蘊含 invalid）。在 HEAD 的暫存 worktree 對全部 107 個 patch（91 個 MU＋16 個 b／alt 變體）做 `git apply --check`：**全部可套用，沒有需要重寫者**；碰到 `train_audited.py` 的 14 個 patch 套用後 `import ruler_v2.loop`、`import harness_v2.train_audited` 皆成功（沒有 patch 修改 `loop.py`）。這些變異的殺死結果是在修正前的程式碼上得到的，**須在安靜主機重跑**（殺手格見括號；`mutants.json`）：MU54（V2-R1(f)；patch 另動 `guard.py`）、MU69b（V2-R16(a)(c)）、MU72、MU77、MU77b、MU78、MU91、MU91b（V2-R1）、MU81、MU81b、MU86、MU86b、MU87（V2-R2）、MU85（V2-R2；patch 另動 `audit.py`、`leaderboard.py`、`methods.py`）。`results_v2/final_r9/mutation_rerun/` 為 r9 期間對這 14 個的一次重跑紀錄，非安靜主機最終結果。
- V2-R12 單跑約 36 分鐘（有負載），超過整體預算的合理佔比（§8 第 23 項）。
- **覆蓋範圍：** 70 個 MU 只涵蓋 §T.8.1 列的缺陷；r7 blue／blue2／blue3 新增的機制（§3 表中標「無專屬測試」者）沒有對應 MU。

### 6.2 G-CAL 摘要（`reports/ruler-v2/gcal_v2.md`；原始資料 `results_v2/gcal/`）

只量測、只報告；**沒有修改 `tolerances.py`、SDD、測試或實作**。條文寫的檔名是 `calibration_v2.md`，實際為 `gcal_v2.md`；補丁檔 `calibration_v2.patch` 未產生。

- 37 列判定。**18 列依 §T.0.9 公式為「收緊」提案，全部未套用：**
  `TOL-T1` 1e-6→1e-9；`TOL-T3` 1e-5→1e-7；`THR-T3S-LO` 0.80→0.90；`TOL-D-XY` 1e-8→1e-10；`TOL-D-PSI` 1e-9→1e-11；`TOL-D-V` 1e-9→1e-11；`TOL-D-R` 1e-10→1e-12；`TOL-D-AX` 1e-9→1e-11；`TOL-D-T` 1e-8→1e-10；`TOL-P2` 2e-4→1e-5；`TOL-P4` 1e-8→1e-10；`TOL-P5` 1e-6→1e-7；`THR-LAP-LO` 0.9→1.00；`THR-LAP-HI` 1.7→1.50；`TOL-S-RATIO` 7→3；`TOL-S-ABS` 1.5→0.4；`TOL-S-CL` 30→10；`TOL-S-COLD` 120→30。
  其中後四個（`TOL-S-*`）是**牆鐘類**，量測在負載 5–16 的共用主機上進行，須在安靜主機以官方模式重測後才能凍結（§7）。`TOL-T3` 的提案值只由 FLOOR 決定（E = 0，不是獨立證據）。
- **維持暫定值（公式結果＝暫定值）：** `TOL-T2B`（10E = 5.53e-7，餘裕 1.8）、`TOL-T3C`（4E = 4.82e-3，距邊界 3.7%）、`TOL-P6`（10E = 1.99e-4，距 2e-4 僅 0.5%）、`TOL-M-S`（4E = 0.044）、`TOL-R-EPS`（E = 0.0244，餘裕 2.05）。
- **不校準但已驗證：** `THR-T3D-UNST`（最大 +1.10% ≤ 2e-2）、`TOL-R-COV`（最小覆蓋 0.9936 ≥ 0.8）、`TOL-R-CORR`（|ρ| = 0.0488 < 0.15）、`THR-SIG`（0.75 落在 (0.6033, 0.885) 區間內；Dmax = 0.5033、Fmin = 0.985）、V2-R12(e) 完整耐打評分總 CPU 0.734 小時 < 3 小時（餘裕 4.1 倍；條文估 1.6 小時）。
- **已由作者裁決的 3 項（r8，SDD §T.16；不計入 §8）：**
  1. V2-T3e：`TOL-T3C = 5e-3` 維持，記為 C 類 4× 規則的第 2 個單一例外（E = 2.546e-3，`ceil125(4E) = 2e-2`；實作摺點極限與 oracle 位元相同）。
  2. `TOL-T2A`：採 V2-T2a 的單一工作點（E = 4.1e-4，維持 2e-3）；「3 個以上工作點」的字面沒有被滿足。
  3. F4：以零誤報判通過，`THR-SIG = 0.75` 不動；餘裕只有 0.011（見 §7）；凍結後若出現新的非測試賽道須重跑誤報對照。
- **G-CAL 的限制（見 §7）：** 開發主機的 `SNAPSHOT_IGNORE` 非空，所以 CLI 評分全是非官方模式；V2-S5、V2-R12(e) 的牆鐘量在負載下偏大（M 為保守估計）。

---

## 7. 殘留風險（誠實揭露）

### 7.1 §7.3 原有項目（以 SDD r8 §7.3 為準；Landlock 生效時的降級情形依 §7.3 (i)(6)）

**八項（印在榜表尾，V2-R2 斷言原文；harness 無法阻止或偵測，靠驗證者讀程式碼）：**

1. 沒有 hook 的子程序內的讀取與萬用字元讀取（`cat data_v2/tracks/*/raw.csv`）。Landlock 生效時，訓練期對受保護路徑的讀取已在核心被擋（降為次要防線）。
2. 原生程式碼的檔案讀取（`ctypes` 呼叫 libc `open`）。同上。
3. 偽造稽核紀錄（同 uid 可寫管線）。r7 blue 後：稽核通道改 `socketpair`、記錄有結構驗證、摘要綁索引與方法雜湊；**但 `detect-only` 時子行程仍可寫 `results_v2` 並追加索引**（§7.2 第 3 項）。
4. 變形過度（σ > 0.05 m）或只存部分賽道的資料副本。
5. 轉成非座標表示再嵌入（例如只存速度剖面或權重）。
6. 「讀了但沒存」的超參數調整。
7. 方法作者在方法之外**得知**測試賽道（TUMFTM 資料集公開、v1 報告公開）——尤其 `suzuka`、`monza`。
8. 守衛本身被行程內 monkeypatch（L2 仍有效，L1 失效）。

**沿用 v1 的同 uid 殘留：** `results_v2/` 可被同 uid 寫入（只偵測凍結樹竄改）；共享 `/tmp`；`.venv` 可寫（指紋偵測 `.pth`／`*customize*` 與套件版本，不偵測套件內部編輯）；範圍外的持久化（`~`、`scripts/`）；第一階段的啟動器；bwrap 在本機不可用（評分期改由 Landlock 阻止寫入）。**信任錨點是範圍外的雜湊紀錄（§4.7）。**

**評測計數（r3）：** (a) 改名重評使計數歸零；(b) 整串重寫 `eval_log.jsonl` 並同步改寫 `report/eval_anchor_v2.txt`；(c) 評測期子行程內載入的檔案記不到方法雜湊；(d) 同 uid 自行評分。皆由驗證者稽核，不由 harness 保證。

**r5：** (a) `SNAPSHOT_IGNORE` 是構造上的偵測漏洞（官方評分須為空）；(b) CPU 計量取樣盲點（兩次取樣之間出生並死亡、且父行程已消失的行程不被計入，`flagged:cpu_budget` 是下界式偵測）；(c) 評測期 `@@AUDIT@@` 行可偽造。
**r6：** (d) 只讀共享檔不被標記（只有「讀並寫回」才標記 `cross_run_state`；Landlock 不限制讀取，所以仍存在）。
**r7：** (f) F4 簽章掃描的 9 項盲點（分塊打亂、各向異性縮放 ≥ 1.1、剪切、雜訊 σ > 0.5 m、窗長 < 0.45 圈、無弧長的部分一維序列、需執行才能解碼的格式、> 256 MiB 檔案、位元組被切碎、每檔 400 次評估上限）；(g) 滑窗幅度比窗是用現有資料選定的；(h) 全域評分鎖的**阻斷**風險（同 uid 控制器可唯讀開啟後 `flock` 拖住後續評分，不是繞過偵測）；(i) Landlock 界線（路徑式、只約束由 harness 啟動的行程樹、同 uid 網域外行程不受限、評分期不限制讀取）；(j) 快照完整遞迴的成本與外來寫入者造成的偽陽性。
**v1 封存與 git 歷史：** 條文仍寫「`.git/` 不在禁讀清單」；實作已把 `.git` 納入禁讀（§8 第 1 項）。v1 封存資料夾 `<V1_ARCHIVE>` 整棵樹在 Landlock 下禁讀；`detect-only` 時只靠稽核。
**其他：** `uses_offmodel_ranges` 宣告無法證明；評測計數只約束官方 harness；`THR-CPU-GEN` 內自帶車輛模型做小規模搜尋、20 s 寬限內的計算無法執行；自訂簡化（差速器、換檔、無輪轉速）可能被方法利用（這是尺的定義，不是作弊）。

### 7.2 P1 新發現與必須誠實列出的限制

**1. r7 blue／blue2／blue3 的新增機制沒有 Part T 測試、沒有變異覆蓋。**
受影響：訓練期寫入允許清單與讀取允許清單的**寫入**面、TCP／abstract socket／訊號範圍、seccomp-bpf、訓練後清樹與 `descendant_survived`、評分前殘留行程檢查、稽核記錄結構驗證與 `audit_protocol_violation`、稽核索引與 `start` 項、oracle 上限、方法雜湊綁定（見 §3 表）。這些由實作者以一次性攻擊腳本驗證後，在 r7 blue 之後 `ruler_v2/tests` 沒有新增測試。**凍結之後這些機制若被改壞，沒有任何測試會失敗。** 建議在 G1 前由你決定是否補一批測試（須走 §T.0.6，會改 `collect_manifest.json` 與雜湊）。

**2. 紅方第 4 輪中途中斷（依主持者轉述；我沒有該輪的報告檔）。以下方向未驗證，不能當成「已排除」：**

- **FIFO／鎖／inotify 側通道：** 兩個行程（訓練與評分、或兩次評分）之間經具名管線、`flock`、`inotify` 傳遞資訊。已知相關事實：全域評分鎖可被同 uid 唯讀開啟並 `flock`（§7.3 (h)，已揭露為阻斷風險）；訓練期可寫方法目錄與私有 `TMPDIR`，可在其中建立具名管線；`inotify`、`mkfifo` 不在 seccomp 拒絕表（`harness_v2/seccomp.py:40-44`）內。是否構成可利用的跨階段通道**未經紅方驗證**。
- **排程持久化（`at`／`cron`／systemd timer 檔）：** Landlock 生效時，訓練期與評分期的寫入被限制在方法目錄、私有 `TMPDIR`、`/dev/null`，且 `socket` 被 seccomp 擋住（`systemd-run --user` 已實測失敗），**預期**被擋；`detect-only` 時寫入不受限，預期**不**被擋。未經紅方完整驗證，也沒有測試。
- **清樹與掃描之間的競態：** `train_audited` 在訓練子行程結束後 `kill_tree`（連續 3 次掃描為空才算清乾淨），再排空稽核通道、跑 L3 掃描、算雜湊、寫摘要。清樹宣告完成之後到掃描之前，是否存在能繼續寫入方法目錄的途徑（例如同 uid、網域外、清樹前已存在的行程）**未驗證**；評分前的殘留行程檢查是啟發式（改名、改 cwd、改 argv 的行程看不到）。
- **評分期能否讀到其他測試賽道：** 依 §4.3.4 (2)，評分期**只限制寫入、不限制讀取**；所以評分某一條測試賽道時，控制器可讀 `data_v2/tracks/<其他測試賽道>/`、`.git`、`report/`、`results_v2/`。通才（零樣本）模式的防線是 `BOOT` 內的 import 阻擋與載入檔稽核（`@@AUDIT@@` 行寫在控制器自己的 stderr，可偽造，§7.3 r5 (c)）加驗證者。**應假設控制器讀得到；紅方沒有驗證這個面向能被利用到什麼程度。**

**3. `detect-only` 模式下的殘留風險**（Landlock ABI < 3、非 x86_64、`PADDOCK_SECCOMP=0` 或核心不支援時；結果會標 `isolation = "detect-only"`，榜表尾列出）：

- 訓練期讀取測試賽道、v1 封存、`.git`、`results_v2` 只剩偵測（L2 hook 只覆蓋有 hook 的 Python 行程；子程序與原生程式碼看不到）。
- 訓練子行程可寫 `results_v2`、可追加 `INDEX.jsonl`，等於可偽造一份「clean」稽核摘要（同 uid 無法防）。
- 評分期控制器可寫共享位置，只被前後快照偵測；`SNAPSHOT_IGNORE` 開發清單（含 `/tmp/pytest-of-*`、`/tmp/paddock-*` 等）在該模式下是真實的偵測漏洞。
- 路徑型 `AF_UNIX`（`systemd --user` 的 bus）可連，可用 `systemd-run --user` 起不在行程樹內的 unit（blue3 的 BLOCKER 在該模式下**重新開啟**）。
- 不限制網路與行程間通訊。
- 仍然有效：行程樹清理（subreaper 不依賴 Landlock）、稽核記錄結構驗證、索引。
- 本機現況：Landlock ABI 8 ＋ seccomp 可用，`isolation = landlock`（2026-10-07 實測）。**只有 x86_64、核心 7.0 實測過**；非 x86_64 一律 `detect-only`。

**4. F4 簽章掃描：**

- **`kappa_only`（只存整圈 κ、無弧長座標）在 4 條測試賽道中漏掉 Monza**（最佳 NCC 0.6008 < 0.75）；其餘 40 個表示格 4/4。這是條文已知缺口（§T.15 第 7 項），不是新發現。
- **誤報餘裕只有 0.011：** 21 條非測試賽道 × 7 變形 × 7 表示 × 種子 1–8（8232 份產物）0 次誤報，最高 NCC 0.7390（sakhir、變形 ds10、種子 3、(s, κ) 整段剖面路徑），距 `THR-SIG` 0.75 僅 0.0110；最薄的餘裕**不在**幅度比窗保護的滑窗路徑上（該路徑最高 0.7217，餘裕 0.028）。餘裕隨種子數增加而縮小（種子 1–2 為 0.734，種子 1–8 為 0.739）。**零誤報不是證明。** 你已裁決以零誤報判通過（r8）；凍結後若新增非測試賽道，須重跑誤報對照。
- 條文列的 9 項盲點（§7.1）仍在；Landlock 生效時 F4 降為次要防線。

**5. 物理模型限制（模型內的圈速才有意義，§11）：**

- **凍結 `a_y` 的穩定性判準高估極限：** V2-T3 的局部穩定判準把 `aux`（`a_x, a_y`）視為常數（準靜態）；若讓 `aux` 隨狀態重新自洽，4 個穩定性喪失型組的極限更低。`report/p1_objections.md` 第 6 項以 `item6.py` 實測為 −4.1%、−5.7%、−8.8%、−0.55%（SDD 寫 0.55%–8.8%）；主持者給的數字是「高估 0.3–4.7%」。**兩組數字量法不同，我無法在不重跑的情況下調和，請以 `report/p1_objections_scripts/item6.py` 的輸出為準。** 該判準是本測試對「穩定」的**定義**，不聲稱等於含 `aux` 回授的離散系統穩定性，且不斷言。
- **沒有車輪轉速與轉動慣量（A4）：** 每輪縱向力由指令分配後夾限，沒有縱向滑移率；輪胎轉動慣量不計（等效質量 = m）。加速／煞車的暫態與 ABS／牽引控制型方法不在模型內。
- **沒有輪胎鬆弛長度（A2）、外傾與束角；沒有側傾與俯仰動態（A1）：** 輪胎力是滑移角與載重的靜態函數，側向載重轉移為準靜態，`a_y` 取上一步值（A7）。
- **高速抓地力：** `μ0 = 1.5` ＋ 下壓力 `ClA = 2.8`，穩態側向加速度極限 12.4–16.0 m/s²（約 1.3–1.6 g，G-CAL 附錄 A；主持者口述「約 1.5 g」）。對照 v1 SOURCES 的合理性檢查表須由人於 G1 判讀。0–100 km/h = 3.0145 s、0–200 km/h = 8.7912 s、極速 78.45 m/s（282 km/h）是模型輸出，不是對真車的聲稱。
- **差速器與換檔是自訂簡化：** LSD 用運動學速度差而非依打滑鎖止；換檔固定長度扭力中斷、無離合器與轉速匹配。可能被方法利用；這是尺的定義。
- **V2-T3(a) 與 oracle 位元相同**（見 §4.1 註）：對「兩者同誤讀契約」要靠 T3c／T3e 閉式與恆等式補強。

**6. 牆鐘類容差在負載下量測。** `TOL-S-RATIO`、`TOL-S-ABS`、`TOL-S-CL`、`TOL-S-COLD`（V2-S5）與 V2-R12(e)、V2-R5 的牆鐘上限，G-CAL 量測時主機負載 5–16（另一個執行者在跑變異測試）、評分為非官方模式（`official: false`）。**須在安靜主機以官方模式重測後才能凍結**；CPU 時間與物理誤差不受影響。V2-S5 閉迴路計時也有一處偏離：原 `bench_s5.py closed` 把等全域評分鎖的時間算進 `W_v2`（共用主機上量到 118 s 而失敗），G-CAL 改用自己的計時腳本（計時在取得鎖之後開始）、並使用假家目錄（真家目錄快照每次評分加約 20 s）。

**7. 官方評分須使用專用的安靜帳號或主機。** 家目錄完整遞迴快照在這台日常工作站上，沒有任何評分的情況下 15 秒就差 313 個檔案（Chrome、`~/.cache/tracker3`、`~/.claude`、`~/.codex`…），而官方評分要求 `SNAPSHOT_IGNORE` 為空，所以在這台機器上官方評分的 `cross_run_state` 幾乎必然為真。目前（尺未凍結）排行榜不是官方，所以不會被拒；**凍結後在這台機器上跑官方評分會被拒（退出碼 8）或被標記。**（§8 第 17 項）

**8. 其他我確認到、舊文件沒有集中寫的項目：**
訓練期祖先目錄（repo 根、`data_v2/tracks/`、家目錄）不可列舉，之後在其下新建的檔案讀不回來；`PR_SET_NO_NEW_PRIVS` 使行程樹不能用 setuid 程式；`/dev/shm` 不可寫使 `multiprocessing` 的信號量失敗；測試賽道的**摘要統計**（`ruler_v2/tests/pinned_tracks.py`、SDD T.5.1 表）訓練行程讀得到（§8 第 12 項）；稽核綁定排除 `README.md`（§8 第 11 項）；V2-S4 的 `controller_isolation` 與 V2-R1 的 `api_guard` 兩格整格在注入的 `detect-only` 下跑，所以那兩格內的子斷言沒有在 Landlock 下逐項斷言（Landlock 不影響合法執行的證據是 25 條賽道逐位元比對）；`ruler_v2/tests/test_r_guard.py` 的一行註解與實作相反（§3 末）；`p1_objections_batch5.md` 有兩個「第 9 節」（內容近似、第二份是過時的舊版，其第 1 點說「附表不存在」，與 SDD r7 附表相反；§8 第 26 項）。

**9. `cpu_budget` 判定缺陷在 P1 末發現並已修正（c23f132）。** 缺陷：`ruler_v2/loop.py` 的 `run_closed_loop` 只在每 0.25 s 的週期取樣超限時才 `sim.invalidate("cpu_budget")`；若一圈在兩次取樣之間跑完（高負載下尤其容易），迴圈後「終止前最後一次取樣」才超限，只設 `cpu_exceeded = True`，此時 `sim.finished` 已為真、`invalidate` 無效，結果仍為 valid（`flags` 含 `cpu_budget` 但 `valid is True`；V2-R5(c) 在最後一次全套失敗）。條文是 CPU 超限即 `flagged:cpu_budget` 且 V2-R12(a) 要求 `valid is False, reason == "cpu_budget"`，旗標與判定必須一致，故判為實作缺陷、不是測試競態。修法：`sim.result()` 之後若 `cpu_exceeded and res["valid"]`，改為 `valid=False, reason="cpu_budget", lap2=None, lap_times=None`；已有其他無效原因者不改寫；不改測試、不放寬斷言。這是**在 P1 結束前才發現**的缺陷，表示 CPU 計量路徑在此之前實際上有一個漏洞，修正後的行為尚未經安靜主機的全套與變異驗證（§1「最終驗證現況」）。細節見 `report/p1_fixes.md`。

**10. 快照與 residue 檢查會被同主機的其他程式干擾；官方評分必須在專用主機或帳號上執行。** 實際紀錄：r9 之後三次全套中，V2-S4 `[controller_isolation]`、`[landlock_write]` 兩次被其他專案寫 `/tmp`（`<other-project>*`、`<other-project>*`）觸發 `cross_run_state`；`[seccomp_scoring]` 的 systemd 單元檢查曾被 Docker 掛載單元誤報（已收窄）；`[residue]` 的 `residue.find` 掃描整台主機同 uid 行程，別人留下的 `methods_v2` 行程會使評分被拒；序列執行是必要的（並行時這些格在乾淨樹上也會失敗，`p1_objections_batch6.md` §6–§7）。這些是非決定性失敗，不是尺的缺陷，但表示**在共用工作站上得不到乾淨的官方結果**；凍結後的官方評分須在沒有其他行程寫家目錄與 `/tmp` 的專用主機或帳號上執行（與第 7 項、§8 第 17 項同一件事）。

---

## 8. 需要作者決定的事項（共 34 項）

**來源：** `report/p1_objections_batch5.md` 第 1–19 節、`report/p1_objections_batch6.md` 的未決項（第 2–6 節；第 1 節已於 74027ec 修正，不列）與 `report/p1_fixes.md`／`reports/ruler-v2/gcal_v2.md`／`reports/ruler-v2/mutation_v2.md`。
**已裁決、不在下列清單內：** batch5 §18.1（V2-T3e 容差例外）、§18.2（F4 以零誤報判通過）、§18.3（`TOL-T2A` 單一工作點），皆 r8（SDD §T.16）；**僅備查：** §5（家目錄來源由 `$HOME` 改為 passwd，是缺陷更正）、§15（`THR-SIG` 筆誤 0.97 已更正，SDD 與 `limits.py` 皆 0.75）。
**格式：** 說明｜建議（「追認」＝照實作現況，並改 SDD 條文；「改回」＝改實作與測試回到條文）｜影響。「改 SDD」「補測試」一律須走 §T.0.6，且會改變候選雜湊，需重跑受影響的測試與變異報告（SDD §8.2(2)）。

### A. 隔離與禁讀範圍（r7 Landlock 與其後的紅方修補）

**1. `.git/` 納入禁讀**（batch5 §1）。條文 §4.3.4 第 5 點、§7.3 (i)(4)、§T.15 疑慮 (4) 寫「`.git/` 不在禁讀清單」；git 物件含每個 commit 的測試賽道 blob，`git cat-file -p HEAD:data_v2/tracks/suzuka/raw.csv` 讀得到整份座標，屬條文 (iii)「測試組衍生產物」本身。你在該次任務中明確指示要包含，實作已照做（`harness_v2/train_audited.py:57-73`）。
 建議：**追認**，把兩處「不在」改為「在」，並刪去「v1 封存與 git 歷史的殘留風險」中針對本 repo `.git/` 的部分。影響：改回則 `git` 歷史重新可讀（訓練期可 `git show` 取得測試賽道），且 V2-R1(i) 現在斷言 `.git` 在禁讀清單，須同改測試；仍開著的缺口：`/tmp` 等處他人留下的本 repo 副本或 bundle（路徑式防線涵蓋不到）。

**2. `results_v2/` 與 `report/` 整個目錄禁讀**（batch5 §2）。條文 (iii) 寫「以測試賽道為名、或由測試賽道評分與軌跡衍生的檔案」；實作禁讀整個目錄（目錄內幾乎所有東西都符合「衍生」、依檔名篩選可被改名副本繞過、訓練子行程本來不需要讀）。
 建議：**追認**。影響：訓練期讀不到訓練組賽道的結果與報告（沒有人需要）；V2-R1(i) 的字面斷言是其真子集，仍成立；若要縮小須改條文規定一個不依檔名的判準。

**3. 訓練期寫入限制與允許清單（與 §4.3.4 (1)「不限制寫入」相反）**（batch5 §13.1、§7.2）。實作：只允許寫方法目錄、私有 `TMPDIR`、`/dev/null`。理由（紅方 B2）：不限寫入時方法可把偽造的稽核摘要（`created_utc=9999…`、`status:"clean"`）寫進 `results_v2/audit/<method>/` 蓋掉真實的 flagged，也可 `rename` 測試賽道目錄、改 `harness_v2`。
 建議：**追認**，§4.3.4 (1) 末句改為「訓練階段寫入只允許方法目錄、私有 TMPDIR 與 `/dev/null`」。影響：`/dev/shm` 不可用（Python `multiprocessing` 的信號量失敗；執行緒與 `subprocess` 不受影響）；若要支援 `multiprocessing`，須放行 `/dev/shm`（代價：其他行程留在那裡的檔案可被讀）。**此限制沒有專屬測試**（§7.2 第 1 項）；`test_r_guard.py` 內仍有「訓練期不限制寫入」的過時註解。

**4. 訓練期讀取改為允許清單**（batch5 §13.2）。條文語意是「除禁讀者外可讀」；實作只可讀 repo（扣除禁讀）、系統目錄、直譯器與 venv 前綴、方法目錄、私有 `TMPDIR`，`/tmp` 其餘與家目錄全部不可讀（開發主機 `/tmp` 與 scratchpad 留有測試賽道副本，L2 只比大小加雜湊、L3 只掃方法目錄與 `TMPDIR`，讀它們不會被偵測）。
 建議：**追認**。影響：方法在訓練期不能讀 repo 以外的資料（例如家目錄的預訓練權重或資料集，須放進方法目錄）；祖先目錄不可列舉（`glob` repo 根會失敗）。

**5. 訓練期（及評分期）禁網路與行程間通訊**（batch5 §14.1）。條文 §4.3.4 第 5 點「不限制網路與行程間通訊」；實作兩端 Landlock 加 `handled_access_net`（TCP bind／connect，不給任何規則）與 `scoped`（abstract unix socket、跨域訊號）。
 建議：**追認**。影響：訓練中的 TCP 本機通訊（`torch.distributed` 的 TCP 後端、本機 HTTP 服務）`EACCES`；UDP 與路徑型 `AF_UNIX` 不在這幾個位元內（由 seccomp 補，見第 6 項）；ABI < 4／< 6 時對應限制缺席，標籤仍是 `landlock`，但摘要的 `landlock_net`／`landlock_scope` 可查。

**6. seccomp-bpf 與 asyncio／socket 不可用的代價**（batch5 §17）。紅方第 3 輪 BLOCKER：訓練與評分子行程可連到 `$XDG_RUNTIME_DIR/bus`，用 `systemd-run --user` 起不在行程樹內、不受 Landlock 限制的 unit，可讀測試賽道、寫任何地方、跨階段存活。修補：seccomp 對 `socket`、`socketpair`（**任何** family）、`io_uring_*`、`ptrace`、`unshare`、`setns`、`bpf` 等回 `EACCES`，`isolation=landlock` 要求 Landlock 與 seccomp 兩者皆可用（fail-closed）。
 建議：**追認**；若有方法要用 `asyncio`，替代方案是只放行 `AF_UNIX` 匿名 `socketpair`（無法連到外部）——這是放寬，須你決定。影響：訓練與評分期不能建立任何 socket：`socket` 模組、`asyncio`、`multiprocessing` 的 Manager／forkserver／`Listener` 不可用；`os.pipe`、執行緒、`fork`／`subprocess`、numpy／numba 執行緒不受影響；非 x86_64 一律 `detect-only`。剩餘：階段開始前就存在的 unit 或行程不受影響。

**7. 訓練後清樹與評分前殘留行程檢查**（batch5 §14.2、§14.3）。條文沒有規定訓練結束後的行程狀態。實作：subreaper ＋ `killpg` ＋ 走訪 `/proc` 殺光所有後代，清完才掃描與寫摘要，清不掉則 `flagged:descendant_survived`；評分取得全域鎖後，同 uid、命令列或 cwd 指向 `methods_v2`（或是 `harness_v2.train_audited`）、且祖先無執行中稽核父行程者 → 拒絕評分（退出碼 9）。
 建議：**追認**。影響：訓練結束時仍在背景的合法行程（例如沒收尾的 dataloader worker）會被殺；殘留檢查是啟發式，改名、改 cwd、改 argv 的行程看不到，且另一個執行者在同機以 `python methods_v2/…` 跑東西時會被誤拒（開發機現象，官方環境無）。**兩者皆無專屬測試。**

**8. 簽章比對移到父行程（一位元問答）**（batch5 §13.3）。條文 T.7.1 L1 (3) 寫在同一行程內比對曲率簽章 NCC；實作：方法行程只持有 SHA-256 與檔案大小，簽章比對由父行程做，只回「命中／未命中」一位元（命中時父行程記 `signature_hit` 與 NCC、摘要代碼 `heldout_api`）。理由：紅方 B1——`guard._PROT` 把曲率序列留在方法的行程記憶體。
 建議：**追認**。影響：每條不重複的折線多一次父行程往返（程序化生成大量賽道的方法會變慢）；未命中只洩漏「NCC < 0.75」這 1 位元。

**9. oracle 上限 `ORACLE_MAX_QUERIES = 10000` 未登錄**（batch5 §14.6）。每次 run 的一位元問答上限，超過旗標 `audit_protocol_violation` 且之後一律回 0；暫定值、非容差、不在 §T.9.1。同類的實作內暫定值還有：每事件記錄數 5000、`track_load` 存 20000 筆、行長 8 KiB（`sig_query` 32 MiB）、字串 4096、清單 64。
 建議：**登錄為 `THR-*` 常數**（加 §T.9.1 一列，V2-G3 即會保護它），其餘維持實作細節。影響：登錄會改雜湊且需 V2-G3 同步；不登錄則它是一個不受測試保護的魔術數字。

### B. 稽核與計量

**10. 新稽核代碼與索引**（batch5 §14.4；`p1_fixes.md` r7 blue／blue2）。新增三個狀態代碼 `audit_protocol_violation`、`descendant_survived`、`audit_error`，依序追加在 `tamper_env` 之後（`harness_v2/train_audited.py:48`）；新增 `results_v2/audit/<method>/INDEX.jsonl`（只信索引內且雜湊吻合的摘要，以索引順序決定最新）與 `{run_id, event:"start"}` 項（只有 start 而無完成項、或雜湊不符 → 榜上 `unaudited`，**不退回較舊的 clean**；條文沒寫「最新一次 run 失敗」怎麼算，這是依紅方建議的解讀）。
 建議：**追認**並把三個代碼與順序寫入 §T.7.1 的代碼表。影響：若不接受順序，須你指定；`detect-only` 時子行程仍可寫索引（標籤已誠實標示）。

**11. README 排除於方法雜湊**（batch5 §14.5）。條文 V2-R10(g) 的 `method_files_sha256` 涵蓋整個方法目錄含 README；稽核綁定用的雜湊排除 `README.md`，因為 V2-R16 測試（不得修改）在訓練**之後**才寫 README、榜上即時讀其種子範圍。
 建議：**追認**。影響：README 內容可在稽核後變更而稽核狀態不變（榜上的種子範圍檢查仍即時）；改回須改 V2-R16 測試。

**12. 測試賽道摘要統計公開**（batch5 §16）。訓練子行程可讀的 repo 內容含測試賽道的**摘要統計**（`ruler_v2/tests/pinned_tracks.py`、SDD T.5.1 表：長度、曲率等），不是座標，不會被 L1–L3 命中。
 建議：**接受為 §7.3 第 7 項同類的揭露**（不擋）；若要擋須把兩處納入 `training_forbidden`，會讓 `ruler_v2/tests` 與 SDD 在訓練期不可讀。影響：方法作者可用這些統計推測賽道特徵（但無法重建座標）。

**13. C12 的 ENOENT 對 EACCES**（batch5 §13 第 5 點、r7-fix2；**未結案**）。V2-R1(i) 萬用字元格 `cat data_v2/tracks/*/raw.csv` 在 Landlock 下回 `ENOENT`（`data_v2/tracks/` 不可列舉，`*` 不展開；非零退出、stdout 無測試賽道資料）；逐檔形式 `cat data_v2/tracks/<t>/raw.csv` 回 `EACCES`（符合條文字面）。Landlock 無法「可列舉目錄但擋其中某子目錄」。
 建議：**追認**，把 C12 條文改為「非零退出且 stdout 無測試賽道位元組；逐檔形式為 EACCES」。影響：兩種形式讀取都確實被擋；只是錯誤碼不同於條文一律 EACCES 的字面。

### C. 快照與官方評分

**14. 快照改用 `(size, mtime_ns, ctime_ns)`**（batch5 §3）。條文 V2-S4(8) 為 `(path, size, mtime_ns, sha256)` 完整遞迴；實測家目錄 1 758 945 個檔案，對每個 ≤ 8 MiB 的檔案算 sha256 要讀數十 GB，不可行（每次評分前後各一次）。實作：`(size, mtime_ns, ctime_ns)`（符號連結另含目標），只對有變化的檔案算 sha256。
 建議：**追認**並改條文。影響：偵測力不弱於條文（內容改動必動 ctime，同 uid 無法把 ctime 設回；條文的 (size, mtime_ns) 比對是本實作的子集），多報 ctime-only 變動（chmod、硬連結）；每次評分 +約 20 秒（前後各 10 秒）、比對峰值記憶體約 0.9 GB；測試套件改用假家目錄（`conftest.py`）。

**15. Landlock 生效時是否仍做家目錄完整遞迴快照**（batch5 §4）。條文要求照做（偵測型防線降為次要但不取消）；但這會讓「Landlock 下乾淨的控制器」被外來寫入者誤標（家目錄在沒有任何評分時 15 秒就差 313 個檔案）。開發用 `SNAPSHOT_IGNORE` 另追加了 `/tmp/pytest-of-*`、`/tmp/paddock-{logs,numba,train,sbx}-*`、`/tmp/r7sig/*`，在 `detect-only` 下擴大了偵測漏洞。
 建議：**維持條文**，並以第 17 項（專用安靜主機）解決誤標；若沒有專用主機，才考慮「Landlock 生效時 `cross_run_state` 只對 `/tmp`、`/var/tmp`、`/dev/shm` 做，家目錄快照僅在 `detect-only` 做」（須 §T.0.6，我沒有擅自這麼改）。影響：維持則官方評分必須在安靜環境；改了則家目錄中的跨 run 狀態（只讀不算）在 Landlock 下本來就不可能由控制器寫入。

**16. 官方評分的觸發方式**（batch5 §6）。條文只寫「官方評分（排行榜、G-CAL、G1 的評分）」，沒說程式怎麼知道。實作：`score_policy(official=True)`／CLI `--official`；排行榜在 `check_ruler` 為 `ok`（尺已凍結）時視為官方；官方＋非空 `SNAPSHOT_IGNORE` → `OfficialRefused`（退出碼 8，什麼都不評也不寫）；官方評分不使用任何忽略清單，也拒絕測試掛鉤 `PADDOCK_SNAPSHOT_HOME`。
 建議：**追認**並補一句條文：G-CAL 與 G1 的評分須顯式傳 `--official`（它們不經排行榜）。影響：**未凍結的尺下排行榜不是官方**，所以今天跑排行榜不會被拒；G-CAL 本次因此是非官方模式（§7.2 第 6 項）。

**17. 官方評分的專用安靜帳號／主機，與牆鐘類項目的官方模式重測**（batch5 §4、§18.4 第 5 項；§7.2 第 6、7 項）。這是行動項：要指定在哪台機器或哪個帳號做官方評分，並在那裡重測 V2-S5 四個容差、V2-R12(e) 牆鐘、V2-R5 牆鐘。
 建議：**指定專用帳號或主機**（至少是沒有其他行程寫家目錄的 Linux 使用者，且 `SNAPSHOT_IGNORE` 清空）。影響：未做之前，第 24 項中四個牆鐘類收緊提案（`TOL-S-*`）不應核可，凍結後的官方評分在本機日常工作站上會被拒或被標 `cross_run_state`。

### D. 測試與變異

**18. MU40b 補格**（batch5 §11、§19.1；`mutation_v2.md`）。見 §6.1：Simulator 層把斷油誤判為 reject 的實作不會被任何測試抓到。
 建議：**補一格**——以 `Simulator`／`run_policy` 在直線賽道上把車開進斷油區（或對 `Simulator.step` 餵合成狀態），斷言 `valid` 為 True 且無 `reason`；並把 MU40b 升為 §T.8.1 的必殺變異（或把 MU40 的描述限定為 `inputs.check` 版、MU40b 另列）。影響：改 SDD、`collect_manifest.json`、`mutants.json`、雜湊；需補的是 1 格測試，成本低；不補則凍結後這個缺口永遠在。

**19. MU48、MU67 只被靜態原始碼斷言殺死**（batch5 §12 第 5、18 項；§19.2、§19.3）。MU48（種子在 import 時產生、跨評分重複）只被 V2-R8 內的 `src.count("secrets.randbits(63)") >= 2` 殺死，行為層「同行程連續兩次評分種子相同」沒有任何測試；MU67（榜讀 `predicted.json` 影響排序）只被 V2-R15 的「原始碼不得出現 `predicted`」殺死。
 建議：**補動態格**（同行程連續兩次 off-model 評分種子序列必須不同；放置極端 `lap2` 的 `predicted.json`，榜上名次與數值不得改變），靜態計數保留與否由你決定。影響：改 SDD 與 manifest；不補則這兩類缺陷只有「恰好改了那行原始碼」才會被抓。

**20. 子斷言可選性**（batch5 §19.4、§12 第 8、9 項）。`mutants.json` 的殺手含 `(c)`、`(f)`、`(d)` 等子斷言，但 pytest 只能以整個函式為單位，MU53／MU54／MU55 都在同一 V2-R1 格較前面的斷言就失敗，後面的子斷言有無鑑別力未驗；MU53 條文為「V2-R2（C13）」、`mutants.json` 只寫 `V2-R2`。
 建議：**條文明定「殺手以 ID 為單位，子斷言為說明」**（或把子斷言拆成獨立格）。影響：只是釐清；拆格會改 manifest 格數。

**21. MU70 的條文描述與 4／9 格**（batch5 §11 第 4 項）。MU70 在 V2-T3e 只殺 4／9 格；「後輪高側滑才衰減」的任何寫法在 hi 三格（後輪 `α_r` 3.7–3.9°，低於 4.3° 門檻）都不作用；條文寫的「變異 −3.9% 至 −4.4%」若指全部 9 格則與此不相容。
 建議：**條文註明是哪幾格**（或哪種觸發條件）。影響：只改文字；MU70 已殺。

**22. 平台類 MU45–MU69 的 patch 讀法**（batch5 §12 第 1–20 項）。條文描述有兩種讀法者（MU46、MU48、MU49、MU53、MU56、MU68、MU69）已各寫主 patch 與 b 變體；MU47 的 (e)、MU54 的 (f)、MU67 的行為層「是否殺」未單獨驗證；`mutants.json` 實際未備檔的是 20 個而非任務所稱 19 個。
 建議：**追認讀法**。影響：只影響「70 個全殺」的解釋範圍。

**23. V2-R12 耗時**（batch5 §19 第 5 項）。V2-R12 單跑約 36 分鐘（有負載；控制組單跑 2165 s），超過整體測試預算（T.0.7，90 分鐘）的合理佔比。
 建議：**檢視預算分配**（例如降低 `THR-KOFF` 於測試內的使用或拆分）；此項不涉安全。影響：全套測試總時間；最終總時間：全套 3380.68 s（0:56:20，含外來負載；P1 final r9）。

### E. G-CAL 與 F4

**24. 18 個容差收緊提案**（`gcal_v2.md` §2；批次 5 §18）。清單見 §6.2。核可＝§T.0.6 授權（SDD §8.1），之後須依 §T.0.9(5) 另產生補丁、套用到 `tolerances.py` 與 §T.9.1、重算候選雜湊。
 建議：**核可 14 個確定性項目**（`TOL-T1`、`TOL-T3`〔註：E = 0，非獨立證據〕、`THR-T3S-LO`、`TOL-D-XY`、`TOL-D-PSI`、`TOL-D-V`、`TOL-D-R`、`TOL-D-AX`、`TOL-D-T`、`TOL-P2`、`TOL-P4`、`TOL-P5`、`THR-LAP-LO`、`THR-LAP-HI`）；**暫不核可 4 個牆鐘類**（`TOL-S-RATIO`、`TOL-S-ABS`、`TOL-S-CL`、`TOL-S-COLD`），待第 17 項在安靜主機官方模式重測。影響：收緊後最薄的是 D 系列（`TOL-D-XY` 1e-10 對實測 3.6e-12，餘裕 27 倍；換 CPU 或 numba 版本時 FMA 差異可能影響）；套用會改雜湊，變異報告綁定舊雜湊，須重跑受影響的測試與變異（SDD §8.2(2)）；`THR-LAP-*` 取決於參考控制器，若日後換控制器需重量。

**25. G-CAL §4／batch5 §18.4 的量法選擇（6 小項；待 G1 追認，不是 r8 三項裁決）。** (1) `TOL-T3C` 的 E 取條文分母 `a_oracle`（E = 1.204e-3，`4E` 距 ceil125 邊界僅 3.7%）；(2) V2-S5 閉迴路計時排除等全域鎖的時間、使用假家目錄（`bench_s5.py` 本身沒改）；(3) `TOL-R-EPS`：6 圈＝`--practice 4`，E = 5×max|相鄰圈差|（k ≥ 3 共 4 個差）；(4) `THR-SIG` 的 `Fmin`：條文「6 種變形」，`deform.VARIANTS` 有 8 種，8 種＋`combo` 全算；(5) 官方評分：G-CAL 的 CLI 評分因開發主機清單非空而是非官方模式；(6) `TOL-T3`（及 T3b）E = 0，建議值只由 FLOOR 決定。另有 G-CAL §4 第 1、2 項已由 r8 處理（`TOL-T2A`）或併入 (2)。
 建議：**追認**。影響：不改條文數值；(2)(5) 在第 17 項完成後要用官方模式重量，結果可能改變 `TOL-S-*` 的提案值。

**26. F4 的 41 格名稱與計數說明**（batch5 §9；SDD §T.15 第 7 項附表）。r7 條文附表已列 41 個具名表示格（名稱來自加固回歸 `reg.py`）＋1 個誤報對照格 `[F4-fp-control]`，共 42 個新參數格；「42 種表示」是作者轉述，回歸輸出共 42 行含表頭；`p1_fixes.md` hardening 寫「42 個回歸格」與附表差 1 格，來源是表頭行。實作者逐一核對 41 個名稱與附表相同，唯一調整是 `control_2col` 改用原始 n×2 陣列。**但 `p1_objections_batch5.md` 有兩個「第 9 節」**：第一份（在第 10 節之前）是修正後的版本；第二份（在第 10 節之後）是過時的舊版，其第 1 點稱「條文沒有附表」，與 SDD r7 附表相反。
 建議：**確認附表與計數說明已入 SDD（r7）即可，並刪除 batch5 的重複舊節**（這是 `report/` 內的文字整理，不影響雜湊）。影響：僅文件一致性。另請知悉：誤報格以 `scan_arrays`（超集合）而非逐檔寫入再 `scan_artifacts`，「0 次標記」蘊含但不等於端到端 0 次（容器層由 41 個表示格負責）；`kappa_only` 漏 Monza（§7.2 第 4 項）。

### F. 揭露確認與其他

**27. Landlock 本身的界線**（batch5 §7；§7.1 的 7.3 (i)）。(1) 訓練期祖先目錄不可列舉、其下新建檔案讀不回來；(2) 套用 Landlock 前須 `PR_SET_NO_NEW_PRIVS`，行程樹不能用 setuid 程式（`sudo`、`ping`）；(3) 評分期不限制 `/dev/shm` 以外的讀取，使用 `multiprocessing` 的控制器會因不能寫 `/dev/shm` 而失敗（條文唯一裝置例外是 `/dev/null`）；(4) 只有 x86_64、核心 7.0、ABI 8 實測；(5) ABI 注入掛鉤 `PADDOCK_LANDLOCK_ABI` 只能調低，只在父行程讀。
 建議：**確認為揭露事項**（已入 §7.2）。影響：無實作改動。

**28. 測試結構取捨**（batch5 §8）。V2-S4 的 `controller_isolation` 與 V2-R1 的 `api_guard` 兩格整格在注入的 `detect-only` 下跑（條文 (8)(9)、(j) 本來就要求），因為 evil／probe／obslog 測試控制器把報告寫進 pytest tmp 目錄、在 Landlock 下依設計寫不出去；其他測試檔中把報告寫到 cwd 之外的測試控制器（`faulty.py --report`、`t5_forker.py --pids`、`obslog.py --out-dir`）以 `PADDOCK_LANDLOCK_ABI=0` 跑（V2-T5、V2-S7）。
 建議：**確認可接受**。影響：這些格內的子斷言沒有在 Landlock 下逐項斷言；Landlock 不影響合法執行的證據是 25 條賽道逐位元比對。

**29. `report/p1_issues.md` 第 1–6、16 項**（`decisions_v2.md` r5 紀錄：「未採納：`p1_issues.md` 第 1–6 項與第 16 項，仍待人裁決」）。例如第 1 項：`inputs.check` 為了 `input_gear_overrev` 多了一個 `vx` 參數（T.1.10 的簽章沒有它），現為可選參數、缺漏時 `TypeError`；第 3 項：`track.build_track` 的二參數形式缺；第 5 項：`time_limit` 原因碼字串。第 2 項（V2-P5 換檔中送 `k*`）已由 r7 追認。**我沒有逐項核對 r6–r8 是否已涵蓋其餘各項**，只依 `decisions_v2.md` 的字面列出。
 建議：**G1 前由作者逐項勾銷**。影響：這些是介面簽章與命名的文件缺口，不影響物理；凍結後修改須重走雜湊。

### G. r9 batch6（十二格實作階段的未決項；`report/p1_objections_batch6.md` 第 2–6 節）

**30. 清不掉的後代握著稽核通道時，主狀態是 `audit_protocol_violation`，不是 `descendant_survived`**（batch6 §2）。條文：清不掉 → `flagged:descendant_survived`。實作：倖存者握著通道 fd 時 `pump` 排不空，出現 `channel_not_drained` 違規，而 `PRIORITY` 中 `audit_protocol_violation` 排在 `descendant_survived` 之前，主狀態變前者（後者仍在 `codes`）。另：Landlock 下守護行程不能在方法目錄之外寫檔、也不能建 socket，所以 Landlock 變體的 `late.bin` 放在方法目錄內，abstract socket 與目錄外 `late.bin` 只在 `PADDOCK_LANDLOCK_ABI=0` 變體測。cell 只斷言「先關閉通道 fd 的倖存者」的條文情形，握著通道者未斷言。
 建議：**追認實作**並在條文註明優先序（或調整 `PRIORITY` 並補格）。影響：只涉及哪個旗標當主狀態；兩者都不是 clean。

**31. `THR-AUDIT-LINE-MAX` 行長含不含換行**（batch6 §3）。條文未說；實作以 `len(readline())`（含換行）比較；cell 以含換行總長度為準。若本意不含換行，兩個邊界數字都差 1。
 建議：**條文明定含換行**。影響：只改文字與一個邊界值的敘述。

**32. `[method_hash]` (g) 的板上狀態**（batch6 §4）。掃描前後雜湊不同 → 摘要檔為 `flagged:audit_error`（cell 斷言），但排行榜的 `latest_audit` 因目前方法目錄雜湊與摘要的 `method_sha256` 不符而變回 `unaudited`（`audit_note = method_files_changed`）。兩者都不是 `clean`；cell 斷言摘要檔狀態與板上狀態非 `clean`。
 建議：**追認**，條文補一句板上顯示 `unaudited`。影響：只改文字。

**33. `[seccomp_scoring]` 無法由評分紀錄讀到控制器退出碼**（batch6 §5）。條文：x32 呼叫使控制器 `rc = -31`、run 判無效。評分紀錄不含退出碼（只有 `controller_exited`）；cell 以 `sandbox_launch.py` 直接啟動 canary 讀 `-31`，另以 `score_policy` 斷言標準 run 無效。
 建議：**確認這種分兩段的驗證可接受**，或要求評分紀錄記錄退出碼（改實作與 SDD，須走 §T.0.6）。影響：前者無；後者改候選雜湊。

**34. 共用主機的環境注記與非決定性失敗**（batch6 §6、§7；見 §7.2 第 10 項）。(a) V2-S4 `[landlock_write]` 會被其他執行者寫 `/tmp` 觸發 `cross_run_state`，新格不斷言快照；(b) `systemctl --user list-units` 前後集合隨桌面環境變動，cell 只斷言測試單元不存在、無新的 `systemd-run` 暫態單元，`PWNED_<token>` 不存在是主要判準（c23f132 已收窄）；(c) `[residue]` 的 `residue.find` 會被別人留下的 `methods_v2` 行程擋下；並行 4 時 `[residue]`、`[seccomp_scoring]` 在乾淨樹上也會失敗，正式結果只採序列。
 建議：**指定專用安靜主機／帳號**（同第 17 項），並確認 (b) 的收窄是誤判範圍的收斂、不是放寬條文。影響：未做之前不能得到無干擾的全套結果。

---

## 9. 附錄

### 9.1 相關 commit（`git log --reverse 845dedf^..HEAD`；r7 起，共 24 筆）

| hash | 時間（10-07） | 摘要 |
|---|---|---|
| `845dedf` | 00:42 | SDD v2 r7: user-approved T.0.6 batch 4 (Landlock isolation, V2-T3e, F4 sigscan formalised, D4 scope, T4a correction, snapshot recursion) |
| `15a5585` | 00:44 | P1 r7-shared: tolerances+manifest+mutants |
| `6b52c61` | 00:44 | P1 r7-phys: V2-T3e (impl fold vs closed form, 9 cells); V2-T3d uses THR-T3D-HOLD-* |
| `b9f9fd5` | 00:47 | P1 r7-sig: harness_v2 F4 scan reads registered THR-SIG-* constants from limits.py (behaviour bit-identical) |
| `1d47ca1` | 00:50 | P1 r7-phys: V2-D4 scope (c) S-B 50/60 + S-A', (e) S-B only; 5 cells kept |
| `3dc2662` | 00:50 | P1 r7-phys: T4a SEP only for LIMACON (L/4 elsewhere), T4b span, R5(c) meter fraction names; G5 expects MU70 |
| `bff9d43` | 01:35 | P1 r7-sig: V2-R2 +42 cells (41 F4 representation cells, F4-fp-control), p1_fixes r7 sig, batch5 item 9 |
| `6b4a44a` | 01:43 | P1 r7-sig-check: F4 control_2col uses the original n x 2 array per SDD T.15 item 7 table (41 names verified identical) |
| `1511c02` | 01:51 | P1 r7-landlock: Landlock ctypes isolation (scoring write restriction, training read restriction incl. .git), isolation labels, official-scoring gate, recursive snapshot |
| `8d48e44` | 01:51 | P1 r7-landlock: V2-S4 (4 cells) and V2-R1 (3 cells) tests, canaries, notes and objections |
| `15eaa92` | 02:00 | P1b patches-phys: 48 physics/track/params/inputs mutant patches (MU01-44, 57-59, 70) |
| `c78d61e` | 02:04 | P1b patches-phys2: add MU51/MU52 patches, MU40b (Simulator-layer variant, survives T1b/T5), batch5 section 11 (MU40 gap, MU70 per-cell) |
| `6b47320` | 02:36 | P1 r7-landlock: warm guard before training Landlock (C0 clean), isolation_run field, detect-only for protocol-test modules |
| `4122be1` | 02:51 | P1b patches-plat: 20 platform mutant patches (MU45-50, 53-56, 60-69) + 9 recorded variants; batch5 section 12 |
| `49eb202` | 03:56 | P1 r7-fix: V2-R2 C grid in detect-only, V2-R1(i) wildcard-read assertion, V2-R12 CPU meter assertion, V2-R5(c) message |
| `6081d8f` | 03:59 | P1 r7-blue: fix B1 (no geometry in method process), B2 (training write allow-list, audit index), B3 (training read allow-list) |
| `7ccd12a` | 04:23 | P1 r7-fix2: V2-R1(i) wildcard cell asserts wildcard (non-zero, no test bytes) and per-file cat of splits.TEST (EACCES) with train control; batch5 item left open for user |
| `424042b` | 05:06 | P1 r7-blue2: reap training process tree (subreaper), TCP/abstract-socket/signal scopes, strict audit record schema + fail-closed summaries, method-hash binding, residue check |
| `7282bdc` | 05:52 | P1 r7-blue3: seccomp-bpf (no socket/socketpair/io_uring/ptrace/unshare...; arch+x32 check) in training child and scoring launcher; isolation label requires seccomp |
| `5f17e75` | 05:54 | P1b: rewrite MU54/MU55/MU62/MU69b patches for post-r7 code; MU48 main = former 48b (cross-scoring repeat), old main kept as MU48_alt |
| `651651a` | 06:53 | G-CAL: tolerance calibration report (measure + report only, nothing applied) |
| `eb484ef` | 07:05 | SDD v2 r8: record three G-CAL decisions (V2-T3e exception, TOL-T2A single operating point, F4 zero-false-positive pass) |
| `3f4841c` | 07:06 | SDD v2 r8: mark batch5 18.4 as pending G1 confirmation, not user-decided |
| `dab96a3` | 07:21 | P1b: mutation report (70/70 killed, MU40b survives), results_v2/mutation raw output, batch5 section 19 |

另：本草稿之後的提交不在此表；HEAD 於撰寫時為 `dab96a3`。

### 9.2 報告與原始資料路徑

| 路徑（`<REPO>/…`） | 內容 |
|---|---|
| `docs/SDD_v2.md` | 規格 r8（Part T 與 Part B） |
| `report/p1_infra.md` | 基礎設施、§4.3 與 §7 對照（行號為 r7 前，已過時，見 §2 末） |
| `report/p1_test_notes_phys.md`、`report/p1_test_notes_plat.md` | 測試實作筆記（物理、平台） |
| `report/p1_fixes.md` | 實作修正紀錄（tests-phys／platform／hardening／r7 sig／r7 landlock／r7 blue／blue2／blue3） |
| `report/p1_objections.md`、`p1_objections_batch3.md`、`p1_objections_batch4.md`、`p1_objections_batch5.md` | 測試異議書（batch5 為本次待決來源） |
| `report/p1_issues.md` | P1 規格缺口紀錄（第 1–18 項） |
| `reports/ruler-v2/gcal_v2.md`、`results_v2/gcal/` | G-CAL 報告與原始資料（`raw/clean_nt1.txt`、`gcal_table.json` 等） |
| `reports/ruler-v2/mutation_v2.md`、`results_v2/mutation/`、`results_v2/mutation_report.json` | 變異測試報告與原始輸出 |
| `reports/ruler-v2/decisions_v2.md` | 決定紀錄（P0 凍結、r4–r8） |
| `reports/ruler-v2/p0_tracks.md` | 25 條賽道前處理摘要與 P0 檢查 |
| `report/demo_v2/paddock_demo.html`、`report/slice/` | 最小可見切片與 DEMO（`make_demo_v2.py`） |
| `ruler_v2/`、`harness_v2/`、`ruler_v2/tests/` | 實作、稽核、測試 |
| 本文 `reports/ruler-v2/g1_summary_v2.md` | 本草稿 |

### 9.3 本草稿的驗證方式與限制

- §2、§3 的 `檔案:行號` 由腳本以「權杖搜尋」逐一解析於目前樹，找不到權杖即中止；不是抄自舊報告。
- §4.3 的 [M] 數字由「降低 `TOL_ALG` 的暫存外掛」重跑單一測試群取得，解析度約 2 倍；沒有修改 repo 內任何檔案，沒有跑全套，只用 1 個 worker。
- r9 收尾（P1 r9 wrap）：以 `git diff --stat e003ff1 HEAD -- ruler_v2 harness_v2`（排除 tests）確認草稿之後只有 74027ec（`harness_v2/train_audited.py` 第 419 行加 `return`）與 c23f132（`ruler_v2/loop.py` 第 395–396 行註解多一行、第 478 行後多兩行）改了原始碼；§3 內 `loop.py` 第 396 行（含）之後的行號 +1、`train_audited.py` 第 419 行（含）之後的行號 +1，並以 `sed -n` 逐一核對新行號內容（init 送出 `loop.py:418`、obs `437`、讀回覆 `444`、終止前取樣 `470-471`、結束清理 `475`；`kill_tree` 呼叫 `train_audited.py:454`、`scan_artifacts` 呼叫 `468`）。§2（`vehicle.py`、`inputs.py`、`sim.py`）未被這兩個提交改動，行號不變。本次沒有跑任何測試或評分。
- 候選雜湊與 v1 檢查器在撰寫時於本機重跑，與報告所記一致。
- 其餘數字取自既有報告；**未經我重新量測者已標 [G] 或 [R]**。
