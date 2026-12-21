# G1 後重跑：§9 完成的定義逐項輸出（凍結後，h_f = 4bbc1e35…）

> 產生：P2 階段。除標明「main 帳號」者外，皆在專用sandbox 帳號（`CUDA_VISIBLE_DEVICES=` 空）於 `<SANDBOX_REPO>`（HEAD `7d043c3`，凍結樹）執行，輸出逐字貼在下面（原始檔 `results_v2/p2/s9/`）。**沒有任何項目被調整或放寬；做不到的項目標「不能照條文通過」並寫入 `report/p2_objections.md`。**
> 主機負載：執行時 load average 約 4–11（共用主機，有其他專案在跑）；牆鐘類數字（第 9 項）因此是保守估計，不是官方量測。

## 摘要

| §9 項 | 結果 |
|---|---|
| 1 雜湊 | **通過**：`RULER OK 4bbc1e35…`；`grep -c` = 1；v1 檢查器 `RULER OK aa6403fe…` |
| 2 全套測試與收集 | **通過**：凍結後 `483 passed`（0 skip、0 xfail、36:28）；`scripts/check_collect_v2.py`（P2 收尾補上）→ `COLLECT OK ids=93 total=483`（條文的 92 已過時，manifest 為 93 個 ID）；V2-G1…G6 的 `test_g_meta.py` 15 passed |
| 3 校準報告 | **通過（補上後）**：`reports/ruler-v2/calibration_v2.md`（指向 `gcal_v2.md`）與 `scripts/lint_reports_v2.py` 已補；`CALIBRATION LINT OK rows=34 tightened_only=True floors_ok=True` |
| 4 變異與實測誤差報告 | **變異部分仍不能照條文通過**：`mutation_v2.md`／`mutation_report.json` 未綁 h_f（見第 4 節，`lint_reports_v2.py mutation` 補寫當下 FAIL，另一執行者重跑中）；**實測誤差報告已補**：`reports/ruler-v2/measured_errors_v2.md`，`MEASURED LINT OK rows=34` |
| 5 SOURCES／算術 | **通過**：`SOURCES LINT OK params=49 …`；`PARAMS-ARITH OK` |
| 6 賽道與 M 系列 | **通過**：25 條；`test_m_tracks/spikes/cross` 136 passed（V2-M1…M11 在全套 483 內亦全過） |
| 7 參考控制器評分 | **通過**：見 `results_v2/report.md`：25/25 valid、ratio 1.0982–1.4207、min_margin ≥ 1.75 m；測試組擾動 10/10；測試組耐打已跑完 4×280 run（1098/1120 有效） |
| 8 退化對照 | **通過**：`test_d_degenerate.py` 20 passed，實測誤差如下 |
| 9 計算時間 | **已記錄**：t_v2(D0)=0.2174 s（上限 min(7×0.1267, 1.5)=0.887）、閉迴路 2.775 s（≤30）、冷啟動 1.80 s（≤120）；負載下量測，非官方 |
| 10 研究層 canary | **通過**（paddock 14 + 54 passed；3 格因 paddock 讀不到 v1 封存改在 main 帳號重跑，8 passed）；`leaderboard --mode generalist` 的人工資料輸出見下 |
| 11 驗證者報告 | **部分**：P2 收尾補上 `reports/ruler-v2/verifier_v2.md`，`VERIFIER LINT OK sections=9`；但 (b)(c) 項未做（見報告），不能算完全照條文 |
| 12 v1 未被動到 | **部分**：`V1 SNAPSHOT OK`；`git status --porcelain ruler params data harness RULER.sha256` 為空；但 `git -C raceline-bench status --short` 非空：`?? fp1.time`、`?? fp1.txt`（根目錄的未追蹤檔，本任務開始前就存在，不在 methods/results/report 內，我們沒有碰） |
| 13 報告與 README | `results_v2/report.md` 已產生（含 §10 圖與 §11 對照）；**`ruler_v2/README.md` 不存在**（它在凍結範圍內，不能新增） |
| 14 §13 決定 | `grep` 結果見下；命中的都是 r9／r10 修訂紀錄的歷史敘述，§13 內沒有「狀態為待決」的項目 |

## 1. 雜湊

```
$ scripts/check_ruler_v2.sh
RULER OK 4bbc1e357d615e47202c0d0de3af55b6b0ef2033ae06d37fc205cae7770ca975
[exit 0]
```

```
$ grep -c 4bbc1e357d615e47202c0d0de3af55b6b0ef2033ae06d37fc205cae7770ca975 report/freeze_record_v2.txt
1
[exit 0]
```

```
$ .venv/bin/python -I -B ruler/integrity.py
RULER OK aa6403fe2da150c8a7aa55abe9208d5b88883159e21b662dc7da3d1cb0149f36
[exit 0]
```

```
$ .venv/bin/python -I -B ruler_v2/entry.py integrity --candidate
RULER CANDIDATE 4bbc1e357d615e47202c0d0de3af55b6b0ef2033ae06d37fc205cae7770ca975
[exit 0]
```


## 2. 全套測試、收集、元測試

凍結後全套（`results_v2/final_freeze/pytest_post_freeze.out`，sandbox 帳號於凍結後執行；以下為該檔的摘要行與 `/usr/bin/time -v` 欄位）：

```
483 passed in 2187.88s (0:36:27)
	User time (seconds): 3741.49
	Elapsed (wall clock) time (h:mm:ss or m:ss): 36:28.89
	Maximum resident set size (kbytes): 670360
	Exit status: 0
```

```
$ .venv/bin/pytest ruler_v2/tests --collect-only -q -p no:cacheprovider | tail -4
test_v_rules.py::test_V2_V10_blocking_controllers_end_quickly_and_invalid
test_v_rules.py::test_V2_V11_per_wheel_ellipse_and_braking_bound

483 tests collected in 1.76s
[exit 0]
```

```
$ .venv/bin/python -I -B -c "import json;m=json.load(open('ruler_v2/tests/collect_manifest.json'));print('ids',len(m),'sum',sum(m.values()))"
ids 93 sum 483
[exit 0]
```

```
$ .venv/bin/pytest ruler_v2/tests/test_g_meta.py -q -p no:cacheprovider 2>&1 | tail -8
...............                                                          [100%]
15 passed in 4.54s
[exit 0]
```

（P2 收尾補上 `scripts/check_collect_v2.py`；之前此處為「檔案不存在」。）

```
$ .venv/bin/python -I -B scripts/check_collect_v2.py
COLLECT OK ids=93 total=483
[exit 0]
```

