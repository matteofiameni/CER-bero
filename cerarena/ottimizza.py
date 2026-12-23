"""Ricerca evolutiva dei genomi di strategia su mondi casuali.

Uso: python3 -m cerarena.ottimizza [generazioni] [individui] [mondi_ricerca] [mondi_finale] [mondi_validazione]

Ogni individuo valutato lascia un record nel registro (registro/prove.jsonl) con versione
`MAJOR.MINOR.PATCH`: MAJOR = versione del catalogo di componenti, MINOR = generazione, PATCH = individuo.
I migliori sono poi riprovati su mondi mai visti in ricerca (validazione) e registrati a parte.
"""
from __future__ import annotations

import copy
import json
import random
import sys
from pathlib import Path

from cerarena import strategie as S
from cerarena.batch import Valutatore
from cerarena.manopole import MANOPOLE
from cerarena.registro import registra

MAJOR = 5        # cambia quando cambiano le regole del punteggio o il catalogo (5: limiti 400 membri e 40% sociale, modello dei membri ritarato)
RADICE = Path(__file__).resolve().parent.parent
MIGLIORI = RADICE / "registro" / "migliori"
LEVE = ("listino", "permanenza", "sociale", "riserva")
MAX = {"quota": 1.0, "k": 1.0, "alfa": 1.5, "budget": 1.0, "smorza": 0.8, "f_impresa": 2.0, "usa_fido": 1.0}


def _muta_nodo(x, rng, forza):
    if isinstance(x, dict):
        return {k: _muta_nodo(v, rng, forza) for k, v in x.items()}
    if isinstance(x, list):
        return [_muta_nodo(v, rng, forza) for v in x]
    if isinstance(x, bool):
        return (not x) if rng.random() < 0.1 * forza else x
    if isinstance(x, float):
        return x * rng.uniform(1 - 0.3 * forza, 1 + 0.4 * forza) + rng.gauss(0, 0.002 * forza) if rng.random() < 0.35 else x
    if isinstance(x, int) and not isinstance(x, bool):
        return max(1, int(round(x * rng.uniform(0.7, 1.4)))) if rng.random() < 0.2 * forza else x
    return x


def _clamp(x, nome=None):
    if isinstance(x, dict):
        return {k: _clamp(v, k) for k, v in x.items()}
    if isinstance(x, list):
        return [_clamp(v, nome) for v in x]
    if isinstance(x, float):
        return max(0.0, min(MAX.get(nome, 1e9), x))
    return x


def muta(g: dict, rng: random.Random, forza: float = 1.0) -> dict:
    if "manopole" in g:                                    # genoma a manopole: si mutano solo le sue costanti
        return {"manopole": _clamp(_muta_nodo(copy.deepcopy(g["manopole"]), rng, forza))}
    n = _muta_nodo(copy.deepcopy(g), rng, forza)
    fresco = S.genoma_casuale(rng)
    for leva in LEVE:                                  # cambio di componente
        if rng.random() < 0.06 * forza:
            n[leva] = fresco[leva]
    rec = n.setdefault("reclutamento", {})
    for k in ("campagne", "offerte"):                  # attiva o spegne il reclutamento
        if rng.random() < 0.08 * forza:
            rec[k] = None if rec.get(k) else fresco["reclutamento"].get(k) or rec.get(k)
    mod = n["listino"].setdefault("mod", {})
    for k in ("budget", "smorza"):
        if rng.random() < 0.08 * forza:
            mod[k] = None if mod.get(k) else (fresco["listino"].get("mod", {}).get(k) or 0.4)
    if "mod" in n["listino"]:
        n["listino"]["mod"] = _clamp(n["listino"]["mod"], None)
    return _clamp(n)


def incrocia(a: dict, b: dict, rng: random.Random) -> dict:
    if "manopole" in a or "manopole" in b:                     # famiglie diverse non si incrociano
        return copy.deepcopy(a if rng.random() < 0.5 else b)
    return {k: copy.deepcopy((a if rng.random() < 0.5 else b)[k]) for k in a}


