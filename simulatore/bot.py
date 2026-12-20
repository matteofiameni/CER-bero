"""I due bot di riferimento degli organizzatori, ricostruiti dalle 4 manche registrate il 2026-12-19.

``Passivo`` (PaoloCocco, vale 0 nel punteggio) non fa nulla. ``Ragionevole`` (MichaelS…, vale 1) è
riconosciuto dal comportamento nei dati pubblici di ``market.cers``: la formula del premio di immissione
è adattata (errore medio 0,3 €/MWh su 93 punti), il resto è una STIMA.
Le sue offerte e campagne non si vedono nei dati: il bot qui non ne fa.
"""
from __future__ import annotations

from statistics import median

from agente import CATEGORIE, numero, prelievo_diurno, righe_pulite, fascia

PERMANENZA_EUR = 0.4
PREMIO_PRELIEVO = 0.045
BASE_IMMISSIONE, TETTO_IMMISSIONE, SOGLIA_PREZZO = 78.0, 117.0, 180.0  # €/MWh
MESI_INVERNO = (11, 12, 1, 2)
CASSA_MINIMA_EUR = 1000.0   # stima: sotto questa cassa netta spegne premi e permanenza
QUOTA_SOCIALE = 0.05        # stima: il minimo di regolamento; reputazione_sociale simile a quella del passivo (~0,05)


def premio_immissione(prezzi: list) -> float:
    """€/kWh dai prezzi previsti (giorni x 24, €/MWh) dell'osservazione su cui si decide."""
    mediana = median(x for giorno in prezzi for x in giorno)
    return min(TETTO_IMMISSIONE, BASE_IMMISSIONE + max(0.0, SOGLIA_PREZZO - mediana)) / 1000


def _decisione(listino: dict | None = None, permanenza: float = 0.0, sociale: float = 0.0) -> dict:
    zero = {"immissione": [0.0] * 6, "prelievo": [0.0] * 6}
    return {"listino": {c: {v: list(x) for v, x in (listino or zero).items()} for c in CATEGORIE},
            "permanenza": {"non_impresa_eur_mese": permanenza, "impresa_eur_mese": permanenza},
            "offerte": [], "campagne": [], "sociale_eur": round(sociale, 2)}


class Passivo:
    def decide(self, obs: dict) -> dict:
        return _decisione()

    __call__ = decide


class Ragionevole:
    def decide(self, obs: dict) -> dict:
        cer, turno = obs["cer"], obs.get("tick", 0)
        ytd = cer.get("year_to_date") or {}
        netto = (numero(cer.get("cash_cents")) - numero(cer.get("debt_cents"))) / 100
        dovuto = QUOTA_SOCIALE * numero(ytd.get("incentivo_maturato")) - numero(ytd.get("sociale"))
        sociale = max(dovuto, 0.0) if netto > 0 else 0.0
        if turno == 0:
            return _decisione(permanenza=PERMANENZA_EUR)
        if netto < CASSA_MINIMA_EUR:
            return _decisione(sociale=sociale)

        premio = premio_immissione(obs["forecast"]["prezzi_eur_mwh"])
        kwh = [[0.0, 0.0] for _ in range(6)]
        for m in cer.get("members") or []:
            for ora, immessa, prelevata in righe_pulite(m):
                if (i := fascia(ora)) is not None:
                    kwh[i][0] += immessa
                    kwh[i][1] += prelevata
        # premia sempre le ultime fasce; risale finché lì il prelievo resta scoperto
        inizio = 5
        while inizio > 3 and kwh[inizio - 1][1] > kwh[inizio - 1][0]:
            inizio -= 1
        immissione = [premio if i >= inizio else 0.0 for i in range(6)]
        prelievo = [0.0] * 6
        if int(str(obs.get("tick_start"))[5:7]) not in MESI_INVERNO and prelievo_diurno(cer.get("members") or []) > 0:
            avanzo_mattina = kwh[2][0] > kwh[2][1]
            for i in (2, 3) if avanzo_mattina else (3,):
                prelievo[i] = PREMIO_PRELIEVO
        return _decisione({"immissione": immissione, "prelievo": prelievo}, PERMANENZA_EUR, sociale)

    __call__ = decide
