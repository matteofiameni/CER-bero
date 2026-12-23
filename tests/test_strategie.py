"""Prove delle strategie componibili, degli scenari casuali e della ricerca."""
import random
import unittest

from cerarena import strategie as S
from cerarena.batch import scenario
from cerarena.motore import Arena
from cerarena.ottimizza import incrocia, muta


def _un_turno(genoma, seed=1, turni=6):
    a = Arena(seed)
    ag = S.costruisci(genoma)
    out = []
    for _ in range(turni):
        dec = {i: (ag.decidi(a.osservazione(0)) if i == 0 else {}) for i in range(9)}
        out.append(dec[0])
        a.passo({0: dec[0]})
    return out


class TestStrategie(unittest.TestCase):
    def test_archetipi_producono_decisioni_nei_limiti(self):
        for nome, g in S.ARCHETIPI.items():
            for dec in _un_turno(g):
                for c in dec["listino"].values():
                    for v in c["immissione"] + c["prelievo"]:
                        self.assertTrue(0.0 <= v <= 0.3, nome)
                self.assertTrue(all(x >= 0 for x in dec["permanenza"].values()))
                self.assertGreaterEqual(dec["sociale_eur"], 0.0)

    def test_decisioni_deterministiche(self):
        g = S.ARCHETIPI["reclutatrice"]
        self.assertEqual(_un_turno(g), _un_turno(g))

    def test_genomi_casuali_e_mutati_girano(self):
        rng = random.Random(3)
        for _ in range(8):
            g = S.genoma_casuale(rng)
            m = muta(g, rng)
            self.assertEqual(set(m), set(g))
            _un_turno(m, turni=3)
        self.assertEqual(set(incrocia(S.genoma_casuale(rng), S.genoma_casuale(rng), rng)), set(S.genoma_casuale(rng)))

    def test_manopole_rispetta_limiti_ed_e_deterministica(self):
        g = S.ARCHETIPI["manopole"]
        a1, a2 = _un_turno(g, turni=10), _un_turno(g, turni=10)
        self.assertEqual(a1, a2)
        for dec in a1:
            for c in dec["listino"].values():
                for v in c["immissione"] + c["prelievo"]:
                    self.assertTrue(0.0 <= v <= 0.3)
            self.assertTrue(0.0 <= dec["permanenza"]["impresa_eur_mese"] <= dec["permanenza"]["non_impresa_eur_mese"] + 1e-9)
            self.assertGreaterEqual(dec["sociale_eur"], 0.0)
            self.assertTrue(len({o["candidate_id"] for o in dec["offerte"]}) == len(dec["offerte"]))

    def test_scenario_deterministico_e_nei_range(self):
        for s in range(30):
            a, b = scenario(s), scenario(s)
            self.assertEqual(a, b)
            self.assertTrue(7 <= a.n_cer <= 21 and len(a.avversari) == a.n_cer - 1 and 0 <= a.slot < a.n_cer)


if __name__ == "__main__":
    unittest.main()
