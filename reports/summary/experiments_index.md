# 實驗索引：學生模型的每一次訓練與評測

本檔由 `scripts/make_experiments_index.py` 產生，不要手改。重跑：`python3 -B scripts/make_experiments_index.py`（從 repo 根目錄）。只彙整既有檔案，沒有重跑任何實驗。表中每一格由腳本從 json 或 git 讀出，讀不到的寫「無紀錄」。

共 29 列：訓練 17、診斷 11、正式評分 1。權重檔在 git 裡的共 33 個（檔案層級，npz 與 pt 合計）。

## 表 A：設定（來自 config.json 的 args、ppo、share_info、provenance）

| 識別名 | 類型 | seed | 網路（hidden×層數） | 輔助賽道數（n_aux） | 教過賽道的份額 | BC／DAgger | 其他 args | config 記的 commit |
|---|---|---|---|---|---|---|---|---|
| v_uni | 訓練 | 0 | 256×2 | 234 | mode=uniform（無 teacher_share 鍵） | BC 3000 ep；DAgger 8 輪×2000 ep | weighting=uniform；init=None；mirror_tracks=True；select=alone | 5fadd54c |
| v_uni_s1 | 訓練 | 1 | 256×2 | 234 | mode=uniform（無 teacher_share 鍵） | BC 3000 ep；DAgger 8 輪×2000 ep | weighting=uniform；init=None；mirror_tracks=True；select=alone | 5fadd54c |
| v_hp | 訓練 | 0 | 256×2 | 234 | hp：f_train=0.0330579, λ=0.8907 | BC 3000 ep；DAgger 8 輪×2000 ep | weighting=hp；init=None；mirror_tracks=True；select=alone | 5fadd54c |
| v_ctrl8 | 訓練 | 0 | 256×2 | 0 | 無 share_info 鍵 | BC 188 ep；DAgger 8 輪×125 ep | weighting=none；init=None；mirror_tracks=True；select=alone | 5fadd54c |
| v_ctrl8_s1 | 訓練 | 1 | 256×2 | 0 | 無 share_info 鍵 | BC 188 ep；DAgger 8 輪×125 ep | weighting=none；init=None；mirror_tracks=True；select=alone | 5fadd54c |
| v_ctrl8_s2 | 訓練 | 2 | 256×2 | 0 | 無 share_info 鍵 | BC 188 ep；DAgger 8 輪×125 ep | weighting=none；init=None；mirror_tracks=True；select=alone | 5fadd54c |
| v_w8 | 訓練 | 0 | 256×2 | 234 | teacher_share=0.5 | BC 3000 ep；DAgger 8 輪×2000 ep | weighting=uniform；init=None；mirror_tracks=True；select=alone | 5fadd54c |
| v_w8_s1 | 訓練 | 1 | 256×2 | 234 | teacher_share=0.5 | BC 3000 ep；DAgger 8 輪×2000 ep | weighting=uniform；init=None；mirror_tracks=True；select=alone | 5fadd54c |
| v_w8_s2 | 訓練 | 2 | 256×2 | 234 | teacher_share=0.5 | BC 3000 ep；DAgger 8 輪×2000 ep | weighting=uniform；init=None；mirror_tracks=True；select=alone | 5fadd54c |
| v_254 | 訓練 | 0 | 256×2 | 254 | teacher_share=0.5 | BC 3000 ep；DAgger 8 輪×2000 ep | weighting=uniform；init=None；mirror_tracks=True；select=alone | 5fadd54c |
| v_254hp | 訓練 | 0 | 256×2 | 254 | hp：f_train=0.0305344, λ=0.7882 | BC 3000 ep；DAgger 8 輪×2000 ep | weighting=hp；init=None；mirror_tracks=True；select=alone | 5fadd54c |
| v_ft8 | 訓練 | 0 | 256×2 | 0 | 無 share_info 鍵 | BC 188 ep；DAgger 8 輪×125 ep | weighting=none；init=best_shield.pt；mirror_tracks=True；select=alone | 5fadd54c |
| v_ga | 訓練 | 0 | 256×2 | 60 | teacher_share=0.5 | BC 3000 ep；DAgger 8 輪×2000 ep | weighting=uniform；init=None；mirror_tracks=True；select=alone | 5fadd54c |
| v_oa | 訓練 | 0 | 256×2 | 60 | teacher_share=0.5 | BC 3000 ep；DAgger 8 輪×2000 ep | weighting=uniform；init=None；mirror_tracks=True；select=alone | 5fadd54c |
| v_r10b | 訓練 | 0 | 256×2 | 234 | teacher_share=0.5 | BC 9000 ep；DAgger 8 輪×6000 ep | weighting=uniform；init=None；mirror_tracks=True；select=alone | 5fadd54c |
| v_r10c | 訓練 | 無紀錄 | 無紀錄 | 無紀錄 | 無紀錄 | 無紀錄 | 無紀錄（config 不在磁碟與 git） | 無紀錄 |
| methods/G/artifacts（rg_old） | 訓練 | 0 | 256×2 | 無紀錄 | 無 share_info 鍵 | BC 100 ep；DAgger 8 輪×50 ep | init=None；mirror_tracks=True；select=shield | 5fadd54c |
| d2_60_s0 | 診斷 | 無紀錄（名稱含 s0；檔內無 seed 鍵） | 無紀錄 | 無紀錄（summary.teacher_tracks 非鏡射 68 項） | 無紀錄 | 無紀錄 | 無紀錄 | 無紀錄 |
| d2_60_s1 | 診斷 | 無紀錄（名稱含 s1；檔內無 seed 鍵） | 無紀錄 | 無紀錄（summary.teacher_tracks 非鏡射 68 項） | 無紀錄 | 無紀錄 | 無紀錄 | 無紀錄 |
| d2_120_s0 | 診斷 | 無紀錄（名稱含 s0；檔內無 seed 鍵） | 無紀錄 | 無紀錄（summary.teacher_tracks 非鏡射 128 項） | 無紀錄 | 無紀錄 | 無紀錄 | 無紀錄 |
| d2_120_s1 | 診斷 | 無紀錄（名稱含 s1；檔內無 seed 鍵） | 無紀錄 | 無紀錄（summary.teacher_tracks 非鏡射 128 項） | 無紀錄 | 無紀錄 | 無紀錄 | 無紀錄 |
| e1_s0 | 診斷 | 無紀錄（名稱含 s0） | 無紀錄 | 無紀錄 | 無紀錄 | 無紀錄 | 無紀錄 | 無紀錄 |
| e1_s1 | 診斷 | 無紀錄（名稱含 s1） | 無紀錄 | 無紀錄 | 無紀錄 | 無紀錄 | 無紀錄 | 無紀錄 |
| e2_s0 | 診斷 | 無紀錄（名稱含 s0） | 無紀錄 | 無紀錄 | 無紀錄 | 無紀錄 | 無紀錄 | 無紀錄 |
| e2_s1 | 診斷 | 無紀錄（名稱含 s1） | 無紀錄 | 無紀錄 | 無紀錄 | 無紀錄 | 無紀錄 | 無紀錄 |
| d1_analysis | 診斷 | 不適用 | 不適用 | 不適用 | 不適用 | 不適用 | 不適用（分析檔） | 無紀錄 |
| d1_reanalysis | 診斷 | 不適用 | 不適用 | 不適用 | 不適用 | 不適用 | 不適用（分析檔） | 無紀錄 |
| e0_analysis | 診斷 | 不適用 | 不適用 | 不適用 | 不適用 | 不適用 | 不適用（分析檔） | 無紀錄 |
| Gw8_alone（正式評分） | 正式評分 | 同 v_w8 policy_alone 的內容（sha8 相同），seed=0 | 無紀錄 | 無紀錄 | 無紀錄 | 無紀錄 | MANIFEST.json 的 mode=generalist；kind=official；seq=1 | 無紀錄 |

