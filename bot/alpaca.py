"""Client minimal Alpaca (bibliothèque standard uniquement)."""
import json, os, time, urllib.request, urllib.parse, urllib.error
from . import config as C

KEY = os.getenv("APCA_API_KEY_ID", "")
SECRET = os.getenv("APCA_API_SECRET_KEY", "")

def _req(method, url, body=None, auth=True):
    h = {"Accept": "application/json", "User-Agent": "paper-bot/1.0"}
    if auth:
        h["APCA-API-KEY-ID"] = KEY; h["APCA-API-SECRET-KEY"] = SECRET
    data = None
    if body is not None:
        data = json.dumps(body).encode(); h["Content-Type"] = "application/json"
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=h, method=method), timeout=30) as r:
                txt = r.read().decode()
                return json.loads(txt) if txt else {}
        except urllib.error.HTTPError as e:
            msg = e.read().decode()[:300]
            if e.code in (429, 500, 502, 503) and attempt < 2:
                time.sleep(3 * (attempt + 1)); continue
            raise RuntimeError(f"HTTP {e.code} {method} {url.split('?')[0]} : {msg}")

def trade(method, path, body=None):
    assert C.PAPER_BASE.startswith("https://paper-api."), "compte réel interdit"
    return _req(method, C.PAPER_BASE + path, body)

def account(): return trade("GET", "/v2/account")
def clock(): return trade("GET", "/v2/clock")
def positions(): return trade("GET", "/v2/positions")

def orders_closed(after_iso):
    out, until = [], None
    while True:
        q = {"status": "closed", "after": after_iso, "limit": 500, "direction": "desc"}
        if until: q["until"] = until
        batch = trade("GET", "/v2/orders?" + urllib.parse.urlencode(q))
        out += batch
        if len(batch) < 500: return out
        until = batch[-1]["submitted_at"]

def submit(symbol, side, notional=None, qty=None, crypto=False):
    body = {"symbol": symbol, "side": side, "type": "market",
            "time_in_force": "gtc" if crypto else "day",
            "client_order_id": f"{C.ORDER_PREFIX}{int(time.time()*1000)}-{symbol.replace('/','')}-{side}"}
    if notional is not None: body["notional"] = f"{notional:.2f}"
    else: body["qty"] = f"{qty:.9f}".rstrip("0").rstrip(".")
    return trade("POST", "/v2/orders", body)

def get_order(oid): return trade("GET", f"/v2/orders/{oid}")

def stock_daily(symbols, start):
    bars, token = {}, None
    while True:
        q = {"symbols": ",".join(symbols), "timeframe": "1Day", "start": start, "adjustment": "all",
             "feed": "iex", "limit": 10000}
        if token: q["page_token"] = token
        r = _req("GET", C.DATA_BASE + "/v2/stocks/bars?" + urllib.parse.urlencode(q))
        for s, b in (r.get("bars") or {}).items(): bars.setdefault(s, []).extend(b)
        token = r.get("next_page_token")
        if not token: return {s: [x["c"] for x in b] for s, b in bars.items()}

def stock_latest(symbols):
    q = {"symbols": ",".join(symbols), "feed": "iex"}
    r = _req("GET", C.DATA_BASE + "/v2/stocks/trades/latest?" + urllib.parse.urlencode(q))
    return {s: t["p"] for s, t in r.get("trades", {}).items()}

def crypto_daily(symbol, start):
    out, token = [], None
    while True:
        q = {"symbols": symbol, "timeframe": "1Day", "start": start, "limit": 10000}
        if token: q["page_token"] = token
        r = _req("GET", C.DATA_BASE + "/v1beta3/crypto/us/bars?" + urllib.parse.urlencode(q), auth=bool(KEY))
        out += [x["c"] for x in r.get("bars", {}).get(symbol, [])]
        token = r.get("next_page_token")
        if not token: return out
