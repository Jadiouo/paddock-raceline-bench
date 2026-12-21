# R-G（學生＋shield）通才司機最終報告（(D) 測試組 zero-shot 評測與交付）

分支 `rg-b`，凍結方法 tag `rg-phaseB-frozen`（commit a9234f7f），`method_sha256 = c1fe71d02ea0177b17598d447bff75fe3cd3b8e95590000dcd7c4481684aaff6`，權重 `policy.npz` sha256 `5c0b3bf2…`。尺：v2.1 凍結尺 `RULER_V2 8e99db80fce9…`（integrity 輸出 `RULER OK 8e99db80fce92f7a0d92d81c6217a643e33469c7f1db383d4285687b285c7440`，開始前、每條賽道前後都跑過，全部 OK）。評分為 harness 非官方模式（開發主機的快照忽略清單非空，與 R-B4 相同），`isolation = landlock`，`--generalist`（SDD_v2 §T.7.1 zero-shot 模式）。**所有測試賽道評分只在本機做，沒有上傳任何測試賽道資料。** 紀錄：`results_v2/rg/test_track_log.txt`（預先登錄 → 每次評分前後各一行 → 診斷與 fine-tune 紀錄）。

## 1. 一句話結論

提交的方法（學生＋shield）在 4 條測試賽道**標準評分全部有效**，比參考控制器 T_ref 快 6–12%，但比專精 B4 慢 19–21%、比真人 GT3 排位慢 30–34%；擾動 K=10 有效 5–8/10，耐打只有 136–223/280（R_lo 0.43–0.75，B4 為 0.97 以上）。**學生單獨 4 條全部無效**：有效性幾乎全部來自 shield。fine-tune（PPO，非 zero-shot）沒有改善，反而讓學生單獨與學生＋shield 更不穩。

## 2. 方法（一頁）

- 老師：時變 LQR 追蹤 OCP 計畫（8 條老師賽道 + 2 條額外，保守邊距 2.0 m、推力提升、遠離計畫線混入參考控制器的回復設計），老師混合終止率由 45% 降到約 1–4%（SDD_v2_RG §12）。
- 學生：BC → 8 輪 DAgger（鏡射訓練賽道，`train_audited` 在 Landlock 下跑，`status=clean`，val_used=116），由 shield 感知的選型指標選出 DAgger 第 1 輪的檢查點。小型 MLP（numpy 推論），觀測只用本車狀態與前方曲率。
- shield（SDD_v2_RG §15，V0）：每 0.2 s 以凍結車輛模型副本做 5 s 接收視界預測；學生不安全且備援救得回時由備援（參考控制器定律，3 種速度尺度）接手至少 1.5 s；另有速度包絡（學生速度 > 1.05 × 準穩態剖面時縱向力取較小者）。只用當前觀測，符合 §T.7.1。
- PPO：沒有用於最終模型（見 §8）。

## 3. 各階段花費的時間（引用 `report/rg_phaseB_v2.md`，本次新量測者標「本次」）

| 階段 | 時間 |
|---|---|
| 老師 OCP | 本機約 2–3 小時／批次（8 條平行）；學校約 1 小時（6 條平行） |
| BC＋DAgger（學校 CPU，20 環境） | 牆鐘 4146 s |
| train_audited（本機，v2.1 尺，含 L3 掃描） | 3455 s |
| PPO 煙霧／10% 預算（<remote-gpu>） | 數分鐘（fp32 220 s、fp16 174 s）至 4×10⁷ policy steps；無效 |
| 本次：驗證賽道試跑（流程與計時，非成績） | 約 50 分鐘 |
| 本次：測試組 zero-shot 16 次評分 | 18:17–19:31，共 74 分鐘牆鐘（耐打每條 12–13 分鐘） |
| 本次：fine-tune 訓練 30 圈（兩條賽道）＋ 16 次 harness 評分 | 訓練各約 35 秒；評分約 12 分鐘（與擴充訓練並行） |
| 本次：fine-tune 擴充到 300 圈（兩條，行程內） | 約 6 分鐘 |

