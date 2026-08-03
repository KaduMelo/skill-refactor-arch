"""Regras de tarefa.

Esta camada existia como diretório e não tinha nenhum conteúdo em uso — a
lógica estava toda dentro dos blueprints. Aqui não há `flask` nem ORM direto:
o serviço recebe repositórios por injeção e levanta erros de domínio.
"""
from errors import NotFoundError
from models.constants import now_utc
from models.task import Task


class TaskService:
    def __init__(self, tasks, users, categories, page_size: int, logger):
        self._tasks = tasks
        self._users = users
        self._categories = categories
        self._page_size = page_size
        self._logger = logger

    def listar(self, limit: int | None = None, offset: int = 0) -> list[dict]:
        agora = now_utc()
        resultado = []
        for task in self._tasks.find_all(limit or self._page_size, offset):
            dados = task.to_dict_with_overdue(agora)
            # `user` e `category` já vieram carregados pelo selectinload do
            # repositório — antes eram duas queries por task.
            dados["user_name"] = task.user.name if task.user else None
            dados["category_name"] = task.category.name if task.category else None
            resultado.append(dados)
        return resultado

    def buscar_por_id(self, task_id: int) -> dict:
        task = self._tasks.find_by_id(task_id)
        if task is None:
            raise NotFoundError("Task não encontrada")
        return task.to_dict_with_overdue()

    def buscar(self, filtros: dict, limit: int | None = None, offset: int = 0) -> list[dict]:
        tasks = self._tasks.search(
            query=filtros.get("q", ""),
            status=filtros.get("status", ""),
            priority=filtros.get("priority"),
            user_id=filtros.get("user_id"),
            limit=limit or self._page_size,
            offset=offset,
        )
        return [task.to_dict() for task in tasks]

    def listar_por_usuario(self, user_id: int, limit: int | None = None) -> list[dict]:
        if self._users.find_by_id(user_id) is None:
            raise NotFoundError("Usuário não encontrado")

        agora = now_utc()
        return [
            {
                "id": task.id,
                "title": task.title,
                "description": task.description,
                "status": task.status,
                "priority": task.priority,
                "created_at": str(task.created_at),
                "due_date": str(task.due_date) if task.due_date else None,
                "overdue": task.is_overdue(agora),
            }
            for task in self._tasks.find_by_user(user_id, limit or self._page_size)
        ]

    def criar(self, dados: dict) -> dict:
        self._assert_referencias(dados.get("user_id"), dados.get("category_id"))

        task = Task()
        self._aplicar(task, dados)
        self._tasks.add(task)
        self._tasks.commit()

        self._logger.info("task criada", extra={"task_id": task.id})
        return task.to_dict()

    def atualizar(self, task_id: int, dados: dict) -> dict:
        task = self._tasks.find_by_id(task_id)
        if task is None:
            raise NotFoundError("Task não encontrada")

        self._assert_referencias(
            dados.get("user_id") if "user_id" in dados else None,
            dados.get("category_id") if "category_id" in dados else None,
        )
        self._aplicar(task, dados)
        task.updated_at = now_utc()
        self._tasks.commit()

        self._logger.info("task atualizada", extra={"task_id": task.id})
        return task.to_dict()

    def deletar(self, task_id: int) -> None:
        task = self._tasks.find_by_id(task_id)
        if task is None:
            raise NotFoundError("Task não encontrada")

        self._tasks.delete(task)
        self._tasks.commit()
        self._logger.info("task deletada", extra={"task_id": task_id})

    def estatisticas(self) -> dict:
        por_status = self._tasks.count_by_status()
        total = self._tasks.count()
        done = por_status.get("done", 0)

        return {
            "total": total,
            "pending": por_status.get("pending", 0),
            "in_progress": por_status.get("in_progress", 0),
            "done": done,
            "cancelled": por_status.get("cancelled", 0),
            "overdue": self._tasks.count_overdue(now_utc()),
            "completion_rate": round((done / total) * 100, 2) if total > 0 else 0,
        }

    def _assert_referencias(self, user_id, category_id) -> None:
        if user_id and self._users.find_by_id(user_id) is None:
            raise NotFoundError("Usuário não encontrado")
        if category_id and self._categories.find_by_id(category_id) is None:
            raise NotFoundError("Categoria não encontrada")

    @staticmethod
    def _aplicar(task: Task, dados: dict) -> None:
        for campo in ("title", "description", "status", "priority", "user_id", "category_id"):
            if campo in dados:
                setattr(task, campo, dados[campo])
        if "due_date" in dados:
            task.due_date = dados["due_date"]
        if "tags" in dados:
            task.tags = dados["tags"]
