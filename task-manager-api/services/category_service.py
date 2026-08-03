"""Regras de categoria."""
from errors import NotFoundError
from models.category import Category


class CategoryService:
    def __init__(self, categories, tasks, page_size: int, logger):
        self._categories = categories
        self._tasks = tasks
        self._page_size = page_size
        self._logger = logger

    def listar(self, limit: int | None = None, offset: int = 0) -> list[dict]:
        # Uma query de contagem agrupada, no lugar de um COUNT por categoria.
        contagem = self._tasks.count_by_category()
        return [
            {**categoria.to_dict(), "task_count": contagem.get(categoria.id, 0)}
            for categoria in self._categories.find_all(limit or self._page_size, offset)
        ]

    def criar(self, dados: dict) -> dict:
        categoria = Category()
        categoria.name = dados["name"]
        categoria.description = dados["description"]
        categoria.color = dados["color"]

        self._categories.add(categoria)
        self._categories.commit()
        return categoria.to_dict()

    def atualizar(self, category_id: int, dados: dict) -> dict:
        categoria = self._require(category_id)
        for campo in ("name", "description", "color"):
            if campo in dados:
                setattr(categoria, campo, dados[campo])

        self._categories.commit()
        return categoria.to_dict()

    def deletar(self, category_id: int) -> None:
        categoria = self._require(category_id)

        self._categories.detach_tasks(category_id)
        self._categories.delete(categoria)
        self._categories.commit()

        self._logger.info("categoria deletada", extra={"category_id": category_id})

    def _require(self, category_id: int) -> Category:
        categoria = self._categories.find_by_id(category_id)
        if categoria is None:
            raise NotFoundError("Categoria não encontrada")
        return categoria