沒有使用 GPU（fine-tune 在 CPU 即可，遠低於 2 小時上限）。

## 4. 驗證與入口門檻

驗證組 4 條（ims、norisring、silverstone、moscowraceway）：學生＋shield 4/4 有效（harness 非官方，lap2 70.37／72.42／168.00／139.21 s）、學生單獨行程內 1/4。**這 4/4 是驗證組已用於選型與調參的結果，不是獨立估計**（SDD_v2_RG §12.6 條件 (2)）。紅方條件 (a)–(d)、harness 非官方評分、integrity 均已於 phase B 報告附錄 C 完成；本次依作者指示進入 (D)。

## 5. 測試組成績（兩欄 × 三種模式，不合成）

標準 lap2（無擾動）與 K=10 來自同一次 `--disturb 10` 呼叫（與 R-B4 的 std+K10 作法相同）；耐打為 `--offmodel` 7 情境 × 40。K=10 的種子由 harness 隨機抽取（`secrets`），所以 K=10 有效數有抽樣雜訊（驗證賽道試跑同一方法同賽道出現 6/10、9/10）。

| 賽道 | 欄位 | 標準 lap2 | K=10 有效 | 耐打 /280 | R_lo |
|---|---|---|---|---|---|
| suzuka（public） | 學生＋shield | **156.576 s** 有效 | 8/10 | 165 | 0.531 |
| | 學生單獨 | 無效 off_track（t=206.4 s, s=2325 m） | 0/10 | 0 | 0.000 |
| monza（public） | 學生＋shield | **138.871 s** 有效 | 5/10 | 136 | 0.428 |
| | 學生單獨 | 無效 off_track（t=18.3 s, s=897 m） | 0/10 | 0 | 0.000 |
| spa（fresh） | 學生＋shield | **180.387 s** 有效 | 8/10 | 159 | 0.509 |
| | 學生單獨 | 無效 vx_below_5（t=162.2 s） | 0/10 | 0 | 0.000 |
| budapest（fresh） | 學生＋shield | **134.868 s** 有效 | 8/10 | 223 | 0.745 |
| | 學生單獨 | 無效 off_track（t=38.6 s） | 0/10 | 0 | 0.000 |

（學生單獨標準評分無效後，K=10 與耐打仍照固定流程各跑一次，結果必為 0；它們不含資訊，只是照規定記錄。）學生＋shield 各情境耐打通過數（O1…O7）在 `results_v2/rg/summary.json`；失敗原因：K=10 的 11 個失敗中 `off_track` 6、`vx_below_5` 5（4 賽道合計）；耐打 437 個失敗中 `vx_below_5` 220、`off_track` 217（`vx_below_5` 是慢到停下來，與 phase B 附錄 C.2 的診斷一致：shield 備援煞車後車速掉到 5 m/s 以下判失敗）。CPU：標準評分 8.3–15.0 s、K=10 單 run 最大 15.2 s、耐打單 run 最大 17.6 s，全部遠低於 `THR-CPU-GEN` 120 s；牆鐘最大 46 s（suzuka 標準，含 T_ref 同批計算）遠低於 300 s。每次評分 `flags` 都帶 `cross_run_state`（共用主機上 Chrome 的快取檔被判為外來寫入，控制器在 Landlock 下不能寫；phase B 附錄 C.4 已說明相同現象）。

## 6. 對照表

| 賽道 | R-G（學生＋shield） | 專精 B4 | T_ref | 真人 GT3 | R-G／T_ref | R-G／B4 | R-G／GT3 |
|---|---|---|---|---|---|---|---|
| suzuka | 156.576 | 129.123 | 176.268 | 120.455 | −11.2% | +21.3% | +30.0% |
| monza | 138.871 | 115.622 | 147.694 | 105.000 | −6.0% | +20.1% | +32.3% |
| spa | 180.387 | 149.836 | 201.379 | 135.113 | −10.4% | +20.4% | +33.5% |
| budapest | 134.868 | 113.587 | 152.940 | 102.359 | −11.8% | +18.7% | +31.8% |

