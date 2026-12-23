"""Famiglia di strategie a manopole nel nostro simulatore (solo parte deterministica).

Fonte: la specifica della strategia a manopole ricavata dai log e dai dati del team vincitore. La parte generativa non c'è.
È una ricostruzione semplificata: il listino parte dal punto di partenza del team e rispetta i suoi vincoli (zero fasce in
perdita, tetto imprese, budget premi) senza la discesa del gradiente a 18 passi; le offerte usano un'utilità neutra del candidato.
Ogni costante è in `MANOPOLE` e si può mutare: `{"manopole": {...}}` è un genoma valido per `strategie.costruisci`.
"""
from __future__ import annotations

import copy
import math

from cerarena.strategie import CATS, Contesto
from cerarena.parametri import TIPI

MANOPOLE = {
    # listino
    "m_min": 0.30, "m_min_ricca": 0.26, "m_min_emerg": 0.44, "cassa_ricca": 2500.0,
    "imm_notte": 0.093, "imm_imp_notte": 0.050, "imm_ni_cap": 0.58, "pre_ni_cap": 0.46,
    "sur_imm_ni": 0.014, "sur_pre_ni": 0.062, "sur_imm_imp": 0.016, "sur_pre_imp": 0.052,
    "def_imm_ni": 0.085, "def_pre_ni_f3": 0.052, "def_pre_ni": 0.012, "def_imm_imp": 0.045, "def_pre_imp_f3": 0.042, "def_pre_imp": 0.008,
    "imm_imp_cap": 0.056, "pre_imp_cap": 0.060, "difesa_produttori": True,
    "budget_premi_frac": 0.45, "cap_imprese_frac": 0.50, "soglia_55": 0.55,
    # permanenza
    "perm_ni": 1.00, "perm_imp": 0.60,
    # offerte
    "offerte_max": 26, "offerte_max_fine": 22, "quota_liberi": 0.62, "bonus_liberi": [16.0, 19.0, 22.0], "bonus_poach": [18.0, 28.0, 40.0],
    "gate_fido": 1600.0, "prog_fine": 0.78,
    # campagne
    "puntata0": 1.75, "puntata_max": 3.80, "puntata_min": 1.45, "campagne_max_tipi": 3, "contatti_min": 10,
    # sociale
    "soc_min": 0.055, "soc_a": 0.11, "soc_b": 0.23, "soc_burst": [260.0, 400.0],
    "soc_fine": [[450.0, 0.48, 0.55], [650.0, 0.36, 0.44], [950.0, 0.26, 0.32]], "soc_tetto_annuo": 0.32,
}
K0 = {"famiglia_consumatrice": 32, "famiglia_prosumer": 24, "pmi_consumatrice": 22, "pmi_prosumer": 16, "piccola_industria": 14, "produttore_immissione_totale": 14}
CAT_DI = {"famiglia_consumatrice": "non_impresa", "famiglia_prosumer": "non_impresa", "pmi_consumatrice": "impresa",
          "pmi_prosumer": "impresa", "piccola_industria": "impresa", "produttore_immissione_totale": "non_impresa"}


def _sig(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, x))))


def _lerp(a: float, b: float, x: float) -> float:
    return a + (b - a) * max(0.0, min(1.0, x))


