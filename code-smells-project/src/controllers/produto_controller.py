"""Fronteira HTTP de produtos: valida, delega, responde. Sem SQL, sem regra."""
from flask import request

from ..services.produto_service import ProdutoService
from ..views import schemas
from ..views.responses import ok


class ProdutoController:
    def __init__(self, service: ProdutoService):
        self._service = service

    def listar(self):
        produtos = self._service.listar()
        return ok([p.to_dict() for p in produtos])

    def buscar_por_id(self, produto_id: int):
        produto = self._service.buscar_por_id(produto_id)
        return ok(produto.to_dict())

    def buscar(self):
        produtos = self._service.buscar(
            termo=request.args.get("q", ""),
            categoria=request.args.get("categoria"),
            preco_min=schemas.parse_preco(request.args.get("preco_min"), "preco_min"),
            preco_max=schemas.parse_preco(request.args.get("preco_max"), "preco_max"),
        )
        dados = [p.to_dict() for p in produtos]
        return ok(dados, total=len(dados))

    def criar(self):
        dados = schemas.produto_schema(request.get_json(silent=True))
        produto_id = self._service.criar(dados)
        return ok({"id": produto_id}, mensagem="Produto criado", status=201)

    def atualizar(self, produto_id: int):
        dados = schemas.produto_schema(request.get_json(silent=True))
        self._service.atualizar(produto_id, dados)
        return ok(mensagem="Produto atualizado")

    def deletar(self, produto_id: int):
        self._service.deletar(produto_id)
        return ok(mensagem="Produto deletado")
