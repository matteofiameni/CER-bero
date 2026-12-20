"""Confronta varianti del nostro agente nel mondo simulato, con i due bot come avversari.

    python -m simulatore.torneo                                    # agente attuale, 20 mondi da 15 turni e 6 CER
    python -m simulatore.torneo QUOTA_SPESA=0.5 "RISERVA_EUR=500;QUOTA_SOCIALE=0.15" --semi 40 --turni 25 --cer 9

Ogni argomento è una variante: una o più costanti di ``agente.py`` (``NOME=VALORE``, separate da ``;``),
giocata sugli stessi mondi dell'agente attuale. La differenza è in punti di classifica, con l'errore
standard sulla media dei mondi: una variante conta solo se è positiva ben oltre l'errore, in entrambi i
formati (15 turni e 6 CER, 25 turni e 9 CER).

I punteggi simulati servono a confrontare le varianti fra loro, non a prevedere quelli dell'Arena.
"""
from __future__ import annotations

import argparse
import ast
import logging
import os
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from functools import lru_cache
from statistics import mean, stdev

import agente
from . import bot
from . import mondo
from . import parametri

# Quanto vale 1 punto di ogni indicatore (ragionevole - passivo). STIME per una manche da 15 turni e 6 CER,
# ricavate dai punteggi veri (docs/simulatore.md, "Scale del punteggio"). I riferimenti simulati non si usano.
# L'economico si confronta sulla sola cassa: nei punteggi veri il valore residuo non si vede.
SCALE = {"economico": 7500.0, "sociale": 2600.0, "incentivo": 48000.0, "soddisfazione": 0.18}
CAMPI = (*mondo.PESI, "cassa", "soci", "insolvente", "fiducia")


@contextmanager
def costanti(modifiche: dict):
    """Cambia le costanti di agente.py per la durata di una manche."""
    prima = {k: getattr(agente, k) for k in modifiche}  # un nome sbagliato solleva AttributeError
    try:
        for k, v in modifiche.items():
            setattr(agente, k, v)
        yield
    finally:
        for k, v in prima.items():
            setattr(agente, k, v)


_parametri = lru_cache(maxsize=1)(parametri.carica)  # una lettura per processo


def _manche(lavoro: tuple) -> dict[str, float]:
    """Una manche di una variante: i campi di ``Esito`` della nostra CER."""
    modifiche, seme, n_ticks, n_cer, p = lavoro
    # avversari come nelle sandbox: bot ragionevoli e passivi alternati
    altri = [bot.Ragionevole if i % 2 == 0 else bot.Passivo for i in range(n_cer - 1)]
    with costanti(modifiche):
        e = mondo.gioca([agente.Agente()] + [f() for f in altri], n_ticks, seme, p or _parametri())["cer_00"]
    return {c: float(getattr(e, c)) for c in CAMPI}


def confronta(varianti: dict[str, dict], semi: range, n_ticks: int = 15, n_cer: int = 6,
              p: dict | None = None, processi: int = 1) -> dict[str, dict[str, list[float]]]:
    """``{variante: {campo di Esito: [un valore per seme]}}``: stessi mondi e stessi avversari per tutte.

    Con ``processi`` > 1 le manche girano in parallelo (il risultato non cambia: ogni manche dipende solo
    dal seme e dalle costanti).
    """
    lavori = [(modifiche, seme, n_ticks, n_cer, p) for modifiche in varianti.values() for seme in semi]
    if processi > 1:
        with ProcessPoolExecutor(processi) as gruppo:
            giocate = list(gruppo.map(_manche, lavori, chunksize=2))
    else:
        giocate = [_manche(lavoro) for lavoro in lavori]
    esiti, n = {}, len(semi)
    for i, nome in enumerate(varianti):
        esiti[nome] = {c: [g[c] for g in giocate[i * n:(i + 1) * n]] for c in CAMPI}
    return esiti


def punti(variante: dict, base: dict, economico: float = SCALE["economico"]) -> list[float]:
    """Punti in più (o in meno) rispetto alla base, un valore per mondo; insolvente = totale azzerato."""
    scale = {**SCALE, "economico": economico}
    return [-1.0 if variante["insolvente"][i] else
            sum(peso * (variante[g][i] - base[g][i]) / scale[k] for k, peso in mondo.PESI.items()
                for g in ["cassa" if k == "economico" else k])
            for i in range(len(base["soci"]))]


def main() -> None:
    parser = argparse.ArgumentParser(description="Torneo fra varianti dell'agente")
    parser.add_argument("varianti", nargs="*", help="NOME=VALORE, più costanti separate da ;")
    parser.add_argument("--semi", type=int, default=20)
    parser.add_argument("--turni", type=int, default=15)
    parser.add_argument("--cer", type=int, default=6)
    parser.add_argument("--processi", type=int, default=os.cpu_count() or 1)
    args = parser.parse_args()
    logging.disable(logging.WARNING)

    varianti = {"attuale": {}}
    for testo in args.varianti:
        varianti[testo] = {k.strip(): ast.literal_eval(v) for k, v in (x.split("=", 1) for x in testo.split(";"))}
    esiti = confronta(varianti, range(args.semi), args.turni, args.cer, processi=args.processi)

    print(f"{'variante':40s} {'cassa':>9s} {'sociale':>8s} {'incent.':>8s} {'soddisf':>7s} {'fiducia':>7s} "
          f"{'soci':>5s} {'insolv':>6s}  punti ± errore (scala eco 7500) | scala 5500 / 8000 | meglio")
    base = esiti["attuale"]
    for nome, e in esiti.items():
        delta = punti(e, base)
        errore = stdev(delta) / len(delta) ** 0.5 if len(delta) > 1 else 0.0
        altre = " / ".join(f"{mean(punti(e, base, s)):+5.2f}" for s in (5500, 8000))
        print(f"{nome[:40]:40s} {mean(e['cassa']):9.0f} {mean(e['sociale']):8.0f} {mean(e['incentivo']):8.0f} "
              f"{mean(e['soddisfazione']):7.3f} {mean(e['fiducia']):7.3f} {mean(e['soci']):5.0f} "
              f"{sum(e['insolvente']):6.0f}  {mean(delta):+6.3f} ± {errore:.3f}                 | {altre}     | "
              f"{sum(d > 0 for d in delta):3d}/{len(delta)}")


if __name__ == "__main__":
    main()