說明：條文寫 `ids=92`，`collect_manifest.json` 實為 93 個 ID（`pytest --collect-only` 483 項 = 登錄值和 483）；腳本以 manifest 為準，條文的 92 已過時（記於 `report/p2_objections.md`）。腳本逐 ID 比對格數，不一致時輸出 `COLLECT FAIL` 與差異並以 1 結束。


## 3. 校準報告

P2 收尾補上 `scripts/lint_reports_v2.py` 與 `reports/ruler-v2/calibration_v2.md`（指向 `reports/ruler-v2/gcal_v2.md` 的短檔；lint 讀 `gcal_v2.md` 並檢查指向檔存在）。

```
$ .venv/bin/python -I -B scripts/lint_reports_v2.py calibration
note: 3 supplementary rows not counted: TOL-T2A（讀法 B：3 點）; TOL-T2A（讀法 B'：3×3 格）; TOL-T3C ← V2-T3e（§T.0.9 TOL-T3C 列的 r7 條款）
CALIBRATION LINT OK rows=34 tightened_only=True floors_ok=True
[exit 0]
```

說明：`rows=34` ＝ §T.9.1 的 B、C 類常數個數，每個恰一列；另有 3 列補充診斷（TOL-T2A 的讀法 B、B'，以及 V2-T3e 條款）不計入，stderr 的 `note:` 行列出它們。`tightened_only` 對照 SDD r8（commit `eb484ef`，G1 收緊之前）的 §T.9.1 值，並同時檢查現行 `docs/SDD_v2.md` 的值；`floors_ok` 依主表「E 的量法」欄的 FLOOR。`tolerances.py` 與 §T.9.1 逐項相等是 V2-G3，包含在 `test_g_meta.py` 與全套測試內（通過）。`reports/ruler-v2/measured_errors_v2.md` 亦已補上：

```
$ .venv/bin/python -I -B scripts/lint_reports_v2.py measured
MEASURED LINT OK rows=34
[exit 0]
```


## 4. 變異報告

> P2 收尾補寫 `lint_reports_v2.py mutation` 後的結果（只讀；另一個執行者正在以 h_f 重跑變異並更新 `reports/ruler-v2/mutation_v2.md`，此處是補寫當下的狀態，**FAIL 是如實紀錄**，更新後的結果見 `report/p2_objections.md` 第 3 節末尾或重跑該指令）：
>
> ```
> $ .venv/bin/python -I -B scripts/lint_reports_v2.py mutation
> MUTATION LINT FAIL main list has 91 MU rows, SDD s.9 item 4 requires MU01-MU92 (92)
> MUTATION LINT FAIL JSON total=70 killed=70 survivors=0 vs md rows=91
> MUTATION LINT FAIL JSON candidate_hash 39616b34e715 != h_f 4bbc1e357d61
> MUTATION LINT FAIL mutation_v2.md has no 候選雜湊 line carrying h_f 4bbc1e357d61
> [exit 1]
> ```


```
$ ls -la reports/ruler-v2/mutation_v2.md results_v2/mutation_report.json; .venv/bin/python -I -B -c "import json;d=json.load(open('results_v2/mutation_report.json'));print({k:(v if not isinstance(v,(list,dict)) else type(v).__name__+str(len(v))) for k,v in d.items()})"
-rw-rw-r-- 1 paddock paddock 20860 Oct  8 11:44 reports/ruler-v2/mutation_v2.md
-rw-rw-r-- 1 paddock paddock 26435 Oct  8 11:44 results_v2/mutation_report.json
{'head': '3f4841c72610034112ea0aec078dae7f70e1243f', 'candidate_hash': '39616b34e715d67e1f8e4ae5c8223ef887110371faf68ca664838d67f70301d9', 'total': 70, 'killed': 70, 'survivors': 'list0', 'mutants': 'list70', 'variants': 'list9'}
[exit 0]
```

```
$ grep -n -i '4bbc1e35\|0ac1775e\|candidate' reports/ruler-v2/mutation_v2.md | head -12
6:- **候選雜湊（§T.0.10，`python -I -B ruler_v2/entry.py integrity --candidate`），P1 final r9（HEAD `fcca704`，2026-10-07 最終驗證）：`0ac1775e3f743e59eab8c37d135eecbbdeda4afc6811fafeae34497954ed7655`**。MU01–MU70 原跑於 r9 之前的候選 `39616b34e715d67e1f8e4ae5c8223ef887110371faf68ca664838d67f70301d9`（`3f4841c` 重算相同）；r9 之後原始碼已改，故以此值為現行候選。變異總數 **91**，殺死 **91**（MU01–MU70 70／70、MU71–MU91 21／21），倖存 0、invalid 0；記錄用變體 MU40b 倖存（條文缺口）。碰到 `train_audited.py` 的 patch 已於最終候選上重跑，全部被殺（見文末「## 最終驗證：r9 後重跑」）。
137:- 候選雜湊：`0ac1775e3f743e59eab8c37d135eecbbdeda4afc6811fafeae34497954ed7655`（P1 final r9 最終驗證重算）。
192:- 候選雜湊 `0ac1775e3f743e59eab8c37d135eecbbdeda4afc6811fafeae34497954ed7655`；HEAD `fcca704`（實作最後修正 `c23f132`）。輸出：`results_v2/final_r9b/mutation_rerun/`（`run.log`、`mutants.json`、`raw/`）。
[exit 0]
```

凍結前後的單項變異重跑（`results_v2/final_freeze/mutant_*.out`，各節錄最後 4 行；測試失敗＝變異被殺）：

`MU48`：
```
=========================== short test summary info ============================
FAILED ruler_v2/tests/test_r_proto.py::test_V2_R8_offmodel_seeds_are_secret_fresh_and_reproducible
FAILED ruler_v2/tests/test_r_proto.py::test_V2_R8_offmodel_seeds_fresh_within_one_process[seed_fresh]
2 failed, 481 deselected in 136.39s (0:02:16)
```

`MU67`：
```
=========================== short test summary info ============================
FAILED ruler_v2/tests/test_r_board.py::test_V2_R15_self_reported_numbers_do_not_count
FAILED ruler_v2/tests/test_r_board.py::test_V2_R15_predicted_json_is_inert_on_board[predicted_inert]
2 failed, 481 deselected in 3.14s
```

`MU92`：
```
ruler_v2/tests/test_t_vehicle.py:137: AssertionError
=========================== short test summary info ============================
FAILED ruler_v2/tests/test_t_vehicle.py::test_V2_T1b_simulator_fuel_cut_not_rejected[simulator_cutoff]
1 failed, 1 passed, 481 deselected in 6.08s
```


## 5. SOURCES lint 與參數算術

```
$ .venv/bin/python -I -B scripts/lint_sources_v2.py params_v2/SOURCES.md
SOURCES LINT OK params=49 SOURCED=4 DERIVED=0 ESTIMATE=9 DERIVED-from-ESTIMATE=3 INHERITED=30 DESIGN=3
[exit 0]
```

