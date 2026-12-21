# Phase 1 前置：8 條「配置未載」賽道的配置核對（2026-10-15）

規則（本檔先寫死）：**通過**＝(a) 官方計時表的「平均時速×圈速」反推長度，與 `data_v2/tracks/<t>/meta.json` 的 `length_m` 差 <1%；或 (b) 有第二個獨立來源確認同一筆圈速，且圈速量級只與正確配置相容。**不通過**＝只有單一來源確認圈速，且無法反推長度。反推用的是官方表上同場次其他車的時速與圈速（同賽道同配置），非 Hyperpole 那一圈本身時，已註明。PDF 為下載後用 pdftotext 讀（【實讀】）。

| 賽道 | meta length_m | 核對 | 結果 |
|---|---|---|---|
| catalunya | 4650.6 | 【實讀】GTWC Sprint Cup Round 6 **Qualifying 3** 官方結果表（https://gt-world-challenge-europe.com/images/News_2020/Q3.pdf ）：Barcelona、TRACK LENGTH 4655 m、**Dry**、FASTEST LAP #88 MAR 1:43.296、162.2 km/h；【計算】162.2×103.296/3600＝4654.1 m（對 meta +0.07%）。同日 Qualifying 2（Q2%20(1).pdf）標 Wet、最快 1:44.878，不是本圈 | **通過** |
| nuerburgring | 5144.8 | 【實讀】GTWC Endurance 2024 Qualifying 2 結果表（https://www.endurance-info.com/sites/default/files/2024-07/Q2_0.PDF ）：TRACK LENGTH 5137 m、Dry、1:53.360、163.1 km/h → 5135.8 m（對 meta −0.17%）。1:53.121 的第二來源：GTWC 官方結果頁 Q3（https://www.gt-world-challenge-europe.com/results/2024/nürburgring/qualifying-3 ，【摘要】#48 Auer/Morad/Engel）；Q3 的 PDF 本次取不到 | **通過** |
| silverstone | 5887.4 | 【實讀】British GT 2025 Session 13 Qualifying 2 **FINAL**（https://www.britishgt.com/documents/notice/1103/British+GT+Classification+Final+%283%29.pdf ）：#77 McLaren 1:56.569、113.04 mph；【計算】5890.6 m（+0.06%）。注意：docs.msv.com 的 Qualifying 2 PDF 是 Brands Hatch 另一輪，不是 Silverstone | **通過** |
| saopaulo | 4305.2 | 【實讀】WEC 2026 Qualifying LMGT3 官方表（https://fiawec.alkamelsystems.com/Results/15_2026/04_SAO%20PAULO/666_FIA%20WEC/202607111430_Qualifying%20LMGT3/07_FastestLapByDriver_Qualifying%20LMGT3.PDF ）：Dempsey 1:33.808、165.4 km/h → 4310.0 m（+0.11%）。**這是同場次、同賽道的資格賽表，不是 Hyperpole 那一圈本身。** 1:33.350 另有 pitdebrief、race24、fiawec 新聞多源確認；Hyperpole 官方 PDF 路徑本次找不到 | **通過**（時間多源；長度由同場次表反推） |
| sepang | 5538.2 | 年份矛盾已解：24H Series 官方新聞稿（https://www.24hseries.com/gfx/2025/michelin-12h-malaysia-2025/Qualifying/251205_Malaysia_12H_Qualifying_Release_DE.pdf ，【實讀】）寫「Sepang, Malaysien (5.Dezember 2025)」，「Patric Niederhauser … mit 2:03,893 Minuten die schnellste Zeit」（第三節）；endurance-info 英文稿同日確認（【摘要】https://en.endurance-info.com/auto/article/118731-climax-racing-mercedes-amg-makes-history-sepang-pole-inaugural-michelin-12h ）。→ **年份 2025（賽事 2025-12-05）**，pitdebrief 頁面的「2026」標籤是誤標。三個獨立來源同一數字。長度：無官方表，無法反推；量級（2:03.9）只與 5.543 km GP 配置相容（【推論】） | **通過**（(b)） |
| austin | 5508.6 | 圈速第二來源：dailysportscar（https://www.dailysportscar.com/2025/04/26/ellis-foley-secure-cota-pole-positions.html ，【摘要】Foley 2:02.246、勝 Sargent 0.008 s）；官方結果頁（https://www.gt-world-challenge-america.com/results/2025/circuit-of-the-americas/qualifying-2 ）本次抓不到圈速欄。配置：Wikipedia COTA 頁（【摘要】https://en.wikipedia.org/wiki/Circuit_of_the_Americas ）Grand Prix 5.513 km；GT3 紀錄 GP 配置 2:03.650、NASCAR 配置 1:32.499 → 2:02 量級只與 GP 相容（【推論】）。無法反推長度 | **通過**（(b)，量級論證偏弱） |
| melbourne | 5299.5 | 配置：Wikipedia Albert Park（【摘要】https://en.wikipedia.org/wiki/Albert_Park_Circuit ）「Grand Prix Circuit (1996–2020) 5.303 km」，2021 起 5.278 km → 2017 年為 5.303 km（對 meta +0.07%）。**但 1:54.498 只有 australiangt.com.au 一個來源**；sportscar365（https://sportscar365.com/?p=51333 ）寫的是 Twigg 在第二節取得桿位，未給時間；australiangt 另一頁（?p=8412）只有賽程。Q1／Q2 是兩節（Driver 1／Driver 2），哪一節產生 1:54.498 無獨立確認 | **不通過**（圈速單一來源，無法反推長度） |
| shanghai | 5446.4 | 配置：Wikipedia 列 4 種配置（GP 5.451、Intermediate 4.603、West Long 3.051、Motorcycle 5.281）；2:00.285 量級只與 GP 相容（【推論】）。**圈速只有 gt-world-challenge-asia.com 一個來源**（news/785）；搜尋找不到 Q2 官方計時表，sportscar365／race24 的相關頁面沒有該時間。Q2 提前紅旗結束（已知） | **不通過**（圈速單一來源，無法反推長度） |

