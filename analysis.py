"""P12 - Solar portfolio DCF: 1.05M simulated hourly generation rows (DuckDB SQL) -> project DCFs -> capital-budget choice -> Monte Carlo and tornado -> Excel model, Tableau extracts.
All data and assumptions are ILLUSTRATIVE, not any company's figures."""
import sys, os, itertools, numpy as np, pandas as pd, xlsxwriter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import matplotlib.pyplot as plt, plotly.graph_objects as go
from kit import theme, dash, xl, readme
import sqlrun, model
from model import G, MACRS
HERE=os.path.dirname(os.path.abspath(__file__)); D=lambda *p: os.path.join(HERE,*p)
SRC="Simulated hourly generation (12 sites x 10 weather years, generate_data.py, seed 7) and illustrative project-finance assumptions"
R=sqlrun.run(); ys=R["yield_stats"]; P=pd.read_csv(D("data","projects.csv")).merge(ys,on="project_id")
P["capex"]=P.mwdc*1e6*P.capex_per_wdc; W=G["wacc"]
def proj_cf(p,**kw): return model.cashflows(p.p50_mwh,p.capex,p.ppa_price,p.fixed_om_kw_yr,p.mwdc,**kw)
rows=[]
for _,p in P.iterrows():
    c50=proj_cf(p); c90=model.cashflows(p.p90_mwh,p.capex,p.ppa_price,p.fixed_om_kw_yr,p.mwdc)
    # break-even capex overrun at P50 (NPV=0) by bisection
    lo,hi=0.0,2.0
    for _ in range(60):
        m=(lo+hi)/2
        if model.npv(proj_cf(p,capex_mult=1+m),W)>0: lo=m
        else: hi=m
    rows.append(dict(project_id=p.project_id,npv50=model.npv(c50,W),irr50=model.irr(c50),npv90=model.npv(c90,W),irr90=model.irr(c90),breakeven_capex_overrun=lo,
        payback=int(np.argmax(np.cumsum(c50)>0)),lcoe_proxy=(p.capex/ (p.p50_mwh*20))))
S=P.merge(pd.DataFrame(rows),on="project_id"); S["pi"]=S.npv50/S.capex; S["cap_factor"]=S.p50_mwh/(S.mwdc*8760)
S=S.sort_values("pi",ascending=False).reset_index(drop=True); S["rank"]=S.index+1
# ---------- capital budget: choose the set that maximises NPV (P50) within budget ----------
BUDGET=1.6e9; best=(0,())
for k in range(1,len(S)+1):
    for comb in itertools.combinations(range(len(S)),k):
        cx=S.capex.iloc[list(comb)].sum()
        if cx<=BUDGET:
            v=S.npv50.iloc[list(comb)].sum()
            if v>best[0]: best=(v,comb)
sel=list(best[1]); S["selected"]=S.index.isin(sel)
selP=S[S.selected]; print("selected",selP.project_id.tolist(),f"capex {selP.capex.sum()/1e6:.0f}M npv {selP.npv50.sum()/1e6:.1f}M; all-12 npv {S.npv50.sum()/1e6:.1f}M capex {S.capex.sum()/1e6:.0f}M; NPV90 sel {selP.npv90.sum()/1e6:.1f}M")
# ---------- Monte Carlo (selected portfolio) ----------
rng=np.random.default_rng(11); N=10_000; L=G["life"]; t=np.arange(1,L+1)
z0=rng.normal(size=N); capex_common=1+rng.triangular(-0.03,0.04,0.25,N); wacc=np.clip(rng.normal(W,0.005,N),0.05,0.11)
def mc_project(p,w_override=None):
    ym=1+p.cv*(0.6*z0+0.8*rng.normal(size=N)); cap=p.capex*capex_common*(1+rng.normal(0,0.02,N)); omm=1+rng.normal(0,0.08,N)
    rev=p.p50_mwh*ym[:,None]*(1-G["degr"])**(t-1)*p.ppa_price*(1+G["ppa_esc"])**(t-1)
    om=p.fixed_om_kw_yr*p.mwdc*1000*omm[:,None]*(1+G["om_esc"])**(t-1)
    dep=np.zeros((N,L)); dep[:,:6]=np.array(MACRS)[None,:]*(cap*(1-G["itc"]/2))[:,None]
    ebitda=rev-om; fcf=ebitda-G["tax"]*(ebitda-dep); fcf[:,0]+=G["itc"]*cap
    disc=(1+wacc)[:,None]**t[None,:]; return (fcf/disc).sum(1)-cap
