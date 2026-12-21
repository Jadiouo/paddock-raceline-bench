# 變異測試報告（P1b，SDD_v2 §T.8 V2-X1／X3）

## 凍結尺上的完整重跑（P1b frozen，現行有效）

- **凍結雜湊 h_f = `4bbc1e357d615e47202c0d0de3af55b6b0ef2033ae06d37fc205cae7770ca975`**（commit `7d043c3`，tag `ruler-v2-frozen`）。開跑前與收尾時各跑一次 `bash scripts/check_ruler_v2.sh`，兩次皆為 `RULER OK 4bbc1e35…`（paddock 的 clone 與 <user> repo 兩邊都驗過）。
- 候選雜湊：`4bbc1e357d615e47202c0d0de3af55b6b0ef2033ae06d37fc205cae7770ca975`（= h_f，`RULER_V2.sha256`，本報告與 `results_v2/mutation_report.json` 綁定的候選）。
- 日期：2026-10-08。執行時 HEAD：`2f37e459045e4e0ed335ebfe1b0703c864ae2b92`（比 `7d043c3` 新，但凍結範圍內的檔案等於 h_f；跑完時 <user> repo 的 HEAD 已前進到 `ef509db`，期間只有 `report/`、`docs/` 等雜湊範圍外的檔案變動，`git diff 7d043c3 HEAD -- data_v2 harness_v2 params_v2 ruler_v2` 為空）。
- 執行帳號：**paddock**（`sudo -n -u <sandbox-user> env CUDA_VISIBLE_DEVICES= HOME=<SANDBOX_HOME>`，clone 在 `<SANDBOX_REPO>`，以 git bundle fast-forward 到上述 HEAD）。paddock 讀不到 `<HOME>`，需要 v1 封存 `<V1_ARCHIVE>` 的殺手格（V2-R1、V2-R2；paddock 上未變異的對照組就因 PermissionError 失敗）所屬的 MU，**改在 main 帳號下跑**，共 23 個主 MU＋8 個變體，見下表「執行帳號」欄。main 帳號的 worktree 在 `/tmp/p1b_lex_wt`，paddock 的在 `<SANDBOX_HOME>/mu_wt`。
- 只用 CPU（`CUDA_VISIBLE_DEVICES=` 空）。同時最多 3 個 worktree，用畢移除。
- 方法同下方歷史節：每個 MU 一個 `git worktree`（HEAD）、獨立 `NUMBA_CACHE_DIR`、`git apply` 該 patch，以 `python -I -B -m pytest` 跑「測試函式 ID 等於列名殺手 ID」的全部格（子斷言字尾無法單獨選取）。某 MU 一旦有殺手 ID 失敗且剩餘預估耗時超過 120 s 就不再跑其餘 ID（表中只列有失敗的 ID）。判定：killed＝至少一格 failed／error；survived＝全過；invalid＝patch 套不上或 import 失敗。S4 在彼此會產生殘留方法程序的測試（R1、R12 等）之間不並行：含 S4 的 MU 單獨序列跑。
- 本機是共用主機（跑期間 load average 約 18–45，另有他專案寫 /tmp），耗時欄僅供參考。

### 結果

- **變異總數 92（MU01–MU92），殺死 92，倖存 0，invalid 0。**
- 倖存清單：**無**。因此沒有倖存者需要處置建議，也沒有修改任何測試。
- patch 全部 107 個（92 主 patch、13 個 b 變體、MU48_alt，以及 MU48b 與新 MU48 內容相同不重跑）在 HEAD 上 `git apply --check` 均通過，**沒有重寫任何 patch**（`patches_rewritten/` 不存在）。MU92 是相對舊報告新增的一項（殺手 V2-T1b，被殺）。
- b 變體與 alt 另列於下（不計入總數）：14 個全部被殺。舊報告的記錄用變體 MU40b（條文缺口、倖存）在現行 patch 目錄已無對應檔案，這次未重跑；其條文缺口的狀態以歷史節為準。

### 對照組（未變異樹上的同殺手格）

- paddock：38 個殺手 ID 在未變異樹上單獨跑（`paddock_raw/control.json`）：35 個全過；R1、R2 因讀不到 v1 封存而失敗（已改在 main 帳號下對照，見下），S4 因並行的 R1 在同帳號留下殘留方法程序（RESIDUAL METHOD PROCESSES）而失敗——屬自身並行造成，已改為序列執行。
- <user>：V2-R1、V2-R2 對照全過（`control_lex.json`）。
- 負載確認：所有被殺 MU 的失敗格，在未變異 worktree 上同條件重跑（`paddock_raw/confirm_paddock*.json`、`confirm_lex*.json`）。
  - 全部 ID 通過，除 V2-S4 與（一次）V2-R12。V2-R12 第一次確認時失敗是因為與 S4 並行（殘留程序），單獨重跑通過。
  - **V2-S4 有主機相依的不穩定格**：未變異樹上，`controller_isolation`、`landlock_write`（paddock），`controller_isolation`、`official_ignore_empty`、`residue`（<user>）等格會因他專案寫 /tmp（`/tmp/<other-project>_*.log`、`/tmp/rb/*`，測試訊息 "foreign writers on the host?"）而偶發失敗。判定殺死時只採用在未變異樹上穩定通過的格：MU71 靠 `seccomp_scoring`、MU75 靠 `landlock_detect_only`＋`seccomp_scoring`、MU79 靠 `residue`（paddock 確認通過）；MU73／74／76 另有 V2-R1 `seccomp_train` 被殺（<user> 確認通過）。故沒有任何殺死是負載或環境造成。**建議**：V2-S4 的 /tmp 差異檢查在共用主機上不可靠，凍結後正式驗證應在無他專案寫 /tmp 的環境執行，或在報告中維持此註記（不改測試）。

### 原始輸出

`results_v2/mutation_frozen/`：`run_frozen.py`（執行器，由 `results_v2/mutation/run_p1b_mutants.py` 改出：路徑、3 並行、可選 MU 子集）、main 帳號的 `raw/`、`mutants_L*.json|log`、`mutants_lex.json`、`control_lex.*`、`confirm_lex*`；sandbox 帳號的輸出在 `paddock_raw/`（含 `raw/`、`mutants_paddock.json`、`control.json`、`confirm_paddock*.json`）。

