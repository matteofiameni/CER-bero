"""Strategie deterministiche componibili, pensate dal punto di vista della CER.

Una CER guadagna una sola cosa: l'incentivo sull'energia condivisa, min(immessa, prelevata) ora per ora.
Quindi ogni leva risponde a una domanda:
  - listino: quale lato (immissione o prelievo) è scarso in ogni fascia? Si premia quello.
  - membri: quanta energia condivisa in più porta un membro, e quanto costa tenerlo (valore marginale)?
  - sociale: quanto conviene versare rispetto al punteggio e alla reputazione?
  - cassa: quanto si può spendere senza arrivare al fido?

Una strategia è un *genoma*: un dizionario con una scelta di componente e i suoi parametri per leva.
`costruisci(genoma)` lo trasforma in un agente; nessun elemento casuale: stessa osservazione, stessa decisione.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import random

from cerarena.mondo import calibrazione
from cerarena.parametri import FASCE, TIPI

TARIFFA_TETTO, TARIFFA_SOGLIA, TARIFFA_PEND = 0.195, 110.0, 0.00034
CATS = ("non_impresa", "impresa")


def tariffa(prezzo_eur_mwh: float) -> float:
    return max(0.05, min(TARIFFA_TETTO, TARIFFA_TETTO - TARIFFA_PEND * max(0.0, prezzo_eur_mwh - TARIFFA_SOGLIA)))


def _piatto(x):
    return [x] * 6


class Contesto:
    """Quantità derivate dall'osservazione, calcolate una volta per turno."""

    def __init__(self, obs: dict, mem: dict):
        self.obs = obs
        cer = obs["cer"]
        self.t = obs["tick"]
        self.n_ticks = obs["n_ticks"]
        self.rimasti = max(1, self.n_ticks - self.t)
        self.cassa = (cer["cash_cents"] - cer["debt_cents"]) / 100.0
        self.fido = obs["limits"]["fido_eur"]
        self.membri = cer["members"]
        self.n = len(self.membri)
        self.n_cat = {c: sum(1 for m in self.membri if m["category"] == c) for c in CATS}
        self.listino = cer["listino"]
        self.perm = cer["permanenza"]
        sint = cer.get("sintesi_energia") or {}
        pf = sint.get("per_fascia")
        self.I = pf["imm"] if pf else None
        self.P = pf["pre"] if pf else None
        self.cond_ultimo = sint.get("condivisa_kwh", 0.0)
        prezzi = [x for g in obs["forecast"]["prezzi_eur_mwh"] for x in g]
        self.prezzo = sum(prezzi) / len(prezzi) if prezzi else 120.0
        self.tariffa = tariffa(self.prezzo)
        self.inc_ultimo = self.cond_ultimo * self.tariffa
        ytd = cer["year_to_date"]
        self.ytd = ytd
        self.inc_ytd = ytd["incentivo_maturato"]
        self.eventi = obs["forecast"]["eventi"]
        # mercato: listino medio dei rivali, pesato sui membri
        riv = [c for c in obs["market"]["cers"] if c["id"] != cer["id"]]
        self.rivali = riv
        tot = sum(c["members"] for c in riv) or 1
        self.listino_rivali = {c_: {k: [sum(c["listino"][c_][k][f] * c["members"] for c in riv) / tot for f in range(6)] for k in ("immissione", "prelievo")} for c_ in CATS}
        self.perm_rivali = {k: sum(c["permanenza"][k] * c["members"] for c in riv) / tot for k in ("non_impresa_eur_mese", "impresa_eur_mese")}
        self.mem = mem
        self.cal = calibrazione()
        self._ref = None

    # --- valore marginale di un membro (euro sull'orizzonte residuo)
    def profilo_tipo(self, tipo: str):
        if self._ref is None:
            self._ref = {}
        if tipo not in self._ref:
            d = self.cal["membri"][tipo]
            sole = [sum(self.cal["mondo"]["sole_forma_oraria_mensile"][m][h] for m in range(12)) / 12 for h in range(24)]
            pre = [0.0] * 6
            imm = [0.0] * 6
            for h in range(24):
                pre[h // 4] += d["prelievo_orario_kwh"][h] * 15
                imm[h // 4] += d["kwp_medio"] * d["eta_impianto"] * sole[h] * 15
            self._ref[tipo] = (pre, imm, sum(d["prelievo_orario_kwh"]) * 365, d["kwp_medio"], d["eta_impianto"], sole)
        return self._ref[tipo]

    def valore(self, tipo: str, cat: str, kwp: float, consumo_annuo: float, bonus: float = 0.0) -> float:
        """Euro attesi da un membro per il resto dell'anno: incentivo aggiuntivo − premi − permanenza − gestione."""
        k = (tipo, cat, round(kwp), round(consumo_annuo / 200.0))
        cache = self.__dict__.setdefault("_cache_valore", {})
        if k not in cache:
            cache[k] = self._valore(tipo, cat, kwp, consumo_annuo, bonus)
        return cache[k]

    def _valore(self, tipo, cat, kwp, consumo_annuo, bonus=0.0):
        pre0, imm0, cons0, kwp0, eta, sole = self.profilo_tipo(tipo)
        kp = kwp if kwp else 0.0
        ds = (consumo_annuo / cons0) if cons0 > 0 else 0.0
        dP = [x * ds for x in pre0]
        dI = [0.0] * 6
        if kp > 0:
            for h in range(24):
                dI[h // 4] += kp * eta * sole[h] * 15
        I = self.I or [x * 30 for x in (0.5, 0.5, 4, 4, 1, 0.5)]
        P = self.P or [x * 40 for x in (1, 1, 2, 2, 3, 3)]
        gain = sum(min(I[f] + dI[f], P[f] + dP[f]) - min(I[f], P[f]) for f in range(6))
        L = self.listino[cat]
        costo = sum(dI[f] * L["immissione"][f] + dP[f] * L["prelievo"][f] for f in range(6))
        costo += self.perm[cat + "_eur_mese"] * 0.5 + 10.0 / 25
        orizzonte = self.rimasti * 0.75
        return (self.tariffa * gain - costo) * orizzonte + 20.0 - bonus / 1.0


# ---------------------------------------------------------------- listino
def listino_bilanciamento(ctx: Contesto, p: dict) -> dict:
    t = ctx.tariffa
    out = {c: {"immissione": [0.0] * 6, "prelievo": [0.0] * 6} for c in CATS}
    for f in range(6):
        if ctx.I is None:
            d = (0.0 if f in (0, 1, 5) else 0.3)    # senza storia: premia il prelievo nelle ore centrali
            sbil = d
        else:
            I, P = ctx.I[f], ctx.P[f]
            sbil = (I - P) / (I + P + 1e-9)
        w = abs(sbil) ** p.get("gamma", 1.0)
        for c in CATS:
            k = p["alfa"] * t * w * (p.get("f_impresa", 1.0) if c == "impresa" else 1.0)
            if sbil > 0:    # troppa immissione: manca prelievo
                out[c]["prelievo"][f] = k
                out[c]["immissione"][f] = p.get("base", 0.0)
            else:           # troppo prelievo: manca immissione
                out[c]["immissione"][f] = k
                out[c]["prelievo"][f] = p.get("base", 0.0)
    return out


def listino_piatto(ctx: Contesto, p: dict) -> dict:
    return {c: {"immissione": list(p["imm"]), "prelievo": list(p["pre"])} for c in CATS}


def listino_mercato(ctx: Contesto, p: dict) -> dict:
    return {c: {k: [max(p.get("pavimento", 0.0), x * p["fattore"]) for x in ctx.listino_rivali[c][k]] for k in ("immissione", "prelievo")} for c in CATS}


GENERATORI_LISTINO = {"bilanciamento": listino_bilanciamento, "piatto": listino_piatto, "mercato": listino_mercato}


def mod_budget(ctx: Contesto, lst: dict, phi: float) -> dict:
    """Scala il listino perché i premi previsti non superino la quota `phi` dell'incentivo del turno."""
    if ctx.I is None:
        return lst
    w = {c: ctx.n_cat[c] / max(ctx.n, 1) for c in CATS}
    costo = sum(w[c] * (ctx.I[f] * lst[c]["immissione"][f] + ctx.P[f] * lst[c]["prelievo"][f]) for c in CATS for f in range(6))
    incentivo = max(ctx.inc_ultimo, 1.0)
    if costo <= phi * incentivo:
        return lst
    s = phi * incentivo / costo
    return {c: {k: [x * s for x in lst[c][k]] for k in lst[c]} for c in CATS}


def mod_smorza(ctx: Contesto, lst: dict, taglio: float) -> dict:
    """Niente tagli bruschi: ogni valore scende al più del `taglio` relativo (la fiducia cala quando si taglia)."""
    return {c: {k: [max(x, ctx.listino[c][k][f] * (1 - taglio)) for f, x in enumerate(lst[c][k])] for k in lst[c]} for c in CATS}


def mod_stagionale(ctx: Contesto, lst: dict, _: float) -> dict:
    """A prezzo alto la tariffa scende: si premia di meno; se è annunciato maltempo si premia meno l'immissione."""
    f = max(0.5, min(1.0, ctx.tariffa / TARIFFA_TETTO))
    maltempo = any(e["tipo"] == "maltempo_prolungato" for e in ctx.eventi)
    return {c: {"immissione": [x * f * (0.7 if maltempo else 1.0) for x in lst[c]["immissione"]], "prelievo": [x * f for x in lst[c]["prelievo"]]} for c in CATS}


# ---------------------------------------------------------------- permanenza
def permanenza(ctx: Contesto, p: dict) -> dict:
    tipo = p["tipo"]
    if tipo == "costante":
        return {"non_impresa_eur_mese": p["ni"], "impresa_eur_mese": p["i"]}
    if tipo == "anticipata":
        v = p["picco"] if 1 <= ctx.t <= p.get("fino", 4) else p["base"]
        return {"non_impresa_eur_mese": v, "impresa_eur_mese": v}
    if tipo == "proporzionale":
        per_membro_mese = ctx.inc_ultimo / max(ctx.n, 1) / 0.5
        v = max(0.0, min(5.0, p["k"] * per_membro_mese))
        return {"non_impresa_eur_mese": v, "impresa_eur_mese": v}
    return {"non_impresa_eur_mese": 0.0, "impresa_eur_mese": 0.0}


# ---------------------------------------------------------------- reclutamento
def campagne(ctx: Contesto, p: dict, spendibile: float) -> list:
    """Una campagna per i tipi con valore marginale più alto, in proporzione al valore."""
    if p is None or spendibile <= 0:
        return []
    cat_di = {"famiglia_consumatrice": "non_impresa", "famiglia_prosumer": "non_impresa", "pmi_consumatrice": "impresa",
              "pmi_prosumer": "impresa", "piccola_industria": "impresa", "produttore_immissione_totale": "non_impresa"}
    val = {}
    for tp in TIPI:
        d = ctx.cal["membri"][tp]
        val[tp] = ctx.valore(tp, cat_di[tp], d["kwp_medio"], sum(d["prelievo_orario_kwh"]) * 365)
    buoni = {tp: v for tp, v in val.items() if v > p.get("soglia", 5.0)}
    if not buoni:
        return []
    tot = sum(buoni.values())
    budget = min(spendibile * p["quota"], p.get("budget_max", 400.0))
    out = []
    for tp, v in sorted(buoni.items(), key=lambda x: -x[1])[: p.get("n_tipi", 3)]:
        b = budget * v / tot
        contatti = int(min(p.get("contatti_max", 60), b / p["puntata"]))
        if contatti >= 1:
            out.append({"tipo": tp, "contatti": contatti, "puntata_eur": p["puntata"]})
    return out


def offerte(ctx: Contesto, p: dict, spendibile: float) -> list:
    if p is None or spendibile <= 0:
        return []
    cand = ctx.obs["market"]["candidates"]
    punteggi = []
    for c in cand:
        if p.get("origine") == "liberi" and c["cer_attuale"] is not None:
            continue
        if p.get("origine") == "rivali" and c["cer_attuale"] is None:
            continue
        v = ctx.valore(c["type"], c["category"], c["kwp"], c["consumo_annuo_stimato_kwh"])
        if v > p.get("soglia", 10.0):
            punteggi.append((v, c))
    punteggi.sort(key=lambda x: -x[0])
    out, speso = [], 0.0
    for v, c in punteggi[: p["max"]]:
        bonus = max(p["bonus_min"], min(p["bonus_max"], p["beta"] * v))
        if speso + bonus > spendibile * p.get("quota", 0.5):
            break
        speso += bonus
        out.append({"candidate_id": c["id"], "bonus_eur": round(bonus, 1)})
    return out


# ---------------------------------------------------------------- sociale
def sociale(ctx: Contesto, p: dict, mem: dict) -> float:
    tipo = p["tipo"]
    prec = mem.get("inc_prec", 0.0)
    mem["inc_prec"] = ctx.inc_ytd
    delta = max(0.0, ctx.inc_ytd - prec)
    if tipo == "minimo":
        return 0.0
    if tipo == "proporzionale":
        return p["k"] * delta
    if tipo == "finale":
        base = 0.05 * delta
        if ctx.rimasti <= p.get("ultimi", 2):
            return base + max(0.0, (ctx.cassa - p.get("riserva", 500.0))) * p.get("quota", 0.6)
        return base
    if tipo == "massimo":
        return max(0.0, ctx.cassa - p.get("riserva", 1500.0)) * p.get("quota", 0.5)
    return 0.0


# ---------------------------------------------------------------- composizione
class StrategiaComposta:
    def __init__(self, genoma: dict, nome: str = "composta", versione: str = "0.1.0"):
        self.g = genoma
        self.nome, self.versione = nome, versione
        self.mem: dict = {}

    def decidi(self, obs: dict) -> dict:
        g = self.g
        ctx = Contesto(obs, self.mem)
        lp = g["listino"]
        lst = GENERATORI_LISTINO[lp["tipo"]](ctx, lp)
        mod = lp.get("mod", {})
        if mod.get("stagionale"):
            lst = mod_stagionale(ctx, lst, 0.0)
        if mod.get("budget"):
            lst = mod_budget(ctx, lst, mod["budget"])
        if mod.get("smorza") is not None:
            lst = mod_smorza(ctx, lst, mod["smorza"])
        lim = obs["limits"]["listino_max_eur_kwh"]
        lst = {c: {k: [round(max(0.0, min(lim, x)), 4) for x in lst[c][k]] for k in lst[c]} for c in CATS}
        # cassa: quanto si può spendere ora per reclutare e versare
        ris = g.get("riserva", {"cassa_min": 800.0, "usa_fido": 0.0})
        spendibile = max(0.0, ctx.cassa - ris["cassa_min"] + ctx.fido * ris.get("usa_fido", 0.0))
        rec = g.get("reclutamento", {})
        camp = campagne(ctx, rec.get("campagne"), spendibile)
        spendibile -= sum(c["contatti"] * c["puntata_eur"] for c in camp)
        off = offerte(ctx, rec.get("offerte"), spendibile)
        spendibile -= sum(o["bonus_eur"] for o in off)
        soc = sociale(ctx, g["sociale"], self.mem)
        soc = max(0.0, min(soc, max(0.0, spendibile + 0.0)))
        return {"listino": lst, "permanenza": {k: round(min(obs["limits"]["permanenza_max_eur_mese"], v), 3) for k, v in permanenza(ctx, g["permanenza"]).items()},
                "offerte": off, "campagne": camp, "sociale_eur": round(soc, 2)}


def costruisci(genoma: dict, nome: str = "composta", versione: str = "0.1.0"):
    if "manopole" in genoma:                       # famiglia a manopole (cerarena/manopole.py)
        from cerarena.manopole import AgenteManopole
        return AgenteManopole(genoma["manopole"])
    return StrategiaComposta(copy.deepcopy(genoma), nome, versione)


def hash_genoma(g: dict) -> str:
    return hashlib.sha1(json.dumps(g, sort_keys=True).encode()).hexdigest()[:10]


# ---------------------------------------------------------------- spazio dei genomi
def genoma_casuale(rng: random.Random) -> dict:
    """Un genoma estratto dallo spazio di ricerca: usato per popolare i mondi e per esplorare."""
    u = rng.uniform
    tl = rng.choice(["bilanciamento", "bilanciamento", "piatto", "mercato"])
    if tl == "bilanciamento":
        lp = {"tipo": tl, "alfa": u(0.1, 0.7), "gamma": u(0.6, 1.6), "base": u(0.0, 0.02), "f_impresa": u(0.5, 1.2)}
    elif tl == "piatto":
        lp = {"tipo": tl, "imm": [u(0, 0.06) for _ in range(6)], "pre": [u(0, 0.04) for _ in range(6)]}
    else:
        lp = {"tipo": tl, "fattore": u(0.6, 1.5), "pavimento": u(0.0, 0.01)}
    lp["mod"] = {"budget": rng.choice([None, u(0.3, 0.8)]), "smorza": rng.choice([None, u(0.1, 0.4)]), "stagionale": rng.random() < 0.4}
    tp = rng.choice(["costante", "anticipata", "proporzionale"])
    perm = {"tipo": tp, "ni": u(0.0, 2.0), "i": u(0.0, 2.0)} if tp == "costante" else (
        {"tipo": tp, "base": u(0.0, 1.0), "picco": u(0.5, 4.0), "fino": rng.choice([3, 4, 5])} if tp == "anticipata" else {"tipo": tp, "k": u(0.05, 0.5)})
    camp = rng.choice([None, {"quota": u(0.05, 0.4), "puntata": u(1.0, 4.5), "contatti_max": rng.choice([20, 40, 80, 150]), "soglia": u(0, 30), "n_tipi": rng.choice([1, 2, 3, 4]), "budget_max": u(50, 500)}])
    off = rng.choice([None, {"max": rng.choice([3, 8, 15, 30]), "beta": u(0.1, 0.6), "bonus_min": 40.0, "bonus_max": u(60, 220), "origine": rng.choice(["liberi", "rivali", "tutti"]), "soglia": u(0, 40), "quota": u(0.2, 0.8)}])
    ts = rng.choice(["minimo", "proporzionale", "finale", "massimo"])
    soc = {"tipo": ts, "k": u(0.05, 0.4), "ultimi": rng.choice([1, 2, 3]), "riserva": u(300, 2500), "quota": u(0.3, 0.9)}
    return {"listino": lp, "permanenza": perm, "reclutamento": {"campagne": camp, "offerte": off}, "sociale": soc,
            "riserva": {"cassa_min": u(0, 2500), "usa_fido": rng.choice([0.0, 0.0, 0.3])}}


ARCHETIPI = {
    "manopole": {"manopole": {}},
    "passiva": {"listino": {"tipo": "piatto", "imm": _piatto(0.0), "pre": _piatto(0.0), "mod": {}}, "permanenza": {"tipo": "costante", "ni": 0.0, "i": 0.0},
                "reclutamento": {}, "sociale": {"tipo": "minimo"}, "riserva": {"cassa_min": 500.0}},
    "prudente": {"listino": {"tipo": "bilanciamento", "alfa": 0.25, "base": 0.0, "mod": {"budget": 0.4, "smorza": 0.2}}, "permanenza": {"tipo": "costante", "ni": 0.4, "i": 0.4},
                 "reclutamento": {}, "sociale": {"tipo": "proporzionale", "k": 0.07}, "riserva": {"cassa_min": 1500.0}},
    "aggressiva": {"listino": {"tipo": "mercato", "fattore": 1.4, "mod": {}}, "permanenza": {"tipo": "costante", "ni": 1.5, "i": 1.5},
                   "reclutamento": {"campagne": {"quota": 0.4, "puntata": 3.0, "contatti_max": 100, "soglia": 0, "n_tipi": 4}, "offerte": {"max": 20, "beta": 0.5, "bonus_min": 40, "bonus_max": 200, "origine": "rivali", "quota": 0.7}},
                   "sociale": {"tipo": "minimo"}, "riserva": {"cassa_min": 300.0, "usa_fido": 0.3}},
    "sociale": {"listino": {"tipo": "bilanciamento", "alfa": 0.2, "mod": {"budget": 0.3}}, "permanenza": {"tipo": "costante", "ni": 0.3, "i": 0.3},
                "reclutamento": {}, "sociale": {"tipo": "massimo", "quota": 0.5, "riserva": 800.0}, "riserva": {"cassa_min": 800.0}},
    "reclutatrice": {"listino": {"tipo": "bilanciamento", "alfa": 0.4, "mod": {"smorza": 0.2}}, "permanenza": {"tipo": "anticipata", "base": 0.4, "picco": 2.0, "fino": 4},
                     "reclutamento": {"campagne": {"quota": 0.3, "puntata": 2.5, "contatti_max": 80, "soglia": 5, "n_tipi": 3}, "offerte": {"max": 10, "beta": 0.4, "bonus_min": 40, "bonus_max": 120, "origine": "liberi", "quota": 0.5}},
                     "sociale": {"tipo": "finale", "ultimi": 2, "quota": 0.5}, "riserva": {"cassa_min": 800.0}},
}
