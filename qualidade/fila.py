"""Fila local persistente. Um executor por processo; não reexecuta tarefas interrompidas."""
import json
import sqlite3
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path


class FilaCheia(ValueError):
    pass


class Fila:
    def __init__(self, arquivo, limite=8):
        self.arquivo = str(arquivo)
        Path(arquivo).parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.vagas = threading.BoundedSemaphore(limite)
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix='scan3d')
        with self._db() as db:
            db.execute('CREATE TABLE IF NOT EXISTS tarefas (id TEXT PRIMARY KEY, estado TEXT NOT NULL, inicio REAL NOT NULL, dados TEXT NOT NULL)')
            for tid, raw in db.execute("SELECT id,dados FROM tarefas WHERE estado='rodando'").fetchall():
                t = json.loads(raw)
                t.update(estado='erro', fase='interrompida', erro='Processamento interrompido. Entradas e arquivos parciais preservados; reenvie a sessão para repetir.', fim=time.time())
                self._salvar(db, tid, t)

    @contextmanager
    def _db(self):
        db = sqlite3.connect(self.arquivo, timeout=15)
        try:
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def _salvar(db, tid, t):
        db.execute('INSERT OR REPLACE INTO tarefas VALUES (?,?,?,?)', (tid, t['estado'], t['inicio'], json.dumps(t, ensure_ascii=False, allow_nan=False)))

    def consultar(self, tid):
        with self.lock, self._db() as db:
            row = db.execute('SELECT dados FROM tarefas WHERE id=?', (tid,)).fetchone()
        return json.loads(row[0]) if row else None

    def listar(self):
        with self.lock, self._db() as db:
            campos = ('estado','fase','inicio','fim','sessao','erro','tipo')
            cols = ','.join("json_extract(dados, '$." + k + "')" for k in campos)
            rows = db.execute('SELECT id,' + cols + ' FROM tarefas ORDER BY inicio DESC LIMIT 50').fetchall()
        return [dict(id=row[0], **{k: v for k, v in zip(campos, row[1:]) if v is not None}) for row in rows]

    def tem_vaga(self):
        if not self.vagas.acquire(blocking=False):
            return False
        self.vagas.release()
        return True

    def enviar(self, tid, dados, executar, finalizar=lambda: None):
        if not self.vagas.acquire(blocking=False):
            raise FilaCheia('Fila cheia. Aguarde uma tarefa terminar.')
        t = dict(dados, estado='rodando', fase='aguardando', inicio=time.time(), passos=[])
        try:
            with self.lock, self._db() as db:
                if db.execute('SELECT 1 FROM tarefas WHERE id=?', (tid,)).fetchone():
                    raise ValueError('identificador de tarefa já usado')
                self._salvar(db, tid, t)
            self.executor.submit(self._rodar, tid, t, executar, finalizar)
        except BaseException:
            self.vagas.release()
            raise

    def _rodar(self, tid, t, executar, finalizar):
        def salvar():
            with self.lock, self._db() as db:
                self._salvar(db, tid, t)

        def log(s):
            t['passos'] = (t['passos'] + [str(s)[:300]])[-100:]
            salvar()

        try:
            t['fase'] = 'processando'
            salvar()
            executar(t, log)
            if t['estado'] != 'pronto':
                t.update(estado='erro', fase='falhou', erro=t.get('erro', 'Tarefa sem resultado válido'))
            else:
                t['fase'] = 'concluida'
        except Exception as ex:
            t.update(estado='erro', fase='falhou', erro=f'{type(ex).__name__}: {ex}'[:500])
        finally:
            try:
                t['fim'] = time.time()
                try:
                    salvar()
                except (ValueError, TypeError, OverflowError):
                    t = {k: t[k] for k in ('inicio','fim','passos','pasta','sessao','tipo') if k in t}
                    t.update(estado='erro', fase='falhou', erro='Resultado não serializável; arquivos preservados.')
                    salvar()
            finally:
                try:
                    finalizar()
                finally:
                    self.vagas.release()

    def fechar(self):
        self.executor.shutdown(wait=True)
