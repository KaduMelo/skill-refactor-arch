"""Fronteira HTTP de categorias."""
from flask import jsonify, request

from routes import schemas


class CategoryController:
    def __init__(self, service):
        self._service = service

    def listar(self):
        return jsonify(self._service.listar()), 200

    def criar(self):
        dados = schemas.load(schemas.category_schema, request.get_json(silent=True))
        return jsonify(self._service.criar(dados)), 201

    def atualizar(self, cat_id: int):
        dados = schemas.load(
            schemas.category_schema, request.get_json(silent=True), partial=True
        )
        return jsonify(self._service.atualizar(cat_id, dados)), 200

    def deletar(self, cat_id: int):
        self._service.deletar(cat_id)
        return jsonify({"message": "Categoria deletada"}), 200
