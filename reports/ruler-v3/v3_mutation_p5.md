# P5 突變測試（V3-S1：刪除保護的變異必須被殺）

`scripts/v3/run_mutants.py H01 … H17`（同 P2 的做法：私有複本、一次改一處；改 `harness_v3/` 的變異會連 `harness_v3` 一起複製）。基準通過。**17 個變異全部被殺，無存活。**

| id | 檔案 | 刪除／破壞的保護 |
|---|---|---|
| H01 | harness_v3/guard.py | L1 `PROTECTED_FILES` 拿掉 `elevation.npz` |
| H02 | harness_v3/guard.py | L1 `PROTECTED_FILES` 拿掉 `PROVENANCE.json` |
| H03 | harness_v3/audit.py | L2 受保護清單拿掉 `elevation.npz` |
| H04 | harness_v3/audit.py | L2 受保護清單拿掉 `PROVENANCE.json` |
| H05 | harness_v3/audit.py | L3 不產生高程簽章視窗 |
| H06 | harness_v3/audit.py | L3 mu 比對容差改成 1e-12（小數文字視窗比對不到） |
| H07 | harness_v3/audit.py | L3 小數文字的高程視窗比對關閉 |
| H08 | harness_v3/audit.py | L3 二進位浮點的高程視窗比對關閉 |
| H09 | harness_v3/train_audited.py | 訓練階段 Landlock 禁讀清單拿掉 `.scratch` |
| H10 | ruler_v3/sandbox_launch.py | 評分階段禁讀清單拿掉 `.scratch` |
| H11 | ruler_v3/sandbox_launch.py | 評分階段把「正在評分的那條測試賽道」也禁讀（過度保護） |
| H12 | harness_v3/guard.py | L1 內容雜湊比對關閉 |
| H13 | ruler_v3/sim.py | `elev_variant=common` 分支關閉 |
| H14 | ruler_v3/sim.py | `common` 改用自己的 mu（不是 mu_common） |
| H15 | ruler_v3/sim.py | `road.elevation_used` 恆為真 |
| H16 | harness_v3/leaderboard.py | 等級欄恆為 "A" |
| H17 | harness_v3/leaderboard.py | `source_tier` 不在允許的欄位清單 |