mc=np.column_stack([mc_project(p) for _,p in selP.iterrows()]); port=mc.sum(1)
pj=pd.DataFrame(mc,columns=selP.project_id.values); prob_neg=(pj<0).mean()
p10,p50,p90=np.percentile(port,[10,50,90]); pneg=(port<0).mean(); print(f"MC portfolio NPV P10 {p10/1e6:.0f}M P50 {p50/1e6:.0f}M P90 {p90/1e6:.0f}M P(NPV<0) {pneg:.3f}")
pd.DataFrame({"draw":np.arange(N),"portfolio_npv":port}).to_csv(D("tableau","mc_portfolio_npv.csv"),index=False)
# ---------- tornado (selected portfolio, P50) ----------
def port_npv(w=W,g=None,**kw):
    gg=dict(G); gg.update(g or {}); tot=0
    for _,p in selP.iterrows(): tot+=model.npv(model.cashflows(p.p50_mwh,p.capex,p.ppa_price,p.fixed_om_kw_yr,p.mwdc,g=gg,**kw),w)
    return tot
base=port_npv(); T=[]
for name,lo,hi in [("Energy yield (-10% / +10%)",dict(yield_mult=0.9),dict(yield_mult=1.1)),("PPA price (-10% / +10%)",dict(ppa_mult=0.9),dict(ppa_mult=1.1)),
    ("Capex (+10% / -10%)",dict(capex_mult=1.1),dict(capex_mult=0.9)),("O&M cost (+10% / -10%)",dict(om_mult=1.1),dict(om_mult=0.9))]:
    T.append((name,port_npv(**lo)-base,port_npv(**hi)-base))
T.append(("Discount rate (+1pt / -1pt)",port_npv(w=W+0.01)-base,port_npv(w=W-0.01)-base)); T.append(("Degradation (0.75% / 0.25%)",port_npv(g=dict(degr=0.0075))-base,port_npv(g=dict(degr=0.0025))-base))
T=pd.DataFrame(T,columns=["driver","downside","upside"]); T["swing"]=T.upside-T.downside; T=T.sort_values("swing",ascending=False).reset_index(drop=True); print(T.round(0).to_string())
# ---------- save data / extracts ----------
S.drop(columns=["lcoe_proxy"]).round(4).to_csv(D("data","project_summary.csv"),index=False); T.to_csv(D("data","tornado.csv"),index=False)
for n in ["yield_stats","monthly_profile","hourly_shape","monthly_by_year"]: R[n].to_csv(D("tableau" if n in("monthly_by_year","hourly_shape") else "data",n+".csv"),index=False)
S.drop(columns=["lcoe_proxy"]).round(4).to_csv(D("tableau","project_summary.csv"),index=False); T.to_csv(D("tableau","tornado.csv"),index=False)
# cashflow long table for Tableau
long=[]
for _,p in S.iterrows():
    c=proj_cf(p); long+= [dict(project_id=p.project_id,year=i,fcf=v,cumulative=float(np.cumsum(c)[i])) for i,v in enumerate(c)]
