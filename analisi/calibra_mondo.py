"""Calibrazione del generatore di mondi sui tre match reali.

Uso: python3 -m analisi.calibra_mondo   (scrive cerarena/dati/calibrazione.json)

Fonti: forecast di ogni turno (prezzi, indice solare, eventi) e serie dei membri della
nostra CER. Il forecast è una stima che peggiora verso la fine del turno: si usa come
proxy del mondo vero. Ogni numero scritto nel file ha origine in questo script.
"""
from __future__ import annotations

import collections
import json
import statistics as st

from analisi.log import RADICE, carica, pulisci, serie_membro, valore

USCITA = RADICE / "cerarena" / "dati" / "calibrazione.json"


def mese(data: str) -> int:
    return int(data[5:7]) - 1


def media(x):
    x = [v for v in x if v is not None]
    return st.mean(x) if x else 0.0


def mondo(ms):
    """Prezzo e sole: medie mensili, forma oraria e variabilità giornaliera."""
    prezzo_m = collections.defaultdict(list)
    forma_p = [[] for _ in range(24)]
    sole_m = collections.defaultdict(list)
    forma_s = collections.defaultdict(lambda: [[] for _ in range(24)])
    sd_p, sd_s = [], []
    eventi = collections.defaultdict(list)
    for m in ms:
        for o in m.ticks:
            f = o["forecast"]
            g0 = int(f["primo_giorno"][8:10])
            for gi, (gp, gs) in enumerate(zip(f["prezzi_eur_mwh"], f["indice_solare"])):
                # i primi giorni del turno sono i più affidabili
                if gi > 5:
                    break
                mm = mese(o["tick_start"])
                pr = [valore(x) for x in gp]
                so = [valore(x) for x in gs]
                if all(v is not None for v in pr):
                    mp = st.mean(pr)
                    prezzo_m[mm].append(mp)
                    for h in range(24):
                        forma_p[h].append(pr[h] / mp if mp else 1.0)
                if all(v is not None for v in so):
                    ms_ = st.mean(so)
                    sole_m[mm].append(ms_)
                    for h in range(24):
                        forma_s[mm][h].append(so[h])
            for e in f["eventi"]:
                eventi[e["tipo"]].append((e["intensita"], (int(e["al"][5:7]) * 31 + int(e["al"][8:10])) - (int(e["dal"][5:7]) * 31 + int(e["dal"][8:10])) + 1))
    # variabilità tra giorni dello stesso mese
    for m_, v in prezzo_m.items():
        if len(v) > 2:
            sd_p.append(st.pstdev(v) / st.mean(v))
    for m_, v in sole_m.items():
        if len(v) > 2:
            sd_s.append(st.pstdev(v) / max(st.mean(v), 1e-6))
    return {
        "prezzo_mensile": [round(media(prezzo_m[k]), 1) for k in range(12)],
        "prezzo_forma_oraria": [round(media(forma_p[h]), 3) for h in range(24)],
        "prezzo_cv_giornaliero": round(media(sd_p), 3),
        "sole_mensile": [round(media(sole_m[k]), 3) for k in range(12)],
        "sole_forma_oraria_mensile": [[round(media(forma_s[k][h]), 3) for h in range(24)] for k in range(12)],
        "sole_cv_giornaliero": round(media(sd_s), 3),
        "eventi": {k: {"n_per_match": round(len(v) / len(ms), 2), "intensita_media": round(media([a for a, _ in v]), 2),
                        "durata_media_giorni": round(media([b for _, b in v]), 1)} for k, v in eventi.items()},
    }


