import json
import tempfile
import unittest
from pathlib import Path
from qualidade.calibracao import estado_historico, meta_atingida, sem_regressao


class CalibracaoTest(unittest.TestCase):
    def test_meta_completa(self):
        self.assertTrue(meta_atingida({'a': {'dentro_pct': 100}}, ['a']))

    def test_meta_sem_caso(self):
        self.assertFalse(meta_atingida({}, []))

    def test_meta_incompleta(self):
        self.assertFalse(meta_atingida({'a': {'dentro_pct': 100}}, ['a', 'b']))

    def test_meta_invalida(self):
        for valor in (float('nan'), float('inf'), -1, 101, True, '100', None):
            with self.subTest(valor=valor):
                self.assertFalse(meta_atingida({'a': {'dentro_pct': valor}}, ['a']))

    def test_regressao(self):
        self.assertFalse(sem_regressao({'dentro_pct': 90}, {'dentro_pct': 89.99}))
        self.assertTrue(sem_regressao({'dentro_pct': 90}, {'dentro_pct': 90}))

    def test_historico(self):
        with tempfile.TemporaryDirectory() as raiz:
            self.assertEqual(estado_historico(raiz)['estado'], 'sem_dados')
            p = Path(raiz) / 'DADOS' / 'laco_professor' / 'estado.json'
            p.parent.mkdir(parents=True)
            p.write_text('{', encoding='utf-8')
            self.assertEqual(estado_historico(raiz)['estado'], 'invalido')
            p.write_text(json.dumps({'notas': {'a': {'dentro_pct': 100}, 'b': None}}), encoding='utf-8')
            r = estado_historico(raiz)
            self.assertEqual(r['notas'], {'a': 100.0, 'b': None})
            self.assertFalse(r['homologado'])
