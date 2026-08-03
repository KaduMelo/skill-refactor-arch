"""Fronteira HTTP de relatórios e rotas de sistema."""
from flask import jsonify

from models.constants import now_utc


class ReportController:
    def __init__(self, service):
        self._service = service

    def resumo(self):
        return jsonify(self._service.resumo()), 200

    def por_usuario(self, user_id: int):
        return jsonify(self._service.por_usuario(user_id)), 200


class SystemController:
    def index(self):
        return jsonify({"message": "Task Manager API", "version": "1.0"}), 200

    def health(self):
        return jsonify({"status": "ok", "timestamp": str(now_utc())}), 200
