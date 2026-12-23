"""Valutazione di strategie su molti mondi casuali, in parallelo.

Ogni scenario è un mondo diverso: seed, variante del comportamento dei membri, numero di CER (da 7 a 21,
la metà delle volte 9 come nell'arena vera), posizione della nostra CER, popolazione mista di avversari
(archetipi e genomi casuali) e definizione dei bot di riferimento (sociale basso, medio o alto).
I riferimenti dipendono solo dallo scenario: si calcolano una volta e si riusano per ogni strategia.
"""
from __future__ import annotations

import dataclasses
import multiprocessing as mp
import random
import statistics as st
import sys
from dataclasses import dataclass

from cerarena import strategie as S
from cerarena.agenti import Passivo, Ragionevole
from cerarena.esegui import PESI, normalizza
from cerarena.motore import Arena
from cerarena.parametri import VARIANTI

QUOTE_RIF = {"alto": 0.25}      # riferimento sociale fisso e prudente: nessun tetto da applicare, il denominatore resta grande
MAX_QUOTA_SOCIALE = 0.40        # plausibilità: il team esterno versa fino al 37-40% in manche reali e sandbox (docs/dati-team.md); round 4: 0,30, round 1-3: 0,20
PENA_INSOLVENZA = -0.5          # in arena l'insolvenza azzera la CER: nell'obiettivo costa più di uno 0
MAX_MEMBRI = 400              # plausibilità: nelle manche reali le CER migliori arrivano a 355-390 membri (docs/dati-team.md); round 1-4: 250


@dataclass(frozen=True)
class Scenario:
    seed: int
    variante: str
    n_cer: int
    slot: int
    avversari: tuple          # genomi (JSON) degli altri n_cer − 1
    rif: str
    perm_min: int
    scala_mercato: float
    tetto: float = 0.30      # tetto premi alle imprese in quota di incentivo: incognita del regolamento, estratta per mondo


def scenario(seed: int) -> Scenario:
    import json
    rng = random.Random(f"scenario-{seed}")
    r = rng.random()
    n = 9 if r < 0.5 else (rng.choice([7, 8]) if r < 0.6 else (rng.randint(10, 15) if r < 0.9 else rng.randint(16, 21)))
    avv = []
    for _ in range(n - 1):
        g = S.genoma_casuale(rng) if rng.random() < 0.6 else S.ARCHETIPI[rng.choice(list(S.ARCHETIPI))]
        avv.append(json.dumps(g, sort_keys=True))
    return Scenario(seed, rng.choice(list(VARIANTI)), n, rng.randrange(n), tuple(avv), "alto",
                    rng.choice([30, 30, 60]), (n / 9.0) if rng.random() < 0.7 else 1.0,
                    round(random.Random(f"tetto-{seed}").uniform(0.30, 0.50), 3))


def _gioca(sc: Scenario, nostro) -> Arena:
    import json
    squadra = [S.costruisci(json.loads(g)) for g in sc.avversari]
    squadra.insert(sc.slot, nostro)
    a = Arena(sc.seed, dataclasses.replace(VARIANTI[sc.variante], tetto_imprese_quota=sc.tetto), sc.perm_min, sc.n_cer, sc.scala_mercato)
    for _ in range(25):
        a.passo({i: ag.decidi(a.osservazione(i)) for i, ag in enumerate(squadra)})
    return a


_CACHE: dict = {}


def riferimenti(sc: Scenario):
    if sc not in _CACHE:
        pas = _gioca(sc, Passivo()).indicatori(sc.slot)
        rag = _gioca(sc, Ragionevole(QUOTE_RIF[sc.rif])).indicatori(sc.slot)
        _CACHE[sc] = (pas, rag)
    return _CACHE[sc]


