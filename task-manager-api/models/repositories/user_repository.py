"""Consultas de usuários."""
from sqlalchemy import func

from database import db
from models.user import User


class UserRepository:
    def __init__(self, session=None):
        self._session = session or db.session

    @property
    def session(self):
        return self._session

    def find_all(self, limit: int, offset: int = 0) -> list[User]:
        stmt = db.select(User).order_by(User.id).limit(limit).offset(offset)
        return list(self._session.scalars(stmt).all())

    def find_by_id(self, user_id: int) -> User | None:
        return self._session.get(User, user_id)

    def find_by_email(self, email: str) -> User | None:
        return self._session.scalars(db.select(User).filter_by(email=email)).first()

    def count(self) -> int:
        return self._session.scalar(db.select(func.count()).select_from(User)) or 0

    def add(self, user: User) -> None:
        self._session.add(user)

    def delete(self, user: User) -> None:
        self._session.delete(user)

    def commit(self) -> None:
        self._session.commit()

    def rollback(self) -> None:
        self._session.rollback()
