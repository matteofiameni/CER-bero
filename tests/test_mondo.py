"""Test del mondo simulato (simulatore/mondo.py)."""
import logging
import unittest

import agente
from simulatore import mondo
from simulatore import parametri

P = parametri.carica(None)


def passivo(obs):
    cer = obs["cer"]
    return {"listino": cer["listino"], "permanenza": cer["permanenza"]}


def generoso(obs):
    """Premi, bonus ai primi candidati, una campagna e un versamento al fondo sociale."""
    premi = {v: [0.02] * 6 for v in ("immissione", "prelievo")}
    return {"listino": {"non_impresa": premi, "impresa": premi},
            "permanenza": {"non_impresa_eur_mese": 1.0, "impresa_eur_mese": 0.5},
            "offerte": [{"candidate_id": c["id"], "bonus_eur": 100.0} for c in obs["market"]["candidates"][:10]],
            "campagne": [{"tipo": "famiglia_prosumer", "contatti": 20, "puntata_eur": 2.0}],
            "sociale_eur": 20.0}


def sprecone(obs):
    premi = {v: [0.3] * 6 for v in ("immissione", "prelievo")}
    return {**generoso(obs), "listino": {"non_impresa": premi, "impresa": premi}}


def esito(**campi):
    base = dict(economico=0.0, sociale=0.0, incentivo=0.0, soddisfazione=0.0, insolvente=False,
                cassa=0.0, soci=0, condivisa_kwh=0.0, immessa_kwh=0.0)
    return mondo.Esito(**{**base, **campi})


class Conti(unittest.TestCase):
    def test_minimo_orario(self):
        self.assertEqual(mondo.energia_condivisa([100, 0, 30], [60, 80, 30]), 90)

    def test_tariffa(self):
        t = {"base": 160.0, "soglia": 180.0, "tetto": 200.0}
        self.assertEqual([mondo.tariffa(x, t) for x in (200, 150, 0)], [160, 190, 200])

    def test_sforamento_imprese_raddoppiato(self):
        p = {**P, "quota_imprese_tetto": 0.3, "soglia_condivisione": 0.55, "sociale_minimo": 0.05}
        r = mondo.conguaglio(1000, 800, 400, 100, 60, 100, p)
        self.assertAlmostEqual(r["restituzione_imprese"], 200)
        self.assertAlmostEqual(r["netto"], 0)
        self.assertEqual(mondo.conguaglio(1000, 800, 400, 100, 50, 100, p)["restituzione_imprese"], 0)

    def test_sociale_minimo(self):
        p = {**P, "sociale_minimo": 0.05, "penale_sociale": 2.0}
        self.assertEqual(mondo.conguaglio(1000, 800, 0, 50, 0, 0, p)["penale_sociale"], 0)
        self.assertAlmostEqual(mondo.conguaglio(1000, 800, 0, 20, 0, 0, p)["penale_sociale"], 60)

    def test_batteria_sposta_alla_sera(self):
        prodotta = [0.0] * 24
        prodotta[12] = 10.0
        immessa, prelevata = mondo.netto_orario(prodotta, [1.0] * 24, 6.0)
        self.assertAlmostEqual(immessa[12], 3.0)
        self.assertAlmostEqual(prelevata[18], 0.0)
        self.assertAlmostEqual(sum(immessa) - sum(prelevata), 10 - 24)


class Punteggio(unittest.TestCase):
    def test_pavimento(self):
        self.assertEqual(mondo.normalizza(-100, 0, 10), -1)
        self.assertEqual(mondo.normalizza(20, 0, 10), 2)
        self.assertEqual(mondo.normalizza(5, 5, 5), 0)

    def test_insolvente_non_supera_zero(self):
        buono = dict(economico=20.0, sociale=20.0, incentivo=20.0, soddisfazione=1.0)
        rif = (esito(), esito(economico=10.0, sociale=10.0, incentivo=10.0, soddisfazione=0.5))
        self.assertGreater(mondo.punteggio(esito(**buono), *rif)["totale"], 1)
        self.assertEqual(mondo.punteggio(esito(**buono, insolvente=True), *rif)["totale"], 0)


