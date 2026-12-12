import json
import tempfile
import threading
import unittest
from pathlib import Path
from qualidade.sessao import Reservas, SessaoOcupada, gravar_json, pedido_local


class SessaoTest(unittest.TestCase):
    def test_reserva(self):
        r = Reservas()
        r.reservar('a')
        with self.assertRaises(SessaoOcupada):
            r.reservar('a')
        r.reservar('b')
        r.liberar('a')
        r.reservar('a')

    def test_identificadores(self):
        for sid in ('', '../x', 'a/b', 'á', 'a'*81, None):
            with self.subTest(sid=sid), self.assertRaises(ValueError):
                Reservas().reservar(sid)

    def test_concorrencia(self):
        r = Reservas()
        resultados = []
        barreira = threading.Barrier(16)
        def tentar():
            barreira.wait()
            try:
                r.reservar('mesma')
                resultados.append(True)
            except SessaoOcupada:
                resultados.append(False)
        ts = [threading.Thread(target=tentar) for _ in range(16)]
        for t in ts: t.start()
        for t in ts: t.join()
        self.assertEqual(sum(resultados), 1)

    def test_json_atomico(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'sessao.json'
            gravar_json(p, {'rodadas': 1})
            with self.assertRaises(ValueError):
                gravar_json(p, {'rodadas': float('nan')})
            self.assertEqual(json.loads(p.read_text()), {'rodadas': 1})
            self.assertEqual(list(Path(d).iterdir()), [p])
            gravar_json(p, {'rodadas': 2})
            self.assertEqual(json.loads(p.read_text()), {'rodadas': 2})

    def test_host_origem(self):
        h = {'Host': '127.0.0.1:8841', 'Content-Type': 'application/json'}
        self.assertTrue(pedido_local(h, 8841, True))
        for alteracao in ({'Host':'evil.test:8841'}, {'Origin':'http://evil.test'},
                          {'Origin':'null'}, {'Sec-Fetch-Site':'cross-site'},
                          {'Sec-Fetch-Site':'same-site'}, {'Content-Type':'text/plain'}):
            self.assertFalse(pedido_local(h | alteracao, 8841, True))
        self.assertTrue(pedido_local(h | {'Origin':'http://127.0.0.1:8841'}, 8841, True))
        self.assertTrue(pedido_local({'Host':'localhost:8841'}, 8841))
