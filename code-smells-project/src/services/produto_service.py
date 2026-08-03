"""Regras de produto. Sem `flask`, sem SQL."""
from ..errors import NotFoundError
from ..models.entities import Produto
from ..models.produto_repository import ProdutoRepository


class ProdutoService:
    def __init__(self, database, repository: ProdutoRepository, page_size: int):
        self._db = database
        self._repo = repository
        self._page_size = page_size

    def listar(self, limit: int | None = None, offset: int = 0) -> list[Produto]:
        with self._db.connection() as conn:
            return self._repo.find_all(conn, limit or self._page_size, offset)

    def buscar_por_id(self, produto_id: int) -> Produto:
        with self._db.connection() as conn:
            produto = self._repo.find_by_id(conn, produto_id)
        if produto is None:
            raise NotFoundError("Produto não encontrado")
        return produto

    def buscar(
        self,
        termo: str | None = None,
        categoria: str | None = None,
        preco_min: float | None = None,
        preco_max: float | None = None,
        limit: int | None = None,
        offset: int = 0,
    ) -> list[Produto]:
        with self._db.connection() as conn:
            return self._repo.search(
                conn, termo, categoria, preco_min, preco_max,
                limit or self._page_size, offset,
            )

    def criar(self, dados: dict) -> int:
        with self._db.connection() as conn:
            return self._repo.insert(
                conn,
                nome=dados["nome"],
                descricao=dados["descricao"],
                preco=dados["preco"],
                estoque=dados["estoque"],
                categoria=dados["categoria"],
            )

    def atualizar(self, produto_id: int, dados: dict) -> None:
        with self._db.connection() as conn:
            if self._repo.find_by_id(conn, produto_id) is None:
                raise NotFoundError("Produto não encontrado")
            self._repo.update(
                conn,
                produto_id,
                nome=dados["nome"],
                descricao=dados["descricao"],
                preco=dados["preco"],
                estoque=dados["estoque"],
                categoria=dados["categoria"],
            )

    def deletar(self, produto_id: int) -> None:
        with self._db.connection() as conn:
            if self._repo.find_by_id(conn, produto_id) is None:
                raise NotFoundError("Produto não encontrado")
            self._repo.delete(conn, produto_id)
