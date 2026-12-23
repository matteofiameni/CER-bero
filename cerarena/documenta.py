"""Genera docs/registro-prove.md, la scala di tutte le prove, dal registro (registro/prove.jsonl).

Uso: python3 -m cerarena.documenta
Per ogni versione MAJOR: il migliore di ogni generazione, i finalisti, la validazione e le ablazioni, con la variazione
rispetto alla riga precedente. Il file è sempre rigenerabile: non si modifica a mano.
"""
from __future__ import annotations

from pathlib import Path

from cerarena.registro import leggi

USCITA = Path(__file__).resolve().parent.parent / "docs" / "registro-prove.md"
MAJOR_DESCR = {"0": "avvio: archetipi e prime ricerche, punteggio con tetto 2 per indicatore", "1": "round 1: riferimento sociale fisso al 25%, nessun tetto, limite sociale al 30% e 250 membri",
               "3": "round 3 (interrotto alla generazione 5): tetto premi alle imprese estratto per mondo (30–50%), limite sociale 20%, confronti con la strategia a manopole (3.99.k)",
               "5": "round 5: limiti di plausibilità dai log del team esterno (400 membri, 40% sociale), modello dei membri ritarato su 5 traiettorie reali, partenza dal campione del round 4",
               "4": "round 4: limite sociale al 30% (in una CER conta la comunità; la strategia a manopole versa ~32%), partenza dalla strategia a manopole, campione round 2 e migliore parziale del round 3",
               "2": "round 2: limite sociale al 20%, insolvenza penalizzata a −0,5, partenza dal campione del round 1"}


def _riga(r, prec):
    x = r["risultati"]
    obj = x.get("robusto", x.get("media_cap", x.get("media", 0.0)))
    d = "" if prec is None else f"{obj - prec:+.3f}"
    return obj, (f"| {r['id']} | {r['versione']} | {r['strategia']} | {r['hash_parametri'][:7]} | {r['mondi']} | {obj:+.3f} | {d} | "
                 f"{x.get('vittorie', 0) * 100:.0f}% | {x.get('insolvenze', 0) * 100:.0f}% | {x.get('fuori_intervallo', 0) * 100:.0f}% | {r['nota']} |")


def genera() -> str:
    recs = leggi()
    per_major: dict[str, list] = {}
    for r in recs:
        per_major.setdefault(r["versione"].split(".")[0], []).append(r)
    out = ["# Scala delle prove", "",
           "Generato da `python3 -m cerarena.documenta` dal registro `registro/prove.jsonl`: non si modifica a mano. "
           "Punteggio = media sui mondi (obiettivo `robusto` se presente: 70% media, 30% peggior variante dei membri); "
           "Δ = variazione rispetto alla riga precedente della stessa tabella; «fuori» = quota di mondi fuori dall'intervallo plausibile.", "",
           f"Prove registrate: {len(recs)}. Versione `MAJOR.MINOR.PATCH`: MAJOR = regole del punteggio e catalogo di componenti, MINOR = generazione, PATCH = individuo.", ""]
    for major in sorted(per_major):
        rs = per_major[major]
        out += [f"## Versione {major}.x.y — {MAJOR_DESCR.get(major, '')}", "", f"Prove: {len(rs)}.", "",
                "| # | Versione | Strategia | Hash | Mondi | Punteggio | Δ | Vittorie | Insolv. | Fuori | Nota |", "|---|---|---|---|---|---|---|---|---|---|---|"]
        gen: dict[int, tuple] = {}
        altre = []
        for r in rs:
            if r["nota"].startswith("generazione"):
                g = int(r["versione"].split(".")[1])
                v = r["risultati"].get("robusto", 0.0)
                if g not in gen or v > gen[g][0]:
                    gen[g] = (v, r)
            else:
                altre.append(r)
        prec = None
        for g in sorted(gen):
            prec_n, riga = _riga(gen[g][1], prec)
            out.append(riga.replace("| generazione", "| migliore della generazione")); prec = prec_n
        completo = None
        for r in altre:
            if r["nota"].startswith("ablazione"):                  # le ablazioni si confrontano con la riga «completo» della stessa serie
                if r["strategia"].endswith("completo"):
                    completo = None
                prec_n, riga = _riga(r, completo)
                completo = prec_n if completo is None else completo
            else:
                prec_n, riga = _riga(r, prec); prec = prec_n
            out.append(riga)
        out.append("")
    return "\n".join(out)


if __name__ == "__main__":
    USCITA.write_text(genera() + "\n")
    print("scritto", USCITA)
