import os
import paths
_K = "diagnoza_gesty/b1"
TU = paths.wyniki(_K); CACHE = paths.cache(_K)
import pickle, glob, os, numpy as np, pandas as pd, datetime as dt
from collections import Counter
DNI = ["1710","2410","1311","1411sw","1411og","1511sw","1511og"]
def hms(t): return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%H:%M:%S")
def ts_s(s): return dt.datetime.strptime(s.strip(), "%Y-%m-%d %H:%M:%S").replace(tzinfo=dt.timezone.utc).timestamp()
rows=[]
print("== K1 zegar: [system] vs [GNSS]")
for dz in DNI:
    for p in sorted(glob.glob(f"{CACHE}/{dz}_g*.pkl")):
        o=pickle.load(open(p,"rb")); g=o["gga"]; lg=o["log"]
        kon=ts_s(lg["koniec UTC"]); st=ts_s(lg["start UTC"]); trw=float(lg["trwanie"].split()[0])
        braki=int(round(g[-1]-g[0]))+1-len(g)
        d_end=kon-g[-1]; d_start=g[0]-(kon-trw)
        px=o.get("px",{}).get("utc_minus_gnss",(np.nan,)*3)
        rows.append(dict(dzien=dz,sesja=o["sesja"],start_sys=hms(st),pierwszy_GGA=hms(g[0]),koniec_sys=hms(kon),ostatni_GGA=hms(g[-1]),
             trwanie=trw,n_GGA=len(g),braki_GGA=braki,koniec_minus_ostGGA=d_end,pierwszyGGA_minus_startpetli=round(d_start,1),
             msm_minus_gga=dict(o["msm_minus_gga"]),px_utc_minus_gnss_med=px[0],px_min=px[1],px_max=px[2]))
T=pd.DataFrame(rows); pd.set_option("display.width",250); pd.set_option("display.max_columns",30)
print(T.drop(columns=["start_sys","pierwszy_GGA"]).to_string(index=False))
T.to_csv(os.path.join(TU, "K1_zegar.csv"),index=False)
print("\n== order in the stream (1 epoch, middle of the session)")
for dz in ("2410","1311","1511og"):
    o=pickle.load(open(sorted(glob.glob(f"{CACHE}/{dz}_g*.pkl"))[0],"rb")); print(dz, " ".join(o["tokeny"][:60]))
print("\n== K2 rozdzielczosc")
for dz in DNI:
    cg=Counter(); cm=Counter(); cp=Counter()
    for p in sorted(glob.glob(f"{CACHE}/{dz}_g*.pkl")):
        o=pickle.load(open(p,"rb")); cg+=o["ulamki_gsv"]; cm+=o["ulamki_msm"]; cp+=o.get("px",{}).get("ulamki",Counter())
    nm=sum(cm.values()); npx=sum(cp.values())
    print(dz,"GSV ulamki:",dict(cg),"| MSM DF408 (x/16):",{k:round(v/nm,3) for k,v in sorted(cm.items())},"| Pixel: roznych czesci ulamkowych",len(cp),"top",[(k,round(v/npx,3)) for k,v in cp.most_common(4)])
import pickle, glob, numpy as np, pandas as pd
DNI = ["1710","2410","1311","1411sw","1411og","1511sw","1511og"]
pd.set_option("display.width",250); pd.set_option("display.max_columns",40)
print("== K3: GSV (time = last GGA, as in common.py) vs MSM7 DF408 (time from TOW). agreement[lag] = share of samples gsv(t) == msm(t+lag)")
r3=[]
for dz in DNI:
    for p in sorted(glob.glob(f"{CACHE}/{dz}_g*.pkl")):
        o=pickle.load(open(p,"rb")); g=o["cn_gsv"]; m=o["cn_msm"]
        wsp=[c for c in g.columns if c in m.columns]
        idx=np.arange(int(g.index.min()),int(g.index.max())+1)
        G=g.reindex(idx)[wsp].to_numpy(float)
        row=dict(dzien=dz,sesja=o["sesja"],wspolnych=len(wsp),tylko_gsv=len(g.columns)-len(wsp),tylko_msm=len(m.columns)-len(wsp))
        for lag in (-2,-1,0,1,2):
            M=m.reindex(idx+lag)[wsp].to_numpy(float)
            ok=np.isfinite(G)&np.isfinite(M)
            row[f"zg{lag:+d}"]=round(float(np.mean(G[ok]==M[ok])),3)

            dG=np.vstack([np.full((1,G.shape[1]),np.nan),np.diff(G,axis=0)]); dM=np.vstack([np.full((1,M.shape[1]),np.nan),np.diff(M,axis=0)])
            ch=np.isfinite(dG)&np.isfinite(dM)&(dG!=0)
            row[f"zm{lag:+d}"]=round(float(np.mean(dG[ch]==dM[ch])),3)
        r3.append(row)
R3=pd.DataFrame(r3); print(R3.to_string(index=False)); R3.to_csv(os.path.join(TU, "K3_gsv_vs_msm.csv"),index=False)

