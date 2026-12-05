"""Project-finance DCF for utility-scale solar. Same logic as the Excel workbook (checked against it by LibreOffice recalculation)."""
import numpy as np
G=dict(life=30,degr=0.005,ppa_esc=0.02,om_esc=0.025,tax=0.21,itc=0.30,wacc=0.075)
MACRS=[0.20,0.32,0.192,0.1152,0.1152,0.0576]
def cashflows(mwh,capex,ppa,om_kw_yr,mwdc,g=G,yield_mult=1.0,ppa_mult=1.0,om_mult=1.0,capex_mult=1.0):
    """Returns the array [CF0..CF30]. Taxes can be negative (tax benefits assumed usable immediately: tax-equity-style simplification)."""
    L=g["life"]; t=np.arange(1,L+1); cap=capex*capex_mult
    rev=mwh*yield_mult*(1-g["degr"])**(t-1)*ppa*ppa_mult*(1+g["ppa_esc"])**(t-1)
    om=om_kw_yr*mwdc*1000*om_mult*(1+g["om_esc"])**(t-1)
    dep=np.zeros(L); basis=cap*(1-g["itc"]/2); dep[:len(MACRS)]=np.array(MACRS)*basis
    ebitda=rev-om; tax=g["tax"]*(ebitda-dep); itc=np.zeros(L); itc[0]=g["itc"]*cap
    return np.concatenate([[-cap],ebitda-tax+itc])
def npv(cf,w): return float(np.sum(cf/(1+w)**np.arange(len(cf))))
def irr(cf):
    lo,hi=-0.5,1.0
    f=lambda r: np.sum(cf/(1+r)**np.arange(len(cf)))
    if f(lo)*f(hi)>0: return float("nan")
    for _ in range(100):
        m=(lo+hi)/2
        if f(lo)*f(m)<=0: hi=m
        else: lo=m
    return (lo+hi)/2
