# E 組便宜診斷：開跑前判準（2026-10-24 登錄，先 commit 才開跑；結果出來後不放寬）

目的：分清楚學生在慢彎出軌是 (a) 動作飽和、(b) 模型容量／訓練不足、還是 (c) 慢彎資料不夠。順序 E0 → E1 → E2。測試組（suzuka、monza、spa、budapest）不評、不讀、不列。不用 GPU。integrity 每個實驗結束必須印 `RULER OK 8e99db80fce92f7a0d92d81c6217a643e33469c7f1db383d4285687b285c7440`。

## E0 動作飽和
- 做法：V-w8 seed0 的 `policy_alone.npz`、`policy_shield.npz` 兩個檢查點，在 teacher8 ＋ val4（共 12 條）重跑 alone 閉環（同 D1 設定：`Simulator`、`eval_shield._Ctl`、不加 shield），先核對 24 個 run 的有效性與圈時和 `eval_w8.json` 完全一致（不一致就停）。額外記錄每個控制步的網路動作 a（夾在 [-1,1]、尚未經速率限制）、最終送出的指令 (delta, Fx) 與其上下限。
- 實作定義（事前訂）：
  - 「命中上下限」＝網路動作任一通道 |a_i| ≥ 0.98（轉向通道 a0、驅動／煞車通道 a1；a1 = +1 全油門、−1 全煞車）。這是**主指標**（照字面：任一通道、上或下限）。
  - 次要（不入判準，只供解讀）：(i) 只算轉向通道；(ii) 轉向或煞車（a1 ≤ −0.98，排除全油門）；(iii) 最終指令 |delta| 或 Fx 到達 SAFE×上限（≥0.999）。
  - 出軌事件＝12 條賽道 × 2 檢查點中所有 `valid=False` 的 alone run（原因不限，off_track 與 vx_below_5 都算），以出軌位置去重：同賽道、s_violation（對圈長取模）相距 ≤50 m 視為同一處（兩個檢查點重複算一處）。
  - 出軌前 150 m 飽和比例＝該 run 在 s ∈ [s_violation−150 m, s_violation] 的控制步中，命中上下限的步數比例（s_violation <150 m 時從 0 起算）。同一處有多個 run 時取各 run 比例的平均。
  - 全圈平均＝同一檢查點在全部 12 條賽道 alone run 的所有控制步的命中比例（含出軌前那段；同處多 run 時取各成員檢查點基線的平均）。
- 判準：「**飽和是主因**」＝ 出軌位置中**至少一半**滿足「出軌前 150 m 飽和比例 ≥ 3 × 全圈平均 **且** ≥ 20%」。否則判「飽和不是主因」。
- 事前已知的限制：若主指標的全圈平均 > 33%（全油門直線本來就佔大量步），3 倍門檻在數學上不可能達成；此時照字面判「飽和不是主因」，並用次要指標 (i)(ii) 說明，不改判準。

## E1 容量／訓練測試
- 設定：V-w8 指令不變，只改為只用 teacher8 賽道（含左右鏡像＝16 條），不給輔助賽道（不傳 `--aux-tracks`/`--aux-list`），`--teacher-share 1.0`（teacher8 拿 100% episode，所以每輪 BC 3000／DAgger 2000 的**總 episode 預算與 V-w8 相同**）。其餘（網路 2×256、BC 40 epoch、DAgger 8 輪×20 epoch、`--select alone`、val4 選檢查點、launch-ramp 150）不變。seed 0、1，依序跑。
- 評估：`studies/rg2_eval/eval_students.py`，21 賽道，alone 檢查點，看**單獨**（不加 shield）的 teacher8 有效數 /8。
- 判準：兩個 seed 的 teacher8 單獨有效數**平均 ≥ 7.5/8** → 判「容量／訓練足夠（訓練賽道可以學好）」；否則（<7.5）判「**訓練賽道都學不好，容量／訓練是主要問題**」。
- 對照（不入判準）：V-w8 seed0/1 的 teacher8 單獨有效數（eval_w8.json、eval_r10a.json）；val4、unseen9 的有效數照列。
- 事前已知限制：V-w8（含 234 條輔助賽道）teacher8 單獨約 5–7/8；E1 把全部預算給 teacher8，若仍 <7.5 才有「訓練都學不好」的結論；若 ≥7.5，因為 E1 與 V-w8 同時改了「輔助賽道有無」與「teacher8 的訓練份額」，只能說「teacher8 在份額加大時可以學好」，不能獨立歸因。

## E2 慢彎加權 DAgger
- 設定：V-w8 指令不變，只把「落在慢彎及其前後 60 m」的樣本，在 BC 與每輪 DAgger 重訓的損失權重乘 3（其他樣本權重 1）。慢彎＝與 D1 同一套定義：|κ|（kappa_clean，沒有則 kappa）>1/400 的連續區段（間隙 <30 m 併成一段），區段峰值 |κ| 使 R=1/峰值 <50 m 者；範圍 ＝ [區段起點−60 m, 區段終點+60 m]（沿賽道弧長，環狀）。樣本的位置 s 用收集當下 `sim.obs()["s"]`（鏡像賽道用鏡像後的賽道）。損失＝逐樣本平方誤差（兩通道平均）× 權重，再對 batch 取平均（不做權重正規化）。資料收集、episode 配置、種子序列不變。seed 0、1，依序跑。
- 對照：V-w8 seed0（`v_w8`，`eval_w8.json` 的 `w8_alone`／`w8_shield`）與 seed1（`v_w8_s1`，`eval_r10a.json` 的 `w8s1_alone`／`w8s1_shield`）。
- 評估：同 E1，21 賽道，alone 檢查點，單獨與加 shield。「shield 欄」＝ **alone 檢查點在加 shield 模式下**的有效數（val4、teacher8、unseen9 各一格，同 D2 表的「加 shield」欄）。
- 判準：「**有效**」須同時滿足
  1. (val4 單獨有效數 + teacher8 單獨有效數) 的兩 seed 平均 ≥ V-w8 兩 seed 平均 + 2；
  2. shield 欄的 val4、teacher8、unseen9 各自的兩 seed 平均，都**不低於** V-w8 對應平均超過 1（即 E2 平均 ≥ V-w8 平均 − 1）。
  否則判「無效」。
- 事前已知限制：2 seeds、R10a 的種子雜訊 0–2 條，+2 的門檻接近雜訊上限；val4 同時用於選檢查點（偏樂觀，對 V-w8 與 E2 同樣處理）。

## 共通
- 結果出來後判準不改；若要改，停下來問作者。E0 判「飽和是主因」仍繼續 E1、E2，但在報告標明。
- 記憶體：每次重工作前 `free -h`，available ≥8GB；`systemd-run --user --scope -q -p MemoryMax=12G -p MemorySwapMax=0`；≤4 workers；同時只跑一個重工作。
- 每個實驗報告：結果表、判準結論、wall time；`compute_e0_saturation.md`、`compute_e1_overfit.md`、`compute_e2_slowweight.md`。

## 實作細節補註（主持者更新，不改任何門檻）
E1 在收到「fit 上 GPU」建議之前已全部在 CPU 上訓練完成（未中途更動，未使用 GPU）；判準為絕對門檻，不受裝置影響。E2 維持 CPU，與 V-w8（CPU 訓練）同設定以保持可比。不使用 --sim-graph／--compile-sim 等會改變模擬行為的選項。
