"""Fronteira HTTP de usuários e login."""
from flask import current_app, request

from ..middlewares.auth import emitir_token
from ..services.usuario_service import UsuarioService
from ..views import schemas
from ..views.responses import ok


class UsuarioController:
    def __init__(self, service: UsuarioService):
        self._service = service

    def listar(self):
        usuarios = self._service.listar()
        return ok([u.to_dict() for u in usuarios])

    def buscar_por_id(self, usuario_id: int):
        usuario = self._service.buscar_por_id(usuario_id)
        return ok(usuario.to_dict())

    def criar(self):
        dados = schemas.usuario_schema(request.get_json(silent=True))
        usuario_id = self._service.criar(dados)
        return ok({"id": usuario_id}, status=201)

    def login(self):
        credenciais = schemas.login_schema(request.get_json(silent=True))
        usuario = self._service.autenticar(credenciais["email"], credenciais["senha"])
        # `token` é aditivo: o corpo legado (`dados`, `sucesso`, `mensagem`)
        # continua idêntico, e os clientes podem migrar para o token assinado
        # antes de AUTH_ENABLED ser ligado.
        settings = current_app.config["SETTINGS"]
        return ok(
            usuario.to_session_dict(),
            mensagem="Login OK",
            token=emitir_token(usuario, settings.secret_key),
        )