class AgenteManopole:
    def __init__(self, parametri: dict | None = None):
        self.k = copy.deepcopy(MANOPOLE)
        if parametri:
            self.k.update(parametri)
        self.mem: dict = {"bid": {}, "perm": None}

    # ------------------------------------------------------------------ quote delle imprese per fascia
    @staticmethod
    def _quote_imprese(ctx: Contesto):
        sh_i, sh_p = [0.0] * 6, [0.0] * 6
        tot_i = {c: [0.0] * 6 for c in CATS}
        tot_p = {c: [0.0] * 6 for c in CATS}
        for m in ctx.membri:
            pre0, imm0, cons0, kwp0, eta, sole = ctx.profilo_tipo(m["type"])
            k = (m["kwp"] / kwp0) if kwp0 else 0.0
            for f in range(6):
                tot_p[m["category"]][f] += pre0[f]
                tot_i[m["category"]][f] += imm0[f] * k
        for f in range(6):
            a, b = tot_i["impresa"][f], tot_i["non_impresa"][f]
            sh_i[f] = a / (a + b) if a + b > 0 else 0.0
            a, b = tot_p["impresa"][f], tot_p["non_impresa"][f]
            sh_p[f] = a / (a + b) if a + b > 0 else 0.0
        return sh_i, sh_p

    # ------------------------------------------------------------------ listino
    def listino(self, ctx: Contesto, prog: float, emergenza: bool) -> tuple[dict, float, float]:
        k, T = self.k, ctx.tariffa
        I, P = ctx.I, ctx.P
        m_min = k["m_min_emerg"] if emergenza else (k["m_min_ricca"] if ctx.cassa > k["cassa_ricca"] else k["m_min"])
        cap_imp_imm = k["imm_imp_cap"]
        produttori = sum(1 for m in ctx.membri if m["type"] in ("produttore_immissione_totale", "pmi_prosumer"))
        if k["difesa_produttori"] and prog >= 0.66 and produttori >= 3:
            vr = max([ctx.listino_rivali["impresa"]["immissione"][f] for f in range(2, 6)] + [0.0])
            cap_imp_imm = min(0.58 * T, max(cap_imp_imm, 1.02 * vr))
        L = {c: {"immissione": [0.0] * 6, "prelievo": [0.0] * 6} for c in CATS}
        ni, im = L["non_impresa"], L["impresa"]
        for f in range(6):
            sbil = 0.1 if I is None else (I[f] - P[f]) / (I[f] + P[f] + 1e-9)
            if f in (0, 1, 5):                                           # notte e sera: immissione quasi gratis (I≈0)
                ni["immissione"][f] = min(k["imm_ni_cap"] * T, k["imm_notte"])
                im["immissione"][f] = min(cap_imp_imm, k["imm_imp_notte"])
            elif sbil >= 0:                                              # ore centrali con più immissione: si premia il prelievo
                ni["immissione"][f] = k["sur_imm_ni"]
                ni["prelievo"][f] = min(k["pre_ni_cap"] * T, k["sur_pre_ni"])
                im["immissione"][f] = min(cap_imp_imm, k["sur_imm_imp"])
                im["prelievo"][f] = min(k["pre_imp_cap"], 0.36 * T, k["sur_pre_imp"])
            else:                                                        # più prelievo: si premia l'immissione
                ni["immissione"][f] = min(k["imm_ni_cap"] * T, k["def_imm_ni"])
                ni["prelievo"][f] = min(k["pre_ni_cap"] * T, k["def_pre_ni_f3"] if f == 3 else k["def_pre_ni"])
                im["immissione"][f] = min(cap_imp_imm, k["def_imm_imp"])
                im["prelievo"][f] = min(k["pre_imp_cap"], 0.28 * T, k["def_pre_imp_f3"] if f == 3 else k["def_pre_imp"])
        for c in CATS:                                                   # zeri forzati del prelievo
            for f in (0, 1, 5):
                if c == "impresa" or f == 0:
                    L[c]["prelievo"][f] = 0.0
        L["non_impresa"]["prelievo"][1] = L["non_impresa"]["prelievo"][5] = 0.0
        if I is None:
            return L, 0.0, 0.0
        sh_i, sh_p = self._quote_imprese(ctx)
        S = [min(I[f], P[f]) * 0.85 for f in range(6)]
        # zero fasce in perdita: costo premi di fascia ≤ (1 − m_min)·T·S_f
        for f in range(6):
            if I[f] + P[f] <= 10:
                continue
            ci = I[f] * ((1 - sh_i[f]) * ni["immissione"][f] + sh_i[f] * im["immissione"][f])
            cp = P[f] * ((1 - sh_p[f]) * ni["prelievo"][f] + sh_p[f] * im["prelievo"][f])
            B = (1 - m_min) * T * S[f]
            if ci + cp <= B:
                continue
            if I[f] > 1.25 * P[f] and ci > 0:                            # troppa immissione: si comprime prima l'immissione
                s = max(B - cp, 0.16 * B) / ci
                for c in CATS:
                    L[c]["immissione"][f] *= min(1.0, s)
                ci *= min(1.0, s)
            elif P[f] > 1.25 * I[f] and cp > 0:
                s = max(B - ci, 0.14 * B) / cp
                for c in CATS:
                    L[c]["prelievo"][f] *= min(1.0, s)
                cp *= min(1.0, s)
            if ci + cp > B:
                s = B / (ci + cp)
                for c in CATS:
                    L[c]["immissione"][f] *= s
                    L[c]["prelievo"][f] *= s
        acconto = 0.8 * T * sum(S)
        # tetto premi alle imprese: 0,50·min(1; 0,55/rho)·incentivo, con rho letto in due fasi
        ytd = ctx.ytd
        rho = ytd["energia_condivisa_kwh"] / max(ytd["energia_immessa_kwh"], 1.0) if ytd["energia_immessa_kwh"] > 500 else 0.5
        w_real = max(0.0, min(1.0, (prog - 0.40) / 0.32))
        rho_plan = min(rho + 0.018, 0.60 + 0.03 * min(1.0, prog / 0.45))
        rho_eff = (1 - w_real) * rho_plan + w_real * (rho + 0.018)
        cap_frac = k["cap_imprese_frac"] * min(1.0, k["soglia_55"] / max(rho_eff, 0.01))
        c_imp = sum(I[f] * sh_i[f] * im["immissione"][f] + P[f] * sh_p[f] * im["prelievo"][f] for f in range(6))
        tetto_imp = 0.9 * cap_frac * T * sum(S)
        if c_imp > tetto_imp > 0:
            s = tetto_imp / c_imp
            for f in range(6):
                im["immissione"][f] *= s
                im["prelievo"][f] *= s
        # budget totale premi
        giorni = 15.0
        gest_t = (200.0 + ctx.n * 10.0 / 12.0) * giorni / 30.4
        perm_t = sum(ctx.n_cat[c] * (ctx.perm[c + "_eur_mese"]) for c in CATS) * giorni / 30.4
        if emergenza:
            cusc = 0.0
        elif prog < 0.78:
            cusc = max(0.0, 0.12 * (ctx.cassa - 1500.0))
        else:
            cusc = min(1500.0, max(0.0, 0.08 * (ctx.cassa - 3000.0)))
        budget = max(0.0, 0.85 * acconto - gest_t - perm_t) if emergenza else \
            max((k["budget_premi_frac"] if ctx.cassa > 0 else 0.32) * T * sum(S), acconto - gest_t - perm_t + cusc)
        costo = sum(I[f] * ((1 - sh_i[f]) * ni["immissione"][f] + sh_i[f] * im["immissione"][f]) + P[f] * ((1 - sh_p[f]) * ni["prelievo"][f] + sh_p[f] * im["prelievo"][f]) for f in range(6))
        if costo > budget > 0:
            s = budget / costo
            for c in CATS:
                L[c]["immissione"] = [x * s for x in L[c]["immissione"]]
                L[c]["prelievo"] = [x * s for x in L[c]["prelievo"]]
        elif budget <= 0 and costo > 0:
            for c in CATS:
                L[c]["immissione"] = [0.0] * 6
                L[c]["prelievo"] = [0.0] * 6
        return L, max(costo, 0.0), gest_t + perm_t

    # ------------------------------------------------------------------ permanenza
    def permanenza(self, ctx: Contesto, emergenza: bool) -> dict:
        k, prev = self.k, self.mem["perm"]
        if prev is None:
            ni, imp = k["perm_ni"], k["perm_imp"]
        else:                                                            # mai ridotta, salvo emergenza di cassa
            ni, imp = prev
            if emergenza:
                ni, imp = max(ni * 0.98, 0.70), max(imp * 0.98, 0.40)
        self.mem["perm"] = (ni, imp)
        return {"non_impresa_eur_mese": ni, "impresa_eur_mese": imp}

    # ------------------------------------------------------------------ offerte
    def offerte(self, ctx: Contesto, prog: float, margine_fido: float, spesa_camp: float) -> list:
        k = self.k
        if k.get("abl_senza_offerte") or margine_fido < max(k["gate_fido"], 0.22 * ctx.fido):
            return []
        cassa = ctx.cassa - spesa_camp
        solo_liberi = prog >= k["prog_fine"] or cassa < 300
        n = (k["offerte_max_fine"] if prog >= k["prog_fine"] else k["offerte_max"]) if cassa >= 1200 else (18 if (prog >= k["prog_fine"] and cassa >= 300) else 16)
        n = min(n, ctx.obs["limits"]["max_offerte"])
        if solo_liberi:
            budget = min(20.0 * n, 420.0 if cassa >= 300 else 200.0)
        else:
            budget = max(220.0, min(620.0, max(240.0, 0.18 * cassa)))
        rate = max(1 / 3, min(1.0, ctx.rimasti / 3.0))
        bonus_max = ctx.obs["limits"].get("bonus_max_eur", 250.0)
        rivali = {c["id"]: c for c in ctx.rivali}
        liberi, poach = [], []
        for c in ctx.obs["market"]["candidates"]:
            marg = ctx.valore(c["type"], c["category"], c["kwp"], c["consumo_annuo_stimato_kwh"]) \
                + (c["kwp"] * 18.0 + c.get("battery_kwh", 0.0) * 25.0 + c["consumo_annuo_stimato_kwh"] * 0.012) * 0.78 - 20.0
            if c["cer_attuale"] is None:
                best = None
                for b in k["bonus_liberi"]:
                    b = min(b, bonus_max)
                    npv = _sig(1.2 + 0.045 * b) * (marg - b * rate)
                    if best is None or npv > best[0]:
                        best = (npv, b)
                if best and best[0] > 2.0:
                    liberi.append((best[0] / max(10.0, best[1]), best[1], c))
            elif not solo_liberi:
                r = rivali.get(c["cer_attuale"])
                if r is None:
                    continue
                passiva = all(x <= 0.005 for cc in CATS for kk in ("immissione", "prelievo") for x in r["listino"][cc][kk])
                deb = max(0.85 if passiva else 0.0, 0.65 * (1 - r["fiducia"]) + 0.35 * (1 - r["reputazione_sociale"]))
                if not passiva and deb < 0.30:                           # si ruba solo a CER passive o deboli
                    continue
                best = None
                for b in k["bonus_poach"]:
                    b = min(b, bonus_max)
                    npv = _sig(-0.4 + 1.4 * deb + 0.04 * b) * (marg - b * rate - 10.0)
                    if best is None or npv > best[0]:
                        best = (npv, b)
                if best and best[0] > 2.0:
                    poach.append((best[0] / (best[1] + 12.0), best[1], c))
        liberi.sort(key=lambda x: -x[0])
        poach.sort(key=lambda x: -x[0])
        slot_p = 0 if solo_liberi else max(4, min(13, int(round(min(10, max(6, n / 2))))))
        min_liberi = math.ceil(k["quota_liberi"] * n)
        scelti, speso = [], 0.0
        for d, b, c in liberi[:min_liberi]:
            if speso + max(4.0, b - 14.0) > budget:
                break
            scelti.append((c, b)); speso += max(4.0, b - 14.0)
        np_ = 0
        resto = [(d, b, c, False) for d, b, c in liberi[min_liberi:]] + [(d, b, c, True) for d, b, c in poach]
        resto.sort(key=lambda x: -x[0])
        for d, b, c, isp in resto:
            if len(scelti) >= n:
                break
            if isp and np_ >= slot_p:
                continue
            costo = b if isp else max(4.0, b - 14.0)
            if speso + costo > budget:
                continue
            scelti.append((c, b)); speso += costo; np_ += isp
        return [{"candidate_id": c["id"], "bonus_eur": round(b, 1)} for c, b in scelti]

    # ------------------------------------------------------------------ campagne
    def campagne(self, ctx: Contesto, prog: float, cassa: float) -> list:
        k = self.k
        if k.get("abl_senza_campagne"):
            return []
        for e in ctx.obs["cer"]["last_tick"].get("campagne", []):        # bid shading sull'esito del turno precedente
            b = self.mem["bid"].get(e["tipo"], k["puntata0"])
            if e["contatti_effettivi"] < 0.8 * e["chiesti"] and sum(1 for c in ctx.obs["market"]["candidates"] if c["type"] == e["tipo"]) > 4:
                b = min(b * 1.18, k["puntata_max"])
            elif e["contatti_effettivi"] >= 0.8 * e["chiesti"]:
                b = max(b * 0.90, k["puntata_min"])
            self.mem["bid"][e["tipo"]] = b
        if prog >= k["prog_fine"] or cassa < 450:
            return []
        decay = max(0.25, min(1.0, (k["prog_fine"] - prog) / 0.55))
        budget = max(75.0, min(260.0, max(90.0, 0.14 * (cassa - 350.0)) * decay))
        if cassa < 1100:
            budget = min(budget, 115.0)
        pool = {}
        for c in ctx.obs["market"]["candidates"]:
            pool[c["type"]] = pool.get(c["type"], 0) + 1
        lim = ctx.obs["limits"]
        voci = []
        for tp in TIPI:
            if ctx.t >= 3 and pool.get(tp, 0) == 0:
                continue
            d = ctx.cal["membri"][tp]
            npv = ctx.valore(tp, CAT_DI[tp], d["kwp_medio"], sum(d["prelievo_orario_kwh"]) * 365) + (d["kwp_medio"] * 18.0 + sum(d["prelievo_orario_kwh"]) * 365 * 0.012) * 0.72 - 20.0
            if npv <= 15:
                continue
            pi = min(max(self.mem["bid"].get(tp, k["puntata0"]), lim["puntata_min_eur"]), lim["puntata_max_eur"], k["puntata_max"])
            v = npv * 0.16 * _sig(0.8)
            if v / pi <= 1.25:
                continue
            kcap = 12 if (ctx.t >= 3 and pool.get(tp, 0) <= 4) else min(45, lim["max_contatti"])
            voci.append((v / pi, tp, v, pi, kcap))
        voci.sort(reverse=True)
        voci = voci[: k["campagne_max_tipi"]]
        if not voci:
            return []
        lo, hi = 1.10, max(x[0] for x in voci) + 1.0                     # water-filling concavo: bisezione sul moltiplicatore
        for _ in range(18):
            nu = (lo + hi) / 2
            spesa = sum(min(kc, max(0.0, K0[tp] * (v / (nu * pi) - 1))) * pi for _, tp, v, pi, kc in voci)
            if spesa > budget:
                lo = nu
            else:
                hi = nu
        out = []
        for _, tp, v, pi, kc in voci:
            kk = int(min(kc, max(0.0, K0[tp] * (v / (hi * pi) - 1))))
            if kk >= k["contatti_min"]:
                out.append({"tipo": tp, "contatti": kk, "puntata_eur": round(pi, 2)})
        return out

    # ------------------------------------------------------------------ sociale
    def sociale(self, ctx: Contesto, prog: float, cassa_disp: float, premi_attesi: float) -> float:
        k = self.k
        t, n = ctx.t, ctx.n_ticks
        inc, soc_ytd = ctx.inc_ytd, ctx.ytd["sociale"]
        media = inc / max(t, 1)
        rem = n - 1 - t
        proj = inc + (media * rem * 1.10 if rem <= 2 else media * 0.5)
        minimo = max(0.0, k["soc_min"] * proj - soc_ytd)
        if k.get("abl_sociale_minimo"):
            return minimo
        if ctx.cassa < 250 or cassa_disp <= 320:
            return minimo
        if t in (1, 2) and ctx.cassa > 1500:
            tgt = k["soc_burst"][t - 1]
            return max(minimo, min(tgt - soc_ytd, 260.0, ctx.cassa - 1400.0))
        if rem <= 2:
            ris, quota, tetto = k["soc_fine"][2 - rem]
            surplus = max(0.0, ctx.cassa - ris)
            des = max(minimo, 0.26 * inc - soc_ytd, surplus * quota)
            tetto_a = max(minimo, k["soc_tetto_annuo"] * inc - soc_ytd)
            return max(minimo, min(des, tetto_a, max(minimo, surplus * tetto)))
        quota = _lerp(k["soc_a"], k["soc_b"], (prog - 0.12) / 0.72)
        des = max(minimo, quota * inc - soc_ytd)
        ris = 1200.0 if cassa_disp < 2800 else 1600.0
        f = 0.28 if prog < 0.50 else 0.36
        tetto_cassa = max(minimo, max(0.0, cassa_disp - ris) * f)
        tetto_turno = minimo + max(500.0, 0.35 * premi_attesi + 350.0)
        return max(minimo, min(des, tetto_cassa, tetto_turno))

    # ------------------------------------------------------------------ decisione
    def decidi(self, obs: dict) -> dict:
        ctx = Contesto(obs, self.mem)
        prog = ctx.t / max(ctx.n_ticks, 1)
        margine_fido = ctx.cassa + ctx.fido
        emergenza = margine_fido < max(1500.0, 0.25 * ctx.fido) or ctx.cassa < -2500
        lst, premi, fissi = self.listino(ctx, prog, emergenza)
        lim = obs["limits"]
        lst = {c: {kk: [round(max(0.0, min(lim["listino_max_eur_kwh"], x)), 4) for x in lst[c][kk]] for kk in lst[c]} for c in CATS}
        perm = self.permanenza(ctx, emergenza)
        camp = self.campagne(ctx, prog, ctx.cassa)
        spesa_camp = sum(c["contatti"] * c["puntata_eur"] for c in camp)
        off = self.offerte(ctx, prog, margine_fido, spesa_camp)
        buffer = min(2500.0, 0.16 * premi)
        cassa_disp = ctx.cassa - spesa_camp - buffer
        soc = self.sociale(ctx, prog, cassa_disp, premi)
        soc = max(0.0, min(soc, max(0.0, ctx.cassa + ctx.fido - spesa_camp - sum(o["bonus_eur"] for o in off))))
        return {"listino": lst, "permanenza": {kk: round(min(lim["permanenza_max_eur_mese"], v), 3) for kk, v in perm.items()},
                "offerte": off, "campagne": camp, "sociale_eur": round(soc, 2)}
