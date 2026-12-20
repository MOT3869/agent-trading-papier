from bt import *
res={}
for s in ["BTC-USD","ETH-USD"]:
    d=load(s); c=d.close
    P=pd.DataFrame({s:c,"CASH":1.0})
    W=pd.DataFrame(0.0,index=c.index,columns=P.columns); W[s]=1; res["B&H "+s]=(run_weights(W,P,0.0025),365)
    for n in [20,50,100,200]:
        on=(c>sma(c,n)).astype(float); W=pd.DataFrame({s:on,"CASH":1-on}); res[f"{s} >SMA{n}"]=(run_weights(W,P,0.0025),365)
    # vol targeted SMA ensemble
    on=sum((c>sma(c,n)).astype(float) for n in [20,50,100,200])/4
    W=pd.DataFrame({s:on,"CASH":1-on}); res[f"{s} ensemble SMA"]=(run_weights(W,P,0.0025),365)
    # hourly
    h=load(s,"1h"); hc=h.close; HP=pd.DataFrame({s:hc,"CASH":1.0})
    W=pd.DataFrame({s:1.0,"CASH":0.0},index=hc.index); res[f"H B&H {s}"]=(run_weights(W,HP,0.0025),24*365)
    for f,sl in [(12,48),(24,120),(50,200)]:
        on=(hc.ewm(span=f).mean()>hc.ewm(span=sl).mean()).astype(float); W=pd.DataFrame({s:on,"CASH":1-on})
        res[f"H {s} EMA{f}/{sl}"]=(run_weights(W,HP,0.0025),24*365)
    for n in [24,72,168]:
        hi=h.high.rolling(n).max().shift(1); lo=h.low.rolling(n//2).min().shift(1); pos=0; p=[]
        for i in range(len(hc)):
            if pos==0 and hc.iloc[i]>hi.iloc[i]: pos=1
            elif pos==1 and hc.iloc[i]<lo.iloc[i]: pos=0
            p.append(pos)
        on=pd.Series(p,index=hc.index,dtype=float); W=pd.DataFrame({s:on,"CASH":1-on})
        res[f"H {s} Donchian{n}"]=(run_weights(W,HP,0.0025),24*365)
for per in [("2018-01-01","2030"),("2022-01-01","2030"),("2025-01-01","2030")]:
    print("==",per); print(pd.DataFrame({k:stats(v.loc[per[0]:per[1]],ppy) for k,(v,ppy) in res.items() if len(v.loc[per[0]:per[1]])>100}).T.to_string())
