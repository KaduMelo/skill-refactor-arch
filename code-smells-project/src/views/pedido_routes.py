"""Rotas de pedido e relatório — apenas URL → método de controller."""
from flask import Blueprint

from ..controllers.pedido_controller import PedidoController, RelatorioController
from ..middlewares.auth import protected


def build_pedido_blueprint(
    controller: PedidoController, relatorio: RelatorioController
) -> Blueprint:
    bp = Blueprint("pedidos", __name__)

    bp.add_url_rule("/pedidos", "criar", controller.criar, methods=["POST"])
    bp.add_url_rule(
        "/pedidos", "listar", protected(controller.listar, roles=("admin",)), methods=["GET"]
    )
    bp.add_url_rule(
        "/pedidos/usuario/<int:usuario_id>",
        "listar_por_usuario",
        controller.listar_por_usuario,
        methods=["GET"],
    )
    bp.add_url_rule(
        "/pedidos/<int:pedido_id>/status",
        "atualizar_status",
        protected(controller.atualizar_status, roles=("admin",)),
        methods=["PUT"],
    )
    bp.add_url_rule(
        "/relatorios/vendas",
        "relatorio_vendas",
        protected(relatorio.vendas, roles=("admin",)),
        methods=["GET"],
    )
    return bp
