"""Caricamento delle registrazioni (registrazioni/*.jsonl) in manche strutturate.

Una manche = match_start + sequenza di (tick, decisione, ack). Le manche reali
sono quelle da 25 turni con CER completa; le sandbox da 15 turni servono da verifica.
"""
from __future__ import annotations

import glob
import json
from dataclasses import dataclass, field
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent
REALI = {"m261219-89cb5b", "m261219-db1ed7", "m261220-daae3b"}  # cer_08, cer_05, cer_04


@dataclass
class Manche:
    id: str
    start: dict
    ticks: list = field(default_factory=list)      # observation per turno
    decisioni: dict = field(default_factory=dict)  # tick -> decisione inviata
    acks: dict = field(default_factory=dict)       # tick -> ack
    ts: float = 0.0

    @property
    def reale(self) -> bool:
        return self.id in REALI

    @property
    def cer(self) -> str:
        return self.start["cer_id"]


def carica(cartella: Path = RADICE / "registrazioni") -> list[Manche]:
    manche: list[Manche] = []
    cur: Manche | None = None
    for f in sorted(glob.glob(str(cartella / "*.jsonl"))):
        for riga in open(f):
            try:
                r = json.loads(riga)
            except ValueError:
                continue
            d = r["dati"]
            if r["tipo"] == "messaggio" and d.get("type") == "match_start":
                cur = Manche(d["match_id"], d, ts=r["ts"])
                manche.append(cur)
            elif cur is None:
                continue
            elif r["tipo"] == "messaggio" and d.get("type") == "tick":
                cur.ticks.append(d["observation"])
            elif r["tipo"] == "decisione":
                cur.decisioni[d["tick"]] = d["decisione"]
            elif r["tipo"] == "ack":
                cur.acks[d.get("tick")] = d
    return [m for m in manche if m.ticks]


def valore(x):
    """Numero dalla serie oraria sporca: stringhe con virgola, 'NaN', 'n/d', -9999 -> None."""
    if isinstance(x, bool) or x is None:
        return None
    if isinstance(x, str):
        s = x.strip().replace(",", ".")
        try:
            x = float(s)
        except ValueError:
            return None
    if x != x or x <= -9000:
        return None
    return float(x)


def serie_membro(mem: dict):
    """(ore, imm[], pre[], qualita[]) del turno precedente; None dove il dato è inutilizzabile."""
    s = mem.get("last_tick_kwh")
    if not s:
        return None
    n = s["ore"]
    imm = [None] * n
    pre = [None] * n
    qual = ["?"] * n
    for h, i, p, q in s["serie"]:
        if 0 <= h < n:
            imm[h], pre[h], qual[h] = valore(i), valore(p), q
    return n, imm, pre, qual


def pulisci(serie: list, soglia: float = 8.0) -> list:
    """Corregge unità (Wh scambiati per kWh: /1000) e scarta gli outlier residui (-> None).

    Riferimento: mediana dei valori positivi della serie stessa.
    """
    pos = sorted(x for x in serie if x is not None and x > 0)
    if len(pos) < 10:
        return list(serie)
    med = pos[len(pos) // 2]
    out = []
    for x in serie:
        if x is not None and x > soglia * med:
            y = x / 1000.0
            x = y if 0.02 * med <= y <= soglia * med else None
        out.append(x)
    return out


def condiviso_da_membri(membri: list, ore_max: int = 400):
    """Ricostruisce la serie oraria (imm, pre) della CER sommando i membri puliti;
    i buchi (None) si lasciano a 0 e si conta quanti sono."""
    imm = [0.0] * ore_max
    pre = [0.0] * ore_max
    buchi = 0
    n = 0
    for mem in membri:
        s = serie_membro(mem)
        if not s:
            continue
        n, i, p, _ = s
        i, p = pulisci(i), pulisci(p)
        for h in range(n):
            if i[h] is None or p[h] is None:
                buchi += 1
            imm[h] += i[h] or 0.0
            pre[h] += p[h] or 0.0
    return imm[:n or ore_max], pre[:n or ore_max], buchi
