# 測試組正式評測：事前登錄（先 commit、再跑）

- 日期：2026-10-30。
- 授權：作者 2026-10-30 核准「在測試組上正式評一次學生」，檢查點由作者事先指定為 V-w8 單獨模式（alone）seed 0。這是專案的最終量測，只評一次。
- 檢查點：`studies/rg2_eval/run/v_w8/policy_alone.npz`，sha256 `e9d3288994777954d97472bc1fa4432ef53ca0ef9db68bc44b2260a768f42648`（`reports/student/rg2_addendum_w8.md` 的 w8_alone）。評測用的方法目錄 `methods_v2/Gw8_alone/`：程式碼取自 `methods/G_alone`（policy.py、obs_lib.py，不含 shield_config.json，所以是學生單獨），`artifacts/policy.npz` 是同一檔的複本（sha256 相同）。`method_files_sha256 = 7c768298461e0678bf4309cd896f693b33085b9b73ecaae5584504e2b841b35c`。
- 模式：alone（學生單獨，不帶 shield）。
- 尺：v2（v2.1 凍結尺），`RULER OK 8e99db80fce92f7a0d92d81c6217a643e33469c7f1db383d4285687b285c7440`（`scripts/check_ruler_v2.sh`，評測前實際跑過）。
- 評測方式：`python -m harness_v2.leaderboard --mode generalist --methods Gw8_alone --K 10 --workers 4`（官方模式：凍結尺且 `SNAPSHOT_IGNORE` 為空；寫入 `results_v2/eval_log.jsonl` 與 `report/eval_anchor_v2.txt`）。測試組四條：suzuka、monza、spa、budapest。
- 評測次數（V2-R10，`THR-EVAL-CAP = 3`）：`results_v2/eval_log.jsonl` 尚不存在，方法名稱 `Gw8_alone` 累計 0 次，本次為第 1 次，不超限；不使用 waiver。
- 比較基準：各測試賽道的專精 B4（取自 `reports/student/rg_v2.md` §6）：suzuka 129.123 s、monza 115.622 s、spa 149.836 s、budapest 113.587 s。B 只作參考，不排名，不用於任何選擇。
- 指標定義：
  - 有效：harness 標準 lap2（無擾動）有效（不是 off_track、vx_below_5 等無效原因）。無效則記失敗原因，gap 記「-」。
  - gap% = (lap2 ÷ B4 − 1) × 100，只對有效賽道計算。平均 gap% 只對有效賽道平均，同時報告有效條數（n/4）。
  - 目標 (a)「學生單獨 ≤5%」：4 條都有效且每條 gap ≤5% 才算達成。
  - K=10 擾動有效數與耐打（/280）一併照 harness 輸出記錄，作資訊，不另設判準。
- 聲明：只評一次，結果不用於任何選擇或調參。不重跑、不因結果換檢查點或改方法。測試組的 log 與成績不上傳任何雲端，不放進 `.scratch/dashboard/`。
