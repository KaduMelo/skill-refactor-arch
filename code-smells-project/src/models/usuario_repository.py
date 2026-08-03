"""Persistência de usuários.

A verificação de senha deixou de acontecer dentro da query: o repositório
devolve o usuário pelo e-mail e a comparação do hash é feita no serviço.
"""
import sqlite3

from .entities import Usuario

_COLUNAS = "id, nome, email, senha, tipo, criado_em"


class UsuarioRepository:
    def find_all(self, conn: sqlite3.Connection, limit: int, offset: int = 0) -> list[Usuario]:
        rows = conn.execute(
            f"SELECT {_COLUNAS} FROM usuarios ORDER BY id LIMIT ? OFFSET ?",
            (limit, offset),
        ).fetchall()
        return [Usuario.from_row(row) for row in rows]

    def find_by_id(self, conn: sqlite3.Connection, usuario_id: int) -> Usuario | None:
        row = conn.execute(
            f"SELECT {_COLUNAS} FROM usuarios WHERE id = ?", (usuario_id,)
        ).fetchone()
        return Usuario.from_row(row) if row else None

    def find_by_email(self, conn: sqlite3.Connection, email: str) -> Usuario | None:
        row = conn.execute(
            f"SELECT {_COLUNAS} FROM usuarios WHERE email = ?", (email,)
        ).fetchone()
        return Usuario.from_row(row) if row else None

    def insert(
        self,
        conn: sqlite3.Connection,
        nome: str,
        email: str,
        senha_hash: str,
        tipo: str = "cliente",
    ) -> int:
        cursor = conn.execute(
            "INSERT INTO usuarios (nome, email, senha, tipo) VALUES (?, ?, ?, ?)",
            (nome, email, senha_hash, tipo),
        )
        return cursor.lastrowid

    def count(self, conn: sqlite3.Connection) -> int:
        return conn.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0]
