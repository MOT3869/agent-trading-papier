"""Test hors ligne : faux Alpaca, vérifie la logique d'ordres et les garde-fous."""
import os, sys, json, importlib, random
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["EXECUTE"] = sys.argv[1] if len(sys.argv) > 1 else "1"
from bot import config as C, alpaca as A, main as M
importlib.reload(C)
random.seed(1)
def series(trend, n=420, p0=100):
    x=[p0]
    for i in range(n): x.append(x[-1]*(1+trend+random.gauss(0,0.01)))
    return x
FAKE = {"positions": [], "orders": [], "price": {}}
up = {s: series(0.0008) for s in C.ROT_UNIVERSE+[C.ROT_SAFE]}
up["SPY"] = up["SPY"][:-3] + [up["SPY"][-3]*0.98, up["SPY"][-3]*0.96, up["SPY"][-3]*0.95]  # creux -> RSI bas
for s,v in up.items(): FAKE["price"][s]=v[-1]
FAKE["price"]["BTCUSD"]=50000
A.KEY = A.SECRET = "test"
A.account = lambda: {"account_number": "PA123", "trading_blocked": False}
A.clock = lambda: {"is_open": True, "timestamp": "2026-12-17T15:40:00-05:00", "next_close": "2026-12-17T16:00:00-05:00"}
A.positions = lambda: [dict(symbol=p["symbol"], qty=str(p["qty"]), qty_available=str(p["qty"]), market_value=str(p["qty"]*FAKE["price"][p["symbol"]]), current_price=str(FAKE["price"][p["symbol"]])) for p in FAKE["positions"]]
A.orders_closed = lambda after: FAKE["orders"]
A.stock_daily = lambda syms, start: {s: up[s] for s in syms}
A.crypto_daily = lambda sym, start: series(0.003, 320, 30000)
def submit(symbol, side, notional=None, qty=None, crypto=False):
    s = symbol.replace("/", ""); px = FAKE["price"][s]
    q = qty if qty is not None else notional/px
    o = {"id": str(len(FAKE["orders"])), "client_order_id": C.ORDER_PREFIX+"x", "side": side, "filled_qty": str(q), "filled_avg_price": str(px), "status": "filled", "symbol": s}
    FAKE["orders"].append(o)
    for p in FAKE["positions"]:
        if p["symbol"] == s: p["qty"] += q if side=="buy" else -q; break
    else: FAKE["positions"].append({"symbol": s, "qty": q})
    FAKE["positions"][:] = [p for p in FAKE["positions"] if p["qty"] > 1e-9]
    return o
A.submit = submit; A.get_order = lambda oid: FAKE["orders"][int(oid)]
M.STATE = "/tmp/st.json"; M.J_TRADES="/tmp/o.csv"; M.J_RUNS="/tmp/r.csv"
for f in [M.STATE, M.J_TRADES, M.J_RUNS]:
    if os.path.exists(f): os.remove(f)
print("--- passage 1"); M.main()
print("positions:", {p["symbol"]: round(p["qty"]*FAKE["price"][p["symbol"]],2) for p in FAKE["positions"]})
print("--- passage 2 (rien ne doit bouger)"); M.main()
print("--- krach -50 % : coupe-circuit attendu")
for s in FAKE["price"]: FAKE["price"][s] *= 0.5
M.main(); print("positions:", FAKE["positions"], "état arrêté:", json.load(open(M.STATE))["halted"])
print("--- passage suivant : aucun ordre attendu"); n=len(FAKE["orders"]); M.main(); assert len(FAKE["orders"])==n
print("TOUS LES TESTS OK")
