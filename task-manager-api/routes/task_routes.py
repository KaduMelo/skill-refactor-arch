"""Rotas de tarefa — apenas URL → método de controller.

O blueprint anterior tinha 299 linhas com 18 chamadas ao ORM, validação inline
e a regra de atraso reescrita três vezes.
"""
from flask import Blueprint

from middlewares.auth import protected


def build_task_blueprint(controller) -> Blueprint:
    bp = Blueprint("tasks", __name__)

    bp.add_url_rule("/tasks", "listar", controller.listar, methods=["GET"])
    # Rotas literais antes das paramétricas: `/tasks/search` não pode ser
    # capturada como um id.
    bp.add_url_rule("/tasks/search", "pesquisar", controller.pesquisar, methods=["GET"])
    bp.add_url_rule("/tasks/stats", "estatisticas", controller.estatisticas, methods=["GET"])
    bp.add_url_rule("/tasks/<int:task_id>", "buscar", controller.buscar, methods=["GET"])
    bp.add_url_rule("/tasks", "criar", protected(controller.criar), methods=["POST"])
    bp.add_url_rule(
        "/tasks/<int:task_id>", "atualizar", protected(controller.atualizar), methods=["PUT"]
    )
    bp.add_url_rule(
        "/tasks/<int:task_id>", "deletar", protected(controller.deletar), methods=["DELETE"]
    )
    return bp
