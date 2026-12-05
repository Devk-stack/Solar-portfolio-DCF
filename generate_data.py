"""SIMULATED hourly solar generation: 12 candidate projects x 10 weather years x 8,760 hours (1.05M rows).
Physics-lite: solar elevation by latitude/day/hour x daily cloudiness x weather-year factor. Nothing here is measured data."""
import numpy as np, pandas as pd, os
HERE=os.path.dirname(os.path.abspath(__file__)); rng=np.random.default_rng(7)
PROJ=pd.DataFrame([  # id, name, state, lat, MWdc, capex $/Wdc, target net capacity factor (AC-equivalent on DC), PPA $/MWh, fixed O&M $/kW-yr
 ("P01","Mesquite Flat","TX",31.0,220,1.12,0.255,41),("P02","Llano Ridge","TX",30.3,150,1.18,0.250,43),("P03","Sandhill","NM",34.5,180,1.15,0.275,39),
 ("P04","Cima Basin","CA",35.2,120,1.38,0.280,52),("P05","Prairie Wind Solar","OK",35.5,200,1.14,0.240,42),("P06","Piedmont","NC",35.7,95,1.32,0.205,56),
 ("P07","Delta Farms","MS",33.4,140,1.22,0.215,47),("P08","High Desert","NV",36.5,260,1.20,0.290,40),("P09","Cedar Creek","GA",33.0,110,1.30,0.210,55),
 ("P10","Harvest Plains","KS",38.5,175,1.16,0.235,44),("P11","Gulf Coast","LA",30.2,85,1.35,0.200,58),("P12","Red Mesa","AZ",33.5,240,1.19,0.295,38)],
 columns=["project_id","name","state","lat","mwdc","capex_per_wdc","target_cf","ppa_price"])
PROJ["fixed_om_kw_yr"]=[17.5,17.5,16.5,19,17,20,18,16.5,20,17,21,16.5]
PROJ.to_csv(os.path.join(HERE,"data","projects.csv"),index=False)
Y=10; days=np.arange(365); hours=np.arange(24)
dec=np.deg2rad(23.44)*np.sin(2*np.pi*(days-80)/365)
month=np.minimum(((days)//30.42).astype(int)+1,12)
rows=[]
for _,p in PROJ.iterrows():
    phi=np.deg2rad(p.lat); H=np.deg2rad(15*(hours-12))
    sin_e=np.sin(phi)*np.sin(dec)[:,None]+np.cos(phi)*np.cos(dec)[:,None]*np.cos(H)[None,:]   # 365x24
    clear=np.clip(sin_e,0,None)**1.15
    raw_means=[]; blocks=[]
    for y in range(Y):
        wy=rng.normal(1.0,0.045)                                   # weather-year factor
        k=np.clip(rng.beta(6,2.2,365)*1.12*wy,0.05,1.2)            # daily cloudiness
        hr=np.clip(rng.normal(1,0.06,(365,24)),0.7,1.3)
        g=clear*k[:,None]*hr; blocks.append(g); raw_means.append(g.mean())
    scale=p.target_cf/np.mean(raw_means)                           # calibrate P50 to the project's target capacity factor
    for y,g in enumerate(blocks):
        mwh=np.clip(g*scale,0,1)*p.mwdc                            # MWh per hour (MW x 1h)
        d,h=np.meshgrid(days,hours,indexing="ij")
        rows.append(pd.DataFrame(dict(project_id=p.project_id,weather_year=2017+y,month=np.repeat(month,24),day_of_year=d.ravel()+1,hour=h.ravel(),mwh=np.round(mwh.ravel(),3))))
df=pd.concat(rows,ignore_index=True); out=os.path.join(HERE,"data_raw","hourly_generation.csv"); df.to_csv(out,index=False)
print(f"wrote {len(df):,} hourly rows ({os.path.getsize(out)/1e6:.0f} MB)")
