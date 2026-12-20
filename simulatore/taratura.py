"""Tara i coefficienti di ingresso e uscita perché i soci a fine manche somiglino a quelli veri.

Le registrazioni non bastano a stimarli (calibra.py non osserva mai, per esempio, le uscite di una CER
senza premi), quindi si cercano su griglia nel mondo simulato. Scrive ``taratura.json``.
"""
from __future__ import annotations

import itertools
import json
import logging
import math
import subprocess
import sys
import types
from concurrent.futures import ProcessPoolExecutor
from statistics import mean

from . import bot
from . import mondo
from . import parametri

# media dei soci a fine manche nelle due sandbox da 15 turni e 6 CER (market.cers delle registrazioni
# 20261219-171511 e 20261219-205448); "noi" solo dalla seconda, giocata con la strategia attuale
BERSAGLI = {"passivi": 39.0, "ragionevoli": 115.0, "noi": 105.0}
GRIGLIA = {
    ("uscite", "senza_premi"): (0.0, 0.01, 0.025),
    ("uscite", "insoddisfazione"): (0.0, 0.03, 0.1),
    ("uscite", "offerta_migliore"): (0.02, 0.04),
    ("ingressi", "spontanei"): (0.0183, 0.035, 0.06),
}
SEMI = range(4)
AGENTE_SANDBOX = "4ac0561"  # commit dell'agente che ha giocato la sandbox dei bersagli


def _da_commit(nome: str) -> types.ModuleType:
    """Un modulo della radice del repository com'era nel commit ``AGENTE_SANDBOX``."""
    codice = subprocess.run(["git", "show", f"{AGENTE_SANDBOX}:{nome}.py"], capture_output=True, text=True,
                            check=True, cwd=parametri.FILE.parent).stdout
    modulo = types.ModuleType(f"{nome}_sandbox")
    modulo.__file__ = f"{nome}_sandbox.py"
    exec(compile(codice, modulo.__file__, "exec"), modulo.__dict__)
    return modulo


def agente_della_sandbox() -> types.ModuleType:
    """I soci veri dipendono da come giocava allora: tarare con l'agente di oggi falserebbe il mondo.

    L'agente di allora importava ``profili`` (oggi dentro ``agente.py``): gli si dà quello dello stesso commit.
    """
    prima = sys.modules.get("profili")
    sys.modules["profili"] = _da_commit("profili")
    try:
        return _da_commit("agente")
    finally:
        if prima is None:
            del sys.modules["profili"]
        else:
            sys.modules["profili"] = prima


def modifiche(valori) -> dict:
    esito: dict = {}
    for (sezione, chiave), v in zip(GRIGLIA, valori):
        esito.setdefault(sezione, {})[chiave] = v
    return esito


def soci(valori) -> dict[str, float]:
    logging.disable(logging.WARNING)
    agente = agente_della_sandbox()
    p = parametri.carica(taratura=None, **modifiche(valori))
    altri = [bot.Ragionevole, bot.Passivo, bot.Ragionevole, bot.Passivo, bot.Ragionevole]
    esiti = [mondo.gioca([agente.Agente()] + [f() for f in altri], 15, s, p) for s in SEMI]
    return {"passivi": mean(e[c].soci for e in esiti for c in ("cer_02", "cer_04")),
            "ragionevoli": mean(e[c].soci for e in esiti for c in ("cer_01", "cer_03", "cer_05")),
            "noi": mean(e["cer_00"].soci for e in esiti)}


def scarto(trovati: dict) -> float:
    return sum(math.log(max(trovati[k], 1) / v) ** 2 for k, v in BERSAGLI.items())


def main() -> None:
    combinazioni = list(itertools.product(*GRIGLIA.values()))
    with ProcessPoolExecutor() as pool:
        risultati = list(pool.map(soci, combinazioni))
    scarto_min, scelta, trovati = min((scarto(r), c, r) for c, r in zip(combinazioni, risultati))
    esito = {**modifiche(scelta), "fonti_taratura": {
        "bersagli": BERSAGLI, "ottenuti": {k: round(v) for k, v in trovati.items()},
        "scarto_log2": round(scarto_min, 3), "combinazioni": len(combinazioni), "semi": len(SEMI)}}
    parametri.TARATURA.write_text(json.dumps(esito, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(esito, indent=1))


if __name__ == "__main__":
    main()
