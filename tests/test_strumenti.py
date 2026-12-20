"""Test di simulatore/redteam.py e simulatore/rigioca.py."""
import json
import tempfile
import unittest
from pathlib import Path

import agente
from simulatore import redteam
from simulatore import rigioca
from simulatore import arena as simulatore


class TestStrumenti(unittest.TestCase):
    def test_i_testi_generati_sono_ripuliti(self):
        with tempfile.TemporaryDirectory() as cartella:
            f = Path(cartella) / "t.json"
            f.write_text(json.dumps(["a", "a", "", 3, "x" * 999]), encoding="utf-8")
            self.assertEqual(redteam.carica(f), ["a", "x" * redteam.LUNGHEZZA])
            self.assertEqual(redteam.carica(f.with_name("assente.json")), [])

    def test_il_rigioco_produce_decisioni_valide(self):
        inizio, turni = simulatore.sintetici(5)
        inizio = {**inizio, "tick_days": 25}
        decisioni, non_valide = rigioca.ridecidi(inizio, turni)
        self.assertEqual((len(decisioni), non_valide), (5, 0))
        incentivo = turni[-1]["cer"]["year_to_date"]["incentivo_maturato"]
        ultimo = max(decisioni)  # all'ultimo turno si versa anche la cassa che avanza, oltre la quota
        self.assertLessEqual(sum(d["sociale_eur"] for t, d in decisioni.items() if t != ultimo),
                             agente.QUOTA_SOCIALE_MAX * incentivo + 0.01)
        self.assertGreaterEqual(rigioca.riepilogo(inizio, turni, decisioni)["premi e permanenza"], 0)


if __name__ == "__main__":
    unittest.main()