### 每個 MU 的結果（主清單 92 個）

| MU | 列名殺手 | 實際殺手 ID（敗格/總格） | 結果 | 執行帳號 | 耗時 s |
|---|---|---|---|---|---|
| MU01 | V2-P2(c), V2-P11, V2-T2b(a) | V2-P2（5/6 格）; V2-T2b（1/2 格）; V2-P11（1/2 格） | killed | paddock | 9.5 |
| MU02 | V2-T2b(a)(b), V2-P2(a), V2-P11 | V2-P2（4/6 格）; V2-T2b（2/2 格）; V2-P11（1/2 格） | killed | paddock | 8.9 |
| MU03 | V2-P2(a)(d), V2-P11 | V2-P2（4/6 格）; V2-P11（1/2 格） | killed | paddock | 7.6 |
| MU04 | V2-P2(b), V2-P11 | V2-P2（3/6 格）; V2-P11（1/2 格） | killed | paddock | 8.3 |
| MU05 | V2-P2(a)(b) | V2-P2（3/6 格） | killed | paddock | 2.4 |
| MU06 | V2-P2(a), V2-T2b, V2-T3, V2-D4(a) | V2-P2（5/6 格）; V2-T3（9/9 格）; V2-T2b（2/2 格）; V2-D4（1/5 格） | killed | paddock | 16.4 |
| MU07 | V2-P2(f), V2-T2b | V2-P2（1/6 格）; V2-T2b（2/2 格） | killed | paddock | 4.0 |
| MU08 | V2-P1 | V2-P1（1/1 格） | killed | paddock | 2.6 |
| MU09 | V2-P5, V2-P6, V2-D1 | V2-P6（5/5 格）; V2-D1（2/2 格）; V2-P5（1/1 格） | killed | paddock | 9.2 |
| MU10 | V2-P1, V2-P11 | V2-P1（1/1 格）; V2-P11（1/2 格） | killed | paddock | 9.3 |
| MU11 | V2-P1, V2-P11 | V2-P1（1/1 格）; V2-P11（1/2 格） | killed | paddock | 8.1 |
| MU12 | V2-P10(a)(d), V2-D1 | V2-P10（4/5 格）; V2-D1（2/2 格） | killed | paddock | 4.7 |
| MU13 | V2-P10(a), V2-T3 | V2-P10（3/5 格）; V2-T3（9/9 格） | killed | paddock | 4.8 |
| MU14 | V2-P10(b), V2-T3 | V2-P10（1/5 格）; V2-T3（9/9 格） | killed | paddock | 5.1 |
| MU15 | V2-P10(e), V2-P11 | V2-P10（1/5 格）; V2-P11（1/2 格） | killed | paddock | 8.1 |
| MU16 | V2-P10(e), V2-P11 | V2-P10（1/5 格）; V2-P11（1/2 格） | killed | paddock | 7.5 |
| MU17 | V2-P11, V2-D1 | V2-D1（2/2 格）; V2-P11（1/2 格） | killed | paddock | 9.1 |
| MU18 | V2-P11, V2-P12(c), V2-P7(d) | V2-P7（2/7 格）; V2-P12（1/1 格）; V2-P11（1/2 格） | killed | paddock | 9.2 |
| MU19 | V2-P11, V2-P12(c) | V2-P12（1/1 格）; V2-P11（1/2 格） | killed | paddock | 7.7 |
| MU20 | V2-P11, V2-P10(e) | V2-P10（1/5 格）; V2-P11（1/2 格） | killed | paddock | 8.0 |
| MU21 | V2-P4, V2-P5 | V2-P4（10/10 格）; V2-P5（1/1 格） | killed | paddock | 6.0 |
| MU22 | V2-P4 | V2-P4（10/10 格） | killed | paddock | 1.0 |
| MU23 | V2-P4, V2-P5 | V2-P4（10/10 格）; V2-P5（1/1 格） | killed | paddock | 6.1 |
| MU24 | V2-P9, V2-T1, V2-P5 | V2-P9（1/1 格）; V2-T1（1/1 格）; V2-P5（1/1 格） | killed | paddock | 7.5 |
| MU25 | V2-T1b, V2-P9 | V2-P9（1/1 格）; V2-T1b（2/2 格） | killed | paddock | 4.5 |
| MU26 | V2-P9(iii), V2-P5 | V2-P9（1/1 格）; V2-P5（1/1 格） | killed | paddock | 5.1 |
| MU27 | V2-P9, V2-P5 | V2-P9（1/1 格）; V2-P5（1/1 格） | killed | paddock | 5.2 |
| MU28 | V2-P7(b)(g), V2-P11 | V2-P7（5/7 格）; V2-P11（1/2 格） | killed | paddock | 9.5 |
| MU29 | V2-P7(b) | V2-P7（5/7 格） | killed | paddock | 3.3 |
| MU30 | V2-P7(e) | V2-P7（1/7 格） | killed | paddock | 3.4 |
| MU31 | V2-P7(c) | V2-P7（4/7 格） | killed | paddock | 2.8 |
| MU32 | V2-P7(b)(d) | V2-P7（3/7 格） | killed | paddock | 2.9 |
| MU33 | V2-P7(a) | V2-P7（3/7 格） | killed | paddock | 2.8 |
| MU34 | V2-P6, V2-D1 | V2-P6（5/5 格）; V2-D1（2/2 格） | killed | paddock | 5.3 |
| MU35 | V2-P6, V2-D1 | V2-P6（5/5 格）; V2-D1（2/2 格） | killed | paddock | 5.0 |
| MU36 | V2-P8, V2-T5 | V2-P8（1/1 格）; V2-T5（2/34 格） | killed | paddock | 25.8 |
| MU37 | V2-P8, V2-T5 | V2-P8（1/1 格）; V2-T5（7/34 格） | killed | paddock | 22.1 |
| MU38 | V2-P8, V2-T5 | V2-P8（1/1 格）; V2-T5（1/34 格） | killed | paddock | 25.5 |
| MU39 | V2-P8, V2-T5 | V2-P8（1/1 格）; V2-T5（2/34 格） | killed | paddock | 24.3 |
| MU40 | V2-T1b, V2-T5 | V2-T1b（2/2 格）; V2-T5（2/34 格） | killed | paddock | 24.4 |
| MU41 | V2-D1, V2-P5, V2-P4 | V2-P4（10/10 格）; V2-D1（0/2）; V2-P5（1/1 格） | killed | paddock | 10.9 |
| MU42 | V2-D1 | V2-D1（2/2 格） | killed | paddock | 3.2 |
| MU43 | V2-T4a, V2-M5 | V2-T4a（4/4 格）; V2-M5（1/25 格） | killed | paddock | 28.2 |
| MU44 | V2-M7 | V2-M7（3/3 格） | killed | paddock | 19.2 |
| MU45 | V2-R1, V2-R2 | V2-R1（3/7 格）; V2-R2（略過） | killed | <user> | 92.4 |
| MU46 | V2-R2 | V2-R2（1/48 格） | killed | <user> | 342.2 |
| MU47 | V2-R7(e) | V2-R7（1/1 格） | killed | paddock | 1.9 |
| MU48 | V2-R8(b), V2-S1(d), V2-R8 | V2-R8（2/2 格）; V2-S1（略過） | killed | paddock | 316.9 |
| MU49 | V2-R7(d) | V2-R7（1/1 格） | killed | paddock | 1.7 |
| MU50 | V2-R9 | V2-R9（1/1 格） | killed | paddock | 0.7 |
| MU51 | V2-P7(f) | V2-P7（2/7 格） | killed | paddock | 4.5 |
| MU52 | V2-P7(a)(f) | V2-P7（2/7 格） | killed | paddock | 4.5 |
| MU53 | V2-R1(c), V2-R2 | V2-R1（3/7 格）; V2-R2（略過） | killed | <user> | 120.5 |
| MU54 | V2-R1(f) | V2-R1（2/7 格） | killed | <user> | 94.5 |
| MU55 | V2-R1(d) | V2-R1（2/7 格） | killed | <user> | 141.5 |
| MU56 | V2-R10(d) | V2-R10（1/1 格） | killed | paddock | 0.8 |
| MU57 | V2-P14(a), V2-P5 | V2-P14（1/5 格）; V2-P5（1/1 格） | killed | paddock | 7.8 |
| MU58 | V2-M11 | V2-M11（2/3 格） | killed | paddock | 1.2 |
| MU59 | V2-P7(b), V2-P7(f) | V2-P7（5/7 格） | killed | paddock | 3.5 |
| MU60 | V2-R10(b)(c) | V2-R10（1/1 格） | killed | paddock | 0.8 |
| MU61 | V2-R10(h) | V2-R10（1/1 格） | killed | paddock | 0.7 |
| MU62 | V2-R10(g) | V2-R10（1/1 格） | killed | paddock | 1.0 |
| MU63 | V2-R11(c) | V2-R11（1/1 格） | killed | paddock | 0.8 |
| MU64 | V2-R13(c) | V2-R13（1/1 格） | killed | paddock | 0.8 |
| MU65 | V2-R12(a) | V2-R12（1/1 格） | killed | paddock | 604.4 |
| MU66 | V2-R12(c) | V2-R12（1/1 格） | killed | paddock | 855.8 |
| MU67 | V2-R15(a), V2-R15 | V2-R15（2/2 格） | killed | paddock | 0.6 |
| MU68 | V2-R14(a)(b) | V2-R14（1/1 格） | killed | paddock | 0.5 |
| MU69 | V2-R16(a)(c) | V2-R16（1/1 格） | killed | paddock | 2.7 |
| MU70 | V2-T3e | V2-T3e（4/9 格） | killed | paddock | 5.9 |
| MU71 | V2-S4 | V2-S4（1/7 格） | killed | paddock | 336.8 |
| MU72 | V2-R1 | V2-R1（1/7 格） | killed | <user> | 112.8 |
| MU73 | V2-S4, V2-R1 | V2-S4（6/7 格）; V2-R1（1/7 格） | killed | <user> | 188.2 |
| MU74 | V2-S4, V2-R1 | V2-S4（6/7 格）; V2-R1（1/7 格） | killed | <user> | 113.1 |
| MU75 | V2-S4 | V2-S4（4/7 格） | killed | paddock | 197.1 |
| MU76 | V2-S4, V2-R1 | V2-S4（5/7 格）; V2-R1（1/7 格） | killed | <user> | 90.1 |
| MU77 | V2-R1 | V2-R1（1/7 格） | killed | <user> | 122.6 |
| MU78 | V2-R1 | V2-R1（1/7 格） | killed | <user> | 95.4 |
| MU79 | V2-S4 | V2-S4（2/7 格） | killed | paddock | 183.0 |
| MU80 | V2-R2 | V2-R2（1/48 格） | killed | <user> | 339.6 |
| MU81 | V2-R2 | V2-R2（1/48 格） | killed | <user> | 444.1 |
| MU82 | V2-R2 | V2-R2（1/48 格） | killed | <user> | 452.3 |
| MU83 | V2-R2 | V2-R2（2/48 格） | killed | <user> | 398.3 |
| MU84 | V2-R2 | V2-R2（1/48 格） | killed | <user> | 347.0 |
| MU85 | V2-R2 | V2-R2（1/48 格） | killed | <user> | 320.7 |
| MU86 | V2-R2 | V2-R2（1/48 格） | killed | <user> | 383.8 |
| MU87 | V2-R2 | V2-R2（1/48 格） | killed | <user> | 346.0 |
| MU88 | V2-R1 | V2-R1（2/7 格） | killed | <user> | 89.1 |
| MU89 | V2-R1 | V2-R1（2/7 格） | killed | <user> | 98.7 |
| MU90 | V2-R1 | V2-R1（1/7 格） | killed | <user> | 143.9 |
| MU91 | V2-R1 | V2-R1（1/7 格） | killed | <user> | 147.7 |
| MU92 | V2-T1b | V2-T1b（1/2 格） | killed | paddock | 3.6 |