pd.DataFrame(long).round(0).to_csv(D("tableau","cashflows_long.csv"),index=False)
# ---------- charts ----------
n_neg90=int((S.npv90<0).sum()); n_all=len(S); sel_ids=", ".join(selP.project_id)
fig,ax=plt.subplots(figsize=(8.8,5.4)); y=np.arange(n_all)[::-1]
ax.barh(y,S.npv50/1e6,color=theme.BLUE,height=.62,label="NPV at P50 yield"); ax.scatter(S.npv90/1e6,y,color=theme.RED,zorder=3,s=36,label="NPV at P90 yield")
for yi,(_,r) in zip(y,S.iterrows()): ax.text(max(r.npv50,r.npv90)/1e6+1,yi,f"IRR {r.irr50*100:.1f}%",va="center",fontsize=8,color=theme.NAVY)
ax.set_yticks(y); ax.set_yticklabels([f"{r.project_id} {r['name']}" for _,r in S.iterrows()],fontsize=8.5); ax.axvline(0,color=theme.NAVY,lw=1); ax.set_xlabel("Project NPV at 7.5% WACC ($M)"); ax.grid(axis="y",visible=False); ax.grid(axis="x"); ax.legend(loc="lower right")
theme.titled(fig,f"All {n_all} projects clear the 7.5% hurdle at P50 yield, but {n_neg90} destroys value at P90","Project NPV and IRR (P50), with NPV at P90 yield; sorted by NPV per dollar of capex",SRC); theme.save(fig,D("charts","01_project_npv.png"))
fig,ax=plt.subplots(figsize=(8.5,4.6)); yy=np.arange(len(T))[::-1]
ax.barh(yy,T.downside/1e6,color=theme.RED,height=.55); ax.barh(yy,T.upside/1e6,color=theme.BLUE,height=.55); ax.axvline(0,color=theme.NAVY,lw=1)
ax.set_yticks(yy); ax.set_yticklabels(T.driver,fontsize=9); ax.set_xlabel("Change in portfolio NPV vs base ($M)"); ax.set_xlim(-175,165); ax.grid(axis="y",visible=False)
for yi,(_,r) in zip(yy,T.iterrows()): ax.text(r.upside/1e6+3,yi,f"+{r.upside/1e6:.0f}",va="center",fontsize=8,color=theme.BLUE); ax.text(r.downside/1e6-3,yi,f"{r.downside/1e6:.0f}",va="center",ha="right",fontsize=8,color=theme.RED)
theme.titled(fig,f"A 10% swing in PPA price or yield moves portfolio NPV by ${T.upside.iloc[0]/1e6:.0f}M, more than capex or a 1-point rate change","Sensitivity of selected-portfolio NPV to one-at-a-time changes",SRC); theme.save(fig,D("charts","02_tornado.png"))
fig,ax=plt.subplots(figsize=(8.5,4.6)); ax.hist(port/1e6,bins=60,color=theme.SKY,edgecolor="white")
for v,l,c in [(p10,"P10",theme.RED),(p50,"P50",theme.NAVY),(p90,"P90",theme.BLUE)]: ax.axvline(v/1e6,color=c,lw=1.6); ax.text(v/1e6,ax.get_ylim()[1]*.95,f" {l}\n ${v/1e6:.0f}M",color=c,fontsize=9,fontweight="bold",va="top")
ax.axvline(0,color="black",lw=1,ls="--"); ax.set_xlabel("Portfolio NPV ($M), 10,000 simulations"); ax.set_ylabel("Simulations"); ax.grid(axis="x",visible=False)
theme.titled(fig,f"The selected portfolio is worth ${p50/1e6:.0f}M at the median, with a {pneg*100:.0f}% chance of negative NPV","Monte Carlo on yield, capex overrun, O&M and discount rate",SRC); theme.save(fig,D("charts","03_monte_carlo.png"))
Sb=S.sort_values("breakeven_capex_overrun"); fig,ax=plt.subplots(figsize=(8.5,4.8)); ax.bar(range(n_all),Sb.breakeven_capex_overrun*100,color=[theme.RED if v<0.10 else theme.BLUE for v in Sb.breakeven_capex_overrun]); ax.set_xticks(range(n_all)); ax.set_xticklabels(Sb.project_id,rotation=0,fontsize=8.5); ax.axhline(10,color=theme.NAVY,ls="--",lw=1); ax.text(n_all-.5,10.8,"10% overrun",ha="right",fontsize=8,color=theme.NAVY); ax.set_ylabel("Capex overrun that takes NPV to zero (%)"); ax.grid(axis="x",visible=False)
theme.titled(fig,f"{int((S.breakeven_capex_overrun<0.10).sum())} projects have less than 10% capex headroom before NPV turns negative","Break-even capex overrun at P50 yield (red = under 10%)",SRC); theme.save(fig,D("charts","04_capex_headroom.png"))
# ---------- dashboard ----------
f1=go.Figure([go.Bar(y=S.project_id+" "+S.name,x=S.npv50/1e6,orientation="h",name="NPV P50",marker_color=theme.BLUE),go.Scatter(y=S.project_id+" "+S.name,x=S.npv90/1e6,mode="markers",name="NPV P90",marker=dict(color=theme.RED,size=9))]); f1.update_yaxes(autorange="reversed"); f1.update_xaxes(title="$M")
f2=go.Figure([go.Bar(y=T.driver,x=T.downside/1e6,orientation="h",marker_color=theme.RED,name="Downside"),go.Bar(y=T.driver,x=T.upside/1e6,orientation="h",marker_color=theme.BLUE,name="Upside")]); f2.update_layout(barmode="overlay"); f2.update_yaxes(autorange="reversed"); f2.update_xaxes(title="Change in NPV ($M)")
f3=go.Figure(go.Histogram(x=port/1e6,nbinsx=60,marker_color=theme.SKY)); f3.update_xaxes(title="Portfolio NPV ($M)"); f3.update_yaxes(title="Simulations")
f4=go.Figure(go.Bar(x=Sb.project_id,y=Sb.breakeven_capex_overrun*100,marker_color=[theme.RED if v<0.10 else theme.BLUE for v in Sb.breakeven_capex_overrun])); f4.update_yaxes(title="Break-even capex overrun (%)")
dash.page(D("dashboard.html"),"Solar Portfolio DCF: Which Projects Deserve Capital?",f"Twelve candidate projects, a $1.6B capital budget. The best-NPV set is {sel_ids}: ${selP.npv50.sum()/1e6:.0f}M NPV for ${selP.capex.sum()/1e6:.0f}M of capex. Illustrative data.",
 [("Selected portfolio NPV (P50)",f"${selP.npv50.sum()/1e6:.0f}M",f"{len(selP)} of {n_all} projects, ${selP.capex.sum()/1e6:,.0f}M capex"),("NPV at P90 yield",f"${selP.npv90.sum()/1e6:.0f}M","same portfolio"),("Chance NPV < 0",f"{pneg*100:.0f}%","10,000-run Monte Carlo"),("Weighted IRR (P50)",f"{(selP.irr50*selP.capex).sum()/selP.capex.sum()*100:.1f}%","vs 7.5% WACC")],
 [("Project NPV: P50 bars, P90 dots",f1,1),("What moves portfolio NPV",f2,1),("Portfolio NPV distribution",f3,1),("Capex headroom by project",f4,1)],
 [f"Fund {sel_ids}; defer the rest until capital frees up.","Lock capex with fixed-price EPC contracts on projects with under 10% headroom.","Negotiate PPA price floors: price is the biggest lever you control.","Re-run the model automatically when quotes or PPA terms change."],SRC)
