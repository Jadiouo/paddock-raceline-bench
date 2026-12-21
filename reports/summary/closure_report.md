# paddock 收尾報告

日期：2026-10-30。含測試組結論。專案擁有者 2026-11-04 決定公開版本可以公開完整的測試組結果，2026-11-19 指示把全部內容推到私有遠端，所以原本「不得上傳雲端」的限制已不適用（2026-11-19 更新）。
資料來源：main 的 devlog 與 freeze_record_v2；compute、fidelity、v3-impl 三個 worktree 的報告（撰寫時 compute 與 v3-impl 尚未合併進 main；現在所有分支都已合併進 main，compute 與 fidelity 的工作樹已移除，v3-impl 的工作樹也在合併後移除）（2026-11-19 更新）。

---

## 1. 一頁摘要

paddock 有兩根支柱：**尺**（模擬與評分的標準）與**學生**（一個沒看過賽道也能開的通才駕駛）。終點狀態如下。

| 項目 | 終點狀態 |
|---|---|
| 尺 v2 | **已凍結**。v2.1：`RULER_V2 8e99db80fce92f7a0d92d81c6217a643e33469c7f1db383d4285687b285c7440`（作者 2026-10-10 核可）。pytest 530/530（分次重跑拼起來，沒有任何一次完整跑全綠，見 2.1），變異 135/135 被殺。至今每個階段的完整性檢查都是 RULER OK（依各階段報告自述，本報告沒有逐階段彙整；這句只指 v2，v3 在 2026-11-05 的最終重跑曾印 RULER MODIFIED，見 `PROGRESS.md`「紀錄」區 2026-11-06「作者跑完 v3 最終重跑」那一條）（2026-11-19 修正）。 |
| 尺 v3（3D） | **已凍結**（作者 2026-11-04 簽核）：`RULER_V3 a43491db5d2bc9787e7ea6765960702b27a29834d7a7de009a7593ef22bdbe9a`，凍結 commit `0d448d16`。範圍縮成 A/B 級賽道才做 3D（作者 2026-10-23）。實作與 P7 試跑完成，P8 完成（531 格無一次全綠，見 2.4）。凍結後的最終重跑還沒有有效結果（見 2.4）（2026-11-19 更新）。 |
| 目標 (a)：學生單獨距專精 B ≤5% | **未達成**。V-w8 三顆種子在驗證組都是 2/4 條有效（R10c 單 seed 與 D2 的 120 條 seed 1 曾到 3/4，都沒有被判定為進步，見第 4 節），有效格差距 +4.3% 到 +6.9%（且驗證組被用來挑檢查點，偏樂觀；驗證組的「有效」是行程內量測，測試組是正式 harness 評分，兩邊的 B 也不同，這個學生沒有做過行程內對 harness 的對照，見 3.2）。最終測試組一次量測（指 V-w8 這個方法名稱只評一次；同四條測試賽道先前已被 R-G 評過，見 3.3）：**0/4 條有效**（2026-11-19 修正）。 |
| 目標 (b)：B 距真人 GT3 ≤5% | **目標 (b) 未達成，也未驗證**（沒有證據顯示達成）。校準後的中位數約 4.3%，但那是樣本內數字；留存集只剩 2 條，其中 1 條 +5.5%；參數沒有凍結進尺（為了留存集曾事前封存一份參數，兩個「凍結」不同義，見第 50 行），沒有發 v2.2（2026-11-19 修正）。高程與寬度的缺口留給 v3，v3 尚未量到真人差距。 |

一句話：尺這一側（v2）完成並凍結，v3 在縮小範圍後做到「P8 完成、2026-11-04 簽核並凍結」，凍結後的最終重跑尚無有效結果（2026-11-19 更新）；學生這一側沒有達到任何一個預設目標，而且排除了一批便宜的改進路線，剩下 R11（shield 內 PPO）與 R15（賽道生成）沒有被驗證。

---

## 2. 支柱一：尺

### 2.1 v2 凍結

- 凍結紀錄（`report/freeze_record_v2.txt`）：`4bbc1e35…` 是 v2 原凍結（tag `ruler-v2-frozen`，檔內沒有日期）；**目前在用的是 v2.1 `8e99db80…`**（tag `ruler-v2.1-frozen`），作者 2026-10-10 決定 D1–D14 全照建議、紅方異議全核可，牆鐘容差只收緊不放寬（TOL-S-ABS 1.5 到 0.5 s、RATIO 7.0 到 4.0、CL 30 到 10 s、COLD 120 到 20 s）。標籤 `ruler-v2.1-frozen`，合併 commit `26da493d`。
- v2.1 與 v2 的物理逐位元相同（lap2 25/25，`reports/ruler-v2/lap2_equiv_v2_1.md`）。這個 25/25 是在候選 `5331fe35…` 上比對的；用最終雜湊 `8e99db80…` 的輸出直接比對的只有 4 條測試賽道的參考控制器 lap2（4/4 相同），其餘 21 條靠「最終與候選只差牆鐘容差」間接成立（`reports/ruler-v2/equiv_v20_v21_8e99db80.md` §A、§B）（2026-11-19 修正）。
- 範圍：四輪平面車輛模型、25 條賽道、研究層評測協定（SDD v2 `docs/SDD_v2.md`；檔頭寫「v2.0-draft r11＋r12〔v2.1，已於 2026-10-10 核可並凍結〕」，其中 Part T r10、Part B 主規格 r3（2026-11-19 更新））。
- 驗證證據：pytest 530/530（4 個 v1 封存檔的 PermissionError 與 1 個外部程序造成的 S4 旗標，改以 <user> 或單獨重跑後全過，沒有改任何斷言或容差）；v2.1 變異 MU01–MU135 共 135/135 全被殺，0 存活（機器同時被另一專案占用，部分測試改為序列重跑）。530/530 是分次重跑拼起來的，沒有任何一次完整跑全綠：凍結樹第一次完整跑 525 過、5 失敗，凍結前的未凍結副本（同為 8e99db80）526 過、4 失敗（`report/freeze_record_v2.txt` 第 7 行、`reports/ruler-v2/pytest_v2_1.md` 第 20 行），和 2.4 寫的 v3 情況同一類（2026-11-19 修正）。
- 沒有發 v2.2（作者 10-20 決定）。入榜規則改為「官方模式加揭露殘留風險即可入榜」。

### 2.2 擬真度 Phase 1 與目標 (b)

目標 (b)：專精方法 B 的圈速距真人 GT3 排位圈速 ≤5%。（branch `fidelity`，報告 `reports/realism/phase1.md`；RESUME.md 已過時，以 phase1.md 為準。）

- 校準自由度：抓地尺度 s_mu、動力尺度 s_P、質量 s_m。選定 K1：s_mu 1.105、s_P 1.045、質量 1388.3 kg（貼下界，視為 0 kg 燃油）。
- 校準集由原定 8 條縮成 6 條（nuerburgring、yasmarina 的基準解不出來），留存集由 3 條縮成 2 條（shanghai 不收斂）。縮減事前沒規定、也沒經作者事前核可，作者事後「接受 6+2」。另外，Phase 0 的分組在 10-15 當晚就重新封存過一次（依作者「再查一次，查不到就排除」的裁示排除 melbourne、由 9+3 改為 8+3，`6b1bc2f4` 之後的 `b53ebbd7`），原文沒有寫（2026-11-19 修正）。
- 結果（預測 OCP 圈速對真人，**不含追蹤損失，實際 B 約再慢 0.4–0.6 pp**）：

| 指標 | 數值 |
|---|---|
| 校準集中位數差距（現值） | 7.87 pp（對數殘差口徑；改用直接百分比約 8.20%，算法見下一列）（2026-11-19 修正） |
| 校準集中位數差距（K1，樣本內） | 4.2–4.3%（對數殘差 4.20 pp、直接百分比 4.29%，`reports/realism/phase1.md` 第 27 行；同口徑比較是 7.87 → 4.20 pp。上一列的 8.20% 是我重算的：取同檔第 21 到 26 行六條現值差距 2.10、5.98、7.24、9.15、10.10、10.24 的中位數，(7.24+9.15)/2 ≈ 8.20）（2026-11-19 修正） |
| 留一驗證（LOO）中位數／最大 | 4.25／6.11 pp |
| 各賽道殘差範圍 | sakhir −1.6% 到 brandshatch +5.8% |
| 留存 hockenheim／sepang | +5.52%／+0.62%（shanghai 無法評） |

- 判讀：**(b) 沒有被證明達成。** 理由：(1) 4.3% 是在擬合用的同 6 條上評的；(2) 加上追蹤損失後 brandshatch、catalunya 的留一殘差很可能超過 6%（brandshatch 約 6.5–6.7%、catalunya 約 6.4–6.6%，`phase1.md` 第 4 點；austin 的留一殘差紀錄為 +5.28，加追蹤損失約 5.7–5.9%，沒有紀錄超過 6%，故不列）；(3) 留存集只有 2 條，其中 hockenheim 已超過 5%，統計力不足以下結論；(4) 質量貼邊界、各賽道殘差不一致，指向模型缺高程與寬度（推論，無獨立證據），不是參數問題。K3（質量固定、只調 s_mu 和 s_P）與 K1 完全相同，質量旋鈕從未獨立起作用。
- 沒有凍結任何校準參數，沒有動尺（這裡的「凍結」指進尺；`reports/realism/phase1.md` 第 5 行寫的「凍結」是為了留存集而事前封存 `frozen_params_p1.json`，雜湊在 `PHASE1_FROZEN.sha256`，兩者不同義）（2026-11-19 修正）。作者決定「0 kg 燃油，先做學生」，車輛結構（高程、寬度）留到 v3。
- Phase 1 期間發生過一次記憶體事故（見第 7 節）。

