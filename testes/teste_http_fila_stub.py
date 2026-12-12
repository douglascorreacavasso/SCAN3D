"""Exercita fila, rotas e reinício via HTTP; os motores são simulados."""
import http.client
import importlib.util
import json
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest.mock import patch


class HTTPFilaTest(unittest.TestCase):
    def test_video_e_historico(self):
        fake = types.ModuleType('scan3d')
        for m in ('contorno','escanear','linhas','modelagem','reconstrucao'):
            setattr(fake,m,types.ModuleType(m))
        class Malha:
            def para_visor(self): return {'vertices':[1,2,3]}
        fake.escanear.escanear = lambda *a, **kw: (Malha(), {'medidas':{}})
        fake.reconstrucao.malha_evidencia = lambda m: m
        spec = importlib.util.spec_from_file_location('servidor_fila_teste', Path(__file__).resolve().parents[1]/'app/servidor.py')
        s = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {'scan3d':fake, 'cv2':types.ModuleType('cv2'), 'numpy':types.ModuleType('numpy')}):
            spec.loader.exec_module(s)
        with tempfile.TemporaryDirectory() as tmp:
            s.SAIDA = tmp
            s._grafo = lambda *a: None
            video = Path(tmp)/'objeto.mp4'
            video.touch()
            srv = s.ThreadingHTTPServer(('127.0.0.1',0),s.H)
            s.PORTA = srv.server_port
            thread = threading.Thread(target=srv.serve_forever,daemon=True)
            thread.start()
            def req(path, data=None):
                c = http.client.HTTPConnection('127.0.0.1',s.PORTA,timeout=3)
                try:
                    c.request('GET' if data is None else 'POST',path,body=None if data is None else json.dumps(data),headers={'Content-Type':'application/json'})
                    r=c.getresponse()
                    return r.status,json.loads(r.read())
                finally: c.close()
            try:
                status,d=req('/api/video',{'caminho':str(video)})
                self.assertEqual(status,200)
                tid=d['tarefa']
                for _ in range(100):
                    status,t=req('/api/tarefa?id='+tid)
                    self.assertEqual(status,200)
                    if t['estado']!='rodando': break
                    time.sleep(.02)
                self.assertEqual(t['fase'],'concluida')
                self.assertEqual(t['modelo'],{'vertices':[1,2,3]})
                self.assertEqual(req('/api/tarefas')[1][0]['id'],tid)
                self.assertEqual(req('/saida/_tarefas.sqlite3')[0],404)
                s.FILA.fechar()
                s.FILA=None
                self.assertEqual(req('/api/tarefa?id='+tid)[1]['fase'],'concluida')
            finally:
                srv.shutdown();srv.server_close();thread.join()
                if s.FILA is not None: s.FILA.fechar()
