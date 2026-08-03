"""Tratamento de erro centralizado.

Substitui os 12 blocos `except:` nus espalhados pelos blueprints — que, além de
não registrarem nada, capturavam também `KeyboardInterrupt` e `SystemExit`.

Sete handlers sequer tinham tratamento: com `debug=True`, uma exceção em
`GET /tasks/search` devolvia ao cliente a página de debug do Werkzeug com o
código-fonte e o traceback.
"""
import logging

from flask import jsonify
from werkzeug.exceptions import HTTPException

from errors import AppError


def register_error_handlers(app, logger: logging.Logger) -> None:
    @app.errorhandler(AppError)
    def handle_app_error(exc: AppError):
        logger.warning("erro de domínio: %s", exc.message)
        return jsonify({"error": exc.message}), exc.status

    @app.errorhandler(404)
    def handle_not_found(_exc):
        return jsonify({"error": "Rota não encontrada"}), 404

    @app.errorhandler(405)
    def handle_method_not_allowed(_exc):
        return jsonify({"error": "Método não permitido"}), 405

    @app.errorhandler(HTTPException)
    def handle_http_exception(exc: HTTPException):
        return jsonify({"error": exc.description}), exc.code

    @app.errorhandler(Exception)
    def handle_unexpected(exc: Exception):
        logger.exception("erro não tratado: %s", exc)
        return jsonify({"error": "Erro interno"}), 500
