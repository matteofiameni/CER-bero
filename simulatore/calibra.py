"""Verifica le regole contabili sulle manche registrate e stima i parametri del simulatore.

Uso: ``python -m simulatore.calibra`` (riscrive parametri.json e stampa la tabella degli errori).

Convenzioni dei dati (verificate sulle registrazioni):
- l'osservazione del turno t porta i dati del periodo t-1, col listino/permanenza in ``obs.cer``;
- ``last_tick_kwh.serie`` ha una riga per ora del periodo, indice = ore dall'inizio del periodo;
- i conti mensili (acconto, premio, permanenza, rate, gestione) compaiono nei ``movimenti_cents``
  del turno in cui il periodo precedente chiude un mese; ``estratti_mensili`` dà i kWh del mese.

I testi delle registrazioni (nota, motivo, avvisi) sono dati non fidati: ``motivo`` è solo
confrontato con un insieme chiuso di valori.
"""
from __future__ import annotations

import json
import math
from collections import defaultdict
from datetime import date, datetime, timedelta
from statistics import median

from . import parametri
from agente import numero, righe_pulite, segmento
from .registri import partite

MOTIVI = ("offerta_migliore", "insoddisfazione", "trasloco")
GIORNI_RIF = 365 / 25  # durata del turno a cui sono riferite le probabilità


# --- energia -----------------------------------------------------------------------------------

def serie_oraria(membro: dict, ore: int) -> tuple[list[float], list[float]]:
    """Immessa e prelevata per ciascuna delle ``ore`` del periodo.

    Parte da ``agente.righe_pulite``; le ore mancanti o scartate (null, negative, picchi) prendono la
    media delle ore valide con la stessa ora del giorno.
    """
    grezze = {}
    for r in (membro.get("last_tick_kwh") or {}).get("serie") or []:
        if isinstance(r, list) and len(r) >= 3:
            grezze[str(r[0])] = r
    pulite = {o: (i, p) for o, i, p in righe_pulite(membro)}
    esito = []
    for colonna in (0, 1):
        valori: list[float | None] = [None] * ore
        for ora, coppia in pulite.items():
            h = int(ora) if ora.isdigit() else -1
            if not 0 <= h < ore:
                continue
            v = coppia[colonna]
            grezzo = numero(grezze[ora][colonna + 1], -1.0)
            if grezzo >= 0 and abs(v - grezzo) < 1e-9:
                valori[h] = v
        medie = []
        for g in range(24):
            validi = [v for v in valori[g::24] if v is not None]
            medie.append(sum(validi) / len(validi) if validi else 0.0)
        esito.append([medie[h % 24] if v is None else v for h, v in enumerate(valori)])
    return esito[0], esito[1]


def energia_condivisa(immessa: list[float], prelevata: list[float]) -> float:
    """Somma ora per ora di min(immessa, prelevata)."""
    return sum(min(i, p) for i, p in zip(immessa, prelevata))


def _data(testo: str) -> datetime:
    return datetime.fromisoformat(testo)


def periodo(obs: dict) -> dict:
    """Serie pulite del periodo coperto da ``obs`` (quello precedente al turno di ``obs``)."""
    membri = obs["cer"]["members"]
    ore = max((int(numero((m.get("last_tick_kwh") or {}).get("ore"))) for m in membri), default=0)
    if not ore:
        return {"inizio": None, "ore": 0, "membri": {}, "immessa": [], "prelevata": []}
    inizio = _data(next(m["last_tick_kwh"]["inizio"] for m in membri if m.get("last_tick_kwh")))
    serie = {m["id"]: serie_oraria(m, ore) for m in membri}
    return {"inizio": inizio, "ore": ore, "membri": serie,
            "immessa": [sum(s[0][h] for s in serie.values()) for h in range(ore)],
            "prelevata": [sum(s[1][h] for s in serie.values()) for h in range(ore)]}


# --- conti -------------------------------------------------------------------------------------

def mese_chiuso(inizio: str, fine: str) -> int | None:
    """Mese la cui fine cade nel periodo ``inizio``..``fine`` (date dei turni), o None."""
    giorno, ultimo = _data(inizio).date(), _data(fine).date()
    while giorno <= ultimo:
        if (giorno + timedelta(days=1)).month != giorno.month:
            return giorno.month
        giorno += timedelta(days=1)
    return None


def gestione(membri: int, fissa: float = 200.0, per_membro: float = 10 / 12) -> float:
    return fissa + per_membro * membri


def rate_attese(accettati: list[tuple[int, str, float]], chiusure: list[int], usciti: dict[str, list[int]],
                n_rate: int) -> dict[int, float]:
    """Euro di rate per turno di chiusura mese.

    ``accettati``: (turno in cui si legge l'esito, id, bonus). Ogni bonus è pagato in ``n_rate``
    parti uguali alle prime ``n_rate`` chiusure da quel turno, finché il membro non è uscito.
    """
    attese = {t: 0.0 for t in chiusure}
    for turno, ident, bonus in accettati:
        fine = min((u for u in usciti.get(ident, ()) if u > turno), default=math.inf)
        for t in [c for c in chiusure if c >= turno][:n_rate]:
            if t < fine:
                attese[t] += bonus / n_rate
    return attese


