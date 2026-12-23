"""Prove di base del motore: determinismo, coerenza dei membri, limiti delle decisioni, normalizzazione."""
import unittest

from cerarena.agenti import Passivo, Ragionevole
from cerarena.esegui import gioca, valuta
from cerarena.motore import Arena
from cerarena.mondo import Mondo, turni
from cerarena.parametri import BASE, LIMITI


class TestMotore(unittest.TestCase):
    def test_turni_coprono_l_anno(self):
        t = turni()
        self.assertEqual((len(t), sum(n for _, n in t), t[-1][1]), (25, 365, 5))


    def test_mondo_deterministico_e_nei_range(self):
        a, b = Mondo.genera(5), Mondo.genera(5)
        self.assertEqual((a.prezzo, a.sole), (b.prezzo, b.sole))
        self.assertTrue(all(0 <= x <= 1 for g in a.sole for x in g))
        self.assertTrue(all(x > 0 for g in a.prezzo for x in g))


    def test_partita_deterministica(self):
        r1 = gioca(3, BASE, [Ragionevole() for _ in range(9)])
        r2 = gioca(3, BASE, [Ragionevole() for _ in range(9)])
        self.assertEqual([c.cassa for c in r1.cers], [c.cassa for c in r2.cers])
        self.assertEqual([len(c.membri) for c in r1.cers], [len(c.membri) for c in r2.cers])


    def test_ogni_membro_in_una_sola_cer(self):
        a = gioca(2, BASE, [Ragionevole() for _ in range(9)])
        visti = [m for c in a.cers for m in c.membri]
        self.assertEqual(len(visti), len(set(visti)))
        for c in a.cers:
            self.assertTrue(all(m.cer == c.idx for m in c.membri.values()))


    def test_decisione_fuori_limiti_viene_riportata_nei_limiti(self):
        a = Arena(1)
        dec = {"listino": {"non_impresa": {"immissione": [9] * 6, "prelievo": [-1] * 6}, "impresa": {"immissione": [0] * 6, "prelievo": [0] * 6}},
               "permanenza": {"non_impresa_eur_mese": 999, "impresa_eur_mese": 0}, "offerte": [], "campagne": [{"tipo": "famiglia_consumatrice", "contatti": 9999, "puntata_eur": 99}],
               "sociale_eur": -5}
        a.passo({0: dec})
        c = a.cers[0]
        self.assertEqual(c.listino["non_impresa"]["immissione"], [LIMITI["listino_max_eur_kwh"]] * 6)
        self.assertEqual(c.listino["non_impresa"]["prelievo"], [0.0] * 6)
        self.assertEqual(c.perm["non_impresa_eur_mese"], LIMITI["permanenza_max_eur_mese"])


    def test_osservazione_ha_le_chiavi_del_protocollo(self):
        o = Arena(1).osservazione(0)
        self.assertTrue({"match_id", "tick", "n_ticks", "tick_start", "tick_end", "cer", "market", "forecast", "limits"} <= set(o))
        self.assertTrue({"cash_cents", "debt_cents", "listino", "permanenza", "members", "year_to_date", "last_tick"} <= set(o["cer"]))
        self.assertEqual(len(o["market"]["cers"]), 9)
        self.assertTrue(o["market"]["candidates"])


    def test_riferimenti_normalizzati_a_zero_e_uno(self):
        r = valuta(Ragionevole, [Ragionevole] * 8, 1)
        for k, v in r["normalizzati"].items():   # 1 per costruzione, salvo dove il riferimento è quasi uguale al passivo: lì il denominatore ha un minimo (10%)
            gap = abs(r["ragionevole"][k] - r["passivo"][k])
            minimo = 0.1 * max(abs(r["ragionevole"][k]), abs(r["passivo"][k]), 1e-9)
            self.assertAlmostEqual(v, min(1.0, gap / minimo), places=6)
        p = valuta(Passivo, [Ragionevole] * 8, 1)
        self.assertAlmostEqual(p["totale"], 0.0)


if __name__ == "__main__":
    unittest.main()