## 表 B：結果（summary.json、eval 檔、分析檔裡實際有的量）

有效賽道數寫成「單獨·加 shield」，各組：t8＝老師教過的 8 條，u9＝其餘 9 條訓練賽道，val4＝驗證 4 條（同時用來選檢查點，偏樂觀）。alone 檢查點與 shield 檢查點分開列。

| 識別名 | 訓練摘要（summary） | alone 檢查點 t8 | u9 | val4 | shield 檢查點 t8 | u9 | val4 | 結果來源檔 |
|---|---|---|---|---|---|---|---|---|
| v_uni | best_alone=112.2；best_shield=407.2；wall=1.23 h；val_runs=108/val_evals=9 | 2/8·6/8 | 0/9·7/9 | 1/4·4/4 | 2/8·6/8 | 0/9·8/9 | 1/4·4/4 | eval.json、eval_v1.json、eval_w8.json |
| v_uni_s1 | best_alone=216.2；best_shield=417.4；wall=1.05 h；val_runs=108/val_evals=9 | 1/8·5/8 | 0/9·7/9 | 2/4·4/4 | 1/8·5/8 | 0/9·5/9 | 2/4·4/4 | eval.json、eval_w8.json |
| v_hp | best_alone=215.2；best_shield=407.2；wall=1.24 h；val_runs=108/val_evals=9 | 3/8·5/8 | 0/9·4/9 | 2/4·3/4 | 1/8·7/8 | 0/9·6/9 | 1/4·4/4 | eval.json、eval_v1.json、eval_w8.json |
| v_ctrl8 | best_alone=112.2；best_shield=407.9；wall=1.38 h；val_runs=108/val_evals=9 | 5/8·8/8 | 0/9·9/9 | 1/4·4/4 | 5/8·8/8 | 0/9·9/9 | 1/4·4/4 | eval.json、eval_w8.json |
| v_ctrl8_s1 | best_alone=112.1；best_shield=408.0；wall=1.52 h；val_runs=108/val_evals=9 | 6/8·8/8 | 0/9·8/9 | 1/4·4/4 | 6/8·8/8 | 0/9·7/9 | 1/4·4/4 | eval_r10a.json |
| v_ctrl8_s2 | best_alone=112.9；best_shield=407.8；wall=1.32 h；val_runs=108/val_evals=9 | 6/8·8/8 | 0/9·7/9 | 1/4·4/4 | 6/8·8/8 | 0/9·7/9 | 1/4·4/4 | eval_r10a.json |
| v_w8 | best_alone=215.9；best_shield=417.4；wall=1.17 h；val_runs=108/val_evals=9 | 6/8·8/8 | 0/9·7/9 | 2/4·4/4 | 4/8·7/8 | 0/9·8/9 | 2/4·4/4 | eval_w8.json |
| v_w8_s1 | best_alone=216.6；best_shield=417.5；wall=1.23 h；val_runs=108/val_evals=9 | 6/8·7/8 | 0/9·6/9 | 2/4·4/4 | 6/8·7/8 | 0/9·6/9 | 2/4·4/4 | eval_r10a.json |
| v_w8_s2 | best_alone=216.7；best_shield=417.0；wall=1.30 h；val_runs=108/val_evals=9 | 6/8·7/8 | 0/9·8/9 | 2/4·4/4 | 6/8·7/8 | 0/9·8/9 | 2/4·4/4 | eval_r10a.json |
| v_254 | best_alone=215.9；best_shield=417.1；wall=1.64 h；val_runs=108/val_evals=9 | 6/8·7/8 | 0/9·3/9 | 2/4·4/4 | 6/8·7/8 | 0/9·3/9 | 2/4·4/4 | eval_254.json |
| v_254hp | best_alone=216.1；best_shield=417.1；wall=1.32 h；val_runs=108/val_evals=9 | 2/8·7/8 | 0/9·6/9 | 2/4·4/4 | 3/8·6/8 | 0/9·6/9 | 2/4·4/4 | eval_254.json |
| v_ft8 | best_alone=112.2；best_shield=408.1；wall=1.47 h；val_runs=108/val_evals=9 | 8/8·8/8 | 0/9·8/9 | 1/4·4/4 | 8/8·8/8 | 0/9·8/9 | 1/4·4/4 | eval_ftgo.json |
| v_ga | best_alone=216.6；best_shield=417.1；wall=1.20 h；val_runs=108/val_evals=9 | 5/8·8/8 | 1/9·6/9 | 2/4·3/4 | 5/8·8/8 | 0/9·5/9 | 2/4·4/4 | eval_ftgo.json |
| v_oa | best_alone=217.1；best_shield=417.1；wall=1.13 h；val_runs=108/val_evals=9 | 5/8·8/8 | 0/9·7/9 | 2/4·4/4 | 5/8·8/8 | 0/9·7/9 | 2/4·4/4 | eval_ftgo.json |
| v_r10b | best_alone=218.6；best_shield=417.4；wall=4.07 h；val_runs=108/val_evals=9 | 5/8·8/8 | 0/9·4/9 | 2/4·4/4 | 5/8·5/8 | 1/9·4/9 | 2/4·4/4 | eval_r10b.json |
| v_r10c | 無紀錄 | 5/8·6/8 | 0/9·3/9 | 3/4·3/4 | 5/8·5/8 | 0/9·7/9 | 2/4·4/4 | eval_r10c.json |
| methods/G/artifacts（rg_old） | best_sel_score=407.7；wall=0.69 h | 6/8·8/8 | 0/9·9/9 | 1/4·4/4 | 同左（只有一個檢查點） | 同左（只有一個檢查點） | 同左（只有一個檢查點） | eval.json、eval_v1.json、eval_w8.json |
| d2_60_s0 | best_alone=216.4；best_shield=416.9；wall=1.86 h；val_runs=108/val_evals=9 | 5/8·7/8 | 0/9·6/9 | 2/4·4/4 | 5/8·7/8 | 0/9·6/9 | 2/4·4/4 | eval_d2_60_s0.json |
| d2_60_s1 | best_alone=215.8；best_shield=417.0；wall=1.50 h；val_runs=108/val_evals=9 | 7/8·7/8 | 0/9·7/9 | 2/4·4/4 | 7/8·7/8 | 0/9·7/9 | 2/4·4/4 | eval_d2_60_s1.json |
| d2_120_s0 | best_alone=216.7；best_shield=417.4；wall=1.71 h；val_runs=108/val_evals=9 | 6/8·8/8 | 0/9·6/9 | 2/4·4/4 | 6/8·8/8 | 0/9·6/9 | 2/4·4/4 | eval_d2_120_s0.json |
| d2_120_s1 | best_alone=321.6；best_shield=427.3；wall=1.84 h；val_runs=108/val_evals=9 | 7/8·8/8 | 1/9·8/9 | 3/4·4/4 | 7/8·8/8 | 1/9·8/9 | 3/4·4/4 | eval_d2_120_s1.json |
| e1_s0 | 無紀錄（無 summary 檔）；gaps={"ims": 16.6, "norisring": 12.1} | 6/8·8/8 | 0/9·7/9 | 2/4·4/4 | 無紀錄（表內只有一組） | 無紀錄（表內只有一組） | 無紀錄（表內只有一組） | e1_table.json（表） |
| e1_s1 | 無紀錄（無 summary 檔）；gaps={"ims": 13.4, "silverstone": 12.7} | 5/8·8/8 | 0/9·8/9 | 2/4·4/4 | 無紀錄（表內只有一組） | 無紀錄（表內只有一組） | 無紀錄（表內只有一組） | e1_table.json（表） |
| e2_s0 | 無紀錄（無 summary 檔）；gaps={"ims": 8.9, "norisring": 4.6} | 5/8·8/8 | 0/9·6/9 | 2/4·4/4 | 無紀錄（表內只有一組） | 無紀錄（表內只有一組） | 無紀錄（表內只有一組） | e2_table.json（表） |
| e2_s1 | 無紀錄（無 summary 檔）；gaps={"ims": 9.1, "norisring": 8.1} | 7/8·8/8 | 1/9·6/9 | 2/4·3/4 | 無紀錄（表內只有一組） | 無紀錄（表內只有一組） | 無紀錄（表內只有一組） | e2_table.json（表） |
| d1_analysis | run_summary 48 筆；alone_fail 10；shield_events 492；env_segments 10200 | 不適用 | 不適用 | 不適用 | 不適用 | 不適用 | 不適用 | 無紀錄 |
| d1_reanalysis | n_events=10；n_positions=7 | 不適用 | 不適用 | 不適用 | 不適用 | 不適用 | 不適用 | 無紀錄 |
| e0_analysis | n_positions=7；n_meet_any=0；verdict_primary=飽和不是主因 | 不適用 | 不適用 | 不適用 | 不適用 | 不適用 | 不適用 | 無紀錄 |
| Gw8_alone（正式評分） | n_valid=0/4；R_valid=0.046；R_lo=0.035；逐賽道 valid：budapest=False, monza=False, spa=False, suzuka=False；eval_log 時間(UTC 日期)=2026-10-30；flags=['cross_run_state']；official=True | 不適用 | 不適用 | 不適用 | 不適用 | 不適用 | 不適用 | leaderboard_generalist.json、eval_log.jsonl |