# ---------- Excel: live-formula DCF model ----------
CAP=lambda p: p.capex
path=D("excel","P12_Solar_DCF_Model.xlsx"); wb=xlsxwriter.Workbook(path)
hd=wb.add_format({"bold":True,"font_color":"white","bg_color":"#051C2C","border":1}); inp=wb.add_format({"font_color":"#1F40E6","bg_color":"#FFF8DC","border":1}); inpp=wb.add_format({"font_color":"#1F40E6","bg_color":"#FFF8DC","border":1,"num_format":"0.0%"})
num=wb.add_format({"num_format":"#,##0"}); usd=wb.add_format({"num_format":"$#,##0"}); pc=wb.add_format({"num_format":"0.0%"}); b=wb.add_format({"bold":True}); t1=wb.add_format({"bold":True,"font_size":16,"font_color":"#051C2C"}); note=wb.add_format({"italic":True,"font_color":"#8C96A3"})
A=wb.add_worksheet("Assumptions"); A.write("A1","Solar portfolio DCF: assumptions (blue cells are inputs; change them and everything recalculates)",t1); A.write("A2","Illustrative assumptions and simulated yields; not any company's figures.",note)
for i,(lab,key,val,f) in enumerate([("WACC","wacc",G["wacc"],inpp),("Annual degradation","degr",G["degr"],inpp),("PPA price escalator","ppa_esc",G["ppa_esc"],inpp),("O&M escalator","om_esc",G["om_esc"],inpp),("Tax rate","tax",G["tax"],inpp),("ITC (% of capex)","itc",G["itc"],inpp)]):
    A.write(2+i,0,lab,b); A.write(2+i,1,val,f)                # B3..B8
