"""Consultas de tarefas.

Todo o ORM que estava dentro dos blueprints vive aqui. As agregações que eram
feitas carregando a tabela inteira em memória viraram `GROUP BY` no banco, e as
listagens usam `selectinload` no lugar de uma query por item.
"""
from sqlalchemy import func
from sqlalchemy.orm import selectinload

from database import db
from models.category import Category
from models.constants import TERMINAL_STATUSES, VALID_STATUSES
from models.task import Task


class TaskRepository:
    def __init__(self, session=None):
        self._session = session or db.session

    @property
    def session(self):
        return self._session

    def find_all(self, limit: int, offset: int = 0) -> list[Task]:
        stmt = (
            db.select(Task)
            .options(selectinload(Task.user), selectinload(Task.category))
            .order_by(Task.id)
            .limit(limit)
            .offset(offset)
        )
        return list(self._session.scalars(stmt).all())

    def find_by_id(self, task_id: int) -> Task | None:
        return self._session.get(Task, task_id)

    def find_by_user(self, user_id: int, limit: int, offset: int = 0) -> list[Task]:
        stmt = (
            db.select(Task)
            .filter_by(user_id=user_id)
            .order_by(Task.id)
            .limit(limit)
            .offset(offset)
        )
        return list(self._session.scalars(stmt).all())

    def search(
        self,
        query: str = "",
        status: str = "",
        priority: int | None = None,
        user_id: int | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[Task]:
        stmt = db.select(Task)
        if query:
            like = f"%{query}%"
            stmt = stmt.filter(db.or_(Task.title.like(like), Task.description.like(like)))
        if status:
            stmt = stmt.filter(Task.status == status)
        if priority is not None:
            stmt = stmt.filter(Task.priority == priority)
        if user_id is not None:
            stmt = stmt.filter(Task.user_id == user_id)

        stmt = stmt.order_by(Task.id).limit(limit).offset(offset)
        return list(self._session.scalars(stmt).all())

    def count(self) -> int:
        return self._session.scalar(db.select(func.count()).select_from(Task)) or 0

    def count_by_status(self) -> dict[str, int]:
        """Um GROUP BY no lugar dos cinco COUNT(*) separados."""
        rows = self._session.execute(
            db.select(Task.status, func.count()).group_by(Task.status)
        ).all()
        counts = {status: 0 for status in VALID_STATUSES}
        counts.update({status: total for status, total in rows if status})
        return counts

    def count_by_priority(self) -> dict[int, int]:
        rows = self._session.execute(
            db.select(Task.priority, func.count()).group_by(Task.priority)
        ).all()
        return {priority: total for priority, total in rows if priority is not None}

    def count_overdue(self, now) -> int:
        """Filtro de atraso no SQL — antes a tabela inteira era carregada para contar."""
        return (
            self._session.scalar(
                db.select(func.count())
                .select_from(Task)
                .where(
                    Task.due_date.isnot(None),
                    Task.due_date < now,
                    Task.status.notin_(tuple(TERMINAL_STATUSES)),
                )
            )
            or 0
        )

    def find_overdue(self, now) -> list[Task]:
        stmt = (
            db.select(Task)
            .where(
                Task.due_date.isnot(None),
                Task.due_date < now,
                Task.status.notin_(tuple(TERMINAL_STATUSES)),
            )
            .order_by(Task.due_date)
        )
        return list(self._session.scalars(stmt).all())

    def count_created_since(self, since) -> int:
        return (
            self._session.scalar(
                db.select(func.count()).select_from(Task).where(Task.created_at >= since)
            )
            or 0
        )

    def count_completed_since(self, since) -> int:
        return (
            self._session.scalar(
                db.select(func.count())
                .select_from(Task)
                .where(Task.status == "done", Task.updated_at >= since)
            )
            or 0
        )

    def stats_by_user(self) -> dict[int, dict[str, int]]:
        """Total e concluídas por usuário em uma query, no lugar de uma por usuário."""
        rows = self._session.execute(
            db.select(
                Task.user_id,
                func.count(),
                func.sum(db.case((Task.status == "done", 1), else_=0)),
            ).group_by(Task.user_id)
        ).all()
        return {
            user_id: {"total": total, "completed": completed or 0}
            for user_id, total, completed in rows
            if user_id is not None
        }

    def count_by_user(self) -> dict[int, int]:
        rows = self._session.execute(
            db.select(Task.user_id, func.count()).group_by(Task.user_id)
        ).all()
        return {user_id: total for user_id, total in rows if user_id is not None}

    def count_by_category(self) -> dict[int, int]:
        rows = self._session.execute(
            db.select(Task.category_id, func.count()).group_by(Task.category_id)
        ).all()
        return {cat_id: total for cat_id, total in rows if cat_id is not None}

    def category_name_map(self) -> dict[int, str]:
        rows = self._session.execute(db.select(Category.id, Category.name)).all()
        return dict(rows)

    def add(self, task: Task) -> None:
        self._session.add(task)

    def delete(self, task: Task) -> None:
        self._session.delete(task)

    def delete_by_user(self, user_id: int) -> None:
        self._session.execute(db.delete(Task).where(Task.user_id == user_id))

    def commit(self) -> None:
        self._session.commit()

    def rollback(self) -> None:
        self._session.rollback()