## 表 C：出處（git、權重、報告）

| 識別名 | 檔案最早進 git 的 commit 與日期（檔案） | 權重檔（檔名 sha256 前 8 碼） | 提到它的報告 |
|---|---|---|---|
| v_uni | 89d5cc92 2026-10-19（config.json） | policy_alone.npz 37255659；policy_shield.npz 3403f064 | proposals/rg2_next_experiments.md、reviews/rg2_v2_closed_door_r1.md、reviews/rg2_v2_closed_door_r2.md、rg2_addendum_254.md、rg2_addendum_ft_go.md、rg2_addendum_w8.md、rg2_progress.md、rg2_teacher_RESUME.md、rg2_train_results.md、rg2_v2.md |
| v_uni_s1 | 89d5cc92 2026-10-19（config.json） | policy_alone.npz ddfa629e；policy_shield.npz c411c2f4 | compute_r10a.md、devlog/2026-10-19.md、devlog/2026-10-20.md、proposals/r12_official_rerun_plan.md、reviews/rg2_v2_closed_door_r1.md、reviews/rg2_v2_closed_door_r2.md、rg2_addendum_254.md、rg2_addendum_ft_go.md、rg2_addendum_w8.md、rg2_progress.md、rg2_train_results.md、rg2_v2.md |
| v_hp | 89d5cc92 2026-10-19（config.json） | policy_alone.npz fbea2279；policy_shield.npz da4589d2 | devlog/2026-10-19.md、reviews/rg2_v2_closed_door_r1.md、reviews/rg2_v2_closed_door_r2.md、rg2_addendum_254.md、rg2_progress.md、rg2_train_results.md、rg2_v2.md |
| v_ctrl8 | 89d5cc92 2026-10-19（config.json） | policy_alone.npz 64fa19ee；policy_shield.npz 486ddd73 | compute_progress.md、compute_r10a.md、compute_r10b.md、devlog/2026-10-19.md、devlog/2026-10-20.md、proposals/rg2_next_experiments.md、reviews/rg2_v2_closed_door_r1.md、reviews/rg2_v2_closed_door_r2.md、rg2_addendum_254.md、rg2_addendum_ft_go.md、rg2_addendum_w8.md、rg2_progress.md、rg2_train_results.md、rg2_v2.md、rulers_summary.md |
| v_ctrl8_s1 | 56d06944 2026-10-20（config.json） | policy_alone.npz 097c8ce6；policy_shield.npz b68e1766 | compute_r10a.md |
| v_ctrl8_s2 | 56d06944 2026-10-20（config.json） | policy_alone.npz e7fcd27d；policy_shield.npz 10176b64 | compute_r10a.md |
| v_w8 | e68402c1 2026-10-19（config.json） | policy_alone.npz e9d32889；policy_shield.npz 6b4abde9 | closure_report.md、compute_d1_shield.md、compute_d2_tracks.md、compute_e0_saturation.md、compute_e1_overfit.md、compute_e2_slowweight.md、compute_e_cheap_criteria.md、compute_progress.md、compute_r10a.md、compute_r10b.md、compute_r10c.md、devlog/2026-10-19.md、devlog/2026-10-20.md、devlog/2026-10-24.md、devlog/2026-10-25.md、devlog/2026-10-30.md、proposals/r11_design_draft.md、proposals/r12_official_rerun_plan.md、proposals/rg2_next_experiments.md、rg2_addendum_254.md、rg2_addendum_ft_go.md、rg2_addendum_w8.md、rg2_progress.md、rg2_v2.md、rulers_summary.md、test_eval_final.md、test_eval_final_prereg.md |
| v_w8_s1 | 56d06944 2026-10-20（config.json） | policy_alone.npz bc148bba；policy_shield.npz ffda6cce | compute_e_cheap_criteria.md、compute_progress.md、compute_r10a.md |
| v_w8_s2 | 56d06944 2026-10-20（config.json） | policy_alone.npz c844959d；policy_shield.npz fcb1e87a | compute_r10a.md |
| v_254 | f7cab461 2026-10-20（config.json） | policy.npz 65da8c5a；policy_alone.npz a7055eb9；policy_shield.npz 896d23ac | rg2_addendum_254.md |
| v_254hp | f7cab461 2026-10-20（config.json） | policy.npz 2bbebeb4；policy_alone.npz 7eeb8937；policy_shield.npz 851cb08a | rg2_addendum_254.md |
| v_ft8 | c6f7ccec 2026-10-20（config.json） | policy_alone.npz 713a9bd3；policy_shield.npz d0f560d7 | closure_report.md、devlog/2026-10-19.md、devlog/2026-10-20.md、proposals/rg2_next_experiments.md、rg2_addendum_254.md、rg2_addendum_ft_go.md、rg2_progress.md、rg2_v2.md |
| v_ga | c6f7ccec 2026-10-20（config.json） | policy_alone.npz 0ddaf7c8；policy_shield.npz 77c4696a | rg2_addendum_ft_go.md、rg2_progress.md |
| v_oa | c6f7ccec 2026-10-20（config.json） | policy_alone.npz 53902805；policy_shield.npz e06adfea | rg2_addendum_ft_go.md、rg2_progress.md |
| v_r10b | f743efc4 2026-10-24（config.json） | 不在 git（目錄內無權重檔） | closure_report.md、compute_progress.md、compute_r10a.md、compute_r10b.md、compute_r10c.md、devlog/2026-10-20.md、devlog/2026-10-21.md、devlog/2026-10-24.md、proposals/r11_design_draft.md、rulers_summary.md |
| v_r10c | 9a807538 2026-10-24（eval_r10c.json） | 不在 git（磁碟上也無此目錄） | closure_report.md、compute_e1_overfit.md、compute_progress.md、compute_r10a.md、compute_r10c.md、devlog/2026-10-20.md、devlog/2026-10-21.md、devlog/2026-10-24.md、proposals/r11_design_draft.md、rulers_summary.md |
| methods/G/artifacts（rg_old） | ab776f34 2026-10-15（config.json） | best.pt c98b6aa8；policy.npz 5c0b3bf2 | rg2_addendum_254.md、rg2_addendum_ft_go.md、rg2_addendum_w8.md、rg2_progress.md、rg2_train_plan.md、rg2_train_results.md、rg2_v2.md、rg_phaseB_v2.md |
| d2_60_s0 | 941ab8e8 2026-10-24（summary_d2_60_s0.json） | 不在 git（磁碟上找不到權重目錄） | closure_report.md、compute_d2_tracks.md、compute_progress.md、devlog/2026-10-25.md |
| d2_60_s1 | 941ab8e8 2026-10-24（summary_d2_60_s1.json） | 不在 git（磁碟上找不到權重目錄） | closure_report.md、compute_d2_tracks.md、compute_progress.md、devlog/2026-10-25.md |
| d2_120_s0 | 941ab8e8 2026-10-24（summary_d2_120_s0.json） | 不在 git（磁碟上找不到權重目錄） | closure_report.md、compute_d2_tracks.md、compute_progress.md、devlog/2026-10-25.md |
| d2_120_s1 | 941ab8e8 2026-10-24（summary_d2_120_s1.json） | 不在 git（磁碟上找不到權重目錄） | closure_report.md、compute_d2_tracks.md、compute_progress.md、devlog/2026-10-25.md |
| e1_s0 | 9cf42c7f 2026-10-25（e1_table.json） | 不在 git（磁碟上找不到權重目錄） | compute_e1_overfit.md |
| e1_s1 | 9cf42c7f 2026-10-25（e1_table.json） | 不在 git（磁碟上找不到權重目錄） | compute_e1_overfit.md |
| e2_s0 | fd449cc4 2026-10-25（e2_table.json） | 不在 git（磁碟上找不到權重目錄） | compute_e2_slowweight.md |
| e2_s1 | fd449cc4 2026-10-25（e2_table.json） | 不在 git（磁碟上找不到權重目錄） | compute_e2_slowweight.md、devlog/2026-10-25.md |
| d1_analysis | bd393c22 2026-10-24（d1_analysis.json） | 不在 git（磁碟上找不到權重目錄） | compute_d1_shield.md |
| d1_reanalysis | d0d5f666 2026-10-24（d1_reanalysis.json） | 不在 git（磁碟上找不到權重目錄） | compute_d1_reanalysis.md、compute_progress.md |
| e0_analysis | 232222da 2026-10-24（e0_analysis.json） | 不在 git（磁碟上找不到權重目錄） | compute_e0_saturation.md |
| Gw8_alone（正式評分） | e84eb921 2026-10-30（eval_log.jsonl） | policy.npz e9d32889 | rulers_summary.md、test_eval_final.md、test_eval_final_prereg.md |

