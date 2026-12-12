"""Testa o servidor HTTP recuperado sem executar motores de reconstrução."""
import http.client
import importlib.util
import sys
import threading
import types
import unittest
from pathlib import Path
from unittest.mock import patch


class HTTPTest(unittest.TestCase):
    def test_politica_http(self):
        fake = types.ModuleType('scan3d')
        for m in ('contorno', 'escanear', 'linhas', 'modelagem', 'reconstrucao'):
            setattr(fake, m, types.ModuleType(m))
        spec = importlib.util.spec_from_file_location('servidor_teste', Path(__file__).resolve().parents[1] / 'app' / 'servidor.py')
        s = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {'scan3d': fake, 'cv2': types.ModuleType('cv2'), 'numpy': types.ModuleType('numpy')}):
            spec.loader.exec_module(s)
        srv = s.ThreadingHTTPServer(('127.0.0.1', 0), s.H)
        s.PORTA = srv.server_port
        s.ROTAS['/api/teste'] = lambda d: d
        def ocupada(d):
            raise s.SessaoOcupada('ocupada')
        s.ROTAS['/api/ocupada'] = ocupada
        thread = threading.Thread(target=srv.serve_forever, daemon=True)
        thread.start()
        casos = [
            ('GET', '/api/ping', {}, None, 200),
            ('GET', '/api/ping', {'Host':'evil.test'}, None, 403),
            ('POST', '/api/teste', {'Content-Type':'text/plain'}, '{}', 403),
            ('POST', '/api/teste', {'Content-Type':'application/json','Origin':'http://evil.test'}, '{}', 403),
            ('POST', '/api/teste', {'Content-Type':'application/json'}, '{"a":1}', 200),
            ('POST', '/api/ocupada', {'Content-Type':'application/json'}, '{}', 409),
        ]
        try:
            for method, path, headers, body, esperado in casos:
                with self.subTest(method=method, path=path, headers=headers):
                    c = http.client.HTTPConnection('127.0.0.1', s.PORTA, timeout=3)
                    try:
                        c.request(method, path, body=body, headers=headers)
                        r = c.getresponse()
                        r.read()
                        self.assertEqual(r.status, esperado)
                    finally:
                        c.close()
        finally:
            srv.shutdown()
            srv.server_close()
            thread.join()
