"""Parametri del mondo simulato: valori di partenza, sostituiti da quelli di ``parametri.json`` (calibra.py).

Unità: euro, kWh, €/MWh per i prezzi, €/kWh per il listino. Ogni valore qui sotto è una STIMA finché
``calibra.py`` non lo sostituisce; ``calibra.py`` annota in ``fonti`` da dove viene ogni voce.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

FILE = Path(__file__).parent / "parametri.json"
TARATURA = Path(__file__).parent / "taratura.json"  # coefficienti tarati sul mondo simulato (taratura.py)

TIPI = ("famiglia_consumatrice", "famiglia_prosumer", "pmi_consumatrice", "pmi_prosumer",
        "piccola_industria", "produttore_immissione_totale")

PARAMETRI_BASE: dict = {
    # tariffa incentivo €/MWh = min(tetto, base + max(0, soglia - prezzo di mercato))
    "tariffa": {"base": 160.0, "soglia": 180.0, "tetto": 200.0},
    "gestione": {"fissa_mese_eur": 200.0, "per_membro_mese_eur": 0.8},
    "quota_ingresso_eur": 20.0,
    "capitale_iniziale_eur": 2500.0,
    "fido_eur": 7500.0,
    "interesse_annuo_debito": 0.08,
    "acconto": 0.8,
    "soglia_condivisione": 0.55,
    "sociale_minimo": 0.05,
    "rate_bonus_mesi": 6,
    "quota_imprese_tetto": 0.30,
    # anni di margine futuro contati nel valore residuo (formula vera non nota)
    "anni_residui": 1.0,
    # per tipo: 24 quote orarie del consumo giornaliero (somma 1); kWh prodotti al giorno per kWp
    # con indice solare sommato sulle 24 ore pari a 1
    "profili": {t: {"consumo": [1 / 24] * 24, "resa_kwh_kwp": 1.0} for t in TIPI},
    # popolazione da cui si estraggono le persone: quota sul totale e campioni di taglie e consumi
    "popolazione": {
        "famiglia_consumatrice": {"quota": 0.45, "consumo_annuo": [2700.0], "kwp": [0.0], "batteria": [0.0]},
        "famiglia_prosumer": {"quota": 0.2, "consumo_annuo": [3000.0], "kwp": [4.5], "batteria": [0.0]},
        "pmi_consumatrice": {"quota": 0.15, "consumo_annuo": [25000.0], "kwp": [0.0], "batteria": [0.0]},
        "pmi_prosumer": {"quota": 0.1, "consumo_annuo": [25000.0], "kwp": [30.0], "batteria": [0.0]},
        "piccola_industria": {"quota": 0.05, "consumo_annuo": [120000.0], "kwp": [60.0], "batteria": [0.0]},
        "produttore_immissione_totale": {"quota": 0.05, "consumo_annuo": [0.0], "kwp": [60.0], "batteria": [0.0]},
    },
    "persone_totali": 900,
    # accettazione di un'offerta: logistica su a + bonus*b/100 + listino*c + fiducia*d, per gruppo di candidato
    # (agente.segmento): chi è libero, il produttore totale già in un'altra CER, gli altri soci di un'altra CER
    "offerte": {"libero": {"a": -0.5, "bonus": 0.8, "listino": 8.0, "fiducia": 1.0},
                "produttore_altra_cer": {"a": -2.0, "bonus": 0.8, "listino": 8.0, "fiducia": 1.0},
                "altra_cer": {"a": -4.0, "bonus": 0.8, "listino": 8.0, "fiducia": 1.0}},
    # probabilità per turno di un anno/25 (il motore la riscala sulla durata vera del turno)
    "uscite": {"base": 0.02, "senza_premi": 0.08, "offerta_migliore": 0.10},
    # candidati liberi che scelgono da soli una CER, per turno; campagne: contatti -> ingressi
    "ingressi": {"spontanei": 0.03, "campagna_per_contatto": 0.02},
    "fiducia": {"iniziale": 0.8, "recupero": 0.01, "calo_taglio": 0.0},
    # parte del consumo spostabile che si sposta davvero quando il prelievo è premiato a 0.05 €/kWh
    "flessibilita": 0.5,
    # anni di meteo e prezzi: [{"prezzi": [giorni][24], "sole": [giorni][24]}]; vuoto = curve sintetiche
    "anni": [],
}


def _unisci(base: dict, nuovo: dict) -> dict:
    for k, v in nuovo.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            _unisci(base[k], v)
        else:
            base[k] = v
    return base


def carica(file: Path | None = FILE, taratura: Path | None = TARATURA, **modifiche) -> dict:
    p = copy.deepcopy(PARAMETRI_BASE)
    for voce in (file, taratura):
        if voce and Path(voce).exists():
            _unisci(p, json.loads(Path(voce).read_text(encoding="utf-8")))
    return _unisci(p, modifiche)
