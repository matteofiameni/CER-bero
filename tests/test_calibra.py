"""Test di calibra.py su dati sintetici (le registrazioni non sono in Git)."""
import math
import unittest
from datetime import date, datetime, timedelta

from simulatore import calibra


class Energia(unittest.TestCase):
    def test_condivisa_ora_per_ora(self):
        self.assertEqual(calibra.energia_condivisa([100, 0, 5], [60, 80, 5]), 65)

    def test_serie_oraria_riempie_mancanti_e_scartati(self):
        righe = [[h, 0.0, 2.0, "ok"] for h in range(48)]
        righe[24] = [24, 0.0, None, "errore"]
        righe[25] = [25, 0.0, 5000.0, "ok"]  # picco: unità errata
        righe[26] = [26, 0.0, -3.0, "ok"]
        del righe[27]  # ora mancante
        righe.append([0, 0.0, 2.0, "ok"])  # duplicato
        immessa, prelevata = calibra.serie_oraria({"last_tick_kwh": {"serie": righe}}, 48)
        self.assertEqual(prelevata, [2.0] * 48)
        self.assertEqual(immessa, [0.0] * 48)


class Conti(unittest.TestCase):
    def test_mese_chiuso(self):
        self.assertEqual(calibra.mese_chiuso("2027-01-26T00:00", "2027-02-19T23:00"), 1)
        self.assertEqual(calibra.mese_chiuso("2027-01-16T00:00", "2027-01-31T23:00"), 1)
        self.assertIsNone(calibra.mese_chiuso("2027-01-01T00:00", "2027-01-15T23:00"))

    def test_gestione(self):
        self.assertAlmostEqual(calibra.gestione(61), 250.8333, places=3)

    def test_rate_in_tre_mesi_con_stop_all_uscita(self):
        attese = calibra.rate_attese([(2, "a", 30.0), (3, "b", 60.0)], [2, 3, 5, 7, 8], {"b": [7]}, 3)
        self.assertEqual(attese, {2: 10.0, 3: 30.0, 5: 30.0, 7: 0.0, 8: 0.0})

    def test_rate_uscita_precedente_al_rientro_non_conta(self):
        attese = calibra.rate_attese([(5, "a", 30.0)], [5, 7], {"a": [3]}, 3)
        self.assertEqual(attese, {5: 10.0, 7: 10.0})

    def test_premio_per_fascia_e_solo_condivisa(self):
        giorno = date(2027, 1, 1)
        listino = {giorno: {"immissione": [0, 0, 0.1, 0, 0, 0], "prelievo": [0.2, 0, 0, 0, 0, 0]}}
        serie = [(datetime(2027, 1, 1, 8), 10.0, 0.0, 0.5, 1.0),
                 (datetime(2027, 1, 1, 1), 0.0, 4.0, 0.0, 0.25),
                 (datetime(2027, 2, 1, 8), 10.0, 0.0, 1.0, 1.0)]
        self.assertAlmostEqual(calibra.premio_membro(serie, 1, listino), 1.8)
        self.assertAlmostEqual(calibra.premio_membro(serie, 1, listino, solo_condivisa=True), 0.7)

    def test_leve_uguali_tollera_l_arrotondamento(self):
        self.assertTrue(calibra.leve_uguali({"a": [1.2345]}, {"a": [1.234]}))
        self.assertFalse(calibra.leve_uguali({"a": [1.0]}, {"a": [1.01]}))
        self.assertFalse(calibra.leve_uguali({"a": 0.0}, {}))

    def test_errore(self):
        n, assoluto, scarto = calibra.errore([(11.0, 10.0), (9.0, 10.0)])
        self.assertEqual((n, assoluto, scarto), (2, 0.1, 0.0))


