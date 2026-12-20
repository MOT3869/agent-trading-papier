from bt import *
import sys
LAG=int(sys.argv[1]) if len(sys.argv)>1 else 1
U=["SPY","QQQ","IWM","EFA","EEM","GLD","TLT","SHY","BTC-USD"]
P=pd.concat({s:load(s).close for s in U},axis=1)
P=P[P.SPY.notna()].ffill()
def runw(W,cost):
    W=W.shift(LAG).fillna(0); R=P.pct_change().fillna(0); turn=W.diff().abs().sum(axis=1).fillna(0)
    return (W*R).sum(axis=1)-turn*cost
W0=lambda: pd.DataFrame(0.0,index=P.index,columns=P.columns)
risk=["SPY","QQQ","IWM","EFA","EEM","GLD","TLT"]
me=P.index.to_series().groupby(P.index.to_period("M")).transform("max")==P.index.to_series()
A=W0()
for lb in [63,126,252]:
    mom=P[risk].pct_change(lb); s200=P[risk].rolling(200).mean(); last={"SHY":1.0}
    rows=[]
    for t in P.index:
        if me[t]:
            m=mom.loc[t]
            if m.notna().sum()==len(risk):
                last={}
                for a in m.sort_values(ascending=False).index[:3]:
                    k=a if (m[a]>0 and P.loc[t,a]>s200.loc[t,a]) else "SHY"; last[k]=last.get(k,0)+1/3
        rows.append(last)
    A+=pd.DataFrame(rows,index=P.index).reindex(columns=P.columns).fillna(0)/3
B=W0()
for s in ["SPY","QQQ","IWM"]:
    c=P[s]; r=rsi(c,2); ent=(r<10)&(c>sma(c,200)); ex=c>sma(c,5); pos=0; p=[]; held=0
    for i in range(len(c)):
        if pos==0 and ent.iloc[i]: pos=1; held=0
        elif pos==1:
            held+=1
            if ex.iloc[i] or held>=10 or c.iloc[i]<sma(c,200).iloc[i]: pos=0
        p.append(pos)
    B[s]=np.array(p)/3
B["SHY"]=1-B[["SPY","QQQ","IWM"]].sum(axis=1)
C=W0(); c=P["BTC-USD"]; on=sum((c>sma(c,n)).astype(float) for n in [20,50,100,200])/4
C["BTC-USD"]=on.fillna(0)
rA=runw(A,0.0005); rB=runw(B,0.0005); rC=runw(C,0.0025)
spy=P.SPY.pct_change().fillna(0)
mix=0.5*rA+0.3*rB+0.2*rC.where(P["BTC-USD"].notna(),0)
mix_nc=(0.5*rA+0.3*rB)/0.8
out={"A Rotation":rA,"B RSI2 panier":rB,"C BTC tendance":rC,"Mix 50/30/20":mix,"Mix sans crypto":mix_nc,"B&H SPY":spy,"B&H QQQ":P.QQQ.pct_change().fillna(0)}
for per in [("2008-01-01","2015-12-31"),("2016-01-01","2030"),("2021-12-17","2030"),("2025-12-17","2030")]:
    print("== lag",LAG,per); print(pd.DataFrame({k:stats((1+v.loc[per[0]:per[1]]).cumprod()) for k,v in out.items()}).T.to_string())
print("expo moyenne B", round(B[['SPY','QQQ','IWM']].sum(axis=1).mean()*100,1),"%", "trades B/an", round((B[['SPY','QQQ','IWM']].diff().abs()>0).sum().sum()/2/ (len(B)/252),1))
sig=B[["SPY","QQQ","IWM"]]*3; n=sig.sum(axis=1)
B2=W0(); 
for s in ["SPY","QQQ","IWM"]: B2[s]=sig[s]/n.replace(0,1)
B2["SHY"]=(n==0).astype(float)
B3=B2.copy(); idle=(n==0)
for col in P.columns: B3.loc[idle,col]=A.loc[idle,col]
rB2=runw(B2,0.0005); rB3=runw(B3,0.0005)
out2={"B2 RSI2 concentre":rB2,"B3 RSI2 + rotation au repos":rB3,"Mix A50/B3 30/C20":0.5*rA+0.3*rB3+0.2*rC,"Mix A60/B3 25/C15":0.6*rA+0.25*rB3+0.15*rC,"B&H SPY":spy}
for per in [("2008-01-01","2015-12-31"),("2016-01-01","2030"),("2021-12-17","2030"),("2025-12-17","2030")]:
    print("== v2 lag",LAG,per); print(pd.DataFrame({k:stats((1+v.loc[per[0]:per[1]]).cumprod()) for k,v in out2.items()}).T.to_string())
