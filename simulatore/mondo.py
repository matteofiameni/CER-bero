"""Mondo simulato di CER Arena: N CER, un anno, punteggio come nel regolamento (docs/regolamento.md).

Contratto (da rispettare: bot.py, torneo.py e i test dipendono da queste firme).

``gioca(gestori, n_ticks=25, seme=0, parametri=None) -> dict[str, Esito]``
    ``gestori``: uno per CER, nell'ordine cer_00, cer_01, ...: callable ``obs -> decisione`` oppure oggetti
    con ``decide(obs)``.
    Se il gestore ha l'attributo ``limiti_manche`` / il metodo ``nuova_manche(limiti)`` (agente.Agente),
    va chiamato prima del primo turno. Stesso seme = stesso mondo (meteo, prezzi, persone iniziali),
    qualunque siano le decisioni.

Osservazione: stessi campi di quella vera (vedi registrazioni), letti da agente.py:
    match_id, tick, n_ticks, tick_start, tick_end, limits (compreso permanenza_max_eur_mese),
    cer{id, cash_cents, debt_cents, listino, permanenza, members[{id,type,category,kwp,battery_kwh,
    last_tick_kwh{serie[[ora 0..23, immessa, prelevata, "ok"]]}}] (totali del turno precedente per ora del giorno),
    year_to_date{incentivo_maturato, incentivo_potenziale, pagato_imprese, sociale, energia_condivisa_kwh,
    energia_immessa_kwh}, last_tick{entrati, usciti[{id,verso,motivo}], offerte[{candidate_id,esito}],
    movimenti_cents}}, market{cers[{id, members (a multipli di 5), fiducia, reputazione_sociale, listino,
    permanenza}], candidates[{id,type,category,kwp,battery_kwh,consumo_annuo_stimato_kwh,
    quota_spostabile_stimata,cer_attuale,libero_dal,nota}]}, forecast{giorni, primo_giorno,
    prezzi_eur_mwh, indice_solare, eventi, avvisi}.

Ordine di un turno: osservazioni di tutte le CER (stato e dati del periodo precedente) -> decisioni ->
listino, fondo sociale e fiducia -> offerte e campagne -> uscite -> energia del periodo (ora per ora) ->
contabilità -> soddisfazione.

Le funzioni di conto sono pure, per poterle verificare sulle registrazioni.

Semplificazioni (stime): l'energia condivisa usa il netto orario aggregato per CER e tipo; serie e premi dei
singoli soci usano il giorno solare medio del turno. Le chiavi facoltative dei parametri sono lette con ``.get``.
L'eliminazione dopo tre turni senza decisione valida non è simulata: il turno è solo saltato.
"""
from __future__ import annotations

import logging
import math
import random
from dataclasses import dataclass
from datetime import date, timedelta

from . import parametri as _parametri
from agente import valida

log = logging.getLogger("mondo")

CATEGORIE = ("non_impresa", "impresa")
VERSI = ("immissione", "prelievo")
PERMANENZE = {"non_impresa": "non_impresa_eur_mese", "impresa": "impresa_eur_mese"}
INIZIO = date(2027, 1, 1)
GIORNI_ANNO = 365
ORE = range(24)
ORE_SERA = range(17, 23)          # dove le batterie rendono l'energia del giorno
MEMBRI_INIZIALI = 60
GIORNI_RIFERIMENTO = 365 / 25     # le probabilità dei parametri sono per turno di un anno/25
# kWh al giorno per kWp di ogni mese, per le curve sintetiche (curva di addestramento, vedi agente.SOLE_MESI)
SOLE_SINTETICO = (0.66, 1.10, 3.15, 2.95, 4.46, 4.67, 6.16, 5.25, 3.75, 2.08, 1.28, 0.76)
# limiti visti in match_start delle registrazioni; ``parametri["limiti"]`` li sostituisce
LIMITI = {"listino_max_eur_kwh": 0.3, "bonus_max_eur": 300.0, "max_offerte": 30, "max_contatti": 500,
          "puntata_min_eur": 1.0, "puntata_max_eur": 6.0, "permanenza_max_eur_mese": 20.0}


@dataclass
class Esito:
    economico: float      # cassa dopo conguaglio - debito + valore residuo
    sociale: float        # versato al fondo sociale nell'anno
    incentivo: float      # incentivo maturato nell'anno
    soddisfazione: float  # media dei membri pesata sui mesi di permanenza, 0..1
    insolvente: bool
    cassa: float          # dopo il conguaglio, al netto del debito
    soci: int
    condivisa_kwh: float
    immessa_kwh: float
    fiducia: float = 0.0  # a fine anno, 0..1 (non entra nel punteggio: serve a confrontare le varianti)


# ---------------------------------------------------------------- funzioni di conto

def energia_condivisa(immessa: list[float], prelevata: list[float]) -> float:
    """Somma ora per ora di min(immessa, prelevata)."""
    return sum(map(min, immessa, prelevata))


def tariffa(prezzo_eur_mwh: float, p: dict) -> float:
    """€/MWh di incentivo dati il prezzo di mercato e ``p`` = parametri["tariffa"]."""
    return min(p["tetto"], p["base"] + max(0.0, p["soglia"] - prezzo_eur_mwh))


