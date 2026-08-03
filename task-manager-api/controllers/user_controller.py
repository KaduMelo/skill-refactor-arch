"""Fronteira HTTP de usuários e login."""
from flask import jsonify, request

from routes import schemas


class UserController:
    def __init__(self, service):
        self._service = service

    def listar(self):
        return jsonify(self._service.listar()), 200

    def buscar(self, user_id: int):
        return jsonify(self._service.buscar_por_id(user_id)), 200

    def criar(self):
        dados = schemas.load(schemas.user_schema, request.get_json(silent=True))
        return jsonify(self._service.criar(dados)), 201

    def atualizar(self, user_id: int):
        dados = schemas.load(
            schemas.user_schema, request.get_json(silent=True), partial=True
        )
        return jsonify(self._service.atualizar(user_id, dados)), 200

    def deletar(self, user_id: int):
        self._service.deletar(user_id)
        return jsonify({"message": "Usuário deletado com sucesso"}), 200

    def login(self):
        credenciais = schemas.load(schemas.login_schema, request.get_json(silent=True))
        resultado = self._service.autenticar(credenciais["email"], credenciais["password"])
        return jsonify(resultado), 200


class UserTaskController:
    """As tasks de um usuário: recurso de usuário servido pelo serviço de task."""

    def __init__(self, task_service):
        self._tasks = task_service

    def listar(self, user_id: int):
        return jsonify(self._tasks.listar_por_usuario(user_id)), 200
