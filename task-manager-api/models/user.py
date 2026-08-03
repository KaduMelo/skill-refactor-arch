from werkzeug.security import check_password_hash, generate_password_hash

from database import db
from models.constants import DEFAULT_ROLE, now_utc

# Campos que podem sair da API. Allowlist, nunca denylist: uma coluna nova só
# vira pública se alguém a acrescentar aqui de propósito. A versão anterior
# incluía `password` e o hash era devolvido por GET /users, GET /users/<id>,
# POST /users, PUT /users/<id> e POST /login.
_PUBLIC_FIELDS = ("id", "name", "email", "role", "active", "created_at")


class User(db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(50), default=DEFAULT_ROLE)
    active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=now_utc)

    def to_dict(self) -> dict:
        return {
            'id': self.id,
            'name': self.name,
            'email': self.email,
            'role': self.role,
            'active': self.active,
            'created_at': str(self.created_at),
        }

    def set_password(self, raw: str) -> None:
        """Hash com scrypt e salt por usuário.

        Substitui `hashlib.md5(pwd).hexdigest()`, que era sem salt e portanto
        diretamente pesquisável em rainbow tables públicas.
        """
        self.password = generate_password_hash(raw)

    def check_password(self, raw: str) -> bool:
        return check_password_hash(self.password, raw)

    @property
    def is_admin(self) -> bool:
        return self.role == 'admin'
