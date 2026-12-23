"""Esecuzione di manche e punteggio normalizzato rispetto ai due bot di riferimento."""
from __future__ import annotations

import copy

from cerarena.agenti import Passivo, Ragionevole
from cerarena.motore import Arena, N_CER
from cerarena.parametri import BASE, Parametri

PESI = {"economico": 0.40, "sociale": 0.25, "incentivo": 0.20, "soddisfazione": 0.15}


def gioca(seed: int, par: Parametri, agenti: list, permanenza_min: int = 30) -> Arena:
    """Una manche completa: `agenti[i]` guida la CER i, ognuno solo con la propria osservazione."""
    a = Arena(seed, par, permanenza_min)
    for _ in range(25):
        dec = {i: ag.decidi(a.osservazione(i)) for i, ag in enumerate(agenti)}
        a.passo(dec)
    return a


def normalizza(x: dict, passivo: dict, ragionevole: dict, tetto: float | None = None, den_min_rel: float = 0.1) -> dict:
    """Scala 0 = bot passivo, 1 = bot ragionevole; sotto −1 si taglia (README). Il denominatore ha un minimo relativo:
    senza, un riferimento quasi uguale al passivo fa esplodere l'indicatore. `tetto` limita anche dall'alto (variante prudente)."""
    out = {}
    for k in PESI:
        den = ragionevole[k] - passivo[k]
        minimo = den_min_rel * max(abs(ragionevole[k]), abs(passivo[k]), 1e-9)
        if abs(den) < minimo:
            den = minimo if den >= 0 else -minimo
        v = max(-1.0, (x[k] - passivo[k]) / den)
        out[k] = min(v, tetto) if tetto is not None else v
    return out


def valuta(fabbrica, avversari: list, seed: int, par: Parametri = BASE, slot: int = 0, permanenza_min: int = 30) -> dict:
    """Punteggio della strategia `fabbrica()` nello slot dato, contro `avversari` (fabbriche), sullo stesso mondo.

    I riferimenti sono due manche gemelle in cui la nostra CER è sostituita dal bot passivo e dal bot ragionevole.
    """
    def squadra(nostro):
        s = [f() for f in avversari]
        s.insert(slot, nostro)
        return s
    ris = {}
    for nome, nostro in (("x", fabbrica()), ("p", Passivo()), ("r", Ragionevole())):
        a = gioca(seed, par, squadra(nostro), permanenza_min)
        ris[nome] = (a.indicatori(slot), a)
    ind, pas, rag = ris["x"][0], ris["p"][0], ris["r"][0]
    n = normalizza(ind, pas, rag)
    totale = sum(PESI[k] * n[k] for k in PESI)
    if ind["insolvente"]:
        totale = min(totale, 0.0)
    return {"totale": totale, "normalizzati": n, "indicatori": ind, "passivo": pas, "ragionevole": rag}