## 讀法

- **識別名**：訓練列用 `studies/rg2_eval/run/` 底下的目錄名；診斷列用 `summary_<名>.json`、`eval_<名>.json` 或表檔裡的鍵；正式評分列用 `leaderboard_generalist.json` 的 `method`。
- **類型**：腳本依來源分。`studies/rg2_eval/run/v_*` 與 `methods/G/artifacts` 為訓練；`studies/rg2_diag/run/` 底下的 d2、e1、e2、d1、e0 為診斷；`reports/final-test/leaderboard_generalist.json` 的非 baseline 列為正式評分。
- **seed**：`config.json` 的 `args.seed`。診斷列沒有 config，只有名稱帶 s0、s1，所以寫「無紀錄」並註明名稱。
- **網路**：`args.hidden` 與 `ppo.n_layers`。**輔助賽道數**：頂層 `n_aux`。**教過賽道的份額**：`share_info.teacher_share`；hp 版用 `args.f_train` 與 `share_info.lambda`；沒有該鍵就照實寫。
- **BC／DAgger**：`args.bc_episodes`、`args.dagger_rounds`、`args.dagger_episodes`。**其他 args**：`weighting`、`init`、`mirror_tracks`、`select`（有才列）。**config 記的 commit**：`provenance.commit` 前 8 碼。
- **訓練摘要**：`summary.json` 的 `best_alone`、`best_shield`（訓練中驗證 4 條的行程內量測分數）、`wall_s`（換成小時）、`val_runs`、`val_evals`。methods/G 的 summary 只有 `best_sel_score`。
- **有效賽道數**：eval 檔 `students[]` 每筆 `valid`，依 `kind`、`track`、`mode`（student＝單獨、shield＝加 shield）統計。`kind` 到訓練目錄的對照寫在腳本的 TRAIN_RUNS，依據是 `studies/rg2_eval/run/cmds/*.sh` 與 `studies/rg2_diag/run/run_d2.sh` 的 `--weights 名=路徑`。分組由 `v_w8/config.json` 決定：t8＝`teacher_tracks` 前 `n_train_teachers` 條，u9＝其餘 `train_tracks`，val4＝`selection_tracks`；診斷列沿用同一分組。
- 同一個 `kind` 出現在多個 eval 檔時，腳本檢查過逐賽道的 valid 與 lap2 一致（目前無衝突）；表 B 列出所有來源檔。
- e1、e2 列沒有 eval 檔，只有 `e1_table.json`、`e2_table.json` 的 `t8`、`u9`、`val4`（單獨、shield 兩個計數，依 `reports/follow-up-experiments/compute_e2_slowweight.md` 的說明），分母用同一分組的賽道數。
- d1、d1_reanalysis、e0 是對既有 run 的分析，不是新訓練，結果欄只列檔內的計數或判定鍵。
- **檔案最早進 git**：`git log --diff-filter=A --format='%h %ad' --date=short -- <檔案>` 取最後一行，括號內是用的檔案。訓練列用 `config.json`；d2 列用 `summary_<名>.json`；e1、e2 列用表檔；正式評分列用 `results_v2/eval_log.jsonl`。
- **權重檔**：該 run 目錄裡的 `*.npz`、`*.pt`；在 `git ls-files` 內的列檔名與 `git show HEAD:<檔>` 內容的 sha256 前 8 碼；不在 git 的寫「不在 git」。
- **對應報告**：在 `report/**/*.md`（不含本檔）用不分大小寫的字面比對，前後不能緊接字母、數字、底線。比對的別名見腳本（例如 v_w8 會找 `v_w8`、`V-w8`、`w8_alone`）。找到只代表報告提到這個名字，不代表那份報告專講這一次；`V-w8` 這類寫法不分 seed，所以 seed 1、2 的列不會被它帶到，seed 0 的列可能多帶到一些。