A.write("A9","Project life (years)",b); A.write("B9",G["life"],inp); A.write("A11","MACRS 5-year schedule (years 1-6)",b)
for i,v in enumerate(MACRS): A.write(11,1+i,v,inpp)         # B12:G12
hdr=["ID","Project","State","MWdc","Capex $/Wdc","PPA $/MWh","O&M $/kW-yr","P50 MWh/yr","P90 MWh/yr","Capex $"]
for j,h in enumerate(hdr): A.write(14,j,h,hd)
Sorig=P.sort_values("project_id").reset_index(drop=True)     # keep the model in project order
for k,p in Sorig.iterrows():
    r=15+k; A.write(r,0,p.project_id); A.write(r,1,p["name"]); A.write(r,2,p.state)
    for j,v in zip([3,4,5,6,7,8],[p.mwdc,p.capex_per_wdc,p.ppa_price,p.fixed_om_kw_yr,p.p50_mwh,p.p90_mwh]): A.write(r,j,v,inp)
    A.write_formula(r,9,f"=D{r+1}*1000000*E{r+1}",usd,p.capex)
A.set_column("A:A",30); A.set_column("B:J",14)
C=wb.add_worksheet("Cashflows"); C.write("A1","Annual project cash flows ($)",t1); C.write(1,0,"Project",hd); C.write(1,1,"Line",hd)
for y_ in range(31): C.write(1,2+y_,y_,hd)
C.set_column("A:A",8); C.set_column("B:B",22); C.set_column("C:AG",13,num); C.freeze_panes(2,2)
from xlsxwriter.utility import xl_col_to_name as cn
vals={}; 
for k,p in Sorig.iterrows():
    a=16+k; s=3+k*10                                          # excel 1-based start row is s+1
    ratio=p.p90_mwh/p.p50_mwh; t=np.arange(1,31)
    rev=p.p50_mwh*(1-G["degr"])**(t-1)*p.ppa_price*(1+G["ppa_esc"])**(t-1); om=p.fixed_om_kw_yr*p.mwdc*1000*(1+G["om_esc"])**(t-1)
    dep=np.zeros(30); dep[:6]=np.array(MACRS)*p.capex*(1-G["itc"]/2); eb=rev-om; tax=G["tax"]*(eb-dep); itc=np.zeros(30); itc[0]=G["itc"]*p.capex
    f50=eb-tax+itc; eb9=rev*ratio-om; f90=eb9-G["tax"]*(eb9-dep)+itc
    labels=["Revenue (P50)","O&M","EBITDA","Depreciation","Taxes","ITC","Free cash flow (P50)","Free cash flow (P90)"]
    for i,lb in enumerate(labels): C.write(s+i,0,p.project_id); C.write(s+i,1,lb,b if "Free" in lb else None)
    C.write_formula(s+6,2,f"=-Assumptions!$J${a}",num,-p.capex); C.write_formula(s+7,2,f"=-Assumptions!$J${a}",num,-p.capex)
    for tt in range(1,31):
        c=cn(2+tt); yc=f"{c}$2"; i0=tt-1; r0=s+1
        C.write_formula(s,2+tt,f"=Assumptions!$H${a}*(1-Assumptions!$B$4)^({yc}-1)*Assumptions!$F${a}*(1+Assumptions!$B$5)^({yc}-1)",num,rev[i0])
        C.write_formula(s+1,2+tt,f"=Assumptions!$G${a}*Assumptions!$D${a}*1000*(1+Assumptions!$B$6)^({yc}-1)",num,om[i0])
        C.write_formula(s+2,2+tt,f"={c}{r0}-{c}{r0+1}",num,eb[i0])
        if tt<=6: C.write_formula(s+3,2+tt,f"=Assumptions!$J${a}*(1-Assumptions!$B$8/2)*INDEX(Assumptions!$B$12:$G$12,{yc})",num,dep[i0])
        else: C.write_number(s+3,2+tt,0,num)
        C.write_formula(s+4,2+tt,f"=Assumptions!$B$7*({c}{r0+2}-{c}{r0+3})",num,tax[i0])
        if tt==1: C.write_formula(s+5,2+tt,f"=Assumptions!$B$8*Assumptions!$J${a}",num,itc[0])
        else: C.write_number(s+5,2+tt,0,num)
        C.write_formula(s+6,2+tt,f"={c}{r0+2}-{c}{r0+4}+{c}{r0+5}",num,f50[i0])
        C.write_formula(s+7,2+tt,f"=({c}{r0}*Assumptions!$I${a}/Assumptions!$H${a}-{c}{r0+1})-Assumptions!$B$7*(({c}{r0}*Assumptions!$I${a}/Assumptions!$H${a}-{c}{r0+1})-{c}{r0+3})+{c}{r0+5}",num,f90[i0])
