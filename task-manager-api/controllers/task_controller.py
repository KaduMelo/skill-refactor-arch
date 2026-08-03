"""Fronteira HTTP de tarefas: valida, delega, responde. Sem ORM, sem regra."""
from flask import jsonify, request

from routes import schemas


class TaskController:
    def __init__(self, service):
        self._service = service

    def listar(self):
        return jsonify(self._service.listar()), 200

    def buscar(self, task_id: int):
        return jsonify(self._service.buscar_por_id(task_id)), 200

    def criar(self):
        dados = schemas.load(schemas.task_schema, request.get_json(silent=True))
        return jsonify(self._service.criar(dados)), 201

    def atualizar(self, task_id: int):
        dados = schemas.load(
            schemas.task_schema, request.get_json(silent=True), partial=True
        )
        return jsonify(self._service.atualizar(task_id, dados)), 200

    def deletar(self, task_id: int):
        self._service.deletar(task_id)
        return jsonify({"message": "Task deletada com sucesso"}), 200

    def pesquisar(self):
        filtros = {
            "q": request.args.get("q", ""),
            "status": request.args.get("status", ""),
            "priority": _int_ou_none(request.args.get("priority")),
            "user_id": _int_ou_none(request.args.get("user_id")),
        }
        return jsonify(self._service.buscar(filtros)), 200

    def estatisticas(self):
        return jsonify(self._service.estatisticas()), 200


def _int_ou_none(valor: str | None) -> int | None:
    if not valor:
        return None
    try:
        return int(valor)
    except ValueError:
        # Filtro inválido é ignorado, como no comportamento legado.
        return None
