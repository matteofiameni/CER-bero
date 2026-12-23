"""Genera docs/artifact/index.html: pagina interattiva di analisi dei log (flusso, messaggi, andamenti).

Legge le registrazioni (analisi/log.py), calcola i dati dei grafici, prende un esempio reale di
ogni messaggio del protocollo e li inietta nel modello docs/artifact/template.html.
La nostra CER è esclusa da tutti i dati dei grafici.

Uso (dalla radice del repo): python3 -m analisi.genera_artifact
"""
from __future__ import annotations

import json
import statistics as st
from datetime import date

from analisi.log import RADICE, carica

MESI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"]
NOMI = {
    "m261219-73691f": ("Sandbox 1", "19/12 17:15"),
    "m261219-89cb5b": ("Match 1", "19/12 18:11"),
    "m261219-7948b8": ("Sandbox 2", "19/12 20:55"),
    "m261219-db1ed7": ("Match 2", "19/12 21:10"),
    "m261220-e3eb98": ("Sandbox 3", "20/12 04:20"),
    "m261220-861e30": ("Sandbox 4", "20/12 10:18"),
    "m261220-daae3b": ("Match 3", "20/12 11:12"),
}


def tronca(o, n=2, prof=0):
    """Accorcia liste e stringhe lunghe per mostrare la struttura di un messaggio."""
    if isinstance(o, dict):
        return {k: tronca(v, n, prof + 1) for k, v in o.items()}
    if isinstance(o, list):
        if all(not isinstance(x, (dict, list)) for x in o) and len(o) <= 8:
            return o
        resto = len(o) - n
        out = [tronca(x, n, prof + 1) for x in o[:n]]
        if resto > 0:
            out.append(f"… altri {resto} elementi")
        return out
    if isinstance(o, str) and len(o) > 110:
        return o[:107] + "…"
    return o


def manche_dati(m) -> dict:
    righe, cers, eventi, ore_p, ore_s, lead_ids = [], [], {}, [], [], []
    fin = {}
    for t, o in enumerate(m.ticks):
        f = o["forecast"]
        prezzi = f["prezzi_eur_mwh"]
        sole = f["indice_solare"]
        altre = [c for c in o["market"]["cers"] if c["id"] != m.cer]
        d0 = date.fromisoformat(o["tick_start"][:10])
        piatti = [x for g in prezzi for x in g]
        righe.append({
            "t": t, "mese": MESI[d0.month - 1], "dal": o["tick_start"][:10],
            "pm": round(st.mean(piatti), 1), "pmin": round(min(piatti), 1), "pmax": round(max(piatti), 1),
            "sole": round(st.mean(x for g in sole for x in g), 3),
            "imm": round(st.mean(st.mean(c["listino"]["non_impresa"]["immissione"]) for c in altre), 4),
            "perm": round(st.mean(c["permanenza"]["non_impresa_eur_mese"] for c in altre), 2),
        })
        ore_p.append([round(st.mean(g[h] for g in prezzi), 1) for h in range(24)])
        ore_s.append([round(st.mean(g[h] for g in sole), 3) for h in range(24)])
        for c in altre:
            cers.append({"t": t, "cer": c["id"], "m": c["members"]})
            fin[c["id"]] = c["members"]
        for e in f["eventi"]:
            eventi[(e["tipo"], e["dal"], e["al"])] = e.get("intensita")
    leader = max(fin, key=fin.get)
    lead = []
    for o in m.ticks:
        c = next(x for x in o["market"]["cers"] if x["id"] == leader)
        lead.append({"imm": c["listino"]["non_impresa"]["immissione"], "pre": c["listino"]["non_impresa"]["prelievo"]})
    ev = []
    for (tp, a, b), inten in sorted(eventi.items(), key=lambda x: x[0][1]):
        t0 = next((i for i, o in enumerate(m.ticks) if o["tick_start"][:10] <= a <= o["tick_end"][:10]), 0)
        t1 = next((i for i, o in enumerate(m.ticks) if o["tick_start"][:10] <= b <= o["tick_end"][:10]), len(m.ticks) - 1)
        ev.append({"tipo": tp, "dal": a, "al": b, "t0": t0, "t1": t1, "int": inten})
    nome, quando = NOMI[m.id]
    return {
        "id": m.id, "nome": nome, "quando": quando, "kind": m.start["kind"], "reale": m.reale,
        "n": len(m.ticks), "giorni": m.start["tick_days"], "timeout": m.start["timeout_s"],
        "righe": righe, "cers": cers, "eventi": ev, "ore_p": ore_p, "ore_s": ore_s,
        "leader": leader, "lead": lead,
    }


def messaggi() -> list[dict]:
    """Un esempio reale (accorciato) di ogni messaggio, dal Match 1; hello e decision dal README."""
    visti: dict = {}
    m1 = "20261219-180635.jsonl"
    for riga in open(RADICE / "registrazioni" / m1):
        r = json.loads(riga)
        d = r["dati"]
        if r["tipo"] == "messaggio" and d.get("type") == "tick" and d["tick"] == 3:
            visti["tick"] = d
        elif r["tipo"] == "messaggio" and d.get("type") in ("welcome", "match_start", "ack", "tick_closed", "match_end") \
                and d.get("type") not in visti and (d.get("type") != "match_start" or d.get("cer_id") == "cer_08"):
            visti[d["type"]] = d
    welcome = dict(visti["welcome"])
    welcome["team"] = "<nome del team>"
    hello = {"type": "hello", "token": "cer_<segreto del team>"}
    decision = {
        "type": "decision", "tick": 3, "nonce": "<copiato dal tick>",
        "decision": {
            "listino": {
                "non_impresa": {"immissione": [0, 0, 0.02, 0.02, 0.05, 0.05], "prelievo": [0, 0, 0.03, 0.03, 0, 0]},
                "impresa": {"immissione": [0, 0, 0, 0, 0, 0], "prelievo": [0, 0, 0, 0, 0, 0]},
            },
            "permanenza": {"non_impresa_eur_mese": 0.4, "impresa_eur_mese": 0.0},
            "offerte": [{"candidate_id": "p0123", "bonus_eur": 60}],
            "campagne": [{"tipo": "famiglia_prosumer", "contatti": 40, "puntata_eur": 2.0}],
            "sociale_eur": 12.5,
        },
    }
    ack = dict(visti["ack"])
    ack["nonce"] = "<lo stesso nonce>"
    return [
        {"id": "hello", "da": "agente", "json": hello},
        {"id": "welcome", "da": "server", "json": welcome},
        {"id": "match_start", "da": "server", "json": tronca(visti["match_start"], 3)},
        {"id": "tick", "da": "server", "json": tronca(visti["tick"], 2)},
        {"id": "decision", "da": "agente", "json": decision},
        {"id": "ack", "da": "server", "json": ack},
        {"id": "tick_closed", "da": "server", "json": visti["tick_closed"]},
        {"id": "match_end", "da": "server", "json": visti["match_end"]},
    ]


def main():
    dati = {"manche": [manche_dati(m) for m in carica()], "messaggi": messaggi()}
    cartella = RADICE / "docs" / "artifact"
    modello = (cartella / "template.html").read_text()
    pagina = modello.replace("/*DATI*/null", json.dumps(dati, ensure_ascii=False, separators=(",", ":")))
    (cartella / "index.html").write_text(pagina)
    print(f"scritto {cartella / 'index.html'} ({len(pagina) // 1024} KB)")


if __name__ == "__main__":
    main()