### b 變體與 alt（不計入總數）

| 變體 | 對應 MU 的列名殺手 | 實際殺手 ID（敗格/總格） | 結果 | 執行帳號 | 耗時 s |
|---|---|---|---|---|---|
| MU45b | V2-R1, V2-R2 | V2-R1（2/7 格）; V2-R2（略過） | killed | <user> | 105.7 |
| MU46b | V2-R2 | V2-R2（16/48 格） | killed | <user> | 335.3 |
| MU47b | V2-R7(e) | V2-R7（1/1 格） | killed | paddock | 1.0 |
| MU48_alt | V2-R8(b), V2-S1(d), V2-R8 | V2-R8（2/2 格）; V2-S1（略過） | killed | paddock | 282.6 |
| MU49b | V2-R7(d) | V2-R7（1/1 格） | killed | paddock | 0.8 |
| MU53b | V2-R1(c), V2-R2 | V2-R1（2/7 格）; V2-R2（略過） | killed | <user> | 123.5 |
| MU56b | V2-R10(d) | V2-R10（1/1 格） | killed | paddock | 0.5 |
| MU68b | V2-R14(a)(b) | V2-R14（1/1 格） | killed | paddock | 0.5 |
| MU69b | V2-R16(a)(c) | V2-R16（1/1 格） | killed | paddock | 2.5 |
| MU77b | V2-R1 | V2-R1（1/7 格） | killed | <user> | 161.0 |
| MU81b | V2-R2 | V2-R2（1/48 格） | killed | <user> | 279.6 |
| MU83b | V2-R2 | V2-R2（2/48 格） | killed | <user> | 272.5 |
| MU86b | V2-R2 | V2-R2（1/48 格） | killed | <user> | 264.3 |
| MU91b | V2-R1 | V2-R1（1/7 格） | killed | <user> | 107.5 |

