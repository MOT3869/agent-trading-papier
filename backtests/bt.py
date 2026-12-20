import pandas as pd, numpy as np
def load(s,tf="1d"):
    d=pd.read_csv(f"data/{s}_{tf}.csv"); d.index=pd.to_datetime(d.t,unit="s"); 
    if tf=="1d": d.index=d.index.normalize()
    r=d.adj/d.close
    for c in ["open","high","low","close"]: d[c]=d[c]*r
    return d[~d.index.duplicated(keep="last")]
def stats(eq, ppy=252):
    eq=eq.dropna(); r=eq.pct_change().dropna()
    yrs=len(r)/ppy; cagr=(eq.iloc[-1]/eq.iloc[0])**(1/yrs)-1
    dd=(eq/eq.cummax()-1).min(); sh=r.mean()/r.std()*np.sqrt(ppy) if r.std()>0 else 0
    return dict(CAGR=round(cagr*100,1),MaxDD=round(dd*100,1),Sharpe=round(sh,2),Calmar=round(cagr/abs(dd),2) if dd else 0)
def run_weights(W, P, cost=0.0005):
    # W: target weights decided at close t, applied from close t+1 (simplified next-day close execution)
    W=W.shift(1).fillna(0); R=P.pct_change().fillna(0)
    turn=W.diff().abs().sum(axis=1).fillna(0)
    ret=(W*R).sum(axis=1)-turn*cost
    return (1+ret).cumprod()
def sma(x,n): return x.rolling(n).mean()
def rsi(x,n):
    d=x.diff(); u=d.clip(lower=0).ewm(alpha=1/n,adjust=False).mean(); v=(-d.clip(upper=0)).ewm(alpha=1/n,adjust=False).mean()
    return 100-100/(1+u/v)