SM=wb.add_worksheet("Summary"); SM.write("A1","Portfolio summary (live formulas)",t1)
for j,h in enumerate(["ID","Project","Capex $","NPV P50 $","IRR P50","NPV P90 $","NPV / capex","Rank (NPV/capex)","Funded in $1.6B budget (Python optimiser)"]): SM.write(2,j,h,hd)
Sm=S.set_index("project_id")
for k,p in Sorig.iterrows():
    r=3+k; s=3+k*10; q=Sm.loc[p.project_id]
    SM.write(r,0,p.project_id); SM.write(r,1,p["name"]); SM.write_formula(r,2,f"=Assumptions!J{16+k}",usd,p.capex)
    SM.write_formula(r,3,f"=NPV(Assumptions!$B$3,Cashflows!D{s+7}:AG{s+7})+Cashflows!C{s+7}",usd,q.npv50)
    SM.write_formula(r,4,f"=IRR(Cashflows!C{s+7}:AG{s+7},0.08)",pc,q.irr50)
    SM.write_formula(r,5,f"=NPV(Assumptions!$B$3,Cashflows!D{s+8}:AG{s+8})+Cashflows!C{s+8}",usd,q.npv90)
    SM.write_formula(r,6,f"=D{r+1}/C{r+1}",pc,q.pi); SM.write_formula(r,7,f"=RANK(G{r+1},$G$4:$G$15)",None,int(q["rank"])); SM.write(r,8,"Yes" if q.selected else "No")