### 2.3 v3（3D）做到哪、為何縮成 A/B 級

目的：讓尺更準，補上 v2 缺的縱向坡度、垂直曲率、banking、賽道寬度，以及車體側傾動態（草案 `docs/sdd_v3_draft.md`，branch `v3-impl`）。

- 規格：閉門審查第 1 輪 70.8 分、13 項必改全修，第 2 輪再修 N1–N6（devlog 10-20）。
- 資料現況：高程等級 A 3 條、B 1 條、C 20 條，sochi 無資料。B 級那一條就是測試組的 suzuka（`report/v3_progress.md` 第 49、54 行），所以「只對 A/B 級做 3D」包含一條測試賽道（只處理幾何與高程，不碰成績，同檔第 264 行）（2026-11-19 修正）。C 級只有 30 m 解析度的 DSM，只能支撐平滑坡度，垂直曲率與 banking 取不到。
- **範圍縮小（作者 2026-10-23 決定）：只有 A/B 級做 3D，C 級維持平路。** v3 縮成「讓尺更準」，主力回到學生。實作上由 `source_tier` 決定，C 級走平路且與 v2 逐位元相同（addendum3，tests_v3 164 passed）。T-9 隨之改為「兩條 A 級試跑賽道都必須通過」（否則原判準恆成立，形同虛設；`docs/v3_thresholds.json` 已於 2026-11-04 在 `7ab67503` 同步（2026-11-19 更新））。
- 已完成：S0、P0–P7。P7 試跑：zandvoort 與 silverstone 的同倫 8/8 無重試、擾動 10/10、主計畫迭代遠低於 v2 基準鏈的 2 倍限制、3D 與平路的圈速差在 OCP 與準靜態質點模型間同號（zandvoort −5.42 s 對 −5.29 s，silverstone −0.781 對 −0.752 s）。austin 試跑在合法性判準失敗，診斷為 v2 平路就有的髮夾彎問題，非 3D 造成，改用 zandvoort，判準未動。
- 其他發現：車體動態對圈速的影響 ≤0.005%（B8 敏感度分析；10-21 前以為的 6% 是參考控制器物件被重複使用的假象）。

### 2.4 v3 的 P8 與 P9

判準 `reports/ruler-v3/v3_p8_criteria.md` 在跑之前就 commit（873b1aec），之後原文沒有改，只在檔尾追加過一次 6 行勘誤（`8cddbdde`，2026-10-30 15:26）（2026-11-19 修正）。報告 `reports/ruler-v3/v3_p8_report.md`（原在 branch v3-impl，現已在 main（2026-11-19 更新））。

- **全套測試**：`ruler_v3/tests` 531 格，完整跑了三次，失敗 11／4／2 格，原因全部查明（v3 自己的缺陷：manifest 登記值、測試輔助；環境：暫存目錄位置與路徑過長；共用主機上其他專案的干擾）。**沒有任何一次完整跑是全綠**；最後一次的 2 格失敗是共用主機干擾，安靜時段隔離重跑 7 格全過。531 格每格在最終程式碼上至少通過一次。牆鐘 40–52 分，在 90 分鐘預算內。
- **tests_v3**：315 通過（含新增的 151 格 patch 可套用守衛）。
- **變異**：v2 變異集在 v3 尺上 149/149 被殺（先修了 17 個套不上 v3 原始碼的 patch）；v3 專屬變異 93/94 被殺，存活的 M40 已論證為等價（論證，非窮舉證明）。遠端機器上 H 系列 11 個變異曾存活，因為學校副本刪掉了需要測試組資料的 7 個測試；改在本機用完整測試重跑後全被殺（`reports/ruler-v3/v3_p8_report.md` 第 48 行）（2026-11-19 修正）。
- **遠端機器可重現性**：C 級平路的 v2 對 v3 位元組一致；A 級參考圈 lap2 兩機逐位元相同；但完整 log 有 3 個元素差 1 ULP（CPU 不同）。所以學校結果只做同機比較，位元相同宣告只對記錄環境成立。
- **G-CAL**：物理誤差與 v2 逐行相同，沒有常數需要放寬（v2 已核可的 `TOL-T3C` 單一例外延用，值不動）。`TOL-S-ABS`：主輪在主機負載 10–12 下規則值 0.6 大於現值 0.5，**紅燈**；修正輪依事前登錄的條件（負載 <2、單次量測）重量一次，過了，紅燈解除，值不動。**這是紅燈之後才通過的重量，請簽核時知悉。** 紅燈的成因是 B 級賽道 suzuka（測試組）在 3D 下比平路慢約 1.24 倍（`reports/ruler-v3/v3_p8_report.md` 第 79 行，報告寫成「測試組賽道之一（B 級）」）（2026-11-19 修正）。
- **修正輪**（紅方審查後補做，判準事前 commit）：`TOL-R-EPS`、`V2-R12(e)`、`THR-SIG` 8232 份誤報掃描皆通過（THR-SIG 餘裕仍薄，與 v2 同）。
- **3D 單圈計時**：四條 A/B 級賽道（其中一條是測試組 suzuka，`reports/ruler-v3/v3_p8_report.md` 第 85 行）的 3D 單圈為平路的 1.18–1.24 倍；H3（車體動態對圈速影響）遠小於 0.3%（2026-11-19 修正）。
- **審查**：P8 經兩輪紅方審查，意見已處理或記錄。
- **狀態：P8 完成；P9 已於 2026-11-04 由作者簽核（清單 15 項全照建議）並凍結：`RULER_V3 a43491db…`（`RULER_V3.sha256` 已產生，凍結 commit `0d448d16`，紀錄 `report/freeze_record_v3.txt`）。** 簽核清單見 `reports/ruler-v3/v3_p8_report.md` 第 8 節。凍結後還必須在**最終樹**上完整重跑 531 格與兩組變異集，**目前還沒有有效結果**：2026-11-04 那次在高負載下自行中止；2026-11-05 那次無效（已查到的原因在執行腳本與帳號設定，另有兩項失敗原因未定）；重跑腳本在 `57f78f5d` 重新登錄（判準 `reports/ruler-v3/v3_p9_final_criteria.md`），smoke 階段至今沒跑過。新腳本改在私有 /tmp 與 /dev/shm 內執行，只有 wall 與 s4retry 兩個階段要求主機負載低，不再要求整段安靜時段（見 `PROGRESS.md` 2026-11-04 到 11-06 紀錄）。本節上面的 531 格、149/149、93/94 等數字都是凍結前樹（`dc150433`）的結果；它與凍結 commit 只差 3 個 docs 檔、凍結紀錄與 `RULER_V3.sha256`。結構效應階梯與 Phase 1′ 本次不做。（2026-11-19 更新）

---

## 3. 支柱二：學生

### 3.1 方法

- **老師**：以最佳控制問題（OCP，IPOPT 解到收斂）求出最短圈速計畫，再用時變 LQR 追蹤，產生示範。作者原則：老師一定要最佳解，資料品質不讓步。老師賽道 8 條（teacher8）；輔助賽道 300 條（OSM 與生成各半）中解出且合法 254 條（含重試救回的 20 條）。
- **學生**：小型 MLP（2×256，numpy 推論），觀測只有本車狀態與前方曲率。先行為複製（BC），再 DAgger 8 輪，賽道含左右鏡像。
- **shield**：每 0.2 s 以凍結車輛模型做 5 s 預測，學生不安全且備援救得回時由備援（參考控制器定律）接手至少 1.5 s；另有速度包絡。學生單獨（alone）指不帶 shield。**目標 (a) 看的是學生單獨**，加 shield 後幾乎都有效，但穩定慢 26–36%（行程內量測，對驗證組的 B，見 3.2）。R-G 報告寫明它的測試組成績屬於「學生＋shield」這個系統，不是學生本身（`reports/student/rg_v2.md` 第 122 行）（2026-11-19 修正）。
- 最佳學生 **V-w8**：8 條老師賽道占 50% 的訓練回合，234 條輔助賽道平分另外 50%（先前 8 條只占 2.9% 的步數，以回合算是 8/242＝3.3%，見 `report/devlog/2026-10-19.md` 第 30 行、`reports/student/rg2_addendum_w8.md` 第 9 行；學生在這 8 條上退步，提高份額後回復，與稀釋一致，addendum 第 55 到 56 行標為推論；V-w8 對 V-uni 只差份額（addendum 第 7 行），V-w8 三顆都是 6/8（`reports/follow-up-experiments/compute_r10a.md` 第 39 行），V-uni 只有 2 顆；`reports/student/rg2_v2.md` 第 183 行的「稀釋／邊距分不開」寫於 V-w8 之前；V-w8 保留 1.0 m 邊距仍回到 6/8，只說明份額夠時邊距不至於把 teacher8 壓到 2/8）（2026-11-19 修正）。

