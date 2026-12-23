"""Registra una partita completa (mondo, turni, decisioni) per l'arena grafica.

Uso: python3 -m cerarena.replay [seed] [file_genoma_nostro]
Scrive arena/replay.js (letto da arena/index.html anche aprendolo da file).
"""
from __future__ import annotations

import dataclasses
import json
import sys
from pathlib import Path

from cerarena import strategie as S
from cerarena.batch import scenario
from cerarena.motore import Arena
from cerarena.parametri import VARIANTI
from cerarena.mondo import data, turni

RADICE = Path(__file__).resolve().parent.parent


def _etichetta(g: dict) -> str:
    for nome, a in S.ARCHETIPI.items():
        if a == g:
            return nome
    s = g.get("sociale", {}).get("tipo", "?")
    r = g.get("reclutamento", {})
    return f"mista · {g['listino']['tipo']}" + (" · recluta" if (r.get("campagne") or r.get("offerte")) else "") + f" · soc:{s}"


def _turno(a: Arena, dec: dict, t: int) -> dict:
    d0, n = turni()[t]
    cers = []
    for i, c in enumerate(a.cers):
        s = c.storia[-1]
        d = dec[i]
        lst = d["listino"]
        cers.append({"membri": s["membri"], "cassa": s["cassa"], "fid": s["fid"], "rep": s["rep"], "inc": s["inc"], "sociale": s["sociale"],
                     "entrati": s["entrati"], "usciti": s["usciti"],
                     "imm": round(sum(lst["non_impresa"]["immissione"]) / 6, 4), "pre": round(sum(lst["non_impresa"]["prelievo"]) / 6, 4),
                     "perm": round(d["permanenza"]["non_impresa_eur_mese"], 2), "camp": len(d.get("campagne", [])), "off": len(d.get("offerte", [])),
                     "soc": round(d.get("sociale_eur", 0.0), 2)})
    return {"t": t, "d0": d0, "n": n, "data": data(d0).isoformat(), "cers": cers}


def partita(seed: int, genoma_nostro: dict | None = None, nome_nostro: str = "nostra", decidi=None):
    """Genera la partita un turno alla volta: prima ("meta", mondo), poi ("turno", record) per ogni turno, infine ("fine", finali).

    `decidi(osservazioni, a) -> {idx: decisione}`: se assente le decisioni si calcolano qui; nella modalità live le calcolano processi separati."""
    sc = scenario(seed)
    geni = [json.loads(g) for g in sc.avversari]
    etichette = [_etichetta(g) for g in geni]
    geni.insert(sc.slot, genoma_nostro or S.ARCHETIPI["reclutatrice"])
    etichette.insert(sc.slot, nome_nostro)
    a = Arena(seed, dataclasses.replace(VARIANTI[sc.variante], tetto_imprese_quota=sc.tetto), sc.perm_min, sc.n_cer, sc.scala_mercato)
    m = a.mondo
    meta = {"seed": seed, "variante": sc.variante, "n_cer": sc.n_cer, "slot": sc.slot, "permanenza_min": sc.perm_min, "etichette": etichette, "ids": [c.id for c in a.cers]}
    mondo = {"eventi": [{"tipo": e.tipo, "dal": e.dal, "al": e.al, "intensita": e.intensita} for e in m.eventi],
             "prezzo": [[round(x, 1) for x in g] for g in m.prezzo], "sole": [[round(x, 2) for x in g] for g in m.sole]}
    yield "meta", {"meta": meta, "mondo": mondo}
    squadra = [S.costruisci(g) for g in geni]
    for t in range(25):
        obs = {i: a.osservazione(i) for i in range(sc.n_cer)}
        dec = decidi(obs, a) if decidi else {i: squadra[i].decidi(o) for i, o in obs.items()}
        a.passo(dec)
        yield "turno", _turno(a, dec, t)
    yield "fine", [a.indicatori(i) for i in range(sc.n_cer)]


def registra_partita(seed: int, genoma_nostro: dict | None = None, nome_nostro: str = "nostra") -> dict:
    out = {"turni": []}
    for tipo, x in partita(seed, genoma_nostro, nome_nostro):
        if tipo == "meta":
            out.update(x)
        elif tipo == "turno":
            out["turni"].append(x)
        else:
            out["meta"]["finali"] = x
    return out


if __name__ == "__main__":
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 7001
    g = None
    if len(sys.argv) > 2:
        g = json.load(open(sys.argv[2]))["genoma"]
    r = registra_partita(seed, g)
    (RADICE / "arena" / "replay.js").write_text("window.REPLAY=" + json.dumps(r, separators=(",", ":")) + ";\n")
    print("scritto arena/replay.js:", r["meta"]["n_cer"], "CER, seed", seed)