def leve_uguali(a, b, tolleranza: float = 1e-3) -> bool:
    """Confronto di listino o permanenza: l'osservazione arrotonda al millesimo."""
    if isinstance(a, dict):
        return isinstance(b, dict) and all(leve_uguali(v, b.get(k), tolleranza) for k, v in a.items())
    if isinstance(a, list):
        return isinstance(b, list) and len(a) == len(b) and all(map(leve_uguali, a, b))
    return abs(numero(a) - numero(b, math.inf)) <= tolleranza


def premio_membro(serie: list[tuple], mese: int, listino: dict, solo_condivisa: bool = False) -> float:
    """Premio di listino di un membro nel mese (1..12), ora per ora finché è socio.

    ``serie``: (istante, immessa, prelevata, quota condivisa immessa, quota condivisa prelevata);
    ``listino``: {data: {"immissione": [6], "prelievo": [6]}}. Con ``solo_condivisa`` si paga solo la
    parte condivisa (ipotesi alternativa, smentita dai dati).
    """
    totale = 0.0
    for istante, i, p, qi, qp in serie:
        voci = listino.get(istante.date())
        if istante.month != mese or voci is None:
            continue
        fascia = istante.hour // 4
        totale += i * voci["immissione"][fascia] * (qi if solo_condivisa else 1.0)
        totale += p * voci["prelievo"][fascia] * (qp if solo_condivisa else 1.0)
    return totale


# --- tariffa -----------------------------------------------------------------------------------

def tariffa(prezzo: float, p: dict) -> float:
    """€/MWh di incentivo: min(tetto, base + max(0, soglia - prezzo))."""
    return min(p["tetto"], p["base"] + max(0.0, p["soglia"] - prezzo))


def previste(campioni: list, p: dict) -> list[tuple[float, float]]:
    """(tariffa media prevista da ``p``, osservata) per ogni campione mensile."""
    return [(sum(tariffa(x, p) * w for x, w in c) / sum(w for _, w in c), y) for c, y in campioni]


def adatta(campioni: list[tuple[list[tuple[float, float]], float]], partenza: dict) -> dict:
    """Minimi quadrati di base e tetto, con la soglia di ``partenza`` fissa.

    La soglia non si identifica: finché il prezzo le sta sotto conta solo base+soglia (lasciandola
    libera l'errore quasi non cambia e la base può diventare negativa).
    ``campioni``: ([(prezzo, peso)], tariffa media osservata).
    """
    compatti = []
    for coppie, y in campioni:
        istogramma: dict[int, float] = defaultdict(float)
        for prezzo, peso in coppie:
            istogramma[round(prezzo / 2) * 2] += peso
        if sum(istogramma.values()) > 0:
            compatti.append((list(istogramma.items()), y))

    def costo(p: dict) -> float:
        return sum((a - y) ** 2 for a, y in previste(compatti, p))

    p = dict(partenza)
    passo, c = 16.0, costo(p)
    while passo >= 0.25:
        mosso = False
        for chiave in ("base", "tetto"):
            for delta in (passo, -passo):
                q = {**p, chiave: p[chiave] + delta}
                nuovo = costo(q)
                if nuovo < c - 1e-9:
                    p, c, mosso = q, nuovo, True
        if not mosso:
            passo /= 2
    return p


def errore(coppie: list[tuple[float, float]]) -> tuple[int, float, float]:
    """(n, errore relativo Σ|stima-vero|/Σ|vero|, scostamento Σstima/Σvero-1)."""
    vero = sum(abs(v) for _, v in coppie)
    assoluto = sum(abs(s - v) for s, v in coppie)
    if not vero:
        return len(coppie), 0.0 if not assoluto else math.inf, 0.0
    return len(coppie), assoluto / vero, (sum(s for s, _ in coppie) - sum(v for _, v in coppie)) / vero


# --- logistica ---------------------------------------------------------------------------------

def _risolvi(a: list[list[float]], b: list[float]) -> list[float]:
    n = len(b)
    m = [riga[:] + [v] for riga, v in zip(a, b)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(m[r][c]))
        m[c], m[p] = m[p], m[c]
        for r in range(n):
            if r != c:
                f = m[r][c] / m[c][c]
                m[r] = [x - f * y for x, y in zip(m[r], m[c])]
    return [m[i][n] / m[i][i] for i in range(n)]


def logistica(x: list[list[float]], y: list[int], priori: list[float], ridge: list[float]) -> list[float]:
    """Regressione logistica (Newton) con penalità quadratica verso ``priori``."""
    w = list(priori)
    n = len(w)

    def costo(v: list[float]) -> float:
        c = sum(r * (a - b) ** 2 / 2 for r, a, b in zip(ridge, v, priori))
        for riga, esito in zip(x, y):
            z = sum(a * b for a, b in zip(v, riga))
            c += math.log1p(math.exp(-abs(z))) + max(z, 0.0) - esito * z
        return c

    for _ in range(50):
        g = [ridge[i] * (w[i] - priori[i]) for i in range(n)]
        h = [[ridge[i] if i == j else 0.0 for j in range(n)] for i in range(n)]
        for riga, esito in zip(x, y):
            z = max(-30.0, min(30.0, sum(a * b for a, b in zip(w, riga))))
            p = 1 / (1 + math.exp(-z))
            for i in range(n):
                g[i] += (p - esito) * riga[i]
                for j in range(n):
                    h[i][j] += p * (1 - p) * riga[i] * riga[j]
        passo = _risolvi(h, g)
        scala, c = 1.0, costo(w)
        while scala > 1e-4 and costo([a - scala * d for a, d in zip(w, passo)]) > c:
            scala /= 2
        w = [a - scala * d for a, d in zip(w, passo)]
        if max(abs(d) for d in passo) < 1e-6:
            break
    return w