def valuta_scenario(arg) -> dict:
    genoma, sc = arg
    pas, rag = riferimenti(sc)
    a = _gioca(sc, S.costruisci(genoma))
    punteggi = []
    for i in range(sc.n_cer):
        ind = a.indicatori(i)
        n = normalizza(ind, pas, rag)
        tot = sum(PESI[k] * n[k] for k in PESI)
        if ind["insolvente"]:
            tot = min(tot, 0.0)
        # fuori dall'intervallo in cui il simulatore è tarato il punteggio non si fida: vale al più 0
        fuori = ind["sociale"] > MAX_QUOTA_SOCIALE * max(ind["incentivo"], 1.0) or ind["membri"] > MAX_MEMBRI
        tot_c = min(tot, 0.0) if fuori else tot
        if ind["insolvente"]:
            tot_c = PENA_INSOLVENZA
        punteggi.append((tot, n, ind, tot_c, fuori))
    tot, n, ind, tot_c, fuori = punteggi[sc.slot]
    posizione = 1 + sum(1 for i, p in enumerate(punteggi) if i != sc.slot and p[0] > tot)   # classifica col punteggio del README
    return {"seed": sc.seed, "variante": sc.variante, "n_cer": sc.n_cer, "rif": sc.rif, "totale": tot, "totale_cap": tot_c, "norm": n, "posizione": posizione,
            "quota_posizione": 1 - (posizione - 1) / max(sc.n_cer - 1, 1), "fuori": fuori, "membri": ind["membri"], "cassa": ind["cassa"], "insolvente": ind["insolvente"]}


class Valutatore:
    """Pool di processi che resta aperto: i riferimenti calcolati dai lavoratori si riusano tra una strategia e l'altra."""

    def __init__(self, seeds, processi: int | None = None):
        self.scenari = [scenario(s) for s in seeds]
        self.pool = mp.Pool(processi or mp.cpu_count())

    def valuta(self, genoma: dict) -> dict:
        ris = self.pool.map(valuta_scenario, [(genoma, sc) for sc in self.scenari], chunksize=4)
        return aggrega(ris)

    def chiudi(self):
        self.pool.close()
        self.pool.join()


def aggrega(ris: list[dict]) -> dict:
    """`media` segue il README; `media_cap` è l'obiettivo da ottimizzare: uguale a `media` ma nei mondi in cui la nostra CER esce
    dall'intervallo plausibile (sociale oltre il 30% dell'incentivo, oltre 250 membri) vale al più 0. Posizione e vittorie sono calcolate sul punteggio con tetto."""
    t = [r["totale"] for r in ris]
    tc = [r["totale_cap"] for r in ris]
    per_var: dict = {}
    for r in ris:
        per_var.setdefault(r["variante"], []).append(r["totale_cap"])
    medie_var = {k: st.mean(v) for k, v in per_var.items()}
    per_n: dict = {}
    for r in ris:
        per_n.setdefault("9" if r["n_cer"] == 9 else ("7-8" if r["n_cer"] < 9 else ("10-15" if r["n_cer"] <= 15 else "16-21")), []).append(r["totale_cap"])
    peggiore = min(medie_var, key=medie_var.get)
    return {"media": st.mean(t), "media_cap": st.mean(tc), "sd_cap": st.pstdev(tc), "mediana_cap": st.median(tc),
            "robusto": 0.7 * st.mean(tc) + 0.3 * medie_var[peggiore],
            "peggiore_variante": f"{peggiore}: {medie_var[peggiore]:.3f}", "per_variante": {k: round(v, 3) for k, v in medie_var.items()},
            "per_n_cer": {k: round(st.mean(v), 3) for k, v in per_n.items()}, "vittorie": sum(1 for r in ris if r["posizione"] == 1) / len(ris),
            "quota_posizione": st.mean(r["quota_posizione"] for r in ris), "fuori_intervallo": sum(1 for r in ris if r["fuori"]) / len(ris), "insolvenze": sum(1 for r in ris if r["insolvente"]) / len(ris),
            "norm": {k: round(st.mean(r["norm"][k] for r in ris), 3) for k in PESI}, "mondi": len(ris)}


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 80
    v = Valutatore(range(1000, 1000 + n))
    try:
        for nome, g in S.ARCHETIPI.items():
            r = v.valuta(g)
            print(f"{nome:14s} cap {r['media_cap']:+.3f} (README {r['media']:+.2f}) sd {r['sd_cap']:.2f} vittorie {r['vittorie']:.2f} pos {r['quota_posizione']:.2f} fuori {r['fuori_intervallo']:.2f} insolv {r['insolvenze']:.2f} | {r['norm']}", flush=True)
    finally:
        v.chiudi()