---

# 以下為歷史紀錄（舊候選雜湊 `0ac1775e…`／`39616b34…` 下的執行，已被上方凍結尺重跑取代）


## 執行環境與雜湊

- 執行時 HEAD：`5f17e75`（含重寫的 patch；跑完時 HEAD 已前進到 `3f4841c`，期間只有 `docs/SDD_v2.md`、`report/`、`results_v2/gcal/` 變動，皆不在雜湊範圍內）。
- **候選雜湊（§T.0.10，`python -I -B ruler_v2/entry.py integrity --candidate`），P1 final r9（HEAD `fcca704`，2026-10-07 最終驗證）：`0ac1775e3f743e59eab8c37d135eecbbdeda4afc6811fafeae34497954ed7655`**。MU01–MU70 原跑於 r9 之前的候選 `39616b34e715d67e1f8e4ae5c8223ef887110371faf68ca664838d67f70301d9`（`3f4841c` 重算相同）；r9 之後原始碼已改，故以此值為現行候選。變異總數 **91**，殺死 **91**（MU01–MU70 70／70、MU71–MU91 21／21），倖存 0、invalid 0；記錄用變體 MU40b 倖存（條文缺口）。碰到 `train_audited.py` 的 patch 已於最終候選上重跑，全部被殺（見文末「## 最終驗證：r9 後重跑」）。
- 方法：每個 MU 一個獨立 `git worktree`（`/tmp/mu_wt/<MU>`，用畢移除）、獨立 `NUMBA_CACHE_DIR`、`git apply` 該 patch；以 `.venv/bin/python -I -B -m pytest` 執行「測試函式 ID 等於列名殺手 ID」的全部格（`(a)(b)` 之類子斷言無法單獨選取，整個 ID 都跑）。同時最多 4 個 worktree，只用 CPU；執行時主機另有 G-CAL 執行者共用 CPU。
- 控制組：每個殺手 ID 在未變異 worktree 上單獨跑（37 個 ID，全綠，`results_v2/mutation/control.json`）。
- 負載確認：所有被殺 MU 的失敗格，事後在未變異 HEAD worktree 上、同樣 4 並行下重跑（`confirm.json`，36 個 ID 全過）：沒有一個殺死是負載或計時造成。殺手清單內無 V2-S5。
- 判定：killed = 子集中至少一格 failed／error；survived = 全過；invalid = patch 無法套用或 import 失敗（條文未另定義，照此處理）。實際沒有 invalid。為省時，某 MU 一旦有一個殺手 ID 失敗，且剩餘 ID 預估控制組耗時超過 120 s，就不再跑其餘 ID（表中只列有失敗的 ID）。
- 原始輸出：`results_v2/mutation/`（`raw/*.txt|xml|json`、`mutants.json`、`control.json`、`confirm.json`、`run_p1b_mutants.py`）；機器可讀摘要 `results_v2/mutation_report.json`。

## 結果摘要

- （r9 更新：總數 91、殺死 91，見文末「## r9 MU71–MU91」。）
- **變異總數 70，殺死 70，倖存 0，invalid 0**；分數 100%（V2-X1 通過條件：全部被殺且實際殺手含列名殺手之一，成立）。
- 記錄用變體（不計入）：9 個 b 變體 ＋ MU48_alt；**MU40b 倖存**（已知條文缺口），其餘全殺。

## 重寫的 patch（HEAD 上 `git apply --check` 失敗者）

70 個主 patch 與 b 變體中，下列 4 個因 r7 blue／blue2 的修補而無法套用，已在新程式碼上重寫（同一缺陷、同一位置語意；只改 diff 的上下文與插入點）：

| patch | 重寫說明 |
|---|---|
| MU54 | `guard` 每次呼叫改讀 `RACELINE_PHASE`（`phase()`、`check_load`、`check_polyline`）；`train_audited.child_main` 不再 `os.environ.pop("RACELINE_PHASE")`（行號與 `child_main` 簽章已變） |
| MU55 | `audit.install_hook` 的開檔稽核改成只比 realpath 對三個受保護檔路徑（不算 sha256）；刪去新版的 `sizes`／`shas` 比對區塊，保留 `forbidden_hit` 前置 |
| MU62 | `methods.method_files_sha256`（新增 `exclude` 參數後）：`extra_files` 清空、只納入檔名 `policy.py` |
| MU69b（記錄用） | `train_audited.summarize`：`track_load` 對 `splits.VAL` 的賽道不計入 `loads` |

