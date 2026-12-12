import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import cv2
from qualidade.checkpoints import CacheSIFT


def foto(seed=1):
    img = np.random.default_rng(seed).integers(0, 256, (160, 160, 3), dtype=np.uint8)
    return SimpleNamespace(img=img, mascara=np.ones(img.shape[:2], np.uint8))


def extrair(fotos, n):
    sift = cv2.SIFT_create(nfeatures=n, contrastThreshold=0.02)
    clahe = cv2.createCLAHE(2.0, (8, 8))
    for f in fotos:
        g = clahe.apply(cv2.cvtColor(f.img, cv2.COLOR_BGR2GRAY))
        r = max(3, int(0.02 * max(f.img.shape[:2])))
        mk = cv2.dilate(f.mascara * 255, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2*r+1, 2*r+1)))
        kp, d = sift.detectAndCompute(g, mk)
        if d is None or len(kp) < 8:
            f.kp, f.desc = np.zeros((0, 2), np.float32), np.zeros((0, 128), np.float32)
            continue
        d = d / (np.abs(d).sum(1, keepdims=True) + 1e-7)
        f.desc = np.sqrt(d).astype(np.float32)
        f.kp = np.array([p.pt for p in kp], np.float32)


class CheckpointTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.cache = CacheSIFT(self.tmp.name, 'v1')

    def test_reutilizar_e_acrescentar(self):
        a = foto()
        self.assertEqual(self.cache.aplicar([a], extrair)['calculadas'], 1)
        self.assertGreater(len(a.kp), 0)
        b, c = foto(), foto(2)
        def verificar(fs, n):
            self.assertEqual(fs, [c])
            extrair(fs, n)
        r = CacheSIFT(self.tmp.name, 'v1').aplicar([b,c], verificar)
        self.assertEqual(r, dict(reutilizadas=1, calculadas=1, gravadas=1))
        np.testing.assert_array_equal(a.kp, b.kp)
        np.testing.assert_array_equal(a.desc, b.desc)

    def test_invalidacao(self):
        a = foto()
        chave = self.cache.chave(a, 8000)
        self.assertNotEqual(chave, self.cache.chave(a, 1000))
        self.assertNotEqual(chave, CacheSIFT(self.tmp.name, 'v2').chave(a, 8000))
        a.mascara[0,0] = 0
        self.assertNotEqual(chave, self.cache.chave(a, 8000))
        self.assertNotEqual(chave, self.cache.chave(foto(2), 8000))

    def test_corrupcao(self):
        a = foto()
        p = Path(self.tmp.name)/(self.cache.chave(a,8000)+'.npz')
        p.write_bytes(b'corrompido')
        self.assertEqual(self.cache.aplicar([a], extrair)['calculadas'],1)
        self.assertEqual(self.cache.aplicar([foto()], extrair)['reutilizadas'],1)

    def test_limite(self):
        c = CacheSIFT(self.tmp.name, 'v1', limite=1)
        self.assertEqual(c.aplicar([foto()], extrair)['gravadas'],0)
        self.assertEqual(list(Path(self.tmp.name).iterdir()), [])

    def test_sem_diretorio(self):
        p = Path(self.tmp.name)/'arquivo'
        p.touch()
        c = CacheSIFT(p, 'v1')
        self.assertEqual(c.aplicar([foto()], extrair)['calculadas'],1)