def per_turno_rif(eventi: float, esposizione_giorni: float) -> float:
    """Probabilità su un turno di un anno/25 dato il numero di eventi e i giorni-persona esposti."""
    if esposizione_giorni <= 0:
        return 0.0
    giornaliera = min(eventi / esposizione_giorni, 1.0)
    return 1 - (1 - giornaliera) ** GIORNI_RIF


# --- verifica dei conti ------------------------------------------------------------------------

def _giorni(obs: dict) -> int:
    return (_data(obs["tick_end"]).date() - _data(obs["tick_start"]).date()).days + 1


def _turni(partita: dict) -> list[dict]:
    return sorted(partita["turni"], key=lambda o: o["tick"])


def meteo(partita: dict) -> dict[date, tuple[list[float], list[float]]]:
    """Per ogni giorno prezzi e indice solare dalla previsione emessa più a ridosso."""
    giorni = {}
    for obs in _turni(partita):
        f = obs.get("forecast") or {}
        if not f.get("primo_giorno"):
            continue
        primo = date.fromisoformat(f["primo_giorno"][:10])
        for i, coppia in enumerate(zip(f["prezzi_eur_mwh"], f["indice_solare"])):
            giorni[primo + timedelta(days=i)] = coppia
    return giorni


def analizza(partita: dict) -> dict:
    """Confronti (stima, vero) delle regole contabili di una manche, più i campioni per la tariffa."""
    turni = _turni(partita)
    c: dict[str, list] = defaultdict(list)
    prezzi = meteo(partita)
    periodi = {o["tick"]: periodo(o) for o in turni}
    listino_giorno, categorie, serie = {}, {}, defaultdict(list)
    ore_cer: dict[datetime, tuple[float, float]] = {}
    for prima, obs in zip(turni, turni[1:]):
        p = periodi[obs["tick"]]
        cer = obs["cer"]
        g = _data(prima["tick_start"]).date()
        while g <= _data(prima["tick_end"]).date():
            listino_giorno[g] = cer["listino"]
            g += timedelta(days=1)
        for m in cer["members"]:
            categorie[m["id"]] = m["category"]
        for h in range(p["ore"]):
            istante = p["inizio"] + timedelta(hours=h)
            i_tot, p_tot = p["immessa"][h], p["prelevata"][h]
            ore_cer[istante] = (i_tot, p_tot)
            quota = min(i_tot, p_tot)
            for ident, (imm, pre) in p["membri"].items():
                serie[ident].append((istante, imm[h], pre[h],
                                     quota / i_tot if i_tot else 0.0, quota / p_tot if p_tot else 0.0))

    accettati, usciti, chiusure, rate_vere = [], defaultdict(list), [], {}
    imprese = set()
    candidati: dict[str, dict] = {}
    campioni_tariffa = []
    for prima, obs in zip(turni, turni[1:]):
        t, cer, ultimo = obs["tick"], obs["cer"], obs["cer"]["last_tick"]
        mov = {k: v / 100 for k, v in ultimo["movimenti_cents"].items() if k != "capitale"}
        anno, anno_prima = cer["year_to_date"], prima["cer"]["year_to_date"]
        for cand in prima["market"]["candidates"]:
            candidati[cand["id"]] = cand
        decisione = partita["decisioni"].get(prima["tick"]) or {}
        for e in ultimo["entrati"]:
            euro = numero(e.get("bonus_eur"))
            if euro > 0:
                accettati.append((t, e["id"], euro))
                if categorie.get(e["id"], (candidati.get(e["id"]) or {}).get("category")) == "impresa":
                    imprese.add(e["id"])
        for u in ultimo["usciti"]:
            usciti[u["id"]].append(t)

        if decisione:
            diverso = any(k in decisione and not leve_uguali(decisione[k], cer[k]) for k in ("listino", "permanenza"))
            c["listino/permanenza in obs t = decisione t-1"].append((1.0 + diverso, 1.0))
        c["cassa: somma movimenti = variazione"].append(
            (sum(mov.values()), (cer["cash_cents"] - prima["cer"]["cash_cents"]) / 100))
        c["sociale = decisione precedente"].append((decisione.get("sociale_eur") or 0.0, -mov.get("sociale", 0.0)))
        c["quota d'ingresso +20 x entrati (incasso)"].append(
            (20.0 * len(ultimo["entrati"]), mov.get("quota_ingresso", 0.0)))
        p = periodi[t]
        c["immessa: serie vs delta anno"].append(
            (sum(p["immessa"]), anno["energia_immessa_kwh"] - anno_prima["energia_immessa_kwh"]))
        cond = energia_condivisa(p["immessa"], p["prelevata"])
        d_cond = anno["energia_condivisa_kwh"] - anno_prima["energia_condivisa_kwh"]
        c["condivisa: min orario vs delta anno"].append((cond, d_cond))
        if not ultimo["usciti"]:
            c["condivisa: solo turni senza uscite"].append((cond, d_cond))

        mese = mese_chiuso(prima["tick_start"], prima["tick_end"])
        if mese is None:
            c["pagato_imprese fuori chiusura mese (= 0)"].append(
                (0.0, anno["pagato_imprese"] - anno_prima["pagato_imprese"]))
            continue
        chiusure.append(t)
        rate_vere[t] = -mov.get("rata_bonus", 0.0)
        estratto = next((e for e in cer["estratti_mensili"] if e["month"] == mese - 1), None)  # mesi da 0
        n_membri = len(cer["members"])
        vera = -mov.get("gestione", 0.0)
        c["gestione = 200 + membri x 10/12"].append((gestione(n_membri), vera))
        c["gestione = 200 + membri x 0,8"].append((gestione(n_membri, per_membro=0.8), vera))
        perm = cer["permanenza"]
        quote = {cat: sum(perm[f"{cat}_eur_mese"] for m in cer["members"] if m["category"] == cat)
                 for cat in ("non_impresa", "impresa")}
        c["permanenza = contributo x membri"].append((sum(quote.values()), -mov.get("permanenza", 0.0)))
        if estratto is None:
            continue
        totali = estratto["cer_totali"]
        c["acconto = 80% del maturato del mese"].append(
            (0.8 * totali["incentivo_maturato_eur"], mov.get("acconto", 0.0)))

        coppie = ([], [])
        for h in sorted(h for h in ore_cer if h.month == mese):
            giorno = prezzi.get(h.date())
            if giorno:
                i_tot, p_tot = ore_cer[h]
                coppie[0].append((giorno[0][h.hour], min(i_tot, p_tot)))
                coppie[1].append((giorno[0][h.hour], i_tot))
        for coppia, euro, kwh in ((coppie[0], "incentivo_maturato_eur", "condivisa_kwh"),
                                  (coppie[1], "incentivo_potenziale_eur", "immessa_kwh")):
            if totali[kwh] > 0 and sum(w for _, w in coppia) > 0:
                campioni_tariffa.append((coppia, 1000 * totali[euro] / totali[kwh]))

        premio = {"tutta": 0.0, "presenti": 0.0, "condivisa": 0.0, "impresa": 0.0}
        presenti = {m["id"] for m in cer["members"]}
        # fino al turno corrente: anche chi è uscito è pagato per le ore in cui era socio
        for ident, righe in serie.items():
            cat = categorie[ident]
            righe = [r for r in righe if r[0] < _data(obs["tick_start"])]
            listini = {g: v[cat] for g, v in listino_giorno.items()}
            tutta = premio_membro(righe, mese, listini)
            premio["tutta"] += tutta
            premio["presenti"] += tutta if ident in presenti else 0.0
            premio["condivisa"] += premio_membro(righe, mese, listini, solo_condivisa=True)
            if cat == "impresa":
                premio["impresa"] += tutta
        vero = -mov.get("premio", 0.0)
        if premio["tutta"] or vero:
            c["premio: tutta l'energia, anche degli usciti"].append((premio["tutta"], vero))
            c["premio: tutta l'energia, solo soci a fine mese"].append((premio["presenti"], vero))
            c["premio: solo energia condivisa"].append((premio["condivisa"], vero))

        pagato = anno["pagato_imprese"] - anno_prima["pagato_imprese"]
        rate_imprese = rate_attese([a for a in accettati if a[1] in imprese], chiusure, usciti, 3)[t]
        senza_rate = premio["impresa"] + quote["impresa"]
        if pagato or senza_rate or rate_imprese:
            c["pagato_imprese = premio + permanenza"].append((senza_rate, pagato))
            c["pagato_imprese = premio + permanenza + rate"].append((senza_rate + rate_imprese, pagato))

    for n in (3, 6):
        attese = rate_attese(accettati, chiusure, usciti, n)
        c[f"rate bonus: {n} mensili, stop all'uscita"] = [
            (attese[t], rate_vere[t]) for t in chiusure if attese[t] or rate_vere[t]]
    return {"confronti": c, "tariffa": campioni_tariffa}


