"""Moteur intraday (ORB 30 minutes), compte papier uniquement.

Règle (inspirée de Zarattini et Aziz, « Can Day Trading Really Be Profitable? », 2023,
et de nos tests sur 58 séances de données 5 minutes) :
- plage d'ouverture = plus haut / plus bas de 9 h 30 à 10 h 00 (heure de New York) ;
- cassure vers le haut : achat ; vers le bas : vente à découvert (compte papier) ;
- stop de l'autre côté de la plage, objectif = 2 fois la plage, posés chez Alpaca (ordre « bracket ») ;
- une seule entrée par action et par jour, aucune entrée après 15 h 30, tout est fermé à 15 h 55.
Garde-fous : risque 0,5 % du capital par trade, plafond par ligne, arrêt des entrées à -2 % sur la journée.
"""
import datetime as dt, os, sys, time, urllib.parse
from zoneinfo import ZoneInfo
from . import config as C, alpaca as A

NY = ZoneInfo("America/New_York")
SYMBOLS = ["NVDA", "AMD", "MSFT", "AAPL", "AMZN", "TSLA"]
CAPITAL = float(os.getenv("SCALP_CAPITAL") or "10000")
RISK = 0.005
MAX_LINE = CAPITAL / len(SYMBOLS)
DAY_STOP = 0.02
PREFIX = "sc-"
BUDGET_S = 5 * 3600 + 45 * 60
DRY = os.getenv("EXECUTE", "0") != "1"
PAUSE = os.getenv("PAUSE", "0") == "1"

def log(*a): print(dt.datetime.now(NY).strftime("%H:%M:%S NY"), *a, flush=True)

def today_orders():
    start = dt.datetime.now(NY).replace(hour=0, minute=0, second=0).astimezone(dt.timezone.utc)
    q = {"status": "all", "after": start.strftime("%Y-%m-%dT%H:%M:%SZ"), "limit": 500, "nested": "true"}
    return [o for o in A.trade("GET", "/v2/orders?" + urllib.parse.urlencode(q)) if (o.get("client_order_id") or "").startswith(PREFIX)]

def bars_today(day):
    q = {"symbols": ",".join(SYMBOLS), "timeframe": "5Min", "feed": "iex", "limit": 10000,
         "start": dt.datetime.combine(day, dt.time(9, 30), NY).astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    r = A._req("GET", C.DATA_BASE + "/v2/stocks/bars?" + urllib.parse.urlencode(q))
    return r.get("bars") or {}

def opening_range(bars, day):
    cut = dt.datetime.combine(day, dt.time(10, 0), NY)
    rng = {}
    for s, b in bars.items():
        early = [x for x in b if dt.datetime.fromisoformat(x["t"].replace("Z", "+00:00")) < cut]
        if len(early) >= 4:
            rng[s] = (max(x["h"] for x in early), min(x["l"] for x in early))
    return rng

def flatten(reason):
    log("Fermeture de tout le scalp :", reason)
    for o in A.trade("GET", "/v2/orders?status=open&limit=500&nested=true"):
        if (o.get("client_order_id") or "").startswith(PREFIX):
            if not DRY: A.trade("DELETE", f"/v2/orders/{o['id']}")
    time.sleep(2)
    for p in A.positions():
        if p["symbol"] in SYMBOLS:
            log(f"  clôture {p['symbol']} ({p['qty']}) P/L {float(p['unrealized_pl']):.2f} $")
            if not DRY: A.trade("DELETE", f"/v2/positions/{p['symbol']}")

def bracket(sym, side, qty, stop, target):
    body = {"symbol": sym, "qty": str(qty), "side": side, "type": "market", "time_in_force": "day",
            "order_class": "bracket", "client_order_id": f"{PREFIX}{int(time.time())}-{sym}-{side}",
            "take_profit": {"limit_price": f"{target:.2f}"}, "stop_loss": {"stop_price": f"{stop:.2f}"}}
    if DRY: log("[SIMULATION]", body); return
    o = A.trade("POST", "/v2/orders", body); log(f"Ordre {side} {qty} {sym} stop {stop:.2f} objectif {target:.2f} -> {o['status']}")

def main():
    if not A.KEY: log("Clés absentes."); return
    acct = A.account()
    if not str(acct.get("account_number", "")).startswith("PA"): sys.exit("ARRÊT : pas un compte papier.")
    t0 = time.time(); rng = None; ranges_day = None
    log(f"Scalper démarré. Capital {CAPITAL:.0f} $, {'SIMULATION' if DRY else 'ordres papier'}.")
    while time.time() - t0 < BUDGET_S:
        clk = A.clock(); now = dt.datetime.now(NY); day = now.date()
        if not clk["is_open"]:
            nxt = dt.datetime.fromisoformat(clk["next_open"]).astimezone(NY)
            wait = (nxt - now).total_seconds()
            if wait > BUDGET_S - (time.time() - t0) or wait > 3 * 3600:
                log("Marché fermé, prochaine ouverture", nxt.strftime("%d/%m %H:%M"), ": fin du passage."); return
            time.sleep(min(wait + 5, 300)); continue
        # positions d'un jour précédent : on ferme
        olds = [p for p in A.positions() if p["symbol"] in SYMBOLS]
        orders = today_orders()
        entered = {o["symbol"] for o in orders if o.get("order_class") == "bracket" or o.get("legs")}
        if olds and not orders:
            flatten("positions restées d'une séance précédente")
        hm = now.hour * 100 + now.minute
        if hm >= 1555:
            flatten("fin de séance"); return
        if hm < 1000:
            time.sleep(30); continue
        if ranges_day != day:
            rng = opening_range(bars_today(day), day); ranges_day = day
            log("Plages d'ouverture :", {s: (round(h, 2), round(l, 2)) for s, (h, l) in rng.items()})
        acct = A.account()
        day_pl = float(acct["equity"]) - float(acct["last_equity"])
        stop_new = PAUSE or day_pl < -DAY_STOP * CAPITAL or hm >= 1530
        if not stop_new:
            px = A.stock_latest(SYMBOLS)
            for s, (hi, lo) in rng.items():
                if s in entered or s not in px: continue
                p, width = px[s], hi - lo
                if width <= 0: continue
                side = "buy" if p > hi else "sell" if p < lo else None
                if not side: continue
                stop = lo if side == "buy" else hi
                target = p + 2 * width if side == "buy" else p - 2 * width
                qty = int(min(RISK * CAPITAL / abs(p - stop), MAX_LINE / p))
                if qty < 1: continue
                try: bracket(s, side, qty, stop, target); entered.add(s)
                except Exception as e: log(f"ERREUR {s} : {e}"); entered.add(s)
        time.sleep(60)
    log("Budget de temps atteint, le passage suivant prendra le relais.")

if __name__ == "__main__":
    main()
