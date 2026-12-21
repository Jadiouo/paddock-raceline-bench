# TOL-S-ABS 紅燈：選項 A 的嚴格事前登錄（在任何新量測之前寫定；commit 後不改）

背景：`reports/ruler-v3/v3_p8_report.md` 4.3 節，P8-7 的 `TOL-S-ABS` 在主機 load 約 10–12 時量得 M = 0.337 s，規則值 ceil0.1(1.5M) = 0.6 > 現值 0.5，記為紅燈。`TOL-S-ABS` 現值 0.5（`ruler_v3/tests/tolerances.py`）**不動**；`tolerances.py` 不動。

## 協定（選項 A）
1. **等待條件：** 主機 1 分鐘 load average（`uptime` 或 `/proc/loadavg` 第一欄）< 2。每次檢查間隔 5 分鐘。**最後期限 2026-10-31 12:00（本機時間）**；到期仍未達條件 → **不量測**，維持紅燈，交作者依 §T.0.6 決定。
2. **量測：** 條件成立當下，用**原量測腳本、同一設定**執行**一次**：`scripts/v3/gcal_walltime.py OUT.json 5`（5 次重複；`bench_s5.py` inproc／closed／cold；`NUMBA_NUM_THREADS=1`；假 snapshot home；與 P8-7 相同），不更動腳本與參數（記憶體上限 wrapper 與 TMPDIR 位置不影響量測）。取 `M.abs`（5 次中 `max(t_d0, t_default)` 的最大值）為 M。
3. **這一次量測的結果為準，不重量。** 不因結果不理想而重跑，也不因量測期間 load 上升而重跑；每次重複的 load 照實記錄於輸出。
4. **判準：** `M ≤ 0.3333`（即 1.5·M ≤ 0.5，亦即規則值 ceil0.1(1.5M) ≤ 現值 0.5）→ `TOL-S-ABS` 判過（紅燈解除，值不動）；否則**維持紅燈**，交作者依 §T.0.6 決定。**不論結果，容差值都不動、不放寬。**
5. 只量 `TOL-S-ABS` 的判定；同次輸出的其他三個量（比值、CL、COLD）照實附記，但不改變 P8-7 對它們已作的判定。