### 3.2 V-w8 的驗證結果（val4 被用來挑檢查點，**偏樂觀，只能當上界**）

驗證組 val4：ims、norisring、silverstone、moscowraceway。三顆種子（seed 0、1、2）的 V-w8，單獨模式。本節的「有效」與差距都是行程內量測（`studies/rg2_eval/eval_students.py` 第 1 到 3 行自述「NOT a harness score」），B 是 v2.1 尺評的驗證組 B（`data_aux/val_B/*.json`，moscowraceway 為 OCP 預測值）；3.3 的測試組是正式 harness 評分，B4 是用 v2.0 尺評的（`results_v2/studies/B_study/r_b4/score_lines.txt` 第 1 行、`reports/ruler-v2/equiv_v20_v21_8e99db80.md` §B）。這個學生沒有做過行程內對 harness 的對照。驗證組被用來選檢查點的累計次數，至少 180 次選型評估（2160 次單次跑；只算 git 內 19 份與 R10c 報告寫明的次數），若 E1、E2 也是每次 9 次則約 216 次（2592 次）：git 內有 19 份 `summary.json`（`studies/rg2_eval/run/v_*/` 15 份、`studies/rg2_diag/run/summary_d2_*` 4 份），每份 `val_evals` 9、`val_runs` 108；再加報告自述的 R10c 1 次、E1 2 次、E2 2 次，共 24 次訓練，24×9＝216、24×108＝2592（E1、E2 的報告沒寫次數，假設同為 9 次，推論）；還沒算 R-G 的 116 次與各次設計決定（2026-11-19 修正）：

| 組別 | 有效數 |
|---|---|
| teacher8（訓練過的 8 條） | 6/8、6/8、6/8 |
| unseen9（訓練組清單中其餘 9 條賽道：沒有老師計畫，V-w8 的 BC 與 DAgger 回合只來自 teacher8 與 234 條輔助賽道，所以沒有進訓練回合；也不用於選檢查點，選型只用 val4。出處：compute 分支 `reports/student/rg2_train_results.md` 第 8 行「另 9 條沒學過的訓練賽道」、`studies/rg2_eval/run/cmds/run_w8.sh` 與 `methods/G/train.py` 的 `teach_tracks = [t for t in tracks if t in avail]`，輔助賽道另排除訓練場地 3 km 內，見 `reports/student/rg2_tracks.md`。此為讀碼與報告所得，未逐回合稽核） | 0/9、0/9、0/9 |
| val4 | 2/4、2/4、2/4 |
| val4 有效格對 B 差距（ims 格，事後挑出，見右格） | +6.9%、+6.1%、+4.3%（ims 是三顆都有效的唯一一條，不是事前指定；seed 0 的最好格其實是 norisring +6.8%。全部有效格：s0 ims +6.9、norisring +6.8；s1 ims +6.1、silverstone +6.6；s2 ims +4.3、norisring +5.8，`reports/follow-up-experiments/compute_r10a.md` 第 27 到 29 行）（2026-11-19 修正） |

- 種子雜訊（R10a，3 顆種子的範圍，最大減最小，不是標準差）：單獨模式下，teacher8 的範圍是 0 條（V-w8）或 1 條（ctrl8），unseen9 與 val4 都是 0 條；2 條只出現在加 shield 的 unseen9（`reports/follow-up-experiments/compute_r10a.md` 第 39 到 41 行）。val4 有效的是哪幾條會隨種子換（第 41 行）。ims 格差距範圍約 2.6 個百分點（第 42 行）。R10a 的讀法是差 ≤1 條在雜訊內，差 ≥2 條且三顆同向才有訊號（第 48 行，推論）。本行原寫「有效數範圍 0–2 條；差 ≤2 條的比較不算效果」，把單獨與加 shield 混在一起，而且比 R10a 嚴一格；「差 ≤2 條不算效果」沿用 `report/compute_progress.md` 第 63 行的保守讀法，不是 R10a 的結論（2026-11-19 修正）。
- 目標 (a) 要求 4 條都有效且各 ≤5%；V-w8 另外兩條（silverstone、moscowraceway）單獨無效（off_track 或 vx_below_5）。
- 注意：moscowraceway 的 B 是 OCP 預測值，不是尺量值（追蹤器評分失敗）；預測值比尺量值約低 0.1–0.8%，所以該格差距多算同量級。
- 出軌診斷（V-w8 seed 0）：10 次單獨出軌合併為 7 個位置，全在慢彎或其前後 80 m；訓練過的 teacher8 也出軌；失敗原因 off_track 為主，vx_below_5 在 eval_w8 約占 20%（eval_w8 是 11 組學生 × 21 賽道的合計，不是 V-w8 一顆；同表 D2 的 60 條是 35%、120 條是 4%，比例變動大，`reports/follow-up-experiments/compute_d1_reanalysis.md` 第 34 到 36 行）（2026-11-19 修正）。

### 3.3 最終量測（V-w8 的唯一一次測試組評測；事前登錄、官方模式；「唯一一次」只對 V-w8 這個方法成立，測試組先前已被 R-G 評過，見第 120 行）（2026-11-19 修正）

- 事前登錄：`reports/final-test/test_eval_final_prereg.md`，先 commit（e8b59244）再跑。作者 2026-10-30 授權，檢查點由作者事先指定：V-w8 單獨模式 seed 0（sha256 `e9d3288994777954d97472bc1fa4432ef53ca0ef9db68bc44b2260a768f42648`）。
- 方式：官方模式（凍結尺 `8e99db80…`、`SNAPSHOT_IGNORE` 為空、Landlock 隔離），`harness_v2.leaderboard --mode generalist --K 10`；V2-R10 評測次數 1/3，沒有用 waiver。這個 1/3 依方法名稱計數（`harness_v2/evallog.py` 第 12 行、`docs/SDD_v2.md` 第 1317 行），只計官方 harness 評測，不代表測試組被用過幾次（見第 120 行）。V-w8 的訓練沒有經過 `train_audited`（榜單 `status = unaudited`、`isolation_train` 為空，`reports/final-test/test_eval_final.md` 第 11 行），所以「訓練沒讀測試組」靠的是程式的拒絕清單與作者自述，不是稽核紀錄；輔助賽道的篩選規則含「對測試組最大 NCC ≤0.6」，由 `scripts/rg2/heldout_oracle.py` 在隔離子行程內算，300/300 通過（`reports/student/rg2_tracks.md` 第 145、149 行）。評測在本機跑（`systemd-run` 記憶體上限，`reports/final-test/test_eval_final.md` 第 8 行），不是 `reports/student/rg_v2.md` 第 131 行說的專用主機（2026-11-19 修正）。登錄的目標 (a) 判準：4 條都有效且每條 ≤5%。
- 結果（結論層級，來源 `reports/final-test/test_eval_final.md`）：

| 測試賽道 | 標準評分 | 失敗原因與位置（2026-11-19 修正） |
|---|---|---|
| suzuka（public） | 無效 | vx_below_5：第 1 圈速度降到 5 m/s 以下（t=67.4 s，s=2512 m）（2026-11-19 修正） |
| monza（public） | 無效 | vx_below_5：第 1 圈速度降到 5 m/s 以下（t=20.3 s，s=937 m）（2026-11-19 修正） |
| spa（fresh） | 無效 | off_track：跑完第 1 圈，第 2 圈 s=6764 m 出界（t=318.8 s）（2026-11-19 修正） |
| budapest（fresh） | 無效 | off_track：第 1 圈出界（t=67.3 s，s=2421 m）（2026-11-19 修正） |

