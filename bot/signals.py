"""Calcul des signaux. Mêmes règles que le backtest."""
from . import config as C

def sma(x, n): return sum(x[-n:]) / n if len(x) >= n else None

def rsi(x, n=2):
    if len(x) < 50: return None
    up = dn = 0.0; a = 1 / n
    for i in range(1, len(x)):
        d = x[i] - x[i-1]
        up = (1-a)*up + a*max(d, 0); dn = (1-a)*dn + a*max(-d, 0)
    return 100.0 if dn == 0 else 100 - 100/(1 + up/dn)

def rotation_weights(closes):
    """Top 3 par momentum, moyenne de 3 horizons. Actif refusé (momentum <= 0 ou sous MM200) -> SHY."""
    w = {}
    for lb in C.ROT_LOOKBACKS:
        mom = {s: closes[s][-1] / closes[s][-1-lb] - 1 for s in C.ROT_UNIVERSE if len(closes.get(s, [])) > max(lb, 200)}
        if len(mom) < len(C.ROT_UNIVERSE):
            w[C.ROT_SAFE] = w.get(C.ROT_SAFE, 0) + 1/len(C.ROT_LOOKBACKS); continue
        for s in sorted(mom, key=mom.get, reverse=True)[:C.ROT_TOP]:
            ok = mom[s] > 0 and closes[s][-1] > sma(closes[s], 200)
            k = s if ok else C.ROT_SAFE
            w[k] = w.get(k, 0) + 1/(C.ROT_TOP*len(C.ROT_LOOKBACKS))
    return w

def rebound_decision(closes, held_days):
    """held_days: {symbole: jours détenus} pour les positions ouvertes de la poche."""
    want = {}
    for s in C.MR_UNIVERSE:
        c = closes.get(s, [])
        if len(c) < 210: continue
        r, m200, m5 = rsi(c[-300:]), sma(c, 200), sma(c, 5)
        if s in held_days:
            exit_ = c[-1] > m5 or c[-1] < m200 or held_days[s] >= C.MR_MAX_DAYS
            want[s] = 0.0 if exit_ else 1/len(C.MR_UNIVERSE)
        else:
            want[s] = 1/len(C.MR_UNIVERSE) if (r is not None and r < C.MR_RSI_ENTRY and c[-1] > m200) else 0.0
    return want

def crypto_weight(closes):
    vals = [1.0 if (m := sma(closes, n)) and closes[-1] > m else 0.0 for n in C.CRYPTO_SMAS]
    return sum(vals) / len(vals)
