# Agent de trading papier (Alpaca)

Compte papier uniquement : aucun argent réel. Capital fictif de l'agent : 100 $ (variable BOT_CAPITAL).

## Stratégies
1. Rotation (50 %) : chaque mois, les 3 ETF les plus forts parmi SPY, QQQ, IWM, EFA, EEM, GLD, TLT (momentum 3, 6 et 12 mois). Un ETF sous sa moyenne 200 jours ou en baisse est remplacé par SHY (obligations courtes).
2. Rebond (30 %) : achat de SPY, QQQ ou IWM après une chute brutale (RSI 2 jours < 10) si la tendance de fond est haussière (au-dessus de la moyenne 200 jours). Revente dès que le cours repasse sa moyenne 5 jours, au plus tard après 10 jours.
3. Crypto (20 %) : Bitcoin, exposition de 0 à 100 % selon le nombre de moyennes (20, 50, 100, 200 jours) sous le cours. Stop à -15 %.

## Garde-fous
- Adresse papier codée en dur, arrêt si le compte n'est pas un compte papier (numéro PA...).
- Simulation par défaut : aucun ordre tant que la variable EXECUTE ne vaut pas 1.
- Variable PAUSE = 1 : aucun ordre.
- Liste blanche de symboles, achats seulement (pas de vente à découvert, pas de levier, pas d'options).
- Jamais plus que ses propres liquidités (ledger tiré des ordres exécutés).
- Coupe-circuit : -25 % depuis le plus haut, tout est vendu et l'agent s'arrête (remettre "halted": false dans state.json pour relancer).
- 12 ordres maximum par passage.

## Journal
- journal/passages.csv : valeur de l'agent à chaque passage.
- journal/ordres.csv : chaque ordre exécuté.

## Moteur intraday (scalper, bot/scalp.py)
- Cassure de la plage d'ouverture de 30 minutes (9 h 30 à 10 h, heure de New York) sur NVDA, AMD, MSFT, AAPL, AMZN et TSLA.
- Achat si le cours casse le haut, vente à découvert s'il casse le bas (compte papier).
- Stop de l'autre côté de la plage et objectif à 2 fois la plage, posés chez Alpaca dès l'entrée.
- Risque 0,5 % du capital par trade, une entrée par action et par jour, rien après 15 h 30, tout fermé à 15 h 55.
- Arrêt des nouvelles entrées si la journée perd plus de 2 % du capital.
- Capital fictif : 10 000 $ (variable SCALP_CAPITAL).
- Base : Zarattini et Aziz (2023), « Can Day Trading Really Be Profitable? », et nos tests sur 58 séances. Résultat positif sur la période récente, proche de zéro sur la première moitié : à surveiller.