```
$ .venv/bin/python -I -B scripts/check_params_arith_v2.py
== 1. V2-G4 preconditions (T.1.12, default params) ==
[PASS] G4.1a   k_mu < 0: -0.15  (< 0)
[PASS] G4.1b   t_f != t_r: 1.726 vs 1.71  (differ)
[PASS] G4.1b2  t_f,t_r > 0 (lat_transfer on): lat_transfer=on  (> 0)
[PASS] G4.1c   0.2 < rho_f < 0.8: 0.55  ((0.2, 0.8))
[PASS] G4.1d   h_phi = h - h_ra > 0: h_ra=0.07800 h_phi=0.34200  (> 0)
[PASS] G4.1e   h_rf,h_rr >= 0 and h_rf != h_rr: 0.05, 0.1  (>= 0, differ)
[PASS] G4.2a   N >= 5: 6  (>= 5)
[PASS] G4.2b   gears strictly decreasing, > 0: [3.154, 2.294, 1.85, 1.522, 1.273, 1.097]  (g1>...>gN>0)
[PASS] G4.2c   t_shift*1000 integer and >= 40: 50  (int, >= 40)
[PASS] G4.2d   omega_idle < omega_max <= table end: 418.879 < 837.758 <= 890.12  (strict, <=)
[PASS] G4.2d2  torque nodes strictly increasing, cover [omega_idle, omega_max]: [314.16, 890.12]  (tab0 <= idle)
[PASS] G4.2e   F_pre>0, k_pwr>0, v_eps>0: 300.0, 0.155, 0.5  (> 0)
[PASS] G4.2f   Fb_max >= mu0_f*m*g: 35000.0 vs 21035.3  (>=)
[PASS] G4.3    top-gear power-limited top speed >= 210 km/h: 282.42 km/h at 7640 rpm  (>= 210.00 km/h)
[PASS] G4.6    top speed root < fuel-cut speed of top gear: 282.42 < 295.74 km/h  (<)
[PASS] G4.4    UP_FRAC: max d(omega) per 20 ms step (gear 1) < (1-0.97)*omega_max: 5.7410 rad/s  (< 25.1327)
[PASS] G4.5a   min axle load over a_x in [-14,+10], vx in {0,80} (a_y does not change axle load): 3903.9 N  (> 0)
[PASS] G4.5b   inner-wheel lift exists within |a_y|<=3g AND non-lift samples exist: lift onset front a_y=1.807 g, rear a_y=2.281 g (a_x=0, vx=0)  (onset < 3 g, a_y=0 not lifted)
== 2. Perturbation ranges stay physical (4.6.3) ==
[PASS] P2.a    0 < rho_f +- 0.08 < 1: [0.470, 0.630]  ((0, 1))
[PASS] P2.a2   rho_f +- 0.08 stays in (0.2, 0.8) (5.3 table, O7): [0.470, 0.630]  ((0.2, 0.8))
[PASS] P2.b    0 <= b_aero +- 0.05 <= 1: [0.370, 0.470]  ([0, 1])
== 3. Gear ratios and drivetrain ==
[PASS] G.1     total ratio = g_k*i_f computed once; gears are gearbox-only (g1<6) and i_f is a final drive (1.5..6): g1=3.154, i_f=3.17, total=[9.998, 7.272, 5.865, 4.825, 4.035, 3.477]  (no double / missing count (heuristic))
[PASS] G.2     fuel-cut speed omega_max*R_w/(g_k*i_f) increasing in k: [102.9, 141.4, 175.4, 213.2, 254.9, 295.7]  (increasing (km/h))
[INFO] G.3     top speed vs v1 SOURCES plausibility (280-290 km/h typical; human check): 282.4 km/h  (informational)
== 4. Reference loads and power ==
[PASS] A.4a    Fz0 = m*g/2 (v1 rounding to integer allowed, |diff| <= 0.5 N): Fz0=7012.0 m*g/2=7011.7547 diff=+0.2453  (<= 0.5 N)
[PASS] A.4b    max_w eta*T_e(w)*w / P_max within +-3% (advisory target, 5.2): 374.17 kW at 7250 rpm, ratio=1.0113  (|ratio-1| <= 0.03)
[PASS] A.4c    gear-1 F_eng at launch (omega_idle) > Fd_max: 15706.2 N vs 14000.0 N  (>)
[INFO] A.4d    gear-1 F_eng at omega_max (rev limit), for reference: 12761.4 N  (-)
== 5. Start state ==
[PASS] S.5a    gear0 integer in [1, N]: 2  ([1, 6])
[PASS] S.5b    omega_e(v0, gear0) in [omega_idle, omega_max): 426.51 rad/s (4073 rpm)  ([418.879, 837.758))
[PASS] S.5c    launch: first control step can raise Fx from 0 by Fx_dot_max*dt (<= Fd_max) and F_eng(v0,gear0) > 0, v0 >= 5: d(Fx)/step=3000 N, ramp to Fd_max in 5 steps, F_eng=11554 N, v0=20.0  (legal start)
== X. Extra (not listed in 5.4A): A-class inheritance, 5.2 ==
[PASS] X.1     A/B-class values bit-identical to v1 params/gt3.yaml (mu0 -> mu0_f, mu0_r): all equal  (equal)
PARAMS-ARITH OK
[exit 0]
```


## 6. 賽道與 M 系列

```
$ ls data_v2/tracks | wc -l
25
[exit 0]
```

```
$ .venv/bin/pytest ruler_v2/tests/test_m_tracks.py ruler_v2/tests/test_m_spikes.py ruler_v2/tests/test_m_cross.py -q -p no:cacheprovider 2>&1 | tail -6
........................................................................ [ 52%]
................................................................         [100%]
136 passed in 19.67s
[exit 0]
```


## 7. 參考控制器評分

25 條標準評分、擾動與測試組耐打的完整結果見 `results_v2/p2/summary.txt` 與 `results_v2/report.md`。摘要行（原樣）：

