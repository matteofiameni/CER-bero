"""Interfaccia degli agenti e bot di riferimento.

Un agente è un oggetto con `nome`, `versione` e `decidi(obs) -> decisione`, dove `obs` è
l'osservazione del protocollo. Ogni CER dell'arena ha il proprio oggetto, con il proprio
stato: nessun agente vede altro che la propria osservazione.
"""
from __future__ import annotations

from typing import Protocol

NON_IMPRESA, IMPRESA = "non_impresa", "impresa"


class Agente(Protocol):
    nome: str
    versione: str

    def decidi(self, obs: dict) -> dict: ...


def listino_piatto(imm: float | list, pre: float | list) -> dict:
    f = lambda x: list(x) if isinstance(x, (list, tuple)) else [x] * 6
    return {c: {"immissione": f(imm), "prelievo": f(pre)} for c in (NON_IMPRESA, IMPRESA)}


class Passivo:
    """Bot di riferimento a punteggio 0: non fa niente (listino e permanenza a zero, nessuna azione)."""
    nome, versione = "passivo", "1.0.0"

    def decidi(self, obs):
        return {"listino": listino_piatto(0.0, 0.0), "permanenza": {"non_impresa_eur_mese": 0.0, "impresa_eur_mese": 0.0},
                "offerte": [], "campagne": [], "sociale_eur": 0.0}


class Ragionevole:
    """Bot di riferimento a punteggio 1: premi moderati, favorisce le ore di sole, versa un sociale proporzionato."""
    nome, versione = "ragionevole", "1.0.0"

    def __init__(self, quota_sociale: float = 0.06):
        self._inc_prec = 0.0
        self.quota_sociale = quota_sociale

    def decidi(self, obs):
        ytd = obs["cer"]["year_to_date"]
        inc = ytd["incentivo_maturato"]
        sociale = max(0.0, self.quota_sociale * (inc - self._inc_prec))
        self._inc_prec = inc
        return {"listino": listino_piatto([0.0, 0.0, 0.04, 0.04, 0.02, 0.0], [0.0, 0.0, 0.03, 0.03, 0.0, 0.0]),
                "permanenza": {"non_impresa_eur_mese": 0.4, "impresa_eur_mese": 0.4},
                "offerte": [], "campagne": [], "sociale_eur": round(sociale, 2)}