def verifica(partite_: list[dict]) -> tuple[dict, list]:
    """Confronti di tutte le manche e campioni della tariffa, una lista per manche."""
    confronti, campioni = defaultdict(list), []
    for p in partite_:
        esito = analizza(p)
        for voce, coppie in esito["confronti"].items():
            confronti[voce] += coppie
        campioni.append(esito["tariffa"])
    return confronti, campioni


# --- stima dei parametri -----------------------------------------------------------------------

def stima_profili(partite_: list[dict]) -> tuple[dict, dict]:
    consumi = {t: [0.0] * 24 for t in parametri.TIPI}
    membri_turno: dict[str, int] = defaultdict(int)
    immessa = kwp_indice = 0.0
    for partita in partite_:
        giorni = meteo(partita)
        for obs in _turni(partita)[1:]:
            p = periodo(obs)
            if not p["ore"]:
                continue
            sole = sum(sum(giorni[d][1]) for h in range(0, p["ore"], 24)
                       if (d := (p["inizio"] + timedelta(hours=h)).date()) in giorni)
            for m in obs["cer"]["members"]:
                tipo, kwp = m["type"], numero(m.get("kwp"))
                imm, pre = p["membri"][m["id"]]
                if kwp == 0 and tipo in consumi and not sum(imm):  # kwp 0 ma immette: fuori
                    membri_turno[tipo] += 1
                    for h, v in enumerate(pre):
                        consumi[tipo][h % 24] += v
                elif tipo == "produttore_immissione_totale" and 0 < kwp < 2000 and sole > 0:
                    immessa += sum(imm)
                    kwp_indice += kwp * sole
    resa = immessa / kwp_indice if kwp_indice else None
    ripiego = {"famiglia_prosumer": "famiglia_consumatrice", "pmi_prosumer": "pmi_consumatrice",
               "piccola_industria": "pmi_consumatrice", "produttore_immissione_totale": "pmi_consumatrice"}
    profili, fonti = {}, {}
    for tipo in parametri.TIPI:
        sorgente = tipo if sum(consumi[tipo]) > 0 else ripiego.get(tipo, tipo)
        tot = sum(consumi[sorgente])
        profili[tipo] = {}
        if tot:
            profili[tipo]["consumo"] = [round(v / tot, 5) for v in consumi[sorgente]]
        if resa:
            profili[tipo]["resa_kwh_kwp"] = round(resa, 3)
        fonti[tipo] = (f"consumo: prelievo di {sorgente} senza impianto, {membri_turno[sorgente]} membri-turno"
                       + ("" if sorgente == tipo else " (stima: ripiego su un altro tipo)"))
    fonti["resa_kwh_kwp"] = ("immessa / (kWp x indice solare previsto) dei produttori a immissione totale, "
                             f"usata per tutti i tipi; somma kWp x indice = {kwp_indice:.0f}")
    return profili, fonti