- **有效 0/4。目標 (a) 未達成**，沒有任何一條可算差距。失敗位置見上表（`reports/final-test/test_eval_final.md` 第 19 到 22 行）。public 的 suzuka、monza 是 v1 時期調過參、資料公開的賽道（`reports/student/rg_v2.md` 第 118 行）。suzuka 加擾動重跑 10 次（K=10）有 4 次有效，只是資訊欄，標準評分無效所以不計入（`reports/final-test/test_eval_final.md` 第 19、26 行）。off_track 紀錄的出界邊距是模擬器終止那一步的值（`ruler_v2/sim.py` 第 110 到 111 行在第一次出界就終止），不能拿來說離有效有多近（2026-11-19 修正）。
- 檢查點狀態為 `unaudited [cross_run_state]`，不進排名；這個旗標與先前所有本機評分一樣存在，不影響成績。榜單的 `audit_coverage` 另列出同 uid 主機上無法偵測的 8 類風險，其中第 (7) 項是方法作者在方法之外得知測試賽道，尤其 suzuka、monza（`reports/final-test/leaderboard_generalist.json`）（2026-11-19 修正）。
- V-w8 只評這一次（依方法名稱計數，見第 107 行），不重跑、不換檢查點、不調參（2026-11-19 修正）。
- **但這不是全新留存的測試組：** 測試組更早已被舊方法 R-G 評過（`reports/student/rg_v2.md` §5 成績，另 §9 在其中兩條上做過 fine-tune 練習曲線的 harness 評分，§10 為評分紀錄），所以測試組對本專案不是從未見過的資料；而且 v3-impl 分支的歷史仍含測試組數值，該分支已併入 main，歷史未改寫（見第 7 節 F5）。R-G 在同四條測試賽道上的用量：zero-shot 16 次 harness 評分（4 賽道 × 學生＋shield／學生單獨 × 標準加 K=10／耐打）、每條另 3 次診斷重播（3 次中有 1 次是 R-B4 的重播），以及直接在 suzuka、budapest 上用 PPO 訓練：練 1、3、10、30 圈，各點都做 harness 評分，共 16 次；另一次事後的獨立訓練練到 300 圈，只做行程內評估（`reports/student/rg_v2.md` 第 26、27、93、108、112 行）。依同檔第 91 行，這兩條因此已不是乾淨的 zero-shot 賽道。V-w8 這一代是在這些結果進版本庫之後才設計的：`reports/student/rg_v2.md` 於 2026-10-15 進版本庫（`66d074f8`），V-w8 實驗在 2026-10-19（`e68402c1`）（2026-11-19 修正）。

---

## 4. 排除了哪些路線及證據強度

通用限制：除註明者外，都是單 seed 或 2 seed，val4 兼作選檢查點（偏樂觀），種子雜訊 0–2 條（單獨模式其實是 0–1 條，2 條只出現在加 shield 的 unseen9；這是 R10a 3 顆種子的範圍，不是標準差，見第 99 行）（2026-11-19 修正）。「排除」只指排除大效應。

| 路線 | 做了什麼 | 結論 | 統計力限制 |
|---|---|---|---|
| R10b 訓練預算 ×3 | V-w8 設定，BC 9000／DAgger 6000，seed 0 | **持平**：val4 2/4、unseen9 0/9、平均差距 6.8%；加 shield 後 unseen9 4/9 反而低於 V-w8（6–8）。訓練時間約 3.5 倍 | 1 seed；加的是 episode 不是賽道數，不能推到賽道多樣性 |
| R10c 模型 3×512 | 預算不變，seed 0 | 事前判準觸發「進步」（val4 3/4），**白方審查後改標「未確認」**：單一條件、單 seed、val4 兼選檢查點，有效格平均差距 8.9% 反而比 V-w8 差。作者決定不補 seed | 1 seed，多一格（silverstone）；權重與 config 不在磁碟也不在 git，「3×512、seed 0」只剩報告自述，git 內只有 `eval_r10c.json`、`tables_r10c.json`（`reports/summary/experiments_index.md` 第 134 行）（2026-11-19 修正） |
| R2 熱啟動老師 | 小模型／最近鄰猜起點，IPOPT 仍解到收斂，30 條 | **照事前判準不合格**：單條合格 12/30、10/30（要求 ≥27）。60 件全收斂且合法，速度達標（牆鐘約為從頭鏈 21%／36%，迭代 16%／28%）。失敗全卡在路線差 ≤10 cm | 判準比重現性還嚴（從頭重跑自己對記錄值就差 85.7 cm），牆鐘受同機干擾。未替換任何老師；若要換用新指標必須另開事前定；原始輸出已隨工作樹移除，也不在 git，數字只剩報告自述（`reports/summary/experiments_index.md` 第 133 行）（2026-11-19 修正） |
| D1 shield 介入診斷 | V-w8 seed 0 兩個檢查點，48 個 run 追蹤出軌前偏差 | 原判「0 漂移、突發為主」。**紅方審查更正**：這是分類門檻造成，換絕對門檻 0.5 m 後，7 個位置中漸進 3–4、突發 1–2。可確定的：出軌全在慢彎及其前後；訓練過的賽道也出軌；橫向先偏、縱向沒有先偏；出軌前 8/10 比計畫慢 | 單 seed，10 次出軌只有 7 個獨立位置；vx_below_5 未覆蓋；慢彎與慢彎容錯小混淆；逐步原始紀錄已隨工作樹移除，git 內只剩分析檔 `studies/rg2_diag/run/d1_analysis.json`、`d1_reanalysis.json`（`reports/summary/experiments_index.md` 第 139 行）（2026-11-19 修正） |
| D2 賽道數消融 | 輔助賽道 60／120／234，各 2 seed | **沒有證據顯示賽道數有效**（分數 2.0／3.0／2.0）。只排除大效應 | unseen9 恆約 0/9，無鑑別力；條數與每條深度綁定；輔助賽道本是同分布（生成／OSM），**不能據此否定 R15**（新來源或新分布） |
| E0 動作飽和 | 24 個 run 記錄指令，7 個出軌位置 | 判「飽和不是主因」：0/7 達標（出軌前 150 m 內命中上下限比例都 <20%） | 單 seed，沒查速率限制；sakhir 一處 13% 轉向飽和；逐步原始紀錄已隨工作樹移除，git 內只剩 `studies/rg2_diag/run/e0_analysis.json`（`reports/summary/experiments_index.md` 第 139 行）（2026-11-19 修正） |
| E1 只練 teacher8 | teacher8 占 100% 回合，2 seed | 形式判定「訓練賽道都學不好」：teacher8 單獨 6、5（平均 5.5，門檻 7.5）。**但訓練損失（0.0015）遠低於 V-w8（0.0055）→ 推論為閉環誤差累積，不是擬合不足**（未直接驗證）。兩者的訓練資料不同：E1 只有 teacher8（含鏡像 16 條），V-w8 另有 234 條輔助賽道；V-w8 自己 9 筆 `loss_last` 從 0.00159 升到 0.00548（`studies/rg2_eval/run/v_w8/train_log.jsonl`），所以損失高低不能直接當擬合程度比。E1 沒有改模型大小，不能說容量不是問題（`reports/follow-up-experiments/compute_e1_overfit.md` 第 22 行）（2026-11-19 修正） | 2 seed；同時拿掉輔助賽道並提高份額；原始輸出已隨工作樹移除，0.0015 只剩報告自述，git 內的 `e1_table.json` 沒有損失值（`reports/summary/experiments_index.md` 第 136 行）（2026-11-19 修正） |
| E2 慢彎損失加權 ×3 | 慢彎及前後 60 m 損失 ×3，2 seed | **無效**：(val4＋teacher8) 單獨平均 8.0 對 V-w8 的 8.0（需 +2） | 加權區域占近半圈，權重被稀釋；更大權重或只加權慢彎本體未試；2 seed 解析度約 ±2；原始輸出已隨工作樹移除，git 內只剩表檔 `e2_table.json`（`reports/summary/experiments_index.md` 第 137 行）（2026-11-19 修正） |

早期（R-G 與 R-G2）還排除：加輔助賽道本身不改善泛化（FT8 預訓練＋微調只讓訓練賽道變好；生成賽道與 OSM 賽道看不出差別）；254 條重訓與急彎加權（V254、V254-hp）持平或退步，但後者與 V254 的 teacher8 份額不同，消融有混淆。

---

## 5. 驗證組與測試組落差的解讀

事實：V-w8 單獨在 val4 為 2/4，在 unseen9 為 0/9，在測試組為 0/4（逐條結論見 3.3）。但這三個數不是同一種量測：val4、unseen9 是行程內量測，測試組是正式 harness 評分；有效數不依 B 判定，B 不同（驗證組 v2.1、測試組 B4 為 v2.0，見第 90 行）只影響差距。R-G 曾在驗證賽道 ims 上記錄行程內與 harness 一致（`reports/student/rg_v2.md` 第 81 行），四條測試賽道的診斷重播 lap2 也與 harness 逐位相同（同檔第 112 行），V-w8 這個學生沒有做過行程內對 harness 的對照，所以下面把三者並列時都要帶著這個限定（2026-11-19 修正）。

- 推論 1：**測試組 0/4 與已知的泛化失敗方向一致，不算意外**（推論；量測口徑不同，見第 145 行，也不排除其他解釋）（2026-11-19 修正）。 學生單獨在沒有老師計畫、未進訓練回合、也沒被用來選檢查點的賽道上（unseen9；定義與出處見 3.2）一直是 0/9；val4 的 2/4 是被挑出來的，偏樂觀。在 teacher8 這種訓練過的賽道上單獨也只有 6/8。
- 推論 2：驗證到測試的落差有一部分是**選擇效應**（val4 用於挑檢查點；V-w8 的設計是看過 val4 結果後做的，包括提高 teacher8 份額；也是在 R-G 的測試組成績進版本庫之後做的，見第 120 行），另一部分是**對無老師計畫、未進訓練回合的賽道的泛化**（unseen9 的定義與出處見 3.2 表）。這兩者無法用現有資料拆開（2026-11-19 修正）。
- 推論 3：失敗機制與 E1／D1 吻合（E1、D1 的機制本身是推論、單或 2 seed，見第 133、136 行）：閉環誤差累積加上慢彎局部能力不足，shield 備援才讓學生看起來能開（加 shield 後驗證組幾乎全有效）。測試組四條失敗原因是 vx_below_5 與 off_track 兩種，與驗證組相同；樣本只有 4 條，不足以分辨哪一種更主要（2026-11-19 修正）。
- 限制：測試組只量了學生單獨 seed 0 一次，沒有 shield 模式，沒有第二顆種子，**無法說明 shield 在測試組的表現**；本報告也不引用更早階段的任何測試組數字。