| 賽道 | B4 K=10 | B4 耐打 /280（R_lo） | R-B3 E2 K=10／耐打 | R-G K=10／耐打（R_lo） |
|---|---|---|---|---|
| suzuka | 10/10 | 278（0.974） | 10／277 | 8／165（0.531） |
| monza | 10/10 | 280（0.986） | 10／276 | 5／136（0.428） |
| spa | 10/10 | 277（0.969） | 10／280 | 8／159（0.509） |
| budapest | 10/10 | 280（0.986） | 10／280 | 8／223（0.745） |

說明：B（R-B3/R-B4）是專精方法，看得到目標賽道並離線求解，不是通才，不排名；只引用既有結果（`results_v2/studies/B_study/r_b4/summary.json`、`r_b3/summary.json`），沒有重跑。T_ref 是每次 `--generalist` 評分同批算出的參考控制器圈速（與 `results_v2/p2` 的 v2.0 值逐位元相同）。GT3 來自 `reports/realism/gt3_real_laps_v2.md`（不同車、年份、BoP，只作量級；Monza 的 105.000 s 是該表的值，demo 內 POLE 表另列三車手平均 107.006 s）。「知道賽道的價值」`lap2_G − lap2_B` ＝ 約 +27／+23／+31／+21 s（資訊欄，同尺同賽道）。

## 7. shield 歸因（備援與包絡佔比）

來源：`results_v2/rg/trace/*.json`（標準評分的同一條確定性軌跡以行程內診斷重播，lap2 與 harness 逐位相同；這是診斷，不是新的評分，已記於 test_track_log）。第 2 圈：

| 賽道 | 備援接手（時間／距離） | 速度包絡限速（時間／距離） | 備援區段數（整段 2 圈） |
|---|---|---|---|
| suzuka | 14.2%／11.9% | 4.0%／3.8% | 24 |
| monza | 12.2%／6.2% | 6.2%／5.9% | 24 |
| spa | 13.2%／10.8% | 3.8%／3.7% | 33 |
| budapest | 11.0%／7.5% | 8.4%／9.1% | 30 |

解讀：學生單獨 4/4 都在第 1 或第 2 圈出軌或停車，所以學生＋shield 的 4/4 有效幾乎全部歸功於 shield；約 11–14% 的時間由備援（參考控制器定律）開車，另有 4–8% 時間被包絡壓速。備援開得比學生慢（驗證賽道 ims：學生單獨 60.6 s、學生＋shield 70.4 s，行程內與 harness 一致；那是驗證賽道的診斷），所以 R-G 的圈速優勢（對 T_ref −6～−12%）是學生在 shield 放行時的直線與出彎速度加上備援期的保守速度的混合；本研究沒有單獨量出「備援只佔多少秒」的反事實（測試賽道學生單獨根本跑不完），**推論：**圈速大部分來自學生放行的區段。K=10 與耐打下的逐 run 備援佔比沒有記錄（harness 不回傳），只有名義 run 的佔比。

## 8. 失效模式與 PPO 失敗

1. 學生單獨：第一個彎或第一個發夾彎出軌（monza s≈900 m、budapest s≈1385 m、suzuka 第 2 圈 s≈2325 m），spa 是車速掉到 5 m/s 以下停住（`vx_below_5`）。這是閉環模仿誤差累積，phase B §4 已診斷。
2. shield 擾動下失效：K=10 與耐打在名義參數的預測模型下偏樂觀，備援煞車後車速掉到 5 m/s 以下判失敗（耐打失敗約一半是 `vx_below_5`）；各情境通過數見 summary.json（本報告未逐情境分析）。
3. PPO：從 DAgger 檢查點起 4×10⁷ policy steps（正式預算的 10%）後，訓練環境獎勵上升但確定性兩圈有效數歸零（驗證 1→0、訓練監看 3→0）：獎勵與驗收不一致。最終凍結的模型只用 BC＋DAgger。（phase B 附錄 D.3）

