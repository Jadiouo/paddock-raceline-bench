# GT3 真人圈速對照表（v2，25 條賽道）

存取日期 2026-10-08。賽道長度為 TUMFTM 版本（data_v2/tracks/*/meta.json 的中心線長度）。參考控制器 lap2 取自 results_v2/final_r9b/ref25.txt（25 條皆 valid=True）。

**差距 % = (參考控制器 lap2 − 真人 GT3) / 真人 GT3 × 100**，正值表示控制器較慢。每條只取「可比」中最快的一筆單圈計算（括號內為所用數值）；桿位三車手平均不是單圈，不用於計算。

**結論（給一般讀者）：** 25 條賽道中 18 條有可比的真人 GT3 單圈，我們的參考控制器全部比真人慢，慢約 41% 至 60%，中位數約 50%。但這 18 條的可信度不一：只有 4 條的賽道長度由官方計時表或官方頁面寫明，其餘 14 條配置是推定。若只看來源為官方計時表或系列官網的 10 條，範圍與中位數幾乎相同，所以結論不是靠媒體來源撐起來的。Norisring 的數值與賽道長度都有衝突，已排除；真人欄適合當量級參考，不適合當精確基準。

**判定統計（25 條）：** 可比（已核對配置）4（Sakhir、Spielberg、Yas Marina、Zandvoort）、可比（配置推定）14、存疑 1（Norisring）、配置不符 3（IMS、Moscow Raceway、Oschersleben）、找不到 3（Mexico City、Montreal、Sochi）。

**差距範圍與中位數（Norisring 已排除；已核對配置 + 配置推定 = 18 條）：**
- 全部可比（18 條）：+40.7%（Monza）至 +60.3%（Yas Marina），中位數 +50.0%。
- 只用官方計時表或系列官網的列（10 條：Spielberg、Yas Marina、Zandvoort、Budapest、Melbourne、Monza、Shanghai、Silverstone、Spa、Suzuka）：+40.7%（Monza）至 +60.3%（Yas Marina），中位數 +50.2%。

**來源等級：** 官方計時表、系列官網、媒體、維基百科、搜尋摘要；無法判斷者填「未分級」。等級指該列所用 GT3 數值的來源，不是配置資料的來源。「可比（已核對配置）」僅限計時表或官方頁面寫明賽道長度、且與 TUMFTM 吻合者。

**查證方式與限制：** 數字由讀取頁面摘要或下載 PDF 取得，我沒有逐頁重開；2026-10-08 另有審查者抽查 6 筆（見文末「抽查紀錄」）；頁面內容為摘要，故多數筆只有單一來源，已在判定欄註明。Spa、Suzuka、Silverstone、Budapest 沿用 reports/realism/ext_sources_v2.md，本輪沒有獨立重驗（Spa 的原頁本輪也沒重開）。官方 ADAC 網站在此環境出現憑證錯誤，相關數字（Oschersleben、Hockenheim 2023）未驗證，僅列為參考或不採用。多數賽事頁面不載配置，「推定」表示由賽事、年份、圈速與官方長度推得，非出處明載。

## 主表

| 賽道 | TUMFTM 長度 | 真實賽道長度與配置 | GT3 成績 | 類型 | 系列與年份 | 車型 | 來源（存取 2026-10-08） | 來源等級 | 判定 | 參考控制器 lap2 | 差距 % |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Austin (COTA) | 5508.6 m | COTA Grand Prix 5.513 km（Wikipedia）；GTWC America 配置出處未載，推定 GP | 2:02.246；2:03.045 | 排位單圈（各為一場桿位） | GT World Challenge America 2025（4/26）Q2；Q1 | #29 Turner BMW M4 GT3（Foley）；#91 Regulator Mercedes-AMG GT3 Evo（Ellis） | https://sportscar365.com/sro/world-challenge-america/ellis-foley-split-cota-poles/ | 媒體 | 可比（配置推定）；單一來源 | 194.405 s | +59.0（對 2:02.246） |
| Brands Hatch | 3904.8 m | GP 配置（MSV 稱 full Grand Prix circuit）；長度 3.908–3.916 km 各源不一（Indy 1.944 km 不同） | 1:21.716（2023）；1:23.240（2025） | 排位單圈（Q2 桿位） | GTWC Europe Sprint Cup 2023；2025 | #27 Sainteloc Audi R8 LMS GT3 Evo II（Mies）；Winward Mercedes-AMG GT3 Evo（Engel/Auer） | https://enduranceandgt.co.uk/marciello-and-mies-on-pole-at-sunny-brands-for-gtwce-sprint-cup/ ；https://www.msv.com/news/2025/may/3/gt-world-challenge-engel-and-vermeulen-claim-brands-hatch-pole-positions | 媒體 | 可比（配置推定）；GP；2023 筆單一來源，同頁另有互相矛盾的數字 | 122.791 s | +50.3（對 1:21.716） |
| Budapest (Hungaroring) | 4377.5 m | 4.381 km，出處未載配置，推定（沿用 ext_sources_v2） | 1:42.359 | 排位桿位單圈 | Blancpain GT Series Sprint Cup 2017（8/26） | #5 WRT Audi R8 LMS（Vanthoor） | https://api.gt-world-challenge-europe.com/news/1022/audi-grabs-crucial-pole-in-thrilling-budapest-qualifying | 系列官網 | 可比（配置推定）；沿用已查證；另見 1:42.537 的矛盾摘要，未解 | 152.940 s | +49.4（對 1:42.359） |
| Catalunya | 4650.6 m | 2007–2020 配置 4.655 km（有末段 chicane）/ 2021 起 4.657 km（無 chicane）；4.675 km（有 chicane）不對應。2020 配置出處未載，推定 | 1:43.296 | 排位單圈（Q3，Race 3 桿位） | GTWC Europe Sprint Cup 2020（10/11） | #88 AKKA-ASP Mercedes-AMG GT3 Evo（Marciello/Boguslavskiy） | https://sportscar365.com/?p=92446 | 媒體 | 可比（配置推定）；單一來源；近年 Endurance 桿位平均未取得 | 154.601 s | +49.7（對 1:43.296） |
| Hockenheim | 4569.8 m | 現行 GP 配置 4.574 km（Wikipedia）；舊長版 6.823 km 不同 | 1:36.259；（次要）1:36.961 | 排位單圈（Q2 最快；頁面標為桿位時間） | DTM（GT3 規格）2025 Hockenheim；ADAC GT Masters 2023 為搜尋摘要，未讀到本文 | Comtoyou Aston Martin Vantage GT3（Magnus） | https://es.motorsport.com/dtm/results/2025/hockenheim-663453/?st=Q2 | 媒體 | 可比（配置推定）；單一來源；Q2 最快與 Grid 1 第一名不同人，原因未查清 | 150.659 s | +56.5（對 1:36.259） |
| IMS (Indianapolis) | 4022.3 m | TUMFTM 4022.3 m 吻合 2.5 英里橢圓（4.023 km），不是 road course（GP 3.925 km 等皆不近）；IMS.csv 寬度約 15.3 m 與橢圓一致（旁證） | 無（GT3 不在橢圓賽道比賽） | — | — | — | https://en.wikipedia.org/wiki/Indianapolis_Motor_Speedway ；https://github.com/TUMFTM/racetrack-database | 未分級（無可用成績；配置依據為維基百科） | 配置不符（橢圓 vs road course）。參考：road course GP 2023 IMSA GTD 桿位 1:23.075、2022 IGTC 1:22.190，皆不可與本賽道比 | 73.136 s | — |
| Melbourne (Albert Park) | 5299.5 m | 2021 前 GP 配置 5.303 km（2022 起改為 5.278 km）；TUMFTM 5299.5 m 對應舊配置 | 1:54.498（2017）；1:55.185（2018） | 排位單圈（Q1，Race 1 桿位） | CAMS Australian GT Championship 2017、2018 | Audi R8 LMS（van der Linde）；Mercedes-AMG GT3（Baird） | https://australiangt.com.au/2017/03/23/audi-sweeps-front-row-for-race-1 ；https://australiangt.com.au/2018/03/22/baird-takes-pole-for-race-1-in-albert-park | 系列官網 | 可比（配置推定）；舊配置，由年份推定；皆單一來源；Wikipedia 另列 1:54.7311 為 2018 GT3 紀錄，與官網不一致 | 175.640 s | +53.4（對 1:54.498） |
| Mexico City | 4298.3 m | GP 4.304 km（Wikipedia），與 TUMFTM 相近 | 找不到 GT3 官方成績 | — | — | — | 查過：Wikipedia 圈速表（只有 GTE、GT3 Cup、TCR）、GTWC、Super Trofeo、Carrera Cup 搜尋 | 未分級（無成績） | 找不到（查無，不代表從未辦過） | 155.782 s | — |
| Montreal | 4358.2 m | GP 4.361 km（Wikipedia），與 TUMFTM 相近 | 找不到 GT3 官方成績 | — | — | — | 查過：Wikipedia 圈速表（只有 Porsche GT3 Cup）、GT World Challenge Canada、Pirelli GT3 等搜尋 | 未分級（無成績） | 找不到 | 138.119 s | — |
| Monza | 5790.7 m | GP 5.793 km（Wikipedia）；GTWC 結果頁未載長度，推定 | 1:45.000（2025） | 排位單圈（三車手之一的段） | GTWC Europe Endurance Cup 2025 3 Hours of Monza Q2 | #17 GetSpeed Mercedes-AMG GT3 Evo（Stolz/Gounon/Schiller 其一） | https://gt-world-challenge-europe.com/results/2025/monza/qualifying-2 ；平均 1:45.235：https://gt-world-challenge-europe.com/results/2025/monza/qualifying-combined（2021 桿位平均 1:47.006 見 ext_sources_v2.md） | 系列官網 | 可比（配置推定）；官網未標誰跑出 | 147.694 s | +40.7（對 1:45.000） |
| Moscow Raceway | 4064.3 m | Wikipedia：Grand Prix #1 3.955 km、#9 3.931 km、Full 4.070 km；無 4.064 km。2015 Blancpain Sprint 跑 GP 配置（約 3.93–3.96 km） | （參考，不比）1:37.501 練習；Wikipedia 表 GT3 1:37.936（2015 Moscow GT Sprint，Catsburg） | — | Blancpain Sprint 2015 | — | https://gt-world-challenge-europe.com/news/489/vanthoor-fastest-before-hitting-the-barriers ；https://en.wikipedia.org/wiki/Moscow_Raceway | 未分級（無採用數值） | 配置不符（GP 約 3.93–3.96 km vs TUMFTM 4.064 km 的 Full 類）；近年 REC 無公開圈速 | 162.677 s | — |
| Norisring | 2296.3 m | 約 2.300 km、只有一種配置（Wikipedia、Hankook DTM 稿）；有第三方報導寫 2.162 km（疑誤） | 0:48.758（2024）；0:49.107（2023） | 排位單圈（Q4 / Q2 桿位） | DTM 2024（7/6–7）；ADAC GT Masters 2023 | SSR Lamborghini Huracán GT3 Evo 2（Thiim）；Huber Porsche 911 GT3 R（Menzel/Fittje） | https://www.motorsport.com/dtm/results/2024/norisring-646630/?st=Q4 ；https://www.motorsport.com/gt-masters/results/2023/norisring-638109/?st=Q2 | 媒體（兩源數值衝突） | 存疑：數值衝突（motorsport.com 寫 48.758，endurance-info 寫 48.785；Wikipedia GT3 紀錄 0:48.830 反而比 48.758 慢，原因不明）；長度衝突（官方稿 2.162 km、Wikipedia 2.300 km、TUMFTM 2296.3 m），配置未確認。不納入差距統計 | 80.120 s | —（存疑，不計） |
| Nürburgring GP | 5144.8 m | GP 5.148 km（Wikipedia）；GTWC 站推定為 GP | 1:53.121（2024） | 排位單圈（Q3 最快，非桿位圈） | GTWC Europe Endurance Cup 2024（Nürburgring） | Mercedes-AMG Team MANN-Filter Mercedes-AMG GT3（Engel） | https://www.dailysportscar.com/?p=448357 | 媒體 | 可比（配置推定）；兩個媒體來源一致，無官方計時表 | 167.377 s | +48.0（對 1:53.121） |
| Oschersleben | 3692.8 m | GP 3.696 km / Motorcycle A 3.668 km；TUMFTM 3692.8 m 對應 GP。2024 ADAC GT Masters 報導寫 3.667 km（疑為 A 配置） | （未驗證，不比）1:22.067，ADAC GT Masters 2024 Q1，Oosten BMW M4 GT3；ADAC 網站憑證錯誤，僅見搜尋摘要 | — | — | — | https://www.adac-motorsport.de/en/adac-gt-masters/news/2024/oosten-to-start-from-pole-for-first-time-in-opening-race/（未能開啟） | 搜尋摘要 | 配置不符（疑似）且數字未驗證 | 130.140 s | — |
| Sakhir (Bahrain) | 5406.6 m | GP 5.412 km（fiawec.com 明載） | 2:01.661（2025） | Hyperpole 桿位單圈 | FIA WEC 8 Hours of Bahrain 2025，LMGT3 級（GT3 規格車） | #78 Akkodis ASP Lexus RC F GT3（Gehrsitz） | https://en.wikipedia.org/wiki/2025_8_Hours_of_Bahrain ；https://www.fiawec.com/en/news/lexus-lights-it-up-again-in-lmgt3/8537 | 維基百科 | 可比（已核對配置）：fiawec.com 明載 GP 5.412 km；但數值僅 Wikipedia 單一頁；LMGT3 有車手分級規定 | 175.957 s | +44.6（對 2:01.661） |
| Sepang | 5538.2 m | GP 5.543 km（Wikipedia；race24.asia）；Michelin 12H 頁面未載配置，推定 | 2:03.893 | Q3 最快單圈（非桿位圈） | 24H Series Middle East Trophy，Michelin 12H Malaysia（約 2025/12） | Absolute Racing Porsche 911 GT3 R（Niederhauser） | https://www.pitdebrief.com/?p=105273 | 媒體 | 可比（配置推定）；單一來源；年份有圖說不一致 | 184.542 s | +49.0（對 2:03.893） |
| Shanghai | 5446.4 m | GP 5.451 km（Wikipedia）；賽事稿只提 resurfacing 與 slight changes to the track profile，配置推定 | 2:00.285（2024） | 排位單圈（Q2 桿位） | GT World Challenge Asia 2024 最終站 | Climax Mercedes-AMG（Aron） | https://www.gt-world-challenge-asia.com/news/785/shanghai-poles-for-harmony-and-climax | 系列官網 | 可比（配置推定）；單一來源，配置未確認 | 181.539 s | +50.9（對 2:00.285） |
| Silverstone | 5887.4 m | GP 5.891 km，出處未載配置，由 1:56 圈速推定（沿用 ext_sources_v2） | 1:56.569（2025） | 排位單圈（Q2） | British GT 2025 Silverstone 500（4/26） | #77 Optimum McLaren 720S GT3 Evo（Kirchhöfer） | https://www.britishgt.com/news/1156/silverstone-qualifying-records-smashed-as-optimum-and-mahiki-bag-pole-apiece | 系列官網 | 可比（配置推定）；非 GTWC | 184.486 s | +58.3（對 1:56.569） |
| Sochi | 5842.0 m | GP 5.848 km（2014–2023，已拆除），與 TUMFTM 相近 | 找不到 GT3 官方成績 | — | — | — | 查過：Wikipedia 圈速表（只有 GT4、TCR）、Russian SMP/RSKG、TCR Russia 搜尋 | 未分級（無成績） | 找不到 | 206.202 s | — |
| Spa-Francorchamps | 7000.8 m | 7.004 km（Porsche 稿）；出處未載配置，推定（沿用 ext_sources_v2） | 2:15.113（2025） | Superpole 單圈 | CrowdStrike 24 Hours of Spa 2025（GTWC Europe） | #59 Garage 59 McLaren 720S GT3 Evo（Kirchhöfer） | https://gt-world-challenge-europe.com/results/2025/crowdstrike-24-hours-of-spa/super-pole | 系列官網 | 可比（配置推定）；沿用，本輪未獨立重驗；比賽最快圈未找到 | 201.379 s | +49.0（對 2:15.113） |
| Spielberg (Red Bull Ring) | 4315.9 m | 4.318 km、10 彎（官方計時表明載） | 1:27.671（2023）；1:28.378（2022，半濕） | 排位單圈（Q2 桿位） | DTM 2023 第 7 站（GT3 規格車）；ADAC GT Masters 2022 | #33 Schubert BMW M4 GT3（Rast）；#48 Mann-Filter Mercedes-AMG GT3（Marciello） | https://www.endurance-info.com/sites/default/files/2023-09/Qualifications%202_0.PDF ；https://motorsportweek.com/2023/09/24/rast-takes-record-breaking-dtm-pole-for-race-2-at-spielberg/ | 官方計時表 | 可比（已核對配置）；已用官方計時表核對（長度明載 4.318 km，並有第二來源證實 1:27.671）；系列為 DTM | 125.771 s | +43.5（對 1:27.671） |
| Suzuka | 5803.4 m | 完整賽道 5.807 km（沿用 ext_sources_v2） | 2:00.455（2019） | Super Pole 單圈 | IGTC Suzuka 10 Hours 2019 | #42 Schnitzer BMW M6 GT3（Farfus） | https://www.intercontinentalgtchallenge.com/news/1498/flying-farfus-seals-suzuka-10-hours-pole-for-bmw-team-schnitzer | 系列官網 | 可比（配置推定）；沿用 | 176.268 s | +46.3（對 2:00.455） |
| São Paulo (Interlagos) | 4305.2 m | 4.309 km（Wikipedia），賽事頁未載配置，推定 | 1:33.350（2026）；1:33.849（2025） | Hyperpole／排位桿位單圈 | FIA WEC 6 Hours of São Paulo 2026、2025，LMGT3 級（GT3 規格車） | #23 Heart of Racing Aston Martin Vantage AMR GT3（Pauwels）；Racing Spirit of Léman Aston Martin | https://www.motorsport.com/wec/results/2026/interlagos-665443/?st=Q2 ；https://www.pitdebrief.com/?p=131837 ；https://www.motorsport.com/wec/results/2025/interlagos-653657/?st=Q3 | 媒體 | 可比（配置推定）；2026 筆有兩源一致 | 142.257 s | +52.4（對 1:33.350） |
| Yas Marina | 5548.1 m | 2021 年前舊配置，計時表載 5555 m（TUMFTM 5548.1 m）；2021 起新配置約 5.281 km 不可比 | 2:07.749；（桿位三車手平均）2:09.066 | Driver 1 段排位最快單圈（Provisional）；桿位三車手平均 | Gulf 12 Hours 2019（12/12–14） | #20 GPX Racing Porsche（Pro-Am）；#48 HTP Mercedes-AMG GT3 | https://www.endurance-info.com/sites/default/files/import/auto/296278/1Gulf-12-Hours-Qualifying-Driver-1.pdf ；https://www.racesport.nl/wp-content/uploads/2019/12/Gulf-12-Hours-Qualifying-Driver-3-combined.pdf | 官方計時表 | 可比（已核對配置）；舊配置，計時表載 5555 m；單圈為 Provisional，較其他段快約 1 s | 204.819 s | +60.3（對 2:07.749） |
| Zandvoort | 4317.1 m | 2020 前舊配置，SRO 計時表載 4307 m（TUMFTM 4317.1 m）；現行 4.259 km 不可比 | 1:35.636；1:37.408（比賽最快圈） | 排位單圈（Q2，Race 2 桿位）；比賽最快圈 | Blancpain GT World Challenge Europe Sprint 2019（7/13） | #25 Sainteloc Audi R8 LMS GT3 2019（Gachet/Haase）；Engel | https://www.endurance-info.com/sites/default/files/import/auto/279368/Blancpain-GT-World-Challenge_Qualifying-2_ResultList_1.0.pdf ；https://gt-world-challenge-europe.com/news/1603/the-weekend-roundup-zandvoort | 官方計時表 | 可比（已核對配置）；已用官方計時表核對（1:35.636 有第二來源證實）；計時表路面標註 Wet（濕地），圈速快於比賽最快圈，濕度影響未釐清 | 144.305 s | +50.9（對 1:35.636） |

## 比較時要注意的差異

事實：
- 真實 GT3 有 BoP（性能平衡）限制，各車型功率與重量會被調整；各筆成績的車型不同，彼此不是同一台車。
- 我們的車參數是一台通用 GT3，不對應任何真實車型。
- 我們是 2D 模擬，沒有高程、路肩、輪胎溫度與磨耗。
- 我們的模擬有完美觀測、沒有對手、沒有交通。
- 排位圈通常用新胎、低油量，並在賽道最佳狀態下跑；本表所取多為排位或 Hyperpole 單圈，比賽最快圈通常較慢（例：Zandvoort 2019 比賽最快圈 1:37.408 對排位 1:35.636）。
- 本表的真人圈速跨年份（2017–2026）、跨系列（GTWC、DTM、ADAC GT Masters、British GT、WEC LMGT3、Australian GT、24H Series 等）；賽道抓地、輪胎規格、車手分級各異。Sakhir 與 São Paulo 的成績來自 WEC LMGT3（GT3 規格車，規則要求有 Bronze 級車手）。
- TUMFTM 長度是中心線量測，與官方圈長差數公尺到十餘公尺（例：Zandvoort 4317.1 m vs 官方計時表 4307 m），不影響配置判定。
- 賽道配置已核對的差異：IMS 的 TUMFTM 資料吻合 2.5 英里橢圓，非 road course；Yas Marina 與 Zandvoort 為舊配置（成績取自改造前年份）；Melbourne 為 2022 前配置；Moscow Raceway 的 GT3 賽事跑的是較短的 GP 配置，與 4.064 km 不符。

推論（非出處所載）：
- 推論：差距落在 +41% 至 +60%，一致為正，遠大於上述 BoP、車型差異、排位 vs 比賽圈（約 1–2%）所能解釋的幅度，應主要來自我們的車輛模型與參考控制器的保守程度，而不是真人資料的選取；不宜把這個差距解讀為「真人比控制器快多少」的純粹車手差異。
- 推論：差距的賽道間變異（約 20 個百分點）可能含有配置推定、賽事年份與路面條件的雜訊；單一來源的筆（見判定欄）不確定度更高。
- 推論：未來比較方法 B 時，B 與控制器的差距比 B 與真人的絕對差距更可靠；真人欄適合當量級參考。

## 找不到／不採用的紀錄

- Mexico City：查過 Wikipedia 圈速表（僅 LM GTE、GT3 Cup、TCR 等）及 GTWC、Super Trofeo、Carrera Cup 搜尋，無 GT3 官方成績。搜尋引擎未涵蓋墨西哥本地賽事，不能保證從未辦過。
- Montreal：Wikipedia 圈速表僅 Porsche GT3 Cup（單一品牌盃賽車，不算 GT3）；GT World Challenge Canada、Pirelli GT3 等搜尋無果。
- Sochi：圈速表僅 GT4 與 TCR；Russian SMP/RSKG、TCR Russia 搜尋無 GT3。賽道已拆除。
- IMS：見主表，TUMFTM 為橢圓配置。
- Moscow Raceway：近年 Russian Endurance Championship 有 GT3 車，但未找到公開圈速表或配置。
- Norisring：存疑，不納入統計。motorsport.com 寫 48.758、endurance-info 寫 48.785；賽道長度官方稿 2.162 km、Wikipedia 2.300 km、TUMFTM 2296.3 m 互不一致；Wikipedia 的 GT3 紀錄 0:48.830 比 48.758 慢，原因不明。原表 +64.3% 作廢。
- Oschersleben：1:22.067（ADAC GT Masters 2024 Q1）僅見搜尋摘要，未開啟原頁，且該年疑似使用 3.667 km 的 A 配置，故不放入比較。

## 抽查紀錄

2026-10-08，另一位審查者重新打開來源並找第二來源，共抽查 6 筆；另抽驗 9 列差距 % 的計算，全部正確。

| 賽道 | 數值 | 抽查結果 | 對本表的影響 |
|---|---|---|---|
| Spielberg | 1:27.671（DTM 2023 Q2） | 官方計時表 PDF 與第二來源證實 | 來源等級官方計時表，標「已用官方計時表核對」 |
| Zandvoort | 1:35.636（GTWC 2019 Q2） | 官方計時表 PDF 與第二來源證實；計時表路面標註 Wet | 標「已用官方計時表核對」，加註 Wet |
| Hockenheim | 1:36.259（DTM 2025） | 頁面標的是桿位時間（原稱「頁面未標桿位」不正確）；仍只有單一來源 | 更正類型；維持單一來源、配置推定 |
| Nürburgring | 1:53.121（GTWC 2024 Q3 最快） | 兩個媒體來源一致，無官方計時表 | 來源等級媒體 |
| Shanghai | 2:00.285（GTWC Asia 2024 Q2 桿位） | 只有系列官網一個來源，配置未確認 | 來源等級系列官網，單一來源，配置推定 |
| Norisring | 0:48.758（DTM 2024） | 數值衝突（48.758 對 48.785；Wikipedia GT3 紀錄 48.830 較慢）；長度衝突（2.162 / 2.300 km / TUMFTM 2296.3 m） | 改判存疑，不納入差距統計 |
