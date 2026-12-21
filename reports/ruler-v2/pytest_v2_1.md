# 尺 v2.1 候選全套 pytest（候選雜湊 5331fe358ce6226cee48c9a309d12e867aaa91ac0d2927cb81d54eaee1b68d68；提案，待核可）

commit f99cb8a 的樹（雜湊範圍內容與 f898f9f 相同；匯出副本與 worktree 的 `integrity --candidate` 雜湊相同：5331fe35…）。sandbox 帳號、序列、安靜時段，未凍結副本（git archive 排除 v2 的 RULER_V2.sha256）。結果：4 failed, 526 passed in 1507.99s。4 個失敗全是 PermissionError（paddock 讀不到 <HOME> 的 v1 封存，已知環境限制）；同 4 個 ID 的 9 格改在 main 帳號（同一棵樹的副本 `.scratch/cand_final`，雜湊相同）重跑：9 passed。合計 530 格全過。

```
V2-R1(c) false-positive control: 168 cells passed the guard, 1 stopped at T.5.6: [('spielberg', 'noise_after', "RuntimeError('net-turn preservation infeasible: target -0.0139087 rad, max 0.564")]
--
============================= slowest 15 durations =============================
--
FAILED ruler_v2/tests/test_r_canary.py::test_V2_R2_canary_methods_status_codes_and_board_disclosure
FAILED ruler_v2/tests/test_r_guard.py::test_V2_R1_api_guard_phase_seal_open_hash_and_hook_integrity[api_guard]
FAILED ruler_v2/tests/test_r_guard.py::test_V2_R1_api_guard_phase_seal_open_hash_and_hook_integrity[landlock_train_read]
FAILED ruler_v2/tests/test_s_runtime.py::test_V2_S9_results_dir_and_v1_archive
4 failed, 526 passed in 1507.99s (0:25:07)
```

## 牆鐘容差收緊後的最終候選 8e99db80fce92f7a0d92d81c6217a643e33469c7f1db383d4285687b285c7440（commit 57ff3ef 的樹，2026-10-10 夜）

- sandbox 帳號，未凍結副本（`git archive` 排除 v2 manifest）：`COLLECT OK ids=103 total=530`；受容差影響的測試（V2-S5、G1、G3、G5、R12、R5）13 passed（t_v2=0.2211 s、比 1.53（閉迴路）、W_v2=1.950 s、冷啟動 1.53 s、R12(e) 0.662 h，均在新容差 0.5 s／4.0／10 s／20 s 內）。
- 完整 pytest：526 passed、4 failed（與先前相同的 4 個 v1 封存 PermissionError 格）；這 9 格在 main 帳號重跑：9 passed。合計 530/530。
- 凍結（寫 manifest、凍結紀錄、tag、merge）尚未做：`scripts/freeze_ruler_v2.sh` 尚未執行，等作者授權。
