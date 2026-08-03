"""Relatório de vendas.

As faixas de desconto eram números soltos dentro da função que fazia os SELECTs.
Aqui a regra é uma constante nomeada e um método testável sem banco.
"""
from ..models.pedido_repository import PedidoRepository

# (faturamento mínimo, taxa de desconto)
FAIXAS_DESCONTO: tuple[tuple[float, float], ...] = (
    (10_000, 0.10),
    (5_000, 0.05),
    (1_000, 0.02),
)


class RelatorioService:
    def __init__(self, database, pedido_repository: PedidoRepository):
        self._db = database
        self._pedidos = pedido_repository

    @staticmethod
    def desconto_para(faturamento: float) -> float:
        for minimo, taxa in FAIXAS_DESCONTO:
            if faturamento > minimo:
                return faturamento * taxa
        return 0  # int, para o JSON sair como `0` e não `0.0`, igual ao legado

    def vendas(self) -> dict:
        with self._db.connection() as conn:
            resumo = self._pedidos.resumo_vendas(conn)

        faturamento = resumo["faturamento"]
        total_pedidos = resumo["total_pedidos"]
        desconto = self.desconto_para(faturamento)

        return {
            "total_pedidos": total_pedidos,
            "faturamento_bruto": round(faturamento, 2),
            "desconto_aplicavel": round(desconto, 2),
            "faturamento_liquido": round(faturamento - desconto, 2),
            "pedidos_pendentes": resumo["pendentes"],
            "pedidos_aprovados": resumo["aprovados"],
            "pedidos_cancelados": resumo["cancelados"],
            "ticket_medio": round(faturamento / total_pedidos, 2) if total_pedidos else 0,
        }


class HealthService:
    """Health check: conectividade e contagens. Nunca configuração nem segredo."""

    def __init__(self, database, produtos, usuarios, pedidos):
        self._db = database
        self._produtos = produtos
        self._usuarios = usuarios
        self._pedidos = pedidos

    def check(self) -> dict:
        with self._db.connection() as conn:
            return {
                "status": "ok",
                "database": "connected",
                "counts": {
                    "produtos": self._produtos.count(conn),
                    "usuarios": self._usuarios.count(conn),
                    "pedidos": self._pedidos.count(conn),
                },
                "versao": "1.0.0",
            }