def main(gen: int = 10, ind: int = 20, mondi: int = 200, mondi_fin: int = 2000, mondi_val: int = 1000):
    rng = random.Random(11)
    MIGLIORI.mkdir(parents=True, exist_ok=True)
    train = Valutatore(range(20000, 20000 + mondi))
    fin = Valutatore(range(40000, 40000 + mondi_fin))
    val = Valutatore(range(60000, 60000 + mondi_val))
    avv = ["popolazione mista"]
    popolazione = [(n, g) for n, g in S.ARCHETIPI.items() if n != "passiva"]
    popolazione += [(f"casuale{i}", S.genoma_casuale(rng)) for i in range(max(0, ind - len(popolazione)))]
    camp = MIGLIORI / "campione.json"
    if camp.exists():                                   # si riparte dal campione del round precedente
        popolazione.append(("campione-prec", json.loads(camp.read_text())["genoma"]))
    popolazione.append(("manopole", {"manopole": copy.deepcopy(MANOPOLE)}))          # la strategia a manopole parte come individuo
    popolazione = popolazione[-ind:]
    risultati = []
    try:
        for gi in range(gen):
            nuovi = []
            for pi, (nome, g) in enumerate(popolazione):
                r = train.valuta(g)
                versione = f"{MAJOR}.{gi}.{pi}"
                registra(f"{nome}", versione, g, {k: r[k] for k in ("media", "media_cap", "sd_cap", "robusto", "vittorie", "quota_posizione", "insolvenze", "peggiore_variante", "norm")} | {"per_variante": r["per_variante"], "per_n_cer": r["per_n_cer"]},
                         mondi=mondi, varianti=sorted(r["per_variante"]), avversari=avv, nota=f"generazione {gi}, ricerca (train)")
                nuovi.append((r["robusto"], nome, g, r))
            risultati = sorted(nuovi, key=lambda x: -x[0])
            print(f"gen {gi}: migliore robusto {risultati[0][0]:+.3f} ({risultati[0][1]}), mediana {risultati[len(risultati) // 2][0]:+.3f}, "
                  f"vittorie {risultati[0][3]['vittorie']:.2f}, insolvenze {risultati[0][3]['insolvenze']:.2f}", flush=True)
            (MIGLIORI / f"gen{gi}.json").write_text(json.dumps({"nome": risultati[0][1], "robusto": risultati[0][0], "genoma": risultati[0][2]}, indent=1))
            elite = risultati[: max(3, ind // 3)]
            popolazione = [(f"{n}" if n.startswith("evo") else n, g) for _, n, g, _ in elite]
            k = 0
            while len(popolazione) < ind - 2:
                if rng.random() < 0.3 and len(elite) > 1:
                    a, b = rng.sample(elite, 2)
                    figlio = incrocia(a[2], b[2], rng)
                else:
                    figlio = muta(rng.choice(elite)[2], rng, forza=1.0 if gi < gen // 2 else 0.5)
                popolazione.append((f"evo-{S.hash_genoma(figlio)}", figlio))
                k += 1
            popolazione += [(f"casuale-g{gi}-{i}", S.genoma_casuale(rng)) for i in range(2)]
        # finale: i migliori distinti su più mondi, poi validazione su mondi mai usati
        chiavi = ("media", "media_cap", "sd_cap", "robusto", "vittorie", "quota_posizione", "insolvenze", "fuori_intervallo", "peggiore_variante", "norm")
        visti, finalisti = set(), []
        for rob, nome, g, _ in risultati:
            h = S.hash_genoma(g)
            if h not in visti:
                visti.add(h); finalisti.append((nome, g))
            if len(finalisti) == 5:
                break
        classifica = []
        for pos, (nome, g) in enumerate(finalisti):
            r = fin.valuta(g)
            registra(nome, f"{MAJOR}.{gen}.{pos}", g, {k: r[k] for k in chiavi} | {"per_variante": r["per_variante"], "per_n_cer": r["per_n_cer"]},
                     mondi=mondi_fin, varianti=sorted(r["per_variante"]), avversari=avv, nota="finale su mondi più numerosi")
            classifica.append((r["robusto"], nome, g))
            print(f"finale {nome}: robusto {r['robusto']:+.3f} vittorie {r['vittorie']:.2f} fuori {r['fuori_intervallo']:.2f} insolv {r['insolvenze']:.2f}", flush=True)
        classifica.sort(key=lambda x: -x[0])
        rob, nome, g = classifica[0]
        r = val.valuta(g)
        registra(nome, f"{MAJOR}.{gen + 1}.0", g, {k: r[k] for k in chiavi} | {"per_variante": r["per_variante"], "per_n_cer": r["per_n_cer"]},
                 mondi=mondi_val, varianti=sorted(r["per_variante"]), avversari=avv, nota="validazione su mondi non usati")
        print(f"VALIDAZIONE {nome}: finale {rob:+.3f} -> nuovi mondi {r['robusto']:+.3f} (vittorie {r['vittorie']:.2f}, fuori {r['fuori_intervallo']:.2f}, per n CER {r['per_n_cer']})", flush=True)
        (MIGLIORI / "campione.json").write_text(json.dumps({"nome": nome, "finale": rob, "validazione": r["robusto"], "genoma": g}, indent=1))
    finally:
        train.chiudi()
        fin.chiudi()
        val.chiudi()


if __name__ == "__main__":
    a = [int(x) for x in sys.argv[1:]]
    main(*a)
