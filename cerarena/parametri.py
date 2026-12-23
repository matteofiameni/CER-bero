"""Parametri del modello dei membri e del mondo, con le varianti usate per la robustezza.

Ogni numero marcato «ipotesi» non è identificabile dai log (vedi docs/dinamiche.md):
si fa variare nelle varianti e si sceglie la strategia che regge su tutte.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

FASCE = ["0-4", "4-8", "8-12", "12-16", "16-20", "20-24"]
TIPI = ["famiglia_consumatrice", "famiglia_prosumer", "pmi_consumatrice", "pmi_prosumer",
        "piccola_industria", "produttore_immissione_totale"]
CATEGORIA = {"famiglia_consumatrice": "non_impresa", "famiglia_prosumer": "non_impresa",
             "pmi_consumatrice": "impresa", "pmi_prosumer": "impresa", "piccola_industria": "impresa",
             "produttore_immissione_totale": None}  # il produttore può essere di entrambe: si sceglie all'estrazione

LIMITI = {"listino_max_eur_kwh": 0.3, "bonus_max_eur": 300.0, "max_offerte": 30, "max_contatti": 500,
          "puntata_min_eur": 1.0, "puntata_max_eur": 6.0, "permanenza_max_eur_mese": 20.0,
          "fido_eur": 7500.0, "fasce": FASCE, "tipi_candidato": TIPI}


@dataclass(frozen=True)
class Parametri:
    nome: str = "base"
    # --- scelta dei membri (ipotesi: tutti i pesi) ---
    peso_beneficio: float = 1.0          # peso del beneficio economico relativo al riferimento
    peso_fiducia: float = 0.8            # per punto di fiducia (0..1)
    peso_reputazione: float = 1.5        # per punto di reputazione sociale (0..1)
    peso_bonus: float = 0.35             # per log(1 + bonus/20)
    soglia_ingresso: float = 0.9         # utilità minima per entrare in una CER
    soglia_pesante: float = 0.0          # soglia in più per PMI, industria e produttori (ipotesi, tarata sulla composizione reale)
    rumore_scelta: float = 0.35          # eterogeneità (dev. standard)
    margine_cambio: float = 0.25         # utilità in più richiesta per lasciare la CER attuale
    prob_confronto: float = 0.03         # per tick, probabilità che una famiglia consumatrice valuti altre CER (gli altri tipi: × volatilita_tipo)
    trasloco: float = 0.004              # uscita fisiologica per tick
    insoddisfazione: float = 0.05        # intensità dell'uscita per insoddisfazione
    # --- flessibilità (ipotesi) ---
    tau_flex: float = 0.02               # €/kWh: scala della risposta ai premi per fascia
    quota_spostabile: float = 0.12       # quota media dei consumi spostabile
    # --- reputazione e fiducia (tarate sui log) ---
    fid_salita: float = 0.04
    fid_taglio: float = 0.5
    rep_ema: float = 0.15
    # --- mercato ---
    pool_per_tipo: tuple = (60, 18, 10, 5, 3, 4)   # candidati liberi contattabili per tick (ipotesi)
    pool_scala: float = 1.0              # moltiplicatore del pool di candidati liberi (ipotesi)
    pool_pesante: float = 1.0            # moltiplicatore del pool per PMI, industria e produttori (ipotesi, tarato sulla composizione reale)
    arrivi_organici: float = 0.04        # frazione del pool che arriva senza campagna
    # --- regole di fine anno (ipotesi dove non indicato) ---
    quota_sociale_min: float = 0.05      # dal README
    penale_sociale: float = 2.0
    tetto_imprese_quota: float = 0.30    # tetto sul premio alle imprese in quota di incentivo (ipotesi)
    soglia_condivisione: float = 0.55    # dal README
    residuo_quota: float = 0.5           # quota del margine annuo stimato che conta come valore residuo (ipotesi)


import json
from pathlib import Path

TARATI = Path(__file__).resolve().parent / "dati" / "parametri_tarati.json"
BASE = Parametri()
if TARATI.exists():   # tarati per replay sui tre match reali (python3 -m cerarena.calibra)
    BASE = replace(BASE, **{k: v for k, v in json.loads(TARATI.read_text())["parametri"].items() if k in Parametri.__dataclass_fields__ and k != "nome"})

# Varianti dell'ipotesi sul comportamento dei membri: una strategia buona deve reggere su tutte.
VARIANTI = {
    "base": BASE,
    "prezzo_sensibili": replace(BASE, nome="prezzo_sensibili", peso_beneficio=1.6, peso_fiducia=0.5, peso_reputazione=0.8, tau_flex=0.012, quota_spostabile=0.2),
    "fedeli": replace(BASE, nome="fedeli", peso_beneficio=0.7, peso_fiducia=1.3, peso_reputazione=2.2, margine_cambio=0.5, prob_confronto=0.02, tau_flex=0.04),
    "volatili": replace(BASE, nome="volatili", rumore_scelta=0.6, margine_cambio=0.1, prob_confronto=0.05, peso_bonus=0.5),
    "freddi": replace(BASE, nome="freddi", soglia_ingresso=1.3, peso_bonus=0.2, arrivi_organici=0.02, quota_spostabile=0.05),
}