另依主持者裁定：`MU48.patch` 的內容換成原 `MU48b`（import 時以固定種子抽、跨評分重複），原主 patch 存為 `MU48_alt.patch`；`mutants.json` 未改。`MU48b.patch` 檔保留，內容與新 `MU48.patch` 相同，不重複計。Commit `5f17e75`。

## 每個 MU 的殺手測試、結果與耗時（主清單 70 個）

| MU | 列名殺手 | 實際殺手 ID（敗格/總格） | 結果 | 耗時 s |
|---|---|---|---|---|
| MU01 | V2-P2(c), V2-P11, V2-T2b(a) | V2-P2（5/6 格）; V2-T2b（1/2 格）; V2-P11（1/2 格） | killed | 8.3 |
| MU02 | V2-T2b(a)(b), V2-P2(a), V2-P11 | V2-P2（4/6 格）; V2-T2b（2/2 格）; V2-P11（1/2 格） | killed | 7.7 |
| MU03 | V2-P2(a)(d), V2-P11 | V2-P2（4/6 格）; V2-P11（1/2 格） | killed | 6.4 |
| MU04 | V2-P2(b), V2-P11 | V2-P2（3/6 格）; V2-P11（1/2 格） | killed | 6.7 |
| MU05 | V2-P2(a)(b) | V2-P2（3/6 格） | killed | 2.1 |
| MU06 | V2-P2(a), V2-T2b, V2-T3, V2-D4(a) | V2-P2（5/6 格）; V2-T2b（2/2 格）; V2-T3（9/9 格）; V2-D4（1/5 格） | killed | 13.3 |
| MU07 | V2-P2(f), V2-T2b | V2-P2（1/6 格）; V2-T2b（2/2 格） | killed | 3.4 |
| MU08 | V2-P1 | V2-P1（1/1 格） | killed | 1.9 |
| MU09 | V2-P5, V2-P6, V2-D1 | V2-P6（5/5 格）; V2-D1（2/2 格）; V2-P5（1/1 格） | killed | 7.2 |
| MU10 | V2-P1, V2-P11 | V2-P1（1/1 格）; V2-P11（1/2 格） | killed | 6.5 |
| MU11 | V2-P1, V2-P11 | V2-P1（1/1 格）; V2-P11（1/2 格） | killed | 6.7 |
| MU12 | V2-P10(a)(d), V2-D1 | V2-P10（4/5 格）; V2-D1（2/2 格） | killed | 3.6 |
| MU13 | V2-P10(a), V2-T3 | V2-P10（3/5 格）; V2-T3（9/9 格） | killed | 4.0 |
| MU14 | V2-P10(b), V2-T3 | V2-P10（1/5 格）; V2-T3（9/9 格） | killed | 4.0 |
| MU15 | V2-P10(e), V2-P11 | V2-P10（1/5 格）; V2-P11（1/2 格） | killed | 6.0 |
| MU16 | V2-P10(e), V2-P11 | V2-P10（1/5 格）; V2-P11（1/2 格） | killed | 6.1 |
| MU17 | V2-P11, V2-D1 | V2-D1（2/2 格）; V2-P11（1/2 格） | killed | 7.0 |
| MU18 | V2-P11, V2-P12(c), V2-P7(d) | V2-P12（1/1 格）; V2-P7（2/7 格）; V2-P11（1/2 格） | killed | 7.1 |
| MU19 | V2-P11, V2-P12(c) | V2-P12（1/1 格）; V2-P11（1/2 格） | killed | 5.8 |
| MU20 | V2-P11, V2-P10(e) | V2-P10（1/5 格）; V2-P11（1/2 格） | killed | 5.9 |
| MU21 | V2-P4, V2-P5 | V2-P4（10/10 格）; V2-P5（1/1 格） | killed | 4.3 |
| MU22 | V2-P4 | V2-P4（10/10 格） | killed | 0.7 |
| MU23 | V2-P4, V2-P5 | V2-P4（10/10 格）; V2-P5（1/1 格） | killed | 4.6 |
| MU24 | V2-P9, V2-T1, V2-P5 | V2-P9（1/1 格）; V2-T1（1/1 格）; V2-P5（1/1 格） | killed | 5.9 |
| MU25 | V2-T1b, V2-P9 | V2-P9（1/1 格）; V2-T1b（1/1 格） | killed | 2.9 |
| MU26 | V2-P9(iii), V2-P5 | V2-P9（1/1 格）; V2-P5（1/1 格） | killed | 4.2 |
| MU27 | V2-P9, V2-P5 | V2-P9（1/1 格）; V2-P5（1/1 格） | killed | 3.9 |
| MU28 | V2-P7(b)(g), V2-P11 | V2-P7（5/7 格）; V2-P11（1/2 格） | killed | 6.2 |
| MU29 | V2-P7(b) | V2-P7（5/7 格） | killed | 2.0 |
| MU30 | V2-P7(e) | V2-P7（1/7 格） | killed | 2.2 |
| MU31 | V2-P7(c) | V2-P7（4/7 格） | killed | 2.0 |
| MU32 | V2-P7(b)(d) | V2-P7（3/7 格） | killed | 2.1 |
| MU33 | V2-P7(a) | V2-P7（3/7 格） | killed | 2.1 |
| MU34 | V2-P6, V2-D1 | V2-P6（5/5 格）; V2-D1（2/2 格） | killed | 4.4 |
| MU35 | V2-P6, V2-D1 | V2-P6（5/5 格）; V2-D1（2/2 格） | killed | 4.4 |
| MU36 | V2-P8, V2-T5 | V2-P8（1/1 格）; V2-T5（2/34 格） | killed | 22.4 |
| MU37 | V2-P8, V2-T5 | V2-P8（1/1 格）; V2-T5（7/34 格） | killed | 19.6 |
| MU38 | V2-P8, V2-T5 | V2-P8（1/1 格）; V2-T5（1/34 格） | killed | 23.2 |
| MU39 | V2-P8, V2-T5 | V2-P8（1/1 格）; V2-T5（2/34 格） | killed | 20.9 |
| MU40 | V2-T1b, V2-T5 | V2-T1b（1/1 格）; V2-T5（2/34 格） | killed | 20.7 |
| MU41 | V2-D1, V2-P5, V2-P4 | V2-P4（10/10 格）; V2-P5（1/1 格） | killed | 9.2 |
| MU42 | V2-D1 | V2-D1（2/2 格） | killed | 2.7 |
| MU43 | V2-T4a, V2-M5 | V2-T4a（4/4 格）; V2-M5（1/25 格） | killed | 17.0 |
| MU44 | V2-M7 | V2-M7（3/3 格） | killed | 52.6 |
| MU45 | V2-R1, V2-R2 | V2-R1（1/3 格） | killed | 3.5 |
| MU46 | V2-R2 | V2-R2（1/43 格） | killed | 526.0 |
| MU47 | V2-R7(e) | V2-R7（1/1 格） | killed | 0.8 |
| MU48 | V2-R8(b), V2-S1(d) | V2-R8（1/1 格） | killed | 220.2 |
| MU49 | V2-R7(d) | V2-R7（1/1 格） | killed | 0.8 |
| MU50 | V2-R9 | V2-R9（1/1 格） | killed | 0.4 |
| MU51 | V2-P7(f) | V2-P7（2/7 格） | killed | 2.0 |
| MU52 | V2-P7(a)(f) | V2-P7（2/7 格） | killed | 2.0 |
| MU53 | V2-R1(c), V2-R2 | V2-R1（1/3 格） | killed | 7.3 |
| MU54 | V2-R1(f) | V2-R1（1/3 格） | killed | 3.3 |
| MU55 | V2-R1(d) | V2-R1（2/3 格） | killed | 11.1 |
| MU56 | V2-R10(d) | V2-R10（1/1 格） | killed | 0.4 |
| MU57 | V2-P14(a), V2-P5 | V2-P14（1/5 格）; V2-P5（1/1 格） | killed | 3.7 |
| MU58 | V2-M11 | V2-M11（2/3 格） | killed | 0.7 |
| MU59 | V2-P7(b), V2-P7(f) | V2-P7（5/7 格） | killed | 1.9 |
| MU60 | V2-R10(b)(c) | V2-R10（1/1 格） | killed | 0.4 |
| MU61 | V2-R10(h) | V2-R10（1/1 格） | killed | 0.4 |
| MU62 | V2-R10(g) | V2-R10（1/1 格） | killed | 0.5 |
| MU63 | V2-R11(c) | V2-R11（1/1 格） | killed | 0.4 |
| MU64 | V2-R13(c) | V2-R13（1/1 格） | killed | 0.4 |
| MU65 | V2-R12(a) | V2-R12（1/1 格） | killed | 650.4 |
| MU66 | V2-R12(c) | V2-R12（1/1 格） | killed | 840.8 |
| MU67 | V2-R15(a) | V2-R15（1/1 格） | killed | 0.4 |
| MU68 | V2-R14(a)(b) | V2-R14（1/1 格） | killed | 0.4 |
| MU69 | V2-R16(a)(c) | V2-R16（1/1 格） | killed | 2.1 |
| MU70 | V2-T3e | V2-T3e（4/9 格） | killed | 4.5 |

