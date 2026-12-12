"""Inicializador de desenvolvimento do SCAN3D; não é instalador."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from urllib.request import urlopen
import webbrowser

ROOT = Path(__file__).resolve().parent
MODULOS = ('numpy', 'cv2', 'scipy', 'skimage', 'shapely')
NUCLEO = ('__init__', '_blender_dentro', 'aprendizado', 'blender', 'blender_servidor',
          'blender_vivo', 'contorno', 'escanear', 'fatiador', 'ficha', 'fotogrametria',
          'gabaritos', 'galeria', 'linhas', 'minerar', 'modelagem', 'rastreio',
          'reconstrucao', 'render', 'retificar')


def pendencias(raiz=ROOT, localizar=importlib.util.find_spec):
    arquivos = ['app/servidor.py', 'app/web/index.html', 'app/web/vendor/three/three.module.min.js', 'qualidade/calibracao.py', 'qualidade/sessao.py', 'qualidade/fila.py', 'qualidade/checkpoints.py']
    arquivos += [f'scan3d/{nome}.py' for nome in NUCLEO]
    faltam = [p for p in arquivos if not (raiz / p).is_file()]
    faltam += [f'dependência: {m}' for m in MODULOS if localizar(m) is None]
    return faltam


def ping(url):
    try:
        with urlopen(url + '/api/ping', timeout=1) as resposta:
            dados = json.loads(resposta.read(4096))
        return isinstance(dados, dict) and dados.get('ok') is True and dados.get('programa') == 'SCAN3D'
    except (OSError, ValueError):
        return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Verificar arquivos e dependências sem iniciar o servidor')
    parser.add_argument('--sem-navegador', action='store_true')
    args = parser.parse_args()
    faltam = pendencias()
    if faltam:
        print('Componentes ausentes:\n- ' + '\n- '.join(faltam), file=sys.stderr)
        return 2
    if args.check:
        print('Arquivos e dependências localizados; funcionamento ainda não homologado.')
        return 0
    try:
        porta = int(os.environ.get('SCAN3D_PORTA', '8841'))
        if not 1 <= porta <= 65535:
            raise ValueError
    except ValueError:
        print('SCAN3D_PORTA inválida.', file=sys.stderr)
        return 2
    url = f'http://127.0.0.1:{porta}'
    if ping(url):
        if not args.sem_navegador:
            webbrowser.open(url)
        return 0
    env = os.environ.copy()
    env.setdefault('SCAN3D_IMPRESSORA_DIR', str(ROOT / 'PARA_IMPRESSORA'))
    processo = subprocess.Popen([sys.executable, '-X', 'utf8', str(ROOT / 'app' / 'servidor.py')], cwd=ROOT, env=env)
    try:
        for _ in range(60):
            if processo.poll() is not None:
                print('Servidor encerrou antes de responder.', file=sys.stderr)
                return 1
            if ping(url):
                print(f'SCAN3D: {url}')
                if not args.sem_navegador:
                    webbrowser.open(url)
                return processo.wait()
            time.sleep(0.25)
        print('Servidor não confirmou a inicialização.', file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    finally:
        if processo.poll() is None:
            processo.terminate()
            try:
                processo.wait(timeout=5)
            except subprocess.TimeoutExpired:
                processo.kill()
                processo.wait()


if __name__ == '__main__':
    raise SystemExit(main())