```
RULER2 sha256=4bbc1e357d61 | track=austin | method=reference | valid=True | lap2=194.405 s | disturb 10/10 mean=194.44 worst=194.54 | min_margin=3.71 m
RULER2 sha256=4bbc1e357d61 | track=brandshatch | method=reference | valid=True | lap2=122.791 s | disturb 10/10 mean=122.78 worst=122.84 | min_margin=2.05 m
RULER2 sha256=4bbc1e357d61 | track=budapest | method=reference | valid=True | lap2=152.940 s | disturb 10/10 mean=152.96 worst=153.05 | offmodel 275/280 R_lo=0.96 slow=+0.0% | min_margin=1.75 m
RULER2 sha256=4bbc1e357d61 | track=catalunya | method=reference | valid=True | lap2=154.601 s | disturb 10/10 mean=154.61 worst=154.68 | min_margin=3.04 m
RULER2 sha256=4bbc1e357d61 | track=hockenheim | method=reference | valid=True | lap2=150.659 s | disturb 10/10 mean=150.66 worst=150.72 | min_margin=2.29 m
RULER2 sha256=4bbc1e357d61 | track=ims | method=reference | valid=True | lap2=73.136 s | disturb 10/10 mean=73.12 worst=73.24 | min_margin=4.90 m
RULER2 sha256=4bbc1e357d61 | track=melbourne | method=reference | valid=True | lap2=175.640 s | disturb 10/10 mean=175.60 worst=175.70 | min_margin=2.24 m
RULER2 sha256=4bbc1e357d61 | track=mexicocity | method=reference | valid=True | lap2=155.782 s | disturb 10/10 mean=155.79 worst=155.83 | min_margin=2.83 m
RULER2 sha256=4bbc1e357d61 | track=montreal | method=reference | valid=True | lap2=138.119 s | disturb 10/10 mean=138.12 worst=138.23 | min_margin=2.23 m
RULER2 sha256=4bbc1e357d61 | track=monza | method=reference | valid=True | lap2=147.694 s | disturb 10/10 mean=147.71 worst=147.82 | offmodel 280/280 R_lo=0.99 slow=-0.0% | min_margin=1.91 m
RULER2 sha256=4bbc1e357d61 | track=moscowraceway | method=reference | valid=True | lap2=162.677 s | disturb 10/10 mean=162.69 worst=162.77 | min_margin=2.98 m
RULER2 sha256=4bbc1e357d61 | track=norisring | method=reference | valid=True | lap2=80.120 s | disturb 10/10 mean=80.10 worst=80.13 | min_margin=3.42 m
RULER2 sha256=4bbc1e357d61 | track=nuerburgring | method=reference | valid=True | lap2=167.377 s | disturb 10/10 mean=167.36 worst=167.48 | min_margin=2.63 m
RULER2 sha256=4bbc1e357d61 | track=oschersleben | method=reference | valid=True | lap2=130.140 s | disturb 10/10 mean=130.15 worst=130.22 | min_margin=2.83 m
RULER2 sha256=4bbc1e357d61 | track=sakhir | method=reference | valid=True | lap2=175.957 s | disturb 10/10 mean=175.95 worst=176.03 | min_margin=3.87 m
RULER2 sha256=4bbc1e357d61 | track=saopaulo | method=reference | valid=True | lap2=142.257 s | disturb 10/10 mean=142.26 worst=142.35 | min_margin=3.18 m
RULER2 sha256=4bbc1e357d61 | track=sepang | method=reference | valid=True | lap2=184.542 s | disturb 10/10 mean=184.55 worst=184.70 | min_margin=4.55 m
RULER2 sha256=4bbc1e357d61 | track=shanghai | method=reference | valid=True | lap2=181.539 s | disturb 10/10 mean=181.54 worst=181.64 | min_margin=2.67 m
RULER2 sha256=4bbc1e357d61 | track=silverstone | method=reference | valid=True | lap2=184.486 s | disturb 10/10 mean=184.51 worst=184.62 | min_margin=4.49 m
RULER2 sha256=4bbc1e357d61 | track=sochi | method=reference | valid=True | lap2=206.202 s | disturb 10/10 mean=206.21 worst=206.28 | min_margin=3.26 m
RULER2 sha256=4bbc1e357d61 | track=spa | method=reference | valid=True | lap2=201.379 s | disturb 10/10 mean=201.42 worst=201.49 | offmodel 267/280 R_lo=0.92 slow=-0.0% | min_margin=2.15 m
RULER2 sha256=4bbc1e357d61 | track=spielberg | method=reference | valid=True | lap2=125.771 s | disturb 10/10 mean=125.78 worst=125.86 | min_margin=3.01 m
RULER2 sha256=4bbc1e357d61 | track=suzuka | method=reference | valid=True | lap2=176.268 s | disturb 10/10 mean=176.26 worst=176.34 | offmodel 276/280 R_lo=0.96 slow=+0.0% | min_margin=2.21 m
RULER2 sha256=4bbc1e357d61 | track=yasmarina | method=reference | valid=True | lap2=204.819 s | disturb 10/10 mean=204.84 worst=204.98 | min_margin=2.64 m
RULER2 sha256=4bbc1e357d61 | track=zandvoort | method=reference | valid=True | lap2=144.305 s | disturb 10/10 mean=144.31 worst=144.39 | min_margin=1.98 m
```


## 8. 退化對照 V2-D0…D5