## 9. fine-tune 練習圈數曲線（**非 zero-shot**，`results_v2/rg/finetune/`，不覆蓋上面成績）

**性質：** fine-tune 在該測試賽道的 torch 模擬器上以 PPO 環境獎勵訓練，沒有使用老師；依 SDD_v2 §7.2 B6／D-7 屬於「用過即燒掉」的研究（測試賽道被讀取後不再是乾淨的 zero-shot 賽道）。

選擇理由（跑之前寫入 test_track_log）：suzuka（public）與 budapest（fresh），都有專精 B4 與真人 GT3 可比；N ∈ {1, 3, 10, 30}（先寫定），從凍結的 `best.pt` 起，`methods/G/finetune.py`（PPO，seed 0，預設超參數），CPU。兩欄各用 harness 標準評分一次（`--disturb 0`）。N=0 即 §5 的 zero-shot 成績。行程內評估（學生單獨）全部無效。

| 賽道 | N | harness：學生單獨 | harness：學生＋shield |
|---|---|---|---|
| suzuka | 0（zero-shot） | 無效 | 156.576 s |
| | 1 | 無效（t=22.6 s） | 有效 158.111 s |
| | 3 | 無效（t=14.8 s） | 無效 off_track（t=191.8 s） |
| | 10 | 無效（t=13.5 s） | 無效（t=14.8 s） |
| | 30 | 無效（t=13.0 s） | 無效（t=13.9 s） |
| budapest | 0（zero-shot） | 無效 | 134.868 s |
| | 1 | 無效（t=32.9 s） | 無效 off_track（t=208.3 s） |
| | 3 | 無效（t=16.4 s） | 有效 138.130 s |
| | 10 | 無效（t=13.5 s） | 無效（t=223.8 s） |
| | 30 | 無效（t=10.3 s） | 無效（t=72.1 s） |

結論：在預先登錄的協定下，練習 1–30 圈**不能**追回與 B 的差距，反而讓學生單獨更早出軌（出軌時間 22→13 s），學生＋shield 的有效性變成隨機（有效／無效交錯，沒有單調趨勢；單點有效的 158.1／138.1 s 都比 zero-shot 慢）。這與 PPO 失敗（§8）一致。**事後（非預先登錄）擴充：** `finetune_ext` 是**另一次獨立訓練**（同協定、seed 0、laps 0,1,3,10,30,100,300），不是原 run 的延伸；因為取樣以批次為單位且兩次訓練獨立，同一 N 的實際圈數不同（例如 budapest N=1 是 1.39 圈，原 run 是 1.284 圈）。擴充各點只有行程內 2 圈評估結果（`results_v2/rg/finetune_ext/`），**沒有經過 harness**；兩條賽道所有點都無效，所以未再做 harness 評分。限制：30 圈約 2×10⁵ 步，遠小於 phase B 的 PPO 預算，預設超參數、單一 seed；「更多練習也沒用」只對本協定成立，**推論**：要讓 fine-tune 有效至少需要 shield 內訓練＋KL 錨點。

## 10. test_track_log 摘要

預先登錄（計畫、學生單獨組態、fine-tune 計畫）→ 驗證賽道 ims 全流程試跑（`results_v2/rg/dryrun*`，非測試賽道）→ 16 次測試賽道評分（4 賽道 × {G, G_alone} × {std+K10, 耐打 7×40}），全部 exit 0、無崩潰、無中斷、無重跑；每次前驗證 `methods/G` method_sha256 未變與 `methods/G_alone` 位元相同；每條賽道前後 `RULER OK 8e99db80…`。之後：診斷重播（**診斷，非評分**）：**每條測試賽道的標準模式另外做了 3 次診斷重播**（`shield_trace.py` 行程內 R-G 1 次、replay 的 R-G 閉環 1 次、replay 的 R-B4 閉環 1 次；lap2 皆與 harness 逐位相同，已全部列入 test_track_log）；另有 fine-tune 的行程內評估（非 zero-shot）。fine-tune 的 16 次 harness 評分 BEGIN／END 原文已逐行附進 test_track_log（只追加）。fine-tune 訓練與 16 次 fine-tune harness 評分（標 NON-ZERO-SHOT）、事後擴充。

