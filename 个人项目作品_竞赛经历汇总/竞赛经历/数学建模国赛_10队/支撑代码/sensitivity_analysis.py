from __future__ import annotations
import json, math, sys
from pathlib import Path
import numpy as np
from scipy.optimize import brentq
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'support'/'reproduce'))
import drying_model as dm
OUT=ROOT/'final'/'sensitivity_analysis.json'
BASE=dict(H=dm.H,HM=dm.HM,env_T=50.165,env_C=0.04986)
def run(label,scaleH=1.,scaleHM=1.,scaleT=1.,scaleC=1.,N=960):
    oldH,oldHM=dm.H,dm.HM; dm.H=BASE['H']*scaleH; dm.HM=BASE['HM']*scaleHM
    try:
        tab=dm.InputTables.load(); tab.env_T=tab.env_T.copy(); tab.env_C=tab.env_C.copy(); tab.env_T[-1]=BASE['env_T']*scaleT; tab.env_C[-1]=BASE['env_C']*scaleC
        out={'label':label,'H_scale':scaleH,'HM_scale':scaleHM,'env_T_end_scale':scaleT,'env_C_end_scale':scaleC,'N_intervals':N}
        for case,fam,shr in [('Q23','Q23',False),('Q4','Q4',True)]:
            m=dm.DryingModel(tab,fam,shr,N=N); sol=dm.integrate_case(m,fixed_end=None)
            root=sol.root; strict=sol.strict_end
            out[case]={'status':sol.status,'root_time_s':root,'root_time_h':None if root is None else root/3600,'strict_end_time_s':strict,'strict_end_time_h':None if strict is None else strict/3600,'radius_at_strict_m':None if strict is None else float(m.radius(strict)),'diagnostics':sol.diagnostics}
        return out
    finally: dm.H,dm.HM=oldH,oldHM
def main():
    cases=[]
    for x in (.8,1.,1.2): cases.append(run(f'H_{x:.1f}',scaleH=x))
    for x in (.8,1.,1.2): cases.append(run(f'HM_{x:.1f}',scaleHM=x))
    for x in (.95,1.,1.05): cases.append(run(f'envT_{x:.2f}',scaleT=x))
    for x in (.95,1.,1.05): cases.append(run(f'envC_{x:.2f}',scaleC=x))
    for n in (480,960,1920): cases.append(run(f'N_{n}',N=n))
    data={'baseline':BASE,'cases':cases,'method':'independent runtime perturbations; baseline result files unchanged'}
    OUT.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8'); print(OUT)
if __name__=='__main__': main()

