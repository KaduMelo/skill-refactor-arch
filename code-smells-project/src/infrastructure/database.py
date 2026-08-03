"""Acesso ao SQLite.

Substitui o singleton global de conexão: cada operação abre a sua conexão e a
fecha, com commit em sucesso e rollback em exceção. O objeto `Database` é
criado uma única vez no composition root e injetado nos repositórios.
"""
import sqlite3
from contextlib import contextmanager
from typing import Iterator


class Database:
    def __init__(self, path: str):
        self._path = path

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        """Conexão transacional: commit no fim do bloco, rollback em exceção."""
        conn = sqlite3.connect(self._path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
