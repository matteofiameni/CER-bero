"""Test di simulatore/torneo.py e taratura.py: le varianti devono cambiare davvero l'agente."""
import logging
import subprocess
import unittest

import agente
from simulatore import parametri, taratura, torneo

logging.disable(logging.CRITICAL)
P = parametri.carica()


class TestTorneo(unittest.TestCase):
    def test_ogni_quota_dell_agente_ha_effetto_e_poi_torna_com_era(self):
        prima = agente.parametri_base()
        varianti = {"attuale": {}, "avaro": {"QUOTA_SOCIALE": 0.05, "QUOTA_SOCIALE_MAX": 0.05, "MARGINE_FINALE_EUR": 1e9},
                    "senza offerte": {"QUOTA_CASSA_OFFERTE": 0.0}}
        esiti = torneo.confronta(varianti, range(1), 6, 3, P)
        self.assertLess(esiti["avaro"]["sociale"][0], esiti["attuale"]["sociale"][0])
        self.assertNotEqual(esiti["senza offerte"]["soci"], esiti["attuale"]["soci"])
        self.assertEqual(agente.parametri_base(), prima)

    def test_una_costante_sconosciuta_e_un_errore(self):
        with self.assertRaises(AttributeError):
            torneo.confronta({"sbagliata": {"QUOTA_INESISTENTE": 1}}, range(1), 2, 2, P)

    def test_i_punti_azzerano_chi_e_insolvente(self):
        base = {**{k: [1.0] for k in torneo.SCALE}, "cassa": [1.0], "soci": [10.0], "insolvente": [0.0]}
        meglio = {**base, "sociale": [1.0 + torneo.SCALE["sociale"]]}
        self.assertAlmostEqual(torneo.punti(meglio, base)[0], 0.25)
        self.assertEqual(torneo.punti({**meglio, "insolvente": [1.0]}, base), [-1.0])


class TestTaratura(unittest.TestCase):
    def test_l_agente_della_sandbox_si_carica_dal_suo_commit(self):
        try:
            modulo = taratura.agente_della_sandbox()
        except (OSError, subprocess.CalledProcessError):
            self.skipTest("storia Git non disponibile")
        self.assertTrue(hasattr(modulo.Agente(), "decide"))
        self.assertIsNot(modulo.Agente, agente.Agente)


if __name__ == "__main__":
    unittest.main()
