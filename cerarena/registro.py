"""Registro append-only delle prove: ogni valutazione di una strategia lascia un record.

Il registro è un file JSONL (registro/prove.jsonl) nel repo: resta nella cronologia git e si rilegge
senza strumenti. La documentazione finale (scala delle prove, miglioramenti e peggioramenti)
si genera da qui con `python3 -m cerarena.registro`.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

from cerarena import VERSIONE_MOTORE

FILE = Path(__file__).resolve().parent.parent / "registro" / "prove.jsonl"


def hash_parametri(p: dict) -> str:
    return hashlib.sha1(json.dumps(p, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:10]


def registra(nome: str, versione: str, parametri: dict, risultati: dict, *, mondi: int, varianti: list[str], avversari: list[str],
             nota: str = "", file: Path = FILE) -> dict:
    """Aggiunge una prova. `risultati`: medie, deviazioni e indicatori già aggregati dal chiamante."""
    file.parent.mkdir(parents=True, exist_ok=True)
    n = sum(1 for _ in open(file)) + 1 if file.exists() else 1
    rec = {"id": n, "ts": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "strategia": nome, "versione": versione,
           "hash_parametri": hash_parametri(parametri), "parametri": parametri, "motore": VERSIONE_MOTORE, "mondi": mondi,
           "varianti": varianti, "avversari": avversari, "risultati": risultati, "nota": nota}
    with open(file, "a") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def leggi(file: Path = FILE) -> list[dict]:
    return [json.loads(r) for r in open(file)] if file.exists() else []


def scala(file: Path = FILE) -> str:
    """Tabella in Markdown della scala delle prove, con la variazione rispetto alla prova precedente della stessa strategia."""
    righe = ["| # | Strategia | Versione | Mondi | Punteggio medio | Δ | Peggior variante | Nota |", "|---|---|---|---|---|---|---|---|"]
    prec: dict[str, float] = {}
    for r in leggi(file):
        m = r["risultati"].get("media", 0.0)
        d = m - prec[r["strategia"]] if r["strategia"] in prec else None
        prec[r["strategia"]] = m
        worst = r["risultati"].get("peggiore_variante", "")
        righe.append(f"| {r['id']} | {r['strategia']} | {r['versione']} | {r['mondi']} | {m:.3f} | {'' if d is None else f'{d:+.3f}'} | {worst} | {r['nota']} |")
    return "\n".join(righe)


if __name__ == "__main__":
    print(scala())
