"""Confronto di strategie nominate sugli stessi mondi: `python3 -m cerarena.confronta [mondi] [seed_iniziale] nome=file_o_archetipo ...`

Esempio: python3 -m cerarena.confronta 400 60000 manopole=manopole campione1=registro/migliori/campione_round1.json
Ogni riga finisce nel registro con versione 3.99.<k> (confronti con strategie esterne o storiche).
"""
import json
import sys

from cerarena import strategie as S
from cerarena.batch import Valutatore
from cerarena.registro import registra


def carica(x: str) -> dict:
    return S.ARCHETIPI[x] if x in S.ARCHETIPI else json.load(open(x))["genoma"]


def main():
    mondi, inizio = int(sys.argv[1]), int(sys.argv[2])
    voci = [a.split("=", 1) for a in sys.argv[3:]]
    v = Valutatore(range(inizio, inizio + mondi))
    try:
        for k, (nome, src) in enumerate(voci):
            g = carica(src)
            r = v.valuta(g)
            registra(nome, f"3.99.{k}", g, {x: r[x] for x in ("media", "media_cap", "sd_cap", "robusto", "vittorie", "quota_posizione", "insolvenze", "fuori_intervallo", "peggiore_variante", "norm")}
                     | {"per_variante": r["per_variante"], "per_n_cer": r["per_n_cer"]}, mondi=mondi, varianti=sorted(r["per_variante"]), avversari=["popolazione mista"],
                     nota=f"confronto sugli stessi mondi (seed da {inizio}): {src}")
            n = r["norm"]
            print(f"{nome:12s} obiettivo {r['robusto']:+.3f} README {r['media']:+.3f} vitt {r['vittorie']:.2f} pos {r['quota_posizione']:.2f} fuori {r['fuori_intervallo']:.2f} insolv {r['insolvenze']:.2f} | eco {n['economico']:+.2f} soc {n['sociale']:+.2f} inc {n['incentivo']:+.2f} sod {n['soddisfazione']:+.2f} | per n CER {r['per_n_cer']}", flush=True)
    finally:
        v.chiudi()


if __name__ == "__main__":
    main()
