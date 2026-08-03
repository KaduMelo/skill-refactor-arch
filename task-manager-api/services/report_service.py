"""Relatórios.

`summary_report` era um handler de 90 linhas com 17 queries, três laços de
agregação e a montagem do JSON — tudo dentro da rota. As contagens agora saem
de `GROUP BY` no banco, e a regra de atraso vem de `Task.is_overdue()`.
"""
from datetime import timedelta

from errors import NotFoundError
from models.constants import (
    HIGH_PRIORITY_THRESHOLD,
    RECENT_ACTIVITY_DAYS,
    TERMINAL_STATUSES,
    now_utc,
)

_PRIORITY_LABELS = {1: "critical", 2: "high", 3: "medium", 4: "low", 5: "minimal"}


def taxa_de_conclusao(concluidas: int, total: int) -> float:
    """Fórmula única. Antes estava copiada em três handlers, convivendo com um
    `calculate_percentage` em utils que era importado e nunca chamado."""
    return round((concluidas / total) * 100, 2) if total > 0 else 0


class ReportService:
    def __init__(self, tasks, users, categories, logger):
        self._tasks = tasks
        self._users = users
        self._categories = categories
        self._logger = logger

    def resumo(self) -> dict:
        agora = now_utc()
        por_status = self._tasks.count_by_status()
        por_prioridade = self._tasks.count_by_priority()

        atrasadas = self._tasks.find_overdue(agora)
        desde = agora - timedelta(days=RECENT_ACTIVITY_DAYS)
        stats_por_usuario = self._tasks.stats_by_user()

        return {
            "generated_at": str(agora),
            "overview": {
                "total_tasks": self._tasks.count(),
                "total_users": self._users.count(),
                "total_categories": self._categories.count(),
            },
            "tasks_by_status": {
                "pending": por_status.get("pending", 0),
                "in_progress": por_status.get("in_progress", 0),
                "done": por_status.get("done", 0),
                "cancelled": por_status.get("cancelled", 0),
            },
            "tasks_by_priority": {
                label: por_prioridade.get(prioridade, 0)
                for prioridade, label in _PRIORITY_LABELS.items()
            },
            "overdue": {
                "count": len(atrasadas),
                "tasks": [
                    {
                        "id": task.id,
                        "title": task.title,
                        "due_date": str(task.due_date),
                        "days_overdue": (agora - task.due_date).days,
                    }
                    for task in atrasadas
                ],
            },
            "recent_activity": {
                "tasks_created_last_7_days": self._tasks.count_created_since(desde),
                "tasks_completed_last_7_days": self._tasks.count_completed_since(desde),
            },
            "user_productivity": [
                self._produtividade(user, stats_por_usuario.get(user.id))
                for user in self._users.find_all(limit=1000)
            ],
        }

    def por_usuario(self, user_id: int) -> dict:
        user = self._users.find_by_id(user_id)
        if user is None:
            raise NotFoundError("Usuário não encontrado")

        agora = now_utc()
        tasks = self._tasks.find_by_user(user_id, limit=10_000)

        contagem = {"done": 0, "pending": 0, "in_progress": 0, "cancelled": 0}
        atrasadas = 0
        alta_prioridade = 0
        for task in tasks:
            if task.status in contagem:
                contagem[task.status] += 1
            if task.priority is not None and task.priority <= HIGH_PRIORITY_THRESHOLD:
                alta_prioridade += 1
            if task.is_overdue(agora):
                atrasadas += 1

        total = len(tasks)
        return {
            "user": {"id": user.id, "name": user.name, "email": user.email},
            "statistics": {
                "total_tasks": total,
                "done": contagem["done"],
                "pending": contagem["pending"],
                "in_progress": contagem["in_progress"],
                "cancelled": contagem["cancelled"],
                "overdue": atrasadas,
                "high_priority": alta_prioridade,
                "completion_rate": taxa_de_conclusao(contagem["done"], total),
            },
        }

    @staticmethod
    def _produtividade(user, stats) -> dict:
        total = stats["total"] if stats else 0
        concluidas = stats["completed"] if stats else 0
        return {
            "user_id": user.id,
            "user_name": user.name,
            "total_tasks": total,
            "completed_tasks": concluidas,
            "completion_rate": taxa_de_conclusao(concluidas, total),
        }


__all__ = ["ReportService", "taxa_de_conclusao", "TERMINAL_STATUSES"]
