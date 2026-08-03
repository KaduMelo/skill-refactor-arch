"""Regras de usuário e autenticação.

O hash da senha é responsabilidade desta camada; o repositório só grava e lê a
coluna. Login compara o hash em Python, não dentro da query.
"""
from werkzeug.security import check_password_hash, generate_password_hash

from ..errors import AuthenticationError, ConflictError, NotFoundError
from ..models.entities import Usuario
from ..models.usuario_repository import UsuarioRepository


class UsuarioService:
    def __init__(self, database, repository: UsuarioRepository, page_size: int):
        self._db = database
        self._repo = repository
        self._page_size = page_size

    def listar(self, limit: int | None = None, offset: int = 0) -> list[Usuario]:
        with self._db.connection() as conn:
            return self._repo.find_all(conn, limit or self._page_size, offset)

    def buscar_por_id(self, usuario_id: int) -> Usuario:
        with self._db.connection() as conn:
            usuario = self._repo.find_by_id(conn, usuario_id)
        if usuario is None:
            raise NotFoundError("Usuário não encontrado")
        return usuario

    def criar(self, dados: dict) -> int:
        with self._db.connection() as conn:
            if self._repo.find_by_email(conn, dados["email"]) is not None:
                raise ConflictError("E-mail já cadastrado")
            return self._repo.insert(
                conn,
                nome=dados["nome"],
                email=dados["email"],
                senha_hash=generate_password_hash(dados["senha"]),
            )

    def autenticar(self, email: str, senha: str) -> Usuario:
        with self._db.connection() as conn:
            usuario = self._repo.find_by_email(conn, email)
        # A mesma mensagem para e-mail inexistente e senha errada: não vale
        # informar a um atacante quais e-mails estão cadastrados.
        if usuario is None or not check_password_hash(usuario.senha_hash, senha):
            raise AuthenticationError("Email ou senha inválidos")
        return usuario
