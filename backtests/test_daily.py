from bt import *
U=["SPY","QQQ","IWM","EFA","EEM","GLD","TLT","IEF","SHY"]
P=pd.concat({s:load(s).close for s in U},axis=1).dropna()
print("periode",P.index[0].date(),P.index[-1].date())
res={}
def W0(): return pd.DataFrame(0.0,index=P.index,columns=P.columns)
# benchmarks
for s in ["SPY","QQQ"]:
    W=W0(); W[s]=1; res["B&H "+s]=run_weights(W,P)
# trend SMA200
for s in ["SPY","QQQ"]:
    W=W0(); on=P[s]>sma(P[s],200); W[s]=on.astype(float); W["SHY"]=(~on).astype(float); res["Trend200 "+s]=run_weights(W,P)
# rotation momentum monthly top-k with abs filter
risk=["SPY","QQQ","IWM","EFA","EEM","GLD","TLT"]
for k in [1,2,3]:
  for lb in [63,126,252]:
    mom=P[risk].pct_change(lb); W=W0()
    me=P.index.to_series().groupby(P.index.to_period("M")).transform("max")==P.index.to_series()
    last=None
    for t in P.index:
        if me[t] or last is None:
            m=mom.loc[t].dropna()
            if len(m)<len(risk): last=pd.Series({"SHY":1.0}); 
            else:
                top=m.sort_values(ascending=False).index[:k]; w={}
                for a in top:
                    ok=m[a]>0 and P.loc[t,a]>sma(P[a],200).loc[t]
                    w[a if ok else "SHY"]=w.get(a if ok else "SHY",0)+1/k
                last=pd.Series(w)
        for a,v in last.items(): W.loc[t,a]=v
    res[f"Rotation k{k} lb{lb}"]=run_weights(W,P)
# RSI2 mean reversion with trend filter, on SPY/QQQ (split 50/50 if both)
for th in [5,10]:
  for s in ["SPY","QQQ"]:
    c=P[s]; r=rsi(c,2); W=W0(); pos=0
    entry=(r<th)&(c>sma(c,200)); ex=(c>sma(c,5))
    p=pd.Series(0.0,index=P.index)
    for i,t in enumerate(P.index):
        if pos==0 and entry.iloc[i]: pos=1
        elif pos==1 and ex.iloc[i]: pos=0
        p.iloc[i]=pos
    W[s]=p; W["SHY"]=1-p; res[f"RSI2<{th} {s}"]=run_weights(W,P)
for split in [("2007-01-01","2015-12-31"),("2016-01-01","2026-12-31"),("2021-12-17","2026-12-31")]:
    print("\n==",split)
    rows={k:stats(v.loc[split[0]:split[1]]) for k,v in res.items()}
    print(pd.DataFrame(rows).T.to_string())