def membri(ms):
    """Profili orari di prelievo/immissione per tipo e rendimento dell'impianto."""
    n_tipo = collections.Counter()
    kwp = collections.defaultdict(list)
    bat = collections.defaultdict(list)
    pre = collections.defaultdict(lambda: [[] for _ in range(24)])
    eta = collections.defaultdict(list)
    ini = collections.Counter()
    for m in ms:
        for mem in m.ticks[0]["cer"]["members"]:
            ini[mem["type"]] += 1
        for t, o in enumerate(m.ticks):
            sole = None
            if t > 0:
                sole = [valore(x) for g in m.ticks[t - 1]["forecast"]["indice_solare"] for x in g]
            for mem in o["cer"]["members"]:
                tp = mem["type"]
                if t == 0:
                    kwp[tp].append(mem["kwp"])
                    bat[tp].append(mem["battery_kwh"])
                s = serie_membro(mem)
                if not s:
                    continue
                n, i, p, _ = s
                i, p = pulisci(i), pulisci(p)
                for h in range(n):
                    if p[h] is not None:
                        pre[tp][h % 24].append(p[h])
                    if sole and mem["kwp"] > 0 and h < len(sole) and sole[h] and sole[h] > 0.15 and i[h] is not None:
                        eta[tp].append(i[h] / (mem["kwp"] * sole[h]))
    tot = sum(ini.values())
    out = {}
    for tp in ini:
        pm = [media(pre[tp][h]) for h in range(24)]
        out[tp] = {
            "quota_iniziale": round(ini[tp] / tot, 3),
            "kwp_medio": round(media(kwp[tp]), 2),
            "kwp_sd": round(st.pstdev(kwp[tp]) if len(kwp[tp]) > 1 else 0.0, 2),
            "batteria_kwh_media": round(media(bat[tp]), 2),
            "prelievo_orario_kwh": [round(x, 3) for x in pm],
            "eta_impianto": round(st.median(eta[tp]), 3) if eta[tp] else 0.0,
        }
    return out


def stagionalita(ms, membri_cal):
    """Fattore mensile dei consumi: prelievo reale / prelievo atteso dai profili annuali con i membri realmente presenti."""
    from cerarena.mondo import turni
    import datetime as dt
    rapporti = collections.defaultdict(list)
    for m in ms:
        reale = {}
        for o in m.ticks:
            for e in o["cer"].get("estratti_mensili", []):
                reale[e["month"]] = e["cer_totali"]["prelevata_kwh"]
        atteso = collections.defaultdict(float)
        for t, o in enumerate(m.ticks):
            d0, n = turni()[t]
            giorno = sum(sum(membri_cal[x["type"]]["prelievo_orario_kwh"]) for x in o["cer"]["members"])
            for g in range(d0, d0 + n):
                atteso[(dt.date(2027, 1, 1) + dt.timedelta(days=g)).month - 1] += giorno
        for k, v in reale.items():
            if atteso[k] > 0:
                rapporti[k].append(v / atteso[k])
    f = [round(st.median(rapporti[k]), 2) if rapporti[k] else None for k in range(12)]
    # dicembre non ha un estratto chiuso nei log: media tra novembre e gennaio
    f[11] = round((f[10] + f[0]) / 2, 2)
    return f


def volatilita(ms):
    """Tasso di uscita per tipo (uscite / membri-turno) relativo alle famiglie consumatrici."""
    ex, mt = collections.Counter(), collections.Counter()
    for m in ms:
        tipo = {}
        for o in m.ticks:
            for x in o["cer"]["members"]:
                tipo[x["id"]] = x["type"]
        for o in m.ticks:
            for x in o["cer"]["members"]:
                mt[x["type"]] += 1
            for u in (o["cer"].get("last_tick") or {}).get("usciti", []):
                ex[tipo.get(u["id"], "?")] += 1
    base = ex["famiglia_consumatrice"] / mt["famiglia_consumatrice"]
    return {t: round(ex[t] / mt[t] / base, 1) for t in mt}


def main():
    ms = [m for m in carica() if m.reale]
    mem = membri(ms)
    dati = {"fonte": "analisi/calibra_mondo.py su registrazioni/*.jsonl (3 match reali)", "mondo": mondo(ms), "membri": mem,
            "stagionalita_consumo": stagionalita(ms, mem),
            "volatilita_tipo": volatilita(ms),
            "economia": {"gestione_fissa_mese_eur": 200.0, "gestione_membro_anno_eur": 10.0, "quota_ingresso_eur": 20.0,
                          "acconto_quota": 0.8, "tariffa_tetto_eur_kwh": 0.195, "tariffa_prezzo_soglia_eur_mwh": 110.0,
                          "tariffa_pendenza_eur_kwh_per_eur_mwh": 0.00034}}
    USCITA.parent.mkdir(parents=True, exist_ok=True)
    USCITA.write_text(json.dumps(dati, indent=1, ensure_ascii=False))
    print("scritto", USCITA)
    print(json.dumps({k: v for k, v in dati["mondo"].items() if k != "sole_forma_oraria_mensile"}, ensure_ascii=False)[:1500])
    for tp, d in dati["membri"].items():
        print(tp, {k: v for k, v in d.items() if k != "prelievo_orario_kwh"})


if __name__ == "__main__":
    main()
