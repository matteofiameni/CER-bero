"""Il mondo simulato assomiglia a quello vero? Confronta manche simulate con i dati delle registrazioni.

``python -m simulatore.verifica [semi]``. I valori veri sono annotati qui con la loro fonte.
"""
from __future__ import annotations

import logging
import sys
from statistics import mean

import agente
from . import bot
from . import mondo
from . import parametri

# S2: sandbox del 2026-12-19, strategia attuale (docs/sandbox.md, report del portale)
VERI_S2 = {"economico": 1.94, "sociale": 1.94, "incentivo": 0.69, "soddisfazione": 0.11, "totale": 1.42}
# quota di offerte accettate per gruppo di candidato nelle registrazioni del 19/12 (conteggi in
# parametri.json, fonti.offerte): il mondo simulato deve restituirne di simili all'agente
ACCETTAZIONE_VERA = agente.ACCETTAZIONE
# soci a fine manche (market.cers delle registrazioni) e incentivo nostro (year_to_date all'ultimo turno)
SCENARI = {"S2 (15 turni, 6 CER)": (15, 6, "soci passivi 40-45, ragionevole 60-160, incentivo nostro 40700"),
           "M02 (25 turni, 9 CER)": (25, 9, "soci passivi 20-25, ragionevole 25, noi 52, incentivo nostro 14900")}


def main() -> None:
    logging.disable(logging.WARNING)
    semi = range(int(sys.argv[1]) if len(sys.argv) > 1 else 8)
    p = parametri.carica()
    for nome, (turni, n, veri) in SCENARI.items():
        altri = [bot.Ragionevole if i % 2 == 0 else bot.Passivo for i in range(n - 1)]
        righe, offerte = [], {}
        for seme in semi:
            gestori = [agente.Agente()] + [f() for f in altri]
            e = mondo.gioca(gestori, turni, seme, p)
            for gruppo, (accettate, decise) in gestori[0].esiti_offerte.items():
                conteggio = offerte.setdefault(gruppo, [0, 0])
                conteggio[0] += accettate
                conteggio[1] += decise
            passivi = [e[f"cer_{i + 1:02d}"] for i, f in enumerate(altri) if f is bot.Passivo]
            ragionevoli = [e[f"cer_{i + 1:02d}"] for i, f in enumerate(altri) if f is bot.Ragionevole]
            righe.append((e["cer_00"], passivi, ragionevoli))
        print(f"\n== {nome}\nveri:      {veri}")
        for chi, gruppo in (("noi", [[r[0]] for r in righe]), ("passivi", [r[1] for r in righe]),
                            ("ragionev.", [r[2] for r in righe])):
            tutti = [x for g in gruppo for x in g]
            print(f"{chi:10s} soci {mean(x.soci for x in tutti):5.0f} incentivo {mean(x.incentivo for x in tutti):7.0f} "
                  f"sociale {mean(x.sociale for x in tutti):6.0f} economico {mean(x.economico for x in tutti):7.0f} "
                  f"soddisf. {mean(x.soddisfazione for x in tutti):.3f}")
        print("offerte accettate: " + ", ".join(
            f"{g} {a}/{d} = {a / max(d, 1):.0%} (vere {ACCETTAZIONE_VERA[g]:.0%})" for g, (a, d) in sorted(offerte.items())))
        if n == 6:
            for modo in ("posto", "solo"):
                voti = [mondo.valuta(agente.Agente, (bot.Passivo, bot.Ragionevole), altri, turni, s, p, modo)
                        for s in semi]
                print(f"punteggio ({modo}): " + " ".join(f"{k} {mean(v[k] for v in voti):.2f}" for k in VERI_S2))
            print("punteggio vero:   " + " ".join(f"{k} {v:.2f}" for k, v in VERI_S2.items()))


if __name__ == "__main__":
    main()
