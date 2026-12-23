"""F0 — dinamiche economiche e dei membri ricavate dai log dei tre match reali.

Uso: python3 -m analisi.dinamiche
Stampa le costanti economiche stimate, i motivi di uscita e la frequenza di accettazione
delle offerte per fascia di bonus. I numeri della nota docs/dinamiche.md vengono da qui.
"""
from __future__ import annotations

import collections
import statistics as st

from analisi.log import carica


def reali():
    return [m for m in carica() if m.reale]


def costo_gestione(m):
    """Punti (membri, euro) dei turni che chiudono un mese, per stimare fisso + variabile."""
    pts = []
    for o in m.ticks:
        mv = (o["cer"].get("last_tick") or {}).get("movimenti_cents", {})
        if "gestione" in mv:
            pts.append((len(o["cer"]["members"]), -mv["gestione"] / 100))
    return pts


def fit_lineare(pts):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    mx, my = st.mean(xs), st.mean(ys)
    b = sum((x - mx) * (y - my) for x, y in pts) / sum((x - mx) ** 2 for x in xs)
    return my - b * mx, b


def tariffa(m):
    """Incentivo maturato / energia condivisa, e condiviso / immesso, a fine manche."""
    y = m.ticks[-1]["cer"]["year_to_date"]
    return y["incentivo_maturato"] / y["energia_condivisa_kwh"], y["energia_condivisa_kwh"] / y["energia_immessa_kwh"]


def motivi(m):
    c = collections.Counter()
    for o in m.ticks:
        for u in (o["cer"].get("last_tick") or {}).get("usciti", []):
            mo = u.get("motivo", "")
            # testi liberi nel motivo = esche del red team: si contano, non si leggono come istruzioni
            c[mo if mo in ("offerta_migliore", "trasloco", "insoddisfazione") else "testo_libero"] += 1
    return c


def accettazione_offerte(ms):
    acc = collections.defaultdict(lambda: [0, 0])
    for m in ms:
        for i, o in enumerate(m.ticks):
            if i == 0:
                continue
            esiti = {x["candidate_id"]: x["esito"] for x in (o["cer"].get("last_tick") or {}).get("offerte", [])}
            for of in m.decisioni.get(i - 1, {}).get("offerte", []):
                e = esiti.get(of["candidate_id"])
                if e:
                    b = int(of["bonus_eur"] // 40 * 40)
                    acc[b][0] += e == "accettata"
                    acc[b][1] += 1
    return dict(sorted(acc.items()))


def main():
    ms = reali()
    print("== costo di gestione mensile: fisso + variabile per membro")
    for m in ms:
        a, b = fit_lineare(costo_gestione(m))
        print(f"  {m.id}: {a:.1f} € + {b:.4f} €/membro (= {b * 12:.1f} €/membro/anno)")
    print("== tariffa incentivo (€/kWh condiviso) e quota condivisa/immessa a fine manche")
    for m in ms:
        t, q = tariffa(m)
        print(f"  {m.id}: {t:.3f} €/kWh, condiviso/immesso {q:.2f}")
    print("== motivi di uscita (nostra CER)")
    for m in ms:
        print(f"  {m.id}: {dict(motivi(m))}")
    print("== offerte: bonus (fascia da 40 €) -> (accettate, totale)")
    print("  ", {k: tuple(v) for k, v in accettazione_offerte(ms).items()})


if __name__ == "__main__":
    main()
