"""Regras de pedido.

Validação de estoque, cálculo do total, gravação dos itens e baixa de estoque
acontecem dentro de **uma única transação**: qualquer exceção reverte tudo.
"""
from ..errors import BusinessRuleError, ValidationError
from ..models.entities import ItemPedido, Pedido, STATUS_PEDIDO, STATUS_PEDIDO_INICIAL
from ..models.pedido_repository import PedidoRepository
from ..models.produto_repository import ProdutoRepository
from .notification_service import NotificationService


class PedidoService:
    def __init__(
        self,
        database,
        pedido_repository: PedidoRepository,
        produto_repository: ProdutoRepository,
        notifications: NotificationService,
    ):
        self._db = database
        self._pedidos = pedido_repository
        self._produtos = produto_repository
        self._notifications = notifications

    def listar(self) -> list[Pedido]:
        with self._db.connection() as conn:
            return self._pedidos.find_all(conn)

    def listar_por_usuario(self, usuario_id: int) -> list[Pedido]:
        with self._db.connection() as conn:
            return self._pedidos.find_by_usuario(conn, usuario_id)

    def criar(self, usuario_id: int, itens_solicitados: list[dict]) -> dict:
        with self._db.connection() as conn:
            produtos = self._produtos.find_many_by_ids(
                conn, [item["produto_id"] for item in itens_solicitados]
            )

            itens: list[ItemPedido] = []
            total = 0.0
            for solicitado in itens_solicitados:
                produto = produtos.get(solicitado["produto_id"])
                if produto is None:
                    raise BusinessRuleError(
                        f"Produto {solicitado['produto_id']} não encontrado"
                    )
                if not produto.tem_estoque_para(solicitado["quantidade"]):
                    raise BusinessRuleError(
                        f"Estoque insuficiente para {produto.nome}"
                    )
                itens.append(
                    ItemPedido(
                        produto_id=produto.id,
                        quantidade=solicitado["quantidade"],
                        preco_unitario=produto.preco,
                        produto_nome=produto.nome,
                    )
                )
                total += produto.preco * solicitado["quantidade"]

            pedido_id = self._pedidos.insert(
                conn, usuario_id, STATUS_PEDIDO_INICIAL, total
            )
            self._pedidos.insert_itens(conn, pedido_id, itens)
            for item in itens:
                try:
                    self._produtos.decrement_stock(conn, item.produto_id, item.quantidade)
                except ValueError as exc:
                    # A baixa condicional falhou entre a leitura e a escrita —
                    # a transação inteira é revertida pelo context manager.
                    raise BusinessRuleError(str(exc)) from exc

        self._notifications.pedido_criado(pedido_id, usuario_id)
        return {"pedido_id": pedido_id, "total": total}

    def atualizar_status(self, pedido_id: int, novo_status: str) -> None:
        if novo_status not in STATUS_PEDIDO:
            raise ValidationError("Status inválido")
        with self._db.connection() as conn:
            self._pedidos.update_status(conn, pedido_id, novo_status)
        self._notifications.status_alterado(pedido_id, novo_status)
