# P3 突變測試（寬度規則）

`scripts/v3/run_mutants.py W01 … W07`；7 個變異全部被殺（W02 第一輪存活：測試只覆蓋了 `wL3`，補上 `wR3` 獨立覆蓋後被殺）。

| id | 改動 |
|---|---|
| W01 | `width_source=override` 的左寬用 `wR3` |
| W02 | 右寬不採用 `wR3` |
| W03 | `width_source` 判斷反向 |
| W04 | 邊界規則 `margin = w − width/2 − |n|` 少減車半寬 |
| W05 | 左右寬度選擇對調 |
| W06 | OFF_TRACK 條件放寬（`margin < −0.01`） |
| W07 | `override` 沒有高程檔時不報錯 |
