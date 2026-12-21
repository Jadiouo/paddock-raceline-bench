# teacher/ -- 老師（訓練賽道的保守 R-B2 追蹤計畫 + 回復機制）

階段 B 之後的老師（`recover.py`）：時變 LQR 追蹤器（`bpolicy.py`，`studies/B_study/policy.py` 的複製、模式 E0）追蹤**保守計畫**，外加兩個機制：
推力提升（遠低於計畫速度時）與遠離計畫線時混入參考控制器。三者各自的貢獻見 `report/rg_phaseB_v2.md` 的消融表。**只在訓練期當老師，評分期不用。**

- `bpolicy.py`：追蹤器（只改了根目錄的找法）。
- `recover.py`：`RecPolicy`，老師的最終形式（記憶無關：指令是觀測的函數，標註因此是狀態的確定函數）。
- `plans/<track>.npz`：每條**訓練組**賽道一份（共 8 條，這個 repo 只附 Melbourne 與 Sepang；選法見 `docs/SDD_v2_RG.md` §13）。內容是 `slim_plan.py` 縮過的鍵（追蹤器實際讀的；完整檔會讓 `train_audited` 的簽章掃描對訓練賽道檔誤報 `artifact_signature`，量測：ncc 0.755 對門檻 0.75）。
  - 主計畫 `X/U/AL/K`：**保守 OCP**（邊距 2.0 m，名義 0.3 m；開發期消融用 1.0 m；摩擦橢圓使用率 q_max 0.85，名義 0.95；滑移角上限 0.08/0.07；含 LSD），圈速約比名義計畫慢 4–7%（邊距 2.0），追蹤誤差的容許量從約 0.5 m 變成約 2 m。
  - 暖身圈計畫 `w_*`：更慢（邊距 2.0 m、q_max 0.70、滑移角上限 0.06/0.055），給出場圈用。
- `slim_plan.py`：把 `rb2_plan.py` 的輸出縮成追蹤器讀的鍵（拒絕非訓練組賽道）。

## 建置一條賽道（離線、CPU、1 執行緒；腳本留存於 `results_v2/rg/phaseB/teacher_build_scripts/`）

`build_cons.sh <track>`（冪等，已存在的階段略過；各階段要求 IPOPT 回報成功，失敗時以自己上一次的迭代點為暖啟動重試至多 4 次）：

1. 階段 1：M3 ds5 邊距 0.5 → M1 ds5 無側向轉移 → 側向轉移同倫 0.3…1.0（這幾步容許未收斂，只當暖啟動）。
2. Fn1：ds3 邊距 0.3 無 LSD；W3_nolsd：q_max 0.95、滑移角 0.10/0.09（名義計畫的基底）。
3. 保守鏈 C：邊距 0.7 → 1.0（q_max 0.85、滑移角 0.08/0.07、無 LSD），再 LSD 同倫 0.3 / 0.6 / 0.9 / 1.0。
4. 暖身圈計畫 WS：從 C1.0_nolsd 出發。`build_cons.sh` 內是 2 步（q_max 0.8 → 0.7）；**難賽道（Sakhir）2 步不收斂，`warm_fine.sh` 的 5 步細化（q_max 0.82 → 0.70）可靠**，建議一律用細化版。
5. `finish_plan.sh`：`rb2_plan`（C1.0_lsd1.0 為主計畫、WS 為暖身計畫）→ `slim_plan.py`。

每條約 25–35 分鐘牆鐘（8 個程序同時、機器忙）。Hockenheim、Mexicocity 在 M3 階段 `Restoration_Failed`，Montreal 在保守鏈 C1.0 不收斂（4 次重試），這三條沒有納入；未經人工調參。只准用訓練組賽道（驗證／測試組不得求解、不得當老師）。

## 老師的回復能力（`methods/G/teacher_eval.py`）

10 Hz、動作雜訊 0.03、模型內擾動開、三類起點（plan 60% / random 20% / line 20%）。結果與驗收見 `docs/SDD_v2_RG.md` §12。