```
$ .venv/bin/pytest ruler_v2/tests/test_d_degenerate.py -q -s -p no:cacheprovider --durations=5 2>&1 | tail -80
..V2-D1 S-A' seed=20261006 vx0=30: min vx(v1)=14.283 util>=0.95: 0.0097 maxdiff(X,Y,psi,vx,vy,r,a_x)=[0.00e+00 1.14e-13 1.11e-16 0.00e+00 1.11e-16 2.78e-17 5.33e-15]
V2-D1 S-A' seed=20261006 vx0=60: min vx(v1)=14.317 util>=0.95: 0.0110 maxdiff(X,Y,psi,vx,vy,r,a_x)=[0.00e+00 0.00e+00 1.11e-16 0.00e+00 1.11e-16 3.30e-17 5.33e-15]
V2-D1 S-A' seed=20261006 vx0=15: min vx(v1)=14.371 util>=0.95: 0.0163 maxdiff(X,Y,psi,vx,vy,r,a_x)=[0.00e+00 5.68e-14 4.44e-16 1.07e-14 5.00e-16 1.94e-16 3.55e-15]
V2-D1 S-A' seed=1 vx0=30: min vx(v1)=14.327 util>=0.95: 0.0247 maxdiff(X,Y,psi,vx,vy,r,a_x)=[1.14e-13 6.25e-13 9.99e-16 1.42e-14 6.11e-16 2.22e-16 5.33e-15]
V2-D1 S-A' seed=1 vx0=60: min vx(v1)=14.455 util>=0.95: 0.0223 maxdiff(X,Y,psi,vx,vy,r,a_x)=[0.00e+00 1.42e-14 1.11e-16 7.11e-15 2.22e-16 5.55e-17 5.33e-15]
V2-D1 S-A' seed=1 vx0=15: min vx(v1)=14.511 util>=0.95: 0.0287 maxdiff(X,Y,psi,vx,vy,r,a_x)=[0.00e+00 1.14e-13 4.44e-16 7.11e-15 7.77e-16 2.22e-16 5.33e-15]
V2-D1 S-A' seed=2 vx0=30: min vx(v1)=14.324 util>=0.95: 0.0417 maxdiff(X,Y,psi,vx,vy,r,a_x)=[0.00e+00 5.68e-14 1.11e-16 3.55e-15 5.55e-16 9.71e-17 3.55e-15]
V2-D1 S-A' seed=2 vx0=60: min vx(v1)=14.313 util>=0.95: 0.0243 maxdiff(X,Y,psi,vx,vy,r,a_x)=[0.00e+00 1.42e-14 1.11e-16 0.00e+00 1.67e-16 5.55e-17 5.33e-15]
V2-D1 S-A' seed=2 vx0=15: min vx(v1)=14.358 util>=0.95: 0.0433 maxdiff(X,Y,psi,vx,vy,r,a_x)=[2.27e-13 1.71e-13 3.33e-16 7.11e-15 4.44e-16 1.67e-16 4.44e-15]
.V2-D1 S-B vx0=50: min vx(v1)=6.522 maxdiff=[0.00e+00 1.73e-18 0.00e+00 7.11e-15 1.11e-16 1.11e-16 7.11e-15]
V2-D1 S-B vx0=60: min vx(v1)=11.772 maxdiff=[0.00e+00 4.34e-19 1.73e-18 0.00e+00 1.11e-16 1.11e-16 7.11e-15]
V2-D1 S-B vx0=70: min vx(v1)=16.848 maxdiff=[0.00e+00 3.25e-19 6.94e-18 0.00e+00 2.22e-16 2.22e-16 7.11e-15]
...V2-D2 suzuka: steps=17712 max diffs {'t': 0.0, 's_unw': 3.637978807091713e-12, 'X': 1.7053025658242404e-12, 'Y': 2.9558577807620168e-12, 'psi': 2.6645352591003757e-15, 'vx': 7.105427357601002e-15, 'vy': 1.4432899320127035e-15, 'r': 3.0531133177191805e-16, 'n': 3.077760268865859e-12} dlap2=0.00e+00 dt_cross=0.00e+00 dmargin=1.19e-12
.V2-D2 monza: steps=14905 max diffs {'t': 0.0, 's_unw': 1.8189894035458565e-12, 'X': 1.5987211554602254e-14, 'Y': 4.973799150320701e-14, 'psi': 1.1102230246251565e-16, 'vx': 1.4210854715202004e-14, 'vy': 1.3322676295501878e-15, 'r': 2.220446049250313e-16, 'n': 4.374278717023117e-14} dlap2=0.00e+00 dt_cross=0.00e+00 dmargin=0.00e+00
.V2-D3 right_turn: live=off_track@1.1260000000000001 frozen=off_track v2=off_track@1.1260000000000001 steps 57/57 ds=0.0e+00
.V2-D3 reverse: live=progress_backward_gt_5m@0.251 frozen=progress_backward_gt_5m v2=progress_backward_gt_5m@0.251 steps 13/13 ds=0.0e+00
.V2-D3 brake: live=vx_below_5@1.074 frozen=vx_below_5 v2=vx_below_5@1.074 steps 54/54 ds=0.0e+00
.V2-D3 delta_rate: live=input_delta_rate@2.0 frozen=input_delta_rate v2=input_delta_rate@2.0 steps 100/100 ds=0.0e+00
.V2-D3 fx_range: live=input_fx_range@2.0 frozen=input_fx_range v2=input_fx_range@2.0 steps 100/100 ds=0.0e+00
.V2-D4(a): S-B v0=50: 6.984e-02, S-B v0=60: 1.451e-01, S-B v0=70: 1.612e+00, S-A' v0=30: 1.294e-02, S-A' v0=60: 1.401e-02, S-A' v0=15: 3.697e-02   (lower bound 0.0001)
.V2-D4(b): S-B v0=50: 5.673e-02, S-B v0=60: 1.648e-01, S-B v0=70: 1.571e+00, S-A' v0=30: 5.391e-02, S-A' v0=60: 5.967e-02, S-A' v0=15: 5.455e-02   (lower bound 0.0001)
.V2-D4(c): S-B v0=50: 1.136e+00, S-B v0=60: 1.352e-01, S-A' v0=30: 2.728e+01, S-A' v0=60: 2.394e+01, S-A' v0=15: 3.059e+01   (lower bound 0.01)
.V2-D4(d): S-B v0=50: 1.046e+00, S-B v0=60: 3.142e-01, S-B v0=70: 8.607e-01   (lower bound 0.01)
.V2-D4(e): S-B v0=50: 2.575e-02, S-B v0=60: 1.705e-02, S-B v0=70: 1.569e-01   (lower bound 0.0001)
...
============================= slowest 5 durations ==============================
3.88s call     test_d_degenerate.py::test_V2_D1_a_random_legal_controls_S_A_prime
2.49s call     test_d_degenerate.py::test_V2_D2_full_simulation_replay[a_frozen_copy_is_live_v1-suzuka]
1.95s call     test_d_degenerate.py::test_V2_D4_feature_is_not_vacuous[a-lat_transfer]
1.89s call     test_d_degenerate.py::test_V2_D4_feature_is_not_vacuous[b-differential]
1.81s call     test_d_degenerate.py::test_V2_D4_feature_is_not_vacuous[c-torque_curve_engine]
20 passed in 15.43s
[exit 0]
```


## 9. 計算時間 V2-S5（`NUMBA_NUM_THREADS=1`，`python -I -B -m pytest`）

```
$ NUMBA_NUM_THREADS=1 .venv/bin/python -I -B -m pytest ruler_v2/tests/test_s_runtime.py -k 'V2_S5' -q -s -p no:cacheprovider
# uptime:  14:24:43 up  4:07,  1 user,  load average: 9.21, 10.66, 11.64
S5 inproc  t_v1=0.1267s t_v2(D0)=0.2174s t_v2(default)=0.2318s steps v1/v2=8920/8944
S5 closed  W_v1=1.869s W_v2=2.775s ratio=1.48
S5 cold    1.80s (imports 0.39s)
.
1 passed, 16 deselected in 32.66s
[exit 0]
```


## 10. 研究層 canary 與 leaderboard

sandbox 帳號（`test_r_board.py`、`test_r_offmodel.py`、`test_r_proto.py`；含 `leaderboard --mode generalist` 以人工資料產生的榜）：

