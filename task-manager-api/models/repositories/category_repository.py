"""Consultas de categorias."""
from sqlalchemy import func

from database import db
from models.category import Category
from models.task import Task


class CategoryRepository:
    def __init__(self, session=None):
        self._session = session or db.session

    @property
    def session(self):
        return self._session

    def find_all(self, limit: int, offset: int = 0) -> list[Category]:
        stmt = db.select(Category).order_by(Category.id).limit(limit).offset(offset)
        return list(self._session.scalars(stmt).all())

    def find_by_id(self, category_id: int) -> Category | None:
        return self._session.get(Category, category_id)

    def count(self) -> int:
        return self._session.scalar(db.select(func.count()).select_from(Category)) or 0

    def detach_tasks(self, category_id: int) -> None:
        """Desassocia as tasks antes de remover a categoria.

        A exclusão anterior deixava `category_id` apontando para uma linha
        inexistente, o que fazia `category_name` virar null silenciosamente e o
        `task_count` do relatório não fechar com o total de tasks.
        """
        self._session.execute(
            db.update(Task).where(Task.category_id == category_id).values(category_id=None)
        )

    def add(self, category: Category) -> None:
        self._session.add(category)

    def delete(self, category: Category) -> None:
        self._session.delete(category)

    def commit(self) -> None:
        self._session.commit()

    def rollback(self) -> None:
        self._session.rollback()