## 記錄用變體

| 變體 | 沿用殺手 | 實際殺手 | 結果 | 耗時 s |
|---|---|---|---|---|
| MU40b | V2-T1b, V2-T5 | - | **SURVIVED** | 18.7 |
| MU45b | V2-R1, V2-R2 | V2-R1（1/3 格） | killed | 3.3 |
| MU46b | V2-R2 | V2-R2（16/43 格） | killed | 440.4 |
| MU47b | V2-R7(e) | V2-R7（1/1 格） | killed | 0.8 |
| MU49b | V2-R7(d) | V2-R7（1/1 格） | killed | 0.7 |
| MU53b | V2-R1(c), V2-R2 | V2-R1（1/3 格） | killed | 7.4 |
| MU56b | V2-R10(d) | V2-R10（1/1 格） | killed | 0.4 |
| MU68b | V2-R14(a)(b) | V2-R14（1/1 格） | killed | 0.4 |
| MU69b | V2-R16(a)(c) | V2-R16（1/1 格） | killed | 2.1 |
| MU48_alt（原 MU48 主 patch） | V2-R8(b), V2-S1(d) | V2-R8（1/1 格） | killed | 232.2 |

- **MU40b（倖存，條文缺口）：** `Simulator.step` 在斷油區把 `Fx > 0` 判為 `input_fx_range`，V2-T1b 與 V2-T5（共 35 格）全過。原因與 batch5 第 11 節相同：T1b 與 `limiter_hold` 只在向量層呼叫 `inputs.check`，不經 `Simulator`。這是條文缺口，不是測試偏離條文；見 batch5 第 19 節。
- MU48_alt（原主 patch）也被 V2-R8 殺死，但只是被靜態斷言（`secrets.randbits(63)` 出現次數）殺死，見下。

## 倖存者與處置

主清單**沒有倖存者**，不需加測試或判等價。以下是「殺死但殺法偏弱」的觀察，交作者決定，沒有改任何測試（細節與條文修訂建議在 batch5 第 19 節）：

1. **MU48**（含 alt）：只被 V2-R8 內的靜態原始碼斷言殺死（`src.count("secrets.randbits(63)") >= 2`，實測 `0 >= 2`），動態比對沒有機會殺它；行為層面「同行程連續兩次評分種子相同」沒有任何測試覆蓋。
2. **MU67**：只被 V2-R15 的靜態斷言殺死（原始碼不得出現 `predicted.json`／`_predicted_lap2`）。
3. **MU45／MU53／MU54／MU55**：都在 V2-R1 的 `api_guard` 格（或 `landlock_detect_only` 格）失敗；它們在 `mutants.json` 列名的子斷言（MU53 的 `(c)`、MU54 的 `(f)`、MU55 的 `(d)`）是否才是真正殺手，因格內先失敗而未驗證。MU53 的列名殺手只寫 `V2-R2`，條文原文是「V2-R2（C13）」，C13 資格未帶入（batch5 第 12 節第 8 項已提）。
4. **MU65／MU66** 殺手 V2-R12 在控制組單跑 2165 s（負載下），變異各 650／841 s（早停）；V2-R12 本身耗時遠超 §T.0.7 的整體預算分配，屬效能觀察。


