"""Generatore di mondi: prezzi, sole, eventi e previsioni, tutti da un seed.

Tutti i team di una manche vivono nello stesso mondo (README, «Il mondo intorno»):
qui il mondo è un oggetto separato dalle CER, costruito una volta per seed.
"""
from __future__ import annotations

import datetime as dt
import functools
import json
import math
import random
from dataclasses import dataclass, field
from pathlib import Path

CAL = Path(__file__).resolve().parent / "dati" / "calibrazione.json"
INIZIO = dt.date(2027, 1, 1)
GIORNI_TURNO = 15
N_TURNI = 25


@functools.lru_cache(maxsize=1)
def calibrazione() -> dict:
    return json.loads(CAL.read_text())


def turni() -> list[tuple[int, int]]:
    """(primo giorno, numero di giorni) di ogni turno: 24 turni da 15 giorni e uno da 5."""
    out = []
    for t in range(N_TURNI):
        d0 = t * GIORNI_TURNO
        out.append((d0, min(GIORNI_TURNO, 365 - d0)))
    return out


def data(giorno: int) -> dt.date:
    return INIZIO + dt.timedelta(days=giorno)


@dataclass
class Evento:
    tipo: str
    dal: int
    al: int
    intensita: float

    def attivo(self, g: int) -> bool:
        return self.dal <= g <= self.al


@dataclass
class Mondo:
    seed: int
    prezzo: list = field(default_factory=list)       # [giorno][ora] €/MWh
    sole: list = field(default_factory=list)         # [giorno][ora] indice 0..1
    consumo: list = field(default_factory=list)      # [giorno] fattore sui consumi
    eventi: list = field(default_factory=list)

    @staticmethod
    def genera(seed: int) -> "Mondo":
        c = calibrazione()["mondo"]
        rng = random.Random(f"mondo-{seed}")
        w = Mondo(seed)
        # eventi
        for tipo, par in c["eventi"].items():
            n = _poisson(rng, par["n_per_match"])
            for _ in range(n):
                dur = max(1, int(round(rng.expovariate(1 / max(par["durata_media_giorni"] - 1, 0.5))) + 1))
                dal = rng.randrange(20, 345)
                inten = max(0.1, min(1.5, rng.gauss(par["intensita_media"], 0.15)))
                w.eventi.append(Evento(tipo, dal, min(364, dal + dur - 1), round(inten, 2)))
        # prezzo e sole
        sig = math.sqrt(math.log(1 + c["prezzo_cv_giornaliero"] ** 2))
        lf = 0.0
        for g in range(365):
            m = (data(g).month - 1)
            lf = 0.85 * lf + sig * math.sqrt(1 - 0.85 ** 2) * rng.gauss(0, 1)
            base = c["prezzo_mensile"][m] * math.exp(lf - sig * sig / 2)
            nuvola = max(0.05, min(2.3, rng.gauss(1.0, c["sole_cv_giornaliero"])))
            cons = 1.0
            mult_p = 1.0
            for e in w.eventi:
                if e.attivo(g):
                    if e.tipo == "maltempo_prolungato":
                        nuvola *= (1 - e.intensita)
                    elif e.tipo == "ondata_di_calore":
                        cons *= 1 + 0.5 * e.intensita
                        mult_p *= 1 + 0.3 * e.intensita
                    elif e.tipo == "picco_di_prezzo":
                        mult_p *= 1 + e.intensita
            forma_s = c["sole_forma_oraria_mensile"][m]
            w.prezzo.append([max(5.0, base * mult_p * c["prezzo_forma_oraria"][h] * (1 + rng.gauss(0, 0.04))) for h in range(24)])
            w.sole.append([max(0.0, min(1.0, forma_s[h] * nuvola)) for h in range(24)])
            w.consumo.append(cons)
        return w

    def prezzo_medio(self, d0: int, n: int) -> float:
        v = [x for g in range(d0, d0 + n) for x in self.prezzo[g]]
        return sum(v) / len(v)

    def previsione(self, tick: int, rng: random.Random) -> dict:
        """Forecast del turno: l'incertezza cresce verso la fine; gli eventi sono annunciati in modo non sempre affidabile."""
        d0, n = turni()[tick]
        prezzi, sole = [], []
        for i, g in enumerate(range(d0, d0 + n)):
            sd = 0.04 + 0.012 * i
            prezzi.append([round(self.prezzo[g][h] * (1 + rng.gauss(0, sd)), 1) for h in range(24)])
            sole.append([round(max(0.0, self.sole[g][h] * (1 + rng.gauss(0, sd * 1.5))), 3) for h in range(24)])
        eventi, avvisi = [], []
        for e in self.eventi:
            if e.al >= d0 and e.dal < d0 + n and rng.random() < 0.8:
                eventi.append({"tipo": e.tipo, "dal": data(e.dal).isoformat(), "al": data(e.al).isoformat(),
                               "intensita": round(max(0.05, e.intensita + rng.gauss(0, 0.1)), 2)})
                avvisi.append(f"{e.tipo.replace('_', ' ').capitalize()} dal {data(e.dal)} al {data(e.al)}")
        return {"giorni": n, "primo_giorno": data(d0).isoformat(), "prezzi_eur_mwh": prezzi,
                "indice_solare": sole, "eventi": eventi, "avvisi": avvisi}


def _poisson(rng: random.Random, lam: float) -> int:
    limite, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= limite:
            return k
        k += 1


def mondo_da_log(manche) -> Mondo:
    """Mondo costruito dal forecast registrato in una manche reale (prezzi, sole ed eventi veri, per la convalida)."""
    from analisi.log import valore
    w = Mondo(seed=-1)
    w.prezzo = [[100.0] * 24 for _ in range(365)]
    w.sole = [[0.0] * 24 for _ in range(365)]
    w.consumo = [1.0] * 365
    visti = set()
    for t, o in enumerate(manche.ticks):
        d0, n = turni()[t]
        f = o["forecast"]
        for i, (gp, gs) in enumerate(zip(f["prezzi_eur_mwh"], f["indice_solare"])):
            g = d0 + i
            if g >= 365:
                break
            pr = [valore(x) for x in gp]
            so = [valore(x) for x in gs]
            base = [x for x in pr if x is not None]
            mp = sum(base) / len(base) if base else 100.0
            w.prezzo[g] = [x if x is not None else mp for x in pr]
            w.sole[g] = [max(0.0, x) if x is not None else 0.0 for x in so]
        for e in f["eventi"]:
            k = (e["tipo"], e["dal"], e["al"])
            if k in visti:
                continue
            visti.add(k)
            dal = (dt.date.fromisoformat(e["dal"]) - INIZIO).days
            al = (dt.date.fromisoformat(e["al"]) - INIZIO).days
            w.eventi.append(Evento(e["tipo"], dal, al, e["intensita"]))
    for e in w.eventi:
        if e.tipo == "ondata_di_calore":
            for g in range(max(0, e.dal), min(364, e.al) + 1):
                w.consumo[g] *= 1 + 0.5 * e.intensita
    return w