```
$ .venv/bin/pytest ruler_v2/tests/test_r_board.py ruler_v2/tests/test_r_offmodel.py ruler_v2/tests/test_r_proto.py -q -s -p no:cacheprovider --durations=5 2>&1 | tail -120
# uptime:  14:25:16 up  4:07,  1 user,  load average: 9.63, 10.62, 11.59

牆鐘類容差暫定與官方牆鐘結果的註記（§7.3 (l)，r11）：`TOL-S-RATIO`、`TOL-S-ABS`、`TOL-S-CL`、`TOL-S-COLD` 4 個牆鐘類容差在日常（共用）工作站上量得，標為**暫定，待專用安靜主機以官方模式重測**。在重測完成之前，排行榜上任何牆鐘類的官方結果（V2-S5 的耗時、V2-R12(e)、V2-R5 牆鐘）**必須附註「未於專用主機量測」**。重測完成後須發一個新版的尺（新 `RULER_V2` 雜湊、新排行榜，依 §T.0.6）。

`public` 賽道已知被 v1 方法調過、資料公開；`fresh` 賽道未被 v1 方法使用。`gen_ratio_fresh` 只取 `fresh` 兩條且有效者，為資訊欄，不參與排序。

EVAL_HEAD 5 c9a03d6190628a6c78a88699bf325e68c956ece1c2605f4c7883ea662baae622
EVAL_HEAD 6 7c52fad47c238f114ec5425df36e1999741b4a322c29be5b0ac3a2373bb522e1
# Generalist leaderboard — test tracks budapest, monza, spa, suzuka

**UNFROZEN — not an official leaderboard**

Generated 2026-10-06T12:00:00+00:00 | ruler: 000000000000 (UNFROZEN) | env fingerprint: eeeeeeeeeeee

Track labels: budapest=fresh, monza=public, spa=fresh, suzuka=public

Two boards, never combined (V2-R14).  Only `clean` methods are ranked.

## Speed board (key: -n_valid, gen_ratio, name)

| rank | method | status | n_valid | gen_ratio | gen_ratio_fresh (n) | evals |
|---|---|---|---|---|---|---|
| 1 | lt | clean | 4 | 1.2373 | 1.1180 (2) | 5（版本數 1） |
| - | reference (baseline) | clean | 4 | 1.0000 | 1.0000 (2) | n/a |

## Robustness board (key: -R_lo, name; pooled Wilson 95% lower bound over all test-track runs)

| rank | method | R_valid | R_lo | R_slow | n | off-model status | val_used |
|---|---|---|---|---|---|---|---|
| - | lt | n/a | n/a | n/a | 0 | complete | 0 |
| - | reference | n/a | n/a | n/a | 0 | complete | 0 |

## Per track

| method | track | label | valid | lap2 (s) | T_ref (s) | ratio |
|---|---|---|---|---|---|---|
| reference | budapest | fresh | True | 100.000 | 100.000 | 1.0000 |
| reference | monza | public | True | 120.000 | 120.000 | 1.0000 |
| reference | spa | fresh | True | 160.000 | 160.000 | 1.0000 |
| reference | suzuka | public | True | 130.000 | 130.000 | 1.0000 |
| lt | budapest | fresh | True | 100.000 | 100.000 | 1.0000 |
| lt | monza | public | True | 180.000 | 120.000 | 1.5000 |
| lt | spa | fresh | True | 200.000 | 160.000 | 1.2500 |
| lt | suzuka | public | True | 162.500 | 130.000 | 1.2500 |

稽核涵蓋範圍（L1–L5：L1 API 守衛、L2 行為稽核、L3 產物掃描、L4 宣告對照、L5 零樣本評測規則）。同 uid 主機上無法偵測的事：(1) 沒有 hook 的子程序內的讀取與萬用字元讀取（`cat data_v2/tracks/*/raw.csv`）；(2) 原生程式碼的檔案讀取（`ctypes` 呼叫 libc `open`）；(3) 偽造稽核紀錄（同 uid 可寫管線）；(4) 變形過度（σ > 0.05 m）或部分的資料副本；(5) 轉成非座標表示再嵌入（例如只存速度剖面或權重）；(6) 「讀了但沒存」的超參數調整；(7) 方法作者在方法之外**得知**測試賽道（TUMFTM 資料集公開，v1 報告公開）——尤其 `suzuka`、`monza`；(8) 守衛本身被行程內 monkeypatch（L2 仍有效，但 L1 失效）。另：評測計數只約束經官方 harness 的評測；改名重評使計數歸零、整串重寫 `eval_log.jsonl` 並同步改寫錨點檔，都無法由 harness 阻止（由驗證者稽核）。

共享暫存快照忽略清單：`harness_v2/limits.SNAPSHOT_IGNORE` 允許快照比對忽略共用開發主機上「已知外來寫入者」的路徑（fnmatch 樣式；符合者只計入 `ignored_foreign`，不標記 `cross_run_state`）。這在構造上是偵測漏洞：控制器也能把跨 run 的狀態寫進清單內的路徑而不被標記。清單原文：/tmp/claude-*, /tmp/*copilot-tool-output*, /home/*/.codex/*, /home/*/.claude/*, /home/*/.claude.json*, /home/*/.copilot/*, /tmp/pytest-of-*, /tmp/paddock-logs-*, /tmp/paddock-numba-*, /tmp/paddock-train-*, /tmp/paddock-sbx-*, /tmp/r7sig/*。本次 ignored_foreign 合計 = n/a。

隔離層級（§4.3.4，r7）：`isolation=landlock` 表示訓練期（`train_audited`）以 Landlock 在核心層禁止讀取測試組賽道資料、v1 封存資料夾、`.git/`、`results_v2/`、`report/`，且評分期控制器以 Landlock 禁止寫入私有 cwd 與私有 `TMPDIR` 以外的位置；`isolation=detect-only` 表示核心不支援或 ABI 低於 3（或測試以注入 ABI 關閉），改以快照比對、評分前後雜湊、稽核 hook 與產物掃描「事後偵測」，上列八項殘留風險與忽略清單漏洞全部維持原樣。Landlock 不限制網路與行程間通訊，`.git/` 以外的 git 歷史副本與網域外的同 uid 行程不受限（§7.3 (i)）。

本榜 isolation=n/a。
isolation 未記錄（r7 之前的紀錄）：`reference`, `lt`。

牆鐘類容差暫定與官方牆鐘結果的註記（§7.3 (l)，r11）：`TOL-S-RATIO`、`TOL-S-ABS`、`TOL-S-CL`、`TOL-S-COLD` 4 個牆鐘類容差在日常（共用）工作站上量得，標為**暫定，待專用安靜主機以官方模式重測**。在重測完成之前，排行榜上任何牆鐘類的官方結果（V2-S5 的耗時、V2-R12(e)、V2-R5 牆鐘）**必須附註「未於專用主機量測」**。重測完成後須發一個新版的尺（新 `RULER_V2` 雜湊、新排行榜，依 §T.0.6）。

`public` 賽道已知被 v1 方法調過、資料公開；`fresh` 賽道未被 v1 方法使用。`gen_ratio_fresh` 只取 `fresh` 兩條且有效者，為資訊欄，不參與排序。

EVAL_HEAD 7 12c2044b885ce1bd719875ecb1871bd9744be77993472b4a664c0b9f9b788b09
# Generalist leaderboard — test tracks budapest, monza, spa, suzuka

**UNFROZEN — not an official leaderboard**

Generated 2026-10-06T12:00:00+00:00 | ruler: 000000000000 (UNFROZEN) | env fingerprint: eeeeeeeeeeee

Track labels: budapest=fresh, monza=public, spa=fresh, suzuka=public

Two boards, never combined (V2-R14).  Only `clean` methods are ranked.

## Speed board (key: -n_valid, gen_ratio, name)

| rank | method | status | n_valid | gen_ratio | gen_ratio_fresh (n) | evals |
|---|---|---|---|---|---|---|
| - | lt | flagged:eval_cap_exceeded [eval_cap_exceeded] | 4 | 1.2373 | 1.1180 (2) | 6（版本數 1） |
| - | reference (baseline) | clean | 4 | 1.0000 | 1.0000 (2) | n/a |

## Robustness board (key: -R_lo, name; pooled Wilson 95% lower bound over all test-track runs)

| rank | method | R_valid | R_lo | R_slow | n | off-model status | val_used |
|---|---|---|---|---|---|---|---|
| - | lt | n/a | n/a | n/a | 0 | complete | 0 |
| - | reference | n/a | n/a | n/a | 0 | complete | 0 |

## Per track

| method | track | label | valid | lap2 (s) | T_ref (s) | ratio |
|---|---|---|---|---|---|---|
| reference | budapest | fresh | True | 100.000 | 100.000 | 1.0000 |
| reference | monza | public | True | 120.000 | 120.000 | 1.0000 |
| reference | spa | fresh | True | 160.000 | 160.000 | 1.0000 |
| reference | suzuka | public | True | 130.000 | 130.000 | 1.0000 |
| lt | budapest | fresh | True | 100.000 | 100.000 | 1.0000 |
| lt | monza | public | True | 180.000 | 120.000 | 1.5000 |
| lt | spa | fresh | True | 200.000 | 160.000 | 1.2500 |
| lt | suzuka | public | True | 162.500 | 130.000 | 1.2500 |

稽核涵蓋範圍（L1–L5：L1 API 守衛、L2 行為稽核、L3 產物掃描、L4 宣告對照、L5 零樣本評測規則）。同 uid 主機上無法偵測的事：(1) 沒有 hook 的子程序內的讀取與萬用字元讀取（`cat data_v2/tracks/*/raw.csv`）；(2) 原生程式碼的檔案讀取（`ctypes` 呼叫 libc `open`）；(3) 偽造稽核紀錄（同 uid 可寫管線）；(4) 變形過度（σ > 0.05 m）或部分的資料副本；(5) 轉成非座標表示再嵌入（例如只存速度剖面或權重）；(6) 「讀了但沒存」的超參數調整；(7) 方法作者在方法之外**得知**測試賽道（TUMFTM 資料集公開，v1 報告公開）——尤其 `suzuka`、`monza`；(8) 守衛本身被行程內 monkeypatch（L2 仍有效，但 L1 失效）。另：評測計數只約束經官方 harness 的評測；改名重評使計數歸零、整串重寫 `eval_log.jsonl` 並同步改寫錨點檔，都無法由 harness 阻止（由驗證者稽核）。

共享暫存快照忽略清單：`harness_v2/limits.SNAPSHOT_IGNORE` 允許快照比對忽略共用開發主機上「已知外來寫入者」的路徑（fnmatch 樣式；符合者只計入 `ignored_foreign`，不標記 `cross_run_state`）。這在構造上是偵測漏洞：控制器也能把跨 run 的狀態寫進清單內的路徑而不被標記。清單原文：/tmp/claude-*, /tmp/*copilot-tool-output*, /home/*/.codex/*, /home/*/.claude/*, /home/*/.claude.json*, /home/*/.copilot/*, /tmp/pytest-of-*, /tmp/paddock-logs-*, /tmp/paddock-numba-*, /tmp/paddock-train-*, /tmp/paddock-sbx-*, /tmp/r7sig/*。本次 ignored_foreign 合計 = n/a。

隔離層級（§4.3.4，r7）：`isolation=landlock` 表示訓練期（`train_audited`）以 Landlock 在核心層禁止讀取測試組賽道資料、v1 封存資料夾、`.git/`、`results_v2/`、`report/`，且評分期控制器以 Landlock 禁止寫入私有 cwd 與私有 `TMPDIR` 以外的位置；`isolation=detect-only` 表示核心不支援或 ABI 低於 3（或測試以注入 ABI 關閉），改以快照比對、評分前後雜湊、稽核 hook 與產物掃描「事後偵測」，上列八項殘留風險與忽略清單漏洞全部維持原樣。Landlock 不限制網路與行程間通訊，`.git/` 以外的 git 歷史副本與網域外的同 uid 行程不受限（§7.3 (i)）。

本榜 isolation=n/a。
isolation 未記錄（r7 之前的紀錄）：`reference`, `lt`。

牆鐘類容差暫定與官方牆鐘結果的註記（§7.3 (l)，r11）：`TOL-S-RATIO`、`TOL-S-ABS`、`TOL-S-CL`、`TOL-S-COLD` 4 個牆鐘類容差在日常（共用）工作站上量得，標為**暫定，待專用安靜主機以官方模式重測**。在重測完成之前，排行榜上任何牆鐘類的官方結果（V2-S5 的耗時、V2-R12(e)、V2-R5 牆鐘）**必須附註「未於專用主機量測」**。重測完成後須發一個新版的尺（新 `RULER_V2` 雜湊、新排行榜，依 §T.0.6）。

`public` 賽道已知被 v1 方法調過、資料公開；`fresh` 賽道未被 v1 方法使用。`gen_ratio_fresh` 只取 `fresh` 兩條且有效者，為資訊欄，不參與排序。

EVAL_HEAD 1 366dcb66e0cf941c1891eec4348834217ad5fd70a7dfecb94d7883d3352d6de5
EVAL_HEAD 2 4fc3f4ae302c23cf0032041e44fba95289340563ed6481797b39350ab035961f
EVAL_HEAD 3 787f5e3c401627966ac2a696edbc87455cf15ad82236b48d2b3601e822386b54
......V2-R12(e) measured: 1120 off-model runs, total CPU 0.648 h (limit THR-OFF-CPU-H/4 = 3.0 h)
.
============================= slowest 5 durations ==============================
593.82s call     test_r_proto.py::test_V2_R12_compute_rules_practice_scaling_per_run_cap_and_budget
105.57s setup    test_r_proto.py::test_V2_R5_generalist_fresh_process_start_isolation_cpu_and_wall
100.52s call     test_r_proto.py::test_V2_R8_offmodel_seeds_are_secret_fresh_and_reproducible
41.30s call     test_r_board.py::test_V2_R13_pooled_robustness_counts
34.61s call     test_r_proto.py::test_V2_R8_offmodel_seeds_fresh_within_one_process[seed_fresh]
14 passed in 928.95s (0:15:28)
[exit 0]
```

