"""Agent de trading papier. Un passage = lire le compte, calculer les cibles, passer les ordres utiles."""
import csv, datetime as dt, json, os, sys, time
from . import config as C, alpaca as A, signals as S

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATE = os.path.join(ROOT, "state.json")
J_TRADES = os.path.join(ROOT, "journal", "ordres.csv")
J_RUNS = os.path.join(ROOT, "journal", "passages.csv")

def log(*a): print(dt.datetime.now(dt.timezone.utc).replace(tzinfo=None).strftime("%H:%M:%S"), *a, flush=True)

def load_state():
    if os.path.exists(STATE):
        return json.load(open(STATE))
    return {"start": dt.datetime.now(dt.timezone.utc).replace(tzinfo=None).strftime("%Y-%m-%dT%H:%M:%SZ"), "peak": C.BOT_CAPITAL,
            "halted": False, "rotation_w": {}, "rotation_month": "", "rebound": {}, "crypto_day": "",
            "crypto_w": 0.0, "crypto_entry": None}

def save_state(st): json.dump(st, open(STATE, "w"), indent=2, sort_keys=True)

def append(path, row, header):
    new = not os.path.exists(path)
    with open(path, "a", newline="") as f:
        w = csv.writer(f)
        if new: w.writerow(header)
        w.writerow(row)

def norm(sym): return sym.replace("/", "")

def bot_cash(st):
    """Liquidités de l'agent = capital - achats exécutés + ventes exécutées (ordres marqués de l'agent)."""
    cash = C.BOT_CAPITAL
    for o in A.orders_closed(st["start"]):
        if not (o.get("client_order_id") or "").startswith(C.ORDER_PREFIX): continue
        q, p = float(o.get("filled_qty") or 0), float(o.get("filled_avg_price") or 0)
        cash += (-1 if o["side"] == "buy" else 1) * q * p
    return cash

