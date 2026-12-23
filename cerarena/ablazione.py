"""Ablazione per leva: si sostituisce una leva del genoma con la versione neutra e si misura quanto si perde.

Uso: python3 -m cerarena.ablazione [file_genoma] [mondi] [major]
"""
import copy
import json
import sys

from cerarena import strategie as S
from cerarena.batch import Valutatore
from cerarena.registro import registra

NEUTRE = {
    "listino": {"tipo": "piatto", "imm": S._piatto(0.0), "pre": S._piatto(0.0), "mod": {}},
    "permanenza": {"tipo": "costante", "ni": 0.4, "i": 0.4},
    "reclutamento": {},
    "sociale": {"tipo": "minimo"},
    "riserva": {"cassa_min": 500.0},
}


def main(file="registro/migliori/validato0.json", mondi=150, major=0):
    g = json.load(open(file))["genoma"]
    v = Valutatore(range(7000, 7000 + int(mondi)))
    righe = [("completo", g)]
    for leva in NEUTRE:
        h = copy.deepcopy(g); h[leva] = copy.deepcopy(NEUTRE[leva]); righe.append((f"senza {leva}", h))
    h = copy.deepcopy(g); h["sociale"] = {"tipo": "proporzionale", "k": 0.10}; righe.append(("sociale proporzionale 10%", h))
    try:
        for k, (nome, x) in enumerate(righe):
            r = v.valuta(x)
            registra("ablazione: " + nome, f"{major}.9.{k}", x, {k: r[k] for k in ("media", "media_cap", "vittorie", "insolvenze", "norm")}, mondi=int(mondi), varianti=sorted(r["per_variante"]), avversari=["popolazione mista"], nota="ablazione del vincitore")
            n = r["norm"]
            print(f"{nome:28s} cap {r['media_cap']:+.3f} README {r['media']:+.2f} vitt {r['vittorie']:.2f} | eco {n['economico']:+.2f} soc {n['sociale']:+.2f} inc {n['incentivo']:+.2f} sod {n['soddisfazione']:+.2f}", flush=True)
    finally:
        v.chiudi()


if __name__ == "__main__":
    main(*sys.argv[1:])