def conguaglio(incentivo: float, acconti: float, pagato_imprese: float, sociale: float,
               condivisa_kwh: float, immessa_kwh: float, p: dict) -> dict[str, float]:
    """Saldo di fine anno: resto dell'incentivo, meno sforamento imprese (doppio) e penale sociale.

    Il tetto imprese vale solo se la CER ha condiviso oltre la soglia (``tetto_imprese_solo_oltre_soglia``).
    ``penale_sociale`` (quante volte si paga il versamento mancante) è una stima: la penalità vera non è nota.
    """
    oltre = (condivisa_kwh > p["soglia_condivisione"] * immessa_kwh
             or not p.get("tetto_imprese_solo_oltre_soglia", True))
    sforo = max(0.0, pagato_imprese - p["quota_imprese_tetto"] * incentivo) if oltre else 0.0
    mancante = max(0.0, p["sociale_minimo"] * incentivo - sociale)
    saldo = incentivo - acconti
    restituzione, penale = 2.0 * sforo, p.get("penale_sociale", 2.0) * mancante
    return {"saldo": saldo, "restituzione_imprese": restituzione, "penale_sociale": penale,
            "netto": saldo - restituzione - penale}


def netto_orario(prodotta: list[float], consumo: list[float], batteria: float) -> tuple[list[float], list[float]]:
    """(immessa, prelevata) di un giorno: autoconsumo ora per ora, poi la batteria sposta l'avanzo alla sera."""
    immessa = [a - b if a > b else 0.0 for a, b in zip(prodotta, consumo)]
    prelevata = [b - a if b > a else 0.0 for a, b in zip(prodotta, consumo)]
    if batteria > 0:
        avanzo = sum(immessa)
        spostata = min(batteria, avanzo)
        if spostata > 0:
            resto = 1.0 - spostata / avanzo
            immessa = [x * resto for x in immessa]
            quota = spostata / len(ORE_SERA)
            for h in ORE_SERA:
                usata = min(quota, prelevata[h])
                prelevata[h] -= usata
                immessa[h] += quota - usata
    return immessa, prelevata


def _per_turno(p: float, giorni: int) -> float:
    """Riporta una probabilità per turno di un anno/25 sulla durata vera del turno."""
    return 1.0 - (1.0 - min(max(p, 0.0), 0.99)) ** (giorni / GIORNI_RIFERIMENTO)


def _giorno(d: int) -> str:
    return (INIZIO + timedelta(days=d)).isoformat()


# ---------------------------------------------------------------- il mondo (non dipende dalle decisioni)