「學生單獨」的組態（事先寫明）：`methods/G` 不能改，且評分沙盒不允許 policy 讀 `methods/` 其他目錄，所以另建 `methods/G_alone/`，`policy.py`、`obs_lib.py`、`artifacts/policy.npz` 與 `methods/G` 逐位元相同，只是沒有 `shield_config.json`（policy 原本的程式碼分支因此不建立 shield）。

## 11. 限制

- 測試組 suzuka、monza 是 public（v1 調過、資料公開），spa、budapest 是 fresh；R-G 四條成績相近，沒有看出 fresh 較差。
- 所有 harness 評分是非官方模式；`cross_run_state` 旗標每次都在（來源路徑為 `~/.cache/` 下多種工具的快取；歸因於外來寫入是推論），牆鐘類容差仍是暫定。這代表 `status` 不是乾淨的 `clean` 排名資格；`train_audited` 本身是 `clean`。
- K=10 的種子每次隨機，K=10 有效數有抽樣雜訊；每格只跑一次，不能報信賴區間（耐打 R_lo 是 Wilson 下界）。
- 驗證組 4/4 與 shield 超參數都是在驗證組上調的。
- 學生單獨 0/4：「通才學生」本身並沒有 zero-shot 泛化到測試賽道；成績屬於「學生＋shield」這個系統。
- fine-tune 結論只對本協定（單 seed、預設超參數、PPO、無 shield 內訓練）成立。
- 沒有做 §6.5 的練習 N∈{0,1,3} 評分（凍結權重預期 gain≈0）。

## 12. 作者還沒決定的事項

1. **V3 變體（依預先寫好的規則 §12.7 沒有採用，待作者決定）：** `env_k` 1.05→0.95、`env_lat_scale` 1.25→1.15 讓驗證組擾動有效數 +15（K 25→33、耐打 70→77，合計 95→110/124），代價是名義圈速慢 6.2%（最多 9.0%）、訓練賽道名義有效 9/10。本次測試組結果是 V0；V3 在測試組的數字**沒有量**（量了就用掉測試組）。若選 V3，需當作新方法版本，測試組評分次數已用掉，不能再當 zero-shot 一次性成績。
2. 要不要接受「提交的是學生＋shield」並以兩欄公布，或要求「學生單獨」成為主成績（目前 0/4）。
3. 是否值得做「shield 內 PPO＋KL 錨點」的下一輪（需新的方法版本與新的驗證流程）。
4. 官方模式評分（需專用主機、快照忽略清單為空）是否補做；目前全部為非官方。

## 13. 交付物

`results_v2/rg/`：`test_track_log.txt`、`summary.json`、`scores/`（16 次評分的 JSON 與輸出）、`trace/`、`finetune/`、`finetune_ext/`、`dryrun*/`（試跑，非成績）；`studies/G_eval/`（驅動腳本與收集器）；`methods/G_alone/`；`report/demo_v2/paddock_demo.html` 第 10 節（R-G／B4／T_ref 路線疊圖，可放大視窗，shield 備援與包絡區段標色，成績兩欄表、fine-tune 表）；`reports/ruler-v2/equiv_v20_v21_8e99db80.md`（v2.0 對 8e99db80 的逐列等價紀錄：4 列有 8e99db80 輸出且逐位元相符；其餘 21 條參考列與全部專精 B 列只有候選 5331fe35 的間接證據或無證據，DEMO 標為「v2.0 尺評分」）；`report/replay_v2/paddock_replay.html`（車輛選單新增「R-G 通才司機」與「R-B4」，地圖疊 T_ref 與 B4 路線，紅色＝shield 備援、橘色＝包絡；`lap2_check.md` 逐位核對）。
