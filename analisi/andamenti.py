"""Andamenti tick per tick di ogni manche (mondo e altre CER, senza la nostra CER).

Per ogni turno estrae dall'osservazione: prezzo (media e min-max orario) e indice solare
medio dal forecast; membri, listino di immissione medio e permanenza media delle altre CER
da market.cers[]; gli eventi del forecast. Alimenta i grafici del documento di analisi.

Uso: python3 -m analisi.andamenti > andamenti.json
"""
from __future__ import annotations

import json
import statistics as st
import sys
from datetime import date

from analisi.log import carica

MESI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"]


def andamenti(manche) -> dict:
    righe, cer_righe, eventi = [], [], {}
    for t, o in enumerate(manche.ticks):
        f = o["forecast"]
        prezzi = [x for g in f["prezzi_eur_mwh"] for x in g]
        sole = [x for g in f["indice_solare"] for x in g]
        altre = [c for c in o["market"]["cers"] if c["id"] != manche.cer]
        d0 = date.fromisoformat(o["tick_start"][:10])
        righe.append({
            "t": t, "mese": MESI[d0.month - 1],
            "pm": round(st.mean(prezzi), 1), "pmin": round(min(prezzi), 1), "pmax": round(max(prezzi), 1),
            "sole": round(st.mean(sole), 3),
            "imm": round(st.mean(st.mean(c["listino"]["non_impresa"]["immissione"]) for c in altre), 3),
            "perm": round(st.mean(c["permanenza"]["non_impresa_eur_mese"] for c in altre), 2),
        })
        cer_righe += [{"t": t, "cer": c["id"], "m": c["members"]} for c in altre]
        for e in f["eventi"]:
            eventi[(e["tipo"], e["dal"], e["al"])] = e.get("intensita")
    return {"cer": manche.cer, "reale": manche.reale, "righe": righe, "cers": cer_righe,
            "eventi": [{"tipo": k[0], "dal": k[1], "al": k[2], "int": v} for k, v in sorted(eventi.items(), key=lambda x: x[0][1])]}


if __name__ == "__main__":
    json.dump({m.id: andamenti(m) for m in carica()}, sys.stdout, ensure_ascii=False)