## 結論

- 通過 6：catalunya、nuerburgring、silverstone、saopaulo、sepang、austin（其中 austin、sepang 屬 (b)，長度不是反推而是量級相容）。
- **不通過 2：melbourne（校準集）、shanghai（封存留存集）。** 依指示，排除會使條數改變，**因此停止，不重新切分、不開始校準。**
- 若排除：校準集 8（austin、brandshatch、catalunya、nuerburgring、sakhir、saopaulo、spielberg、yasmarina）；留存集 2（hockenheim、sepang）。
- 備註：Hockenheim、Sepang 在留存集；Hockenheim 為算術反推通過，Sepang 為 (b)。

## 重查（2026-10-15，僅一輪；規則不變）

- **shanghai：通過。** 官方結果頁 https://www.gt-world-challenge-asia.com/results/2024/shanghai-international-circuit/qualifying-2-fanatec-gt-asia （【摘要】Qualifying 2 – Fanatec GT Asia，#22 Climax Racing Mercedes-AMG GT3 EVO，Zhongwei Wang／Ralf Aron，2:00.285，4 圈）是官方分類表，獨立於 news/785 的賽事稿。AV KPH 欄空白，無法反推長度；量級只與 GP 配置相容（(b)）。
- **melbourne：不通過，排除。** 再查 Wikipedia 2017 Australian GT、natsoft、sportscar365、australiangt 多頁：只確認 Race 1 桿位是 van der Linde／Emery（#74），**沒有任何頁面給出 1:54.498**；官方計時表找不到。
- 最終切分：校準集 8、封存留存集 3（hockenheim、sepang、shanghai）、驗證 silverstone。
