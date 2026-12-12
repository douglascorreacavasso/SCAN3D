from contextlib import closing
import json
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path
from qualidade.fila import Fila, FilaCheia


class FilaTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.arq = Path(self.tmp.name) / 'fila.sqlite3'

    def test_ordem_limite_e_persistencia(self):
        f = Fila(self.arq, limite=2)
        entrou, soltar = threading.Event(), threading.Event()
        ordem = []
        def um(t, log):
            ordem.append(1)
            log('checkpoint')
            entrou.set()
            if not soltar.wait(5):
                raise TimeoutError()
            t.update(estado='pronto', modelo={'vertices': [1,2,3]})
        def dois(t, log):
            ordem.append(2)
            t.update(estado='pronto')
        try:
            f.enviar('a', {'tipo':'video'}, um)
            self.assertTrue(entrou.wait(3))
            f.enviar('b', {}, dois)
            self.assertEqual(f.consultar('b')['fase'], 'aguardando')
            self.assertEqual(f.consultar('a')['passos'], ['checkpoint'])
            self.assertFalse(f.tem_vaga())
            with self.assertRaises(FilaCheia):
                f.enviar('c', {}, dois)
        finally:
            soltar.set()
            f.fechar()
        self.assertEqual(ordem, [1,2])
        f = Fila(self.arq)
        try:
            self.assertEqual(f.consultar('a')['modelo'], {'vertices':[1,2,3]})
            self.assertEqual(f.consultar('b')['fase'], 'concluida')
            self.assertEqual(len(f.listar()), 2)
            self.assertNotIn('modelo', f.listar()[0])
        finally:
            f.fechar()

    def test_interrupcao(self):
        f = Fila(self.arq)
        f.fechar()
        t = {'estado':'rodando','fase':'processando','inicio':1,'passos':['antes'],'sessao':'s'}
        with closing(sqlite3.connect(self.arq)) as db, db:
            db.execute('INSERT INTO tarefas VALUES (?,?,?,?)', ('x','rodando',1,json.dumps(t)))
        f = Fila(self.arq)
        try:
            r = f.consultar('x')
            self.assertEqual((r['estado'],r['fase']), ('erro','interrompida'))
            self.assertEqual(r['passos'], ['antes'])
            self.assertEqual(r['sessao'], 's')
        finally:
            f.fechar()

    def test_erro_e_liberacao(self):
        f = Fila(self.arq)
        liberada = threading.Event()
        def falha(t, log):
            raise RuntimeError('simulada')
        f.enviar('x', {}, falha, finalizar=liberada.set)
        f.fechar()
        self.assertTrue(liberada.is_set())
        self.assertEqual(f.consultar('x')['fase'], 'falhou')
        self.assertIn('simulada', f.consultar('x')['erro'])

    def test_resultado_invalido(self):
        f = Fila(self.arq)
        f.enviar('x', {}, lambda t, log: t.update(estado='pronto', modelo=float('nan')))
        f.fechar()
        self.assertEqual(f.consultar('x')['estado'], 'erro')
        self.assertNotIn('modelo', f.consultar('x'))

    def test_log_limitado(self):
        f = Fila(self.arq)
        def rodar(t, log):
            for i in range(120):
                log(i)
            t.update(estado='pronto')
        f.enviar('x', {}, rodar)
        f.fechar()
        self.assertEqual(f.consultar('x')['passos'], [str(i) for i in range(20,120)])
