import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import uso_claude as U  # noqa: E402


def linha(ts, mid, inp=0, out=0, cc=0, cr=0, tipo="assistant", req="r"):
    return json.dumps({"type": tipo, "timestamp": ts.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"),
                       "requestId": req, "message": {"id": mid, "model": "claude-opus-5-5", "usage": {
                           "input_tokens": inp, "output_tokens": out,
                           "cache_creation_input_tokens": cc, "cache_read_input_tokens": cr}}}) + "\n"


class TestLeitor(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.dir, "proj"))
        self.arq = os.path.join(self.dir, "proj", "s.jsonl")
        self.agora = datetime.now().astimezone()

    def test_soma_dedup_incremental(self):
        t = self.agora - timedelta(hours=1)
        with open(self.arq, "w") as f:
            f.write(linha(t, "m1", inp=10, out=5, cc=100, cr=9999))
            f.write(linha(t, "m1", inp=10, out=5, cc=100, cr=9999))  # duplicada
            f.write(json.dumps({"type": "user", "message": {"content": "oi"}}) + "\n")
        L = U.LeitorUso(self.dir)
        L.atualizar()
        self.assertEqual(L.tokens_entre(0), 115)  # cache_read não conta, duplicada conta 1x
        with open(self.arq, "a") as f:
            f.write(linha(t, "m2", out=50))
            f.write(linha(t, "m3", out=7)[:-20])  # linha ainda sendo escrita
        L.atualizar()
        self.assertEqual(L.tokens_entre(0), 165)
        with open(self.arq, "a") as f:
            f.write(linha(t, "m3", out=7)[-20:])
        L.atualizar()
        self.assertEqual(L.tokens_entre(0), 172)

    def test_janela_de_tempo(self):
        with open(self.arq, "w") as f:
            f.write(linha(self.agora - timedelta(days=2), "a", out=10))
            f.write(linha(self.agora - timedelta(minutes=5), "b", out=1))
            f.write(linha(self.agora - timedelta(days=30), "velha", out=999))
        L = U.LeitorUso(self.dir)
        L.atualizar()
        self.assertEqual(L.tokens_entre((self.agora - timedelta(hours=1)).timestamp()), 1)
        self.assertEqual(L.tokens_entre(0), 11)


class TestCalculo(unittest.TestCase):
    def test_ultimo_reset(self):
        agora = datetime(2026, 11, 27, 9, 0)  # sexta
        self.assertEqual(U.ultimo_reset(agora, 0, 8), datetime(2026, 11, 23, 8, 0))   # seg 8h
        self.assertEqual(U.ultimo_reset(agora, 4, 8), datetime(2026, 11, 27, 8, 0))   # hoje 8h
        self.assertEqual(U.ultimo_reset(agora, 4, 10), datetime(2026, 11, 20, 10, 0))  # ainda não chegou

    def test_calibrar(self):
        self.assertEqual(U.calibrar(1000, 25), 4000)
        self.assertIsNone(U.calibrar(1000, 0))

    def test_calcular(self):
        class Falso:
            def tokens_entre(self, ini, fim=None):
                return 1000 if ini == datetime(2026, 11, 27).timestamp() else 4000

        cfg = {"limite_tokens": 10000, "reset_dia": 0, "reset_hora": 8, "meta_dia": 15}
        r = U.calcular(Falso(), cfg, datetime(2026, 11, 27, 9, 0))
        self.assertAlmostEqual(r["semana_usado"], 40)
        self.assertAlmostEqual(r["semana_restante"], 60)
        self.assertAlmostEqual(r["dia_usado"], 10)
        self.assertAlmostEqual(r["dias_ate_reset"], 2.958, places=2)  # até seg 8h
        self.assertFalse(U.calcular(Falso(), {}, datetime(2026, 11, 27))["calibrado"])


if __name__ == "__main__":
    unittest.main()
