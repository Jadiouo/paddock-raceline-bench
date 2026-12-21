import json,re
from pathlib import Path
R=Path(__file__).resolve().parents[2]/"results_v2/rg/finetune"
log=(R/"finetune_scoring_log.txt").read_text()
out={}
for t in("suzuka","budapest"):
    rows=json.load(open(R/t/"curve.json"))["rows"]
    ext=json.load(open(R/".."/"finetune_ext"/t/"curve.json"))["rows"]
    res=[]
    for r in rows:
        N=int(round(r["laps"])) if r["laps"]>0.5 else 0
        N={0:0,1:1,3:3,10:10,30:30}.get(N,N)
        d={"N":N,"laps_exact":r["laps"],"inproc_valid":r["valid"],"inproc_lap2":r["lap2"],"inproc_reason":r["reason"],"alone":None,"shield":None}
        for v in("alone","shield"):
            m=re.search(rf"END\s+{t} N={N} {v} .*?:: RULER2.*?valid=(True|False)(?: \| lap2=([\d.]+) s)?(?: \| reason=(\S+))?",log)
            if m: d[v]={"valid":m.group(1)=="True","lap2":float(m.group(2)) if m.group(2) else None,"reason":m.group(3)}
        res.append(d)
    out[t]=res
    out[t+"_ext_inproc"]=[{"laps":r["laps"],"valid":r["valid"],"lap2":r["lap2"],"fit":r["fit"]} for r in ext]
json.dump(out,open(R/"ft_summary.json","w"),indent=1)
print(json.dumps({k:v for k,v in out.items() if "ext" not in k},indent=0)[:1500])