## 缺口

下列實驗是報告說做過，但磁碟與 git 裡找不到對應的 config 或 summary（或其中之一）。「狀態」欄是腳本重跑時實際檢查的結果。

| 實驗 | 報告與說法 | 找過的位置與狀態 | 補充 |
|---|---|---|---|
| R2 熱啟動 OCP 老師試點 | `reports/follow-up-experiments/compute_r2.md`：「原始輸出在 `.scratch/r2/`（未入 git）：`eval/out_{model,nn,scratch}.json`，完成紀錄 `progress_run2.log`」 | `.scratch/r2`：磁碟上沒有；git 現況 沒有；git 歷史（所有分支）沒有<br>`.scratch/r2/eval`：磁碟上沒有；git 現況 沒有；git 歷史（所有分支）沒有<br>`.scratch/r2/progress_run2.log`：磁碟上沒有；git 現況 沒有；git 歷史（所有分支）沒有 | 報告的數字（12/30、10/30 等）沒有任何檔可對。它是老師求解實驗，不是學生訓練。 |
| R10c（3 層×512 的學生，seed 0） | `reports/follow-up-experiments/compute_r10c.md`：訓練牆鐘 20581 s、`--hidden 512 --n-layers 3`，檔案寫在 `studies/rg2_eval/run/{eval_r10c.json,tables_r10c.json}`；訓練輸出在 `.scratch/rg2/r10c`（`run_r10bc.sh c`） | `studies/rg2_eval/run/v_r10c`：磁碟上沒有；git 現況 沒有；git 歷史（所有分支）沒有<br>`studies/rg2_eval/run/v_r10c/config.json`：磁碟上沒有；git 現況 沒有；git 歷史（所有分支）沒有<br>`studies/rg2_eval/run/v_r10c/summary.json`：磁碟上沒有；git 現況 沒有；git 歷史（所有分支）沒有<br>`.scratch/rg2/r10c`：磁碟上沒有；git 現況 沒有；git 歷史（所有分支）沒有<br>`studies/rg2_eval/run/eval_r10c.json`：磁碟上有；git 現況 有；git 歷史（所有分支）有<br>`studies/rg2_eval/run/tables_r10c.json`：磁碟上有；git 現況 有；git 歷史（所有分支）有 | 只有評估結果在 git，設定、summary、權重都沒有。設定只能從報告與 `cmds/run_r10bc.sh` 的指令讀到。 |
| R10b 的權重 | `reports/follow-up-experiments/compute_r10b.md`：檔案：`studies/rg2_eval/run/{eval_r10b.json,tables_r10b.json,v_r10b/}` | `studies/rg2_eval/run/v_r10b/config.json`：磁碟上有；git 現況 有；git 歷史（所有分支）有<br>`studies/rg2_eval/run/v_r10b/summary.json`：磁碟上有；git 現況 有；git 歷史（所有分支）有<br>`studies/rg2_eval/run/v_r10b/policy_alone.npz`：磁碟上沒有；git 現況 沒有；git 歷史（所有分支）沒有<br>`studies/rg2_eval/run/v_r10b/policy_shield.npz`：磁碟上沒有；git 現況 沒有；git 歷史（所有分支）沒有 | config、summary 在；權重檔不在 `v_r10b/`，磁碟與 git 都沒有。 |
| E1 容量／訓練測試（e1_s0、e1_s1） | `reports/follow-up-experiments/compute_e1_overfit.md`：訓練與評估由 `studies/rg2_diag/run_e.sh` 跑，輸出到 `.scratch/rg2diag/e1_s{0,1}`；表 `run/e1_table.json` | `.scratch/rg2diag`：磁碟上沒有；git 現況 沒有；git 歷史（所有分支）沒有<br>`.scratch/rg2diag/e1_s0`：磁碟上沒有；git 現況 沒有；git 歷史（所有分支）沒有<br>`.scratch/rg2diag/e1_s1`：磁碟上沒有；git 現況 沒有；git 歷史（所有分支）沒有<br>`studies/rg2_diag/run/e1_table.json`：磁碟上有；git 現況 有；git 歷史（所有分支）有 | 只有表檔在 git。沒有 config、summary、eval、權重，也沒有 `eval_e1_*.json`。 |
| E2 慢彎加權 DAgger（e2_s0、e2_s1） | `reports/follow-up-experiments/compute_e2_slowweight.md`：輸出同 E1，`--slow-weight 3`；表 `run/e2_table.json` | `.scratch/rg2diag/e2_s0`：磁碟上沒有；git 現況 沒有；git 歷史（所有分支）沒有<br>`.scratch/rg2diag/e2_s1`：磁碟上沒有；git 現況 沒有；git 歷史（所有分支）沒有<br>`studies/rg2_diag/run/e2_table.json`：磁碟上有；git 現況 有；git 歷史（所有分支）有 | 同 E1：只有表檔。`slow-weight 3` 這個設定只在報告與 `run_e.sh` 裡，沒有 config 可核對。 |
| D2 賽道數消融（d2_60、d2_120，各 seed 0、1） | `reports/follow-up-experiments/compute_d2_tracks.md`：輸出到 `.scratch/rg2diag/d2_<n>_s<k>`，清單在 `studies/rg2_diag/d2_lists/` | `.scratch/rg2diag/d2_60_s0`：磁碟上沒有；git 現況 沒有；git 歷史（所有分支）沒有<br>`studies/rg2_diag/run/summary_d2_60_s0.json`：磁碟上有；git 現況 有；git 歷史（所有分支）有<br>`studies/rg2_diag/run/eval_d2_60_s0.json`：磁碟上有；git 現況 有；git 歷史（所有分支）有<br>`studies/rg2_diag/d2_lists/aux60.txt`：磁碟上有；git 現況 有；git 歷史（所有分支）有 | summary 與 eval 在 git；沒有 config.json、train_log、權重。輔助賽道清單在 `d2_lists/`，但哪一份對哪次訓練只能靠名稱。 |
| D1／E0 的逐步原始紀錄 | `reports/follow-up-experiments/compute_d1_shield.md、compute_d1_reanalysis.md、compute_e0_saturation.md`：原始輸出在 `.scratch/rg2diag/d1/`、`.scratch/rg2diag/e0/` | `.scratch/rg2diag/d1`：磁碟上沒有；git 現況 沒有；git 歷史（所有分支）沒有<br>`.scratch/rg2diag/e0`：磁碟上沒有；git 現況 沒有；git 歷史（所有分支）沒有<br>`studies/rg2_diag/run/d1_analysis.json`：磁碟上有；git 現況 有；git 歷史（所有分支）有<br>`studies/rg2_diag/run/e0_analysis.json`：磁碟上有；git 現況 有；git 歷史（所有分支）有 | 分析結果檔在 git，逐步原始紀錄沒有。這兩項是對既有 V-w8 的分析，不是新訓練。 |
| `.scratch/rg2/` 下的 `best*.pt` 與 log（R-G2 各版） | `reports/student/rg2_v2.md、rg2_train_results.md、rg2_addendum_254.md、rg2_addendum_ft_go.md、compute_r10a.md`：「`best*.pt` 與 log 在 `.scratch/rg2/`（未入 git）」 | `.scratch/rg2`：磁碟上沒有；git 現況 沒有；git 歷史（所有分支）沒有<br>`.scratch/rg2_train_wt/rg2/v_uni/best_shield.pt`：磁碟上有；git 現況 沒有；git 歷史（所有分支）有<br>`.scratch/rg2_254_wt/rg2/v_254/best.pt`：磁碟上有；git 現況 沒有；git 歷史（所有分支）有 | `.scratch/rg2/` 已不存在。`.scratch/rg2_train_wt/`、`.scratch/rg2_254_wt/` 還有部分 `.pt`（v_uni、v_hp、v_ctrl8、v_uni_s1、v_254、v_254hp），但屬於 ignore 的暫存區，不算進表 C 的「在 git」，也沒有 v_w8、v_ft8、v_ga、v_oa 等版本的 `.pt`。 |