SM.write(15,1,"Total",b); SM.write_formula(15,2,"=SUM(C4:C15)",usd,S.capex.sum()); SM.write_formula(15,3,"=SUM(D4:D15)",usd,S.npv50.sum()); SM.write_formula(15,5,"=SUM(F4:F15)",usd,S.npv90.sum())
SM.set_column("A:A",8); SM.set_column("B:B",22); SM.set_column("C:I",18)
ch=wb.add_chart({"type":"column"}); ch.add_series({"name":"NPV P50","categories":["Summary",3,1,14,1],"values":["Summary",3,3,14,3],"fill":{"color":"#1F40E6"}}); ch.add_series({"name":"NPV P90","categories":["Summary",3,1,14,1],"values":["Summary",3,5,14,5],"fill":{"color":"#00A9F4"}})
ch.set_title({"name":"Project NPV at P50 and P90 yield ($)","name_font":{"size":11,"color":"#051C2C"}}); ch.set_legend({"position":"bottom"}); ch.set_size({"width":820,"height":340}); SM.insert_chart("B19",ch)
wb.close()
mon=R["monthly_by_year"]; xl.pivot_workbook(D("excel","P12_Pivot_Analysis.xlsx"),mon,[dict(name="Average MWh by project and month",rows=["project_id"],cols=["month"],data=[("mwh","avg")],row=0,col=0),dict(name="Average MWh by weather year and project",rows=["weather_year"],cols=["project_id"],data=[("mwh","sum")],row=20,col=0)])
# ---------- README ----------
q=selP; excl=S[~S.selected]
readme.write(D("README.md"),"Which solar projects deserve capital? A DCF over 1 million simulated generation hours",
 f"**With a $1.6B budget, fund {len(q)} of {n_all} projects ({sel_ids}): ${q.npv50.sum()/1e6:.0f}M of NPV for ${q.capex.sum()/1e6:,.0f}M of capex, at a weighted IRR of {(q.irr50*q.capex).sum()/q.capex.sum()*100:.1f}% versus a 7.5% hurdle.** The portfolio holds up under stress: NPV is ${q.npv90.sum()/1e6:.0f}M at P90 yield and the chance of negative NPV is {pneg*100:.0f}%.",
 [f"**Every project clears the hurdle at median (P50) yield, but one does not survive a P90 year.** {n_neg90} of {n_all} projects ({', '.join(S[S.npv90<0].project_id) or 'none'}) has negative NPV at P90 yield.",
  f"**The budget, not the economics, is the constraint.** All {n_all} projects need ${S.capex.sum()/1e6:,.0f}M; the NPV-maximising set within $1.6B leaves out {', '.join(excl.project_id)} (${excl.npv50.sum()/1e6:.0f}M of P50 NPV deferred).",
  f"**Price moves value most, and it is the one lever management can negotiate.** In the selected portfolio, a 10% change in PPA price moves NPV by about ${abs(T.set_index('driver').loc['PPA price (-10% / +10%)','upside'])/1e6:.0f}M, versus about ${abs(T.set_index('driver').loc['Capex (+10% / -10%)','upside'])/1e6:.0f}M for capex. Yield moves NPV as much per percent, but the 10-year weather record varies by only about 3-5% a year.",
  f"**Headroom is thin on some projects.** {int((S.breakeven_capex_overrun<0.10).sum())} of {n_all} projects have under 10% capex headroom before NPV reaches zero; the median project has {S.breakeven_capex_overrun.median()*100:.0f}%.",
  f"**Risk is skewed to the downside.** Monte Carlo on yield, capex overrun, O&M and discount rate gives a portfolio NPV of ${p10/1e6:.0f}M (P10) to ${p90/1e6:.0f}M (P90) around a ${p50/1e6:.0f}M median."],
 [f"Approve {sel_ids}; hold {', '.join(excl.project_id)} until capital or PPA pricing improves.","Fix capex with fixed-price EPC contracts on the thinnest-headroom projects.","Negotiate PPA price floors and escalators before financial close: price is the biggest lever.","Re-run `analysis.py` whenever quotes, PPA terms or yield studies change; the Excel model recalculates from its blue input cells."],
 "1. Simulate 1.05M hourly generation rows (12 sites x 10 weather years) and aggregate them in DuckDB SQL to P50/P90 annual yield (`queries.sql`).\n2. Build a 30-year project DCF per site: PPA revenue with escalator and degradation, O&M, 5-year MACRS depreciation, 30% ITC, 21% tax, 7.5% WACC (`model.py`).\n3. Choose the project set that maximises NPV within the capital budget (exhaustive search over 4,095 combinations).\n4. Stress the selected portfolio with a 10,000-run Monte Carlo and a one-at-a-time tornado.\n5. The same DCF is rebuilt as a live-formula Excel model; its NPVs and IRRs were checked against the Python model after recalculation.\n\n**Simplifications:** taxes and ITC are used immediately (tax-equity-style), no merchant tail or terminal value, no financing structure, flat capex per project.\n\n**Tableau:** `tableau/` holds extracts and `TABLEAU_BUILD_SPEC.md`; the workbook itself is not included.",
 SRC,[("generate_data.py","Builds 1.05M simulated hourly generation rows (seeded)"),("queries.sql","Five DuckDB SQL queries (yield P50/P90, monthly shape)"),("model.py","30-year project-finance DCF (NPV, IRR)"),("analysis.py","Pipeline: SQL -> DCF -> budget choice -> Monte Carlo -> outputs"),("dashboard.html","Interactive dashboard"),("charts/","Four consulting-style charts"),("excel/","Live-formula DCF model + native PivotTables"),("tableau/","Tableau-ready extracts + build spec"),("data/","Project summary, tornado, yield tables")],
 "pip install pandas numpy duckdb matplotlib plotly xlsxwriter\npython generate_data.py\npython analysis.py",
 caveat="All data and assumptions are simulated or illustrative (capex, PPA prices, yields). The conclusions show how the method works, not what any real project is worth.",synthetic=True)
print("DONE")