def _curve(seme: int, p: dict) -> tuple[list, list]:
    """(prezzi, sole) 365 giorni x 24 ore: da un anno dei parametri, altrimenti sintetici."""
    anni = p.get("anni") or []
    if anni:
        anno = anni[seme % len(anni)]
        prezzi, sole = anno["prezzi"], anno["sole"]
        return ([list(prezzi[d * len(prezzi) // GIORNI_ANNO]) for d in range(GIORNI_ANNO)],
                [list(sole[d * len(sole) // GIORNI_ANNO]) for d in range(GIORNI_ANNO)])
    rng = random.Random(f"{seme}:meteo")
    campana = [math.sin(math.pi * (h - 5.5) / 14) if 6 <= h <= 19 else 0.0 for h in ORE]
    area = sum(campana)
    prezzi, sole, brutto = [], [], 0
    for d in range(GIORNI_ANNO):
        mese = (INIZIO + timedelta(days=d)).month
        if not brutto and rng.random() < 0.02:
            brutto = rng.randint(2, 5)  # maltempo prolungato
        meteo = rng.uniform(0.3, 0.5) if brutto else rng.uniform(0.8, 1.2)
        brutto = max(brutto - 1, 0)
        livello = 140.0 + 20.0 * math.cos(2 * math.pi * d / GIORNI_ANNO) + rng.gauss(0, 10)
        sole.append([SOLE_SINTETICO[mese - 1] * meteo * x / area for x in campana])
        prezzi.append([max(5.0, livello + (25.0 if 18 <= h <= 21 else -15.0 if 11 <= h <= 15 else 0.0)
                           + rng.gauss(0, 4)) for h in ORE])
    return prezzi, sole


def _turni(n_ticks: int) -> list[range]:
    """Giorni di ogni turno: passo arrotondato per eccesso come nei dati veri (25 turni: 15 giorni, poi 5)."""
    passo = math.ceil(GIORNI_ANNO / n_ticks)
    if passo * (n_ticks - 1) < GIORNI_ANNO:
        limiti = [min(i * passo, GIORNI_ANNO) for i in range(n_ticks + 1)]
    else:
        limiti = [i * GIORNI_ANNO // n_ticks for i in range(n_ticks + 1)]
    return [range(a, b) for a, b in zip(limiti, limiti[1:])]


def _persone(seme: int, p: dict, n_cer: int) -> list[dict]:
    rng = random.Random(f"{seme}:persone")
    popolazione = p["popolazione"]
    tipi = [t for t in _parametri.TIPI if t in popolazione]
    per_cer = p.get("persone_per_cer")  # la popolazione vera cresce col numero di CER
    totale = max(int(per_cer * n_cer if per_cer else p["persone_totali"]), MEMBRI_INIZIALI * n_cer)
    estratti = rng.choices(tipi, weights=[popolazione[t]["quota"] for t in tipi], k=totale)
    persone = []
    for i, tipo in enumerate(estratti):
        voce = popolazione[tipo]
        consumo, kwp = rng.choice(voce["consumo_annuo"]), rng.choice(voce["kwp"])
        batteria = rng.choice(voce["batteria"])
        impresa = tipo.startswith("pmi") or tipo == "piccola_industria" or (
            tipo == "produttore_immissione_totale" and rng.random() < p.get("quota_produttori_impresa", 0.3))
        spostabile = p.get("spostabile", {}).get(tipo, 0.1 if impresa else 0.15) * rng.uniform(0.6, 1.4)
        profilo = p["profili"][tipo]
        persone.append({
            "id": f"p{1000 + i}", "type": tipo, "category": "impresa" if impresa else "non_impresa",
            "kwp": float(kwp), "battery_kwh": float(batteria), "consumo_annuo": float(consumo),
            "consumo": [consumo / GIORNI_ANNO * q for q in profilo["consumo"]],
            "capacita": kwp * profilo["resa_kwh_kwp"], "spostabile": spostabile,
            "consumo_stimato": round(consumo * rng.uniform(0.85, 1.2)),
            "spostabile_stimata": round(spostabile * rng.uniform(0.8, 1.2), 3),
        })
    return persone


def _mondo(seme: int, n_ticks: int, p: dict, n_cer: int) -> dict:
    """Tutto ciò che è fissato prima del primo turno: curve, persone, soci iniziali, previsioni e sorte."""
    prezzi, sole = _curve(seme, p)
    anni = p.get("anni") or []  # base e tetto della tariffa cambiano da una manche all'altra
    scala = (anni[seme % len(anni)].get("tariffa") if anni else None) or p["tariffa"]
    persone = _persone(seme, p, n_cer)
    turni = _turni(n_ticks)
    ordine = list(range(len(persone)))
    random.Random(f"{seme}:iniziali").shuffle(ordine)
    iniziali = [ordine[c * MEMBRI_INIZIALI:(c + 1) * MEMBRI_INIZIALI] for c in range(n_cer)]

    previsioni = []
    rng = random.Random(f"{seme}:previsioni")
    for giorni in turni:  # l'errore cresce verso la fine del turno
        errore = [(1 + rng.gauss(0, 0.25) * i / len(giorni), 1 + rng.gauss(0, 0.08) * i / len(giorni))
                  for i in range(len(giorni))]
        previsioni.append({
            "indice_solare": [[round(x * max(es, 0.0), 4) for x in sole[d]] for d, (es, _) in zip(giorni, errore)],
            "prezzi_eur_mwh": [[round(x * ep, 1) for x in prezzi[d]] for d, (_, ep) in zip(giorni, errore)],
        })

    rng = random.Random(f"{seme}:sorte:{n_cer}")
    attivi = p.get("quota_liberi_attivi", 0.3)
    tutte = range(n_cer)
    # per turno e persona: (sul mercato, CER in ordine di visibilità, offerta, spontaneo, uscita, motivo)
    sorte = [[(rng.random() < attivi, rng.sample(tutte, n_cer), rng.random(), rng.random(), rng.random(),
               rng.random()) for _ in persone] for _ in turni]
    return {"prezzi": prezzi, "sole": sole, "persone": persone, "turni": turni, "iniziali": iniziali,
            "previsioni": previsioni, "sorte": sorte,
            "tariffe": [[tariffa(x, scala) for x in giorno] for giorno in prezzi]}


# ---------------------------------------------------------------- stato delle CER

def _socio(dal: int, libero_dal: int, bonus: float = 0.0, rate: int = 0) -> dict:
    return {"dal": dal, "libero_dal": libero_dal, "sat": 0.55, "rata": bonus / rate if rate else 0.0,
            "rate": rate, "serie": None}


def _ultimo() -> dict:
    return {"entrati": [], "usciti": [], "offerte": [], "campagne": [], "movimenti_cents": {}, "errori": []}


def _cer(indice: int, p: dict) -> dict:
    return {
        "id": f"cer_{indice:02d}", "cassa": float(p["capitale_iniziale_eur"]), "soci": {},
        "listino": {c: {v: [0.0] * 6 for v in VERSI} for c in CATEGORIE},
        "permanenza": {k: 0.0 for k in PERMANENZE.values()},
        "fiducia": p["fiducia"]["iniziale"], "promesse": None,
        "incentivo": 0.0, "potenziale": 0.0, "condivisa": 0.0, "immessa": 0.0, "sociale": 0.0,
        "pagato_imprese": 0.0, "acconti": 0.0, "premi": 0.0, "gestione": 0.0,
        "mese_incentivo": 0.0, "mese_premio": {c: 0.0 for c in CATEGORIE},
        "mesi_socio": 0, "sat_giorni": 0.0, "giorni_socio": 0, "ultimo": _ultimo(),
    }


def _muovi(cer: dict, voce: str, euro: float) -> None:
    """Movimento di cassa: positivo entra, negativo esce."""
    if euro:
        cer["cassa"] += euro
        movimenti = cer["ultimo"]["movimenti_cents"]
        movimenti[voce] = movimenti.get(voce, 0) + round(euro * 100)


def _premio_medio(cer: dict, categoria: str) -> float:
    listino = cer["listino"][categoria]
    return (sum(listino["immissione"]) + sum(listino["prelievo"])) / 12


def _valore(cer: dict, persona: dict) -> float:
    """€/kWh equivalenti per un socio: listino medio più il contributo di permanenza."""
    cat = persona["category"]
    return _premio_medio(cer, cat) + cer["permanenza"][PERMANENZE[cat]] / max(persona["consumo_annuo"] / 12, 50.0)


def _reputazione(cer: dict, p: dict) -> float:
    """Circa versato / incentivo, mai sotto il minimo di legge (stima dalle registrazioni)."""
    if cer["incentivo"] <= 0:
        return 0.0
    return min(max(cer["sociale"] / cer["incentivo"], p["sociale_minimo"]), 1.0)


def _peso(cer: dict, categoria: str, voce: dict, bonus: float, p: dict) -> float:
    """exp dell'utilità logit di entrare nella CER: a + bonus*b/100 + listino*c + fiducia*d (+ reputazione)."""
    u = (voce["a"] + voce["bonus"] * bonus / 100 + voce["listino"] * _premio_medio(cer, categoria)
         + voce["fiducia"] * cer["fiducia"] + p.get("reputazione", 0.5) * _reputazione(cer, p))
    return math.exp(min(u, 50.0))


def _entra(cers: list, dove: dict, pid: int, c: int, giorno: int, persone: list, p: dict, bonus: float = 0.0) -> None:
    """La persona lascia l'eventuale CER attuale ed entra nella ``c``."""
    persona, prima = persone[pid], dove.get(pid)
    if prima is not None:
        del cers[prima]["soci"][pid]
        cers[prima]["ultimo"]["usciti"].append(
            {"id": persona["id"], "verso": cers[c]["id"], "motivo": "offerta_migliore"})
    cer = cers[c]
    cer["soci"][pid] = _socio(giorno, giorno + p.get("permanenza_minima_giorni", 30), bonus,
                              int(p["rate_bonus_mesi"]) if bonus else 0)
    dove[pid] = c
    cer["ultimo"]["entrati"].append(
        {"id": persona["id"], "da": None if prima is None else cers[prima]["id"], "bonus_eur": bonus})
    _muovi(cer, "quota_ingresso", p["quota_ingresso_eur"])  # nei dati veri è un'entrata della CER


# ---------------------------------------------------------------- osservazioni e decisioni

def _osservazioni(mondo: dict, cers: list, dove: dict, liberi_dal: list, t: int, match_id: str,
                  limiti: dict, p: dict) -> list[dict]:
    giorni, persone, sorte = mondo["turni"][t], mondo["persone"], mondo["sorte"][t]
    inizio = giorni.start
    prima = mondo["turni"][t - 1] if t else None
    pubbliche = [{"id": c["id"], "members": 5 * round(len(c["soci"]) / 5), "fiducia": round(c["fiducia"], 3),
                  "reputazione_sociale": round(_reputazione(c, p), 3),
                  "listino": {cat: {v: list(c["listino"][cat][v]) for v in VERSI} for cat in CATEGORIE},
                  "permanenza": dict(c["permanenza"])} for c in cers]

    # candidati: i liberi sul mercato (li vedono al massimo 3 CER) e i soci altrui oltre la permanenza minima
    candidati: list[list] = [[] for _ in cers]
    for pid, persona in enumerate(persone):
        c = dove.get(pid)
        if c is None:
            if not sorte[pid][0]:
                continue
            visto_da, libero = sorte[pid][1][:3], liberi_dal[pid]
        else:
            libero = cers[c]["soci"][pid]["libero_dal"]
            if libero > inizio:
                continue
            visto_da = [i for i in range(len(cers)) if i != c]
        voce = {"id": persona["id"], "type": persona["type"], "category": persona["category"],
                "kwp": persona["kwp"], "battery_kwh": persona["battery_kwh"],
                "consumo_annuo_stimato_kwh": persona["consumo_stimato"],
                "quota_spostabile_stimata": persona["spostabile_stimata"],
                "cer_attuale": None if c is None else cers[c]["id"], "libero_dal": _giorno(libero), "nota": ""}
        for i in visto_da:
            candidati[i].append(voce)

    previsione = {"giorni": len(giorni), "primo_giorno": _giorno(inizio), **mondo["previsioni"][t],
                  "eventi": [], "avvisi": []}
    esito = []
    for i, cer in enumerate(cers):
        membri = []
        for pid, socio in cer["soci"].items():
            persona, serie = persone[pid], None
            if socio["serie"] and prima:
                immessa, prelevata = socio["serie"]
                serie = {"inizio": f"{_giorno(prima.start)}T00:00", "ore": 24 * len(prima),
                         "serie": [[h, round(immessa[h] * len(prima), 3), round(prelevata[h] * len(prima), 3), "ok"]
                                   for h in ORE]}
            membri.append({"id": persona["id"], "type": persona["type"], "category": persona["category"],
                           "kwp": persona["kwp"], "battery_kwh": persona["battery_kwh"],
                           "since": _giorno(socio["dal"]), "last_tick_kwh": serie})
        esito.append({
            "match_id": match_id, "tick": t, "n_ticks": len(mondo["turni"]),
            "tick_start": f"{_giorno(inizio)}T00:00", "tick_end": f"{_giorno(giorni[-1])}T23:00",
            "limits": dict(limiti),
            "cer": {
                "id": cer["id"], "cash_cents": round(max(cer["cassa"], 0.0) * 100),
                "debt_cents": round(max(-cer["cassa"], 0.0) * 100), "missed_ticks": 0,
                "listino": pubbliche[i]["listino"], "permanenza": pubbliche[i]["permanenza"], "members": membri,
                "year_to_date": {
                    "incentivo_maturato": round(cer["incentivo"], 2),
                    "incentivo_potenziale": round(cer["potenziale"], 2),
                    "pagato_imprese": round(cer["pagato_imprese"], 2), "sociale": round(cer["sociale"], 2),
                    "energia_condivisa_kwh": round(cer["condivisa"], 1),
                    "energia_immessa_kwh": round(cer["immessa"], 1)},
                "last_tick": cer["ultimo"],
            },
            "market": {"cers": pubbliche, "candidates": candidati[i]},
            "forecast": previsione,
        })
    return esito


def _decidi(gestore, obs: dict) -> dict | None:
    """Decisione del gestore, con le leve facoltative completate; ``None`` se non valida (turno saltato)."""
    d = gestore(obs)
    try:
        d = {"offerte": [], "campagne": [], "sociale_eur": 0.0, **d}
        errori = valida(d, obs) if isinstance(d["offerte"], list) else ["offerte non è una lista"]
    except (TypeError, AttributeError, KeyError) as e:
        errori = [repr(e)]
    if errori:
        log.warning("%s turno %s: decisione scartata: %s", obs["cer"]["id"], obs["tick"], "; ".join(errori))
        return None
    return d


# ---------------------------------------------------------------- un turno

def _applica(cers: list, decisioni: list, p: dict) -> None:
    """Listino, permanenza, fondo sociale e fiducia."""
    fiducia = p["fiducia"]
    for cer, d in zip(cers, decisioni):
        if d is not None:
            cer["listino"] = {c: {v: list(d["listino"][c][v]) for v in VERSI} for c in CATEGORIE}
            cer["permanenza"] = dict(d["permanenza"])
            sociale = d["sociale_eur"]
            if sociale > 0 and cer["cassa"] - sociale >= -p["fido_eur"]:
                _muovi(cer, "sociale", -sociale)
                cer["sociale"] += sociale
        # promesse mancate: parte di listino e permanenza tagliata rispetto al turno prima
        promesse = [x for c in CATEGORIE for v in VERSI for x in cer["listino"][c][v]] + \
                   [cer["permanenza"][k] / 20 for k in PERMANENZE.values()]
        prima = cer["promesse"]
        totale = sum(prima) if prima else 0.0
        taglio = sum(max(a - b, 0.0) for a, b in zip(prima, promesse)) / totale if totale > 0 else 0.0
        cer["fiducia"] += -fiducia["calo_taglio"] * taglio if taglio > 1e-9 else fiducia["recupero"]
        cer["fiducia"] = min(max(cer["fiducia"], 0.0), 1.0)
        cer["promesse"] = promesse


def _offerte(mondo: dict, cers: list, dove: dict, indice: dict, decisioni: list, t: int, p: dict) -> None:
    persone, sorte, inizio = mondo["persone"], mondo["sorte"][t], mondo["turni"][t].start
    ricevute: dict[int, dict[int, float]] = {}
    for c, (cer, d) in enumerate(zip(cers, decisioni)):
        if d is None or cer["cassa"] < -p["fido_eur"]:
            continue
        for offerta in d["offerte"]:
            ricevute.setdefault(indice[offerta["candidate_id"]], {})[c] = offerta["bonus_eur"]
    for pid, offerenti in sorted(ricevute.items()):
        persona, attuale = persone[pid], dove.get(pid)
        visibili = sorte[pid][1][:3] if attuale is None else sorte[pid][1]
        viste = [c for c in visibili if c in offerenti and c != attuale][:3]
        if attuale is not None and cers[attuale]["soci"][pid]["libero_dal"] > inizio:
            viste = []
        # stessi gruppi di agente.segmento: nelle registrazioni accettano in misura molto diversa
        gruppo = ("libero" if attuale is None else
                  "produttore_altra_cer" if persona["type"] == "produttore_immissione_totale" else "altra_cer")
        voce = p["offerte"].get(gruppo) or p["offerte"]["altra_cer"]
        pesi = [_peso(cers[c], persona["category"], voce, offerenti[c], p) for c in viste]
        scelta, soglia = None, sorte[pid][2] * (1.0 + sum(pesi))  # il peso 1 in più è "nessuna"
        for c, peso in zip(viste, pesi):
            soglia -= peso
            if soglia <= 0:
                scelta = c
                break
        if scelta is not None:
            _entra(cers, dove, pid, scelta, inizio, persone, p, offerenti[scelta])
        for c in offerenti:
            cers[c]["ultimo"]["offerte"].append(
                {"candidate_id": persona["id"], "esito": "accettata" if c == scelta else "rifiutata"})


def _campagne_e_spontanei(mondo: dict, cers: list, dove: dict, decisioni: list, seme: int, t: int, p: dict) -> None:
    persone, sorte, giorni = mondo["persone"], mondo["sorte"][t], mondo["turni"][t]
    ingressi, fido = p["ingressi"], p["fido_eur"]
    rng = random.Random(f"{seme}:campagne:{t}")
    richieste = [(-x["puntata_eur"], rng.random(), c, x)
                 for c, d in enumerate(decisioni) if d is not None for x in d["campagne"]]
    contattati: set[int] = set()
    for _, _, c, campagna in sorted(richieste, key=lambda r: r[:3]):  # prima le puntate più alte
        cer = cers[c]
        liberi = [i for i, x in enumerate(persone)
                  if x["type"] == campagna["tipo"] and i not in dove and i not in contattati]
        sorteggio = random.Random(f"{seme}:contatti:{t}:{c}:{campagna['tipo']}")
        mostrati = sorteggio.sample(liberi, min(campagna["contatti"], len(liberi)))
        costo = len(mostrati) * campagna["puntata_eur"]  # nei dati si pagano i contatti mostrati
        if cer["cassa"] - costo < -fido:
            continue
        _muovi(cer, "campagna", -costo)
        cer["ultimo"]["campagne"].append({"tipo": campagna["tipo"], "contatti": len(mostrati)})
        for pid in mostrati:
            contattati.add(pid)
            if sorteggio.random() < ingressi["campagna_per_contatto"]:
                _entra(cers, dove, pid, c, giorni.start, persone, p)

    soglia = _per_turno(ingressi["spontanei"], len(giorni))
    voce = p["offerte"]["libero"]
    for pid, persona in enumerate(persone):
        attivo, ordine, _, u = sorte[pid][:4]
        if pid in dove or not attivo or u >= soglia:
            continue
        visibili = ordine[:3]
        pesi = [_peso(cers[c], persona["category"], voce, 0.0, p) for c in visibili]
        resto = u / soglia * sum(pesi)  # lo stesso sorteggio, riportato in [0, 1), sceglie la CER
        for c, peso in zip(visibili, pesi):
            resto -= peso
            if resto <= 0:
                break
        _entra(cers, dove, pid, c, giorni.start, persone, p)


def _uscite(mondo: dict, cers: list, dove: dict, liberi_dal: list, t: int, p: dict) -> None:
    persone, sorte, giorni = mondo["persone"], mondo["sorte"][t], mondo["turni"][t]
    voce = p["uscite"]
    partenze = []
    for c, cer in enumerate(cers):
        for pid, socio in cer["soci"].items():
            if socio["libero_dal"] > giorni.start:
                continue
            persona = persone[pid]
            cat = persona["category"]
            migliore = max((i for i in sorte[pid][1][:3] if i != c), key=lambda i: _valore(cers[i], persona),
                           default=None)
            vantaggio = _valore(cers[migliore], persona) - _valore(cer, persona) if migliore is not None else 0.0
            motivi = {
                "trasloco": voce["base"],
                "offerta_migliore": voce["offerta_migliore"] * min(max(vantaggio / 0.03, 0.0), 1.0),
                "insoddisfazione": voce.get("insoddisfazione", 0.15) * max(0.0, 1 - socio["sat"] / 0.5),
            }
            if _premio_medio(cer, cat) == 0 and cer["permanenza"][PERMANENZE[cat]] == 0:
                motivi["insoddisfazione"] += voce["senza_premi"]
            totale = sum(motivi.values())
            _, _, _, _, u, v = sorte[pid]
            if totale <= 0 or u >= _per_turno(totale, len(giorni)):
                continue
            resto = v * totale
            for motivo, peso in motivi.items():
                resto -= peso
                if resto <= 0:
                    break
            partenze.append((c, pid, motivo, migliore if motivo == "offerta_migliore" else None))
    for c, pid, motivo, verso in partenze:
        if verso is not None:
            _entra(cers, dove, pid, verso, giorni.start, persone, p)
        else:
            del cers[c]["soci"][pid], dove[pid]
            liberi_dal[pid] = giorni.start
            cers[c]["ultimo"]["usciti"].append({"id": persone[pid]["id"], "verso": None, "motivo": motivo})


def _consumo(persona: dict, pesi: list[float], quota: float) -> list[float]:
    """Consumo giornaliero con la parte flessibile spostata nelle ore premiate (``pesi`` somma 1)."""
    f = min(persona["spostabile"] * quota, 1.0)
    if f <= 0:
        return persona["consumo"]
    spostati = f * sum(persona["consumo"])
    return [x * (1 - f) + spostati * w for x, w in zip(persona["consumo"], pesi)]


def _energia(mondo: dict, cer: dict, t: int, p: dict) -> tuple[list[float], dict]:
    """(incentivo in € di ogni giorno del turno, premio in € di un giorno medio per categoria).

    Aggiorna le serie dei soci e i totali di energia e incentivo della CER.
    """
    persone, giorni = mondo["persone"], mondo["turni"][t]
    sole_medio = [sum(mondo["sole"][d][h] for d in giorni) / len(giorni) for h in ORE]

    spostamento = {}
    for cat in CATEGORIE:
        orario = [cer["listino"][cat]["prelievo"][h // 4] for h in ORE]
        pesi = [x - min(orario) for x in orario]
        somma = sum(pesi)
        spostamento[cat] = ([w / somma for w in pesi], p["flessibilita"] * min(max(pesi) / 0.05, 1.0)) \
            if somma else (pesi, 0.0)

    gruppi: dict[str, list] = {}  # tipo -> [capacità, consumo orario, batteria]
    premi = {cat: 0.0 for cat in CATEGORIE}
    for pid, socio in cer["soci"].items():
        persona = persone[pid]
        cat = persona["category"]
        consumo = _consumo(persona, *spostamento[cat])
        gruppo = gruppi.setdefault(persona["type"], [0.0, [0.0] * 24, 0.0])
        gruppo[0] += persona["capacita"]
        gruppo[1] = [a + b for a, b in zip(gruppo[1], consumo)]
        gruppo[2] += persona["battery_kwh"]
        immessa, prelevata = netto_orario([persona["capacita"] * s for s in sole_medio], consumo,
                                          persona["battery_kwh"])
        socio["serie"] = (immessa, prelevata)
        listino = cer["listino"][cat]
        premi[cat] += sum(immessa[h] * listino["immissione"][h // 4] + prelevata[h] * listino["prelievo"][h // 4]
                          for h in ORE)

    incentivi = []
    for d in giorni:
        immessa, prelevata = [0.0] * 24, [0.0] * 24
        sole = mondo["sole"][d]
        for capacita, consumo, batteria in gruppi.values():
            i, q = netto_orario([capacita * s for s in sole], consumo, batteria)
            immessa = [a + b for a, b in zip(immessa, i)]
            prelevata = [a + b for a, b in zip(prelevata, q)]
        tariffe = mondo["tariffe"][d]
        incentivi.append(sum(min(a, b) * x for a, b, x in zip(immessa, prelevata, tariffe)) / 1000)
        cer["potenziale"] += sum(a * x for a, x in zip(immessa, tariffe)) / 1000
        cer["condivisa"] += energia_condivisa(immessa, prelevata)
        cer["immessa"] += sum(immessa)
    cer["incentivo"] += sum(incentivi)
    return incentivi, premi


def _chiudi_mese(cer: dict, persone: list, p: dict) -> None:
    """Movimenti di fine mese: acconto, premi, permanenza, rate dei bonus, gestione e interessi."""
    acconto = p["acconto"] * cer["mese_incentivo"]
    _muovi(cer, "acconto", acconto)
    cer["acconti"] += acconto
    premio = sum(cer["mese_premio"].values())
    _muovi(cer, "premio", -premio)
    imprese = cer["mese_premio"]["impresa"]
    permanenza = rate = 0.0
    for pid, socio in cer["soci"].items():
        cat = persone[pid]["category"]
        quota = cer["permanenza"][PERMANENZE[cat]]
        rata = socio["rata"] if socio["rate"] > 0 else 0.0
        if rata:
            socio["rate"] -= 1
        permanenza += quota
        rate += rata
        if cat == "impresa":
            imprese += quota + rata
    _muovi(cer, "permanenza", -permanenza)
    _muovi(cer, "rata_bonus", -rate)
    gestione = p["gestione"]["fissa_mese_eur"] + p["gestione"]["per_membro_mese_eur"] * len(cer["soci"])
    _muovi(cer, "gestione", -gestione)
    if cer["cassa"] < 0:
        _muovi(cer, "interessi", cer["cassa"] * p["interesse_annuo_debito"] / 12)
    if cer["cassa"] < -p["fido_eur"]:
        cer["fiducia"] = max(cer["fiducia"] - p.get("calo_insolvenza", 0.1), 0.0)
    cer["pagato_imprese"] += imprese
    cer["premi"] += premio + permanenza
    cer["gestione"] += gestione
    cer["mesi_socio"] += len(cer["soci"])
    cer["mese_incentivo"], cer["mese_premio"] = 0.0, {c: 0.0 for c in CATEGORIE}


def _periodo(mondo: dict, cer: dict, t: int, p: dict) -> None:
    """Energia del turno, contabilità (con le chiusure di mese che cadono dentro) e soddisfazione."""
    giorni, persone = mondo["turni"][t], mondo["persone"]
    incentivi, premi = _energia(mondo, cer, t, p)
    for d, incentivo in zip(giorni, incentivi):
        cer["mese_incentivo"] += incentivo
        for cat in CATEGORIE:
            cer["mese_premio"][cat] += premi[cat]
        if (INIZIO + timedelta(days=d + 1)).day == 1:
            _chiudi_mese(cer, persone, p)
    voce = p.get("soddisfazione", {})
    for pid, socio in cer["soci"].items():
        premio = 1 - math.exp(-_valore(cer, persone[pid]) / voce.get("riferimento_eur_kwh", 0.02))
        meta = voce.get("base", 0.35) + voce.get("premi", 0.4) * premio + voce.get("fiducia", 0.25) * cer["fiducia"]
        socio["sat"] += 0.3 * (min(max(meta, 0.0), 1.0) - socio["sat"])
        cer["sat_giorni"] += socio["sat"] * len(giorni)
        cer["giorni_socio"] += len(giorni)


def _esito(cer: dict, p: dict) -> Esito:
    saldo = conguaglio(cer["incentivo"], cer["acconti"], cer["pagato_imprese"], cer["sociale"],
                       cer["condivisa"], cer["immessa"], p)
    cassa = cer["cassa"] + saldo["netto"]
    # margine annuo per socio (senza i bonus una tantum) per i soci che restano
    margine = cer["incentivo"] * (1 - p["sociale_minimo"]) - cer["premi"] - cer["gestione"]
    residuo = margine / cer["mesi_socio"] * 12 * len(cer["soci"]) * p["anni_residui"] if cer["mesi_socio"] else 0.0
    return Esito(
        economico=cassa + residuo, incentivo=cer["incentivo"],
        # "minimo legale compreso": anche chi non versa risulta al minimo (stima, coerente con i punteggi veri)
        sociale=max(cer["sociale"], p["sociale_minimo"] * cer["incentivo"]),
        soddisfazione=cer["sat_giorni"] / cer["giorni_socio"] if cer["giorni_socio"] else 0.0,
        insolvente=cassa < -p["fido_eur"], cassa=cassa, soci=len(cer["soci"]),
        condivisa_kwh=cer["condivisa"], immessa_kwh=cer["immessa"], fiducia=cer["fiducia"])


def gioca(gestori, n_ticks: int = 25, seme: int = 0, parametri: dict | None = None) -> dict[str, Esito]:
    p = _parametri.carica() if parametri is None else parametri
    mondo = _mondo(seme, n_ticks, p, len(gestori))
    cers = [_cer(i, p) for i in range(len(gestori))]
    persone = mondo["persone"]
    indice = {persona["id"]: i for i, persona in enumerate(persone)}
    dove: dict[int, int] = {}
    for c, iniziali in enumerate(mondo["iniziali"]):
        for pid in iniziali:
            cers[c]["soci"][pid] = _socio(0, p.get("permanenza_minima_giorni", 30))
            dove[pid] = c
    liberi_dal = [0] * len(persone)

    limiti = {**LIMITI, **p.get("limiti", {}), "fido_eur": p["fido_eur"],
              "fasce": ["0-4", "4-8", "8-12", "12-16", "16-20", "20-24"], "tipi_candidato": list(_parametri.TIPI)}
    for gestore in gestori:
        oggetto = getattr(gestore, "__self__", gestore)  # accetta anche il metodo ``Agente().decide``
        if hasattr(oggetto, "nuova_manche"):
            oggetto.nuova_manche(dict(limiti))
        elif hasattr(oggetto, "limiti_manche"):
            oggetto.limiti_manche = dict(limiti)
    decidono = [g if callable(g) else g.decide for g in gestori]

    match_id = f"sim-{seme}"
    for t in range(n_ticks):
        osservazioni = _osservazioni(mondo, cers, dove, liberi_dal, t, match_id, limiti, p)
        decisioni = [_decidi(g, obs) for g, obs in zip(decidono, osservazioni)]
        for cer in cers:  # contenitori nuovi: le osservazioni già consegnate non cambiano
            cer["ultimo"] = _ultimo()
        _applica(cers, decisioni, p)
        _offerte(mondo, cers, dove, indice, decisioni, t, p)
        _campagne_e_spontanei(mondo, cers, dove, decisioni, seme, t, p)
        _uscite(mondo, cers, dove, liberi_dal, t, p)
        for cer in cers:
            _periodo(mondo, cer, t, p)
    return {cer["id"]: _esito(cer, p) for cer in cers}


# ---------------------------------------------------------------- punteggio

def normalizza(x: float, passivo: float, ragionevole: float) -> float:
    """(x - passivo) / (ragionevole - passivo), con pavimento -1."""
    scala = ragionevole - passivo
    if abs(scala) < 1e-9:  # riferimenti uguali: conta solo il verso (stima)
        return 0.0 if abs(x - passivo) < 1e-9 else math.copysign(1.0, x - passivo)
    return max((x - passivo) / scala, -1.0)


PESI = {"economico": 0.40, "sociale": 0.25, "incentivo": 0.20, "soddisfazione": 0.15}


def punteggio(esito: Esito, passivo: Esito, ragionevole: Esito) -> dict[str, float]:
    """I quattro indicatori normalizzati più ``totale`` (<= 0 se insolvente)."""
    voti = {k: normalizza(getattr(esito, k), getattr(passivo, k), getattr(ragionevole, k)) for k in PESI}
    totale = sum(PESI[k] * voti[k] for k in PESI)
    voti["totale"] = min(totale, 0.0) if esito.insolvente else totale
    return voti


def valuta(gestore_nostro, riferimenti, altri, n_ticks: int = 25, seme: int = 0,
           parametri: dict | None = None, modo: str = "posto") -> dict[str, float]:
    """Gioca il nostro gestore e i due di riferimento sullo stesso mondo e ritorna il punteggio.

    ``riferimenti`` = (fabbrica_passivo, fabbrica_ragionevole); ``altri`` = fabbriche degli avversari;
    ``gestore_nostro`` = fabbrica. Una fabbrica è un callable senza argomenti che ritorna un gestore nuovo.
    ``modo="posto"``: il riferimento gioca al nostro posto (cer_00) con gli stessi avversari;
    ``modo="solo"``: il riferimento gioca senza avversari.
    """
    if modo not in ("posto", "solo"):
        raise ValueError(f"modo sconosciuto: {modo}")
    p = _parametri.carica() if parametri is None else parametri

    def in_cer_00(fabbrica, avversari) -> Esito:
        return gioca([fabbrica()] + [f() for f in avversari], n_ticks, seme, p)["cer_00"]

    contro = altri if modo == "posto" else []
    passivo, ragionevole = (in_cer_00(f, contro) for f in riferimenti)
    return punteggio(in_cer_00(gestore_nostro, altri), passivo, ragionevole)
