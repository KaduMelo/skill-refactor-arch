"""Rotas de sistema: índice e health check.

O health check devolve apenas status, conectividade e contagens — a versão
anterior expunha SECRET_KEY, caminho do banco e o flag de debug.
"""
from flask import jsonify

from ..services.relatorio_service import HealthService


class SystemController:
    def __init__(self, health_service: HealthService):
        self._health = health_service

    def index(self):
        return jsonify(
            {
                "mensagem": "Bem-vindo à API da Loja",
                "versao": "1.0.0",
                "endpoints": {
                    "produtos": "/produtos",
                    "usuarios": "/usuarios",
                    "pedidos": "/pedidos",
                    "login": "/login",
                    "relatorios": "/relatorios/vendas",
                    "health": "/health",
                },
            }
        )

    def health(self):
        return jsonify(self._health.check()), 200
