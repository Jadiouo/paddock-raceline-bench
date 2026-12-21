# 第一次跑測試的實測誤差（SDD_v2 §8.1 P1／§9 (4)）

> 補寫於 P2 收尾（P1 期間漏交）。**只彙整既有紀錄，沒有重跑測試。** 資料來源：`results_v2/gcal/`（原始量測）、`reports/ruler-v2/gcal_v2.md` §2 主表與 §3、`reports/ruler-v2/g1_summary_v2.md` §4（解析解對照表）、`report/p1_test_notes_phys.md`、`report/p1_test_notes_plat.md`。**沒有記錄的數字寫「未記錄」，不推測。**
>
> 欄位：容差名｜實測誤差（量測的最大值，量法見來源）｜容差（凍結後的 §T.9.1 值，`tolerances.py`）｜倍數（容差 ÷ 實測；下界型閾值為實測 ÷ 閾值，已標明）｜G-CAL 前的暫定值｜來源與備註。
> 量測環境：G-CAL 期間（2026-10-07）候選雜湊 `39616b34…`，`NUMBA_NUM_THREADS` = 1 與 4 逐行相同；物理類為確定性數值，牆鐘類（`TOL-S-*`）在共用主機 load 5–16 下量得，偏大，**非官方量測**。G1 之後的凍結值（h_f = `4bbc1e35…`）比暫定值緊的 14 項見 `reports/ruler-v2/g1_summary_v2.md` §6.2。

## 1. 每個 B、C 類常數一列（共 34 列，與 §T.9.1 的 B、C 類一致）

