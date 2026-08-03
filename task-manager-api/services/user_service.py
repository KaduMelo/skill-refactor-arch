"""Regras de usuário e autenticação."""
from errors import AuthenticationError, AuthorizationError, ConflictError, NotFoundError
from models.user import User


class UserService:
    def __init__(self, users, tasks, page_size: int, token_issuer, logger):
        self._users = users
        self._tasks = tasks
        self._page_size = page_size
        self._token_issuer = token_issuer
        self._logger = logger

    def listar(self, limit: int | None = None, offset: int = 0) -> list[dict]:
        # Uma query de contagem agrupada, no lugar de um lazy load por usuário.
        contagem = self._tasks.count_by_user()
        return [
            {**user.to_dict(), "task_count": contagem.get(user.id, 0)}
            for user in self._users.find_all(limit or self._page_size, offset)
        ]

    def buscar_por_id(self, user_id: int) -> dict:
        user = self._require(user_id)
        dados = user.to_dict()
        dados["tasks"] = [
            task.to_dict() for task in self._tasks.find_by_user(user_id, self._page_size)
        ]
        return dados

    def criar(self, dados: dict) -> dict:
        if self._users.find_by_email(dados["email"]) is not None:
            raise ConflictError("Email já cadastrado")

        user = User()
        user.name = dados["name"]
        user.email = dados["email"]
        user.set_password(dados["password"])
        user.role = dados["role"]

        self._users.add(user)
        self._users.commit()

        self._logger.info("usuário criado", extra={"user_id": user.id})
        return user.to_dict()

    def atualizar(self, user_id: int, dados: dict) -> dict:
        user = self._require(user_id)

        if "email" in dados:
            existente = self._users.find_by_email(dados["email"])
            if existente is not None and existente.id != user_id:
                raise ConflictError("Email já cadastrado")
            user.email = dados["email"]
        if "name" in dados:
            user.name = dados["name"]
        if "password" in dados:
            user.set_password(dados["password"])
        if "role" in dados:
            user.role = dados["role"]
        if "active" in dados:
            user.active = dados["active"]

        self._users.commit()
        return user.to_dict()

    def deletar(self, user_id: int) -> None:
        user = self._require(user_id)

        # Cascata explícita e na mesma transação do delete do usuário — antes as
        # tasks eram removidas fora do bloco transacional.
        self._tasks.delete_by_user(user_id)
        self._users.delete(user)
        self._users.commit()

        self._logger.info("usuário deletado", extra={"user_id": user_id})

    def autenticar(self, email: str, password: str) -> dict:
        user = self._users.find_by_email(email)
        # Mesma mensagem para e-mail inexistente e senha errada: não vale
        # informar a um atacante quais e-mails estão cadastrados.
        if user is None or not user.check_password(password):
            raise AuthenticationError("Credenciais inválidas")
        if not user.active:
            raise AuthorizationError("Usuário inativo")

        return {
            "message": "Login realizado com sucesso",
            "user": user.to_dict(),
            "token": self._token_issuer(user),
        }

    def _require(self, user_id: int) -> User:
        user = self._users.find_by_id(user_id)
        if user is None:
            raise NotFoundError("Usuário não encontrado")
        return user
