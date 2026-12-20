import json, sys, urllib.request, csv, os
os.makedirs("data", exist_ok=True)
def get(sym, rng, interval, out):
    url=f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?{rng}&interval={interval}&includeAdjustedClose=true"
    req=urllib.request.Request(url, headers={"User-Agent":"Mozilla/5.0"})
    d=json.load(urllib.request.urlopen(req, timeout=30))["chart"]["result"][0]
    q=d["indicators"]["quote"][0]; adj=d["indicators"].get("adjclose",[{}])[0].get("adjclose")
    with open(out,"w",newline="") as f:
        w=csv.writer(f); w.writerow(["t","open","high","low","close","adj","volume"])
        for i,t in enumerate(d["timestamp"]):
            if q["close"][i] is None: continue
            w.writerow([t,q["open"][i],q["high"][i],q["low"][i],q["close"][i],(adj[i] if adj else q["close"][i]),q["volume"][i]])
for s in ["SPY","QQQ","IWM","EFA","EEM","TLT","IEF","GLD","SHY","BIL","XLK","XLE","XLV","XLF","BTC-USD","ETH-USD","SOXX","SMH"]:
    try: get(s,"period1=0&period2=1800000000","1d",f"data/{s}_1d.csv"); print("ok",s)
    except Exception as e: print("fail",s,e)
for s in ["BTC-USD","ETH-USD","SPY","QQQ"]:
    try: get(s,"range=730d","1h",f"data/{s}_1h.csv"); print("ok h",s)
    except Exception as e: print("fail h",s,e)
for s in ["SPY","QQQ"]:
    try: get(s,"range=60d","5m",f"data/{s}_5m.csv"); print("ok 5m",s)
    except Exception as e: print("fail 5m",s,e)
