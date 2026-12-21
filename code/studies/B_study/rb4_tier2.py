import sys, json, multiprocessing as mp
sys.path.insert(0,'.')
from studies.B_study.common import *
from studies.B_study import rb4_dev as R
SC=['nom']+R.SCEN
def job(a):
    mode,cfg,case,sc,seed=a
    o=R.one(('sakhir',mode,cfg,'M00',sc,seed)); return a,o['valid'],o['lap2']
if __name__=='__main__':
    D=str(ROOT/'studies'/'B_study'/'plans_mm')
    res={}
    for case in sys.argv[1].split(','):
        for name,mode,cfg in [
          ('B3 tier1','E2',{'mismatch':case}),
          ('B3 tier2','E2',{'mismatch':case,'lib_dir':f'{D}/{case}'}),
          ('B4 tier1','B4',{'mismatch':case,'grid':[0.9,1.0,1.1]}),
          ('B4 tier2','B4',{'mismatch':case,'grid':[0.9,1.0,1.1],'lib_dir':f'{D}/{case}','alt_dir':f'{D}/{case}/altQ2'}),
          ('B4 tier2 noA6','B4',{'mismatch':case,'grid':[0.9,1.0,1.1],'lib_dir':f'{D}/{case}','alt':None}),
        ]:
            jobs=[(mode,cfg,case,sc,7300+i) for sc in R.SCEN for i in range(10)]+[(mode,cfg,case,'nom',7300)]
            with mp.Pool(4) as pool: out=pool.map(job,jobs,chunksize=2)
            nom=[o for o in out if o[0][3]=='nom'][0]
            ov=[o for o in out if o[0][3]!='nom']
            print(case,name,'valid O1-O7',sum(o[1] for o in ov),'/',len(ov),'nom',nom[1],nom[2],flush=True)