---

## 6. 未來工作（建議優先序）

每項列「事前判準檔」與「完成條件」；完成條件是建議，開跑前要作者核可，並先 commit 判準。

1. **R11／DAgger 耐干擾：shield 內 PPO（含 KL 錨點）或提高 DAgger 耐干擾（雜訊注入）。** E0、E1、E2 都沒指向便宜的修法；R11 是唯一未測的不同旋鈕，直接針對失敗狀態給回饋。設計草稿在 `report/proposals/r11_design_draft.md`（原在 compute 分支，現已在 main（2026-11-19 更新）；草稿，不是判準）。R-G 時期的 PPO 微調曾失敗，風險要寫進判準。
   - 事前判準檔：**待寫**（10-21 發現缺口，至今未補）。
   - 完成條件：判準 commit 後多 seed 跑完，val4 與 teacher8 的單獨有效數對 V-w8 的差超出種子雜訊（>2 條；門檻沿用 `report/compute_progress.md` 第 63 行的保守讀法，比 R10a 的「≥2 條且三顆同向」嚴一格，見第 99 行），或明確判定持平（2026-11-19 修正）。
2. **R15：賽道生成模型。** D2 只排除同分布 60→234 的大效應，沒有排除新分布。排在 R11 之後（作者 10-23 決定）。
   - 事前判準檔：**待寫**。
   - 完成條件：新分布賽道訓練後，val4 單獨有效數超出種子雜訊，或判定持平；用的比較基準與種子數寫在判準裡。
3. **v3 凍結後事項**：作者簽核 P9 並產生 `RULER_V3.sha256`（已完成，2026-11-04）；同步 `docs/v3_thresholds.json` 的 T-9 與 `docs/V3_S0.sha256`（已完成，`7ab67503`）；在最終樹重跑 531 格與兩組變異集（尚無有效結果，腳本在 `57f78f5d` 重新登錄，smoke 未跑）；重測 `TOL-S-*`（含在重跑腳本的 wall 階段，只在主機負載低時量）；決定是否改寫 v3-impl 歷史（尚未決定；v3-impl 已合併進 main 並推到私有遠端，歷史未改寫）（2026-11-19 更新）。之後才談結構效應階梯與 Phase 1′（重新校準，尚未獲作者核可）；高程與寬度進入尺之後，才有可能重新評估目標 (b)。
   - 事前判準檔：凍結步驟依 `reports/ruler-v3/v3_p8_report.md` §8(b)（原在 v3-impl 分支，現已在 main）；最終重跑判準 `reports/ruler-v3/v3_p9_final_criteria.md`（`57f78f5d` 登錄）（2026-11-19 更新）；結構效應階梯與 Phase 1′：**待寫**。
   - 完成條件：`RULER_V3.sha256` 已產生（已達成，2026-11-04）、最終樹 531 格全綠且兩組變異集全被殺（或存活者已論證）（後者尚未達成）（2026-11-19 更新）。
4. **舊三項（作者尚未裁示）**：20 條只出界 0.1–5.7 mm 的老師計畫要不要加邊距重解（照規則重試只做一次，已放棄）；D-9 的 200 是否為硬上限；R-G 的 116 次（val_used）怎麼算。
   - 事前判準檔：**待寫**（先要作者裁示）。
   - 完成條件：作者對三項各給明確裁示並記入決定檔。
5. **R2b（改用貼近用途的指標重評熱啟動）**：作者 10-24 決定先不跑。
   - 事前判準檔：`report/proposals/r2b_criteria_draft.md`（草稿，原在 compute 分支，現已在 main，尚未定案（2026-11-19 更新））。
   - 完成條件：作者決定要跑後，判準定案並 commit，跑完照判準判定。
6. **整理**：main 工作目錄內有未追蹤的 `results_v2` 舊輸出（`colab/`、`final_r9/`、`final_r9b/`、`studies/` 等）與 `report/proposals/vehicle_fidelity.md`，待整理或決定歸檔。這些舊輸出已於 2026-11-19 以 commit `6debf7e8` 納入 git 追蹤（連同 `PROGRESS.md` 共 385 個檔），`report/proposals/vehicle_fidelity.md` 也在追蹤內，`git status` 乾淨；是否還要整理歸檔由作者決定（2026-11-19 更新）。
   - 事前判準檔：**待寫**（不需實驗判準，只需歸檔清單）。
   - 完成條件：`git status` 在 main 沒有未追蹤的舊輸出（2026-11-19 已滿足，但是因為舊輸出已納入追蹤，不是歸檔移走）（2026-11-19 更新）。

---

## 7. 流程與誠信紀錄

- **事前登錄**：除 fidelity 的校準集縮減與選型規則（事前未規定，事後經作者接受）外，各實驗（R10a/b/c、R2、D1、D2、E0–E2、P8、最終測試組評測）的判準皆在跑之前 commit。結果出來後沒有放寬判準。時序證據有限度：有幾處判準 commit 只比執行或結果早幾秒到幾分鐘（測試組登錄 `e8b59244` 09:51:00，harness 啟動 09:51:04，見 `reports/final-test/leaderboard_generalist.json` 的 `generated_utc`；E0 判準 `f0615517` 21:17:26，結果 `232222da` 21:18:17；D1 判準 `071a963a` 13:45:23，結果 `bd393c22` 13:49:50），只能證明判準 commit 早於結果 commit；這些時間戳是本機 git 紀錄，2026-11-19 第一次推到私有遠端之前沒有外部見證。P8 判準另在檔尾追加過勘誤（見第 65 行）（2026-11-19 修正）。
- **不放寬判準**：R2 雖然 60 件全收斂、速度達標，仍照路線差判準判不合格；T-9 於 austin 試跑失敗、換用 zandvoort 之後修訂（2026-10-24，P8 開跑前登錄），方向是收緊（改為兩條 A 級賽道都須通過）而非放寬，這是**試跑失敗之後**的修訂，請知悉；R10c 的「進步」經審查降級為「未確認」，沒有被當成成果引用。
- **測試組隔離**：撰寫時測試組資料未進遠端機器或雲端；2026-11-19 起，依專案擁有者的指示，repo 全部內容已推到私有遠端，包括 `data_v2/tracks/` 的四條測試賽道資料與測試結果報告（2026-11-19 修正）；但 v3-impl 分支歷史含測試組數值（F5，見下），該分支（撰寫時）未合併、無 remote，是否改寫歷史待作者決定（2026-11-19 更新：v3-impl 已合併進 main，所有分支已推到私有遠端，含 v3-impl 歷史中的測試組數值；歷史未改寫，是否改寫仍待決定；`data_v3/tracks/` 四條測試賽道資料不在 git 內，依 `data_v3/.gitignore`）。10-30 的官方模式評測是 V-w8 的唯一一次測試組評測，授權、檢查點、判準都是事前寫定；測試組不是全新留存（見 3.3）。
- **審查更正**：fidelity 的記憶體聲明、樣本內中位數、選型規則偏離協定、縮減未核可，都在審查後寫進報告；D1 的「0 漂移」被紅方推翻後在報告頂端加註；D2 報告的 shield 欄位勘誤。
- **事故 1：fidelity 記憶體。** 校準鏈沒有包 `MemoryMax`，worker 預設 6 超過上限 4；核心日誌有兩次全域 OOM（10-15 23:28、10-16 09:52），歸因未證實但很可能有份。已修腳本，錯誤聲明已撤回。
- **事故 2：R2 恢復腳本誤刪（10-23）。** `run_r2_resume.sh` 的 awk 鍵對不上，66 件全被當成未完成，`rm -rf` 刪掉 55 件已完成結果（約 3 小時 4 worker，無法復原）。修正：鍵改正、刪除前印清單、超過一半就中止、完成紀錄改寫新檔，測試三種情況後整批重跑；之後另有一次來源不明的外部 SIGTERM，改用不刪檔的續跑腳本。
- **事故 3：10-30 測試組 run 檔誤 commit。** 第一次提交 `f3831769` 帶入了 `results_v2/runs/` 下的測試組逐次 stderr 日誌，已在合併前以 `e84eb921` 取代，後者只含結論層級檔案（git 已驗證 e84eb921 無 run 檔；`f3831769` 只在本機 reflog，撰寫時無 remote（2026-11-19 查：現有私有遠端，`f3831769` 不在 main，也不在任何本機或遠端分支，仍**不得合併或推送**；2026-11-19 更新）；`test_eval.done` 標記檔原記的 f3831769 已由 e84eb921 取代，run 檔只移出 runs/logs，結論檔未改）。
- **v3 修正輪的洩漏發現（F5）**：8 個變異 raw log（`results_v3/mutation_v2set_local/raw/` 下）與 v3 的逐賽道自檢值含測試組數值，已移出 git 追蹤（`git rm --cached`，檔留磁碟，路徑加進共用 `.git/info/exclude`）。**這些內容仍在 v3-impl 分支的歷史中**（撰寫時該分支無 remote、未合併；現已合併進 main 並推到私有遠端，歷史未改寫（2026-11-19 更新））；是否改寫歷史由作者決定。本報告不引用這些數值。
- 本機規則落實情況：重工作多數有 12G 上限與 4 workers；E1 在收到 GPU 建議前已在 CPU 跑完，E2 為與 V-w8 可比刻意留在 CPU，兩者都有記錄。