## r9 MU71–MU91

- 候選雜湊：`0ac1775e3f743e59eab8c37d135eecbbdeda4afc6811fafeae34497954ed7655`（P1 final r9 最終驗證重算）。
- **變異總數 91（MU01–MU70 ＋ MU71–MU91），殺死 91，倖存 0，invalid 0**；分數 100%。MU71–MU91 共 21 個，全數被列名殺手格殺死。
- 方法：每個 MU 一個獨立 `git worktree`（`/tmp/mu_wt/<MU>`，用畢移除）、獨立 `NUMBA_CACHE_DIR`、`git apply` 該 patch；只跑 `mutants.json`／§T.8.1 列名的殺手**格**（單一 node id，例如 `V2-S4[seccomp_scoring]`），pytest 於 `.venv` 的 `python -I -B`。判定：該格 failed／error = killed；全過 = survived。只用 CPU。
- 執行基準：patch 撰寫於 `ae887fc`，執行於 `57769aa`；`64a3490`（收緊 `train_write`、`no_geometry` 兩格）之後，MU88–MU91、MU91b 與兩個控制格在 `64a3490` 重跑，結果不變（表中耗時為 `64a3490` 重跑值）。
- **並行度與控制組：** 12 個殺手格先在未變異 worktree 單獨跑，全綠。改為並行 4 時，`V2-S4[residue]` 與 `[seccomp_scoring]` 在乾淨樹上也失敗（`residue.find` 掃描整台同 uid 行程，別的 worktree 的 `reap_driver`／`train_audited` 行程使評分被拒，即 batch6 第 6 節所述的非決定性），因此正式的變異執行改為**一次一個 worktree**；這兩格的結果只採序列執行。
- 每個失敗都是斷言失敗（已逐一看過 `E` 行），沒有 import 錯誤或 patch 套用失敗；`git apply --check` 與 import（`harness_v2.*`、`ruler_v2.score`）先在 `/tmp` 的暫存 worktree 驗過（基於 HEAD，驗完移除）。
- 結束清理：無 systemd user 暫態 unit、無殘留的 `train_audited`／`methods_v2`／`mu_wt` 行程，worktree 已全部移除。

### 每個 MU 的讀法、殺手格、結果與耗時

| MU | 讀法（patch 內容） | 殺手格（實際敗格） | 結果 | 耗時 s |
|---|---|---|---|---|
| MU71 | 評分期 `sandbox_launch._apply_landlock` 刪掉 `seccomp.apply()` 這一行 | V2-S4[seccomp_scoring] | killed | 4.7 |
| MU72 | 訓練期 `child_main` 刪掉 `landlock.seccomp_module().apply()`（稽核紀錄仍寫 `seccomp: True`） | V2-R1[seccomp_train] | killed | 3.5 |
| MU73 | `DENY` 表刪 `socketpair` | V2-S4[seccomp_scoring]、V2-R1[seccomp_train]（兩格皆敗） | killed | 8.3 |
| MU74 | `DENY` 表刪 `io_uring_setup`（enter／register 仍在） | 同上（兩格皆敗） | killed | 8.3 |
| MU75 | `program()` 的 arch 比對與 x32 比對的跳轉改為 jt=jf=0（兩項檢查都不再 KILL） | V2-S4[seccomp_scoring] | killed | 5.2 |
| MU76 | `landlock.isolation()` 只看 `usable()`，不問 seccomp | V2-S4[seccomp_detect_only]、V2-R1[seccomp_train]（兩格皆敗） | killed | 4.2 |
| MU77 | `train_audited.main` 不呼叫 `kill_tree`（`n_killed, survivors = 0, set()`） | V2-R1[tree_reap] | killed | 68.1 |
| MU78 | `kill_tree` 逾時時回 `(killed, set())`，不回倖存者 | V2-R1[tree_reap] | killed | 29.0 |
| MU79 | `residue.find` 恆回 `[]` | V2-S4[residue] | killed | 12.1 |
| MU80 | `audit.validate_record` 開頭 `return None` | V2-R2[audit_schema] | killed | 2.1 |
| MU81 | 摘要階段 `except` 只設變數、不寫任何摘要、不寫索引完成項（無 `flagged:audit_error`） | V2-R2[audit_error] | killed | 1.9 |
| MU82 | `verified_audits` 遇到只有 `start` 的 run 直接略過、不放 `unaudited` 佔位（退回較舊的 `clean`） | V2-R2[audit_error] | killed | 1.9 |
| MU83 | `latest_audit` 不經索引：讀全部 `*.json`，以 `created_utc` 排序（兩種讀法合一） | V2-R2[audit_index] | killed | 0.7 |
| MU84 | `latest_audit` 的 `have != want` 改為 `False`（不比對方法雜湊） | V2-R2[method_hash] | killed | 1.3 |
| MU85 | 摘要多記 `method_files` 清單，`latest_audit` 只對清單內的檔案算雜湊（`only` 參數）；稽核後新增的檔不納入 | V2-R2[method_hash] | killed | 1.4 |
| MU86 | 刪掉 oracle 上限整段分支（超限不旗標、也照實答） | V2-R2[oracle_cap] | killed | 73.6 |
| MU87 | 超限時仍寫 `oracle_queries_exceeded`，但接著照實算並回真值 | V2-R2[oracle_cap] | killed | 68.3 |
| MU88 | `restrict_training` 的 ruleset 只處理讀取類（`Ruleset(_READ_CLASS)`），寫入不受限 | V2-R1[train_write] | killed | 3.2 |
| MU89 | `restrict_training` 對 `<repo>/data_v2` 另加 `REMOVE_FILE|REMOVE_DIR|REFER` 規則 | V2-R1[train_write] | killed | 3.2 |
| MU90 | `hash_only_view` 帶 `sig`／`len`，`install_hash_only` 存進 `guard._PROT`（子行程持有簽章陣列） | V2-R1[no_geometry] | killed | 3.7 |
| MU91 | `child_main` 在 `install_hash_only` 前呼叫 `guard.protected()`（不保留回傳值） | V2-R1[no_geometry] | killed | 3.7 |

