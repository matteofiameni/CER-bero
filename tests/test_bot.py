"""Fedeltà dei bot ricostruiti ai comportamenti visti nelle registrazioni."""
import unittest
from statistics import mean

from simulatore import bot
from simulatore import registri

# chi è MichaelS… in ogni manche registrata (riconosciuto dal comportamento)
RAGIONEVOLI = {"m261219-73691f": ("cer_01", "cer_03", "cer_04"), "m261219-89cb5b": ("cer_00",),
               "m261219-7948b8": ("cer_01", "cer_02", "cer_05"), "m261219-db1ed7": ("cer_00",)}


def _cer(obs, cid):
    return next(c for c in obs["market"]["cers"] if c["id"] == cid)


class TestBot(unittest.TestCase):
    def test_passivo_non_spende(self):
        d = bot.Passivo().decide({})
        self.assertEqual(d["sociale_eur"], 0)
        self.assertFalse(any(x for voce in d["listino"].values() for v in voce.values() for x in v))

    def test_primo_turno_solo_permanenza(self):
        d = bot.Ragionevole().decide({"tick": 0, "cer": {}})
        self.assertEqual(d["permanenza"]["non_impresa_eur_mese"], bot.PERMANENZA_EUR)
        self.assertEqual(sum(d["listino"]["non_impresa"]["immissione"]), 0)

    @unittest.skipUnless(registri.CARTELLA.exists(), "registrazioni non presenti")
    def test_formula_immissione_contro_registrazioni(self):
        errori = []
        for m in registri.partite():
            turni = m["turni"]
            for prima, dopo in zip(turni, turni[1:]):
                # il listino visto al turno t è stato deciso sull'osservazione del turno t-1
                for cid in RAGIONEVOLI.get(m["match_id"], ()):
                    listino = _cer(dopo, cid)["listino"]
                    visto = max(listino["non_impresa"]["immissione"])
                    if visto:
                        errori.append(abs(visto - bot.premio_immissione(prima["forecast"]["prezzi_eur_mwh"])))
                        self.assertEqual(listino["impresa"], listino["non_impresa"])
        if errori:
            self.assertLess(mean(errori), 0.001)  # €/kWh


if __name__ == "__main__":
    unittest.main()