---

## 8. 附錄：索引

### 8.1 分支與關鍵 commit

| 分支 | 狀態 | 關鍵 commit |
|---|---|---|
| main | 撰寫時 `99da4197`（devlog 10-25；本報告為其後的 commit）；2026-11-19 為 `094c4260`（合併 v3-impl）（2026-11-19 更新） | `26da493d` 合併 ruler-v2.1（凍結）；`c6295957` 凍結紀錄 |
| compute | 撰寫時未合併；**2026-11-03 已合併進 main**（`8cea60e6`），HEAD `e84eb921`，工作樹已移除（2026-11-19 更新） | `e8b59244` 測試組事前登錄；`e84eb921` 最終量測；`fd449cc4` E2；`9cf42c7f` E1；`232222da` E0；`f0615517` E 判準；`d0d5f666` D1 重分析；`941ab8e8` D2；`bd393c22` D1；`9a807538` R10c；`f743efc4` R10b；`61b3dbcd` R2；`34582534` R2 腳本修正；`46486efc` R10a |
| v3-impl | 撰寫時未合併；**2026-11-19 已合併進 main**（`094c4260`）。撰寫時 HEAD `dc150433`（P8 與修正輪完成，測試組數值已移出追蹤），現為 `57f78f5d`（凍結 `0d448d16`，重跑腳本登錄）；工作樹 `worktrees/v3-impl` 已於 2026-11-19 合併後移除，重跑前要先重建（2026-11-19 更新） | `873b1aec` P8 判準；`6e0c57c2` P7 silverstone；`2577e72f` P7 zandvoort；`eea07564` addendum3；`64c36e41` T-9 修訂；`c8a326c3` 測試修正；`75b7ec41` P0 |
| fidelity | 撰寫時未合併；**2026-11-03 已合併進 main**（`9026c391`），HEAD `54322cf5`，工作樹已移除（2026-11-19 更新） | `12009df7` Phase 1 報告；`1fb84090` K3 |
| rg2-w8、rg2-retry2、rg2-254 | 10-20 已合併進 main；另 rg2-teacher、rg2-train、rg2-retry 於 2026-11-19 以「以 main 為準」的方式合併（`3a1c0bb4`、`5ee736a7`、`5a33e308`，檔案樹不變）（2026-11-19 更新） | V-w8、20 條重試老師、254 條訓練 |
| 不得合併 | commit `f3831769`（reflog 內） | 含測試組 run 檔 |

### 8.2 檔案路徑（相對於各分支根目錄；2026-11-19 起所有分支都已合併進 main，這些檔案都在 main 的同一路徑下（2026-11-19 更新））

- 尺 v2：`report/freeze_record_v2.txt`、`docs/SDD_v2.md`、`RULER_V2.sha256`、`scripts/check_ruler_v2.sh`、`reports/ruler-v2/mutation_v2_1.md`、`reports/ruler-v2/lap2_equiv_v2_1.md`
- 擬真度（branch fidelity）：`reports/realism/phase1.md`、`phase1_k3.json`、`phase1_loo.json`、`PHASE1_FROZEN.sha256`（`RESUME.md` 已過時）
- v3（branch v3-impl）：`docs/sdd_v3_draft.md`、`report/v3_progress.md`、`reports/ruler-v3/v3_p8_criteria.md`、`report/v3_suite_triage.md`、`docs/v3_thresholds.json`、`results_v3/p8/`
- 學生（branch compute）：`report/compute_progress.md`、`compute_r10a.md`、`compute_r10b.md`、`compute_r10c.md`、`compute_r2.md`、`compute_d1_shield.md`、`compute_d1_reanalysis.md`、`compute_d2_tracks.md`、`compute_e_cheap_criteria.md`、`compute_e0_saturation.md`、`compute_e1_overfit.md`、`compute_e2_slowweight.md`、`report/proposals/r11_design_draft.md`、`r2b_criteria_draft.md`
- 學生（main）：`reports/student/rg2_v2.md`、`rg2_addendum_w8.md`、`rg2_addendum_254.md`、`report/devlog/`
- 測試組（原在 branch compute、僅本地；現在 main，已推到私有遠端（2026-11-19 更新））：`reports/final-test/test_eval_final_prereg.md`、`reports/final-test/test_eval_final.md`；`results_v2/runs/` 下的原始 log 不在 git 追蹤內；原「不上傳雲端」的限制見第 3 行的更新

---

## 9. 修訂紀錄（2026-11-19）

這份報告原寫於 2026-10-30。2026-11-19 只更新「現況」句子：每處都在原行內改字並標「2026-11-19 更新」，沒有插入或刪除任何一行，原有行號不變；本節是唯一新增的內容（指第一次修訂；同日第二次修訂在檔尾另加第 10 節）（2026-11-19 修正）。更新前的原文見 git 歷史。

### 9.1 更新了哪幾行

- 第 3 行：「不得上傳雲端」已不適用（公開版本可公開測試組結果；全部內容已推到私有遠端）。
- 第 4 行：資料來源的分支與工作樹狀態。
- 第 15 行：尺 v3 由「未凍結」改為已凍結（2026-11-04，`a43491db…`，`0d448d16`）。
- 第 19 行：一句話總結中 v3 的狀態。
- 第 29 行：SDD v2 檔頭寫的版本字樣。
- 第 59 行：`docs/v3_thresholds.json` 的 T-9 已在 `7ab67503` 同步。
- 第 65 行：P8 報告現在在 main。
- 第 75 行：v3 狀態、最終重跑的現況、不再要求整段安靜時段、531 格等數字屬於凍結前樹。
- 第 158 行、第 171 行：草稿檔位置（compute 已合併，現在 main）。
- 第 164、165、166 行：v3 凍結後事項哪些已完成、哪些待做。
- 第 173、175 行：main 上舊輸出已納入追蹤，`git status` 乾淨。
- 第 183、187、188 行：v3-impl 已合併、已有私有遠端，歷史未改寫；`f3831769` 仍不在任何分支。
- 第 199 到 203 行：分支狀態表。
- 第 206、213 行：檔案路徑的位置說明，測試組檔案的上傳限制。

### 9.2 現況摘要（2026-11-19）

- 所有分支都已合併進 main。compute 與 fidelity 於 2026-11-03 合併（`8cea60e6`、`9026c391`）。2026-11-19 合併 rg2-teacher（`3a1c0bb4`）、rg2-train（`5ee736a7`）、rg2-retry（`5a33e308`），這三個以「以 main 為準」的方式合併，檔案樹沒有改變；v3-impl 於 `094c4260` 合併，真的把 v3 的檔案帶進 main。
- v3-impl 的合併是專案擁有者 2026-11-19 的指示，發生在「最終重跑有效」之前，和先前「重跑有效後才合併」的計畫不同。合併沒有增加任何證據。
- 三把尺：v1 `aa6403fe…`（2026-10-01 凍結）、v2.1 `8e99db80…`（2026-10-10 凍結）、v3 `a43491db5d2bc9787e7ea6765960702b27a29834d7a7de009a7593ef22bdbe9a`（2026-11-04 簽核並凍結，凍結 commit `0d448d16`）。2026-11-19 在 main 上用 `scripts/check_ruler.sh`、`scripts/check_ruler_v2.sh`、`scripts/check_ruler_v3.sh` 檢查，三把都是 RULER OK。
- v3 最終重跑還沒有有效結果：2026-11-04 那次在高負載下自行中止；2026-11-05 那次無效（已查到的原因在執行腳本與帳號設定，另有兩項失敗原因未定）；重跑腳本在 `57f78f5d` 重新登錄，smoke 階段還沒跑過（細節見 `PROGRESS.md` 2026-11-04 到 11-06 紀錄）。
- v3 的四條測試賽道資料（`data_v3/tracks/{suzuka,monza,spa,budapest}/`，共 32 個檔）依 `data_v3/.gitignore` 的設計永不進 git，只有 `data_v3/PROTECTED.sha256` 被追蹤。少了這 32 個檔，`scripts/check_ruler_v3.sh` 會回報 RULER MODIFIED（missing）。目前它們在本機磁碟上，另有一份備份在獨立的私有 repo。
- 完整性雜湊包含檔案模式 0664，git 不保存這個模式。在 umask 022 的環境 clone 後，檢查會判為 RULER MODIFIED；clone 前要先 `umask 0002`。
- 專案現在有一個私有遠端（origin）。專案擁有者 2026-11-04 決定公開版本可以公開完整的測試組結果，2026-11-19 指示把全部內容推到私有遠端。
- 工作樹：compute 與 fidelity 的工作樹已移除，`worktrees/v3-impl` 也在合併後移除；重跑腳本登錄的進入點在那個路徑，重跑前要先重建工作樹並放回四條測試賽道資料（步驟見 `PROGRESS.md` 最上面）。compute 工作樹移除時，裡面沒進 git 的原始輸出也一起消失：`reports/follow-up-experiments/compute_r2.md` 第 3 行指向的 `.scratch/r2/`，以及幾份報告提到的 `.scratch/rg2/`，現在都不存在。
- 測試組另兩顆 seed 沒評，第 150 行已寫，這次沒有再補。