| 容差名 | 實測誤差 | 容差（凍結值） | 倍數 | 暫定值 | 來源與備註 |
|---|---|---|---|---|---|
| TOL-T1 | 相對 6.58e-13 | 1e-9 | 1.52e+03 | 1e-6 | V2-T1 極速；reports/ruler-v2/gcal_v2.md §2、raw/phys_m_nt{1,4}.txt |
| TOL-T2A | 相對 4.10e-04（V2-T2a 單一工作點，讀法 A） | 2e-3 | 4.88 | 同左 | 讀法 B（3 點）5.97e-04、B'（3×3）1.07e-03 為對照，未採用；reports/ruler-v2/gcal_v2.md §2 §4.1 |
| TOL-T2B | 相對 5.53e-08（T2b(a) 6 點與 P7(g) 最大） | 1e-6 | 18.1 | 同左 | reports/ruler-v2/gcal_v2.md §2 |
| TOL-T3 | 0（位元相同） | 1e-7 | ∞（E = 0；值只由 FLOOR 決定，非獨立證據） | 1e-5 | reports/ruler-v2/gcal_v2.md §2 |
| TOL-T3C | 相對 1.203e-03（5 組輪胎極限型）；另 V2-T3e 的 E = 2.546e-03 | 5e-3 | 4.2（T3e 為 1.96，已裁決的單一例外） | 同左 | reports/ruler-v2/gcal_v2.md §2；t3e_cross.json |
| THR-T3S-LO | 最小 a_hold/a_oracle = 0.95455（R=200, ρ=0.75） | 0.90 | m / 閾值 = 1.061（下界型） | 0.80 | reports/ruler-v2/gcal_v2.md §2 |
| THR-T3S-HI | 5 組輪胎極限型 a_hold/a_oracle − 1 全為負，最接近 0 者 −2.7e-03 | 1e-3 | 未記錄（上界型，不校準；實測全為負） | 同左 | reports/ruler-v2/gcal_v2.md §2 |
| TOL-D-XY | 最大 3.64e-12 m（D2 Suzuka s_unw；D1 S-A' 為 X 2.27e-13、Y 6.25e-13） | 1e-10 | 27.5 | 1e-8 | reports/ruler-v2/gcal_v2.md §2；reports/ruler-v2/g1_summary_v2.md §4.4/§5 |
| TOL-D-PSI | 最大 9.99e-16 rad | 1e-11 | 1e+04 | 1e-9 | reports/ruler-v2/gcal_v2.md §2 |
| TOL-D-V | 最大 1.42e-14 m/s | 1e-11 | 704 | 1e-9 | reports/ruler-v2/gcal_v2.md §2 |
| TOL-D-R | 最大 2.22e-16 rad/s | 1e-12 | 4.5e+03 | 1e-10 | reports/ruler-v2/gcal_v2.md §2 |
| TOL-D-AX | 最大 7.11e-15 m/s²（G-CAL 取 D1 全部序列最大） | 1e-11 | 1.41e+03 | 1e-9 | reports/ruler-v2/gcal_v2.md §2 |
| TOL-D-T | 0（lap2、t_cross 位元相同） | 1e-10 | ∞（E = 0） | 1e-8 | reports/ruler-v2/gcal_v2.md §2 |
| TOL-P2 | 最大 4.65e-07 m/s² | 1e-5 | 21.5 | 2e-4 | reports/ruler-v2/gcal_v2.md §2 |
| TOL-P4 | 最大 4.26e-14 m/s | 1e-10 | 2.35e+03 | 1e-8 | reports/ruler-v2/gcal_v2.md §2 |
| TOL-P5 | 相對 5.80e-09（t_100）、1.39e-09（t_200） | 1e-7 | 17.2 | 1e-6 | reports/ruler-v2/gcal_v2.md §2 |
| TOL-P6 | 相對 1.99e-05（P6(a)）；P6(b) 為 1.15e-06 … 8.45e-06 | 2e-4 | 10.1 | 同左 | reports/ruler-v2/gcal_v2.md §2；10E 距舊暫定值 2e-4 僅 0.5% |
| TOL-M-L | 未記錄（G-CAL 不校準；V2-M2 25 格在 HEAD 通過） | 0.05 | 未記錄 | 同左 | reports/ruler-v2/gcal_v2.md §2 |
| TOL-M-W | 未記錄（G-CAL 不校準；V2-M2 25 格在 HEAD 通過） | 0.005 | 未記錄 | 同左 | reports/ruler-v2/gcal_v2.md §2 |
| TOL-M-S | 最大 1.10e-02 m（spa, n=−1；sochi 1.08e-02） | 0.05 | 4.55 | 同左 | reports/ruler-v2/gcal_v2.md §2 |
| TOL-M-X | 未記錄（G-CAL 不校準；V2-M4 在 HEAD 通過） | 1.0 | 未記錄 | 同左 | reports/ruler-v2/gcal_v2.md §2 |
| TOL-M-HDG | 未記錄（G-CAL 不校準；V2-M2(vi) 在 HEAD 通過） | 5e-3 | 未記錄 | 同左 | reports/ruler-v2/gcal_v2.md §2 |
| THR-MARGIN | 25 條參考控制器 min_margin 最小 1.75 m（budapest） | 0.5 | 1.75 / 0.5 = 3.5 | 同左 | reports/ruler-v2/g1_summary_v2.md §4.4（r9 候選）；G-CAL 不校準 |
| THR-LAP-LO | lap2/(L/v̄) 最小 1.0982（ims） | 1.00 | 1.0982 / 1.00 = 1.098（下界型） | 0.9 | reports/ruler-v2/gcal_v2.md §2；m6_ratios.json |
| THR-LAP-HI | lap2/(L/v̄) 最大 1.4207（mexicocity） | 1.50 | 1.50 / 1.4207 = 1.056（上界型） | 1.7 | reports/ruler-v2/gcal_v2.md §2；m6_ratios.json |
| TOL-S-RATIO | 5 次最大 M = 1.814（比值；牆鐘類，主機 load 5–16） | 7.0 | 1.4 | 同左 | reports/ruler-v2/gcal_v2.md §2 §3.6；非專用主機 |
| TOL-S-ABS | M = 0.2312 s（t_v2） | 1.5 | 6.49 | 同左 | reports/ruler-v2/gcal_v2.md §2 §3.6；非專用主機 |
| TOL-S-CL | M = 2.104 s（閉迴路，不含等鎖） | 30.0 | 14.3 | 同左 | reports/ruler-v2/gcal_v2.md §2 §3.6；非專用主機 |
| TOL-S-COLD | M = 1.609 s（冷啟動） | 120.0 | 74.6 | 同左 | reports/ruler-v2/gcal_v2.md §2 §3.6；非專用主機 |
| TOL-R-EPS | E = 0.02444 s（5 × 最大相鄰圈差，Suzuka） | 0.05 | 2.05 | 同左 | reports/ruler-v2/gcal_v2.md §2 |
| TOL-R-COV | 最小覆蓋率 0.9936（種子 0…399） | 0.8 | 0.9936 / 0.8 = 1.242（下界型） | 同左 | reports/ruler-v2/gcal_v2.md §2 |
| TOL-R-CORR | abs(ρ) = 0.0488 | 0.15 | 0.15 / 0.0488 = 3.07 | 同左 | reports/ruler-v2/gcal_v2.md §2 |
| THR-SIG | 最高誤報 NCC 0.73898（sakhir, ds10, 種子 3）；Dmax 0.5033、Fmin 0.98498 | 0.75 | 0.75 / 0.73898 = 1.015（餘裕 0.011） | 同左 | reports/ruler-v2/gcal_v2.md §2 §3.1 |
| THR-T3D-UNST | 最大 +1.10%（R=60, ρ=0.35） | 2e-2 | 0.0182 | 同左 | reports/ruler-v2/gcal_v2.md §2；不校準，r7 單一例外 |

## 2. 第一次跑時曾超過容差、後來處置的項目（取自 `report/p1_test_notes_phys.md` §6）

以下是 P1 初跑（G-CAL 之前）失敗的格，**容差沒有被調寬**（§T.0.3），後續處置見下（處置的細節以所列文件為準，此處不展開），詳見 `report/p1_objections_batch3.md` 與 SDD §T.15：

- `V2-P5`（`TOL-P5`）：初跑相對差 1.29e-5／4.42e-6 對 1e-6——參考 ODE 忽略 `a_x` 一步延遲；SDD r6 起參考值含該延遲，現為 5.80e-9／1.39e-9。
- `V2-T3d[R60-lo|R100-lo|R200-lo|R200-mid]`（4 格穩定性喪失型）：初跑失敗；之後 SDD 修訂（r6 起 `THR-T3S-HI` 只用於 5 組輪胎極限型，r7 登錄 `THR-T3D-UNST`），現為通過；初跑的誤差數字：未記錄。
- `V2-T4a[LIMACON]`：L/4 前提；各格當時的誤差數字：未記錄於 `p1_test_notes_phys.md`。

## 3. `TOL-ALG`（A 類）與其他非 B、C 類

A 類（`TOL-ALG`、`TOL-R-WILSON`）不在本表（不校準）。`TOL-ALG` 的各測試誤差上界見 `reports/ruler-v2/g1_summary_v2.md` §4.3 的 [M] 列（P12 最大，≤ 2e-13）。
