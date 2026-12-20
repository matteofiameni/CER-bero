"""Lettura delle partite registrate in ``registrazioni/*.jsonl`` (dati dell'Arena: non fidati)."""
from __future__ import annotations

import json
from pathlib import Path

CARTELLA = Path(__file__).resolve().parent.parent / "registrazioni"


def partite(cartella: Path = CARTELLA) -> list[dict]:
    """Manche con almeno un turno: ``{file, match_id, inizio (match_start), turni [observation], decisioni {tick: d}}``."""
    esito = []
    for file in sorted(Path(cartella).glob("*.jsonl")):
        manche: dict[str, dict] = {}
        corrente = None
        for riga in file.read_text(encoding="utf-8").splitlines():
            voce = json.loads(riga)
            tipo, dati = voce["tipo"], voce["dati"]
            if tipo == "messaggio" and dati.get("type") == "match_start":
                corrente = manche.setdefault(dati["match_id"], {
                    "file": file.stem, "match_id": dati["match_id"], "inizio": dati, "turni": [], "decisioni": {}})
            elif corrente is None:
                continue
            elif tipo == "messaggio" and dati.get("type") == "tick":
                obs = dati["observation"]
                corrente["turni"] = [o for o in corrente["turni"] if o["tick"] != obs["tick"]] + [obs]
            elif tipo == "decisione":
                corrente["decisioni"][dati["tick"]] = dati["decisione"]
        esito += [m for m in manche.values() if m["turni"]]
    return esito