### 9.3 已知問題（已於同日第二次修訂處理，見第 10 節）（2026-11-19 修正）

2026-11-18 做過一次全專案掃描與論文事實核對，指出本報告有幾處口徑與措辭問題，例如：驗證組與測試組的「有效」是兩種不同的量測、「稀釋造成」比子報告的說法強、種子雜訊的說法與 R10a 不同。這些問題已記錄（見 `PROGRESS.md` 2026-11-18 紀錄），第一次修訂沒有處理；已於同日第二次修訂在原行內處理，沒有改結論方向，見第 10 節（2026-11-19 修正）。

### 9.4 範圍

第一次修訂只更新現況，沒有改任何實驗結果、數字或結論；第二次修訂也沒有改數字與結論方向，見第 10 節（2026-11-19 修正）。

---

## 10. 第二次修訂（2026-11-19）：口徑與措辭

依據：2026-11-18 的查核報告 `report/audit_20261118/03_claims.md` 第二節（H2、H3、M1 到 M8、L1 到 L5、L7）與 `report/audit_20261118/04_paper_facts.md` 第 1 節第 3、4、6、9、12、17、23 條，另參考 `reports/summary/rulers_summary.md` 第 3、4 節。查核報告不是定論，每一條都回到它引用的原始檔確認後才改。

做法：只在原行內改字，句末標「2026-11-19 修正」；沒有插入或刪除任何一行，第 1 到 256 行的行號不變。沒有改任何實驗數字、雜湊、日期，沒有改結論方向：目標 (a) 未達成、目標 (b) 未驗證、各實驗的判定都照舊。只收斂語氣、補限定、補揭露。我自己重算的數字都寫出算法。

### 10.1 逐條改了什麼

1. **H2，驗證組與測試組是兩種量測**（第 16、90、145 行）：寫明驗證組的「有效」是行程內量測（`studies/rg2_eval/eval_students.py` 第 1 到 3 行「NOT a harness score」），B 是 v2.1 尺評的驗證組 B（`data_aux/val_B/ims.json` 的 `ruler` 欄為 v2.1 8e99db80）；測試組是正式 harness，B4 是 v2.0 尺評的（`results_v2/studies/B_study/r_b4/score_lines.txt` 第 1 行 `RULER2 sha256=4bbc1e357d61`；`reports/ruler-v2/equiv_v20_v21_8e99db80.md` §B）。寫明 V-w8 沒有做過行程內對 harness 的對照；R-G 在驗證賽道 ims 上記過一致（`reports/student/rg_v2.md` 第 81 行），四條測試賽道的診斷重播 lap2 也與 harness 逐位相同（同檔第 112 行）。第 85 行補「行程內、對驗證組的 B」。
2. **H3，「只評一次」的範圍**（第 16、104、107、119、120、148 行）：1/3 依方法名稱計數（`harness_v2/evallog.py` 第 12 行；`docs/SDD_v2.md` 第 1317 行）。R-G 先前在同四條上的用量，從 `reports/student/rg_v2.md` 第 26、112 行確認：zero-shot 16 次 harness 評分、每條 3 次診斷重播、suzuka 與 budapest 上 fine-tune 後再 16 次 harness 評分。時間順序用 git 佐證：`reports/student/rg_v2.md` 2026-10-15 進版本庫（`66d074f8`），V-w8 實驗 2026-10-19（`e68402c1`）。V-w8 沒有經過 `train_audited`（`reports/final-test/test_eval_final.md` 第 11 行；榜單 `status = unaudited`、`isolation_train` 為空）。另補輔助賽道篩選用過對測試組的最大 NCC（`reports/student/rg2_tracks.md` 第 145、149 行），以及評測不是在專用主機上跑（`reports/student/rg_v2.md` 第 131 行；`reports/final-test/test_eval_final.md` 第 8 行）。
3. **M1，測試組失敗位置**（第 110 到 115、117 行）：位置取自 `reports/final-test/test_eval_final.md` 第 19 到 22 行；「第 1 圈」的判斷依據是失敗時刻 t 都小於一圈（suzuka 67.4 s、monza 20.3 s、budapest 67.3 s，B4 圈速 113.6 到 129.1 s），spa 該表直接寫「第 1 圈已完成，第 2 圈出界」。suzuka K=10 有 4/10 有效（同檔第 19、26 行）。賽道格補上 public／fresh（同檔第 19 到 22 行）。沒有寫出界邊距的毫米數，原因見 10.2。原文「擾動 K=10 等逐項細節……不在此引用」一句已刪除，依據是第 3 行所記 2026-11-04 的公開決定。
4. **M2，驗證組用量與「最好格」**（第 16、90、97 行）：累計次數是我重數的：`git ls-files` 下 19 份 `summary.json`（`studies/rg2_eval/run/v_*/` 15 份、`studies/rg2_diag/run/summary_d2_*` 4 份），每份 `val_evals` 9、`val_runs` 108；加上 `reports/follow-up-experiments/compute_r10c.md` 第 6 行的 R10c 1 次，以及 `reports/follow-up-experiments/compute_e1_overfit.md` 第 5 行、`reports/follow-up-experiments/compute_e_cheap_criteria.md` 第 26 行所說用 val4 選檢查點的 E1、E2 各 2 次，共 24 次訓練；24×9＝216 次選型評估、24×108＝2592 次單次跑。E1、E2 每次 9 次是假設（推論），所以嚴格的下限只算 git 內 19 份加 R10c，20×9＝180 次、20×108＝2160 次。D2 的 234 條兩格沿用 V-w8 s0、s1（`reports/follow-up-experiments/compute_d2_tracks.md` 第 8 行），沒有重複算。第 97 行「最好格 ims」改成「ims 格，事後挑出」，並補全部有效格（`reports/follow-up-experiments/compute_r10a.md` 第 27 到 29 行）：seed 0 的最好格其實是 norisring +6.8%。第 16 行「最好只有 2/4」與第 131 行 R10c 3/4、D2 120 條 seed 1 的 3/4（`reports/follow-up-experiments/compute_d2_tracks.md` 第 16 行）不一致，改成「V-w8 三顆都是 2/4」，並註明另兩格 3/4 都沒有被判定為進步。
5. **M3，種子雜訊**（第 99、126、160 行）：照 `reports/follow-up-experiments/compute_r10a.md` 第 39 到 49 行改寫，寫明是 3 顆的範圍、不是標準差，單獨與加 shield 分開講。結案原用的「差 ≤2 條不算效果」「>2 條」保留，但標明是沿用 `report/compute_progress.md` 第 63 行的保守門檻，比 R10a 第 48 行的讀法嚴一格。`reports/summary/rulers_summary.md` 第 3 節與第 4 節第 1、2 條是同一整理。
6. **M4，事前登錄的時序證據**（第 65、181 行）：時間戳由 `git show -s --date=iso` 查得：`e8b59244` 09:51:00 對 `generated_utc` 01:51:04Z（即 09:51:04 +0800）；`f0615517` 21:17:26 對 `232222da` 21:18:17；`071a963a` 13:45:23 對 `bd393c22` 13:49:50。P8 判準 `873b1aec` 之後 `8cddbdde` 在檔尾加了 6 行（`git show --numstat`：6 增 0 刪）。遠端第一次推送是 2026-11-19 13:49（`git reflog refs/remotes/origin/main`）。
7. **M5，v3 的 B 級賽道就是 suzuka**（第 58、71、73 行）：`report/v3_progress.md` 第 49 行「測試組 suzuka | B」、第 54 行合計、第 264 行；`reports/ruler-v3/v3_p8_report.md` 第 79、85 行。
8. **M6，稀釋與 E1**（第 86、136、147 行）：第 86 行「是稀釋造成」改成「與稀釋一致」，帶上 `reports/student/rg2_addendum_w8.md` 第 7、55 到 56 行、`reports/follow-up-experiments/compute_r10a.md` 第 39 行，並註明 `reports/student/rg2_v2.md` 第 183 行的「分不開」寫於 V-w8 之前；同時把 2.9%（步數，`report/devlog/2026-10-19.md` 第 30 行）與回合份額 3.3%（`reports/student/rg2_addendum_w8.md` 第 9 行）分開（04 第 3 條）。第 136 行補「兩者的訓練資料不同」與 E1 自己的「不能說容量不是問題」（`reports/follow-up-experiments/compute_e1_overfit.md` 第 22 行；04 第 4 條）；V-w8 的損失序列由 `studies/rg2_eval/run/v_w8/train_log.jsonl` 讀出。第 147 行只收斂語氣。
9. **M7，原始輸出已移除**（第 131、132、133、135、136、137 行）：逐項依 `reports/summary/experiments_index.md`「缺口」一節第 133 到 139 行，並用 `ls studies/rg2_diag/run/` 與 `git ls-files studies/rg2_eval/run` 確認哪些還在 git：R2 什麼都沒留；R10c 只有 `eval_r10c.json`、`tables_r10c.json`；D1 有 `d1_analysis.json`、`d1_reanalysis.json`；E0 有 `e0_analysis.json`；E1 只有 `e1_table.json`，裡面沒有損失值；E2 只有 `e2_table.json`。
10. **M8，v2.1 的 530/530 與 25/25**（第 14、28、30 行）：`report/freeze_record_v2.txt` 第 7 行（凍結樹第一次 525 過、5 失敗）、`reports/ruler-v2/pytest_v2_1.md` 第 20 行（候選樹 526 過、4 失敗，9 格以 <user> 重跑）；25/25 的證據在候選 `5331fe35…` 上，最終雜湊上直接比對的只有 4 條（`reports/ruler-v2/equiv_v20_v21_8e99db80.md` §A、§B；`reports/ruler-v2/lap2_equiv_v2_1.md` 第 3 行）。
11. **L 類**：
    - L1（第 43、44 行）：7.87 pp 是對數殘差，K1 有 4.20 pp 與 4.29% 兩種（`reports/realism/phase1.md` 第 14、27 行）；8.20% 是我重算的，算法寫在第 44 行（04 第 17 條）。
    - L2（第 17、38、50 行）：兩個「凍結」不同義（`reports/realism/phase1.md` 第 5 行；commit `66318c82` 訊息「parameters frozen (before holdout)」）；分組重新封存一次，依 `git log -- report/fidelity/calibration_split.json`（`6b1bc2f4` 22:59、`b53ebbd7` 23:08）。
    - L3（第 102 行）：20% 是 11 組學生的合計（`reports/follow-up-experiments/compute_d1_reanalysis.md` 第 34 到 36 行）。
    - L4（第 69、85、107、112 到 115、117、118 行）：public／fresh 與 v1 調參（`reports/student/rg_v2.md` 第 118 行；04 第 12 條）、非專用主機、`audit_coverage` 第 (7) 項（`reports/final-test/leaderboard_generalist.json`）、遠端機器刪了 7 個測試（`reports/ruler-v3/v3_p8_report.md` 第 48 行）、R-G 的成績屬於學生＋shield（`reports/student/rg_v2.md` 第 122 行）。
    - L7（第 14 行）：加上「依各階段報告自述，本報告沒有逐階段彙整，只指 v2」，並指向 v3 的 RULER MODIFIED（`PROGRESS.md`「紀錄」區 2026-11-06 那一條；不寫行號，因為該檔新紀錄寫在上面，行號會漂移）。