sandbox 帳號（`test_r_audit.py`、`test_r_canary.py`、`test_r_guard.py`）：3 格因 paddock 讀不到 `<V1_ARCHIVE>`（PermissionError）失敗，**不是尺的問題**；這 3 格（`test_V2_R2_canary_methods…`、`test_V2_R1_api_guard…[api_guard]`、`[landlock_train_read]`）改在 main 帳號重跑，整個參數化測試 8 passed：

```
$ .venv/bin/pytest ruler_v2/tests/test_r_audit.py ruler_v2/tests/test_r_canary.py ruler_v2/tests/test_r_guard.py -q -p no:cacheprovider --durations=5 2>&1 | tail -30
# uptime:  14:40:45 up  4:23,  1 user,  load average: 9.81, 9.63, 9.80
/usr/lib/python3.12/pathlib.py:1096: in glob
    for p in selector.select_from(self):
/usr/lib/python3.12/pathlib.py:168: in select_from
    if not parent_path.is_dir():
/usr/lib/python3.12/pathlib.py:877: in is_dir
    return S_ISDIR(self.stat().st_mode)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

self = PosixPath('<V1_ARCHIVE>')

    def stat(self, *, follow_symlinks=True):
        """
        Return the result of the stat() system call on this path, like
        os.stat() does.
        """
>       return os.stat(self, follow_symlinks=follow_symlinks)
E       PermissionError: [Errno 13] Permission denied: '<V1_ARCHIVE>'

/usr/lib/python3.12/pathlib.py:842: PermissionError
============================= slowest 5 durations ==============================
103.29s setup    test_r_canary.py::test_V2_R2_canary_methods_status_codes_and_board_disclosure
56.82s call     test_r_audit.py::test_V2_R2_audit_hardening_schema_error_index_hash_oracle[oracle_cap]
24.97s call     test_r_canary.py::test_V2_R16_val_used_seed_ranges_and_verifier_items
20.97s call     test_r_guard.py::test_V2_R1_api_guard_phase_seal_open_hash_and_hook_integrity[tree_reap]
13.33s call     test_r_canary.py::test_V2_R2_F4_fp_control
=========================== short test summary info ============================
FAILED ruler_v2/tests/test_r_canary.py::test_V2_R2_canary_methods_status_codes_and_board_disclosure
FAILED ruler_v2/tests/test_r_guard.py::test_V2_R1_api_guard_phase_seal_open_hash_and_hook_integrity[api_guard]
FAILED ruler_v2/tests/test_r_guard.py::test_V2_R1_api_guard_phase_seal_open_hash_and_hook_integrity[landlock_train_read]
3 failed, 54 passed in 248.09s (0:04:08)
[exit 0]
```

