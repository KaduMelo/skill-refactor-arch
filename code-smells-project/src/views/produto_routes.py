"""Rotas de produto — apenas URL → método de controller."""
from flask import Blueprint

from ..controllers.produto_controller import ProdutoController
from ..middlewares.auth import protected


def build_produto_blueprint(controller: ProdutoController) -> Blueprint:
    bp = Blueprint("produtos", __name__)

    bp.add_url_rule("/produtos", "listar", controller.listar, methods=["GET"])
    bp.add_url_rule("/produtos/busca", "buscar", controller.buscar, methods=["GET"])
    bp.add_url_rule(
        "/produtos/<int:produto_id>", "buscar_por_id", controller.buscar_por_id, methods=["GET"]
    )
    bp.add_url_rule(
        "/produtos", "criar", protected(controller.criar, roles=("admin",)), methods=["POST"]
    )
    bp.add_url_rule(
        "/produtos/<int:produto_id>",
        "atualizar",
        protected(controller.atualizar, roles=("admin",)),
        methods=["PUT"],
    )
    bp.add_url_rule(
        "/produtos/<int:produto_id>",
        "deletar",
        protected(controller.deletar, roles=("admin",)),
        methods=["DELETE"],
    )
    return bp
