"""Test hors ligne du scalper : une itération à 10 h 05 New York, en simulation."""
import os, sys, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["EXECUTE"] = "0"
from bot import scalp as S, alpaca as A
A.KEY = A.SECRET = "x"
A.account = lambda: {"account_number": "PA1", "equity": "100000", "last_equity": "100000"}
A.clock = lambda: {"is_open": True, "next_open": "2026-12-23T09:30:00-05:00"}
A.positions = lambda: []
S.today_orders = lambda: []
S.bars_today = lambda day: {}
S.opening_range = lambda b, d: {"NVDA": (200.0, 196.0), "AMD": (150.0, 148.0), "MSFT": (500, 495)}
A.stock_latest = lambda syms: {"NVDA": 201.0, "AMD": 147.5, "MSFT": 497}
class FakeDT(dt.datetime):
    @classmethod
    def now(cls, tz=None): return dt.datetime(2026, 12, 22, 10, 5, tzinfo=S.NY)
S.dt.datetime = FakeDT
calls = []
S.bracket = lambda *a: calls.append(a)
class Stop(Exception): pass
def sl(x): raise Stop
S.time.sleep = sl
try: S.main()
except Stop: pass
print(calls)
assert calls[0][:2] == ("NVDA", "buy") and calls[0][3] == 196.0 and abs(calls[0][4] - 209.0) < 1e-9
assert calls[1][:2] == ("AMD", "sell") and calls[1][3] == 150.0
assert len(calls) == 2, "MSFT dans la plage : pas d'ordre"
# taille : risque 50 $ / (201-196) = 10 actions, plafond 1666 $ / 201 = 8
assert calls[0][2] == 8, calls[0][2]
print("TEST SCALPER OK")
