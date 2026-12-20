"""Réglages de l'agent. Tout ce qui touche au risque est ici."""
import os

PAPER_BASE = "https://paper-api.alpaca.markets"   # jamais de compte réel
DATA_BASE = "https://data.alpaca.markets"

BOT_CAPITAL = float(os.getenv("BOT_CAPITAL") or "100")   # capital fictif confié à l'agent (USD)
DRY_RUN = os.getenv("EXECUTE", "0") != "1"            # par défaut : simulation, aucun ordre
PAUSE = os.getenv("PAUSE", "0") == "1"                # interrupteur d'urgence

# Poches (somme = 1)
SLEEVES = {"rotation": 0.50, "rebond": 0.30, "crypto": 0.20}

# Stratégie A : rotation momentum (court-moyen terme, mensuelle)
ROT_UNIVERSE = ["SPY", "QQQ", "IWM", "EFA", "EEM", "GLD", "TLT"]
ROT_SAFE = "SHY"
ROT_LOOKBACKS = [63, 126, 252]
ROT_TOP = 3

# Stratégie B : rebond RSI(2) (court terme, quelques jours)
MR_UNIVERSE = ["SPY", "QQQ", "IWM"]
MR_RSI_ENTRY = 10
MR_MAX_DAYS = 10

# Stratégie C : tendance crypto (24h/24, signal quotidien)
CRYPTO = "BTC/USD"
CRYPTO_SMAS = [20, 50, 100, 200]
CRYPTO_HARD_STOP = 0.15     # coupe la poche crypto si -15 % depuis le dernier achat

# Garde-fous globaux
WHITELIST = set(ROT_UNIVERSE + [ROT_SAFE] + MR_UNIVERSE + ["BTCUSD", "BTC/USD"])
MAX_ORDERS_PER_RUN = 12
KILL_DRAWDOWN = 0.25        # si l'agent perd 25 % depuis son plus haut : tout vendre et s'arrêter
MIN_TRADE_USD = 1.0
REBAL_TOLERANCE = 0.10      # n'ajuste une ligne que si l'écart dépasse 10 % de sa cible
ORDER_PREFIX = "cl-"        # marque les ordres de l'agent
