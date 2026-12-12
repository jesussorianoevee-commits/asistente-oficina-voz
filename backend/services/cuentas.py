"""Cuentas gratuitas y sin registro: un token en cookie identifica a la persona; guarda su modo y sus archivos (SQLite)."""

import os
import sqlite3
import time
from contextlib import closing, contextmanager
from hashlib import sha256
from pathlib import Path
from secrets import token_urlsafe

MODES = ("visual", "voz")
MAX_USERS, MAX_FILES = 5000, 20  # ponytail: tope fijo; mover a Postgres/limpieza por antigüedad si crece


class Accounts:
    def __init__(self, path=None):
        self.path = path or os.environ.get("OFICINA_DB", "data/oficina.db")
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self._db() as db:
            db.executescript(
                "CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY, mode TEXT, created INTEGER);"
                "CREATE TABLE IF NOT EXISTS files(id TEXT PRIMARY KEY, user TEXT NOT NULL, name TEXT NOT NULL,"
                " data BLOB NOT NULL, created INTEGER);"
            )

    @contextmanager
    def _db(self):
        # El contexto de SQLite confirma la transacción, pero deja el archivo abierto.
        with closing(sqlite3.connect(self.path, timeout=10)) as db, db:
            yield db

    @staticmethod
    def _id(token):
        return sha256(token.encode()).hexdigest() if isinstance(token, str) and 0 < len(token) <= 128 else None

    def get(self, token):
        """Devuelve {mode} o None si el token no es de ninguna cuenta."""
        uid = self._id(token)
        with self._db() as db:
            row = uid and db.execute("SELECT mode FROM users WHERE id=?", (uid,)).fetchone()
        return {"mode": row[0]} if row else None

    def create(self):
        """Devuelve el token nuevo, o None si se alcanzó el límite de cuentas."""
        with self._db() as db:
            if db.execute("SELECT COUNT(*) FROM users").fetchone()[0] >= MAX_USERS:
                return None
            token = token_urlsafe(32)
            db.execute("INSERT INTO users VALUES(?,?,?)", (self._id(token), None, int(time.time())))
        return token

    def set_mode(self, token, mode):
        uid = self._id(token)
        with self._db() as db:
            return mode in MODES and bool(uid) and db.execute("UPDATE users SET mode=? WHERE id=?", (mode, uid)).rowcount == 1

    def save_file(self, token, name, data):
        uid = self._id(token)
        if not self.get(token):
            return
        with self._db() as db:
            db.execute("INSERT INTO files VALUES(?,?,?,?,?)", (token_urlsafe(18), uid, name, data, int(time.time())))
            db.execute("DELETE FROM files WHERE user=? AND id NOT IN "
                       "(SELECT id FROM files WHERE user=? ORDER BY created DESC, rowid DESC LIMIT ?)", (uid, uid, MAX_FILES))

    def files(self, token):
        uid = self._id(token)
        with self._db() as db:
            rows = uid and db.execute("SELECT id, name, created FROM files WHERE user=? ORDER BY created DESC, rowid DESC", (uid,)).fetchall()
        return [{"id": i, "filename": n, "created": c} for i, n, c in rows or []]

    def file(self, token, file_id):
        uid = self._id(token)
        with self._db() as db:
            row = uid and db.execute("SELECT name, data FROM files WHERE id=? AND user=?", (file_id, uid)).fetchone()
        return (row[0], bytes(row[1])) if row else None

    def delete(self, token):
        """Elimina la cuenta y todos sus archivos guardados (equipos compartidos)."""
        uid = self._id(token)
        if not uid:
            return False
        with self._db() as db:
            db.execute("DELETE FROM files WHERE user=?", (uid,))
            return db.execute("DELETE FROM users WHERE id=?", (uid,)).rowcount == 1