另外，下列兩類不在本索引範圍，因為不是學生訓練：老師計畫的重試（`report/rg2_retry_results.md`，輸出在 `.scratch/rg2_retry_wt`）與老師求解成本（`report/rg2_teacher_cost.md`）。`results_v2/rg/` 底下的 R-G 早期 phaseB／finetune 權重也未逐一列入，只列了 `methods/G/artifacts` 這一版（rg_v2.md 的學生）。

## 限制

1. **config 沒有記執行當下的程式碼 commit。** `provenance.commit` 在所有 `v_*/config.json` 只有 1 種值（5fadd54c），而且就是 `methods/G/BUILD_COMMIT.txt` 的值（5fadd54c），是方法目錄的建置 commit，不是各次訓練時的 HEAD。`provenance.audited` 的值：False。所以訓練時的程式版本只能靠「檔案最早進 git 的 commit」與報告推。
2. **「最早進 git」是檔案進 git 的時間，不是訓練時間。** 多數 run 是用 worktree 在 `.scratch` 訓練、事後整批搬進 `studies/rg2_eval/run`。
3. **驗證組（val4）的結果是行程內量測，不是正式評分。** 所有 v_* 的 `args.select` 為 alone，檢查點在 val4 上選，`val_runs`／`val_evals` 記錄選了幾次；表 B 的 val4 與 `best_alone`、`best_shield` 偏樂觀，只能當上界。eval 檔由 `studies/rg2_eval/eval_students.py` 在行程內跑，不經 `harness_v2.leaderboard`。
4. **正式評分只有 1 筆。** `results_v2/eval_log.jsonl` 共 1 行、`leaderboard_generalist.json` 非 baseline 列 1 筆（Gw8_alone）。該列帶旗標 `['cross_run_state']`，`official`＝True；其權重與 `v_w8/policy_alone.npz` 內容相同，所以 v_w8 的「驗證組成績」與「測試組正式成績」是同一組權重的兩種量法，不要混成兩個模型。
5. **eval 檔的 kind 對照是我依指令檔建立的**（見讀法），eval 檔本身沒有記權重的 sha256，所以「這份 eval 量的就是此目錄的權重」靠指令檔與命名，沒有雜湊可核。`rg_old` 對應 `methods/G/artifacts/policy.npz` 的依據是 `reports/student/rg2_train_results.md` 的說明。
6. **診斷列（d2、e1、e2）沒有 config**，設定欄是「無紀錄」，不是從報告補的。報告寫的設定（例如 `--slow-weight 3`）請看對應報告與 `run_e.sh`、`run_d2.sh`。
7. **報告比對只是字面比對**，漏掉改寫過的寫法，也會多抓到只順帶提到名字的報告。`closure_report.md`、`rulers_summary.md` 若在別處被改動，表 C 的報告欄會跟著變。
8. 分組（t8、u9、val4）取自 `v_w8/config.json`，對其他 run 以同一份賽道清單統計；各 run 的 config 內 `train_tracks`、`selection_tracks` 是否一致，腳本沒有逐一比對。