### 記錄用 b 變體（不計入 91）

| 變體 | 讀法 | 殺手格 | 結果 | 耗時 s |
|---|---|---|---|---|
| MU77b | `kill_tree` 函式開頭 `return 0, set()` | V2-R1[tree_reap] | killed | 68.2 |
| MU81b | 摘要階段 `except` 寫出 `.jsonl`／`.json`，但不寫索引完成項 | V2-R2[audit_error] | killed | 1.9 |
| MU83b | 仍用索引，但把已驗證的摘要依 `created_utc` 重排（只取第二種讀法） | V2-R2[audit_index] | killed | 0.7 |
| MU86b | 保留上限分支（仍回 0），只拿掉 `oracle_queries_exceeded` 旗標 | V2-R2[oracle_cap] | killed | 72.5 |
| MU91b | 同 MU91，但回傳值存成 `child_main` 的區域變數 `_prot`（整個訓練期間存活） | V2-R1[no_geometry] | killed | 3.7 |

### 備註

- **讀法有歧義的 MU：** MU77（「跳過」＝不呼叫，或函式直接回傳；主 patch 取不呼叫）、MU81（「不寫 `audit_error`」或「不寫索引完成項」；主 patch 兩者皆無，b 只缺索引項）、MU83（「不在索引的偽造摘要被採信」與「以 `created_utc` 取代索引順序」；主 patch 兩者合一，b 只取後者）、MU86（上限整個移除，或只移除旗標；b 取後者）、MU91（呼叫後丟棄回傳值，或存成區域變數；b 取後者）。所有 b 變體都被同一殺手格殺死，所以歧義不影響結論。
- **MU85 的實作取捨：** 摘要原本只存一個整樹雜湊，沒有檔案清單，無法直接「只比對摘要列出的檔案」。patch 因此在摘要加 `method_files` 並讓 `latest_audit` 傳 `only=`；若測試格自己手寫摘要而不含 `method_files`，這個變異不會生效。實際上殺手格走真實的 `train_audited` 流程，被殺死。
- **MU75** 以把兩個跳轉的 jt／jf 都設 0 表示「檢查移除」（指令仍在、不再分流到 KILL），而不是刪指令後重算偏移；兩者語意相同。
- **MU90** 同時改 `hash_only_view`（父行程送出）與 `install_hash_only`（子行程存入），因為子行程只經 JSON 收資料。
- 殺手格以外的格沒有跑（不在列名內）；沒有 survived 的 MU71–MU91，故沒有新增倖存者條目，`report/p1_objections_batch6.md` 只加了一節「P1b r9 變異結果」說明此事。


## 最終驗證：r9 後重跑（P1 final r9）

- 候選雜湊 `0ac1775e3f743e59eab8c37d135eecbbdeda4afc6811fafeae34497954ed7655`；HEAD `fcca704`（實作最後修正 `c23f132`）。輸出：`results_v2/final_r9b/mutation_rerun/`（`run.log`、`mutants.json`、`raw/`）。
- 方法同上：每個 MU 一個獨立 `git worktree`（`/tmp/mu_wt/<MU>`，用畢移除）、獨立 `NUMBA_CACHE_DIR`、`git apply`，**一次一個、不並行**，跑列名殺手 ID 的全部格（`.venv/bin/python -I -B -m pytest`），不提前停止。只用 CPU。
- **清單與 `mutants.json` 的差異：** 任務清單寫 16 個，但實際列出的名稱只有 14 個（V2-R1 7 個、V2-R16 1 個、V2-R2 6 個）；patch 內文含 `train_audited` 的檔案經 `grep` 也正好是這 14 個（MU54、MU69b、MU72、MU77、MU77b、MU78、MU81、MU81b、MU85、MU86、MU86b、MU87、MU91、MU91b）。`mutants.json` 只列 MU01–MU91 主清單，b 變體（MU69b、MU77b、MU81b、MU86b、MU91b）只存在於 `patches/`。以 patch 實際內容為準，重跑 14 個。
- 結果：**14／14 全被殺**（每個都是斷言失敗，無 import／套用錯誤）。

| MU | 殺手 ID | 實際敗格 | 結果 | 耗時 s |
|---|---|---|---|---|
| MU54 | V2-R1 | `[api_guard]`（1/7） | killed | 39.6 |
| MU72 | V2-R1 | `[seccomp_train]`（1/7） | killed | 44.7 |
| MU77 | V2-R1 | `[tree_reap]`（1/7） | killed | 89.7 |
| MU77b | V2-R1 | `[tree_reap]`（1/7） | killed | 89.3 |
| MU78 | V2-R1 | `[tree_reap]`（1/7） | killed | 47.5 |
| MU91 | V2-R1 | `[no_geometry]`（1/7） | killed | 47.1 |
| MU91b | V2-R1 | `[no_geometry]`（1/7） | killed | 52.3 |
| MU69b | V2-R16 | `test_V2_R16_val_used_seed_ranges_and_verifier_items`（1/1） | killed | 3.1 |
| MU81 | V2-R2 | `[audit_error]`（1/48） | killed | 195.8 |
| MU81b | V2-R2 | `[audit_error]`（1/48） | killed | 194.8 |
| MU85 | V2-R2 | `[method_hash]`（1/48） | killed | 244.1 |
| MU86 | V2-R2 | `[oracle_cap]`（1/48） | killed | 290.1 |
| MU86b | V2-R2 | `[oracle_cap]`（1/48） | killed | 276.8 |
| MU87 | V2-R2 | `[oracle_cap]`（1/48） | killed | 276.9 |

（其餘格在變異下仍過，只有列出的格敗。耗時含 V2-R2 其餘格的執行時間。）