class Stime(unittest.TestCase):
    def test_tariffa(self):
        p = {"base": 150.0, "soglia": 180.0, "tetto": 190.0}
        self.assertEqual(calibra.tariffa(200, p), 150)
        self.assertEqual(calibra.tariffa(160, p), 170)
        self.assertEqual(calibra.tariffa(50, p), 190)

    def test_adatta_ritrova_base_e_tetto(self):
        vera = {"base": 140.0, "soglia": 180.0, "tetto": 196.0}
        campioni = [([(x, 1.0)], calibra.tariffa(x, vera)) for x in range(60, 220, 10)]
        stima = calibra.adatta(campioni, {"base": 160.0, "soglia": 180.0, "tetto": 200.0})
        self.assertAlmostEqual(stima["base"], 140.0, delta=0.5)
        self.assertAlmostEqual(stima["tetto"], 196.0, delta=0.5)
        self.assertEqual(stima["soglia"], 180.0)

    def test_logistica_ritrova_i_coefficienti(self):
        x, y = [], []
        for passo in range(11):
            b = passo / 5
            attesa = 1 / (1 + math.exp(-(-1.0 + 1.5 * b)))
            for i in range(100):
                x.append([1.0, b])
                y.append(int((i + 0.5) / 100 < attesa))
        w = calibra.logistica(x, y, [0.0, 0.0], [1e-6, 1e-6])
        self.assertAlmostEqual(w[0], -1.0, delta=0.05)
        self.assertAlmostEqual(w[1], 1.5, delta=0.05)

    def test_logistica_senza_dati_resta_ai_priori(self):
        self.assertEqual(calibra.logistica([], [], [-0.5, 0.8], [1.0, 1.0]), [-0.5, 0.8])

    def test_probabilita_per_turno_di_riferimento(self):
        self.assertAlmostEqual(calibra.per_turno_rif(1, 100), 1 - 0.99 ** (365 / 25))
        self.assertEqual(calibra.per_turno_rif(0, 0), 0.0)

    def test_scarta_valori_assurdi(self):
        self.assertEqual(calibra.plausibili([None, -1, "boh", 0, 10, 12, 9999], 1.0), [10, 12])


def _partita():
    """Due turni di gennaio-febbraio con un solo membro, listino costante."""
    def obs(tick, inizio, fine, ore, cassa, movimenti, estratti):
        prima = datetime.fromisoformat(inizio) - timedelta(days=31)
        serie = [[h, 0.0, 1.0, "ok"] for h in range(ore)]
        return {
            "tick": tick, "tick_start": inizio, "tick_end": fine,
            "cer": {"id": "cer_00", "cash_cents": cassa, "members": [
                        {"id": "p1000", "type": "famiglia_consumatrice", "category": "non_impresa", "kwp": 0,
                         "last_tick_kwh": {"inizio": prima.isoformat(), "ore": ore, "serie": serie}}],
                    "listino": {c: {"immissione": [0.0] * 6, "prelievo": [0.1] * 6}
                                for c in ("non_impresa", "impresa")},
                    "permanenza": {"non_impresa_eur_mese": 2.0, "impresa_eur_mese": 0.0},
                    "year_to_date": {"energia_immessa_kwh": 0.0, "energia_condivisa_kwh": 0.0,
                                     "pagato_imprese": 0.0},
                    "last_tick": {"movimenti_cents": movimenti, "entrati": [], "usciti": [], "offerte": []},
                    "estratti_mensili": estratti},
            "market": {"candidates": [], "cers": []}, "forecast": {},
        }

    estratto = {"month": 0, "membri": {}, "cer_totali": {
        "incentivo_maturato_eur": 100.0, "incentivo_potenziale_eur": 100.0,
        "condivisa_kwh": 0.0, "immessa_kwh": 0.0}}
    movimenti = {"premio": -7440, "gestione": -20083, "permanenza": -200, "acconto": 8000}
    return {"decisioni": {}, "turni": [
        obs(0, "2027-01-01T00:00", "2027-01-31T23:00", 0, 100000, {}, []),
        obs(1, "2027-02-01T00:00", "2027-02-28T23:00", 744, 100000 + sum(movimenti.values()), movimenti,
            [estratto])]}


class Verifica(unittest.TestCase):
    def test_conti_di_un_mese_sintetico(self):
        confronti = calibra.analizza(_partita())["confronti"]
        for voce in ("cassa: somma movimenti = variazione", "gestione = 200 + membri x 10/12",
                     "permanenza = contributo x membri", "acconto = 80% del maturato del mese",
                     "premio: tutta l'energia, anche degli usciti"):
            self.assertLess(calibra.errore(confronti[voce])[1], 1e-3, voce)


if __name__ == "__main__":
    unittest.main()
