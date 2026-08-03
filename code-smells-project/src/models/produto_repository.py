"""Persistência de produtos.

Todo statement é parametrizado. Filtros dinâmicos montam a lista de cláusulas;
os valores nunca entram na string SQL.
"""
import sqlite3

from .entities import Produto

_COLUNAS = "id, nome, descricao, preco, estoque, categoria, ativo, criado_em"


class ProdutoRepository:
    def find_all(
        self, conn: sqlite3.Connection, limit: int, offset: int = 0
    ) -> list[Produto]:
        rows = conn.execute(
            f"SELECT {_COLUNAS} FROM produtos ORDER BY id LIMIT ? OFFSET ?",
            (limit, offset),
        ).fetchall()
        return [Produto.from_row(row) for row in rows]

    def find_by_id(self, conn: sqlite3.Connection, produto_id: int) -> Produto | None:
        row = conn.execute(
            f"SELECT {_COLUNAS} FROM produtos WHERE id = ?", (produto_id,)
        ).fetchone()
        return Produto.from_row(row) if row else None

    def find_many_by_ids(
        self, conn: sqlite3.Connection, produto_ids: list[int]
    ) -> dict[int, Produto]:
        """Carrega vários produtos em uma query — evita o N+1 na criação do pedido."""
        if not produto_ids:
            return {}
        placeholders = ",".join("?" for _ in produto_ids)
        rows = conn.execute(
            f"SELECT {_COLUNAS} FROM produtos WHERE id IN ({placeholders})",
            produto_ids,
        ).fetchall()
        return {row["id"]: Produto.from_row(row) for row in rows}

    def search(
        self,
        conn: sqlite3.Connection,
        termo: str | None,
        categoria: str | None,
        preco_min: float | None,
        preco_max: float | None,
        limit: int,
        offset: int = 0,
    ) -> list[Produto]:
        clauses = ["1=1"]
        params: list = []
        if termo:
            clauses.append("(nome LIKE ? OR descricao LIKE ?)")
            params.extend([f"%{termo}%", f"%{termo}%"])
        if categoria:
            clauses.append("categoria = ?")
            params.append(categoria)
        if preco_min is not None:
            clauses.append("preco >= ?")
            params.append(preco_min)
        if preco_max is not None:
            clauses.append("preco <= ?")
            params.append(preco_max)
        params.extend([limit, offset])

        rows = conn.execute(
            f"SELECT {_COLUNAS} FROM produtos WHERE {' AND '.join(clauses)}"
            " ORDER BY id LIMIT ? OFFSET ?",
            params,
        ).fetchall()
        return [Produto.from_row(row) for row in rows]

    def insert(
        self,
        conn: sqlite3.Connection,
        nome: str,
        descricao: str,
        preco: float,
        estoque: int,
        categoria: str,
    ) -> int:
        cursor = conn.execute(
            "INSERT INTO produtos (nome, descricao, preco, estoque, categoria)"
            " VALUES (?, ?, ?, ?, ?)",
            (nome, descricao, preco, estoque, categoria),
        )
        return cursor.lastrowid

    def update(
        self,
        conn: sqlite3.Connection,
        produto_id: int,
        nome: str,
        descricao: str,
        preco: float,
        estoque: int,
        categoria: str,
    ) -> None:
        conn.execute(
            "UPDATE produtos SET nome = ?, descricao = ?, preco = ?, estoque = ?,"
            " categoria = ? WHERE id = ?",
            (nome, descricao, preco, estoque, categoria, produto_id),
        )

    def delete(self, conn: sqlite3.Connection, produto_id: int) -> None:
        conn.execute("DELETE FROM produtos WHERE id = ?", (produto_id,))

    def decrement_stock(
        self, conn: sqlite3.Connection, produto_id: int, quantidade: int
    ) -> None:
        """Baixa condicional: o WHERE impede estoque negativo sob concorrência."""
        cursor = conn.execute(
            "UPDATE produtos SET estoque = estoque - ? WHERE id = ? AND estoque >= ?",
            (quantidade, produto_id, quantidade),
        )
        if cursor.rowcount == 0:
            raise ValueError(f"estoque insuficiente para o produto {produto_id}")

    def count(self, conn: sqlite3.Connection) -> int:
        return conn.execute("SELECT COUNT(*) FROM produtos").fetchone()[0]
