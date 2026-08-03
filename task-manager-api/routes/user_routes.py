"""Rotas de usuário e login — apenas URL → método de controller."""
from flask import Blueprint

from middlewares.auth import protected


def build_user_blueprint(controller, user_task_controller) -> Blueprint:
    bp = Blueprint("users", __name__)

    bp.add_url_rule(
        "/users", "listar", protected(controller.listar, roles=("admin", "manager")), methods=["GET"]
    )
    bp.add_url_rule(
        "/users/<int:user_id>",
        "buscar",
        protected(controller.buscar, roles=("admin", "manager")),
        methods=["GET"],
    )
    bp.add_url_rule("/users", "criar", controller.criar, methods=["POST"])
    bp.add_url_rule(
        "/users/<int:user_id>",
        "atualizar",
        protected(controller.atualizar, roles=("admin",)),
        methods=["PUT"],
    )
    bp.add_url_rule(
        "/users/<int:user_id>",
        "deletar",
        protected(controller.deletar, roles=("admin",)),
        methods=["DELETE"],
    )
    bp.add_url_rule(
        "/users/<int:user_id>/tasks",
        "listar_tasks",
        protected(user_task_controller.listar),
        methods=["GET"],
    )
    bp.add_url_rule("/login", "login", controller.login, methods=["POST"])
    return bp
