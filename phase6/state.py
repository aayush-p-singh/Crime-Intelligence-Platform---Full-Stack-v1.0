"""SQLite execution journal plus an OS-owned lock, independent of Flask reloaders."""
import contextlib
import json
import os
import sqlite3
import time
import uuid
from pathlib import Path

from recovery.assets import ROOT

LOCAL = ROOT / '.recovery-local/phase6'


class Busy(RuntimeError):
    pass


class Cancelled(RuntimeError):
    pass


class State:
    def __init__(self, home=LOCAL):
        self.home = Path(home)
        self.home.mkdir(parents=True, exist_ok=True)
        self.path = self.home / 'cade.sqlite3'
        with self.db() as db:
            db.executescript('''CREATE TABLE IF NOT EXISTS kv(key TEXT PRIMARY KEY,value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY,started REAL,finished REAL,stage TEXT,outcome TEXT,detail TEXT);
            CREATE TABLE IF NOT EXISTS sources(id TEXT PRIMARY KEY,value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS candidates(hash TEXT PRIMARY KEY,value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,at REAL,event TEXT,detail TEXT);''')

    @contextlib.contextmanager
    def db(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.execute('PRAGMA journal_mode=WAL')
        db.execute('PRAGMA synchronous=FULL')
        try:
            with db:
                yield db
        finally:
            db.close()

    def get(self, key, default=None):
        with self.db() as db:
            row = db.execute('SELECT value FROM kv WHERE key=?', (key,)).fetchone()
        return json.loads(row[0]) if row else default

    def put(self, key, value):
        with self.db() as db:
            db.execute('INSERT OR REPLACE INTO kv VALUES(?,?)', (key, json.dumps(value)))

    def rows(self, table):
        if table not in ('sources', 'candidates'):
            raise ValueError('Invalid journal table')
        with self.db() as db:
            return [json.loads(row[0]) for row in db.execute(f'SELECT value FROM {table} ORDER BY 1')]

    def save(self, table, key, value):
        if table not in ('sources', 'candidates'):
            raise ValueError('Invalid journal table')
        with self.db() as db:
            db.execute(f'INSERT OR REPLACE INTO {table} VALUES(?,?)', (key, json.dumps(value)))

    def event(self, event, **detail):
        with self.db() as db:
            db.execute('INSERT INTO audit(at,event,detail) VALUES(?,?,?)', (time.time(), event, json.dumps(detail)))
            db.execute('DELETE FROM audit WHERE id NOT IN (SELECT id FROM audit ORDER BY id DESC LIMIT 2000)')

    def checkpoint(self, run, stage, **detail):
        self.check_cancelled()
        with self.db() as db:
            db.execute('UPDATE runs SET stage=?,detail=? WHERE id=?', (stage, json.dumps(detail), run))
        self.event(stage, run=run, **detail)

    def check_cancelled(self):
        if self.get('emergencyStop', False) or self.get('cancel', False):
            raise Cancelled('CADE stopped by owner')

    def history(self, limit=20):
        if not 1 <= limit <= 100:
            raise ValueError('History limit must be 1-100')
        with self.db() as db:
            return [dict(zip(('id','started','finished','stage','outcome','detail'), row)) for row in
                    db.execute('SELECT * FROM runs ORDER BY started DESC LIMIT ?', (limit,))]

    @contextlib.contextmanager
    def worker_lock(self):
        with (self.home/'scheduler.lock').open('a+b') as lock:
            lock.seek(0,2)
            if lock.tell()==0:lock.write(b'0');lock.flush()
            lock.seek(0)
            try:
                if os.name=='nt':
                    import msvcrt
                    msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
                else:
                    import fcntl
                    fcntl.flock(lock.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
            except OSError:raise Busy('A CADE scheduler is already running') from None
            try:yield
            finally:
                lock.seek(0)
                if os.name=='nt':msvcrt.locking(lock.fileno(),msvcrt.LK_UNLCK,1)
                else:fcntl.flock(lock.fileno(),fcntl.LOCK_UN)

    @contextlib.contextmanager
    def run(self):
        """Kernel releases the lock after crashes; stale DB rows are never lock authority."""
        self.check_cancelled()
        with (self.home / 'worker.lock').open('a+b') as lock:
            lock.seek(0,2)
            if lock.tell() == 0:
                lock.write(b'0'); lock.flush()
            lock.seek(0)
            try:
                if os.name == 'nt':
                    import msvcrt
                    msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except (OSError, BlockingIOError):
                raise Busy('Another CADE run owns the lock') from None
            identifier = str(uuid.uuid4())
            try:
                with self.db() as db:
                    db.execute("UPDATE runs SET finished=?,outcome='interrupted',stage='restart-recovery' WHERE finished IS NULL", (time.time(),))
                    db.execute('INSERT INTO runs VALUES(?,?,NULL,?,?,?)', (identifier,time.time(),'starting','running','{}'))
                yield identifier
            except BaseException as error:
                with self.db() as db:
                    db.execute('UPDATE runs SET finished=?,outcome=? WHERE id=?', (time.time(),'cancelled' if isinstance(error, Cancelled) else 'failed',identifier))
                raise
            else:
                with self.db() as db:
                    db.execute("UPDATE runs SET finished=?,outcome='completed',stage='complete' WHERE id=?", (time.time(),identifier))
                    db.execute('DELETE FROM runs WHERE id NOT IN (SELECT id FROM runs ORDER BY started DESC LIMIT 500)')
            finally:
                lock.seek(0)
                if os.name == 'nt':
                    msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    fcntl.flock(lock.fileno(), fcntl.LOCK_UN)
