"""Rotas de relatório, categoria e sistema — apenas URL → método de controller."""
from flask import Blueprint

from middlewares.auth import protected


def build_report_blueprint(report_controller, category_controller) -> Blueprint:
    bp = Blueprint("reports", __name__)

    bp.add_url_rule(
        "/reports/summary",
        "resumo",
        protected(report_controller.resumo, roles=("admin", "manager")),
        methods=["GET"],
    )
    bp.add_url_rule(
        "/reports/user/<int:user_id>",
        "por_usuario",
        protected(report_controller.por_usuario, roles=("admin", "manager")),
        methods=["GET"],
    )

    bp.add_url_rule("/categories", "listar", category_controller.listar, methods=["GET"])
    bp.add_url_rule(
        "/categories", "criar", protected(category_controller.criar), methods=["POST"]
    )
    bp.add_url_rule(
        "/categories/<int:cat_id>",
        "atualizar",
        protected(category_controller.atualizar),
        methods=["PUT"],
    )
    bp.add_url_rule(
        "/categories/<int:cat_id>",
        "deletar",
        protected(category_controller.deletar, roles=("admin",)),
        methods=["DELETE"],
    )
    return bp


def build_system_blueprint(controller) -> Blueprint:
    bp = Blueprint("system", __name__)
    bp.add_url_rule("/", "index", controller.index, methods=["GET"])
    bp.add_url_rule("/health", "health", controller.health, methods=["GET"])
    return bp
