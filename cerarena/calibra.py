"""Taratura dei parametri dei membri per replay sui tre match reali (ricerca locale).

Uso: python3 -m cerarena.calibra [iterazioni] [cartella Dati del team esterno]
Obiettivo: errore relativo sulla traiettoria dei membri (la nostra CER, nota in dettaglio, pesa il doppio delle altre,
viste a passi di 5 e senza le loro campagne) più l'errore logaritmico sull'incentivo maturato, che fissa la composizione. Scrive cerarena/dati/parametri_tarati.json.
"""
from __future__ import annotations

import dataclasses
import json
import math
import random
import statistics as st
import sys

from analisi.log import carica
from cerarena.convalida import errore, replay
from cerarena.parametri import BASE, TARATI, Parametri

LIMITI_PAR = {"peso_beneficio": (0.3, 3.0), "peso_fiducia": (0.0, 2.5), "peso_reputazione": (0.0, 4.0), "peso_bonus": (0.05, 1.0),
              "soglia_ingresso": (0.3, 2.5), "rumore_scelta": (0.1, 1.0), "margine_cambio": (0.0, 1.0), "prob_confronto": (0.004, 0.2),
              "trasloco": (0.001, 0.02), "insoddisfazione": (0.01, 0.3), "arrivi_organici": (0.0, 0.2), "pool_scala": (0.3, 6.0), "soglia_pesante": (0.0, 3.0), "pool_pesante": (0.02, 2.0)}


def obiettivo(par: Parametri, ms, semi=(1, 2)):
    tot = []
    for m in ms:
        for s in semi:
            a, mia = replay(m, par, s)
            e1, e2 = errore(m, a, mia)
            reale = m.ticks[-1]["cer"]["year_to_date"]["incentivo_maturato"]
            e3 = abs(math.log(max(a.cers[mia].ytd["incentivo"], 1.0) / reale))   # energia: la composizione dei membri deve tornare
            tot.append(2 * e1 + e2 + e3)
    return st.mean(tot)


def main(n_iter: int = 200, cartella_team: str | None = None):
    ms = [m for m in carica() if m.reale]
    if cartella_team:                    # le due manche reali in comune viste dalla CER del team esterno: altre due traiettorie di una CER che recluta molto
        from analisi.dati_team import carica_team
        ms += [m for m in carica_team(cartella_team) if m.start["n_ticks"] == 25]
        print("manche di taratura:", [(m.id, m.cer) for m in ms], flush=True)
    rng = random.Random(7)
    best = BASE
    f_best = obiettivo(best, ms)
    print(f"partenza {f_best:.3f}", flush=True)
    for it in range(n_iter):
        cand = dataclasses.asdict(best)
        for k in rng.sample(list(LIMITI_PAR), rng.choice((1, 2, 3))):
            lo, hi = LIMITI_PAR[k]
            cand[k] = min(hi, max(lo, cand[k] * rng.uniform(0.6, 1.6) if cand[k] > 0 else rng.uniform(lo, hi) * 0.2))
        cand = Parametri(**cand)
        f = obiettivo(cand, ms)
        if f < f_best:
            best, f_best = cand, f
            print(f"it {it}: {f_best:.3f}", flush=True)
    TARATI.write_text(json.dumps({"obiettivo": round(f_best, 4), "iterazioni": n_iter, "fonte": "python3 -m cerarena.calibra",
                                  "parametri": {k: getattr(best, k) for k in LIMITI_PAR}}, indent=1))
    print("scritto", TARATI, f_best)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 200, sys.argv[2] if len(sys.argv) > 2 else None)
