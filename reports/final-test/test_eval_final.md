# 測試組正式評測結果：V-w8 單獨模式 seed 0（只評一次）

事前登錄見 `reports/final-test/test_eval_final_prereg.md`（先 commit `e8b59244`、再跑）。本評測只做這一次，結果不用於任何選擇或調參。

## 設定（事實）

- 檢查點：`studies/rg2_eval/run/v_w8/policy_alone.npz`，sha256 `e9d3288994777954d97472bc1fa4432ef53ca0ef9db68bc44b2260a768f42648`；方法名稱 `Gw8_alone`，`method_files_sha256 = 7c768298461e0678bf4309cd896f693b33085b9b73ecaae5584504e2b841b35c`。
- 指令：`python -m harness_v2.leaderboard --mode generalist --methods Gw8_alone --K 10 --workers 4`（`systemd-run` 記憶體上限 12G，CPU，無 GPU）。
- 官方模式：榜單 `official = true`、`invalid = false`、凍結尺 `8e99db80fce9…`（RULER OK `8e99db80fce92f7a0d92d81c6217a643e33469c7f1db383d4285687b285c7440`）、`isolation = landlock`、`SNAPSHOT_IGNORE` 為空、`ignored_foreign = 0`。
- V2-R10 計數：`results_v2/eval_log.jsonl` 第 1 行（`kind: official`，`Gw8_alone`，tracks budapest、monza、spa、suzuka），`evals = 1（版本數 1）`，未超 `THR-EVAL-CAP = 3`，未用 waiver。`EVAL_HEAD 1 2005935b1f1c97580101ab7c1251b439b02563f6922dc042861479eb330b07b9`（已寫入 `report/eval_anchor_v2.txt`）。
- 狀態：`unaudited [cross_run_state]`。未經 `train_audited` 稽核，所以不進排名；`cross_run_state` 旗標與先前所有本機評分一樣存在（參考控制器也帶此旗標）。排名資格不影響下面的成績。

## 每條測試賽道（標準 lap2，無擾動）

B 為專精 B4（`reports/student/rg_v2.md` §6）。gap% = (lap2 ÷ B − 1) × 100，只對有效者計算。

| 賽道 | 有效 | 失敗原因（t／s） | lap2 | B4 | gap% | K=10 有效 | 耐打 /280 |
|---|---|---|---|---|---|---|---|
| suzuka（public） | 無效 | vx_below_5（t=67.4 s，s=2512 m） | - | 129.123 | - | 4/10 | 51 |
| monza（public） | 無效 | vx_below_5（t=20.3 s，s=937 m） | - | 115.622 | - | 0/10 | 0 |
| spa（fresh） | 無效 | off_track（t=318.8 s，s=6764 m；第 1 圈已完成，第 2 圈出界） | - | 149.836 | - | 0/10 | 0 |
| budapest（fresh） | 無效 | off_track（t=67.3 s，s=2421 m） | - | 113.587 | - | 0/10 | 0 |

- 有效：0/4。平均 gap%：無（沒有有效賽道可算）。
- 耐打池化（4 條合計 1120 runs）：R_valid = 0.046（51 個有效，全部在 suzuka），Wilson 下界 R_lo = 0.035。參考控制器同批為 0.980／0.970。
- suzuka 的 K=10 有效 4/10，K=10 平均圈速 139.15 s（資訊；標準 lap2 無效，所以不計入主要指標）。

## 對照目標 (a)「學生單獨距 B ≤5%」

**未達成。** 四條測試賽道的標準評分全部無效，沒有任何一條可算 gap。

## 觀察（推論，不用於任何選擇）

- 這與 R-G 舊學生單獨在同四條測試賽道的結果（`rg_v2.md` §5：off_track、off_track、vx_below_5、off_track，皆無效）同一類，與 V-w8 在驗證組 unseen 賽道單獨有效低（unseen9 單獨 0/9、val4 單獨 2/4）一致。
- 失敗原因分兩種：off_track 2 條、vx_below_5 2 條。學生單獨沒有 shield 備援，慢到停下來或出界就判無效。
- 不重跑、不換檢查點、不調參。

## 檔案

`results_v2/eval_log.jsonl`、`report/eval_anchor_v2.txt`、`results_v2/leaderboard_generalist.{json,md}`、`results_v2/runs/Gw8_alone/`、`results_v2/runs/reference/`（T_ref）、`results_v2/logs/`、`reports/final-test/report_test_eval_final.md`（harness 這次寫出的 `report.md`；既有 `results_v2/report.md` 被 harness 覆寫後已用 git 還原，未更動）。這些只在本地 commit，不上傳。