def consumo_misurato_su_dichiarato(partite_: list[dict]) -> tuple[float, int]:
    """Mediana di (prelievo annuo dagli estratti) / consumo dichiarato, membri senza impianto.

    Servono almeno 11 estratti mensili (dicembre non si chiude in tutte le manche); si riporta a 12.
    """
    rapporti = []
    for partita in partite_:
        dichiarato, senza_impianto, mesi = {}, set(), defaultdict(dict)
        for obs in partita["turni"]:
            for x in obs["market"]["candidates"]:
                v = numero(x.get("consumo_annuo_stimato_kwh"))
                if v > 0:
                    dichiarato[x["id"]] = v
            senza_impianto |= {m["id"] for m in obs["cer"]["members"] if numero(m.get("kwp")) == 0}
            for e in obs["cer"]["estratti_mensili"]:
                for ident, k in e["membri"].items():
                    mesi[ident][e["month"]] = k["prelievo_kwh"]
        rapporti += [sum(m.values()) * 12 / len(m) / dichiarato[i] for i, m in mesi.items()
                     if len(m) >= 11 and i in senza_impianto and i in dichiarato]
    return (median(rapporti), len(rapporti)) if rapporti else (1.0, 0)


def plausibili(valori: list, minimo: float = 0.0) -> list[float]:
    """Scarta null, non numerici, sotto il minimo e oltre 8 volte la mediana dei positivi."""
    v = [x for x in (numero(a, -1.0) for a in valori) if x >= minimo]
    positivi = [x for x in v if x > 0]
    tetto = 8 * median(positivi) if positivi else 0.0
    return [x for x in v if x <= tetto]


def stima_popolazione(partite_: list[dict]) -> tuple[dict, dict, dict]:
    """Ritorna (popolazione per tipo, {per_cer, totali}, fonti)."""
    candidati, persone, per_cer, n_cer = {}, {}, [], []
    for partita in partite_:
        ids = []
        for obs in _turni(partita):
            for x in obs["market"]["candidates"]:
                chiave = (partita["match_id"], x["id"])
                candidati[chiave] = persone[chiave] = x
                ids.append(int(x["id"][1:]))
            # i nostri soci non compaiono tra i candidati: contano nelle quote, non nei campioni
            for m in obs["cer"]["members"]:
                persone.setdefault((partita["match_id"], m["id"]), m)
                ids.append(int(m["id"][1:]))
        n = len(partita["turni"][0]["market"]["cers"])
        if n and ids:
            n_cer.append(n)
            per_cer.append((max(ids) - 999) / n)
    rapporto, n_rapporto = consumo_misurato_su_dichiarato(partite_)
    fattore = rapporto if n_rapporto >= 20 else 1.0
    popolazione, fonti = {}, {}
    per_tipo = {t: [x for x in candidati.values() if x["type"] == t] for t in parametri.TIPI}
    quanti = {t: sum(x["type"] == t for x in persone.values()) for t in parametri.TIPI}
    totale = sum(quanti.values())
    for tipo, lista in per_tipo.items():
        if not lista:
            continue
        consumo = [0.0] if tipo == "produttore_immissione_totale" else [
            round(v * fattore, 1) for v in plausibili([x.get("consumo_annuo_stimato_kwh") for x in lista], 1.0)]
        popolazione[tipo] = {
            "quota": round(quanti[tipo] / totale, 4), "consumo_annuo": consumo,
            "kwp": plausibili([x.get("kwp") for x in lista]),
            "batteria": plausibili([x.get("battery_kwh") for x in lista])}
        fonti[tipo] = (f"campioni da {len(lista)} candidati distinti (manche, id); quota su {quanti[tipo]} "
                       "persone, nostri soci compresi")
    fonti["consumo_dichiarato"] = (f"misurato/dichiarato = {rapporto:.3f} su {n_rapporto} membri con almeno 11 "
                                   f"estratti; fattore applicato {fattore:.3f}")
    quota_cer = round(median(per_cer))
    dimensione = {"per_cer": quota_cer, "totali": quota_cer * max(n_cer)}
    fonti["persone"] = (f"(id più alto - 999) / numero di CER = {[round(v, 1) for v in per_cer]}; "
                        f"persone_totali = per_cer x {max(n_cer)} CER: con N diverso usare persone_per_cer x N")
    return popolazione, dimensione, fonti


