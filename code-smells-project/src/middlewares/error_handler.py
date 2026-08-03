"""Tratamento de erro centralizado.

Substitui os 16 blocos `try/except Exception → jsonify(str(e)), 500` copiados
nos handlers. O detalhe da exceção vai para o log; o cliente recebe uma
mensagem genérica.
"""
import logging

from flask import jsonify
from werkzeug.exceptions import HTTPException

from ..errors import AppError


def register_error_handlers(app, logger: logging.Logger) -> None:
    @app.errorhandler(AppError)
    def handle_app_error(exc: AppError):
        logger.warning("erro de domínio: %s", exc.message)
        return jsonify({"erro": exc.message, "sucesso": False}), exc.status

    @app.errorhandler(404)
    def handle_not_found(_exc):
        return jsonify({"erro": "Rota não encontrada", "sucesso": False}), 404

    @app.errorhandler(405)
    def handle_method_not_allowed(_exc):
        return jsonify({"erro": "Método não permitido", "sucesso": False}), 405

    @app.errorhandler(HTTPException)
    def handle_http_exception(exc: HTTPException):
        return jsonify({"erro": exc.description, "sucesso": False}), exc.code

    @app.errorhandler(Exception)
    def handle_unexpected(exc: Exception):
        logger.exception("erro não tratado: %s", exc)
        return jsonify({"erro": "Erro interno do servidor", "sucesso": False}), 500
