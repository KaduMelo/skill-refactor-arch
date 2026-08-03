"""Rotas de sistema — apenas URL → método de controller."""
from flask import Blueprint

from ..controllers.system_controller import SystemController


def build_system_blueprint(controller: SystemController) -> Blueprint:
    bp = Blueprint("system", __name__)
    bp.add_url_rule("/", "index", controller.index, methods=["GET"])
    bp.add_url_rule("/health", "health", controller.health, methods=["GET"])
    return bp
