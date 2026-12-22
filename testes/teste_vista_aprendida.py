import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock,patch
import numpy as np
from scan3d import aprendizado
from scan3d import vista_aprendida as V
from scan3d import escanear


class VistaAprendidaTest(unittest.TestCase):
    def test_distancia_equivalencia_ortografica(self):
        self.assertEqual(V.distancia(180,0),0)
        self.assertEqual(V.distancia(0,90),90)
        self.assertEqual(V.distancia(-15,15),30)

    def test_adaptador_gep_so_prova(self):
        g=MagicMock();g.lote.return_value=contextlib.nullcontext()
        with patch.object(aprendizado,"_gep",return_value=g):
            aprendizado.registrar_prova_proxima_vista(.01,.02)
            g.episodio.assert_called_once()
            g.fechar.assert_called_once()
            with self.assertRaises(ValueError):aprendizado.registrar_prova_proxima_vista(float("nan"),0)
        self.assertNotIn("verdade",str(g.episodio.call_args))

    def test_cli_opt_in_exige_angulos_reais(self):
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):escanear.main(["ignorado","ignorado","--proxima-vista-modelo","nada"])
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/"a.json";f.write_text(json.dumps([0,75,100]))
            with patch.object(escanear,"escanear",return_value=(None,dict(fidelidade_media_pct=0,angulos="informados",malha={},segundos_total=0))) as fn, contextlib.redirect_stdout(io.StringIO()):
                escanear.main(["ignorado",d,"--proxima-vista-modelo","modelo.json","--sem-simetria","--pitch","0","--angulos-json",str(f)])
                self.assertEqual(fn.call_args.kwargs["angulos"],[0,75,100])
                self.assertIs(fn.call_args.kwargs["simetria"],False)
                self.assertEqual(fn.call_args.kwargs["modelo_proxima_vista"],"modelo.json")
