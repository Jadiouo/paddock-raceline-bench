# Phase 0 資料稽核（2026-10-15）

分支 `fidelity`。**不動凍結的尺，只用 CPU。** 本稽核沒有使用測試組（suzuka、monza、spa、budapest）的真人圈速或賽道檔。網頁內容是自動摘要；官方計時表 PDF 是下載後用 pdftotext 讀（【實讀】）。證據標記：【實讀】、【摘要】（自動摘要）、【計算】、【推論】、**找不到**。

## 1. 14 條非測試賽道的計時與配置核對

「配置確度」：**已核對**＝來源明載長度，或「平均時速×圈速」算出的長度與配置吻合；**單一來源／配置未載**＝時間已再確認，但配置仍是推定。所有時間本次都重新開頁確認（除標註者）。

| 賽道 | 組 | 圈速（秒） | 系列、日期 | 來源（取用 2026-10-15） | 本次核對結果 | 配置確度 |
|---|---|---|---|---|---|---|
| sakhir | 校準 | 121.661 | WEC LMGT3 Hyperpole 2025 | https://en.wikipedia.org/wiki/2025_8_Hours_of_Bahrain ；https://www.fiawec.com/en/news/lexus-lights-it-up-again-in-lmgt3/8537 | 【摘要】Wikipedia 確認 2:01.661（#78 Akkodis ASP，次為 2:01.987）；fiawec 確認 5.412 km 圈長與車手 Gehrsitz（fiawec 該頁不含時間） | 已核對（5.412 km） |
| spielberg | 校準 | 87.671 | DTM Qualifying 2，2023-09-24 | https://www.endurance-info.com/sites/default/files/2023-09/Qualifications%202_0.PDF | 【實讀】官方結果表：TRACK LENGTH 4318 m、Dry、最快 #33 Rast 1:27.671、177.3 km/h；【計算】177.3×87.671/3600＝4.318 km ✓ | 已核對 |
| yasmarina | 校準 | 127.749 | Gulf 12 Hours 資格賽 Driver 1，2019-12 | https://www.endurance-info.com/sites/default/files/import/auto/296278/1Gulf-12-Hours-Qualifying-Driver-1.pdf | 【實讀】標題「Yas Marina - 5555 mtr.」、Provisional、2:07.749、156.54 km/h；【計算】156.54×127.749/3600＝5.555 km ✓。表內**無分段時間欄** | 已核對（舊配置） |
| austin | 校準 | 122.246 | GTWC America Q2，2025-04-26 | https://sportscar365.com/sro/world-challenge-america/ellis-foley-split-cota-poles/ | 【摘要】Foley #29 Turner BMW 2:02.246；頁面未載配置 | 單一來源，配置未載 |
| brandshatch | 校準 | 81.716 | GTWC Europe Sprint 2023 Q2（Mies，Audi） | https://enduranceandgt.co.uk/marciello-and-mies-on-pole-at-sunny-brands-for-gtwce-sprint-cup/ ；https://www.msv.com/news/2025/may/3/gt-world-challenge-engel-and-vermeulen-claim-brands-hatch-pole-positions | 【摘要】2023 頁：「3,91 km」GP、Mies 1:21.716；2025 MSV 頁：「full Grand Prix circuit」，Engel 1:23.240 | 已核對（兩源皆 GP） |
| catalunya | 校準 | 103.296 | GTWC Europe Sprint 2020，2020-10-11 | https://sportscar365.com/?p=92446 | 【摘要】Marciello #88 AKKA-ASP Mercedes 1:43.296；頁面未載配置（2020 是否含末段 chicane 未解） | 單一來源，配置未載 |
| melbourne | 校準 | 114.498 | Australian GT Q1，2017-03-23 | https://australiangt.com.au/2017/03/23/audi-sweeps-front-row-for-race-1 | 【摘要】van der Linde Audi R8 LMS 1:54.498；頁面未載配置，舊配置由年份推定 | 單一來源，配置推定 |
| nuerburgring | 校準 | 113.121 | GTWC Europe Endurance Q3，2024-07-28 | https://www.dailysportscar.com/?p=448357 | 【摘要】Engel 1:53.121「qualifying lap record」；頁面未載配置 | 單一來源，配置未載 |
| saopaulo | 校準 | 93.350 | WEC LMGT3 Hyperpole 2026 | https://www.pitdebrief.com/?p=131837 | 【摘要】Pauwels #23 Aston Martin 1:33.350；motorsport.com 備援頁本次 502 | 單一來源，配置未載 |
| hockenheim | 留存 | 96.259 | DTM Q2 2025 | https://es.motorsport.com/dtm/results/2025/hockenheim-663453/?st=Q2 | 【摘要】1:36.259、平均 171.063 km/h；【計算】171.063×96.259/3600＝4.574 km，吻合 GP 4.574 km | 已核對（算術） |
| sepang | 留存 | 123.893 | 24H Series Michelin 12H Malaysia Q3 | https://www.pitdebrief.com/?p=105273 | 【摘要】Niederhauser #10 Absolute Porsche 911 GT3 R 2:03.893；**頁面年份 2025／2026 矛盾未解**，配置未載 | 單一來源，配置未載 |
| shanghai | 留存 | 120.285 | GTWC Asia Q2，2024-09-14 | https://www.gt-world-challenge-asia.com/news/785/shanghai-poles-for-harmony-and-climax | 【摘要】Aron（Climax）2:00.285；配置未載 | 單一來源，配置未載 |
| silverstone | 驗證 | 116.569 | British GT Silverstone 500 Q，2025-04-26（頁面發布日） | https://www.britishgt.com/news/1156/silverstone-qualifying-records-smashed-as-optimum-and-mahiki-bag-pole-apiece | 【摘要】Kirchhöfer #77 Optimum McLaren 720S GT3 1:56.569；GP 或 National 未載（TUMFTM 為 GP） | 單一來源，配置未載 |
| zandvoort | **排除** | 95.636 | GTWC Sprint Q2，2019-07-13 | https://www.endurance-info.com/sites/default/files/import/auto/279368/Blancpain-GT-World-Challenge_Qualifying-2_ResultList_1.0.pdf | 【實讀】官方結果表 TRACK LENGTH 4307 m、162.1 km/h，**Conditions: Wet**。濕地圈速不可與乾地模型比 | 配置已核對，但**濕地，排除** |