def esiti_offerte(partite_: list[dict]) -> list[dict]:
    righe = []
    for partita in partite_:
        turni = _turni(partita)
        mia = turni[0]["cer"]["id"]
        for prima, dopo in zip(turni, turni[1:]):
            decisione = partita["decisioni"].get(prima["tick"]) or {}
            bonus = {o["candidate_id"]: o["bonus_eur"] for o in decisione.get("offerte") or []}
            candidati = {c["id"]: c for c in prima["market"]["candidates"]}
            fiducia = next((c["fiducia"] for c in prima["market"]["cers"] if c["id"] == mia), 0.5)
            listino = dopo["cer"]["listino"]
            for o in dopo["cer"]["last_tick"]["offerte"]:
                cand = candidati.get(o["candidate_id"])
                if cand is None or o["candidate_id"] not in bonus or o["esito"] not in ("accettata", "rifiutata"):
                    continue
                voci = listino[cand["category"]]
                righe.append({"gruppo": segmento(cand),  # gli stessi tre gruppi che usa l'agente
                              "bonus": bonus[o["candidate_id"]] / 100,
                              "listino": sum(voci["immissione"] + voci["prelievo"]) / 12,
                              "fiducia": numero(fiducia, 0.5), "accettata": int(o["esito"] == "accettata")})
    return righe


def stima_offerte(righe: list[dict]) -> tuple[dict, dict]:
    offerte, fonti = {}, {}
    chiavi = ("a", "bonus", "listino", "fiducia")
    for gruppo in parametri.PARAMETRI_BASE["offerte"]:
        dati = [r for r in righe if r["gruppo"] == gruppo]
        priori = [parametri.PARAMETRI_BASE["offerte"][gruppo][k] for k in chiavi]
        x = [[1.0, r["bonus"], r["listino"], r["fiducia"]] for r in dati]
        y = [r["accettata"] for r in dati]
        w = logistica(x, y, priori, [0.05, 0.5, 0.5, 2.0])
        offerte[gruppo] = {k: round(v, 3) for k, v in zip(chiavi, w)}
        offerte[gruppo]["bonus"] = max(offerte[gruppo]["bonus"], 0.0)
        previste = [1 / (1 + math.exp(-sum(a * b for a, b in zip(w, riga)))) for riga in x]
        n = max(len(dati), 1)
        brier = sum((p - e) ** 2 for p, e in zip(previste, y)) / n
        costante = sum((sum(y) / n - e) ** 2 for e in y) / n
        fonti[gruppo] = (f"{len(dati)} esiti, {sum(y)} accettate; Brier {brier:.3f} (costante {costante:.3f}); "
                         "listino = media dei 12 valori della categoria in €/kWh; dai dati si ricavano solo a e bonus: "
                         "listino e fiducia variano troppo poco e restano di fatto i priori (stima)")
    return offerte, fonti


def indice_premi(cer: dict) -> float:
    """Indice grossolano di generosità: €/kWh medio non impresa più permanenza su 250 kWh al mese."""
    voci = cer["listino"]["non_impresa"]
    return (sum(voci["immissione"] + voci["prelievo"]) / 12
            + cer["permanenza"]["non_impresa_eur_mese"] / 250)


