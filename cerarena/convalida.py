"""Convalida del motore per replay: stesso mondo e stesse decisioni pubbliche di una manche reale.

Uso: python3 -m cerarena.convalida [variante]
Per ciascun match reale rigioca le 9 CER: la nostra con le decisioni registrate (senza offerte,
gli id dei candidati non coincidono), le altre con listino e permanenza osservati in `market`.
Confronta traiettoria dei membri, energia, incentivo e flussi di cassa mensili con il log.
"""
from __future__ import annotations

import statistics as st
import sys

from analisi.log import carica
from cerarena.motore import Arena
from cerarena.mondo import mondo_da_log
from cerarena.parametri import VARIANTI


def replay(m, par, seed=1):
    a = Arena(seed, par, permanenza_min=60 if "permanenza_minima_giorni" in m.ticks[0].get("limits", {}) else 30)
    a.mondo = mondo_da_log(m)
    mia = int(m.cer.split("_")[1])
    for t in range(25):
        dec = {}
        obs_sim = a.osservazione(mia)
        for i in range(9):
            if i == mia:
                d = m.decisioni.get(t)
                if d:
                    dec[i] = dict(d, offerte=_mappa_offerte(d.get("offerte", []), m.ticks[t]["market"]["candidates"], obs_sim["market"]["candidates"]))
            else:
                nxt = m.ticks[min(t + 1, 24)]["market"]["cers"]
                c = [x for x in nxt if x["id"] == f"cer_{i:02d}"][0]
                dec[i] = {"listino": c["listino"], "permanenza": c["permanenza"]}
        a.passo(dec)
    return a, mia


def _mappa_offerte(offerte, reali, sim):
    """Traduce le offerte registrate in offerte a candidati simulati dello stesso tipo e della stessa provenienza."""
    info = {c["id"]: (c["type"], c["cer_attuale"] is None) for c in reali}
    usati, out = set(), []
    for of in offerte:
        k = info.get(of["candidate_id"])
        if not k:
            continue
        for c in sim:
            if c["id"] not in usati and (c["type"], c["cer_attuale"] is None) == k:
                usati.add(c["id"])
                out.append({"candidate_id": c["id"], "bonus_eur": of["bonus_eur"]})
                break
    return out


def errore(m, a, mia):
    """Errore sulla traiettoria dei membri: la nostra CER (esatta) pesa di più delle altre (a passi di 5, senza le loro campagne)."""
    reale = [len(o["cer"]["members"]) for o in m.ticks]
    sim = [60] + [h["membri"] for h in a.cers[mia].storia][:24]
    e_mia = st.mean(abs(x - y) / max(x, 20) for x, y in zip(reale, sim))
    altre = []
    for i in range(9):
        if i == mia:
            continue
        r = [[x for x in o["market"]["cers"] if x["id"] == f"cer_{i:02d}"][0]["members"] for o in m.ticks]
        sm = [60] + [h["membri"] for h in a.cers[i].storia][:24]
        altre.append(st.mean(abs(x - y) / max(x, 20) for x, y in zip(r, sm)))
    return e_mia, st.median(altre)


def confronta(m, a, mia):
    reale = m.ticks[-1]["cer"]
    ys = reale["year_to_date"]
    c = a.cers[mia]
    out = {"match": m.id, "nostra": m.cer}
    out["incentivo sim/reale"] = round(c.ytd["incentivo"] / ys["incentivo_maturato"], 2)
    out["condivisa sim/reale"] = round(c.ytd["condivisa"] / ys["energia_condivisa_kwh"], 2)
    out["immessa sim/reale"] = round(c.ytd["immessa"] / ys["energia_immessa_kwh"], 2)
    out["membri finali sim/reale"] = (len(c.membri), len(reale["members"]))
    # traiettorie dei membri delle altre CER (a passi di 5 nel log)
    err = []
    for i in range(9):
        serie_reale = [[x for x in o["market"]["cers"] if x["id"] == f"cer_{i:02d}"][0]["members"] for o in m.ticks]
        serie_sim = [60] + [s["membri"] for s in a.cers[i].storia]
        err.append(st.mean(abs(x - y) for x, y in zip(serie_reale, serie_sim[:25])))
    out["errore medio membri (assoluto, altre CER)"] = round(st.mean(e for i, e in enumerate(err) if i != mia), 1)
    out["finali altre CER sim"] = [len(a.cers[i].membri) for i in range(9) if i != mia]
    out["finali altre CER reale"] = [[x for x in m.ticks[-1]["market"]["cers"] if x["id"] == f"cer_{i:02d}"][0]["members"] for i in range(9) if i != mia]
    # flussi mensili: premio e acconto (somma sui turni del log)
    for k in ("acconto", "premio", "gestione", "permanenza", "sociale"):
        r = sum((o["cer"].get("last_tick") or {}).get("movimenti_cents", {}).get(k, 0) for o in m.ticks) / 100
        s = sum(h.get(k, 0) for h in [x for x in c.flussi]) if hasattr(c, "flussi") else None
        out[f"{k} reale"] = round(r)
    return out


if __name__ == "__main__":
    par = VARIANTI[sys.argv[1] if len(sys.argv) > 1 else "base"]
    for m in [x for x in carica() if x.reale]:
        a, mia = replay(m, par)
        for k, v in confronta(m, a, mia).items():
            print(f"  {k}: {v}")
        print()
