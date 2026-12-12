"""Cache descartável de características visuais; nunca contém objetos serializados."""
import hashlib
import os
from pathlib import Path
import tempfile
import zipfile

import numpy as np


class CacheSIFT:
    def __init__(self, pasta, versao, limite=256 * 1024**2):
        self.pasta = Path(pasta)
        self.versao = str(versao)
        self.limite = limite

    def chave(self, foto, n):
        h = hashlib.sha256(f'SIFT-v1:{self.versao}:{n}'.encode())
        for matriz in (foto.img, foto.mascara):
            a = np.ascontiguousarray(matriz)
            h.update(str((a.shape, a.dtype.str)).encode())
            h.update(memoryview(a).cast('B'))
        return h.hexdigest()

    @staticmethod
    def valido(kp, desc, n):
        return (kp.dtype == desc.dtype == np.float32 and kp.ndim == desc.ndim == 2
                and kp.shape[1] == 2 and desc.shape == (len(kp), 128)
                and len(kp) <= max(2*n, 16000) and np.isfinite(kp).all()
                and np.isfinite(desc).all())

    def ler(self, caminho, n):
        teto = max(2*n, 16000)*130*4 + 4096
        try:
            if caminho.stat().st_size > teto:
                return None
            with zipfile.ZipFile(caminho) as z:
                if sorted(z.namelist()) != ['desc.npy', 'kp.npy'] or sum(i.file_size for i in z.infolist()) > teto:
                    return None
            with np.load(caminho, allow_pickle=False) as data:
                kp, desc = data['kp'], data['desc']
            if self.valido(kp, desc, n):
                return kp, desc
        except (OSError, ValueError, KeyError, EOFError, zipfile.BadZipFile, OverflowError):
            pass
        return None

    def gravar(self, caminho, foto, n):
        tmp = None
        try:
            if not self.valido(foto.kp, foto.desc, n):
                return False
            self.pasta.mkdir(parents=True, exist_ok=True)
            usado = sum(p.stat().st_size for p in self.pasta.glob('*.npz') if p.is_file())
            if usado + foto.kp.nbytes + foto.desc.nbytes + 1024 > self.limite:
                return False
            with tempfile.NamedTemporaryFile(dir=self.pasta, prefix='.sift-', delete=False) as f:
                tmp = Path(f.name)
                np.savez(f, kp=foto.kp, desc=foto.desc)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, caminho)
            return True
        except OSError:
            return False
        finally:
            if tmp is not None:
                try:
                    tmp.unlink(missing_ok=True)
                except OSError:
                    pass

    def aplicar(self, fotos, extrair, n=8000):
        faltam = []
        hits = 0
        for foto in fotos:
            caminho = self.pasta / (self.chave(foto, n) + '.npz')
            dado = self.ler(caminho, n)
            if dado is None:
                faltam.append((foto, caminho))
            else:
                foto.kp, foto.desc = dado
                hits += 1
        gravados = 0
        if faltam:
            extrair([f for f, _ in faltam], n)
            for foto, caminho in faltam:
                gravados += self.gravar(caminho, foto, n)
        return dict(reutilizadas=hits, calculadas=len(faltam), gravadas=gravados)