def main():
    if not A.KEY or not A.SECRET:
        log("Clés Alpaca absentes (secrets APCA_API_KEY_ID et APCA_API_SECRET_KEY) : rien à faire."); return
    st = load_state()
    acct = A.account()
    if not str(acct.get("account_number", "")).startswith("PA"):
        sys.exit("ARRÊT : ce n'est pas un compte papier.")
    if acct.get("trading_blocked") or acct.get("account_blocked"):
        sys.exit("ARRÊT : compte bloqué.")
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None); today = now.strftime("%Y-%m-%d")
    pos = {norm(p["symbol"]): p for p in A.positions() if norm(p["symbol"]) in {norm(s) for s in C.WHITELIST}}
    mv = {s: float(p["market_value"]) for s, p in pos.items()}
    cash = bot_cash(st)
    equity = cash + sum(mv.values())
    st["peak"] = max(st["peak"], equity)
    log(f"Compte papier OK. Agent : liquidités {cash:.2f} $, positions {sum(mv.values()):.2f} $, total {equity:.2f} $ (plus haut {st['peak']:.2f})")
    orders = []

    # Garde-fou : coupe-circuit
    if not st["halted"] and equity < st["peak"] * (1 - C.KILL_DRAWDOWN):
        st["halted"] = True; log("COUPE-CIRCUIT : perte > 25 % depuis le plus haut. Tout est vendu, l'agent s'arrête.")
        for s in pos: orders.append((s, "sell_all", None))
    if C.PAUSE: log("PAUSE active : aucun ordre.")

    clk = A.clock()
    mins_to_close = (dt.datetime.fromisoformat(clk["next_close"]) - dt.datetime.fromisoformat(clk["timestamp"])).total_seconds() / 60
    stock_window = clk["is_open"] and (mins_to_close <= 180 or os.getenv("FORCE_STOCKS") == "1")

    targets = {}   # symbole -> $ cible ; None = ne pas toucher
    if not st["halted"]:
        # --- Actions / ETF : seulement dans les 3 dernières heures de séance ---
        if stock_window:
            start = (now - dt.timedelta(days=420)).strftime("%Y-%m-%d")
            syms = sorted(set(C.ROT_UNIVERSE + [C.ROT_SAFE] + C.MR_UNIVERSE))
            closes = A.stock_daily(syms, start)
            month = today[:7]
            if st["rotation_month"] != month or not st["rotation_w"]:
                st["rotation_w"] = S.rotation_weights(closes); st["rotation_month"] = month
                log("Rotation recalculée :", {k: round(v, 3) for k, v in st["rotation_w"].items()})
            held = {s: (dt.date.fromisoformat(today) - dt.date.fromisoformat(d)).days * 5 // 7 for s, d in st["rebound"].items()}
            reb = S.rebound_decision(closes, held)
            for s, w in reb.items():
                if w > 0 and s not in st["rebound"]: st["rebound"][s] = today; log(f"Rebond : entrée {s}")
                if w == 0 and s in st["rebound"]: del st["rebound"][s]; log(f"Rebond : sortie {s}")
            for s in syms:
                targets[s] = equity * (C.SLEEVES["rotation"] * st["rotation_w"].get(s, 0)
                                       + C.SLEEVES["rebond"] * (1/len(C.MR_UNIVERSE) if s in st["rebound"] else 0))
        # --- Crypto : signal une fois par jour, stop vérifié à chaque passage ---
        bsym = norm(C.CRYPTO)
        if st["crypto_day"] != today:
            cc = A.crypto_daily(C.CRYPTO, (now - dt.timedelta(days=320)).strftime("%Y-%m-%d"))
            st["crypto_w"] = S.crypto_weight(cc); st["crypto_day"] = today
            log(f"Crypto : exposition cible {st['crypto_w']*100:.0f} % de la poche")
        if bsym in pos and st.get("crypto_entry"):
            px = float(pos[bsym]["current_price"])
            if px < st["crypto_entry"] * (1 - C.CRYPTO_HARD_STOP):
                log("Crypto : stop -15 % touché, sortie jusqu'à demain."); st["crypto_w"] = 0.0
        targets[bsym] = equity * C.SLEEVES["crypto"] * st["crypto_w"]

        for s, tgt in targets.items():
            cur = mv.get(s, 0.0); diff = tgt - cur
            if tgt < C.MIN_TRADE_USD and cur > 0: orders.append((s, "sell_all", None))
            elif abs(diff) >= max(C.MIN_TRADE_USD, C.REBAL_TOLERANCE * max(tgt, cur)):
                orders.append((s, "sell" if diff < 0 else "buy", abs(diff)))

    # --- Exécution : ventes d'abord, achats ensuite dans la limite des liquidités ---
    orders.sort(key=lambda o: o[1] == "buy")
    orders = orders[:C.MAX_ORDERS_PER_RUN]
    done = []
    for s, side, usd in orders:
        is_c = s == norm(C.CRYPTO); api_sym = C.CRYPTO if is_c else s
        if side == "buy":
            usd = min(usd, cash - 0.5)
            if usd < C.MIN_TRADE_USD: log(f"Achat {s} ignoré : liquidités insuffisantes"); continue
        label = f"{side} {s} {'' if usd is None else f'{usd:.2f} $'}"
        if C.DRY_RUN or C.PAUSE:
            log("[SIMULATION] " + label); continue
        try:
            if side == "sell_all":
                o = A.submit(api_sym, "sell", qty=float(pos[s]["qty_available"] if "qty_available" in pos[s] else pos[s]["qty"]), crypto=is_c)
            else:
                o = A.submit(api_sym, side, notional=round(usd, 2), crypto=is_c)
            for _ in range(20):
                o = A.get_order(o["id"])
                if o["status"] in ("filled", "canceled", "rejected", "expired"): break
                time.sleep(3)
            fq, fp = float(o.get("filled_qty") or 0), float(o.get("filled_avg_price") or 0)
            cash += (-1 if o["side"] == "buy" else 1) * fq * fp
            if is_c and o["side"] == "buy" and fq: st["crypto_entry"] = fp
            log(f"Ordre {label} -> {o['status']} ({fq} @ {fp})")
            append(J_TRADES, [now.isoformat(timespec="seconds"), s, o["side"], fq, fp, round(fq*fp, 2), o["status"]],
                   ["date_utc", "symbole", "sens", "quantite", "prix", "montant_usd", "statut"])
            done.append(label)
        except Exception as e:
            log(f"ERREUR ordre {label} : {e}")
    append(J_RUNS, [now.isoformat(timespec="seconds"), round(equity, 2), round(cash, 2), len(done), "simulation" if C.DRY_RUN else "reel-papier", st["halted"]],
           ["date_utc", "valeur_agent_usd", "liquidites_usd", "ordres", "mode", "arrete"])
    save_state(st)
    log("Fin du passage.")

if __name__ == "__main__":
    main()
