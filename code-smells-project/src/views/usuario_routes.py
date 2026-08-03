"""Rotas de usuário e login — apenas URL → método de controller."""
from flask import Blueprint

from ..controllers.usuario_controller import UsuarioController
from ..middlewares.auth import protected


def build_usuario_blueprint(controller: UsuarioController) -> Blueprint:
    bp = Blueprint("usuarios", __name__)

    bp.add_url_rule(
        "/usuarios", "listar", protected(controller.listar, roles=("admin",)), methods=["GET"]
    )
    bp.add_url_rule(
        "/usuarios/<int:usuario_id>",
        "buscar_por_id",
        protected(controller.buscar_por_id, roles=("admin",)),
        methods=["GET"],
    )
    bp.add_url_rule("/usuarios", "criar", controller.criar, methods=["POST"])
    bp.add_url_rule("/login", "login", controller.login, methods=["POST"])
    return bp