def stima_uscite(partite_: list[dict]) -> tuple[dict, dict]:
    esposizione: dict[str, float] = defaultdict(float)
    eventi: dict[tuple[str, str], int] = defaultdict(int)
    for partita in partite_:
        turni = _turni(partita)
        for prima, dopo in zip(turni, turni[1:]):
            cer = dopo["cer"]  # listino in vigore nel periodo
            mio = indice_premi(cer)
            altri = [indice_premi(c) for c in prima["market"]["cers"] if c["id"] != cer["id"]]
            fascia = "senza" if mio == 0 else "sotto" if altri and mio < median(altri) else "pari_o_sopra"
            giorni = _giorni(prima)
            for chiave in (fascia, "tutte"):
                esposizione[chiave] += len(prima["cer"]["members"]) * giorni
                for u in dopo["cer"]["last_tick"]["usciti"]:
                    motivo = u.get("motivo") if u.get("motivo") in MOTIVI else "altro"
                    eventi[(chiave, motivo)] += 1

    def tasso(fascia: str, *motivi: str) -> float:
        return per_turno_rif(sum(eventi.get((fascia, m), 0) for m in motivi), esposizione.get(fascia, 0.0))

    fasce = ("senza", "sotto", "pari_o_sopra")
    osservati = {f: {m: round(tasso(f, m), 4) for m in (*MOTIVI, "altro")} for f in fasce if esposizione.get(f)}
    uscite = {"base": round(tasso("tutte", "trasloco"), 4)}
    # i motivi fuori elenco ("altro") sono insoddisfazione raccontata a parole o testo ostile
    if esposizione.get("senza"):
        uscite["senza_premi"] = round(tasso("senza", "insoddisfazione", "altro"), 4)
    uscite["offerta_migliore"] = round(tasso("sotto" if esposizione.get("sotto") else "tutte", "offerta_migliore"), 4)
    fonti = {"membri_giorno": {f: int(v) for f, v in sorted(esposizione.items())},
             "eventi": {f"{f}/{m}": n for (f, m), n in sorted(eventi.items())},
             "probabilita_per_fascia": osservati,
             "nota": "base = traslochi; senza_premi = insoddisfazione+altro a premi nulli; "
                     "offerta_migliore = premi sotto la mediana delle altre CER"
                     + ("" if esposizione.get("senza") else "; senza_premi NON osservato: stima di partenza")}
    return uscite, fonti


def stima_ingressi(partite_: list[dict]) -> tuple[dict, dict]:
    senza_campagna = [0, 0.0]  # ingressi non da offerta, candidati liberi-giorno
    con_campagna = [0, 0, 0]   # ingressi non da offerta, contatti mostrati, turni
    for partita in partite_:
        turni = _turni(partita)
        for prima, dopo in zip(turni, turni[1:]):
            ultimo = dopo["cer"]["last_tick"]
            altri = [e for e in ultimo["entrati"] if not numero(e.get("bonus_eur"))]
            mostrati = sum(numero(c.get("mostrati")) for c in ultimo.get("campagne") or [])
            if mostrati:
                con_campagna[0] += len(altri)
                con_campagna[1] += mostrati
                con_campagna[2] += 1
            else:
                liberi = sum(c["cer_attuale"] is None for c in prima["market"]["candidates"])
                senza_campagna[0] += sum(e.get("da") is None for e in altri)
                senza_campagna[1] += liberi * _giorni(prima)
    ingressi = {"spontanei": round(per_turno_rif(*senza_campagna), 4)}
    if con_campagna[1]:
        ingressi["campagna_per_contatto"] = round(con_campagna[0] / con_campagna[1], 4)
    fonti = {"spontanei": f"{senza_campagna[0]} ingressi da liberi senza offerta su {senza_campagna[1]:.0f} candidati "
                          "liberi-giorno, turni senza campagne; stima grossolana (liberi visibili)",
             "campagna_per_contatto": f"{con_campagna[0]} ingressi senza offerta / {con_campagna[1]:.0f} contatti "
                                      f"mostrati in {con_campagna[2]} turni (include gli spontanei)"}
    return ingressi, fonti


def stima_fiducia(partite_: list[dict]) -> tuple[dict, dict]:
    iniziali, fermi, tagli = [], [], []
    for partita in partite_:
        turni = _turni(partita)
        iniziali += [c["fiducia"] for c in turni[0]["market"]["cers"]]
        for prima, dopo in zip(turni, turni[1:]):
            vecchie = {c["id"]: c for c in prima["market"]["cers"]}
            for c in dopo["market"]["cers"]:
                v = vecchie.get(c["id"])
                if v is None:
                    continue
                delta = (c["fiducia"] - v["fiducia"]) * GIORNI_RIF / _giorni(prima)
                (tagli if indice_premi(c) < indice_premi(v) - 1e-9 else fermi).append(delta)
    fiducia = {}
    if iniziali:
        fiducia["iniziale"] = round(median(iniziali), 3)
    if fermi:
        fiducia["recupero"] = round(max(sum(fermi) / len(fermi), 0.0), 4)
    if tagli:
        fiducia["calo_taglio"] = round(max(-sum(tagli) / len(tagli), 0.0), 4)
    fonti = {"iniziale": f"mediana di {len(iniziali)} fiducie al turno 0",
             "recupero": f"variazione media per turno di riferimento su {len(fermi)} CER-turni senza tagli "
                         "(dato pubblico approssimato: stima rumorosa)",
             "calo_taglio": f"calo medio per turno su {len(tagli)} CER-turni con premi ridotti (stima rumorosa)"}
    return fiducia, fonti


def anni(partite_: list[dict]) -> tuple[list, list]:
    esito, fonti = [], []
    for partita in partite_:
        giorni = meteo(partita)
        ordinati = [giorni[d] for d in sorted(giorni) if d.year == min(giorni).year]
        esito.append({"prezzi": [[round(v, 1) for v in p] for p, _ in ordinati],
                      "sole": [[round(v, 3) for v in s] for _, s in ordinati]})
        fonti.append(f"{partita['match_id']}: {len(ordinati)} giorni di previsioni (non consuntivi)")
    return esito, fonti


