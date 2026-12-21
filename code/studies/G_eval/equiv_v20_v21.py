"""Row-level equivalence record v2.0 (4bbc1e35) vs v2.1 (8e99db80): ONLY existing outputs are compared (no new scoring)."""
import json
from pathlib import Path
R = Path(__file__).resolve().parents[2]
P2 = json.loads((R / "results_v2/p2/p2_data.json").read_text())
S = json.loads((R / "results_v2/rg/summary.json").read_text())
rows, eq = [], {}
for t in ("suzuka", "monza", "spa", "budapest"):
    v20 = P2["tracks"][t]["lap2"]; v21 = S[t]["G"]["T_ref"]
    ok = repr(v20) == repr(v21)
    rows.append((t, v20, v21, ok)); eq[t] = ok
json.dump({"hash_v21": "8e99db80fce92f7a0d92d81c6217a643e33469c7f1db383d4285687b285c7440", "hash_v20": "4bbc1e357d615e47202c0d0de3af55b6b0ef2033ae06d37fc205cae7770ca975",
           "reference_lap2_bitwise_equal_on_8e99db80": eq}, open(R / "results_v2/rg/equiv_v20_v21_8e99db80.json", "w"), indent=1)
md = ["# v2.0 (4bbc1e35) 對 v2.1 最終雜湊 (8e99db80) 的逐列等價紀錄（只比對既有輸出，沒有新評分）", "",
      "## A. 以最終雜湊 8e99db80 的評分輸出直接比對（有效證據）", "",
      "來源：R-G 測試賽道 zero-shot 評分（`results_v2/rg/scores/runs/G/<賽道>/*.json`，ruler_sha256 = 8e99db80…）每次 `--generalist` 同批算出的 T_ref，對 `results_v2/p2/p2_data.json`（v2.0 尺）的參考控制器 lap2，以 repr 逐位元比對。", "",
      "| 賽道 | v2.0 參考 lap2 | v2.1（8e99db80）T_ref | 逐位元相符 |", "|---|---|---|---|"]
md += [f"| {t} | {a!r} | {b!r} | {'是' if ok else '否'} |" for t, a, b, ok in rows]
md += ["", f"結論：4 列中 {sum(eq.values())} 列逐位元相符。", "",
       "## B. 沒有 8e99db80 直接證據的列", "",
       "- 其餘 21 條賽道的參考控制器 lap2：現有等價證據（`report/lap2_equiv_v2_1.md`「補充」節：25/25 標準文件 IDENTICAL、K=10 同種子 IDENTICAL、`--generalist` IDENTICAL）是在**候選 5331fe35…**上做的；`report/freeze_record_v2.txt` 說最終 8e99db80 與 5331fe35 只差牆鐘容差，且 25/25 bit-identical 的聲明引用同一份文件。這是間接證據，不是 8e99db80 本身的輸出。依指示不為此新跑評分，這 21 列在 DEMO 標為「v2.0 尺評分」。",
       "- 專精 B（R-B3 / R-B4）的所有列（成績與耐打、失配集、速度曲線）：由 v2.0 尺評分，沒有 8e99db80 輸出，DEMO 標為「v2.0 尺評分」。",
       "- 25 條賽道的擾動 K=10 與耐打（測試組四條）列：v2.0 尺評分；只有 K=10 同種子的候選比對（3 條）。標為 v2.0。"]
(R / "report/equiv_v20_v21_8e99db80.md").write_text("\n".join(md) + "\n")
print("\n".join(md[:12]))
