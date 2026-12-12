import tempfile
import unittest
from pathlib import Path
from iniciar_scan3d import NUCLEO, MODULOS, pendencias


class InicializacaoTest(unittest.TestCase):
    def test_ausentes(self):
        with tempfile.TemporaryDirectory() as pasta:
            faltam = pendencias(Path(pasta), lambda _: None)
            self.assertEqual(len(faltam), 6 + len(NUCLEO) + len(MODULOS))
            self.assertIn('scan3d/modelagem.py', faltam)

    def test_arquivos_presentes(self):
        with tempfile.TemporaryDirectory() as pasta:
            raiz = Path(pasta)
            for nome in pendencias(raiz, lambda _: True):
                p = raiz / nome
                p.parent.mkdir(parents=True, exist_ok=True)
                p.touch()
            self.assertEqual(pendencias(raiz, lambda _: True), [])

    def test_dependencias_ausentes(self):
        with tempfile.TemporaryDirectory() as pasta:
            self.assertIn('dependência: cv2', pendencias(Path(pasta), lambda _: None))
