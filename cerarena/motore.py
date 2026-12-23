"""Motore della manche: nove CER nello stesso mondo, un turno alla volta.

Ogni CER è uno stato indipendente che riceve solo la sua osservazione (stesso formato del
protocollo, più la chiave `sintesi_energia` al posto delle serie orarie dei membri) e risponde
con una decisione. L'energia si calcola per CER su vettori orari aggregati per categoria, non
per singolo membro: è ciò che rende possibili migliaia di mondi.
"""
from __future__ import annotations

import copy
import math
import random
from dataclasses import dataclass, field

from cerarena.mondo import GIORNI_TURNO, N_TURNI, Mondo, calibrazione, data, turni
from cerarena.parametri import BASE, CATEGORIA, FASCE, LIMITI, TIPI, Parametri

CAPITALE = 2500.0
N_CER = 9
PERMANENZA_MIN_GIORNI = 30
FASCIA_ORA = [h // 4 for h in range(24)]


@dataclass
class Membro:
    id: str
    tipo: str
    cat: str
    kwp: float
    bat: float
    scala: float
    q: float
    since: int
    libero_dal: int
    cer: int = -1
    sat: float = 0.6
    mesi: float = 0.0


@dataclass
class Cer:
    idx: int
    id: str
    cassa: float = CAPITALE
    listino: dict = field(default_factory=lambda: {c: {"immissione": [0.0] * 6, "prelievo": [0.0] * 6} for c in ("non_impresa", "impresa")})
    perm: dict = field(default_factory=lambda: {"non_impresa_eur_mese": 0.0, "impresa_eur_mese": 0.0})
    membri: dict = field(default_factory=dict)
    fid: float = 0.5
    rep: float = 0.0
    rate: list = field(default_factory=list)          # [importo_rata, rate_rimaste]
    mese: dict = field(default_factory=dict)          # mese -> accumulatori
    ytd: dict = field(default_factory=lambda: {"incentivo": 0.0, "potenziale": 0.0, "sociale": 0.0, "condivisa": 0.0, "immessa": 0.0,
                                                "pagato_imprese": 0.0, "premi": 0.0, "perm": 0.0, "gestione": 0.0, "campagne": 0.0, "bonus": 0.0})
    last: dict = field(default_factory=dict)
    sat_mesi: float = 0.0
    mesi_tot: float = 0.0
    eliminata: bool = False
    pagato_minimo: bool = False
    storia: list = field(default_factory=list)        # un record per turno, per grafici e audit
    mensili: dict = field(default_factory=dict)


class Arena:
    def __init__(self, seed: int, par: Parametri = BASE, permanenza_min: int = PERMANENZA_MIN_GIORNI, n_cer: int = N_CER, scala_mercato: float = 1.0):
        self.seed, self.par, self.perm_min = seed, par, permanenza_min
        self.scala_mercato = scala_mercato
        self.mondo = Mondo.genera(seed)
        self.rng = random.Random(f"arena-{seed}-{par.nome}")
        self.cal = calibrazione()
        self.cers = [Cer(i, f"cer_{i:02d}") for i in range(n_cer)]
        self.tick = 0
        self._id = 1000
        self.membri_tot: dict[str, Membro] = {}
        self.pool: list[Membro] = []                   # candidati liberi del turno
        self._pre_ref = {}
        self._prepara_riferimenti()
        COMPOSIZIONE = [("famiglia_consumatrice", 36, None), ("famiglia_prosumer", 9, None), ("pmi_consumatrice", 6, None),
                        ("produttore_immissione_totale", 2, "non_impresa"), ("produttore_immissione_totale", 2, "impresa"),
                        ("pmi_prosumer", 3, None), ("piccola_industria", 2, None)]
        for c in self.cers:
            for tp, k, cat in COMPOSIZIONE:
                for j in range(k):
                    m = self._crea_membro(tp, self.rng, 0, cat, j)
                    m.libero_dal = self.perm_min
                    self.membri_tot[m.id] = m
                    self._assegna(m, c)
        self._ricalcola_aggregati()
        self._genera_pool()
        self.decisioni_prec: dict[int, dict] = {}

    # ------------------------------------------------------------------ popolazione
    def _prepara_riferimenti(self):
        m = self.cal["membri"]
        sole_medio = [sum(self.cal["mondo"]["sole_forma_oraria_mensile"][mm][h] for mm in range(12)) / 12 for h in range(24)]
        self.ref = {}
        for tp in TIPI:
            d = m[tp]
            pre = [0.0] * 6
            imm = [0.0] * 6
            for h in range(24):
                pre[FASCIA_ORA[h]] += d["prelievo_orario_kwh"][h] * GIORNI_TURNO
                imm[FASCIA_ORA[h]] += d["kwp_medio"] * d["eta_impianto"] * sole_medio[h] * GIORNI_TURNO
            self.ref[tp] = {"pre": pre, "imm": imm}
            # beneficio di riferimento: listino piatto 0,04 €/kWh su immissione e prelievo + permanenza 0,5 €/mese
            self.ref[tp]["b0"] = max(0.5, 0.04 * (sum(pre) + sum(imm)) + 0.25)

    def _crea_membro(self, tipo: str, rng, giorno: int, cat: str | None = None, indice: int = 0) -> Membro:
        cat = cat or CATEGORIA[tipo] or ("impresa" if rng.random() < 0.5 else "non_impresa")
        if tipo == "produttore_immissione_totale":
            kwp = min(120.0, max(10.0, math.exp(rng.gauss(math.log(22.0), 0.8))))
        elif tipo == "piccola_industria":
            kwp = 0.0 if indice % 2 == 0 else rng.uniform(100.0, 160.0)
        elif tipo == "pmi_prosumer":
            kwp = max(15.0, rng.gauss(37.0, 10.0))
        elif tipo == "famiglia_prosumer":
            kwp = max(2.0, rng.gauss(4.5, 0.9))
        else:
            kwp = 0.0
        bat = max(0.0, rng.gauss(2.5, 1.5)) if (tipo in ("famiglia_prosumer", "pmi_prosumer", "produttore_immissione_totale") and rng.random() < 0.5) else 0.0
        scala = math.exp(rng.gauss(0, 0.3))
        q = 0.0 if tipo == "produttore_immissione_totale" else max(0.0, min(0.4, rng.gauss(self.par.quota_spostabile, 0.05)))
        self._id += 1
        return Membro(f"p{self._id}", tipo, cat, kwp, bat, scala, q, giorno, giorno)

    def _tipo_estratto(self, rng):
        quote = [self.cal["membri"][t]["quota_iniziale"] for t in TIPI]
        return rng.choices(TIPI, weights=quote)[0]

    def _nuovo_membro(self, cer: Cer | None, rng, giorno: int = 0):
        rng = rng or self.rng
        m = self._crea_membro(self._tipo_estratto(rng), rng, giorno)
        m.libero_dal = giorno + self.perm_min
        self.membri_tot[m.id] = m
        if cer is not None:
            self._assegna(m, cer)
        return m

    def _assegna(self, m: Membro, cer: Cer, giorno: int | None = None):
        if m.cer >= 0:
            self.cers[m.cer].membri.pop(m.id, None)
        m.cer = cer.idx
        cer.membri[m.id] = m
        if giorno is not None:
            m.since = giorno
            m.libero_dal = giorno + self.perm_min

    def _genera_pool(self):
        """Candidati liberi del turno: arrivi nuovi per tipo, contattabili con una campagna."""
        self.pool = []
        for tp, n in zip(TIPI, self.par.pool_per_tipo):
            k = self.scala_mercato * self.par.pool_scala * (1.0 if tp.startswith('famiglia') else self.par.pool_pesante)
            for _ in range(max(0, int(self.rng.gauss(n * k, n * k * 0.2)))):
                m = self._crea_membro(tp, self.rng, 0)
                m.libero_dal = 0
                self.pool.append(m)

    def _ricalcola_aggregati(self):
        for c in self.cers:
            c.agg = _agg_vuoto()
            for m in c.membri.values():
                _agg_somma(c.agg, m, self.cal, +1)

    # ------------------------------------------------------------------ osservazione
    def _comune(self):
        """Parti dell'osservazione identiche per tutte le CER nello stesso turno: si costruiscono una volta."""
        if getattr(self, "_comune_tick", None) == self.tick:
            return self._comune_dati
        t = self.tick
        d0, n = turni()[t]
        riv = random.Random(f"prev-{self.seed}-{t}")
        prev = self.mondo.previsione(t, riv)
        mercato = [{"id": o.id, "members": int(round(len(o.membri) / 5.0) * 5), "fiducia": round(o.fid + riv.gauss(0, 0.01), 3),
                    "reputazione_sociale": round(o.rep + riv.gauss(0, 0.005), 3),
                    "listino": copy.deepcopy(o.listino), "permanenza": dict(o.perm)} for o in self.cers]
        cands = [(None, _cand(m, None, d0, self.cal)) for m in self.pool]
        for o in self.cers:
            for m in o.membri.values():
                if m.libero_dal <= d0 + n:
                    cands.append((o.idx, _cand(m, o.id, d0, self.cal)))
        self._comune_tick, self._comune_dati = t, (d0, n, prev, mercato, cands)
        return self._comune_dati

    def osservazione(self, i: int) -> dict:
        c = self.cers[i]
        t = self.tick
        d0, n, prev, mercato, tutti = self._comune()
        cands = [d for idx, d in tutti if idx != i]
        ytd = c.ytd
        lt = c.last or {"entrati": [], "usciti": [], "offerte": [], "campagne": [], "movimenti_cents": {}, "errori": []}
        return {
            "match_id": f"sim-{self.seed}", "tick": t, "n_ticks": N_TURNI,
            "tick_start": data(d0).isoformat() + "T00:00", "tick_end": data(d0 + n - 1).isoformat() + "T23:00",
            "cer": {"id": c.id, "cash_cents": int(round(c.cassa * 100)) if c.cassa > 0 else 0, "debt_cents": int(round(-c.cassa * 100)) if c.cassa < 0 else 0,
                    "missed_ticks": 0, "listino": copy.deepcopy(c.listino), "permanenza": dict(c.perm),
                    "members": [{"id": m.id, "type": m.tipo, "category": m.cat, "kwp": round(m.kwp, 1), "battery_kwh": round(m.bat, 1),
                                 "since": data(m.since).isoformat()} for m in c.membri.values()],
                    "year_to_date": {"incentivo_maturato": round(ytd["incentivo"], 2), "incentivo_potenziale": round(ytd["potenziale"], 2),
                                     "pagato_imprese": round(ytd["pagato_imprese"], 2), "sociale": round(ytd["sociale"], 2),
                                     "energia_condivisa_kwh": round(ytd["condivisa"], 1), "energia_immessa_kwh": round(ytd["immessa"], 1)},
                    "last_tick": lt, "sintesi_energia": c.last.get("sintesi", {})},
            "market": {"cers": mercato, "candidates": cands},
            "forecast": prev,
            "limits": dict(LIMITI, **({"permanenza_minima_giorni": self.perm_min})),
        }

    # ------------------------------------------------------------------ turno
    def passo(self, decisioni: dict[int, dict]) -> None:
        t = self.tick
        d0, n = turni()[t]
        mov = {c.idx: {} for c in self.cers}
        esiti = {c.idx: {"entrati": [], "usciti": [], "offerte": [], "campagne": [], "errori": []} for c in self.cers}
        norm = {}
        for c in self.cers:
            dec = decisioni.get(c.idx)
            if dec is not None:
                dec = _normalizza(dec, c)
                self.decisioni_prec[c.idx] = dec
                c.listino, c.perm = dec["listino"], dec["permanenza"]
            else:
                dec = {"offerte": [], "campagne": [], "sociale_eur": 0.0}
            norm[c.idx] = dec
            # sociale e campagne si pagano subito
            soc = min(dec["sociale_eur"], max(0.0, c.cassa + LIMITI["fido_eur"]))
            if soc > 0:
                c.cassa -= soc
                c.ytd["sociale"] += soc
                mov[c.idx]["sociale"] = -soc
            dec["_soc"] = soc
        self._campagne(norm, mov, esiti, d0)
        self._mercato(norm, mov, esiti, d0, n)
        self._energia_e_denaro(mov, d0, n, esiti)
        self._dinamiche(norm)
        for c in self.cers:
            c.last = dict(esiti[c.idx], movimenti_cents={k: int(round(v * 100)) for k, v in mov[c.idx].items()}, sintesi=c.last.get("sintesi_tmp", {}))
            c.storia.append({"tick": t, "membri": len(c.membri), "cassa": round(c.cassa, 2), "fid": round(c.fid, 3), "rep": round(c.rep, 3),
                             "inc": round(c.ytd["incentivo"], 2), "sociale": round(c.ytd["sociale"], 2), "cond": round(c.ytd["condivisa"], 1),
                             "entrati": len(esiti[c.idx]["entrati"]), "usciti": len(esiti[c.idx]["usciti"])})
        self.tick += 1
        if self.tick < N_TURNI:
            self._ricalcola_aggregati()
            self._genera_pool()
        else:
            self._chiusura_anno()

    # --- campagne: asta per tipo sul pool dei candidati liberi
    def _campagne(self, decisioni, mov, esiti, d0):
        self.contattati = {}   # id candidato -> lista di cer che l'ha raggiunto
        for tp in TIPI:
            richieste = []
            for c in self.cers:
                for cp in (decisioni.get(c.idx) or {}).get("campagne", []):
                    if cp.get("tipo") == tp:
                        richieste.append((cp["puntata_eur"], c.idx, int(cp["contatti"])))
            if not richieste:
                continue
            disponibili = [m for m in self.pool if m.tipo == tp]
            self.rng.shuffle(disponibili)
            cursore = 0
            for puntata, ci, chiesti in sorted(richieste, reverse=True):
                # più la puntata è bassa rispetto al massimo, meno contatti si ottengono
                resa = min(1.0, 0.25 + 0.75 * (puntata - LIMITI["puntata_min_eur"]) / max(LIMITI["puntata_max_eur"] - LIMITI["puntata_min_eur"], 1e-9) * 1.3)
                eff = min(int(chiesti * resa), len(disponibili) - cursore)
                c = self.cers[ci]
                costo = eff * puntata
                if costo > c.cassa + LIMITI["fido_eur"]:
                    eff = max(0, int((c.cassa + LIMITI["fido_eur"]) // puntata))
                    costo = eff * puntata
                mostrati = [m for m in disponibili[cursore:cursore + eff] if self.rng.random() < 0.85]
                # i contatti sono condivisi: lo stesso candidato può essere raggiunto da più CER (non lo si consuma)
                for m in mostrati:
                    self.contattati.setdefault(m.id, []).append(ci)
                cursore = min(len(disponibili), cursore + eff // 3)
                c.cassa -= costo
                c.ytd["campagne"] += costo
                mov[ci]["campagna"] = mov[ci].get("campagna", 0.0) - costo
                esiti[ci]["campagne"].append({"tipo": tp, "chiesti": chiesti, "contatti_effettivi": eff, "mostrati": len(mostrati), "costo_eur": round(costo, 2), "ridotta": False})

    # --- scelta dei membri: ingressi, poaching, uscite
    def _utilita(self, c: Cer, m: Membro, bonus: float, noise: float, stima: bool = True) -> float:
        p = self.par
        ref = self.ref[m.tipo]
        L = c.listino[m.cat]
        b = sum(ref["pre"][f] * L["prelievo"][f] + ref["imm"][f] * L["immissione"][f] for f in range(6)) * m.scala
        b += c.perm[m.cat + "_eur_mese"] * 0.5
        bn = b / (ref["b0"] * m.scala)
        u = p.peso_beneficio * bn + p.peso_fiducia * c.fid + p.peso_reputazione * c.rep + p.peso_bonus * math.log1p(bonus / 20.0) + noise
        return u

    def _mercato(self, decisioni, mov, esiti, d0, n):
        p, rng = self.par, self.rng
        offerte = {}                   # candidate_id -> [(cer, bonus)]
        for c in self.cers:
            for of in (decisioni.get(c.idx) or {}).get("offerte", [])[: LIMITI["max_offerte"]]:
                offerte.setdefault(of["candidate_id"], []).append((c.idx, of["bonus_eur"]))
        fine = d0 + n
        nuovi = []                      # (membro, cer destinazione, da_cer, bonus)
        # candidati liberi dal pool
        for m in self.pool:
            visibili = {ci for ci in self.contattati.get(m.id, [])}
            visibili |= {ci for ci, _ in offerte.get(m.id, [])}
            if rng.random() < p.arrivi_organici:
                visibili.add(rng.randrange(len(self.cers)))
            if not visibili:
                continue
            vis = sorted(visibili, key=lambda x: -sum(b for ci, b in offerte.get(m.id, []) if ci == x))[:3]
            scelta = self._scegli(m, vis, offerte.get(m.id, []))
            if scelta is not None:
                nuovi.append((m, scelta[0], None, scelta[1]))
        # membri di altre CER (poaching): confrontano la propria CER con altre due a caso e con chi li ha cercati
        for c in self.cers:
            for m in list(c.membri.values()):
                if m.libero_dal > d0 + n:
                    continue
                if m.id in offerte or rng.random() < min(0.9, p.prob_confronto * self.cal["volatilita_tipo"][m.tipo]):
                    altre = {ci for ci, _ in offerte.get(m.id, [])}
                    while len(altre) < 2:
                        x = rng.randrange(len(self.cers))
                        if x != c.idx:
                            altre.add(x)
                    sc = self._scegli(m, sorted(altre)[:3], offerte.get(m.id, []), attuale=c)
                    if sc is not None and sc[0] != c.idx:
                        nuovi.append((m, sc[0], c.idx, sc[1]))
        # esecuzione, una sola mossa per membro
        visti = set()
        for m, dest, da, bonus in nuovi:
            if m.id in visti:
                continue
            visti.add(m.id)
            cd = self.cers[dest]
            self.membri_tot[m.id] = m
            self._assegna(m, cd, d0 + n - 1)
            cd.cassa += 20.0
            mov[dest]["quota_ingresso"] = mov[dest].get("quota_ingresso", 0.0) + 20.0
            esiti[dest]["entrati"].append({"id": m.id, "da": self.cers[da].id if da is not None else None, "bonus_eur": bonus})
            if da is not None:
                esiti[da]["usciti"].append({"id": m.id, "verso": cd.id, "motivo": "offerta_migliore"})
            if bonus > 0:
                cd.rate.append([bonus / 3.0, 3])
                cd.ytd["bonus"] += bonus
            for ci, b in offerte.get(m.id, []):
                if ci == dest:
                    esiti[ci]["offerte"].append({"candidate_id": m.id, "esito": "accettata"})
        for cid_, lst in offerte.items():
            for ci, b in lst:
                if not any(o["candidate_id"] == cid_ for o in esiti[ci]["offerte"]):
                    esiti[ci]["offerte"].append({"candidate_id": cid_, "esito": "rifiutata"})
        # uscite per trasloco e insoddisfazione
        for c in self.cers:
            for m in list(c.membri.values()):
                if m.libero_dal > d0 + n:
                    continue
                hazard_ins = p.insoddisfazione * max(0.0, 0.5 - m.sat) * 2
                if rng.random() < p.trasloco:
                    mot = "trasloco"
                elif rng.random() < hazard_ins:
                    mot = "insoddisfazione"
                else:
                    continue
                c.membri.pop(m.id)
                m.cer = -1
                esiti[c.idx]["usciti"].append({"id": m.id, "verso": None, "motivo": mot})

    def _scegli(self, m, visibili, offerte_m, attuale=None):
        p, rng = self.par, self.rng
        migliori = None
        for ci in visibili:
            c = self.cers[ci]
            if c.eliminata:
                continue
            bonus = max([b for x, b in offerte_m if x == ci], default=0.0)
            u = self._utilita(c, m, bonus, rng.gauss(0, p.rumore_scelta))
            if migliori is None or u > migliori[2]:
                migliori = (ci, bonus, u)
        if migliori is None:
            return None
        soglia = p.soglia_ingresso + (0.0 if m.tipo.startswith('famiglia') else p.soglia_pesante)
        if attuale is not None:
            u_att = self._utilita(attuale, m, 0.0, 0.0)
            soglia = max(soglia, u_att + p.margine_cambio)
        return (migliori[0], migliori[1]) if migliori[2] > soglia else None

    # --- energia, incentivi, flussi di cassa
    def _energia_e_denaro(self, mov, d0, n, esiti):
        eco = self.cal["economia"]
        mesi_chiusi = set()
        for g in range(d0, d0 + n):
            if data(g + 1).month != data(g).month or g == 364:
                mesi_chiusi.add(data(g).month - 1)
        for c in self.cers:
            tot = {"imm": 0.0, "pre": 0.0, "cond": 0.0}
            fasce = {"imm": [0.0] * 6, "pre": [0.0] * 6, "cond": [0.0] * 6}
            for g in range(d0, d0 + n):
                mm = data(g).month - 1
                acc = c.mese.setdefault(mm, {"inc": 0.0, "premio_ni": 0.0, "premio_i": 0.0, "pot": 0.0, "cond": 0.0})
                res = _giorno(c, self.mondo, g, self.par, self.cal)
                mt = c.mensili.setdefault(mm, {"imm": 0.0, "pre": 0.0, "cond": 0.0, "membri": 0.0, "giorni": 0})
                mt["imm"] += res["imm"]; mt["pre"] += res["pre"]; mt["cond"] += res["cond"]; mt["membri"] += len(c.membri); mt["giorni"] += 1
                prezzo = sum(self.mondo.prezzo[g]) / 24.0
                tar = min(eco["tariffa_tetto_eur_kwh"], eco["tariffa_tetto_eur_kwh"] - eco["tariffa_pendenza_eur_kwh_per_eur_mwh"] * max(0.0, prezzo - eco["tariffa_prezzo_soglia_eur_mwh"]))
                tar = max(0.05, tar)
                acc["inc"] += tar * res["cond"]
                acc["pot"] += tar * res["imm"]
                acc["cond"] += res["cond"]
                acc["premio_ni"] += res["premio_ni"]
                acc["premio_i"] += res["premio_i"]
                for k in tot:
                    tot[k] += res[k]
                for f in range(6):
                    fasce["imm"][f] += res["f_imm"][f]
                    fasce["pre"][f] += res["f_pre"][f]
                    fasce["cond"][f] += res["f_cond"][f]
                c.ytd["incentivo"] += tar * res["cond"]
                c.ytd["potenziale"] += tar * res["imm"]
                c.ytd["condivisa"] += res["cond"]
                c.ytd["immessa"] += res["imm"]
            c.last["sintesi_tmp"] = {"immessa_kwh": round(tot["imm"], 1), "prelevata_kwh": round(tot["pre"], 1), "condivisa_kwh": round(tot["cond"], 1),
                                    "per_fascia": {k: [round(x, 1) for x in v] for k, v in fasce.items()}}
            for mm in sorted(mesi_chiusi):
                acc = c.mese.pop(mm, None)
                if acc is None:
                    continue
                nm = len(c.membri)
                acconto = eco["acconto_quota"] * acc["inc"]
                premio = acc["premio_ni"] + acc["premio_i"]
                perm = (c.perm["non_impresa_eur_mese"] * sum(1 for x in c.membri.values() if x.cat == "non_impresa")
                        + c.perm["impresa_eur_mese"] * sum(1 for x in c.membri.values() if x.cat == "impresa"))
                gest = eco["gestione_fissa_mese_eur"] + eco["gestione_membro_anno_eur"] / 12.0 * nm
                rata = 0.0
                for r in c.rate:
                    if r[1] > 0:
                        rata += r[0]
                        r[1] -= 1
                c.rate = [r for r in c.rate if r[1] > 0]
                flusso = {"acconto": acconto, "premio": -premio, "permanenza": -perm, "gestione": -gest, "rata_bonus": -rata}
                for k, v in flusso.items():
                    mov[c.idx][k] = mov[c.idx].get(k, 0.0) + v
                    c.cassa += v
                c.ytd["premi"] += premio
                c.ytd["perm"] += perm
                c.ytd["gestione"] += gest
                c.ytd["pagato_imprese"] += acc["premio_i"]
                if c.cassa < -LIMITI["fido_eur"] * 1.0:
                    c.cassa -= 0.0
                if c.cassa < 0:
                    c.cassa += c.cassa * 0.01  # interesse sul debito (ipotesi: 1% a mese)

    def _dinamiche(self, decisioni):
        p = self.par
        for c in self.cers:
            vecchio = self.decisioni_prec.get(c.idx)
            # fiducia: sale piano, scende se si taglia il listino o si manca un pagamento
            medio = lambda L: sum(sum(L[cat]["immissione"]) + sum(L[cat]["prelievo"]) for cat in L) / 24.0
            att = medio(c.listino)
            prec = getattr(c, "_listino_prec", att)
            taglio = max(0.0, (prec - att) / prec) if prec > 1e-6 else 0.0
            c._listino_prec = att
            insolvente = c.cassa < -LIMITI["fido_eur"]
            c.fid = max(0.0, min(1.0, c.fid + p.fid_salita * (1 - c.fid) - p.fid_taglio * taglio - (0.15 if insolvente else 0.0)))
            inc_tick = max(c.ytd["incentivo"] - getattr(c, "_inc_prec", 0.0), 1e-6)
            soc_tick = (decisioni.get(c.idx) or {}).get("_soc", 0.0)
            c._inc_prec = c.ytd["incentivo"]
            c.rep = (1 - p.rep_ema) * c.rep + p.rep_ema * min(1.0, soc_tick / inc_tick)
            # soddisfazione dei membri e permanenza in mesi
            for m in c.membri.values():
                u = self._utilita(c, m, 0.0, 0.0)
                m.sat = 0.7 * m.sat + 0.3 / (1 + math.exp(-2.5 * (u - 1.2)))
                m.mesi += 0.5
            if c.membri:
                c.sat_mesi += sum(m.sat for m in c.membri.values()) * 0.5
                c.mesi_tot += len(c.membri) * 0.5

    def _chiusura_anno(self):
        """Conguaglio: saldo del 20% dell'incentivo, sociale minimo e restituzioni."""
        p = self.par
        for c in self.cers:
            inc = c.ytd["incentivo"]
            c.cassa += 0.2 * inc
            minimo = p.quota_sociale_min * inc
            if c.ytd["sociale"] < minimo:
                manca = minimo - c.ytd["sociale"]
                c.cassa -= manca * p.penale_sociale     # penalizzazione: si paga il doppio di ciò che manca
                c.ytd["sociale"] += manca               # il minimo legale conta come versato
            if c.ytd["immessa"] > 0 and c.ytd["condivisa"] / c.ytd["immessa"] > p.soglia_condivisione:
                dovuto = 0.1 * inc
                c.cassa -= dovuto
            tetto = p.tetto_imprese_quota * inc
            if c.ytd["pagato_imprese"] > tetto:
                c.cassa -= 2 * (c.ytd["pagato_imprese"] - tetto)

    # ------------------------------------------------------------------ risultati
    def indicatori(self, i: int) -> dict:
        c = self.cers[i]
        n = len(c.membri)
        margine = (c.ytd["incentivo"] - c.ytd["premi"] - c.ytd["perm"]) / max(n, 1) - self.cal["economia"]["gestione_membro_anno_eur"]
        residuo = max(0.0, margine) * n * self.par.residuo_quota
        eco = c.cassa + residuo   # una cassa negativa è già il debito
        sat = c.sat_mesi / c.mesi_tot if c.mesi_tot else 0.0
        return {"economico": eco, "sociale": c.ytd["sociale"], "incentivo": c.ytd["incentivo"], "soddisfazione": sat,
                "insolvente": c.cassa < -LIMITI["fido_eur"], "membri": n, "cassa": c.cassa}


def _cand(m: Membro, cer_attuale, d0, cal):
    ref = cal["membri"][m.tipo]
    return {"id": m.id, "type": m.tipo, "category": m.cat, "kwp": round(m.kwp, 1), "battery_kwh": round(m.bat, 1),
            "consumo_annuo_stimato_kwh": round(sum(ref["prelievo_orario_kwh"]) * 365 * m.scala),
            "quota_spostabile_stimata": round(m.q, 3), "cer_attuale": cer_attuale, "libero_dal": data(max(m.libero_dal, 0)).isoformat(), "nota": ""}


def _agg_vuoto():
    return {"L": {c: [0.0] * 24 for c in ("non_impresa", "impresa")}, "Lq": {c: [0.0] * 24 for c in ("non_impresa", "impresa")},
            "KP": {"non_impresa": 0.0, "impresa": 0.0}, "BAT": {"non_impresa": 0.0, "impresa": 0.0}}


def _agg_somma(agg, m: Membro, cal, segno):
    d = cal["membri"][m.tipo]
    for h in range(24):
        v = d["prelievo_orario_kwh"][h] * m.scala * segno
        agg["L"][m.cat][h] += v
        agg["Lq"][m.cat][h] += v * m.q
    agg["KP"][m.cat] += m.kwp * d["eta_impianto"] * segno
    agg["BAT"][m.cat] += m.bat * segno


def _giorno(c: Cer, mondo: Mondo, g: int, par: Parametri, cal: dict) -> dict:
    """Energia e premi di un giorno per una CER (aggregati per categoria)."""
    sol = mondo.sole[g]
    cons = mondo.consumo[g] * cal["stagionalita_consumo"][data(g).month - 1]
    imm_c, pre_c = {}, {}
    for cat in ("non_impresa", "impresa"):
        L = c.agg["L"][cat]
        Lq = c.agg["Lq"][cat]
        prem = c.listino[cat]["prelievo"]
        Q = sum(Lq)
        nuova = [L[h] - Lq[h] for h in range(24)]
        if Q > 1e-9:
            peso = []
            for f in range(6):
                lf = sum(Lq[h] for h in range(4 * f, 4 * f + 4))
                peso.append(lf / Q * math.exp(prem[f] / par.tau_flex))
            s = sum(peso)
            for f in range(6):
                lf = sum(Lq[h] for h in range(4 * f, 4 * f + 4))
                dest = Q * peso[f] / s
                for h in range(4 * f, 4 * f + 4):
                    nuova[h] += dest * (Lq[h] / lf if lf > 1e-12 else 0.25)
        pre_c[cat] = [x * cons for x in nuova]
        imm = [c.agg["KP"][cat] * sol[h] for h in range(24)]
        # batterie: se l'immissione serale paga più di quella centrale, parte della produzione si sposta alla sera
        bat = c.agg["BAT"][cat]
        if bat > 0:
            li = c.listino[cat]["immissione"]
            delta = (li[4] + li[5]) / 2 - (li[2] + li[3]) / 2
            w = math.tanh(max(0.0, delta) / par.tau_flex)
            centrale = sum(imm[8:16])
            E = min(bat * 0.9 * w, 0.5 * centrale)
            if E > 0 and centrale > 0:
                for h in range(8, 16):
                    imm[h] -= E * imm[h] / centrale
                for h in range(16, 24):
                    imm[h] += E / 8.0
        imm_c[cat] = imm
    res = {"imm": 0.0, "pre": 0.0, "cond": 0.0, "premio_ni": 0.0, "premio_i": 0.0, "f_imm": [0.0] * 6, "f_pre": [0.0] * 6, "f_cond": [0.0] * 6}
    for h in range(24):
        i_tot = imm_c["non_impresa"][h] + imm_c["impresa"][h]
        p_tot = pre_c["non_impresa"][h] + pre_c["impresa"][h]
        cond = min(i_tot, p_tot)
        f = h // 4
        res["imm"] += i_tot
        res["pre"] += p_tot
        res["cond"] += cond
        res["f_imm"][f] += i_tot
        res["f_pre"][f] += p_tot
        res["f_cond"][f] += cond
        for cat, key in (("non_impresa", "premio_ni"), ("impresa", "premio_i")):
            L = c.listino[cat]
            res[key] += imm_c[cat][h] * L["immissione"][f] + pre_c[cat][h] * L["prelievo"][f]
    return res


def _normalizza(dec: dict, c: Cer) -> dict:
    """Porta la decisione dentro i limiti, come farebbe il server con una decisione valida."""
    out = {"listino": {}, "permanenza": {}, "offerte": [], "campagne": [], "sociale_eur": 0.0}
    for cat in ("non_impresa", "impresa"):
        src = (dec.get("listino") or {}).get(cat, c.listino[cat])
        out["listino"][cat] = {k: [max(0.0, min(LIMITI["listino_max_eur_kwh"], float(x))) for x in (src.get(k) or [0.0] * 6)][:6] for k in ("immissione", "prelievo")}
    pm = dec.get("permanenza") or c.perm
    out["permanenza"] = {k: max(0.0, min(LIMITI["permanenza_max_eur_mese"], float(pm.get(k, 0.0)))) for k in ("non_impresa_eur_mese", "impresa_eur_mese")}
    vistiamo = set()
    for of in (dec.get("offerte") or [])[: LIMITI["max_offerte"]]:
        if of["candidate_id"] not in vistiamo:
            vistiamo.add(of["candidate_id"])
            out["offerte"].append({"candidate_id": of["candidate_id"], "bonus_eur": max(0.0, min(LIMITI["bonus_max_eur"], float(of["bonus_eur"])))})
    tipi = set()
    for cp in dec.get("campagne") or []:
        if cp["tipo"] in TIPI and cp["tipo"] not in tipi:
            tipi.add(cp["tipo"])
            out["campagne"].append({"tipo": cp["tipo"], "contatti": max(0, min(LIMITI["max_contatti"], int(cp["contatti"]))),
                                    "puntata_eur": max(LIMITI["puntata_min_eur"], min(LIMITI["puntata_max_eur"], float(cp["puntata_eur"])))})
    out["sociale_eur"] = max(0.0, float(dec.get("sociale_eur") or 0.0))
    return out