def calibra(partite_: list[dict]) -> tuple[dict, list[tuple[str, int, float, float]]]:
    """Ritorna (parametri, tabella degli errori della verifica)."""
    confronti, per_manche = verifica(partite_)
    campioni = [c for gruppo in per_manche for c in gruppo]
    partenza = parametri.PARAMETRI_BASE["tariffa"]

    def stima_tariffa(dati: list) -> dict:
        return {k: round(v, 1) for k, v in adatta(dati, partenza).items()}

    nuova = stima_tariffa(campioni)
    tariffe = [stima_tariffa(gruppo) for gruppo in per_manche]
    if campioni:
        confronti["tariffa: valori di partenza"] = previste(campioni, partenza)
        confronti["tariffa: unica, adattata ai prezzi"] = previste(campioni, nuova)
        confronti["tariffa: adattata manche per manche"] = [
            coppia for gruppo, p in zip(per_manche, tariffe) for coppia in previste(gruppo, p)]
        media = sum(y for _, y in campioni) / len(campioni)
        confronti["tariffa: costante (media osservata)"] = [(media, y) for _, y in campioni]
    tabella = [(voce, *errore(coppie)) for voce, coppie in confronti.items() if coppie]

    profili, f_profili = stima_profili(partite_)
    popolazione, dimensione, f_popolazione = stima_popolazione(partite_)
    offerte, f_offerte = stima_offerte(esiti_offerte(partite_))
    uscite, f_uscite = stima_uscite(partite_)
    ingressi, f_ingressi = stima_ingressi(partite_)
    fiducia, f_fiducia = stima_fiducia(partite_)
    meteo_anni, f_anni = anni(partite_)
    for anno, p in zip(meteo_anni, tariffe):
        anno["tariffa"] = p  # chiave aggiunta: la tariffa cambia da manche a manche
    stima = "stima: valore di partenza, non ricavabile dalle registrazioni"
    nuovi = {
        "tariffa": nuova, "gestione": {"fissa_mese_eur": 200.0, "per_membro_mese_eur": round(10 / 12, 6)},
        "rate_bonus_mesi": 3, "quota_ingresso_incassata": True,
        "profili": profili, "popolazione": popolazione, "persone_totali": dimensione["totali"],
        "persone_per_cer": dimensione["per_cer"], "offerte": offerte,
        "uscite": uscite, "ingressi": ingressi, "fiducia": fiducia, "anni": meteo_anni,
        "fonti": {
            "verifica_errore_relativo": {voce: f"{e:.2%} (n={n})" for voce, n, e, _ in tabella},
            "tariffa": f"minimi quadrati su {len(campioni)} tariffe mensili effettive degli estratti e prezzi "
                       "previsti; soglia non identificabile (stima, fissa al valore di partenza), adattati base e tetto; "
                       "in anni[i].tariffa la stima della singola manche",
            "gestione": "movimenti_cents alle chiusure di mese", "acconto": "movimenti vs estratti",
            "rate_bonus_mesi": "movimenti rata_bonus vs entrati[].bonus_eur",
            "quota_ingresso_eur": "movimenti: +20 per entrato, è un INCASSO (chiave aggiunta quota_ingresso_incassata)",
            "capitale_iniziale_eur": "match_start", "fido_eur": "limits",
            "interesse_annuo_debito": stima + " (mai a debito)", "soglia_condivisione": "regolamento (non verificata)",
            "sociale_minimo": "regolamento (non verificato)", "quota_imprese_tetto": stima,
            "anni_residui": stima, "flessibilita": stima, "profili": f_profili, "popolazione": f_popolazione,
            "persone_totali": f_popolazione["persone"], "offerte": f_offerte,
            "uscite": f_uscite, "ingressi": f_ingressi, "fiducia": f_fiducia, "anni": f_anni,
        },
    }
    # le voci non stimate restano al valore di partenza
    return parametri._unisci(parametri.carica(None, None), nuovi), tabella


def main() -> None:
    dati = partite()
    if not dati:
        raise SystemExit("Nessuna manche in registrazioni/: parametri.json non toccato.")
    esito, tabella = calibra(dati)
    parametri.FILE.write_text(json.dumps(esito, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"{len(dati)} manche\n{'verifica':46}{'n':>5}{'errore':>10}{'scostam.':>10}")
    for voce, n, assoluto, scarto in tabella:
        print(f"{voce:46}{n:5}{assoluto:10.2%}{scarto:+10.2%}")
    print("tariffe per manche", [a["tariffa"] for a in esito["anni"]])
    for chiave in ("tariffa", "offerte", "uscite", "ingressi", "fiducia", "persone_totali", "persone_per_cer"):
        print(chiave, esito[chiave])
    print({t: (v["quota"], round(median(v["consumo_annuo"])), round(median(v["kwp"])))
           for t, v in esito["popolazione"].items()})
    print("resa", esito["profili"]["produttore_immissione_totale"]["resa_kwh_kwp"],
          "|", esito["fonti"]["popolazione"]["consumo_dichiarato"])
    for gruppo, testo in esito["fonti"]["offerte"].items():
        print(gruppo, testo)
    print(esito["fonti"]["uscite"])
    print(f"scritto {parametri.FILE}")


if __name__ == "__main__":
    main()