class Manche(unittest.TestCase):
    def setUp(self):
        # altri moduli di test spengono il logging: qui serve, o i controlli sui log non vedono nulla
        self.addCleanup(logging.disable, logging.root.manager.disable)
        logging.disable(logging.NOTSET)

    def test_determinismo(self):
        giochi = [mondo.gioca([generoso, passivo, passivo], 10, seme=3, parametri=P) for _ in range(2)]
        self.assertEqual(*giochi)
        self.assertNotEqual(giochi[0], mondo.gioca([generoso, passivo, passivo], 10, seme=4, parametri=P))

    def test_mondo_indipendente_dalle_decisioni(self):
        viste = []
        for gestore in (passivo, generoso):
            turni = []

            def spia(obs, gestore=gestore, turni=turni):
                soci = sorted(m["id"] for m in obs["cer"]["members"]) if obs["tick"] == 0 else None
                turni.append((obs["forecast"], soci))
                return gestore(obs)

            mondo.gioca([spia, passivo], 5, seme=1, parametri=P)
            viste.append(turni)
        self.assertEqual(*viste)

    def test_fido_e_insolvenza(self):
        povero = parametri.carica(None, capitale_iniziale_eur=0.0, fido_eur=100.0)
        visti = []

        def spia(obs):
            visti.append(obs)
            return sprecone(obs)

        e = mondo.gioca([spia], 25, parametri=povero)["cer_00"]
        self.assertTrue(e.insolvente)
        self.assertLess(e.cassa, -100)
        # turni decisi già oltre il fido (i movimenti di quel turno compaiono nell'osservazione dopo)
        oltre = [i for i, o in enumerate(visti[:-1]) if o["cer"]["debt_cents"] > 100 * 100]
        self.assertTrue(oltre)
        for i in oltre:  # campagne, offerte e donazioni non vanno a buon fine
            ultimo = visti[i + 1]["cer"]["last_tick"]
            self.assertFalse({"campagna", "sociale"} & set(ultimo["movimenti_cents"]))
            self.assertEqual(ultimo["offerte"], [])

    def test_quota_ingresso_e_un_entrata(self):
        visti = []

        def spia(obs):
            visti.append(obs)
            return generoso(obs)

        mondo.gioca([spia, passivo], 4, parametri=P)
        ultimo = visti[1]["cer"]["last_tick"]
        self.assertTrue(ultimo["entrati"])
        self.assertEqual(ultimo["movimenti_cents"]["quota_ingresso"], 2000 * len(ultimo["entrati"]))

    def test_cadenza_dei_movimenti_come_nei_dati_veri(self):
        visti = []

        def spia(obs):
            visti.append(obs)
            return generoso(obs)

        mondo.gioca([spia], 25, parametri=P)
        self.assertEqual([len(g) for g in mondo._turni(25)], [15] * 24 + [5])
        movimenti = [o["cer"]["last_tick"]["movimenti_cents"] for o in visti]
        for voce in ("acconto", "gestione"):
            self.assertEqual([i for i, m in enumerate(movimenti) if voce in m],
                             [3, 4, 6, 8, 11, 13, 15, 17, 19, 21, 23])
        # acconto = 80% del maturato: i primi tre mesi chiudono esattamente all'osservazione 6
        maturato = visti[6]["cer"]["year_to_date"]["incentivo_maturato"]
        self.assertAlmostEqual(sum(movimenti[i]["acconto"] for i in (3, 4, 6)) / 100, 0.8 * maturato, delta=0.05)

    def test_anno_dai_parametri(self):
        anno = {"prezzi": [[100.0 + d / 10] * 24 for d in range(365)],
                "sole": [[1 / 24] * 24 for _ in range(365)]}
        visti = []

        def spia(obs):
            visti.append(obs)
            return passivo(obs)

        e = mondo.gioca([spia], 25, parametri={**P, "anni": [anno]})["cer_00"]
        for t, obs in enumerate(visti):  # il primo giorno previsto di ogni turno non ha errore
            self.assertEqual(obs["forecast"]["prezzi_eur_mwh"][0], [round(anno["prezzi"][15 * t][0], 1)] * 24)
        self.assertGreater(e.incentivo, 0)

    def test_fiducia_cala_se_si_taglia(self):
        p = {**P, "fiducia": {"iniziale": 0.8, "recupero": 0.01, "calo_taglio": 0.2}}
        viste = []

        def altalena(obs):
            if obs["tick"]:
                viste.append(obs["market"]["cers"][0]["fiducia"])
            return generoso(obs) if obs["tick"] < 2 else passivo(obs) if obs["tick"] > 2 else {
                **generoso(obs), "listino": {c: {v: [0.0] * 6 for v in ("immissione", "prelievo")}
                                             for c in ("non_impresa", "impresa")}}

        mondo.gioca([altalena], 5, parametri=p)
        self.assertGreater(viste[1], viste[0])
        self.assertLess(viste[2], viste[1])

    def test_accettazione_per_gruppo_di_candidato(self):
        """Chi è già in un'altra CER accetta secondo il suo gruppo: qui solo i produttori totali."""
        mai, sempre = ({"a": a, "bonus": 0.0, "listino": 0.0, "fiducia": 0.0} for a in (-50.0, 50.0))
        p = {**P, "offerte": {"libero": mai, "altra_cer": mai, "produttore_altra_cer": sempre},
             "ingressi": {"spontanei": 0.0, "campagna_per_contatto": 0.0}}
        tipi, entrati = {}, []

        def corteggia(obs):
            entrati.extend(e["id"] for e in obs["cer"]["last_tick"]["entrati"])
            candidati = [c for c in obs["market"]["candidates"] if c["cer_attuale"]]
            candidati = sorted(candidati, key=lambda c: c["type"] != "produttore_immissione_totale")[:30]
            tipi.update({c["id"]: c["type"] for c in candidati})
            return {**passivo(obs), "offerte": [{"candidate_id": c["id"], "bonus_eur": 50.0} for c in candidati]}

        mondo.gioca([corteggia, passivo, passivo], 8, seme=2, parametri=p)
        self.assertTrue(entrati)
        self.assertEqual({tipi[i] for i in entrati}, {"produttore_immissione_totale"})
        self.assertIn("pmi_consumatrice", tipi.values())  # l'offerta l'hanno ricevuta anche gli altri

    def test_decisione_non_valida_scartata(self):
        with self.assertLogs("mondo", "WARNING"):
            e = mondo.gioca([lambda obs: {"listino": {}}], 3, parametri=P)["cer_00"]
        self.assertAlmostEqual(e.sociale, 0.05 * e.incentivo)  # nulla di versato: resta il minimo
        with self.assertLogs("mondo", "WARNING"):
            mondo.gioca([lambda obs: {**passivo(obs), "offerte": None}], 3, parametri=P)

    def test_oggetto_con_solo_decide(self):
        class Gestore:
            def decide(self, obs):
                return passivo(obs)

        self.assertEqual(mondo.gioca([Gestore()], 3, parametri=P), mondo.gioca([passivo], 3, parametri=P))

    def test_valuta_modi(self):
        for modo in ("posto", "solo"):
            voti = mondo.valuta(lambda: passivo, (lambda: passivo, lambda: generoso), [lambda: passivo],
                                n_ticks=8, parametri=P, modo=modo)
            self.assertEqual(set(voti), {*mondo.PESI, "totale"})
            if modo == "posto":
                self.assertEqual(voti["totale"], 0)

    def test_manche_intera_con_agente(self):
        nostro = agente.Agente()
        offerte, campagne = [], []

        class Controllato:
            def nuova_manche(_, limiti):
                nostro.limiti_manche = limiti

            def decide(_, obs):
                d = nostro.decide(obs)
                self.assertEqual(agente.valida(d, obs), [])
                offerte.extend(d["offerte"])
                campagne.extend(d["campagne"])
                return d

        # il ripiego dell'agente si riconosce dagli avvisi nel log
        with self.assertNoLogs("agente", "WARNING"), self.assertNoLogs("mondo", "WARNING"):
            esiti = mondo.gioca([Controllato()] + [agente.Agente() for _ in range(8)], 25, parametri=P)
        self.assertTrue(offerte)
        self.assertTrue(campagne)
        self.assertEqual(len(esiti), 9)
        self.assertGreater(esiti["cer_00"].incentivo, 0)
        self.assertGreater(esiti["cer_00"].condivisa_kwh, 0)
        self.assertLessEqual(esiti["cer_00"].condivisa_kwh, esiti["cer_00"].immessa_kwh)


if __name__ == "__main__":
    unittest.main()
