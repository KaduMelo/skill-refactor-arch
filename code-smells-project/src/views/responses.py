"""Envelope de resposta.

O formato `{"dados": ..., "sucesso": true}` já era o predominante na API legada
e foi mantido exatamente como estava — normalizar contrato é breaking change.
"""
from flask import jsonify


def ok(dados=None, mensagem: str | None = None, status: int = 200, **extra):
    corpo: dict = {}
    if dados is not None:
        corpo["dados"] = dados
    corpo.update(extra)
    corpo["sucesso"] = True
    if mensagem is not None:
        corpo["mensagem"] = mensagem
    return jsonify(corpo), status


def erro(mensagem: str, status: int = 400):
    return jsonify({"erro": mensagem, "sucesso": False}), status
