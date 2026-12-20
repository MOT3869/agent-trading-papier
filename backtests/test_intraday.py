from bt import *
for s in ["SPY","QQQ"]:
    d=pd.read_csv(f"data/{s}_5m.csv"); d.index=pd.DatetimeIndex(pd.to_datetime(d.t,unit="s",utc=True)).tz_convert("America/New_York")
    d["day"]=d.index.date
    for cost in [0.0002,0.0005]:
      out={"ORB30":[],"ORB30 short too":[],"VWAPrev":[]}
      for day,g in d.groupby("day"):
        if len(g)<70: continue
        orh=g.high.iloc[:6].max(); orl=g.low.iloc[:6].min(); rest=g.iloc[6:]
        # long breakout, stop at orl, exit at close
        r=0;rs=0
        br=rest[rest.close>orh]
        if len(br):
            e=br.close.iloc[0]; after=rest.loc[br.index[0]:]
            stop=after[after.low<orl]
            x=orl if len(stop) else after.close.iloc[-1]
            r=x/e-1-2*cost
        bs=rest[rest.close<orl]
        if len(bs):
            e=bs.close.iloc[0]; after=rest.loc[bs.index[0]:]; stop=after[after.high>orh]
            x=orh if len(stop) else after.close.iloc[-1]; rs=e/x-1-2*cost
        out["ORB30"].append(r); out["ORB30 short too"].append(r+rs)
        # mean reversion: buy when price 0.5% below VWAP, exit at VWAP or close
        vw=(g.close*g.volume).cumsum()/g.volume.cumsum(); dev=g.close/vw-1; rr=0
        idx=np.where(dev.values<-0.004)[0]
        if len(idx):
            i=idx[0]; e=g.close.iloc[i]; back=np.where(dev.values[i:]>=0)[0]
            x=g.close.iloc[i+back[0]] if len(back) else g.close.iloc[-1]; rr=x/e-1-2*cost
        out["VWAPrev"].append(rr)
      for k,v in out.items():
        v=np.array(v); print(s,f"cout {cost*1e4:.0f}pb",k,"jours",len(v),"total %",round((np.prod(1+v)-1)*100,2),"jours gagnants",int((v>0).sum()),"perdants",int((v<0).sum()))
    bh=d.close.iloc[-1]/d.close.iloc[0]-1; print(s,"B&H meme periode %",round(bh*100,2), d.index[0].date(), d.index[-1].date())