**重要發現：** (1) Zandvoort 的 1:35.636 是濕地圈速，先前稽核只在備註提到；本稽核建議從校準資料池排除（待作者確認，見 §4）。(2) 官方計時表（Spielberg、Yas Marina、Zandvoort）的結果表只有最佳圈與平均時速，**沒有分段時間欄**；分段時間可能在逐圈分析表，本次**找不到**。(3) 配置為「單一來源，配置未載」的 7 條，校準時只能用於總體尺度，不得拿單條殘差下結論。(4) Sakhir、São Paulo 為 LMGT3（含 Bronze 車手規定），Spielberg 為 DTM（GT3 規格、DTM 版 BoP）。

未做（原因）：IMSA、Super GT、ADAC GT Masters 的額外訓練／驗證賽道計時表——這些系列在已有賽道上的資料本次未查；Mexico City、Montreal、Sochi 沿用「找不到」（gt3_real_laps_v2.md）；Norisring、IMS、Moscow Raceway、Oschersleben 沿用「不可用」。

## 2. 高程資料授權與涵蓋

| 來源 | 授權（出處） | 實際涵蓋的非測試賽道 | 精度 |
|---|---|---|---|
| 英格蘭國家 LiDAR（1 m DTM） | Open Government Licence：可商用、可改作、須依提供者聲明標示來源並盡量連到授權（【摘要】https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/ ）；data.gov.uk 資料頁稱 OGL、「no public access constraints」（https://www.data.gov.uk/dataset/f0db0249-f17b-4036-9e65-309148c97ce4/national-lidar-programme ） | 頁面稱涵蓋「all of England」（2017-01 至 2023-02 的 302 個調查區塊）：**Silverstone、Brands Hatch** 在英格蘭，應涵蓋；**具體區塊是否含兩個賽道：找不到（未逐一核對）** | 垂直精度**找不到**（該頁需看 metadata；EA 資料頁抓取只回傳平台標題） |
| USGS 3DEP | 「available, free of charge and without use restrictions」（【摘要】https://www.usgs.gov/3d-elevation-program/about-3dep-products-services ） | **Austin（COTA）：【實測】** 對 COTA 附近範圍查 TNM API（https://tnmaccess.nationalmap.gov/api/v1/products ，2026-10-15）回傳 1 筆「USGS one meter x63y334 TX Central B1 2017」1 m DEM（bare-earth，lidar 製）；IMS 不納入（橢圓，不可比） | 該頁**未載** QL1/QL2 的 RMSEz；說明 2014 年後多數 lidar 符合 QL2 |
| Copernicus DEM GLO-30 | 免費授權；再散布須標示 DLR e.V.／Airbus Defence and Space（【摘要】https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM ） | 全球，涵蓋全部 25 條 | 30 m；絕對 <4 m、相對 <2 m（坡度 ≤20%）（90%）；DSM |
| 其他國家 LiDAR（奧地利、德國、西班牙、澳洲、巴西、馬來西亞、中國、巴林） | **本次未查** | 未知 | 未知 |

**結論：** 授權上可用的是 Copernicus GLO-30（全域基線）、英格蘭 LiDAR（OGL）、3DEP（無限制）。**只有 Austin 的涵蓋是實測確認；Silverstone、Brands Hatch 是依「全英格蘭」的頁面說法推定。** 高程屬 Phase 3（v3）；Phase 1／2 不需要。

## 3. 切分

見 `report/fidelity/calibration_split.json` 與 `scripts/fidelity_split.py`（種子 20261015，不讀任何圈速）。

- 資料池規則（先於切分寫定）：訓練組中「有可用的乾地真人單圈」的賽道。Zandvoort 因濕地被排除，故池為 12 條，不是 13 條。
- 校準集 9：austin、brandshatch、catalunya、melbourne、nuerburgring、sakhir、saopaulo、spielberg、yasmarina（已核對配置的 sakhir、spielberg、yasmarina 固定在內，其餘 9 條未核對者以種子洗牌取 6 條）。
- 封存留存集 3：hockenheim、sepang、shanghai。**作者原定 4 條；因 Zandvoort 排除只剩 3 條。若作者要求維持 9＋4，需要找回一條可用賽道（例如補查一筆乾地的 Zandvoort 或其他資料），見 §4。**
- 驗證組：silverstone（只做選型與停止）。
- 切分檔 sha256：`077802abf287a655801ab116184cc73e7c1f330a837aac6a5587879b0099678e`。

## 4. 需要作者決定
1. 是否同意把 Zandvoort（濕地）排除，因而留存集為 3 條；或要補查替代資料維持 9＋4。
2. 7 條「配置未載」的賽道是否接受，或先補第二來源再開始 Phase 1。
