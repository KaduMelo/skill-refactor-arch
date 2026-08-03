"""Fronteira HTTP de pedidos e relatórios."""
from flask import request

from ..services.pedido_service import PedidoService
from ..services.relatorio_service import RelatorioService
from ..views import schemas
from ..views.responses import ok


class PedidoController:
    def __init__(self, service: PedidoService):
        self._service = service

    def listar(self):
        pedidos = self._service.listar()
        return ok([p.to_dict() for p in pedidos])

    def listar_por_usuario(self, usuario_id: int):
        pedidos = self._service.listar_por_usuario(usuario_id)
        return ok([p.to_dict() for p in pedidos])

    def criar(self):
        dados = schemas.pedido_schema(request.get_json(silent=True))
        resultado = self._service.criar(dados["usuario_id"], dados["itens"])
        return ok(resultado, mensagem="Pedido criado com sucesso", status=201)

    def atualizar_status(self, pedido_id: int):
        status = schemas.status_pedido_schema(request.get_json(silent=True))
        self._service.atualizar_status(pedido_id, status)
        return ok(mensagem="Status atualizado")


class RelatorioController:
    def __init__(self, service: RelatorioService):
        self._service = service

    def vendas(self):
        return ok(self._service.vendas())