12. **修訂紀錄本身**（第 219、250、252、256 行）：第 9 節原寫「本次沒有修」「唯一新增」，改成指向本節。

### 10.2 沒有採納或只部分採納的查核意見

- **M1 建議寫「2 條為 <4 mm 出界」**：不採納。`ruler_v2/sim.py` 第 110 到 111 行在第一次出界的那一步就回傳 OFF_TRACK，紀錄的邊距只是終止當下的值，不代表車離有效有多近。所以只寫位置，不寫毫米數，也不寫「差一點就有效」。
- **M6 提的「圈長」替代解釋**：不採納進正文。查核報告自己標為推論，unseen9 的圈長沒有分析，teacher8 在較長賽道上單獨有效又削弱這個解釋。第 147 行只寫「不排除其他解釋」。
- **M2 的 R-G 116 次與 D-9 的 200 次上限怎麼算**：沒有改。這是第 167 行列給作者裁示的事，我只補了累計下限。
- **M3 第 4 點（R10b／c 判準的 4.3% 取自看過的結果、平均只算有效格）**：本報告沒有直接引用那條判準，只在第 131 行引用 R10c 的結果，而 R10c 已降為「未確認」。不改，`reports/summary/rulers_summary.md` 第 4 節已記錄。
- **M4 第 2 點（E0 的 51 秒短於理論下限）**：不採納。`reports/follow-up-experiments/compute_e0_saturation.md` 第 27 行的「閉環 run 約 10 秒」讀不出是每個 run 還是總時間，無法判定。第 181 行只寫間隔。
- **L5（池化 Wilson 下界）**：本報告沒有引用 R_lo，不需要改。
- **L7 的逐階段核對**：我沒有執行完整性檢查腳本，無法逐階段核對，只把句子改成「依各階段報告自述」。
- **本節第一版的錯誤**：本節與前面各行的第一版經獨立審查（`report/audit_20261118/06_closure_fix_review.md`）後，修正了 4 處錯誤：第 99、160、272 行把「差 ≤2 條不算效果」說成結案自訂（實際出自 `report/compute_progress.md` 第 63 行，2026-10-24，commit `9a807538`）；第 120 行 R-G 的 fine-tune 用量寫錯又漏列；第 268 行（連帶第 145 行）說 R-G「只在 ims」記過一致；第 14 行引用了會漂移的 `PROGRESS.md` 行號。

### 10.3 本次的檢查

用 `python3 -B` 比對 `git show HEAD:reports/summary/closure_report.md` 與本檔：舊檔第 1 到 256 行在本檔仍在同一行號；新增內容只在第 256 行之後。

### 10.4 審查後的第二輪修正（2026-11-19）

本節第一版經獨立審查（`report/audit_20261118/06_closure_fix_review.md` 第一、二節），必改 4 條與建議 9 條我都回到來源確認過，全部成立，照審查的替換文字套用。第 1 到 256 行仍只在原行內改字。

- 第 99、160 行與第 272 行：「差 ≤2 條不算效果」的出處改為 `report/compute_progress.md` 第 63 行（`git log -L63,63` 最早一筆 `9a807538`，2026-10-24，早於結案）。
- 第 120 行：R-G 的 fine-tune 是練 1、3、10、30 圈各評一次，共 16 次 harness 評分；另有事後練到 300 圈的獨立訓練，只做行程內評估；3 次診斷重播中有 1 次是 R-B4；依 `reports/student/rg_v2.md` 第 91 行，suzuka、budapest 已不是乾淨的 zero-shot 賽道（同檔第 26、27、93、108、112 行）。
- 第 145 行與第 268 行：R-G 的行程內與 harness 一致，除了 ims（`reports/student/rg_v2.md` 第 81 行），四條測試賽道的診斷重播也逐位相同（同檔第 112 行）；有效數不依 B 判定（`ruler_v2/track.py` 第 544 到 546 行的時限只看賽道長度），B 不同只影響差距。
- 第 14 行：`PROGRESS.md` 改成指「紀錄」區 2026-11-06 那一條，不寫行號；「沒有彙整的逐階段紀錄」改成「本報告沒有逐階段彙整」。
- 第 90 行與第 271 行：嚴格下限改成 180 次選型評估（2160 次單次跑），216 次是假設 E1、E2 每次 9 次時的值。
- 第 86 行與第 275 行：稀釋的證據補上 `reports/student/rg2_addendum_w8.md` 第 7 行（V-w8 對 V-uni 只差份額）與 `reports/follow-up-experiments/compute_r10a.md` 第 39 行（V-w8 三顆都是 6/8），並註明 `reports/student/rg2_v2.md` 第 183 行寫於 V-w8 之前。
- 第 181 行：「沒有改判準」改成「沒有放寬判準」，因為 P8 的勘誤（`8cddbdde`）是在主輪之後追加的收緊（`reports/ruler-v3/v3_p8_criteria.md` 末段）。
- 第 38 行：補上作者對 melbourne 的裁示，原始分組是 9+3（`git show b53ebbd7:report/fidelity/calibration_split.json` 的 melbourne 欄；`git show 6b1bc2f4:report/fidelity/calibration_split.json` 的 calibration 有 9 條）。
- 第 270 行：記下第 117 行刪掉的原句與依據。
- 第 30 行：「候選樹」改成「凍結前的未凍結副本（同為 8e99db80）」（`reports/ruler-v2/pytest_v2_1.md` 第 17、20 行）。
- 第 149 行：補「E1、D1 的機制本身是推論、單或 2 seed」。
- 第 183 行：「測試組資料未進遠端機器或雲端」改成只對撰寫時成立；2026-11-19 起，依專案擁有者的指示，repo 全部內容已推到私有遠端，包括 `data_v2/tracks/` 的四條測試賽道資料（`git ls-tree -r origin/main -- data_v2/tracks/spa` 可見）與測試結果報告。
- 第 283 行：L7 那條改成不寫 `PROGRESS.md` 的行號。
- 另外，`reports/summary/rulers_summary.md` 第 4 節表格「結案報告的完成條件」那一列，出處同樣改為 `report/compute_progress.md` 第 63 行。

審查第六節列的其他句子（第 19、150 行，第 137 行與第 99、160 行的門檻口徑，第 147 行的「一直是 0/9」），這一輪沒有改，留給下一次修訂。