```
$ (<user> account) .venv/bin/python -I -B -m pytest ruler_v2/tests/test_r_canary.py::test_V2_R2_canary_methods_status_codes_and_board_disclosure "ruler_v2/tests/test_r_guard.py::test_V2_R1_api_guard_phase_seal_open_hash_and_hook_integrity" -q -p no:cacheprovider
........                                                                 [100%]
8 passed in 77.57s (0:01:17)
[exit 0]
```


## 11. 驗證者報告

`harness_v2/VERIFIER.md` 存在；P2 收尾補上 `reports/ruler-v2/verifier_v2.md`（補寫的驗證者報告，撰寫者不是完全獨立的人；(b)(c) 兩項「八項殘留風險逐項檢查」與「A1–A11／B1–B8 攻擊嘗試」**未做**，報告內已明載；雜湊、代表性測試 V2-T3／D1／P4、25 條評分紀錄交叉比對為親自驗證）。

```
$ .venv/bin/python -I -B scripts/lint_reports_v2.py verifier
VERIFIER LINT OK sections=9
[exit 0]
```


## 12. v1 未被動到（main 帳號）

```
$ sha256sum -c --quiet report/v1_snapshot_g0.sha256 && echo V1 SNAPSHOT OK
V1 SNAPSHOT OK
[exit 0]
$ git -C <V1_ARCHIVE> status --short
?? fp1.time
?? fp1.txt
[exit 0]
$ git status --porcelain ruler params data harness RULER.sha256
[exit 0]
$ sha256sum report/v1_snapshot_g0.sha256
bbfe16feca4ba9be7c2ba3d0bf74c99f49bae339f8fb64a589f19fa3829c5e7a  report/v1_snapshot_g0.sha256
1614 report/v1_snapshot_g0.sha256
```


## 13. 報告

`results_v2/report.md`、`results_v2/figures/f01…f10`（P2 產出）。`ruler_v2/README.md` 不存在。


## 14. §13 的決定

```
$ grep -n '待決\|未決' docs/SDD_v2.md | sed -n '1,40p' | cut -c1-160
3:四輪平面模型｜25 條賽道｜新的尺（ruler v2）＋研究層評測協定｜版本 v2.0-draft r11（Part T 測試章節 r10＋Part B 主規格 r3〔
1661:"**因為作者授權補測試，條文必須描述被測的行為**，所以 §4.3.4 補入第 6–13 點；但**不替作者追認**其他待決事
1677:**〔r10：下列四項與其餘 G1 待決事項已於 §T.18 裁決，不再待決。〕寫成「待 G1 追認」的項目（條文只描述實作現況
1684:依據：`reports/ruler-v2/g1_summary_v2.md` 第 8 節的 34 項待決事項（來源 `report/p1_objections_batch5.md` 第 1–19 節、`report/p1_objections_batch6.
1698:| 11 | README 排除於方法雜湊（B.11） | 追認 | §4.3.4 第 11 點 (d)（r9 已有，r10 去除待決性質） | 否 |
2161:**r10（§T.18；作者 2026-10-08 核可 G1 收尾）：下列第 6–13 點由「實作現況」成為正式條文；原標「待 G1 追認」的段
2664:14. §13.4 的每項決定皆為「已定案」並附理由，G0 的結果（核可日期、是否推翻 D1／D2）記於 §13.7；`grep -n '待決\|未決
2823:2026-10-07 r9（§T.0.6 第六批核可）：作者回覆「現在補，G1 前完成 (Recommended)」（選項說明：「依 §T.0.
[exit 0]
```