print("\n== K4: z-score jak gpsense_gesty.przygotuj (sd spoczynku; sd<=0,1 -> sygnal odpada; z = X/sd obciete do +-6)")
r4=[]; SD={}
for dz in DNI:
    for p in sorted(glob.glob(f"{CACHE}/{dz}_g*.pkl")):
        o=pickle.load(open(p,"rb"))
        for dev in ("LC29H","Pixel"):
            if f"X_{dev}" not in o: continue
            X=o[f"X_{dev}"].astype(float); Xs=o[f"Xs_{dev}"].astype(float); S=X.shape[2]
            mat=o["cn_gsv"] if dev=="LC29H" else o["px"]["cn"]
            sd=np.nanstd(Xs.reshape(-1,S),0)
            obec=np.mean(np.isfinite(X[:,0,:]),0)
            akt=obec>=0.5
            odp=akt&~(sd>0.1)
            sd2=sd.copy(); sd2[~(sd>0.1)]=np.nan
            Z=X/sd2; fin=np.isfinite(Z)
            SD[(dz,o["sesja"],dev)]=sd[akt&(sd>0.1)]
            v=mat.to_numpy(float); v=v[np.isfinite(v)]
            xf=X[np.isfinite(X)]
            r4.append(dict(dzien=dz,sesja=o["sesja"],urz=dev,sygnalow=S,z_pokryciem=int(akt.sum()),odpada_sd=int(odp.sum()),
                 sd_med=round(float(np.nanmedian(sd[akt])),2),sd_p10=round(float(np.nanpercentile(sd[akt],10)),2),sd_p90=round(float(np.nanpercentile(sd[akt],90)),2),
                 z_obciete=round(float(np.mean(np.abs(Z[fin])>=6)),4),z_gt2=round(float(np.mean(np.abs(Z[fin])>2)),3),
                 X_zero=round(float(np.mean(xf==0)),3),X_abs_le05=round(float(np.mean(np.abs(xf)<=0.5)),3),X_abs_ge2=round(float(np.mean(np.abs(xf)>=2)),3),
                 cn0_med=round(float(np.median(v)),1),cn0_p10=round(float(np.percentile(v,10)),1),
                 na_dnie=round(float(np.mean(np.isin(np.round(v,2),(10.51,11.01)))),3) if dev=="Pixel" else np.nan))
R4=pd.DataFrame(r4); print(R4.to_string(index=False)); R4.to_csv(os.path.join(TU, "K4_zscore.csv"),index=False)
pickle.dump(SD,open(CACHE + "/_sd.pkl","wb"))
print("\nper day and device (means over sessions):")
print(R4.groupby(["dzien","urz"],sort=False)[["z_pokryciem","odpada_sd","sd_med","z_obciete","z_gt2","X_zero","X_abs_ge2","cn0_med","na_dnie"]].mean().round(3).to_string())

print("\n== K4b: gesture window energy vs rest; K1b: missing epochs")
rows=[]; gaps=[]
for dz in DNI:
    for p in sorted(glob.glob(f"{CACHE}/{dz}_g*.pkl")):
        o=pickle.load(open(p,"rb"))
        g=np.round(o["gga"]).astype(int); miss=sorted(set(range(g[0],g[-1]+1))-set(g.tolist()))
        t=o["fazy_t"]; i=np.floor(t).astype(int)
        hit=sum(any((m>=a-1)and(m<=a+6) for m in miss) for a in i)
        gaps.append(dict(dzien=dz,sesja=o["sesja"],brak_epok=len(miss),powtorzen=len(t),powt_z_dziura=hit))
        for dev in ("LC29H","Pixel"):
            if f"X_{dev}" not in o: continue
            X=o[f"X_{dev}"].astype(float); Xs=o[f"Xs_{dev}"].astype(float); S=X.shape[2]
            sd=np.nanstd(Xs.reshape(-1,S),0); akt=(np.mean(np.isfinite(X[:,0,:]),0)>=0.5)&(sd>0.1)
            Z=X[:,:,akt]/sd[akt]; Zs=Xs[:,:,akt]/sd[akt]
            rms=lambda A: np.sqrt(np.nanmean(A**2,axis=(0,1)))
            rows.append(dict(dzien=dz,sesja=o["sesja"],urz=dev,n_spokoj=len(Xs),
                 gest_z_gt2=round(float(np.nanmean(np.abs(Z)>2)),3),spokoj_z_gt2=round(float(np.nanmean(np.abs(Zs)>2)),3),
                 rms_gest_dB=round(float(np.nanmedian(rms(X[:,:,akt]))),2),rms_spokoj_dB=round(float(np.nanmedian(rms(Xs[:,:,akt]))),2),
                 stosunek=round(float(np.nanmedian(rms(X[:,:,akt])/rms(Xs[:,:,akt]))),2)))
R=pd.DataFrame(rows); print(R.to_string(index=False)); R.to_csv(os.path.join(TU, "K4b_gest_vs_spokoj.csv"),index=False)
G=pd.DataFrame(gaps); print(G[G.brak_epok>0].to_string(index=False)); G.to_csv(os.path.join(TU, "K1b_braki_epok.csv"),index=False)
print(R.groupby(["sesja","urz"])[["gest_z_gt2","spokoj_z_gt2","rms_gest_dB","rms_spokoj_dB","stosunek"]].agg(["min","median","max"]).round(2).to_string())
