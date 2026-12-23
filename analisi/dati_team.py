"""Lettura dei log del team esterno (cartella `Dati/` del loro repo, clonata fuori dal progetto) e confronto col nostro motore.

Uso: python3 -m analisi.dati_team CARTELLA_DATI
Le due manche reali in comune con le nostre (89cb5b, db1ed7) sono rigiocate nel motore con le loro decisioni e
confrontate con il log (membri, incentivo, energia). Le altre quattro sono sandbox da 15 turni: si riassumono soltanto.
"""
from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

from analisi.log import Manche
from cerarena import convalida as C
from cerarena.parametri import VARIANTI


def carica_team(cartella: str) -> list[Manche]:
    out = []
    for d in sorted(glob.glob(f"{cartella}/*_m26*")):
        m = None
        for riga in open(f"{d}/eventi.jsonl"):
            e = json.loads(riga)["event"]
            if e["type"] == "match_start":
                m = Manche(e["match_id"], e)
            elif m and e["type"] == "tick":
                m.ticks.append(e["observation"])
        if not m or not m.ticks:
            continue
        for f in sorted(glob.glob(f"{d}/turni/tick_*.json")):
            t = json.load(open(f))
            m.decisioni[t["tick"]] = t["decisione_inviata"]
        out.append(m)
    return out


def riassunto(m: Manche) -> dict:
    o = m.ticks[-1]["cer"]; y = o["year_to_date"]
    ric = {k: m.ticks[-1]["market"]["cers"] for k in ("c",)}["c"]
    return {"match": m.id, "cer": m.cer, "turni": m.start["n_ticks"], "giorni_turno": m.start["tick_days"], "membri": len(o["members"]),
            "incentivo": round(y["incentivo_maturato"]), "sociale": round(y["sociale"]), "quota_sociale": round(y["sociale"] / max(y["incentivo_maturato"], 1), 3),
            "condivisa_MWh": round(y["energia_condivisa_kwh"] / 1000), "cassa": round(o["cash_cents"] / 100),
            "rivali_membri_finali": sorted(x["members"] for x in ric)}


if __name__ == "__main__":
    ms = carica_team(sys.argv[1])
    for m in ms:
        print(json.dumps(riassunto(m), ensure_ascii=False))
    par = VARIANTI["base"]
    for m in ms:
        if m.start["n_ticks"] != 25:
            continue
        a, mia = C.replay(m, par)
        print("\nREPLAY", m.id, m.cer)
        for k, v in C.confronta(m, a, mia).items():
            print(" ", k, v)
