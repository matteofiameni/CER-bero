"""Ablazione per leva sul campione della famiglia a manopole (`{"manopole": {...}}`).

Due tipi di riga: «spenta» (la leva è tolta) e «di partenza» (le manopole della leva tornano ai valori iniziali della
ricerca, per misurare quanto ha guadagnato la ricerca su quella leva).
Uso: python3 -m cerarena.ablazione_manopole [file_genoma] [mondi] [major]
"""
import copy
import json
import sys

from cerarena.batch import Valutatore
from cerarena.manopole import MANOPOLE
from cerarena.registro import registra

GRUPPI = {
    "listino": ["m_min", "m_min_ricca", "m_min_emerg", "cassa_ricca", "imm_notte", "imm_imp_notte", "imm_ni_cap", "pre_ni_cap", "sur_imm_ni", "sur_pre_ni",
                "sur_imm_imp", "sur_pre_imp", "def_imm_ni", "def_pre_ni_f3", "def_pre_ni", "def_imm_imp", "def_pre_imp_f3", "def_pre_imp",
                "imm_imp_cap", "pre_imp_cap", "budget_premi_frac", "cap_imprese_frac", "soglia_55"],
    "permanenza": ["perm_ni", "perm_imp"],
    "offerte": ["offerte_max", "offerte_max_fine", "quota_liberi", "bonus_liberi", "bonus_poach", "gate_fido", "prog_fine"],
    "campagne": ["puntata0", "puntata_max", "puntata_min", "campagne_max_tipi", "contatti_min"],
    "sociale": ["soc_min", "soc_a", "soc_b", "soc_burst", "soc_fine", "soc_tetto_annuo"],
}
SPENTE = {"senza offerte": "abl_senza_offerte", "senza campagne": "abl_senza_campagne", "sociale solo al minimo": "abl_sociale_minimo"}


def main(file="registro/migliori/campione_round4.json", mondi=300, major=4):
    g = json.load(open(file))["genoma"]
    righe = [("completo", g)]
    for nome, flag in SPENTE.items():
        h = copy.deepcopy(g); h["manopole"][flag] = True; righe.append((nome, h))
    for leva, chiavi in GRUPPI.items():
        h = copy.deepcopy(g)
        for c in chiavi:
            h["manopole"][c] = copy.deepcopy(MANOPOLE[c])
        righe.append((f"{leva}: valori di partenza", h))
    v = Valutatore(range(7000, 7000 + int(mondi)))
    try:
        for k, (nome, x) in enumerate(righe):
            r = v.valuta(x)
            registra("ablazione: " + nome, f"{major}.9.{k}", x, {c: r[c] for c in ("media", "media_cap", "vittorie", "insolvenze", "fuori_intervallo", "norm")},
                     mondi=int(mondi), varianti=sorted(r["per_variante"]), avversari=["popolazione mista"], nota="ablazione del campione round 4")
            n = r["norm"]
            print(f"{nome:30s} obiettivo {r['media_cap']:+.3f} README {r['media']:+.2f} vitt {r['vittorie']:.2f} fuori {r['fuori_intervallo']:.2f} insolv {r['insolvenze']:.2f} | eco {n['economico']:+.2f} soc {n['sociale']:+.2f} inc {n['incentivo']:+.2f} sod {n['soddisfazione']:+.2f}", flush=True)
    finally:
        v.chiudi()


if __name__ == "__main__":
    main(*sys.argv[1:])
