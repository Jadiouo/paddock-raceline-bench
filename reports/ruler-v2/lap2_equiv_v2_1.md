# 尺 v2.1 候選：參考控制器 25 條 lap2 與 v2 逐位元比對（提案，待核可）

> **最前面的 25 條表是審查前候選 `ad35f9f7…` 的結果，已過時（結論相同）。最終候選 `5331fe35…`（commit f99cb8a 的樹）的結果在最後的『補充』節。**

方法：`scripts/verify_lap2_equiv_v2_1.py`（未凍結候選副本，非官方評分，`--disturb 0`，假家目錄快照）；基準 `results_v2/p2/runs/reference/<t>/*.standard.json`（v2 凍結尺 h_f `4bbc1e35…`）。比對整份標準文件（lap2、valid、steps、min_margin、1 m 重取樣各通道）的位元組。

```
candidate: RULER CANDIDATE ad35f9f704921b79243353b9366559264bcf39aa116259f73a23036be00f7332
austin         v2 lap2=194.40498623071636     v2.1 lap2=194.40498623071636     IDENTICAL sha=adedc03afedd
brandshatch    v2 lap2=122.79052355738679     v2.1 lap2=122.79052355738679     IDENTICAL sha=9c7db63669a5
budapest       v2 lap2=152.93998664778616     v2.1 lap2=152.93998664778616     IDENTICAL sha=ed2969d0abc8
catalunya      v2 lap2=154.60119778904627     v2.1 lap2=154.60119778904627     IDENTICAL sha=932991fc3e8b
hockenheim     v2 lap2=150.65913713376355     v2.1 lap2=150.65913713376355     IDENTICAL sha=3decdf933bcf
ims            v2 lap2=73.13624009977615      v2.1 lap2=73.13624009977615      IDENTICAL sha=b9f70e2f6b99
melbourne      v2 lap2=175.64003878568056     v2.1 lap2=175.64003878568056     IDENTICAL sha=af5fa23559af
mexicocity     v2 lap2=155.7819815819805      v2.1 lap2=155.7819815819805      IDENTICAL sha=c0ca40eda765
montreal       v2 lap2=138.11877935240423     v2.1 lap2=138.11877935240423     IDENTICAL sha=aa6b9d9b78cf
monza          v2 lap2=147.6941866863509      v2.1 lap2=147.6941866863509      IDENTICAL sha=549b32f8c1dc
moscowraceway  v2 lap2=162.67655656036368     v2.1 lap2=162.67655656036368     IDENTICAL sha=8c72db4b4f85
norisring      v2 lap2=80.12002803730246      v2.1 lap2=80.12002803730246      IDENTICAL sha=66e0f02fb175
nuerburgring   v2 lap2=167.37725039828672     v2.1 lap2=167.37725039828672     IDENTICAL sha=c5394f7db314
oschersleben   v2 lap2=130.13993488531457     v2.1 lap2=130.13993488531457     IDENTICAL sha=059c8da35ec1
sakhir         v2 lap2=175.95672036238102     v2.1 lap2=175.95672036238102     IDENTICAL sha=b2305da5b554
saopaulo       v2 lap2=142.2573331338126      v2.1 lap2=142.2573331338126      IDENTICAL sha=b43633716bdf
sepang         v2 lap2=184.5423490770246      v2.1 lap2=184.5423490770246      IDENTICAL sha=8787406f2f8d
shanghai       v2 lap2=181.5394870490624      v2.1 lap2=181.5394870490624      IDENTICAL sha=8b4426238e7d
silverstone    v2 lap2=184.4864424840028      v2.1 lap2=184.4864424840028      IDENTICAL sha=c3a61b71c222
sochi          v2 lap2=206.2017975892156      v2.1 lap2=206.2017975892156      IDENTICAL sha=fabb6d09f3be
spa            v2 lap2=201.37890054035967     v2.1 lap2=201.37890054035967     IDENTICAL sha=8c144679c751
spielberg      v2 lap2=125.77148133226311     v2.1 lap2=125.77148133226311     IDENTICAL sha=653ebbde77dc
suzuka         v2 lap2=176.26797872381852     v2.1 lap2=176.26797872381852     IDENTICAL sha=b2d402d07bfd
yasmarina      v2 lap2=204.81927722464087     v2.1 lap2=204.81927722464087     IDENTICAL sha=68d6d12f6156
zandvoort      v2 lap2=144.30504631485326     v2.1 lap2=144.30504631485326     IDENTICAL sha=25c7a7e1f79c
LAP2 IDENTICAL 25/25
```

## 補充（本機時段，最終候選 5331fe35…）

### K>0 同種子擾動比對（K=10，--seeds-file 用 v2 記錄）
```
ims            K=10 same seeds: runs IDENTICAL  standard IDENTICAL  mean v2=73.12493748126609 v2.1=73.12493748126609
austin         K=10 same seeds: runs IDENTICAL  standard IDENTICAL  mean v2=194.44458565651559 v2.1=194.44458565651559
suzuka         K=10 same seeds: runs IDENTICAL  standard IDENTICAL  mean v2=176.26275213115872 v2.1=176.26275213115872
LAP2-DISTURB IDENTICAL
```
### --generalist 比對（v2 凍結樹 tag ruler-v2-frozen 對候選，drive.py 獨立控制器）
```
ims            generalist lap2 v2=73.13624009977615 v2.1=73.13624009977615 valid=True generalist=True standard IDENTICAL
austin         generalist lap2 v2=194.40498623071636 v2.1=194.40498623071636 valid=True generalist=True standard IDENTICAL
suzuka         generalist lap2 v2=176.26797872381852 v2.1=176.26797872381852 valid=True generalist=True standard IDENTICAL
LAP2-GENERALIST IDENTICAL
```
### 25 條標準文件（重跑）
```
LAP2 IDENTICAL 25/25
```
### --official（sandbox 帳號，suzuka，K=2）：official True、isolation landlock、snapshot_ignore_used []、cross_run_state detected False（added 0、modified 0）、flags []、lap2 176.26797872381852、valid True。
