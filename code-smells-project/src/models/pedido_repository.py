"""Persistência de pedidos.

`find_all` e `find_by_usuario` compartilham a mesma query com filtro opcional
(antes eram duas funções quase idênticas) e usam um único LEFT JOIN no lugar do
N+1 de 1 + N + N×M queries.
"""
import sqlite3

from .entities import ItemPedido, Pedido

_PEDIDO_COM_ITENS = """
    SELECT p.id            AS pedido_id,
           p.usuario_id    AS usuario_id,
           p.status        AS status,
           p.total         AS total,
           p.criado_em     AS criado_em,
           i.produto_id    AS produto_id,
           i.quantidade    AS quantidade,
           i.preco_unitario AS preco_unitario,
           pr.nome         AS produto_nome
    FROM pedidos p
    LEFT JOIN itens_pedido i ON i.pedido_id = p.id
    LEFT JOIN produtos pr    ON pr.id = i.produto_id
    {where}
    ORDER BY p.id, i.id
"""


class PedidoRepository:
    def _fetch_pedidos(
        self, conn: sqlite3.Connection, where: str, params: list
    ) -> list[Pedido]:
        rows = conn.execute(_PEDIDO_COM_ITENS.format(where=where), params).fetchall()

        pedidos: dict[int, dict] = {}
        for row in rows:
            pedido = pedidos.setdefault(
                row["pedido_id"],
                {
                    "id": row["pedido_id"],
                    "usuario_id": row["usuario_id"],
                    "status": row["status"],
                    "total": row["total"],
                    "criado_em": row["criado_em"],
                    "itens": [],
                },
            )
            if row["produto_id"] is not None:
                pedido["itens"].append(
                    ItemPedido(
                        produto_id=row["produto_id"],
                        quantidade=row["quantidade"],
                        preco_unitario=row["preco_unitario"],
                        produto_nome=row["produto_nome"] or "Desconhecido",
                    )
                )

        return [
            Pedido(
                id=p["id"],
                usuario_id=p["usuario_id"],
                status=p["status"],
                total=p["total"],
                criado_em=p["criado_em"],
                itens=tuple(p["itens"]),
            )
            for p in pedidos.values()
        ]

    def find_all(self, conn: sqlite3.Connection) -> list[Pedido]:
        return self._fetch_pedidos(conn, where="", params=[])

    def find_by_usuario(self, conn: sqlite3.Connection, usuario_id: int) -> list[Pedido]:
        return self._fetch_pedidos(
            conn, where="WHERE p.usuario_id = ?", params=[usuario_id]
        )

    def insert(
        self, conn: sqlite3.Connection, usuario_id: int, status: str, total: float
    ) -> int:
        cursor = conn.execute(
            "INSERT INTO pedidos (usuario_id, status, total) VALUES (?, ?, ?)",
            (usuario_id, status, total),
        )
        return cursor.lastrowid

    def insert_itens(
        self, conn: sqlite3.Connection, pedido_id: int, itens: list[ItemPedido]
    ) -> None:
        conn.executemany(
            "INSERT INTO itens_pedido (pedido_id, produto_id, quantidade, preco_unitario)"
            " VALUES (?, ?, ?, ?)",
            [
                (pedido_id, item.produto_id, item.quantidade, item.preco_unitario)
                for item in itens
            ],
        )

    def update_status(
        self, conn: sqlite3.Connection, pedido_id: int, status: str
    ) -> None:
        conn.execute(
            "UPDATE pedidos SET status = ? WHERE id = ?", (status, pedido_id)
        )

    def count(self, conn: sqlite3.Connection) -> int:
        return conn.execute("SELECT COUNT(*) FROM pedidos").fetchone()[0]

    def resumo_vendas(self, conn: sqlite3.Connection) -> dict:
        """Uma única query agregada no lugar dos cinco COUNT/SUM separados."""
        row = conn.execute(
            """
            SELECT COUNT(*)                                            AS total_pedidos,
                   COALESCE(SUM(total), 0)                             AS faturamento,
                   COALESCE(SUM(status = 'pendente'), 0)               AS pendentes,
                   COALESCE(SUM(status = 'aprovado'), 0)               AS aprovados,
                   COALESCE(SUM(status = 'cancelado'), 0)              AS cancelados
            FROM pedidos
            """
        ).fetchone()
        return {
            "total_pedidos": row["total_pedidos"],
            "faturamento": row["faturamento"],
            "pendentes": row["pendentes"],
            "aprovados": row["aprovados"],
            "cancelados": row["cancelados"],
        }
